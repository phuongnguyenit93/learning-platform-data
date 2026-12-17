# Xây dựng DAG TaskFlow cho dữ liệu giao dịch theo ngày và kiểm tra import cùng lần chạy thử

Một file Python không lỗi cú pháp chưa chắc là DAG mà Airflow có thể nạp. Một DAG nạp được cũng chưa chứng minh các task xử lý đúng kỳ dữ liệu và ghi đúng kết quả. Bài thực hành này đi qua cả hai mức: **kiểm tra import và đồ thị**, rồi **chạy thử toàn DAG với dữ liệu có đáp án đối chiếu**.

Bạn sẽ xây một DAG TaskFlow gồm bốn task: đọc giao dịch theo khoảng ngày UTC, khử trùng và tổng hợp, kiểm tra kết quả, cuối cùng ghi một snapshot JSON. Đầu ra nhỏ này mô phỏng ranh giới công bố của pipeline trước khi thay bằng bảng kho dữ liệu hoặc lakehouse.

Toàn bộ dữ liệu và ngày trong bài là giả định. Các lệnh, đoạn mã và kết quả dưới đây là hướng dẫn cùng kỳ vọng, **chưa được thực thi trong quá trình soạn bài**. Không xem các dòng PASS minh họa như bằng chứng một môi trường đã chạy thành công.

## 1. Môi trường và phạm vi của lần thực hành

Mốc API được dùng là **Apache Airflow 2.10.5 với Python 3.11**. Đây là lựa chọn để ví dụ có cú pháp thống nhất, không phải khuyến nghị phiên bản mới nhất. Nếu dùng Airflow 3 hoặc một phiên bản khác, cần đối chiếu import, CLI và API kiểm thử trước khi áp dụng.

Các lệnh shell trong bài dùng Bash trên Linux. Người dùng Windows có thể thực hiện trong một môi trường Linux đã chuẩn bị như WSL hoặc container, với đường dẫn bên trong môi trường đó. Không dán nguyên lệnh Bash vào PowerShell rồi trộn hai hệ đường dẫn.

Thiết kế lab:

| Thành phần | Lựa chọn |
|---|---|
| Metadata database | SQLite riêng cho lab |
| Cách chạy thử | dag.test(), mặc định không dùng executor |
| Dữ liệu nguồn | Một CSV nhỏ được cố định trong lần thực hành |
| Giao tiếp giữa task | Object nhỏ, có thể serialize, qua TaskFlow/XCom |
| Đầu ra | Một JSON cho mỗi ngày UTC trong thư mục lab |
| Scheduler và webserver | Không cần cho hai bước kiểm tra của bài |
| Kết nối bên ngoài | Không cần database nguồn, Spark hay dịch vụ đám mây |

dag.test() chạy các task cục bộ trong một tiến trình theo cơ chế kiểm thử của Airflow; nó vẫn thực thi code task và có thể ghi dữ liệu. Nó không phải một phép dry-run chỉ đọc định nghĩa. [Kiểm thử DAG bằng dag.test() trong Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/core-concepts/debug.html#testing-dags-with-dag-test).

### Chuẩn bị một thư mục lab riêng

Bắt đầu từ một thư mục dự án lab rỗng do bạn chọn. Trong Bash:

~~~bash
python3.11 -m venv .venv-airflow
source .venv-airflow/bin/activate

export AIRFLOW_HOME="$PWD/.airflow-lab"
export AIRFLOW__CORE__DAGS_FOLDER="$PWD/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export AIRFLOW__CORE__EXECUTOR=SequentialExecutor

mkdir -p dags
mkdir -p "$AIRFLOW_HOME"

python -m pip install "apache-airflow==2.10.5" --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-2.10.5/constraints-3.11.txt"
airflow db migrate
airflow version
~~~

Kiểm tra phiên bản trả về 2.10.5 và Python đang dùng là môi trường 3.11 đã chọn. Các biến môi trường cần giữ nguyên trong cùng shell cho mọi bước sau.

Cài Airflow với constraints khớp phiên bản Airflow và Python giúp cố định bộ dependency ban đầu. Không chỉ cài gói không ghim rồi giả định nó có cùng API với bài. [Cài đặt Airflow 2.10.5 từ PyPI](https://airflow.apache.org/docs/apache-airflow/2.10.5/installation/installing-from-pypi.html).

AIRFLOW_HOME ở đây là thư mục riêng của lab, không phải metadata sản xuất. airflow db migrate khởi tạo hoặc cập nhật schema của metadata database được cấu hình. Nếu đang dùng một shell đã có cấu hình Airflow khác, phải đối chiếu cấu hình kết nối database và đường dẫn để bảo đảm các lệnh đang tác động môi trường lab dự kiến.

SQLite/SequentialExecutor phù hợp với cách chạy cục bộ nhỏ của bài. Nó không phải cấu hình dùng để đánh giá khả năng chạy song song của hệ thống sản xuất. [Quick Start Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/start.html).

## 2. Hợp đồng dữ liệu và kết quả cần tạo

Kỳ mục tiêu là ngày **2024-01-10 UTC**:

~~~text
S = 2024-01-10T00:00:00Z
E = 2024-01-11T00:00:00Z
Điều kiện chọn = S <= event_at < E
~~~

CSV sẽ có bảy dòng dữ liệu:

| event_id | event_at UTC | status | currency | amount_minor |
|---|---|---|---|---:|
| T0 | 2024-01-09 23:59:59 | paid | USD | 999 |
| T1 | 2024-01-10 00:00:00 | paid | USD | 3000 |
| T2 | 2024-01-10 12:00:00 | paid | USD | 4000 |
| T2 | 2024-01-10 12:00:00 | paid | USD | 4000 |
| T3 | 2024-01-10 15:00:00 | cancelled | USD | 5000 |
| T4 | 2024-01-10 23:59:59 | paid | EUR | 2000 |
| T5 | 2024-01-11 00:00:00 | paid | USD | 900 |

Quy tắc lab:

- Parse timestamp có múi giờ, chuẩn hóa về UTC và chọn đúng [S,E).
- status chỉ nhận paid hoặc cancelled; currency chỉ nhận USD hoặc EUR.
- amount_minor là số nguyên không âm ở đơn vị nhỏ nhất của tiền. Trong fixture này, 3000 USD minor được hiển thị là 30.00 USD.
- Khử trùng theo event_id trong tập giao dịch của ngày đã chọn. Bản giống hệt bị bỏ; cùng ID khác nội dung trong tập này làm task thất bại.
- Chỉ giao dịch paid được tổng hợp; không cộng các đồng tiền khác nhau thành một tổng tiền chung.
- Ngày được thử trong lab phải có dòng được chọn. Tập ngày rỗng làm task thất bại để lộ trường hợp chọn sai khoảng; đây là chính sách lab, không khẳng định mọi ngày kinh doanh rỗng đều là lỗi.
- Ghi snapshot thay thế file của ngày, không ghi nối thêm mỗi lần thử lại.

Kết quả nghiệp vụ cần đối chiếu:

| currency | transaction_count | total_minor |
|---|---:|---:|
| EUR | 1 | 2000 |
| USD | 2 | 7000 |

Các chỉ số kiểm kê:

~~~text
source_rows          = 7
selected_rows        = 5
duplicate_rows       = 1
unique_rows          = 4
excluded_status_rows = 1
paid_rows            = 3
~~~

T0 nằm trước S; T1 đúng S được nhận; T5 đúng E bị loại. T2 chỉ được cộng một lần. Bài không xây sổ khử trùng toàn lịch sử hoặc xử lý các phiên bản sửa giao dịch xuyên nhiều ngày.

## 3. Đồ thị TaskFlow

~~~mermaid
flowchart LR
    E["extract_transactions"] --> S["summarize_transactions"]
    S --> V["validate_summary"]
    V --> P["publish_summary"]
~~~

| Task | Đầu vào | Kết quả trả về |
|---|---|---|
| extract_transactions | Khoảng dữ liệu từ context và CSV của lab | Envelope nhỏ chứa các dòng đã chọn, hash nguồn và S,E |
| summarize_transactions | Envelope đã chọn kỳ | Tổng theo currency và các chỉ số kiểm kê |
| validate_summary | Payload kết quả | Payload đã qua kiểm tra cấu trúc và đối soát nội bộ |
| publish_summary | Payload được chấp nhận | Tham chiếu file snapshot và hash đầu ra |

TaskFlow dùng giá trị trả về của task để tạo quan hệ với task tiêu thụ nó. Khi khai báo result=extract_transactions(), Airflow tạo đối tượng đại diện đầu ra, không đọc CSV ngay lúc import DAG. [Hướng dẫn TaskFlow Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/tutorial/taskflow.html).

Fixture rất nhỏ nên bài truyền các dòng đã chọn qua XCom. Với dữ liệu lớn, task đọc nên ghi artifact vào kho dùng chung và chỉ trả manifest/reference. XCom được thiết kế cho lượng dữ liệu nhỏ, không phải đường truyền DataFrame lớn. [XCom Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/core-concepts/xcoms.html).

## 4. Tạo file DAG: phần import, hàm hỗ trợ và hai task đầu

Lưu các khối mã ở phần 4 và phần 5 **liên tiếp trong cùng file** dags/daily_transactions.py. Không chạy chúng từng khối trong REPL; các phần dùng chung hàm và biến.

Không có thao tác đọc CSV, tạo thư mục đầu ra hay chạy task ở mức import. Các hàm hỗ trợ chỉ được gọi khi task thực thi hoặc khi chạy file làm chương trình kiểm thử.

~~~python
import csv
import hashlib
import io
import json
import logging
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pendulum

from airflow.decorators import dag, task
from airflow.exceptions import AirflowFailException
from airflow.operators.python import get_current_context
from airflow.timetables.interval import CronDataIntervalTimetable


LOGGER = logging.getLogger(__name__)
DAG_ID = "lab_daily_transactions"
LOGIC_VERSION = "transactions_v1"
COLUMNS = [
    "event_id",
    "event_at",
    "status",
    "currency",
    "amount_minor",
]


def _lab_home():
    # Evaluated only when called, not during DAG import.
    return Path(os.environ["AIRFLOW_HOME"])


def _parse_timestamp(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.utcoffset() is None:
        raise ValueError("event_at requires a timezone")
    return parsed.astimezone(timezone.utc)


def _utc_iso(value):
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _normalize_transaction(row):
    if set(row) != set(COLUMNS) or any(row[key] is None for key in COLUMNS):
        raise ValueError("Invalid CSV row shape")

    event_id = row["event_id"].strip()
    status = row["status"].strip()
    currency = row["currency"].strip()
    amount_text = row["amount_minor"].strip()

    if not event_id:
        raise ValueError("Missing event_id")
    if status not in {"paid", "cancelled"}:
        raise ValueError("Unsupported status")
    if currency not in {"USD", "EUR"}:
        raise ValueError("Unsupported currency")
    if re.fullmatch(r"[0-9]+", amount_text) is None:
        raise ValueError("amount_minor must be a non-negative integer")

    event_at = _parse_timestamp(row["event_at"].strip())

    return {
        "event_id": event_id,
        "event_at": _utc_iso(event_at),
        "status": status,
        "currency": currency,
        "amount_minor": int(amount_text),
    }


def _write_snapshot(target, payload):
    # Local filesystem lab: atomic replacement of a single file.
    target.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        indent=2,
    ) + "\n"

    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=target.parent,
            prefix=".summary-",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary_path = Path(handle.name)
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())

        os.replace(temporary_path, target)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()

    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dag(
    dag_id=DAG_ID,
    start_date=pendulum.datetime(2024, 1, 10, tz="UTC"),
    schedule=CronDataIntervalTimetable("0 0 * * *", timezone="UTC"),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 0},
    tags=["lab", "taskflow", "transactions"],
)
def daily_transactions():

    @task(multiple_outputs=False)
    def extract_transactions():
        context = get_current_context()
        start = context["data_interval_start"].in_timezone("UTC")
        end = context["data_interval_end"].in_timezone("UTC")

        if start != start.start_of("day") or end != start.add(days=1):
            raise AirflowFailException("Expected one complete UTC day")

        source = _lab_home() / "lab_data" / "transactions.csv"
        raw = source.read_bytes()

        try:
            reader = csv.DictReader(
                io.StringIO(raw.decode("utf-8-sig"), newline="")
            )
            if reader.fieldnames != COLUMNS:
                raise ValueError("Unexpected CSV header")

            records = [
                _normalize_transaction(row)
                for row in reader
            ]
        except (ValueError, UnicodeError, csv.Error) as exc:
            raise AirflowFailException(str(exc)) from exc

        selected = [
            row for row in records
            if start <= _parse_timestamp(row["event_at"]) < end
        ]

        if not selected:
            raise AirflowFailException(
                "No rows selected; check the lab interval and fixture"
            )

        LOGGER.info(
            "Selected %s of %s rows for [%s, %s), run_id=%s",
            len(selected),
            len(records),
            _utc_iso(start),
            _utc_iso(end),
            context["run_id"],
        )

        return {
            "partition": start.date().isoformat(),
            "interval_start": _utc_iso(start),
            "interval_end_exclusive": _utc_iso(end),
            "source_sha256": hashlib.sha256(raw).hexdigest(),
            "source_rows": len(records),
            "rows": selected,
        }

    @task(multiple_outputs=False)
    def summarize_transactions(extracted):
        unique = {}
        duplicate_rows = 0

        for row in extracted["rows"]:
            event_id = row["event_id"]
            if event_id in unique:
                if unique[event_id] != row:
                    raise AirflowFailException(
                        f"Conflicting event_id in selected day: {event_id}"
                    )
                duplicate_rows += 1
                continue
            unique[event_id] = row

        groups = {}
        paid_rows = 0
        excluded_status_rows = 0

        for row in unique.values():
            if row["status"] != "paid":
                excluded_status_rows += 1
                continue

            paid_rows += 1
            currency = row["currency"]
            group = groups.setdefault(
                currency,
                {
                    "currency": currency,
                    "transaction_count": 0,
                    "total_minor": 0,
                },
            )
            group["transaction_count"] += 1
            group["total_minor"] += row["amount_minor"]

        return {
            "partition": extracted["partition"],
            "interval_start": extracted["interval_start"],
            "interval_end_exclusive": extracted["interval_end_exclusive"],
            "source_sha256": extracted["source_sha256"],
            "logic_version": LOGIC_VERSION,
            "stats": {
                "source_rows": extracted["source_rows"],
                "selected_rows": len(extracted["rows"]),
                "duplicate_rows": duplicate_rows,
                "unique_rows": len(unique),
                "excluded_status_rows": excluded_status_rows,
                "paid_rows": paid_rows,
            },
            "summary": [groups[key] for key in sorted(groups)],
        }
~~~

multiple_outputs=False giữ mỗi dictionary như một kết quả return_value, thay vì tự tách thành nhiều khóa đầu ra. Cả bốn task vẫn có thể truyền object nhỏ nối tiếp nhau.

extract_transactions parse và kiểm tra schema của toàn CSV, sau đó chọn ngày. summarize_transactions kiểm tra xung đột ID trong ngày đã chọn; nó không đối soát ID giữa các ngày. Sự phân công này cần được giữ đúng khi giải thích phạm vi kiểm thử.

CSV được đọc một lần thành bytes trong một lần thực thi extract, và hash áp dụng cho chính bytes đó. Giữ fixture không đổi giữa các lần thử đối chiếu. Hash giúp nhận diện nội dung nguồn đã đọc; nó chưa tự tạo cơ chế snapshot nguồn bất biến cho hệ thống sản xuất.

## 5. Hoàn thiện file DAG: kiểm tra, ghi snapshot và điểm chạy thử

Dán tiếp khối này ngay sau phần 4. Hai hàm validate_summary và publish_summary vẫn nằm trong thân daily_transactions, nên giữ đúng thụt lề.

~~~python
    @task(multiple_outputs=False)
    def validate_summary(payload):
        stats = payload["stats"]
        stat_names = {
            "source_rows",
            "selected_rows",
            "duplicate_rows",
            "unique_rows",
            "excluded_status_rows",
            "paid_rows",
        }

        if set(stats) != stat_names:
            raise AirflowFailException("Unexpected stats schema")
        if any(type(value) is not int or value < 0 for value in stats.values()):
            raise AirflowFailException("Invalid non-negative row count")
        if not 0 < stats["selected_rows"] <= stats["source_rows"]:
            raise AirflowFailException("Invalid selected/source row counts")
        if (
            stats["selected_rows"]
            != stats["unique_rows"] + stats["duplicate_rows"]
        ):
            raise AirflowFailException("Deduplication counts do not reconcile")
        if (
            stats["unique_rows"]
            != stats["paid_rows"] + stats["excluded_status_rows"]
        ):
            raise AirflowFailException("Status counts do not reconcile")

        start = _parse_timestamp(payload["interval_start"])
        end = _parse_timestamp(payload["interval_end_exclusive"])
        if start >= end or payload["partition"] != start.date().isoformat():
            raise AirflowFailException("Invalid output interval/partition")
        if re.fullmatch(r"[0-9a-f]{64}", payload["source_sha256"]) is None:
            raise AirflowFailException("Invalid source fingerprint")

        summary = payload["summary"]
        if not isinstance(summary, list):
            raise AirflowFailException("summary must be a list")

        currencies = set()
        transaction_count = 0

        for group in summary:
            if set(group) != {"currency", "transaction_count", "total_minor"}:
                raise AirflowFailException("Unexpected summary schema")
            if group["currency"] not in {"USD", "EUR"}:
                raise AirflowFailException("Unsupported summary currency")
            if group["currency"] in currencies:
                raise AirflowFailException("Duplicate currency group")
            if (
                type(group["transaction_count"]) is not int
                or group["transaction_count"] <= 0
                or type(group["total_minor"]) is not int
                or group["total_minor"] < 0
            ):
                raise AirflowFailException("Invalid count/amount in summary")

            currencies.add(group["currency"])
            transaction_count += group["transaction_count"]

        if transaction_count != stats["paid_rows"]:
            raise AirflowFailException("Summary counts do not reconcile")

        LOGGER.info("Summary checks passed for %s", payload["partition"])
        return payload

    @task(multiple_outputs=False)
    def publish_summary(validated):
        target = (
            _lab_home()
            / "lab_output"
            / f"dt={validated['partition']}"
            / "summary.json"
        )
        output_sha256 = _write_snapshot(target, validated)

        LOGGER.info(
            "Published partition=%s path=%s sha256=%s",
            validated["partition"],
            target,
            output_sha256,
        )

        return {
            "partition": validated["partition"],
            "path": str(target),
            "sha256": output_sha256,
        }

    extracted = extract_transactions()
    summarized = summarize_transactions(extracted)
    validated = validate_summary(summarized)
    publish_summary(validated)


dag = daily_transactions()


if __name__ == "__main__":
    # For this timetable, the manual test at Jan 11 selects Jan 10.
    run = dag.test(
        execution_date=pendulum.datetime(2024, 1, 11, tz="UTC"),
    )

    if run.state != "success":
        raise SystemExit(f"LAB_RUN_FAILED: state={run.state}")

    expected_start = pendulum.datetime(2024, 1, 10, tz="UTC")
    expected_end = pendulum.datetime(2024, 1, 11, tz="UTC")

    if (
        run.data_interval_start != expected_start
        or run.data_interval_end != expected_end
    ):
        raise SystemExit("LAB_INTERVAL_MISMATCH")

    target = (
        _lab_home()
        / "lab_output"
        / "dt=2024-01-10"
        / "summary.json"
    )
    result = json.loads(target.read_text(encoding="utf-8"))

    expected_stats = {
        "source_rows": 7,
        "selected_rows": 5,
        "duplicate_rows": 1,
        "unique_rows": 4,
        "excluded_status_rows": 1,
        "paid_rows": 3,
    }
    expected_summary = [
        {
            "currency": "EUR",
            "transaction_count": 1,
            "total_minor": 2000,
        },
        {
            "currency": "USD",
            "transaction_count": 2,
            "total_minor": 7000,
        },
    ]

    if result["stats"] != expected_stats:
        raise SystemExit("LAB_STATS_MISMATCH")
    if result["summary"] != expected_summary:
        raise SystemExit("LAB_SUMMARY_MISMATCH")
    if (
        result["interval_start"] != "2024-01-10T00:00:00Z"
        or result["interval_end_exclusive"] != "2024-01-11T00:00:00Z"
        or result["partition"] != "2024-01-10"
        or result["logic_version"] != LOGIC_VERSION
    ):
        raise SystemExit("LAB_OUTPUT_METADATA_MISMATCH")

    print("LAB_RUN_OK")
    print(json.dumps(result["summary"], ensure_ascii=False))
    print(f"OUTPUT_PATH={target}")
~~~

Các dòng expected_stats và expected_summary trong main là **oracle của fixture lab**, không phải quy tắc chất lượng hardcode cho dữ liệu kinh doanh thật. Task validate_summary kiểm tra cấu trúc, kiểu dữ liệu và quan hệ kiểm kê; phép đối chiếu fixture ở main kiểm tra đáp án nghiệp vụ cụ thể.

Một công thức tổng sai vẫn có thể vượt một số kiểm tra nội bộ nếu các count còn khớp. Vì vậy cần cả đáp án độc lập cho fixture, không tuyên bố validation tổng quát đã chứng minh mọi số tiền đúng.

### Vì sao ngày thử là ngày 11?

Trong Airflow 2.10.5, dag.test() tạo ngữ cảnh chạy thử theo cách suy ra manual data interval của timetable. Với CronDataIntervalTimetable ngày UTC, mốc 2024-01-11 00:00 dẫn đến khoảng ngày hoàn tất liền trước: [ngày 10 00:00, ngày 11 00:00). Bài kiểm tra lại hai giới hạn thay vì suy từ tên tham số execution_date. [Mã dag.test() Airflow 2.10.5](https://github.com/apache/airflow/blob/2.10.5/airflow/models/dag.py), [suy ra manual interval của timetable](https://github.com/apache/airflow/blob/2.10.5/airflow/timetables/interval.py).

Không thay mốc này bằng ngày 10 chỉ vì muốn thử dữ liệu ngày 10: với thiết lập đang dùng, bạn có thể nhận khoảng ngày 9. Scheduled run và manual/test run không nên được suy ngữ nghĩa chỉ từ một nhãn ngày.

### Giao thức ghi chỉ dành cho lab cục bộ

_write_snapshot ghi file tạm cùng thư mục rồi dùng os.replace để thay một file snapshot. Ghi lại cùng payload vào cùng đường dẫn không cộng thêm giao dịch; không có append.

Điều này không cung cấp transaction cho nhiều bảng, kiểm soát hai writer phân tán hoặc công bố nguyên tử cả một dataset lớn. max_active_runs=1 hạn chế các run của DAG này theo cơ chế điều phối, nhưng không ngăn mọi chương trình bên ngoài cùng ghi một file.

Đầu ra cố ý không chứa giờ hiện tại hay attempt_id để cùng fixture, logic và khoảng dữ liệu có thể cho nội dung JSON ổn định giữa hai lần thử. run_id vẫn được ghi ở log để theo dõi thực thi.

## 6. Kiểm tra import và cấu trúc trước khi tạo fixture

Tại thời điểm này chưa cần tạo transactions.csv. Nếu import đòi phải có CSV, có thể code đã thực hiện I/O ở mức khai báo.

Chạy từ thư mục gốc lab, trong shell đã giữ các biến môi trường:

~~~bash
python - <<'PY'
from pathlib import Path

import pendulum

from airflow.models.dagbag import DagBag

dag_file = Path("dags/daily_transactions.py").resolve()
bag = DagBag(
    dag_folder=str(dag_file),
    include_examples=False,
    safe_mode=False,
)

assert not bag.import_errors, bag.import_errors
assert set(bag.dags) == {"lab_daily_transactions"}

dag = bag.dags["lab_daily_transactions"]
expected_tasks = {
    "extract_transactions",
    "summarize_transactions",
    "validate_summary",
    "publish_summary",
}
assert set(dag.task_ids) == expected_tasks

actual_edges = {
    (task.task_id, downstream_id)
    for task in dag.tasks
    for downstream_id in task.downstream_task_ids
}
expected_edges = {
    ("extract_transactions", "summarize_transactions"),
    ("summarize_transactions", "validate_summary"),
    ("validate_summary", "publish_summary"),
}
assert actual_edges == expected_edges
assert dag.catchup is False
assert dag.max_active_runs == 1

interval = dag.timetable.infer_manual_data_interval(
    run_after=pendulum.datetime(2024, 1, 11, tz="UTC"),
)
assert interval.start == pendulum.datetime(2024, 1, 10, tz="UTC")
assert interval.end == pendulum.datetime(2024, 1, 11, tz="UTC")

print("DAG_IMPORT_OK")
print(sorted(actual_edges))
print("TEST_INTERVAL_OK", interval.start, interval.end)
PY
~~~

DagBag nạp định nghĩa DAG từ file và cung cấp import_errors cùng tập DAG đã đọc. Nó giúp kiểm tra lỗi nạp, không phải bằng chứng các task đã xử lý dữ liệu. [API DagBag Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/_api/airflow/models/dagbag/index.html).

Kỳ vọng là không có import_errors, chỉ có một DAG, bốn task và đúng ba cạnh. Các dòng log Airflow có thể xuất hiện trước marker; không yêu cầu toàn bộ stdout giống hệt một mẫu ngắn.

Các assertion về interval kiểm tra timetable trực tiếp, chưa tạo một lần thực thi task. Bước này hữu ích để phát hiện chọn sai mốc ngày trước khi chạy code có thể ghi output.

### Vì sao kiểm tra import là một bước riêng?

Python compile được chỉ chứng minh cú pháp. Nạp qua DagBag còn có thể phát hiện thiếu module, lỗi decorator, task ID không hợp lệ, lỗi tạo đồ thị hoặc các vấn đề khi Airflow đọc file.

Trong khi đó, một file nạp được vẫn có thể đọc sai đường dẫn khi task chạy, tính sai amount hoặc ghi sai kỳ. Không gọi kiểm tra import là “pipeline đã PASS toàn bộ”.

Giữ I/O và tính toán nặng bên trong task giúp Airflow đọc định nghĩa mà không truy vấn dữ liệu ở mỗi lần parse. [Thực hành về top-level code Airflow 2.10.5](https://airflow.apache.org/docs/apache-airflow/2.10.5/best-practices.html#top-level-python-code).

## 7. Tạo fixture CSV và tự tính đáp án

Sau khi import đạt, tạo dữ liệu trong thư mục lab:

~~~bash
mkdir -p "$AIRFLOW_HOME/lab_data"

cat > "$AIRFLOW_HOME/lab_data/transactions.csv" <<'CSV'
event_id,event_at,status,currency,amount_minor
T0,2024-01-09T23:59:59Z,paid,USD,999
T1,2024-01-10T00:00:00Z,paid,USD,3000
T2,2024-01-10T12:00:00Z,paid,USD,4000
T2,2024-01-10T12:00:00Z,paid,USD,4000
T3,2024-01-10T15:00:00Z,cancelled,USD,5000
T4,2024-01-10T23:59:59Z,paid,EUR,2000
T5,2024-01-11T00:00:00Z,paid,USD,900
CSV
~~~

Giữ đúng tên cột và thứ tự header vì extract kiểm tra schema theo fixture. Trước khi chạy, tự gạch T0 và T5 do ngoài kỳ, gộp hai bản T2, rồi loại T3 khỏi tổng vì cancelled.

Kiểm kê ngày:

~~~text
5 dòng được chọn
= 4 giao dịch duy nhất + 1 dòng bản sao

4 giao dịch duy nhất
= 3 paid + 1 cancelled

3 paid
= 2 USD + 1 EUR
~~~

Tổng tiền USD là 3000+4000=7000; EUR là 2000. Không cộng 7000 và 2000 rồi gắn nhãn một đồng tiền vì bài không có tỷ giá.

### Hash nguồn ghi nhận điều gì?

source_sha256 trong payload phụ thuộc bytes của file, bao gồm cách xuống dòng. Nếu cùng dữ liệu được lưu với CRLF thay vì LF, hash có thể khác dù các dòng parse ra tương đương.

Bài so hash để biết chính file đầu vào của lần chạy. Không cung cấp một hash cố định để buộc mọi trình soạn thảo tạo cùng bytes. Phép thử chạy lặp chỉ yêu cầu file không đổi giữa hai lần.

## 8. Chạy thử toàn DAG

Chạy:

~~~bash
python dags/daily_transactions.py
~~~

Khối main gọi dag.test() rồi kiểm tra trạng thái run, khoảng dữ liệu và nội dung file. Nếu mọi điều kiện đạt, các dòng cuối có dạng:

~~~text
LAB_RUN_OK
[{"currency": "EUR", "transaction_count": 1, "total_minor": 2000}, {"currency": "USD", "transaction_count": 2, "total_minor": 7000}]
OUTPUT_PATH=<AIRFLOW_HOME của lab>/lab_output/dt=2024-01-10/summary.json
~~~

Đây là **kỳ vọng đầu ra**, không phải log đã chạy trong bài. Giá trị đường dẫn tuyệt đối tùy thư mục lab của bạn.

Để xem đầy đủ JSON:

~~~bash
python -m json.tool "$AIRFLOW_HOME/lab_output/dt=2024-01-10/summary.json"
~~~

Đối chiếu đồng thời:

| Bằng chứng | Giá trị cần thấy |
|---|---|
| Trạng thái DagRun thử | success |
| Các task | Bốn task đều thực thi và thành công |
| Khoảng run | [2024-01-10 00:00Z, 2024-01-11 00:00Z) |
| Phân vùng JSON | 2024-01-10 |
| source_rows / selected_rows | 7 / 5 |
| duplicate_rows / unique_rows | 1 / 4 |
| excluded_status_rows / paid_rows | 1 / 3 |
| EUR | transaction_count=1, total_minor=2000 |
| USD | transaction_count=2, total_minor=7000 |
| Dấu nguồn và logic | source_sha256 có 64 ký tự hex, logic_version=transactions_v1 |

Không chỉ kiểm tra file tồn tại. Nó có thể là file của lần chạy cũ, hoặc đúng tên ngày nhưng có nội dung sai. Khối main đọc và đối chiếu chính payload để tránh kết luận chỉ từ một trạng thái xanh.

dag.test() ghi metadata trong database lab và có thể clear/rerun các task instance ứng với lần test đó. Thực hiện trên môi trường đã được tách ở phần 1; không dùng đường database sản xuất để thử một ví dụ có thao tác ghi.

## 9. Gọi lại cùng fixture và kiểm tra không cộng lặp

Sau lần chạy đầu thành công, giữ nguyên CSV và code. Chạy phép kiểm tra sau:

~~~bash
python - <<'PY'
import hashlib
import os
import subprocess
import sys
from pathlib import Path

target = (
    Path(os.environ["AIRFLOW_HOME"])
    / "lab_output"
    / "dt=2024-01-10"
    / "summary.json"
)

before = hashlib.sha256(target.read_bytes()).hexdigest()

subprocess.run(
    [sys.executable, "dags/daily_transactions.py"],
    check=True,
)

after = hashlib.sha256(target.read_bytes()).hexdigest()
assert before == after, (before, after)
print("LAB_REPLAY_OK", after)
PY
~~~

Bước này thực thi DAG thêm một lần. Kỳ vọng snapshot vẫn có hai nhóm với EUR=2000, USD=7000; hash JSON không đổi trong cùng môi trường nếu nguồn và logic không đổi.

LAB_REPLAY_OK chỉ chứng minh phạm vi local của fixture này: cùng đầu vào, khoảng và code tạo cùng nội dung, phép ghi thay snapshot không cộng nối. Nó chưa chứng minh xử lý đúng mọi sự cố giữa hai hệ thống hoặc chống writer cạnh tranh.

Nếu bạn đổi fixture hoặc logic, trước hết cập nhật đáp án của ca thử tương ứng. Hash khác trong trường hợp đó chưa phải lỗi idempotency.

## 10. Thử lỗi có kiểm soát

Thực hiện mỗi ca trên một bản fixture lab riêng hoặc khôi phục fixture chuẩn trước ca tiếp theo. Không cộng mọi thay đổi vào cùng CSV rồi chỉ quan sát lỗi đầu tiên.

| Ca | Thay đổi có chủ đích | Kỳ vọng |
|---|---|---|
| F1 — Header sai | Đổi amount_minor thành amount | extract_transactions thất bại do schema |
| F2 — Timestamp thiếu timezone | Bỏ Z của một dòng event_at | extract_transactions thất bại |
| F3 — Amount sai | Đổi amount_minor của T1 thành -1 hoặc 30.50 | extract_transactions thất bại |
| F4 — ID xung đột trong ngày | Đổi amount của một bản T2 thành 4500 | summarize_transactions thất bại, không gọi publish cho candidate đó |
| F5 — Chọn sai ngày thử | Đổi mốc test để timetable suy ra một ngày khác | Assertion interval/fixture không đạt; không có LAB_RUN_OK |
| F6 — Bản sao nguyên vẹn mới | Thêm một bản T1 giống hệt | Tổng nghiệp vụ không đổi; kiểm kê nguồn/bản sao đổi |
| F7 — Công thức bị sửa sai | Cố ý cộng amount thêm 100 trong summarize | Oracle kết quả fixture ở main phát hiện sai tổng |
| F8 — Thiếu CSV | Chạy khi đường source không có file | Import vẫn có thể đạt; extract lỗi khi thực thi |

F6 là một fixture khác: expected_stats ở main phải đổi để phản ánh source_rows=8, selected_rows=6, duplicate_rows=2; unique_rows=4, excluded_status_rows=1, paid_rows=3 vẫn giữ nguyên. Tổng EUR/USD không đổi. Hash nguồn thay vì bytes CSV đã đổi, nên không dùng phép so hash đầu ra với fixture cũ để kết luận lỗi.

F7 cho thấy giới hạn của validation nội bộ: số dòng có thể khớp trong khi công thức số tiền sai. Main của lab có đáp án độc lập để bắt lỗi này; trên sản phẩm thật cần chiến lược kiểm tra nghiệp vụ và đối soát phù hợp trước khi công bố.

### Khi một ca lỗi vẫn thấy summary.json

Nếu trước đó đã có một lần thành công, file cũ có thể vẫn còn. Một ca thất bại trước publish không có nghĩa file đó tự biến mất.

Cần đối chiếu trạng thái lần chạy, source_sha256, khoảng dữ liệu và nội dung kết quả. “File tồn tại” chưa chứng minh ca mới đã xuất bản thành công.

Với F5, do thay mốc test có thể làm DAG xử lý một ngày khác trước khi main kiểm tra interval, chỉ thực hiện trong vùng output lab. Kiểm tra suy ra timetable ở phần 6 trước khi gọi dag.test giúp tránh nhầm kỳ.

Khôi phục code và fixture chuẩn rồi chạy lại cả kiểm tra import và lần thử nền. Đừng đánh dấu task success để che ca lỗi đang được dùng để kiểm tra.

## 11. Chẩn đoán khi kết quả không đạt

| Biểu hiện | Kiểm tra đầu tiên | Hướng xử lý |
|---|---|---|
| ModuleNotFoundError: airflow | Python hiện tại và virtualenv | Kích hoạt đúng môi trường, xem lại bước cài ghim phiên bản |
| Import lỗi với một API | Airflow version và đường import | Đối chiếu đúng tài liệu 2.10.5, không trộn ví dụ Airflow khác |
| DagBag không có DAG | Tên file, lỗi import, biến dag ở mức module | Giữ dag = daily_transactions() ngoài main |
| Metadata DB chưa có bảng | AIRFLOW_HOME và cấu hình DB | Chạy migrate trong đúng môi trường lab |
| FileNotFoundError khi extract | AIRFLOW_HOME và fixture path thực tế | Tạo CSV tại lab_data của chính môi trường đang chạy |
| No rows selected | Data interval thực của run và timestamp CSV | Kiểm tra mốc ngày 11 cho test ngày 10 |
| Deduplication conflict | Hai dòng cùng ID khác nội dung | Xem contract và sửa fixture theo mục đích ca |
| LAB_STATS_MISMATCH | Số dòng và bản sao của fixture | Đếm độc lập; không sửa expected chỉ để bỏ lỗi |
| LAB_SUMMARY_MISMATCH | Filter paid, biên thời gian, khử trùng và currency | So từng giao dịch với bảng đáp án |
| Output path ở nơi không mong đợi | Biến môi trường và filesystem của container/WSL | Dùng cùng môi trường cho tạo fixture, test và đọc output |
| Run success nhưng main báo sai | Oracle dữ liệu hoặc metadata chưa khớp | Xem cả file kết quả, không chỉ trạng thái run |

Đọc log của task đầu tiên thất bại trước khi xử lý task downstream bị chặn. Không nhất thiết có bốn lỗi độc lập chỉ vì nhiều task không hoàn thành.

Trong lab không có secret hay kết nối nguồn, nên không cần đưa token vào log để chẩn đoán. Khi chuyển sang nguồn thật, dùng tham chiếu kết nối và log metadata cần thiết thay vì nội dung thông tin xác thực.

## 12. Kết quả thử cho biết gì và chưa cho biết gì?

| Mức kiểm tra | Bằng chứng nhận được |
|---|---|
| Nạp DagBag | File được Airflow nạp, có đúng DAG/task/cạnh theo bài |
| Kiểm tra timetable | Mốc test đã chọn sinh đúng khoảng mục tiêu |
| Chạy dag.test với fixture | Code task thực thi cục bộ và đạt oracle trong môi trường đã chuẩn bị |
| Đọc JSON và kiểm kê | Output đúng kỳ, schema, count và tổng tiền cho tập dữ liệu đã cho |
| Chạy lặp fixture | Snapshot không bị cộng nối trong đường ghi local của bài |

Các mức này chưa kiểm tra:

- Scheduler thực sự tạo run theo lịch, độ trễ hàng đợi hoặc giao diện vận hành.
- Môi trường executor nhiều worker và quyền truy cập dữ liệu dùng chung.
- Tải lớn, chi phí, giới hạn bộ nhớ và số bản ghi lớn trong XCom.
- Lỗi mạng, phục hồi commit giữa nhiều hệ thống hoặc hai writer cùng phân vùng.
- Dữ liệu đến muộn, sửa giao dịch theo version và khử trùng toàn lịch sử.

Khi mở rộng sang kho dữ liệu/lakehouse, thay file local bằng adapter đọc/ghi phù hợp. Giữ khoảng dữ liệu tường minh, manifest đầu vào và giao thức commit có thể xác nhận lại; không giữ giả định rằng đường dẫn trên một worker có thể được worker khác đọc.

Khi thêm Spark hoặc dbt, task cần theo dõi công việc tới lúc kết thúc và output hoàn tất, không chỉ tới lúc nộp lệnh. Các kiểm tra import và fixture nhỏ vẫn có ích nhưng cần thêm kiểm thử tích hợp cho bộ máy được chọn.

## 13. Câu hỏi tự đối chiếu

1. Tại sao DagBag import đạt khi transactions.csv chưa tồn tại lại là một dấu hiệu tốt trong bài này?
2. T1 đúng 00:00 ngày 10 và T5 đúng 00:00 ngày 11 được xử lý khác nhau thế nào?
3. Nếu đổi lời gọi TaskFlow thành gọi trực tiếp một hàm đọc CSV ở mức module, bước nào có thể bắt đầu đọc nguồn quá sớm?
4. Vì sao run test dùng ngày 11 trong khi phân vùng kết quả là ngày 10?
5. Bảy dòng nguồn vì sao chỉ có ba giao dịch paid duy nhất thuộc kỳ?
6. Có thể dùng một tổng 9000 minor để đại diện doanh thu toàn bộ không?
7. Chạy lại không đổi tổng đã đủ chứng minh exactly-once đầu cuối chưa?
8. File JSON từ lần trước còn tồn tại khi ca F4 thất bại có làm ca F4 thành công không?

### Tự đối chiếu

1. File định nghĩa chỉ tạo cấu trúc và task; đọc nguồn nằm ở runtime. Nó giúp scheduler nạp DAG mà không phụ thuộc dữ liệu nguồn tại thời điểm parse.
2. T1 nằm đúng S nên được chọn. T5 đúng E nên thuộc kỳ tiếp theo và bị loại khỏi ngày 10.
3. Airflow đọc file DAG sẽ chạy mã top-level. Vì thế cần giữ I/O bên trong hàm task và không gọi nó như hàm thông thường lúc khai báo.
4. dag.test của phiên bản và timetable đã chọn suy ra manual interval hoàn tất liền trước mốc test. Assertion kiểm tra lại [ngày 10,ngày 11).
5. T0 và T5 ngoài kỳ; T2 có một bản sao; T3 cancelled. Còn T1, T2 và T4 là ba giao dịch paid duy nhất.
6. Không. 7000 USD minor và 2000 EUR minor là hai đồng tiền khác nhau, chưa có tỷ giá.
7. Chưa. Đây là phép kiểm tra đường local cho cùng fixture, không bao phủ source/sink phân tán, concurrency và lỗi commit.
8. Không. Nó là output cũ. Phải dùng trạng thái lần chạy và metadata/nội dung để xác minh có bản mới hợp lệ hay không.

Một bài thực hành được ghi nhận đạt cần có cả bằng chứng import đúng đồ thị và bằng chứng lần chạy tạo đúng dữ liệu. Khi hai mức kiểm tra được giữ riêng, lỗi nạp DAG, sai khoảng ngày và sai phép tính sẽ dễ xác định hơn trước khi mở rộng pipeline vào môi trường dữ liệu thật.
