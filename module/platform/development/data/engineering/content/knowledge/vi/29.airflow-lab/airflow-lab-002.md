# Dùng data interval để chọn khoảng dữ liệu và đường dẫn đầu ra, không phụ thuộc thời điểm task thực chạy

## 1. Mục tiêu của bài thực hành

Một task xử lý dữ liệu ngày 01 có thể thực sự chạy vào ngày 02, bị xếp hàng đến ngày 03 hoặc được chạy lại nhiều tuần sau. Nếu task lấy “ngày hiện tại trừ một” để chọn dữ liệu, những lần thực thi đó sẽ xử lý các khoảng khác nhau dù thuộc cùng một ý định công việc.

Trong bài, mỗi lần chạy nhận một khoảng dữ liệu từ Airflow:

```text
[data_interval_start, data_interval_end)
```

Task dùng chính khoảng đó để lọc bản ghi, tạo khóa partition và xác định đường dẫn đầu ra. Thời điểm thực thi chỉ phục vụ quan sát vận hành.

Sau khi tự thực hành, người học có thể chứng minh:

- Hai khoảng ngày liên tiếp không cộng trùng bản ghi tại biên.
- Chạy muộn vẫn chọn đúng khoảng được gán cho run.
- Chạy lại cùng khoảng với cùng code và dữ liệu tạo cùng nội dung và đường dẫn kết quả.
- Backfill lịch sử không dùng ngày hiện tại để suy phạm vi.
- Run ID, logical date, data interval và thời điểm worker chạy có vai trò khác nhau.
- Đường dẫn ổn định chưa đủ bảo đảm dữ liệu bất biến nếu nguồn hoặc code thay đổi.

Bài dùng Airflow **3.4.1** làm mốc API và hướng dẫn giao diện. Mã là nội dung để người học tự chạy trong môi trường lab; kết quả kỳ vọng không phải bằng chứng một môi trường Airflow đã được thực thi khi soạn tài liệu.

## 2. Bốn loại thời gian không nên trộn lẫn

| Giá trị | Ý nghĩa trong bài | Dùng để chọn dữ liệu? |
|---|---|---|
| `data_interval_start/end` | Khoảng dữ liệu mà run được gán theo timetable | Có |
| `logical_date` | Định danh thời gian của run theo ngữ nghĩa timetable | Không dùng thay hai biên một cách ngầm định |
| `run_id` | Định danh một DagRun | Dùng truy vết, không làm partition nghiệp vụ mặc định |
| Thời điểm thực thi | Lúc task/attempt thực sự được worker chạy | Chỉ dùng vận hành và audit trong lab |

Tài liệu Airflow khuyến nghị dùng `data_interval_start` và `data_interval_end` khi cần cắt dữ liệu theo timestamp. `ds` là chuỗi ngày được suy từ logical date, không chứa đầy đủ hai biên. [Tham chiếu template Airflow 3.4.1](https://airflow.apache.org/docs/apache-airflow/3.4.1/templates-ref.html).

Ví dụ cùng một run:

```text
data interval:  [2025-04-01T00:00:00Z, 2025-04-02T00:00:00Z)
đủ điều kiện lên lịch thông thường: sau khi khoảng kết thúc
task thực chạy: 2025-04-05T09:17:00Z
```

Task vẫn xử lý dữ liệu ngày 01/04 UTC. Không đổi thành ngày 04/04 chỉ vì `now() - 1 day` tại thời điểm chạy cho ra ngày đó.

Một task retry và một DagRun mới có thể khác định danh vận hành. Nếu cùng xử lý một partition/code/snapshot theo cùng chính sách, đầu ra nghiệp vụ có thể vẫn phải cùng một khóa ổn định.

## 3. Chốt timetable trước khi nói “một run xử lý một ngày”

Data interval được timetable xác định. Trong Airflow 3, một bare cron string như `schedule="@daily"` có thể dùng trigger timetable theo cấu hình mặc định, tạo khoảng có hai biên bằng nhau. Nếu cần khoảng ngày liền nhau, phải chọn timetable phù hợp thay vì suy từ tên `@daily`. [Tài liệu Airflow 3.4.1 về DagRun và data interval](https://airflow.apache.org/docs/apache-airflow/3.4.1/core-concepts/dag-run.html).

Lab chốt rõ:

```python
from airflow.sdk import CronDataIntervalTimetable

schedule = CronDataIntervalTimetable("0 0 * * *", timezone="UTC")
```

Với timetable này, hai khoảng cần thực hành là:

| Khoảng | Bắt đầu | Kết thúc, loại trừ |
|---|---|---|
| D1 | 2025-04-01 00:00:00 UTC | 2025-04-02 00:00:00 UTC |
| D2 | 2025-04-02 00:00:00 UTC | 2025-04-03 00:00:00 UTC |

Lịch mỗi ngày lúc 00:00 tạo nhịp biên. Run của D1 thông thường chỉ được lên lịch sau khi D1 kết thúc, nhưng không có bảo đảm task bắt đầu đúng lúc 00:00. Scheduler, queue và hạ tầng thực thi còn ảnh hưởng thời điểm bắt đầu.

Timetable trigger, timetable data interval và các lịch tùy biến có thể cho khoảng khác nhau. Một số timetable trigger có tham số interval riêng; vì vậy không suy rằng mọi trigger timetable luôn có khoảng rỗng trong mọi cấu hình. [Tài liệu Airflow 3.4.1 về timetables](https://airflow.apache.org/docs/apache-airflow/3.4.1/authoring-and-scheduling/timetable.html).

Lab kiểm tra khoảng khác rỗng và đúng ngày UTC trước khi xử lý. Nếu nhận sai khoảng, task thất bại có giải thích, không âm thầm đổi sang “hôm qua”.

## 4. Hợp đồng nửa kín: lấy đầu, bỏ cuối

Predicate đúng cho mỗi khoảng:

```text
data_interval_start <= event_at < data_interval_end
```

Tương đương SQL:

```sql
WHERE event_at >= :interval_start
  AND event_at <  :interval_end
```

Một bản ghi đúng tại `2025-04-02T00:00:00Z` thuộc D2, không thuộc D1.

| Timestamp | D1 | D2 |
|---|---|---|
| 2025-04-01 00:00:00Z | Có | Không |
| 2025-04-01 23:59:59.999999Z | Có | Không |
| 2025-04-02 00:00:00Z | Không | Có |
| 2025-04-02 12:00:00Z | Không | Có |
| 2025-04-03 00:00:00Z | Không | Không |

`BETWEEN start AND end` thường bao gồm cả hai biên trong SQL, nên có thể đếm một bản ghi ở biên hai lần khi xử lý hai khoảng liền nhau. Cũng không nên sửa bằng cách trừ một microsecond hoặc một giây khỏi end: độ chính xác timestamp có thể khác nhau giữa nguồn và hệ xử lý.

Với các khoảng liên tiếp A = [a,b), B = [b,c):

```text
A giao B = rỗng
A hợp B = [a,c)
```

Tính chất này làm việc chia partition và cộng các kết quả dễ đối chiếu hơn.

## 5. Fixture đủ để phát hiện lỗi ở biên

Bài tự đặt một snapshot nhỏ `orders-fixture-v1`. Tất cả thời điểm là UTC; amount là số nguyên không gán đơn vị tiền tệ.

```csv
event_id,event_at,amount
E0,2025-03-31T23:59:59Z,5
E1,2025-04-01T00:00:00Z,10
E2,2025-04-01T23:59:59.999999Z,20
E3,2025-04-02T00:00:00Z,30
E4,2025-04-02T12:00:00Z,40
E5,2025-04-03T00:00:00Z,50
```

Các bản ghi E0 và E5 là dữ liệu lân cận để kiểm tra việc loại trừ. Không phải mọi hàng trong fixture đều thuộc hai khoảng mục tiêu.

| Khoảng | Event ID | Số bản ghi | Tổng |
|---|---|---:|---:|
| D1 | E1, E2 | 2 | 30 |
| D2 | E3, E4 | 2 | 70 |
| Hai khoảng | E1, E2, E3, E4 | 4 | 100 |
| Toàn fixture | E0–E5 | 6 | 155 |

Không cộng tổng toàn fixture rồi coi đó là kết quả hai ngày. Snapshot nguồn và phạm vi xử lý là hai khái niệm riêng.

Fixture không có event ID trùng. Bài tập trung vào data interval, không cài đặt hợp đồng dedup production. Nếu nguồn thực có giao lại, cần quy tắc dedup riêng trước phép tổng.

## 6. Chuẩn bị môi trường lab

Môi trường cần có:

- Airflow 3.4.1 đã chạy, scheduler và DAG processor hoạt động.
- Python phù hợp với bản Airflow đang cài và dependency của chính môi trường đó.
- Một nơi triển khai DAG đã được cấu hình cho lab.
- Một filesystem dùng chung có thể đọc/ghi từ mọi worker thực thi các task.
- Một thư mục riêng cho lab, không dùng làm nơi công bố dữ liệu sản xuất.

Đặt biến môi trường `AIRFLOW_LAB_SHARED_ROOT` cho các worker thực thi task, chẳng hạn:

```text
AIRFLOW_LAB_SHARED_ROOT=/opt/airflow/lab-shared/data-interval
```

Đây là đường dẫn ví dụ trong container/Linux của môi trường Airflow, không phải đường dẫn đã được tạo sẵn trên máy người học. Với một máy đơn, có thể dùng thư mục tuyệt đối khác. Với nhiều worker/pod, cùng chuỗi đường dẫn phải trỏ đến **cùng dữ liệu dùng chung**, không chỉ là các thư mục riêng có tên giống nhau.

Airflow có thể chạy các task ở các máy khác nhau; truyền một đường dẫn filesystem cục bộ qua XCom không làm tệp tự xuất hiện ở worker sau. Bài dùng filesystem chung chỉ để thực hành. Trong nền tảng thực, có thể dùng object storage hoặc kho dữ liệu phù hợp. [Best practices Airflow về giao tiếp giữa task](https://airflow.apache.org/docs/apache-airflow/3.4.1/best-practices.html#communication).

Không cần tạo raw file riêng: DAG chứa nguyên fixture CSV để snapshot đầu vào luôn giống nhau trong lab. Việc đọc fixture diễn ra trong task. Không có truy vấn, đọc file hoặc ghi kết quả dữ liệu ở top level của module khi DAG được parse.

Các thao tác tạo file, backfill và replay ở phần sau dành cho môi trường lab do người học kiểm soát; chúng không phải lệnh đã được thực thi trong bài.

## 7. Thiết kế đường dẫn đầu ra từ cả hai biên

Lab dùng khóa interval tường minh:

```text
start=20250401T000000Z__end=20250402T000000Z
```

Các đường dẫn dưới root:

```text
staging/
  code=interval-lab-v1/
    start=20250401T000000Z__end=20250402T000000Z/
      selected.json

published/
  code=interval-lab-v1/
    start=20250401T000000Z__end=20250402T000000Z/
      result.json
```

Cùng khoảng và code version dẫn đến cùng đường dẫn, dù run vào ngày nào.

Dùng cả hai biên tránh giả định rằng một chuỗi ngày luôn đại diện duy nhất cho phạm vi. Nếu chuyển lịch từ ngày sang giờ hoặc dùng cửa sổ khác, cần phiên bản sản phẩm/lược đồ đường dẫn mới phù hợp; không ghi nhiều khoảng vào cùng `date=...` một cách ngầm định.

Trong bài, `code=interval-lab-v1` là nhãn quy ước đi cùng code cố định. Với triển khai thật, nhãn cần liên kết với artifact/commit/image thực sự được chạy.

Run ID và attempt có thể được ghi vào log/audit riêng. Không đưa thời điểm thực chạy hoặc try number vào đường dẫn `result.json` nếu mục tiêu là một kết quả ổn định cho khoảng này. Có thể dùng định danh attempt cho tệp staging tạm, rồi công bố đến khóa nghiệp vụ ổn định.

## 8. DAG hoàn chỉnh

Lưu nguyên khối sau thành `lab_data_interval_v1.py` trong nơi triển khai DAG của môi trường lab. Không tách các helper khỏi file nếu chưa cấu hình cách đóng gói module cho worker.

DAG gồm:

```text
plan_interval
    -> extract_interval
    -> publish_result
    -> verify_result
```

Chỉ descriptor nhỏ được truyền qua XCom. Tập bản ghi đã chọn và kết quả được lưu vào filesystem chung.

```python
from __future__ import annotations

import csv
from datetime import UTC, datetime, timedelta
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile

import pendulum

from airflow.sdk import (
    DAG,
    CronDataIntervalTimetable,
    get_current_context,
    task,
)


CODE_VERSION = "interval-lab-v1"
SOURCE_ID = "orders-fixture-v1"
SOURCE_CSV = """event_id,event_at,amount
E0,2025-03-31T23:59:59Z,5
E1,2025-04-01T00:00:00Z,10
E2,2025-04-01T23:59:59.999999Z,20
E3,2025-04-02T00:00:00Z,30
E4,2025-04-02T12:00:00Z,40
E5,2025-04-03T00:00:00Z,50
"""
EXPECTED = {
    "2025-04-01": {"ids": ["E1", "E2"], "count": 2, "total": 30},
    "2025-04-02": {"ids": ["E3", "E4"], "count": 2, "total": 70},
}


def parse_timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Timestamp must include an offset")
    return parsed.astimezone(UTC)


def utc_text(value: datetime) -> str:
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def canonical_bytes(payload: dict) -> bytes:
    text = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return (text + "\n").encode("utf-8")


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def write_json_replace(path: Path, payload: dict) -> str:
    # Lab requires a shared filesystem with suitable os.replace semantics.
    path.parent.mkdir(parents=True, exist_ok=True)
    content = canonical_bytes(payload)
    fd, temporary_name = tempfile.mkstemp(
        prefix=".interval-lab-tmp-",
        dir=str(path.parent),
    )
    temporary_path = Path(temporary_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_path, path)
    finally:
        temporary_path.unlink(missing_ok=True)
    return sha256_bytes(content)


def build_plan() -> dict:
    context = get_current_context()
    raw_start = context.get("data_interval_start")
    raw_end = context.get("data_interval_end")
    if raw_start is None or raw_end is None:
        raise ValueError("This lab requires a non-empty data interval")
    if (
        raw_start.tzinfo is None
        or raw_start.utcoffset() is None
        or raw_end.tzinfo is None
        or raw_end.utcoffset() is None
    ):
        raise ValueError("Interval boundaries must be timezone-aware")

    start = raw_start.astimezone(UTC)
    end = raw_end.astimezone(UTC)
    if start >= end:
        raise ValueError("Expected start < end; check the timetable")
    if (
        start.hour != 0
        or start.minute != 0
        or start.second != 0
        or start.microsecond != 0
        or end - start != timedelta(days=1)
    ):
        raise ValueError("This lab accepts one UTC day per interval")

    partition = start.strftime("%Y-%m-%d")
    if partition not in EXPECTED:
        raise ValueError(
            "Fixture supports only 2025-04-01 and 2025-04-02; "
            "create a bounded backfill instead of a current-date run"
        )

    root_value = os.environ.get("AIRFLOW_LAB_SHARED_ROOT")
    if not root_value:
        raise ValueError("Set AIRFLOW_LAB_SHARED_ROOT on task workers")
    root = Path(root_value)
    if not root.is_absolute():
        raise ValueError("AIRFLOW_LAB_SHARED_ROOT must be absolute")
    root = root.resolve()

    interval_key = (
        f"start={start.strftime('%Y%m%dT%H%M%SZ')}"
        f"__end={end.strftime('%Y%m%dT%H%M%SZ')}"
    )
    relative = Path(f"code={CODE_VERSION}") / interval_key
    return {
        "interval_start": utc_text(start),
        "interval_end": utc_text(end),
        "partition": partition,
        "interval_key": interval_key,
        "source_id": SOURCE_ID,
        "source_sha256": sha256_bytes(SOURCE_CSV.encode("utf-8")),
        "code_version": CODE_VERSION,
        "selected_path": str(root / "staging" / relative / "selected.json"),
        "result_path": str(root / "published" / relative / "result.json"),
    }


def check_plan(plan: dict) -> None:
    # Re-derive from this task's runtime context, never from the clock.
    if plan != build_plan():
        raise ValueError("Plan does not match this run or worker configuration")


def select_source_rows(plan: dict) -> list[dict]:
    start = parse_timestamp(plan["interval_start"])
    end = parse_timestamp(plan["interval_end"])
    selected: list[dict] = []
    seen_ids: set[str] = set()

    for row in csv.DictReader(io.StringIO(SOURCE_CSV)):
        event_id = row["event_id"]
        if event_id in seen_ids:
            raise ValueError("Fixture event_id must be unique")
        seen_ids.add(event_id)
        event_at = parse_timestamp(row["event_at"])
        if start <= event_at < end:
            selected.append({
                "event_id": event_id,
                "event_at": row["event_at"],
                "amount": int(row["amount"]),
            })
    return sorted(selected, key=lambda row: (
        parse_timestamp(row["event_at"]), row["event_id"]
    ))


def expected_result(plan: dict, rows: list[dict]) -> dict:
    expected_rows = select_source_rows(plan)
    if rows != expected_rows:
        raise ValueError("Selected rows differ from the immutable fixture")
    expected = EXPECTED[plan["partition"]]
    ids = [row["event_id"] for row in rows]
    total = sum(row["amount"] for row in rows)
    if (
        ids != expected["ids"]
        or len(rows) != expected["count"]
        or total != expected["total"]
    ):
        raise ValueError("Fixture quality gate failed")

    return {
        "product": "daily_order_amount",
        "code_version": plan["code_version"],
        "source_id": plan["source_id"],
        "source_sha256": plan["source_sha256"],
        "interval_start": plan["interval_start"],
        "interval_end": plan["interval_end"],
        "partition": plan["partition"],
        "event_ids": ids,
        "count": len(rows),
        "total": total,
    }


with DAG(
    dag_id="lab_data_interval_v1",
    description="Select source and output by explicit daily data intervals",
    schedule=CronDataIntervalTimetable("0 0 * * *", timezone="UTC"),
    start_date=pendulum.datetime(2025, 4, 1, tz="UTC"),
    catchup=False,
    is_paused_upon_creation=True,
    max_active_runs=1,
    default_args={
        "retries": 1,
        "retry_delay": timedelta(seconds=20),
        "execution_timeout": timedelta(minutes=2),
    },
    tags=["lab", "data-interval"],
) as dag:

    @task
    def plan_interval() -> dict:
        plan = build_plan()
        context = get_current_context()
        # Wall clock belongs to operational logging only.
        observed_at = datetime.now(UTC).isoformat()
        print(json.dumps({
            "phase": "plan",
            "interval_start": plan["interval_start"],
            "interval_end": plan["interval_end"],
            "result_path": plan["result_path"],
            "run_id": context["run_id"],
            "observed_at": observed_at,
        }, sort_keys=True))
        return plan

    @task
    def extract_interval(plan: dict) -> dict:
        check_plan(plan)
        rows = select_source_rows(plan)
        payload = {"plan": plan, "rows": rows}
        checksum = write_json_replace(Path(plan["selected_path"]), payload)
        print(json.dumps({
            "phase": "extract",
            "interval_start": plan["interval_start"],
            "interval_end": plan["interval_end"],
            "event_ids": [row["event_id"] for row in rows],
            "count": len(rows),
        }, sort_keys=True))
        return {"plan": plan, "selected_sha256": checksum}

    @task
    def publish_result(extracted: dict) -> dict:
        plan = extracted["plan"]
        check_plan(plan)
        selected_bytes = Path(plan["selected_path"]).read_bytes()
        if sha256_bytes(selected_bytes) != extracted["selected_sha256"]:
            raise ValueError("Selected artifact checksum mismatch")
        selected = json.loads(selected_bytes)
        if selected["plan"] != plan:
            raise ValueError("Selected artifact belongs to another interval")

        result = expected_result(plan, selected["rows"])
        result_checksum = write_json_replace(Path(plan["result_path"]), result)
        print(json.dumps({
            "phase": "publish",
            "partition": plan["partition"],
            "result_path": plan["result_path"],
            "total": result["total"],
            "result_sha256": result_checksum,
        }, sort_keys=True))
        return {"plan": plan, "result_sha256": result_checksum}

    @task
    def verify_result(published: dict) -> None:
        plan = published["plan"]
        check_plan(plan)
        content = Path(plan["result_path"]).read_bytes()
        if sha256_bytes(content) != published["result_sha256"]:
            raise ValueError("Published artifact checksum mismatch")
        actual = json.loads(content)
        expected = expected_result(plan, select_source_rows(plan))
        if actual != expected:
            raise ValueError("Published business result is not correct")
        print(json.dumps({
            "phase": "verify",
            "status": "PASS",
            "partition": plan["partition"],
            "event_ids": actual["event_ids"],
            "count": actual["count"],
            "total": actual["total"],
            "result_path": plan["result_path"],
        }, sort_keys=True))

    planned = plan_interval()
    extracted = extract_interval(planned)
    published = publish_result(extracted)
    verify_result(published)
```

Các helper sử dụng context chỉ được gọi trong lúc task thực thi. `get_current_context()` là API lấy execution context; nó không dành cho việc lấy interval khi module đang được parse. [Tham chiếu Airflow Task SDK](https://airflow.apache.org/docs/task-sdk/stable/api.html#airflow.sdk.get_current_context).

## 9. Những điểm cần đọc kỹ trong DAG

### Interval được lấy một lần về mặt hợp đồng, được kiểm tra lại ở mỗi task

`plan_interval` tạo descriptor từ context. Những task sau nhận descriptor nhưng vẫn so với context của chính run bằng `check_plan()`.

Cách này giúp phát hiện:

- Descriptor thuộc một run/interval khác.
- Worker dùng root filesystem khác.
- Code/fixture bị thay đổi giữa các bước.
- Cấu hình không tạo đúng khoảng lab.

Việc gọi lại `build_plan()` không đọc đồng hồ để suy phạm vi. Cùng context và cấu hình vẫn cho cùng descriptor.

### Runtime clock chỉ nằm trong log

`datetime.now(UTC)` xuất hiện ở log của bước plan. Giá trị này không đi vào:

- Predicate chọn hàng.
- Partition key.
- Đường dẫn đầu ra nghiệp vụ.
- Nội dung `result.json`.
- Checksum của kết quả nghiệp vụ.

Nhờ đó, chạy muộn làm log `observed_at` khác, nhưng không làm thay đổi kết quả của cùng khoảng.

### Source checksum không phải snapshot của mọi nguồn production

Trong lab, source là literal CSV cố định trong code nên checksum mô tả đầy đủ fixture. Với nguồn production, cần snapshot ID, manifest hoặc phiên bản truy vấn có thể tái lập.

Chỉ ghi một checksum của câu SQL không làm dữ liệu dưới câu SQL bất biến. Khoảng thời gian vẫn có thể chứa dữ liệu mới đến muộn giữa hai lần chạy.

### Tệp tạm và đích công bố có vai trò khác nhau

`tempfile` tạo một tệp tạm riêng trong cùng thư mục đích, sau đó `os.replace()` thay tệp hoàn chỉnh. Tên tệp tạm có thể thay đổi mỗi attempt; tên `result.json` vẫn cố định.

Đây là giao thức cho filesystem lab có ngữ nghĩa phù hợp. Nó không tự là giao dịch công bố của object storage, bảng lakehouse hoặc warehouse. Khi chuyển môi trường, cần primitive commit của chính sink.

### Kết quả được thay thế, không append

Cùng interval được chạy lại sẽ ghi lại cùng payload vào cùng đường dẫn. Không tạo thêm một tệp báo cáo mang timestamp hiện tại rồi yêu cầu consumer cộng tất cả tệp trong thư mục.

Lab không giải quyết tranh chấp nhiều code version cùng công bố hoặc rollback revision. Nó tách đường dẫn theo code version và yêu cầu thực hành các lần replay có kiểm soát.

## 10. Đưa DAG vào lab và kiểm tra trạng thái parse

Trong môi trường Airflow của người học, có thể kiểm tra:

```bash
airflow version
airflow dags list-import-errors
airflow dags list
```

Các lệnh dành cho shell bên trong môi trường đã cài Airflow. Chúng không cài hoặc khởi động hạ tầng.

Cần thấy DAG `lab_data_interval_v1`, không có import error liên quan đến nó và DAG đang paused. `is_paused_upon_creation=True` áp dụng khi DAG được tạo lần đầu; nó không tự đổi trạng thái của một DAG ID đã tồn tại trong metadata.

Giữ DAG paused cho đến bước backfill có kiểm soát. Fixture chỉ hỗ trợ D1 và D2; nếu unpause để lịch thường tạo một run cho ngày hiện tại, guard sẽ từ chối khoảng ngoài fixture. Đó là bảo vệ của lab, không phải lỗi cần sửa bằng cách bỏ interval.

Không đổi global scheduler configuration chỉ để làm bài. Timetable đã được chốt trong DAG nên không cần phụ thuộc `create_cron_data_intervals` của toàn môi trường.

Tham chiếu lệnh chính thức ở đúng phiên bản khi môi trường có khác biệt. [CLI Airflow 3.4.1](https://airflow.apache.org/docs/apache-airflow/3.4.1/cli-and-env-variables-ref.html).

## 11. Tạo hai khoảng lịch sử bằng backfill có giới hạn

Lab dùng backfill thay vì nút trigger một manual run rồi giả định ngày nhập vào chính là interval.

Trước khi thực thi, người học có thể xem kế hoạch CLI:

```bash
airflow backfill create --dag-id lab_data_interval_v1 --from-date 2025-04-01T00:00:00+00:00 --to-date 2025-04-02T00:00:00+00:00 --reprocess-behavior none --max-active-runs 1 --dry-run
```

Hai mốc from/to ở đây chọn các lần chạy lịch sử từ 01 đến 02, bao gồm ngày cuối; chúng không phải predicate trực tiếp `event_at < to_date`. Vì mỗi run xử lý một ngày, tổng phạm vi dữ liệu cần đạt là [01/04 00:00Z, 03/04 00:00Z).

Cách thực hiện chính trong giao diện Airflow 3.4.1:

1. Mở DAG, chọn **Trigger → Backfill**.
2. Chọn From `2025-04-01T00:00:00+00:00`, To `2025-04-02T00:00:00+00:00`, **Missing Runs**, Max active runs = 1.
3. Với DAG paused, chọn **Drain** để xử lý backfill mà không nhận thêm scheduled run.
4. Kiểm tra phạm vi hiển thị trước khi tạo.

Backfill có chính sách reprocess và giới hạn đồng thời riêng; dry-run không chạy task. [Tài liệu Airflow về backfill](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/backfill.html).

Nếu UI/gói triển khai không có lựa chọn Drain như mốc tài liệu, cần dùng quy trình chạy backfill được hỗ trợ trong môi trường đó và kiểm soát việc lịch thường được kích hoạt. Không bỏ guard hoặc unpause một DAG lịch sử vô hạn chỉ để “thử xem nó chạy gì”.

Sau khi tạo, mở chi tiết từng DagRun hoặc log `plan_interval`. Chỉ tiếp tục đối chiếu nếu:

```text
run D1:
  interval_start = 2025-04-01T00:00:00Z
  interval_end   = 2025-04-02T00:00:00Z

run D2:
  interval_start = 2025-04-02T00:00:00Z
  interval_end   = 2025-04-03T00:00:00Z
```

Không suy interval bằng việc cắt chuỗi `run_id`. Đọc trường context thực tế mà task đã dùng.

## 12. Đối chiếu log, XCom và tệp kết quả

Với D1, các thông tin cần thấy trong log:

```json
{
  "phase": "extract",
  "interval_start": "2025-04-01T00:00:00Z",
  "interval_end": "2025-04-02T00:00:00Z",
  "event_ids": ["E1", "E2"],
  "count": 2
}
```

Với D2:

```json
{
  "phase": "extract",
  "interval_start": "2025-04-02T00:00:00Z",
  "interval_end": "2025-04-03T00:00:00Z",
  "event_ids": ["E3", "E4"],
  "count": 2
}
```

Thứ tự field ở log có thể khác bảng hiển thị này; cần đối chiếu giá trị. Các task đều phải thành công và `verify_result` ghi status PASS.

XCom chỉ chứa plan và checksum. Nội dung business trong `result.json` của D1 có các field:

```json
{
  "product": "daily_order_amount",
  "code_version": "interval-lab-v1",
  "source_id": "orders-fixture-v1",
  "source_sha256": "<checksum được mã tính từ CSV cố định>",
  "interval_start": "2025-04-01T00:00:00Z",
  "interval_end": "2025-04-02T00:00:00Z",
  "partition": "2025-04-01",
  "event_ids": ["E1", "E2"],
  "count": 2,
  "total": 30
}
```

Đây là cách trình bày dễ đọc của cấu trúc, không phải một tệp có thể chép dùng thay kết quả. Field checksum thực phải là giá trị do DAG tạo. File thực được ghi JSON chuẩn hóa một dòng để thuận tiện so byte/checksum.

Cần thấy đúng hai đường dẫn đã công bố:

```text
published/code=interval-lab-v1/
  start=20250401T000000Z__end=20250402T000000Z/result.json
  start=20250402T000000Z__end=20250403T000000Z/result.json
```

Kết quả tổng hợp:

| Kiểm tra | Kỳ vọng |
|---|---|
| D1 | 2 bản ghi, tổng 30 |
| D2 | 2 bản ghi, tổng 70 |
| E3 tại biên 02/04 | Chỉ có trong D2 |
| E0 và E5 | Không có trong hai kết quả |
| Số tệp result trong code version này | 2 |
| Tổng của hai tệp | 100 |

Đếm tệp là kiểm tra phụ cho fixture. Trong production, nên có manifest/output registry xác định bản nào đã commit; không dùng mọi tệp có đuôi JSON trong một bucket làm sổ cái kết quả.

## 13. Script đọc lại đầu ra và ghi baseline checksum

Script sau không cần Airflow. Nó đọc kết quả được DAG tạo trong filesystem lab, xác nhận nội dung và có thể ghi baseline để so sau replay.

Lưu thành `verify_interval_outputs.py` trong nơi người học chạy công cụ kiểm tra, không đưa vào thư mục DAG nếu không có nhu cầu.

```python
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


CODE_VERSION = "interval-lab-v1"
EXPECTED = {
    "start=20250401T000000Z__end=20250402T000000Z": {
        "interval_start": "2025-04-01T00:00:00Z",
        "interval_end": "2025-04-02T00:00:00Z",
        "partition": "2025-04-01",
        "event_ids": ["E1", "E2"],
        "count": 2,
        "total": 30,
    },
    "start=20250402T000000Z__end=20250403T000000Z": {
        "interval_start": "2025-04-02T00:00:00Z",
        "interval_end": "2025-04-03T00:00:00Z",
        "partition": "2025-04-02",
        "event_ids": ["E3", "E4"],
        "count": 2,
        "total": 70,
    },
}


def inspect_outputs(root: Path) -> dict:
    folder = root / "published" / f"code={CODE_VERSION}"
    files = {path.parent.name: path for path in folder.glob("*/result.json")}
    if set(files) != set(EXPECTED):
        raise ValueError(
            f"Expected two exact intervals, observed: {sorted(files)}"
        )

    observed: dict = {}
    all_ids: list[str] = []
    grand_total = 0
    source_hashes: set[str] = set()
    for interval_key, expected in EXPECTED.items():
        path = files[interval_key]
        content = path.read_bytes()
        actual = json.loads(content)
        for key, value in expected.items():
            if actual.get(key) != value:
                raise ValueError(f"Wrong {key} in {path}")
        if actual.get("product") != "daily_order_amount":
            raise ValueError("Wrong product")
        if actual.get("code_version") != CODE_VERSION:
            raise ValueError("Wrong code version")
        if actual.get("source_id") != "orders-fixture-v1":
            raise ValueError("Wrong source fixture")
        source_hash = actual.get("source_sha256")
        if (
            not isinstance(source_hash, str)
            or len(source_hash) != 64
            or any(c not in "0123456789abcdef" for c in source_hash)
        ):
            raise ValueError("Invalid source checksum")
        source_hashes.add(source_hash)
        all_ids.extend(actual["event_ids"])
        grand_total += actual["total"]
        observed[interval_key] = {
            "sha256": hashlib.sha256(content).hexdigest(),
            "count": actual["count"],
            "total": actual["total"],
            "event_ids": actual["event_ids"],
        }

    if len(source_hashes) != 1:
        raise ValueError("Intervals did not use the same fixture snapshot")
    if len(all_ids) != len(set(all_ids)) or set(all_ids) != {"E1", "E2", "E3", "E4"}:
        raise ValueError("Missing or overlapping fixture membership")
    if grand_total != 100:
        raise ValueError("Grand total must be 100")
    return observed


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("mode", choices=["inspect", "capture", "compare"])
    args = parser.parse_args()
    root = args.root.resolve()
    actual = inspect_outputs(root)
    baseline = root / "audit" / "interval-baseline.json"

    if args.mode == "capture":
        baseline.parent.mkdir(parents=True, exist_ok=True)
        # Do not silently replace the original comparison evidence.
        with baseline.open("x", encoding="utf-8") as handle:
            json.dump(actual, handle, sort_keys=True, indent=2)
            handle.write("\n")
        print(f"BASELINE_CAPTURED {baseline}")
    elif args.mode == "compare":
        saved = json.loads(baseline.read_text(encoding="utf-8"))
        if actual != saved:
            raise ValueError("Replay changed a published result")
        print("REPLAY_CHECKSUM_MATCH")
    else:
        print(json.dumps(actual, sort_keys=True, indent=2))
    print("PASS intervals=2 records=4 total=100")


if __name__ == "__main__":
    main()
```

Chạy sau lần backfill đầu, thay root theo môi trường:

```bash
python verify_interval_outputs.py /opt/airflow/lab-shared/data-interval capture
```

Kỳ vọng có `BASELINE_CAPTURED` và `PASS intervals=2 records=4 total=100`. Nếu baseline đã tồn tại, mode capture từ chối ghi đè. Dùng mode inspect để xem kết quả hiện tại; không xóa baseline chỉ để làm phép so khớp thành công.

Baseline bảo vệ bằng chứng của lần trước trong lab. Nó không thay thế kho audit bền vững hoặc chữ ký/xác thực nguồn trong hệ thống thật.

## 14. Chứng minh chạy muộn vẫn chọn đúng khoảng

Hai run lịch sử được tạo ở thời điểm người học thực hành đã là một phép thử chạy muộn: `observed_at` trong log có thể cách interval nhiều tháng, nhưng D1 vẫn chứa E1/E2 và D2 chứa E3/E4.

Điền bảng từ bằng chứng thực tế:

| Lần chạy | Interval start/end | Thời điểm task quan sát | IDs | Đường dẫn |
|---|---|---|---|---|
| D1 lần đầu | 01/04 → 02/04 UTC | Từ log | E1, E2 | Khóa D1 |
| D2 lần đầu | 02/04 → 03/04 UTC | Từ log | E3, E4 | Khóa D2 |
| D1 chạy lại | Vẫn 01/04 → 02/04 UTC | Thời điểm mới | Vẫn E1, E2 | Vẫn khóa D1 |

Không cần thay đồng hồ hệ thống hoặc để task ngủ nhiều giờ. Thay đổi đồng hồ máy không phải cách cần thiết để kiểm tra sự độc lập với runtime.

Điều cần chứng minh là:

```text
partition = f(data_interval_start, data_interval_end, policy)
output_path = g(interval, code_version, output_contract)
```

Thời điểm thực thi không là đối số của hai hàm này.

## 15. Replay có kiểm soát và đối chiếu checksum

Một cách thực hành rõ ràng là tạo backfill thứ hai chỉ cho D1:

- From và To đều là `2025-04-01T00:00:00+00:00`.
- Chọn **All Runs** sau khi lần đầu đã hoàn tất.
- Max active runs = 1.
- Dùng lại code/fixture và root; với DAG paused, tiếp tục dùng chế độ xử lý có kiểm soát như Drain.

Đây là DagRun mới cho cùng khoảng, khác với retry của một task trong run cũ. Ngữ nghĩa cần giữ là cùng interval, code và nguồn thì kết quả nghiệp vụ vẫn giống.

Sau khi replay hoàn tất:

```bash
python verify_interval_outputs.py /opt/airflow/lab-shared/data-interval compare
```

Kỳ vọng:

```text
REPLAY_CHECKSUM_MATCH
PASS intervals=2 records=4 total=100
```

Không có thêm tệp result mang thời điểm chạy; tổng không thành 130. Đường dẫn D2 không bị ảnh hưởng.

Một thí nghiệm khác là clear các task thuộc đúng D1 và cho chúng chạy lại trong run đó. Airflow hỗ trợ chạy lại task bằng clear; phải kiểm soát phạm vi, tránh chọn các run quá khứ/tương lai ngoài bài. [Tài liệu Airflow về chạy lại task](https://airflow.apache.org/docs/apache-airflow/3.4.1/core-concepts/dag-run.html#re-run-tasks).

Nếu dùng clear khi DAG đang paused, cần đưa đúng công việc đã clear vào quy trình thực thi được môi trường hỗ trợ. Không thay thành “mark success”: thao tác đó chỉ đổi trạng thái và không chứng minh code đã chạy.

Chỉ nên so checksum khi code, fixture và hợp đồng đầu ra không đổi. Nếu cố ý đổi code hoặc snapshot, phải đánh giá kết quả mới theo version/revision phù hợp thay vì mong byte cũ luôn giống.

## 16. Phân biệt manual trigger với backfill và tham số

Manual trigger là một cách tạo DagRun; nó không tự biến một ngày người dùng nhập thành data interval của timetable. Tài liệu Airflow cảnh báo không giả định data interval của manual run được suy từ logical date đã cung cấp. [Tham chiếu manual triggering và data intervals](https://airflow.apache.org/docs/apache-airflow/3.4.1/core-concepts/dag-run.html#manual-triggering-and-data-intervals).

DAG này cố ý không nhận ngày tùy ý từ `dag_run.conf` để thay thế context interval. Nếu người học trigger thủ công với:

```json
{"partition": "2025-04-01"}
```

guard vẫn đọc interval do run cung cấp. Nếu interval rỗng, khác một ngày UTC hoặc không thuộc fixture, task thất bại. Đây là chủ ý an toàn.

Khi cần chạy lịch sử theo timetable, dùng backfill hoặc cơ chế run lịch sử phù hợp, rồi kiểm tra interval. Khi cần một workflow sự kiện không có interval, thiết kế DAG khác với hợp đồng input rõ ràng; không ép `data_interval_start` tồn tại bằng cách tự đặt ngày hiện tại.

`logical_date` có thể có giá trị hiển thị hữu ích nhưng không thay thế một khoảng thời gian. Với data-interval timetable của lab, logical date thường là start của interval; end mới mô tả biên trên.

## 17. Các lỗi cố ý để người học thử

### Lỗi A: dùng `datetime.now()` để chọn partition

Thay trong `select_source_rows()` bằng logic như:

```python
partition = (datetime.now(UTC) - timedelta(days=1)).strftime("%Y-%m-%d")
```

Kết quả: cùng DagRun chạy ở thời điểm khác có thể chọn partition khác, và backfill lịch sử có thể cố đọc ngày không có trong fixture. Guard `expected_result` hoặc đường dẫn sẽ làm lỗi lộ ra.

Khôi phục bằng cách dùng hai biên của plan.

### Lỗi B: dùng `<= end`

Sửa predicate thành:

```python
if start <= event_at <= end:
```

E3 tại 02/04 00:00 sẽ được tính vào D1, E5 tại 03/04 00:00 vào D2. Kết quả lần lượt thành 60 và 120, vi phạm baseline. Nếu chỉ thử một ngày mà không có bản ghi ở biên, lỗi có thể không lộ.

Khôi phục bằng `event_at < end`.

### Lỗi C: chỉ dùng ngày start trong đường dẫn

Đường dẫn có dạng `date=20250401/result.json` có thể đủ cho daily, nhưng che giấu end và chính sách cửa sổ. Khi lịch thay đổi thành giờ hoặc rolling window, hai khoảng khác nhau có thể ghi cùng đường dẫn.

Lab dùng cả start/end để làm khóa rõ ràng. Trong một sản phẩm chỉ có partition ngày, vẫn cần ghi interval đầy đủ trong manifest hoặc metadata.

### Lỗi D: đưa run ID vào đường dẫn công bố

Thay `relative` bằng thư mục chứa `run_id` làm mỗi retry/backfill tạo một tệp riêng. Consumer có thể cộng tất cả kết quả hoặc không biết bản nào được chấp thuận. Nếu cần lưu lịch sử attempt, tách vùng audit/staging khỏi đường dẫn kết quả được công bố.

### Lỗi E: task sau đọc “latest” thay vì artifact của plan

Nếu `publish_result` bỏ checksum và đọc một tệp mới nhất trong staging, một run chậm có thể công bố dữ liệu của run khác. Mã hiện tại truyền đường dẫn và checksum của đúng plan, rồi so lại plan trong artifact.

### Lỗi F: chuyển timetable sau khi đã có DagRun

Airflow phân biệt logical date của trigger timetable và data interval timetable. Đổi cấu hình global hoặc cách dùng bare cron sau khi đã có run có thể làm lệch logical date và bỏ qua một run để tránh va chạm. Hãy chốt timetable tường minh trước nâng cấp/thay đổi. [Tài liệu Airflow về khác biệt timetable và upgrade](https://airflow.apache.org/docs/apache-airflow/3.4.1/authoring-and-scheduling/timetable.html).

## 18. Khắc phục sự cố theo bằng chứng

| Triệu chứng | Kiểm tra trước | Hướng xử lý |
|---|---|---|
| DAG không xuất hiện | `airflow dags list-import-errors`, bundle/path, dependency | Sửa parse/import; chưa debug dữ liệu khi DAG chưa được nạp |
| Guard báo interval rỗng | Loại run và timetable thực tế | Dùng data-interval timetable/run đúng hoặc thiết kế manual contract riêng |
| E3 xuất hiện trong D1 | Predicate upper bound | Sửa thành `< end`, xóa/replay đúng output fixture |
| D1 có IDs đúng nhưng file ở root khác | Biến môi trường của từng worker | Cấu hình filesystem/object store dùng chung |
| Verify checksum khác sau replay | Code/fixture/root/đường dẫn hoặc ghi append | So version và file; không tự cập nhật baseline |
| Task đọc được plan nhưng publish thất bại | Artifact checksum và plan | Kiểm tra tệp staging, tránh đọc latest |
| Backfill tạo quá nhiều run | From/to, catchup, reprocess, lịch DAG | Dừng xử lý, xem dry-run và giới hạn active runs |
| Chạy lại làm tăng tổng | Sink append hoặc đường dẫn có run ID | Dùng replace/upsert/commit version, đối chiếu output registry |
| Tệp JSON chỉ có ở worker trước | Filesystem không dùng chung | Chuyển output sang shared/object storage |
| Một khoảng đúng nhưng fixture ngoài phạm vi | Guard partition | Dùng fixture được hỗ trợ hoặc mở rộng fixture có version mới |

Đọc log task thực tế trước khi sửa code. Một task có thể thành công nhưng output sai; trạng thái xanh không thay thế verify result.

Airflow task history giữ thông tin lần retry/clear và log tương ứng, nhưng các object liên quan như XCom/rendered template không phải toàn bộ đều được giữ trong history. Khi điều tra replay, lưu bằng chứng đầu ra và input snapshot ngoài UI nếu cần. [Tài liệu DagRun về task instance history](https://airflow.apache.org/docs/apache-airflow/3.4.1/core-concepts/dag-run.html#task-instance-history).

## 19. Nâng cấp và thay đổi code

DAG lab chạy với `CODE_VERSION = "interval-lab-v1"`. Khi thay code:

1. Chọn code version/artifact mới.
2. Quyết định có tái sử dụng cùng output revision hay tạo revision mới.
3. Chạy một partition cô lập trong vùng staging.
4. So business result, membership, checksum nguồn và lineage.
5. Chỉ chuyển công bố khi policy cho phép.
6. Giữ version cũ để replay/đối soát nếu dữ liệu vẫn cần.

Không sửa `CODE_VERSION` tùy ý rồi chạy lại ngay trên kết quả cũ mà không lưu baseline. Đường dẫn tách code version giúp tránh ghi đè vô tình, nhưng downstream cần biết phiên bản nào là bản được chấp thuận.

Khi đổi timetable từ một điểm trigger sang interval liên tục, xem xét các DagRun đã tồn tại và mapping logical date. Airflow có thể bỏ qua một run khi chuyển hướng để tránh va chạm, và điều này phải được đưa vào kế hoạch nâng cấp. [Tài liệu Airflow về cấu hình create_cron_data_intervals](https://airflow.apache.org/docs/apache-airflow/stable/configurations-ref.html).

Khi đổi timezone, boundary của data interval thay đổi. Không đổi timezone chỉ vì log dễ đọc hơn. Chốt timezone trong hợp đồng partition và dùng timestamp có offset khi truyền qua API/manifest.

## 20. Giới hạn của lab

Lab cố ý đơn giản hóa:

- Source CSV là literal trong DAG, không có late arrival hoặc dedup từ hệ ngoài.
- Chỉ hai partition được hỗ trợ.
- Filesystem có ngữ nghĩa replace phù hợp; không đại diện transaction của object store/warehouse.
- Một worker task không tranh chấp nhiều evaluator cùng lúc.
- Không mô phỏng xóa, thu hồi hoặc sửa snapshot.
- Quality gate là assert fixture, không phải bộ kiểm tra thống kê production.
- Checksum baseline là bằng chứng local, không phải ledger có audit/ACL hoàn chỉnh.
- Không đo runtime, chi phí scheduler hay hiệu năng worker.
- Không triển khai Spark/dbt; chỉ cho thấy orchestration boundary qua Python tasks.
- Không có chính sách revision nhiều version cùng lúc.

Khi chuyển sang production, cần bổ sung:

| Mối quan tâm | Cần thiết kế thêm |
|---|---|
| Snapshot | Manifest/version bất biến, retention và quyền |
| Công bố | Transaction/merge/version pointer của sink |
| Tái thực thi | Idempotency key, attempt và đối soát sau lỗi |
| Dữ liệu đến muộn | Revision/adjustment/backfill policy |
| Quy mô | Concurrency, pool, queue, metadata backend |
| Bảo mật | Connection/secret backend, ACL, log masking |
| Lineage | Liên kết input snapshot, code artifact, output |
| Lịch | Timezone, DST, timetable pinning và nâng cấp |
| Quan sát | Metric độ trễ, output freshness, cảnh báo thiếu run |
| Phục hồi | Backup metadata, restore và kiểm tra runbook |

Dùng literal fixture để dạy interval giúp tập trung vào biên. Nó không đủ làm dữ liệu đầu vào thực tế của một báo cáo kinh doanh.

## 21. Bài tập thực hành

1. Tại sao D1 và D2 dùng `< end` mà không dùng `<= end`?
2. Event E3 thuộc khoảng nào? Giải thích theo hai bất đẳng thức.
3. Nếu task D1 thực chạy vào 2025-04-05, nó phải chọn ngày nào?
4. Raw total của toàn fixture là bao nhiêu? Tổng D1 + D2 là bao nhiêu? Vì sao khác?
5. Vì sao đường dẫn có cả start và end hữu ích hơn đường dẫn chỉ có ngày start khi cửa sổ chuyển sang theo giờ?
6. Một run manual nhận `logical_date=2025-04-01` nhưng interval rỗng. Có thể dùng `logical_date` làm `start` và tự cộng một ngày không?
7. Backfill D1 và D2 dùng mốc nào để xác định hai khoảng? Mốc `to-date` của CLI có phải upper bound của predicate event không?
8. Sau replay D1, vì sao tổng không được thành 130?
9. Nếu `publish_result` đọc “tệp mới nhất” trong staging, lỗi race nào có thể xảy ra?
10. Vì sao source checksum literal trong lab không thay thế snapshot/manifest production?
11. Một worker thứ hai không thấy `selected.json` nhưng worker đầu đã ghi. Những giả thuyết hạ tầng nào cần kiểm tra?
12. Viết một test case cho timezone khác UTC. Hãy chỉ ra boundary và path mong đợi.

## 22. Tự đối chiếu

1. D1 là `start <= event_at < end`; D2 bắt đầu đúng tại end của D1. Dùng `<= end` làm bản ghi biên bị tính hai lần.
2. E3 thuộc D2 vì `2025-04-02T00:00:00Z >= D2.start` và nhỏ hơn D2.end. Nó không nhỏ hơn D1.end.
3. Vẫn chọn D1, [2025-04-01T00:00Z, 2025-04-02T00:00Z). Runtime clock không phải input business.
4. Toàn fixture 155; D1 + D2 = 30 + 70 = 100. E0/E5 nằm ngoài hai khoảng.
5. Start/end biểu diễn đầy đủ cửa sổ và tránh va chạm khi khoảng không còn một ngày. Chỉ start có thể ánh xạ sai hai cửa sổ khác nhau.
6. Không. Manual interval phụ thuộc timetable/trigger path; guard phải xác nhận interval, không tự tạo biên từ logical date nếu hợp đồng chưa nói vậy.
7. Backfill from/to chọn các run lịch sử theo schedule; trong lab, D1 và D2 được tạo. `to-date` không phải predicate upper bound event của một run; end của từng run nằm trong context.
8. Kết quả được ghi theo cùng interval/code path và replace cùng payload. Không có append tệp thứ ba; baseline checksum khớp.
9. Run chậm có thể đọc artifact của run khác hoặc phiên bản khác, rồi công bố sai partition/snapshot. Cần path/checksum từ plan bất biến.
10. Literal checksum chỉ xác nhận byte của fixture trong code. Production cần biết snapshot nào và dữ liệu bên dưới có thay đổi/đến muộn không.
11. Kiểm tra root env khác nhau, mount/volume không dùng chung, quyền filesystem, namespace/container, thời điểm nhìn thấy object và worker thực thi task nào.
12. Ví dụ Asia/Ho_Chi_Minh: D1 `2025-04-01T00:00:00+07:00` đến `2025-04-02T00:00:00+07:00`; nếu chuẩn hóa UTC, start là `2025-03-31T17:00:00Z`. Path phải ghi rõ quy ước timezone/biên đã chọn và không trộn ngày địa phương với ngày UTC.

Có thể mở rộng lab bằng một fixture event đúng tại biên DST hoặc bằng rolling interval 24 giờ. Mỗi mở rộng phải cập nhật expected, path contract và kiểm tra không chồng lấn; không thêm record mà không sửa oracle.

## 23. Mẫu báo cáo lab

```text
DAG_ID=lab_data_interval_v1
AIRFLOW_VERSION=<giá trị trong môi trường lab>
TIMETABLE=CronDataIntervalTimetable(0 0 * * *, timezone=UTC)
FIXTURE=orders-fixture-v1
CODE_VERSION=interval-lab-v1
SHARED_ROOT=<đường dẫn đã dùng>

IMPORT_CHECK=PASS
BACKFILL_RUNS=D1,D2
D1_INTERVAL=[2025-04-01T00:00:00Z,2025-04-02T00:00:00Z)
D1_IDS=E1,E2
D1_TOTAL=30
D2_INTERVAL=[2025-04-02T00:00:00Z,2025-04-03T00:00:00Z)
D2_IDS=E3,E4
D2_TOTAL=70
GRAND_TOTAL=100

REPLAY_D1=PASS
REPLAY_CHECKSUM_MATCH=PASS
BOUNDARY_CHECK=PASS
OUTSIDE_IDS_EXCLUDED=E0,E5
RUNTIME_INDEPENDENCE=OBSERVED
BLOCKERS=<nếu có>
```

Mục `RUNTIME_INDEPENDENCE=OBSERVED` chỉ được điền sau khi đọc log cho thấy `observed_at` khác hoặc task chạy muộn mà interval/path vẫn giữ nguyên. Nếu chưa chạy lab, dùng trạng thái chưa đo trong báo cáo cá nhân, không tự điền PASS.

Một báo cáo tốt đính kèm:

- Log plan/extract/publish/verify.
- Hai file result và checksum.
- Cấu hình/artifact code version.
- Cách backfill hoặc replay đã chọn.
- Ghi chú worker/shared root.
- Bất kỳ sai lệch hoặc giả định chưa kiểm chứng.

Không công bố đường dẫn nội bộ hoặc secret trong báo cáo chia sẻ rộng. Có thể che giá trị nhạy cảm nhưng giữ khóa interval và checksum cần để đối chiếu.

Bài thực hành kết thúc khi người học có thể chỉ ra bằng chứng rằng khoảng dữ liệu được chọn từ context của run, đường dẫn không phụ thuộc runtime clock và replay không làm phình kết quả.
