# Gắn kiểm tra dbt hoặc dữ liệu đầu ra làm quality gate và ngăn task công bố chạy khi kiểm tra thất bại

Một task kiểm tra ghi dòng “FAIL” vào log nhưng vẫn kết thúc thành công sẽ không chặn task công bố. Một kết quả kiểm tra đạt cho dữ liệu cũ cũng không đủ để cho phép công bố candidate vừa tạo. Quality gate cần vừa điều khiển trạng thái workflow, vừa gắn bằng chứng kiểm tra với **đúng phiên bản đầu ra**.

Bài thực hành tạo một DAG TaskFlow ba bước: xây candidate doanh thu ngày, kiểm tra đầu ra và công bố snapshot. Các ca cố ý làm dữ liệu sai phải khiến bước kiểm tra failed, task publish không được thực thi và phiên bản đã công bố trước đó giữ nguyên. Sau đó bài ánh xạ cùng hợp đồng sang kiểm tra dbt.

Các dữ liệu/ngày là giả định. **Mã và lệnh chưa được thực thi trong quá trình soạn bài**; các dòng PASS và trạng thái dưới đây là kỳ vọng để người học tự đối chiếu.

## 1. Hợp đồng quality gate

Một kết quả chỉ được công bố khi:

~~~text
candidate đã ghi hoàn tất
    AND đúng phân vùng và schema
    AND mọi kiểm tra bắt buộc đạt
    AND báo cáo kiểm tra áp dụng cho chính candidate đang công bố
    AND task công bố xác minh lại danh tính và nội dung đó
~~~

Phân biệt ba trạng thái:

| Trạng thái kiểm tra | Ý nghĩa | Hành vi trước công bố |
|---|---|---|
| PASS | Có bằng chứng đạt hợp đồng bắt buộc | Có thể đi tiếp nếu các điều kiện khác thỏa |
| FAIL | Kiểm tra đã chạy và phát hiện vi phạm | Chặn |
| ERROR/UNKNOWN | Không đọc được, kiểm tra chưa hoàn tất hoặc thiếu bằng chứng | Chặn, không coi như PASS |

Các nhãn này là thiết kế của bài. “Không có dòng lỗi trong log” hoặc “không tìm được báo cáo kiểm tra” không phải PASS.

Trong Airflow, all_success yêu cầu mọi upstream trực tiếp thành công. Dùng all_done hoặc always cho bước công bố có thể mở đường sau khi kiểm tra thất bại. [Trigger rules Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/core-concepts/dags.html#trigger-rules).

Task kiểm tra bắt buộc phải phản ánh vi phạm thành lỗi task. AirflowFailException báo failed và không dùng các retry còn lại, phù hợp một candidate bất biến đã được xác định sai. [Special exceptions Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/core-concepts/tasks.html#special-exceptions).

### Gate có vị trí và phạm vi dữ liệu

~~~mermaid
flowchart LR
    B["build_candidate"] --> Q["quality_gate"]
    Q --> P["publish"]
~~~

build chỉ tạo dữ liệu trong vùng candidate riêng; consumer chưa dùng vùng đó. quality_gate ghi report cho candidate. publish mới thay bản đọc hiện hành.

Nếu build đã ghi trực tiếp vào bảng mà người dùng đang đọc, một gate đặt phía sau chỉ phát hiện dữ liệu sai **sau khi đã lộ**. Muốn chặn công bố, cần một ranh giới staging/candidate và thao tác công bố tách biệt.

## 2. Dữ liệu và các kiểm tra của lab

Kỳ nghiệp vụ là **2024-01-10 UTC**, khoảng [00:00 ngày 10, 00:00 ngày 11). Năm giao dịch giả định:

| event_id | event_at UTC | status | currency | amount_minor |
|---|---|---|---|---:|
| E1 | 2024-01-10 00:00:00 | paid | USD | 3000 |
| E2 | 2024-01-10 12:00:00 | paid | USD | 4000 |
| E3 | 2024-01-10 23:59:59 | paid | EUR | 2000 |
| E4 | 2024-01-10 15:00:00 | cancelled | USD | 5000 |
| E5 | 2024-01-11 00:00:00 | paid | USD | 900 |

Chỉ cộng paid trong [S,E). amount_minor là số nguyên ở đơn vị nhỏ nhất của tiền; bài không có quy tắc tỷ giá. Đáp án độc lập:

| report_date | currency | transaction_count | total_minor |
|---|---|---:|---:|
| 2024-01-10 | EUR | 1 | 2000 |
| 2024-01-10 | USD | 2 | 7000 |

Không cộng EUR và USD thành một tổng tiền chung.

Các quality check bắt buộc:

| Check | Yêu cầu |
|---|---|
| C1 — Cấu trúc | Đúng các trường, kiểu dữ liệu đã định |
| C2 — Kỳ dữ liệu | Metadata và mọi dòng thuộc ngày 10 |
| C3 — Khóa đầu ra | (report_date,currency) duy nhất |
| C4 — Miền giá trị | Currency hợp lệ, count nguyên dương, amount nguyên không âm |
| C5 — Độ bao phủ fixture | Có đúng nhóm EUR và USD |
| C6 — Đối soát fixture | Count và tổng từng currency khớp bảng đáp án |
| C7 — Danh tính | Hash bytes và version khớp candidate reference |

C5/C6 là oracle dành cho fixture cố định của bài, không hardcode 7000 USD cho mọi ngày sản xuất. Trong hệ thật, thay bằng control totals, hợp đồng dữ liệu và quy tắc đối soát đã được xác định độc lập.

## 3. Chuẩn bị môi trường

Ví dụ dùng **Airflow 2.10.5, Python 3.11**, Bash trên Linux. Đây là mốc API của lab, không phải khuyến nghị phiên bản mới nhất. Người dùng Windows có thể thực hiện trong một môi trường Linux đã chuẩn bị như WSL/container và giữ đường dẫn nhất quán.

~~~bash
python3.11 -m venv .venv-airflow
source .venv-airflow/bin/activate

export QUALITY_LAB_ROOT="$PWD"
export AIRFLOW_HOME="$PWD/.airflow-quality-lab"
export AIRFLOW__CORE__DAGS_FOLDER="$PWD/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export AIRFLOW__CORE__EXECUTOR=SequentialExecutor

mkdir -p dags "$AIRFLOW_HOME" quality_artifacts

python -m pip install "apache-airflow==2.10.5" --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-2.10.5/constraints-3.11.txt"
airflow db migrate
airflow version
~~~

Dùng metadata database riêng của lab, đối chiếu mọi biến cấu hình kết nối còn có từ shell khác trước khi migrate. Giữ cùng shell/cấu hình cho các bước sau.

Bài dùng dag.test() để chạy task cục bộ và kiểm tra chặn dependency. dag.test thực thi code và có thể ghi output; nó không phải dry-run. Mặc định nó không dùng executor/scheduler của hệ sản xuất. [Debug DAG Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/core-concepts/debug.html).

Không cần cài dbt cho phần thực hành JSON. Phần tích hợp dbt phía sau là mẫu hợp đồng thay thế, được ghi rõ phạm vi.

## 4. Mã DAG: fixture và bộ đánh giá chất lượng

Lưu các khối mã phần 4, 5 và 6 liên tiếp trong dags/quality_gate_lab.py. Chỉ có file DAG này cần được người học tạo cho phần Python; candidate, report và snapshot được task tạo lúc thực thi.

~~~python
import argparse
import hashlib
import json
import logging
import os
import tempfile
import uuid
from datetime import timedelta
from pathlib import Path

import pendulum

from airflow.decorators import dag, task
from airflow.exceptions import AirflowFailException
from airflow.operators.python import get_current_context


LOGGER = logging.getLogger(__name__)
DAG_ID = "lab_quality_gate"
PARTITION = "2024-01-10"
SUITE_VERSION = "sales_fixture_checks_v1"
MODES = {
    "valid",
    "duplicate_key",
    "negative",
    "wrong_partition",
    "wrong_total",
    "empty",
    "missing_candidate",
}


def _root():
    return Path(os.environ["QUALITY_LAB_ROOT"]).resolve()


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _json_bytes(value):
    return (
        json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    ).encode("utf-8")


def _write_json(path, value):
    raw = _json_bytes(value)
    path.write_bytes(raw)
    return _sha(raw)


def _current_path():
    return (
        _root() / "quality_artifacts" / "published"
        / f"dt={PARTITION}" / "current.json"
    )


def _replace_file(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=path.parent, prefix=".publish-", delete=False
        ) as handle:
            temporary_path = Path(handle.name)
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def _build_fixture_rows():
    source = [
        ("E1", "2024-01-10T00:00:00Z", "paid", "USD", 3000),
        ("E2", "2024-01-10T12:00:00Z", "paid", "USD", 4000),
        ("E3", "2024-01-10T23:59:59Z", "paid", "EUR", 2000),
        ("E4", "2024-01-10T15:00:00Z", "cancelled", "USD", 5000),
        ("E5", "2024-01-11T00:00:00Z", "paid", "USD", 900),
    ]
    start = pendulum.datetime(2024, 1, 10, tz="UTC")
    end = start.add(days=1)
    groups = {}

    for _, timestamp, status, currency, amount in source:
        event_at = pendulum.parse(timestamp)
        if status != "paid" or not start <= event_at < end:
            continue

        row = groups.setdefault(
            currency,
            {
                "report_date": PARTITION,
                "currency": currency,
                "transaction_count": 0,
                "total_minor": 0,
            },
        )
        row["transaction_count"] += 1
        row["total_minor"] += amount

    return [groups[key] for key in sorted(groups)]


def _assess_document(document, reference):
    checks = []

    def add(name, passed, details=None):
        checks.append({
            "name": name,
            "passed": bool(passed),
            "details": details,
        })

    if not isinstance(document, dict):
        add("candidate_object", False, "Expected JSON object")
        return checks

    add(
        "candidate_schema",
        set(document) == {"candidate_version", "run_id", "partition", "rows"},
    )
    add(
        "candidate_identity",
        document.get("candidate_version") == reference["candidate_version"]
        and document.get("run_id") == reference["run_id"]
        and document.get("partition") == reference["partition"] == PARTITION,
    )

    rows = document.get("rows")
    if not isinstance(rows, list):
        add("rows_are_list", False)
        return checks

    add("nonempty_fixture", len(rows) > 0)
    valid_rows = []
    errors = []
    expected_fields = {
        "report_date", "currency", "transaction_count", "total_minor"
    }

    for index, row in enumerate(rows):
        if not isinstance(row, dict) or set(row) != expected_fields:
            errors.append(f"row[{index}]: invalid fields")
            continue
        if (
            not isinstance(row["report_date"], str)
            or not isinstance(row["currency"], str)
            or row["currency"] not in {"USD", "EUR"}
            or type(row["transaction_count"]) is not int
            or row["transaction_count"] <= 0
            or type(row["total_minor"]) is not int
            or row["total_minor"] < 0
        ):
            errors.append(f"row[{index}]: invalid values")
            continue
        valid_rows.append(row)

    add("row_schema_and_domain", not errors, errors)
    add(
        "row_partition",
        bool(valid_rows)
        and all(row["report_date"] == PARTITION for row in valid_rows),
    )

    keys = [(row["report_date"], row["currency"]) for row in valid_rows]
    add("unique_output_key", len(keys) == len(set(keys)))

    actual = {
        row["currency"]: (row["transaction_count"], row["total_minor"])
        for row in valid_rows
    }
    add("currency_coverage", set(actual) == {"EUR", "USD"})

    # Independent oracle for this fixed lab fixture.
    expected = {"EUR": (1, 2000), "USD": (2, 7000)}
    add("fixture_reconciliation", actual == expected)

    return checks
~~~

Bộ đánh giá trả danh sách check, không tự ghi dữ liệu công bố. Task wrapper sẽ lưu report rồi chuyển mọi vi phạm bắt buộc thành trạng thái failed.

Một check phụ có thể vẫn true khi cấu trúc trước đó sai. Ví dụ uniqueness trên tập con valid_rows có thể đạt dù có dòng invalid. Quyết định cuối yêu cầu **tất cả** check bắt buộc đạt; không chỉ nhìn một dòng “unique=true”.

Hash áp dụng cho bytes JSON được tạo. Nó giúp gắn report với nội dung candidate trong lab; hash không tự chứng minh dữ liệu đúng, đầy đủ hay được người có quyền tạo.

## 5. Mã DAG: tạo candidate và quality gate

Dán tiếp khối sau:

~~~python
@dag(
    dag_id=DAG_ID,
    start_date=pendulum.datetime(2024, 1, 1, tz="UTC"),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 0},
    tags=["lab", "quality-gate"],
)
def quality_gate_lab():

    @task(multiple_outputs=False)
    def build_candidate():
        context = get_current_context()
        mode = (context["dag_run"].conf or {}).get("mode", "valid")
        if not isinstance(mode, str) or mode not in MODES:
            raise AirflowFailException("Unsupported mode")

        candidate_version = uuid.uuid4().hex
        run_id = context["run_id"]
        run_token = _sha(run_id.encode("utf-8"))[:20]
        work = (
            _root() / "quality_artifacts" / "candidates"
            / run_token / candidate_version
        )
        work.mkdir(parents=True, exist_ok=False)

        rows = _build_fixture_rows()
        if mode == "duplicate_key":
            rows.append(dict(rows[0]))
        elif mode == "negative":
            rows[1]["total_minor"] = -1
        elif mode == "wrong_partition":
            rows[0]["report_date"] = "2024-01-11"
        elif mode == "wrong_total":
            rows[1]["total_minor"] = 7100
        elif mode == "empty":
            rows = []

        document = {
            "candidate_version": candidate_version,
            "run_id": run_id,
            "partition": PARTITION,
            "rows": rows,
        }
        candidate_path = work / "candidate.json"
        candidate_sha256 = _write_json(candidate_path, document)

        reference = {
            "work_dir": str(work),
            "candidate_path": str(candidate_path),
            "candidate_sha256": candidate_sha256,
            "candidate_version": candidate_version,
            "run_id": run_id,
            "partition": PARTITION,
            "mode": mode,
        }
        _write_json(work / "candidate_reference.json", reference)

        if mode == "missing_candidate":
            candidate_path.unlink()

        LOGGER.info("Candidate reference: %s", reference)
        return reference

    @task(multiple_outputs=False)
    def quality_gate(reference):
        checks = []
        error = None
        work = Path(reference["work_dir"])
        report_path = work / "quality_report.json"

        try:
            raw = Path(reference["candidate_path"]).read_bytes()
            checks.append({
                "name": "candidate_bytes_match",
                "passed": _sha(raw) == reference["candidate_sha256"],
                "details": None,
            })
            document = json.loads(raw)
            checks.extend(_assess_document(document, reference))
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"

        status = (
            "ERROR" if error is not None
            else "PASS" if checks and all(item["passed"] for item in checks)
            else "FAIL"
        )
        report = {
            "suite_version": SUITE_VERSION,
            "status": status,
            "run_id": reference["run_id"],
            "partition": reference["partition"],
            "candidate_version": reference["candidate_version"],
            "candidate_sha256": reference["candidate_sha256"],
            "checks": checks,
            "error": error,
        }
        report_sha256 = _write_json(report_path, report)
        LOGGER.info("QUALITY_REPORT status=%s path=%s", status, report_path)

        if status != "PASS":
            raise AirflowFailException(
                f"QUALITY_GATE_{status}: report={report_path}"
            )

        return {
            **reference,
            "quality_report_path": str(report_path),
            "quality_report_sha256": report_sha256,
            "suite_version": SUITE_VERSION,
        }
~~~

Candidate và report có cùng run_id, partition, version và hash. Report được ghi **trước** khi task ném lỗi; kiểm tra thất bại vẫn để lại bằng chứng trong vùng candidate.

Nếu đọc file hoặc parse JSON lỗi, status=ERROR và task failed. Không được chuyển lỗi đọc thành “danh sách rỗng nên không có bản ghi vi phạm”.

Không dùng AirflowSkipException cho vi phạm bắt buộc trong lab. Skipped có ý nghĩa điều khiển khác và có thể được một số trigger rule cho phép đi tiếp; bài yêu cầu một failure rõ ràng.

## 6. Mã DAG: công bố và bộ chạy đối chiếu

Dán tiếp trong cùng file. Hàm publish vẫn nằm trong quality_gate_lab, nên giữ thụt lề.

~~~python
    @task(
        multiple_outputs=False,
        trigger_rule="all_success",
        execution_timeout=timedelta(seconds=30),
    )
    def publish(approval):
        work = Path(approval["work_dir"])

        # Marker proves whether the task body was entered for this candidate.
        _write_json(
            work / "publish_started.json",
            {"run_id": approval["run_id"], "candidate": approval["candidate_version"]},
        )

        report_raw = Path(approval["quality_report_path"]).read_bytes()
        if _sha(report_raw) != approval["quality_report_sha256"]:
            raise AirflowFailException("QUALITY_REPORT_CHANGED")

        report = json.loads(report_raw)
        if (
            report.get("status") != "PASS"
            or report.get("suite_version") != SUITE_VERSION
            or report.get("run_id") != approval["run_id"]
            or report.get("partition") != approval["partition"]
            or report.get("candidate_version") != approval["candidate_version"]
            or report.get("candidate_sha256") != approval["candidate_sha256"]
            or not report.get("checks")
            or not all(item.get("passed") is True for item in report["checks"])
        ):
            raise AirflowFailException("APPROVAL_DOES_NOT_MATCH_CANDIDATE")

        candidate_raw = Path(approval["candidate_path"]).read_bytes()
        if _sha(candidate_raw) != approval["candidate_sha256"]:
            raise AirflowFailException("CANDIDATE_CHANGED_AFTER_CHECK")

        # Publish the exact bytes just verified, not a second uncontrolled read.
        _replace_file(_current_path(), candidate_raw)

        receipt = {
            "run_id": approval["run_id"],
            "partition": approval["partition"],
            "candidate_version": approval["candidate_version"],
            "candidate_sha256": approval["candidate_sha256"],
            "quality_report_path": approval["quality_report_path"],
            "quality_report_sha256": approval["quality_report_sha256"],
            "current_path": str(_current_path()),
        }
        _write_json(work / "publish_receipt.json", receipt)
        LOGGER.info("PUBLISHED %s", receipt)
        return receipt

    publish(quality_gate(build_candidate()))


dag = quality_gate_lab()


def _require(condition, message):
    if not condition:
        raise SystemExit(message)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=sorted(MODES), default="valid")
    args = parser.parse_args()

    current = _current_path()
    before = current.read_bytes() if current.exists() else None

    # The test execution timestamp identifies a new test run.
    # The business partition remains the fixed PARTITION of this fixture.
    run = dag.test(
        execution_date=pendulum.now("UTC"),
        run_conf={"mode": args.mode},
    )

    build_ti = run.get_task_instance("build_candidate")
    gate_ti = run.get_task_instance("quality_gate")
    publish_ti = run.get_task_instance("publish")

    _require(build_ti.state == "success", "UNEXPECTED_BUILD_FAILURE")
    reference = build_ti.xcom_pull(task_ids="build_candidate")
    _require(isinstance(reference, dict), "MISSING_CANDIDATE_REFERENCE")

    work = Path(reference["work_dir"])
    report = json.loads(
        (work / "quality_report.json").read_text(encoding="utf-8")
    )
    after = current.read_bytes() if current.exists() else None
    started = (work / "publish_started.json").exists()

    if args.mode == "valid":
        _require(run.state == "success", "VALID_RUN_NOT_SUCCESS")
        _require(gate_ti.state == "success", "VALID_GATE_NOT_SUCCESS")
        _require(publish_ti.state == "success", "VALID_PUBLISH_NOT_SUCCESS")
        _require(report["status"] == "PASS", "VALID_REPORT_NOT_PASS")
        _require(started, "PUBLISH_MARKER_MISSING")
        _require(after is not None, "CURRENT_OUTPUT_MISSING")
        _require(
            _sha(after) == reference["candidate_sha256"],
            "PUBLISHED_BYTES_DO_NOT_MATCH",
        )
        print("QUALITY_GATE_PASS_CONFIRMED")
    else:
        expected_status = (
            "ERROR" if args.mode == "missing_candidate" else "FAIL"
        )
        _require(run.state == "failed", "BAD_CANDIDATE_RUN_NOT_FAILED")
        _require(gate_ti.state == "failed", "BAD_CANDIDATE_GATE_NOT_FAILED")
        _require(
            publish_ti.state == "upstream_failed",
            f"PUBLISH_NOT_BLOCKED: {publish_ti.state}",
        )
        _require(report["status"] == expected_status, "WRONG_REPORT_STATUS")
        _require(not started, "PUBLISH_BODY_WAS_ENTERED")
        _require(after == before, "PUBLISHED_OUTPUT_CHANGED_ON_REJECTION")
        print("EXPECTED_GATE_REJECTION_CONFIRMED")

    print("DAG_STATE", run.state)
    print("GATE_STATE", gate_ti.state)
    print("PUBLISH_STATE", publish_ti.state)
    print("REPORT_PATH", work / "quality_report.json")
    print("CURRENT_PATH", current)
~~~

publish kiểm tra lại report và bytes candidate, rồi ghi **chính bytes vừa xác minh**. Không đọc lại một đường dẫn latest sau khi đã kiểm tra một snapshot khác.

Marker publish_started giúp phân biệt “task publish không chạy” với “task đã bắt đầu nhưng tự từ chối ở lớp kiểm tra phiên bản”. Các ca dữ liệu sai của bài phải bị chặn từ dependency, nên marker của candidate đó không được tồn tại.

Nhánh main có thể trả exit code 0 khi một ca lỗi được **xác nhận chặn đúng kỳ vọng**. DAG run của ca đó vẫn failed. Đây là bộ kiểm thử kỳ vọng thất bại, không phải wrapper sản xuất được phép đổi một quality failure thành thành công.

### Phạm vi bảo đảm của thao tác công bố

_replace_file thay một file local bằng os.replace sau khi ghi file tạm cùng thư mục. Nó mô phỏng xuất bản một snapshot nhỏ, không phải transaction nhiều bảng hay giao thức writer phân tán.

Candidate/report/receipt nằm trong vùng lab. Hash và approval object là liên kết toàn vẹn, không thay thế xác thực hay phân quyền giữa các tác nhân. Trong nền tảng thật, vùng candidate và quyền commit phải được kiểm soát.

Nếu dừng sau khi current.json đã thay nhưng trước khi receipt được ghi, có thể task báo lỗi dù snapshot đã được công bố. Hợp đồng phục hồi cần kiểm tra phiên bản và commit trước retry; bài không tuyên bố ba file được ghi nguyên tử cùng nhau.

## 7. Kiểm tra import và cấu trúc chặn

Chạy trong shell đã chuẩn bị:

~~~bash
python - <<'PY'
from pathlib import Path
from airflow.models.dagbag import DagBag

bag = DagBag(
    dag_folder=str(Path("dags/quality_gate_lab.py").resolve()),
    include_examples=False,
    safe_mode=False,
)
assert not bag.import_errors, bag.import_errors
dag = bag.dags["lab_quality_gate"]

assert set(dag.task_ids) == {
    "build_candidate", "quality_gate", "publish"
}
assert dag.get_task("build_candidate").downstream_task_ids == {"quality_gate"}
assert dag.get_task("quality_gate").downstream_task_ids == {"publish"}
assert dag.get_task("publish").upstream_task_ids == {"quality_gate"}
assert dag.get_task("publish").trigger_rule == "all_success"
assert dag.get_task("quality_gate").retries == 0

print("QUALITY_DAG_IMPORT_OK")
PY
~~~

Import không tạo candidate hay thay current.json. Nó chỉ tạo cấu trúc DAG và kiểm tra thuộc tính. Nếu import đã ghi dữ liệu, cần chuyển tác động đó vào thân task.

Đừng chỉ kiểm tra có một cạnh build → gate. Cần xác nhận **mọi đường tới bước công bố** đi qua các kiểm tra bắt buộc và không có trigger rule mở đường khi gate lỗi.

Nếu có nhiều gate độc lập, có thể đặt publish phụ thuộc tất cả hoặc một bước tổng hợp quyết định. Không dùng một gate success để che gate khác bị lỗi; kết quả tổng hợp phải tuân thủ chính sách bắt buộc đã định.

## 8. Chạy ca tốt rồi ca bị từ chối

### Ca nền có dữ liệu hợp lệ

~~~bash
python dags/quality_gate_lab.py --mode valid
~~~

Kỳ vọng:

~~~text
QUALITY_GATE_PASS_CONFIRMED
DAG_STATE success
GATE_STATE success
PUBLISH_STATE success
REPORT_PATH <candidate riêng>/quality_report.json
CURRENT_PATH <lab>/quality_artifacts/published/dt=2024-01-10/current.json
~~~

Đây là mẫu kết quả kỳ vọng, không phải log đã chạy. Mở report để xem tất cả check passed=true, không chỉ dòng status=PASS.

Snapshot current có hai dòng EUR/USD đúng bảng đáp án. Nó còn chứa run_id và candidate_version để tra lại report và receipt của lần công bố.

### Ca trùng khóa

~~~bash
python dags/quality_gate_lab.py --mode duplicate_key
~~~

Kỳ vọng:

~~~text
EXPECTED_GATE_REJECTION_CONFIRMED
DAG_STATE failed
GATE_STATE failed
PUBLISH_STATE upstream_failed
~~~

Report có unique_output_key=false. Với bản sao cùng nội dung, phép lập dictionary trong reconciliation có thể vẫn cho tổng khớp; check khóa duy nhất vẫn phải chặn.

Không được thấy publish_started.json trong work_dir của candidate bị từ chối. current.json vẫn giữ **nguyên bytes** từ ca nền đã công bố.

### Các ca còn lại

Chạy mỗi ca độc lập:

~~~bash
python dags/quality_gate_lab.py --mode negative
python dags/quality_gate_lab.py --mode wrong_partition
python dags/quality_gate_lab.py --mode wrong_total
python dags/quality_gate_lab.py --mode empty
python dags/quality_gate_lab.py --mode missing_candidate
~~~

| Mode | Quyết định report | Bằng chứng chính |
|---|---|---|
| negative | FAIL | Miền giá trị không đạt; có thể kéo theo đối soát/coverage fail |
| wrong_partition | FAIL | Dòng không thuộc kỳ mục tiêu |
| wrong_total | FAIL | Oracle đối soát số tiền không khớp |
| empty | FAIL | Fixture yêu cầu nhóm đã biết; không chấp nhận rỗng |
| missing_candidate | ERROR | Không đọc được candidate để kết luận chất lượng |

Tất cả các ca trên phải failed ở gate và chặn publish. Với lỗi file, report vẫn có đường dẫn bằng chứng và thông báo error; không được xuất bản một payload rỗng thay thế.

## 9. Đọc bằng chứng của ca bị chặn

Bộ main in REPORT_PATH của đúng candidate. Dùng đường dẫn đó để đọc report:

~~~bash
python -m json.tool "/duong/dan/candidate/quality_report.json"
~~~

Báo cáo cần chỉ ra suite_version, run_id, candidate_version, candidate_sha256, status và từng check. Không tự chọn report mới nhất của toàn thư mục nếu có nhiều run đang làm việc.

Trong một ca negative, có thể nhiều check cùng fail vì một dòng bị loại khỏi tập hợp lệ. Hãy đọc nguyên nhân ở row_schema_and_domain trước, rồi xem coverage/reconciliation; không sửa từng triệu chứng bằng cách xóa check phía sau.

### Chứng minh “không công bố” cần nhiều hơn một file không tồn tại

Các ca chặn xác nhận đồng thời:

1. build_candidate thành công và có tham chiếu candidate.
2. quality_gate failed với report FAIL hoặc ERROR.
3. publish có trạng thái upstream_failed.
4. Không có publish_started.json trong work_dir của candidate đó.
5. Bytes của current.json sau ca bằng bytes trước ca, hoặc đều chưa có nếu chưa từng công bố.

Nếu chỉ kiểm tra không có file publish mới, bạn chưa biết task đã được gọi nhưng lỗi giữa chừng hay thật sự bị dependency chặn. Marker và trạng thái giúp phân biệt hai tình huống.

Nếu chỉ kiểm tra current.json còn tồn tại, bạn chưa biết nó có bị thay bởi dữ liệu sai không. Bộ main so bytes trước/sau để bắt thay đổi ngoài dự kiến.

### Bản hiện hành còn cũ sau một ca fail

Sau ca valid, thử wrong_total. current.json vẫn là bản đã được chấp nhận từ run valid. Đây là hành vi mong muốn: giữ bản công bố trước, không đưa candidate sai tới người đọc.

Cần phân biệt:

~~~text
còn một bản hợp lệ trước đó
          ≠
kỳ/sửa đổi mới nhất đã đáp ứng nhu cầu người dùng
~~~

Nếu người dùng yêu cầu một phiên bản mới mà gate đang chặn, trạng thái sản phẩm cần thông báo chưa cập nhật hoặc chưa sẵn sàng theo hợp đồng. Không báo “mọi thứ mới nhất đều đúng” chỉ vì vẫn có một file cũ.

## 10. Thay quality gate bằng kiểm tra dbt

Phần này là **mẫu tích hợp**, không phải một project dbt hoàn chỉnh có thể chạy ngay. Nó không yêu cầu tạo thêm file để hoàn tất lab JSON. Cần có project, adapter, profile, selector và staging relation đã được thiết kế trong môi trường triển khai.

Hai cách phổ biến:

~~~text
A. dbt build selected resources trong vùng staging
       -> kiểm tra mã thoát và artifact bắt buộc
       -> kiểm tra output bổ sung nếu cần
       -> publish

B. build candidate
       -> dbt test trỏ đúng candidate
       -> kiểm tra mã thoát và artifact bắt buộc
       -> publish
~~~

dbt build xử lý các tài nguyên được chọn theo đồ thị và có các trạng thái lỗi/skipped cho dependency không đạt. Nhưng những model đã materialize trước một test lỗi không được coi là chưa từng ghi. Candidate phải nằm ở nơi chưa công bố cho consumer. [dbt build](https://docs.getdbt.com/reference/commands/build).

Với lệnh dbt, mã khác 0 phải làm task không thành công. Mã 0 cho biết invocation không có lỗi theo quy ước CLI, nhưng vẫn cần chứng minh những kiểm tra bắt buộc đã được chọn và đạt. [Mã thoát dbt](https://docs.getdbt.com/reference/exit-codes).

### Không coi warning của kiểm tra bắt buộc như PASS

dbt cho phép test có severity=warn và ngưỡng error_if/warn_if. Warning mặc định không nhất thiết làm CLI trả lỗi. Vì vậy, nếu khóa duy nhất là điều kiện bắt buộc, không cấu hình nó thành một cảnh báo mềm rồi chỉ nhìn return code. [Cấu hình mức độ và ngưỡng test dbt](https://docs.getdbt.com/reference/resource-configs/severity).

Có thể chọn một trong hai chính sách rõ ràng:

- Kiểm tra bắt buộc có severity/ngưỡng gây lỗi đúng yêu cầu, và wrapper vẫn xác nhận chúng đã chạy.
- Wrapper đọc artifact và yêu cầu status=pass cho danh sách test bắt buộc; warn, skipped, fail, error hoặc thiếu đều không mở công bố.

Không cần biến mọi cảnh báo tùy chọn thành failure. Phải phân biệt kiểm tra bắt buộc và cảnh báo theo chính sách, thay vì vô tình dùng cùng tiêu chí cho tất cả.

### Một hàm đánh giá artifact minh họa

run_results chứa unique_id/status của node; nối nó với manifest để biết resource_type và metadata liên quan. [Cấu trúc run results dbt](https://docs.getdbt.com/reference/artifacts/run-results-json).

Hàm sau giả định artifact đã được đọc JSON và schema/version đã được adapter kiểm tra. Nó không gọi dbt, không chọn selector và không công bố dữ liệu:

~~~python
def require_dbt_quality(
    *,
    returncode,
    manifest,
    run_results,
    required_test_ids,
    required_model_ids,
):
    if returncode != 0:
        raise ValueError(f"dbt failed: exit={returncode}")

    if not required_test_ids or not required_model_ids:
        raise ValueError("Expected-resource contract must not be empty")

    invocation = manifest["metadata"].get("invocation_id")
    if (
        not invocation
        or invocation != run_results["metadata"].get("invocation_id")
    ):
        raise ValueError("Artifacts are not from the same invocation")

    result_rows = run_results.get("results")
    if not isinstance(result_rows, list):
        raise ValueError("Invalid run results")

    by_id = {}
    for row in result_rows:
        unique_id = row["unique_id"]
        if unique_id in by_id:
            raise ValueError("Duplicate node result")
        by_id[unique_id] = row

    nodes = manifest["nodes"]

    for unique_id in required_model_ids:
        if (
            unique_id not in nodes
            or nodes[unique_id]["resource_type"] != "model"
            or unique_id not in by_id
            or by_id[unique_id]["status"] != "success"
        ):
            raise ValueError(f"Required model not successful: {unique_id}")

    for unique_id in required_test_ids:
        if (
            unique_id not in nodes
            or nodes[unique_id]["resource_type"] != "test"
            or unique_id not in by_id
            or by_id[unique_id]["status"] != "pass"
        ):
            raise ValueError(f"Required test not passed: {unique_id}")

    return {
        "status": "PASS",
        "dbt_invocation_id": invocation,
        "required_test_ids": sorted(required_test_ids),
        "required_model_ids": sorted(required_model_ids),
    }
~~~

Danh sách required_test_ids phải xuất phát từ hợp đồng của project/suite đã triển khai, không chỉ lấy những test tình cờ xuất hiện trong run_results. Nếu selection bỏ sót một test bắt buộc, danh sách lấy từ results sẽ tự thu nhỏ và có thể cho PASS sai.

Cũng không giả định mọi generic test có unique_id dễ đoán từ tên cột; hãy phân giải theo metadata/schema đã chọn và giữ danh tính tương ứng.

### Artifact đạt vẫn phải gắn với candidate

metadata.invocation_id xác nhận hai artifact thuộc cùng invocation, không tự xác nhận bảng hiện tại vẫn chứa đúng dữ liệu được test.

Report phê duyệt cần gắn thêm:

| Thuộc tính | Ý nghĩa |
|---|---|
| Candidate relation/snapshot/version | Đúng dữ liệu nào đã được kiểm tra |
| Phân vùng hoặc khoảng mục tiêu | Test áp dụng cho kỳ nào |
| Suite/project/code revision | Dùng tập quy tắc và SQL nào |
| dbt invocation_id | Bằng chứng lệnh thực thi nào |
| Artifact reference/hash | Có thể tra lại kết quả và kiểm tra file bị đổi |
| Kết quả test bắt buộc | Danh sách đủ và trạng thái đạt |

Với bảng lớn, không nhất thiết băm toàn bộ bytes như JSON lab. Có thể dùng snapshot ID, table version hoặc staging schema riêng cho run cùng cơ chế ngăn sửa trước commit. Cần một danh tính dữ liệu có nghĩa trong công nghệ đích.

Lưu target/log riêng theo invocation và giữ artifact đã sinh trước khi báo lỗi task. Nếu dbt hỏng trước khi tạo run_results, trạng thái là thiếu bằng chứng/ERROR và không công bố; không dùng lại run_results của lần trước.

## 11. Những cách vô tình mở đường qua gate

| Thiết kế sai | Vì sao gate không còn tác dụng |
|---|---|
| Task chỉ log FAIL rồi return | Airflow coi task thành công nếu không có lỗi tương ứng |
| Gate trả False nhưng publish bỏ qua giá trị | False vẫn là output của task success |
| Publish dùng all_done/always | Có thể chạy sau một upstream failed |
| Gate báo skipped cho lỗi bắt buộc | Một số trigger rule cho phép tiếp tục khi có skipped |
| Kiểm tra candidate A rồi publish latest B | Report không còn áp dụng cho dữ liệu được công bố |
| Build ghi thẳng bảng phục vụ người dùng | Dữ liệu đã được lộ trước gate |
| Không tìm được artifact thì cho qua | Chưa kiểm tra bị biến thành đã đạt |
| Test mandatory bị bỏ khỏi selector | Không có lỗi test vì test chưa được chạy |
| Warning được hiểu ngầm là pass | Không đáp ứng tiêu chí bắt buộc đã định |
| Gate đọc toàn bảng còn publish một kỳ khác | Phạm vi bằng chứng không khớp sản phẩm |

Cleanup hoặc thu thập audit có thể cần điều kiện all_done, nhưng không được đặt nó thành cầu nối duy nhất cho publish. Ví dụ gate → cleanup → publish với cleanup luôn thành công có thể khiến publish chỉ thấy một upstream success, mất trạng thái gate ban đầu.

Giữ publish phụ thuộc trực tiếp mọi gate bắt buộc hoặc một quyết định tổng hợp phản ánh đầy đủ chúng. Task tổng hợp không được success chỉ vì đã ghi được báo cáo về các failure.

## 12. Dữ liệu đổi sau khi kiểm tra phải bị chặn ở ranh giới công bố

Có hai phép thử bổ sung khác với các mode dữ liệu sai ở trên:

| Ca | Điều kiện tạo trong môi trường thử | Kỳ vọng |
|---|---|---|
| G1 — Candidate đổi sau PASS | Thay bytes candidate sau gate nhưng trước thao tác publish | Publish có thể đã bắt đầu, nhưng phải failed trước khi thay current |
| G2 — Dùng report của candidate khác | Truyền approval chứa version/hash hoặc report không tương ứng | Từ chối, không công bố |

Thực hiện bằng một kiểm thử adapter hoặc một điểm dừng thử được kiểm soát; không sửa file ngẫu nhiên trong khi job đang chạy rồi dựa vào một cuộc đua thời gian để kết luận.

G1 không phải kỳ vọng “publish không được gọi”. Gate đã PASS tại thời điểm kiểm tra, nên dependency có thể mở publish. Lớp kiểm tra lại trước ghi mới là phần ngăn dữ liệu thay đổi bị công bố:

~~~text
Ca candidate đã sai khi kiểm tra:
    gate failed -> publish không thực thi

Ca candidate bị đổi sau khi gate PASS:
    gate success -> publish bắt đầu
                 -> phát hiện hash/version lệch
                 -> failed trước commit
~~~

Hai trường hợp phải có bằng chứng khác nhau. Với G1/G2, có thể có publish_started.json nhưng không có receipt thành công và current giữ nguyên. Không dùng một assertion “marker luôn không tồn tại cho mọi lỗi” cho cả hai loại.

Trong pipeline thật, một bảng staging có thể bị writer khác thay đổi giữa test và publish. Chốt snapshot/version hoặc cô lập quyền ghi giúp rút ngắn khoảng rủi ro; chỉ lưu tên bảng rồi đọc lại tên đó chưa bảo đảm cùng dữ liệu.

## 13. Chạy lại sau khi sửa dữ liệu

Không sửa bytes của một candidate đã bị từ chối rồi tái dùng report cũ. Tạo candidate version mới, chạy lại toàn bộ kiểm tra bắt buộc và tạo approval mới trước công bố.

Với lab:

~~~bash
python dags/quality_gate_lab.py --mode valid
~~~

Kỳ vọng một candidate version khác được kiểm tra PASS và trở thành current. Report FAIL/ERROR của ca trước vẫn được giữ để truy nguồn; không đổi nó thành PASS cho đẹp lịch sử.

Nếu lỗi chỉ là kiểm tra bị gián đoạn và candidate bất biến vẫn còn, có thể thiết kế retry cùng gate cho đúng candidate. Nhưng khi dữ liệu hoặc bộ quy tắc đổi, cần ghi nhận bộ bằng chứng mới.

### Chất lượng sai và lỗi hạ tầng cần cách xử lý khác

| Tình trạng | Cách tiếp tục phù hợp |
|---|---|
| Cùng candidate chắc chắn vi phạm khóa/tổng | Sửa nguồn hoặc logic, tạo candidate mới |
| Tạm mất kết nối tới kho kiểm tra | Có thể retry có giới hạn, vẫn giữ đúng version |
| Artifact thiếu do invocation dbt hỏng | Khôi phục/chạy lại bước tạo bằng chứng theo kế hoạch |
| Report không thuộc candidate | Sửa hợp đồng tham chiếu, không bỏ kiểm tra liên kết |
| Publish commit rồi mất phản hồi | Xác minh output version trước khi thực thi lại |
| Dữ liệu thay sau PASS | Giữ chặn, xác định writer và kiểm tra lại version được chọn |

Chọn retries=0 cho quality failure của fixture giúp ca dễ quan sát. Điều đó không yêu cầu mọi lỗi mạng của hệ chất lượng đều phải dừng vĩnh viễn; chính sách cần phân loại lỗi và bảo toàn danh tính candidate.

## 14. Nghiệm thu lab và giới hạn

Một lượt nền và các lượt bị từ chối cần để lại:

| Bằng chứng | Ca valid | Ca dữ liệu sai hoặc thiếu |
|---|---|---|
| Candidate reference | Có | Có, kể cả khi file candidate bị xóa theo mode thử |
| Quality report | PASS, đầy đủ check | FAIL hoặc ERROR, có nguyên nhân |
| Gate task | success | failed |
| Publish task | success | upstream_failed |
| Marker bắt đầu publish của candidate | Có | Không |
| Receipt công bố của candidate | Có | Không |
| current.json | Khớp đúng bytes candidate đạt | Không đổi so với trước ca |
| Danh tính | Version/hash/run/partition khớp | Không dùng report cũ để mở đường |

Việc kiểm tra cuối phải đọc trạng thái của đúng run và work_dir từ candidate reference. Không dùng trạng thái của run khác hoặc một file report cùng tên ở vùng khác.

Các phép thử cục bộ chưa chứng minh:

- Cơ chế phân quyền và chống sửa report bởi một tác nhân có quyền ghi.
- Writer phân tán, nhiều run cạnh tranh cùng phân vùng.
- Transaction công bố nhiều bảng hoặc nhiều file.
- Độ đầy đủ của dữ liệu nguồn thật và toàn bộ quy tắc nghiệp vụ.
- Tính chính xác của một project dbt chưa được tích hợp và chạy thử.
- Tính sẵn sàng của consumer sau một phép commit kho dữ liệu.

Khi thay snapshot JSON bằng warehouse/lakehouse, giữ ba ranh giới: candidate chưa được công bố, kiểm tra gắn với snapshot/version cụ thể, và commit chỉ chấp nhận bằng chứng đạt còn khớp với candidate. Tên thao tác vật lý có thể khác nhưng hợp đồng không nên mất.

## 15. Bài tập tự đối chiếu

Mỗi câu là một ca độc lập:

1. quality_gate ghi status=FAIL vào JSON rồi return reference mà không ném lỗi. Publish dùng all_success có bị chặn không?
2. Task kiểm tra trả False. Vì sao điều đó chưa tự làm Airflow task failed?
3. Với mode duplicate_key, reconciliation có thể vẫn true. Vì sao ca vẫn bị từ chối?
4. Trong missing_candidate, có thể kết luận “không có dữ liệu vi phạm” không?
5. Báo cáo kiểm tra A đạt nhưng task publish đọc đường latest đang chỉ B. Điều kiện nào bị vi phạm?
6. Nếu cleanup dùng all_done đặt giữa gate và publish, publish chỉ phụ thuộc cleanup, rủi ro là gì?
7. Một dbt invocation có mã 0 nhưng mandatory test không xuất hiện trong run results. Có đủ để công bố không?
8. Mandatory test có severity=warn. Chỉ kiểm tra mã thoát có bảo đảm điều kiện bắt buộc không?
9. Candidate đổi sau khi gate PASS. Cần kỳ vọng publish không bắt đầu hay bắt đầu rồi từ chối?
10. Sau ca bad, current.json vẫn tồn tại. Tại sao chưa thể nói ca bad đã công bố?
11. Khi sửa dữ liệu, có nên dùng lại report của candidate cũ bằng cách đổi status thủ công không?
12. Các test đều pass nhưng build đã ghi vào bảng người dùng đọc. Gate sau đó còn ngăn được việc lộ dữ liệu sai trước kiểm tra không?

### Tự đối chiếu

1. Không. Task có thể được coi là success; return dữ liệu mang chữ FAIL không tự thay trạng thái. Wrapper phải chuyển failure thành lỗi task.
2. False là một giá trị serialize được. Cần chính sách chuyển nó thành failure hoặc một cơ chế điều khiển được thiết kế đúng; publish không được bỏ qua.
3. Check unique_output_key=false. Quyết định yêu cầu mọi check bắt buộc đạt, không để một check tổng khác che lỗi khóa.
4. Không. Không thể đọc/kiểm tra là ERROR, chưa có bằng chứng chất lượng.
5. Bằng chứng phải gắn với đúng version/hash/snapshot của dữ liệu được công bố. Report A không phê duyệt B.
6. Cleanup có thể success dù gate failed; publish chỉ thấy cleanup success và mất phụ thuộc chặn ban đầu.
7. Không. Test chưa chạy hoặc bị bỏ sót không phải pass; cần danh sách bắt buộc độc lập với kết quả tình cờ có.
8. Không. Warning có thể không làm CLI lỗi. Cần cấu hình ngưỡng/severity và wrapper policy phù hợp.
9. Dependency có thể đã mở publish sau PASS. Publish phải kiểm tra lại version/hash và từ chối trước commit; có marker bắt đầu nhưng current không đổi.
10. Có thể nó là bản valid trước đó. Đối chiếu bytes/version, report, receipt và trạng thái đúng run.
11. Không. Tạo bằng chứng mới cho candidate/bộ quy tắc đã thay đổi, giữ lịch sử cũ.
12. Không. Muốn gate ngăn công bố, build cần vùng candidate/staging chưa phục vụ consumer; công bố là bước riêng sau kiểm tra.

Quality gate có tác dụng khi thất bại làm mất quyền đi tiếp và bằng chứng đạt chỉ áp dụng cho dữ liệu đã được xác định. Đồ thị all_success chặn đường thực thi, còn version/snapshot và giao thức commit giữ cho dữ liệu được công bố khớp với thứ đã được kiểm tra.
