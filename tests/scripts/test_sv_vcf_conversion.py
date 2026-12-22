import importlib.util
from pathlib import Path

import pandas as pd

from SigProfilerMatrixGenerator.scripts import SVMatrixGenerator as sv


REPO_ROOT = Path(__file__).resolve().parents[2]
VCF_TO_BEDPE_PATH = (
    REPO_ROOT / "SigProfilerMatrixGenerator" / "scripts" / "vcfToBedpe.py"
)
SPEC = importlib.util.spec_from_file_location("vcfToBedpe", VCF_TO_BEDPE_PATH)
vcf_to_bedpe = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(vcf_to_bedpe)


def test_purple_gridss_bnd_vcf_classifies_events(tmp_path):
    vcf_path = (
        REPO_ROOT
        / "SigProfilerMatrixGenerator"
        / "references"
        / "SV"
        / "example_input"
        / "VCF"
        / "COLO829v003T.purple.sv.vcf"
    )

    bedpe, unclassified = vcf_to_bedpe.vcfToBedpe(str(vcf_path), str(tmp_path))

    assert len(bedpe) == 109
    assert len(unclassified) == 38
    assert set(bedpe["svclass"]).issubset(
        {"deletion", "translocation", "tandem-duplication", "inversion"}
    )
    assert bedpe["sample"].unique().tolist() == ["COLO829v003T"]
    assert bedpe["svclass"].value_counts().to_dict() == {
        "tandem-duplication": 53,
        "inversion": 28,
        "translocation": 22,
        "deletion": 6,
    }


def test_insertion_is_unclassified_and_does_not_stop_the_matrix(tmp_path, monkeypatch):
    source = tmp_path / "vcf"
    source.mkdir()
    header = "##fileformat=VCFv4.2\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n"
    deletion = "1\t100000\tdel1\tN\t<DEL>\t100\tPASS\tSVTYPE=DEL;END=105000\n"
    # Spans more than 1 kb, so the SV32 size filter does not remove it.
    insertion = "2\t100000\tins1\tN\t<INS>\t100\tPASS\tSVTYPE=INS;END=105000\n"
    (source / "with_ins.vcf").write_text(header + deletion + insertion)
    (source / "without_ins.vcf").write_text(header + deletion)
    monkeypatch.setattr(sv.sigPlt, "plotSV", lambda *args, **kwargs: None)

    output = tmp_path / "output"
    matrix = sv.generateSVMatrix(str(source), "fixture", str(output))

    assert matrix.sum().to_dict() == {"with_ins": 1, "without_ins": 1}
    assert matrix.loc["non-clustered_del_1-10Kb"].tolist() == [1, 1]
    unclassified = pd.read_csv(output / "with_ins.unclassified.bedpe", sep="\t")
    assert unclassified["svclass"].tolist() == ["unknown"]
    assert unclassified["start1"].tolist() == [99999]
