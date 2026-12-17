# Chạy backfill nhiều data interval rồi so sánh khóa, số hàng và tổng giá trị để chứng minh không ghi trùng

## 1. Mục tiêu và tiêu chí hoàn thành

Một backfill có thể tạo nhiều DagRun đúng lịch nhưng vẫn ghi trùng khi retry hoặc chạy lại. Trạng thái task màu xanh chỉ chứng minh code kết thúc theo cách Airflow xem là thành công, chưa chứng minh bảng dữ liệu không phình ra.

Bài thực hành dùng Airflow điều phối ba khoảng ngày, PostgreSQL làm nguồn fixture và sink. Mỗi run đọc đúng data interval, loại hàng giao lại hợp lệ ở nguồn rồi thay nội dung partition trong một transaction.

Người học sẽ thu thập ba nhóm bằng chứng:

| Bằng chứng | Trả lời |
|---|---|
| Oracle độc lập | Kết quả đúng phải gồm những khóa và giá trị nào? |
| Baseline sau lần đầu | Dữ liệu đã công bố trước khi replay là gì? |
| So sánh sau replay/retry | Khóa, số hàng, tổng và payload có thay đổi ngoài dự kiến không? |

Tiêu chí đạt:

- Ba interval liên tiếp phủ đúng ba ngày UTC, không chồng biên.
- Nguồn có một hàng giao lại nhưng target chỉ có một hàng cho khóa đó.
- Target có đúng 5 hàng, 5 khóa nghiệp vụ và tổng 100.
- Replay toàn bộ phạm vi giữ nguyên kết quả.
- Replay một phần giữ nguyên partition ngoài phạm vi.
- Lỗi cố ý sau commit khiến task retry nhưng không tăng số hàng/tổng.
- Audit ghi nhận nhiều lần commit, trong khi bảng nghiệp vụ vẫn giữ cùng nội dung.

Mã, SQL và kết quả kỳ vọng là nội dung để người học tự chạy trong môi trường lab. Tài liệu không báo cáo một lần thực thi Airflow/PostgreSQL đã diễn ra.

## 2. Phạm vi môi trường

| Thành phần | Quy ước |
|---|---|
| Airflow | 3.4.1 |
| Timetable | `CronDataIntervalTimetable("0 0 * * *", timezone="UTC")` |
| PostgreSQL | 16 trở lên, SQL trong bài dùng khả năng có ở PostgreSQL 16 |
| Python | Phiên bản phù hợp Airflow đang cài |
| Provider | Postgres provider tương thích, có `PostgresHook.get_conn()` |
| Connection ID | `backfill_lab_pg` |
| Schema riêng | `backfill_lab_v1` |
| Snapshot nguồn | `orders-snapshot-v1` |
| Phiên bản sản phẩm/code | `daily-orders-v1` |

Tạo database/schema riêng phục vụ lab. Không dùng database metadata của Airflow làm nơi lưu bảng nghiệp vụ. Tài khoản Connection cần quyền đọc fixture/guard/expected và ghi target/audit; bước tạo schema có thể do tài khoản quản trị lab thực hiện.

Không hard-code password vào DAG hoặc SQL. Tạo Connection `backfill_lab_pg` trỏ đến đúng database, cấu hình TLS theo môi trường.

`PostgresHook` lấy kết nối từ Airflow Connection; mã sẽ commit/rollback và đóng kết nối rõ ràng. Cần kiểm tra phiên bản provider đã cài cùng dependency client thực tế. [Tham chiếu PostgresHook](https://airflow.apache.org/docs/apache-airflow-providers-postgres/stable/_api/airflow/providers/postgres/hooks/postgres/index.html).

Bài không cài đặt Airflow/PostgreSQL và không thay cấu hình global scheduler. Tất cả thao tác backfill và SQL ở dưới dành cho hạ tầng lab người học kiểm soát.

## 3. Data interval và phạm vi backfill

Ba khoảng mục tiêu:

| Ký hiệu | Start, bao gồm | End, loại trừ |
|---|---|---|
| D1 | 2025-06-01T00:00:00Z | 2025-06-02T00:00:00Z |
| D2 | 2025-06-02T00:00:00Z | 2025-06-03T00:00:00Z |
| D3 | 2025-06-03T00:00:00Z | 2025-06-04T00:00:00Z |

Mỗi run lọc:

```sql
event_at >= :interval_start
AND event_at < :interval_end
```

Bản ghi đúng tại 02/06 00:00 thuộc D2, không thuộc D1. Bản ghi đúng tại 04/06 00:00 nằm ngoài cả ba khoảng.

Timetable quyết định biên. Lab chốt class tường minh vì một bare cron string có thể ánh xạ sang timetable khác theo phiên bản/cấu hình Airflow. [Tài liệu Airflow 3.4.1 về timetables](https://airflow.apache.org/docs/apache-airflow/3.4.1/authoring-and-scheduling/timetable.html).

Không chọn partition bằng ngày task thực chạy. Backfill vào tháng 12 vẫn đọc [01/06,04/06) theo ba interval, không đọc “hôm qua”.

Từ ngày 01 đến ngày 03 trong form backfill chọn ba run theo lịch, bao gồm mốc ngày cuối. Nó không có nghĩa predicate cuối cùng là `event_at < 03/06`; end của run D3 là 04/06.

## 4. Fixture có duplicate nguồn, biên và giá trị 0

Snapshot chứa:

| Ingest ID | Event ID | Event time UTC | Amount | Vai trò |
|---:|---|---|---:|---|
| 1 | E0 | 2025-05-31 23:59:59 | 5 | Ngoài phạm vi trước |
| 2 | E1 | 2025-06-01 00:00:00 | 10 | Biên đầu D1 |
| 3 | E2 | 2025-06-01 12:00:00 | 20 | D1 |
| 4 | E2 | 2025-06-01 12:00:00 | 20 | Giao lại cùng nội dung |
| 5 | E3 | 2025-06-02 00:00:00 | 30 | Biên D1/D2, thuộc D2 |
| 6 | E4 | 2025-06-02 23:59:59.999999 | 40 | D2 |
| 7 | E5 | 2025-06-03 12:00:00 | 0 | D3 hợp lệ có giá trị 0 |
| 8 | E6 | 2025-06-04 00:00:00 | 50 | Ngoài phạm vi sau |

Quy tắc dedup trong fixture:

- Khóa sự kiện là `event_id` trong phạm vi snapshot này.
- Hàng giao lại phải giữ nguyên event timestamp và amount.
- Cùng ID khác nội dung là lỗi chất lượng, không được tự chọn một bản tùy ý.
- Dedup trước ghi và trước tính tổng.
- Snapshot được giữ cố định trong suốt lab.

Đầu ra mong đợi:

| Interval | Raw rows trong khoảng | Unique rows | Duplicate bị loại | Tổng unique |
|---|---:|---:|---:|---:|
| D1 | 3 | 2 | 1 | 30 |
| D2 | 2 | 2 | 0 | 70 |
| D3 | 1 | 1 | 0 | 0 |
| Tổng phạm vi | 6 | 5 | 1 | 100 |

Toàn snapshot có 8 hàng vật lý, raw sum 175. Unique trên toàn snapshot có 7 ID, tổng 155. Hai số này không phải kết quả ba ngày vì E0/E6 nằm ngoài phạm vi.

Partition D3 có một hàng amount 0. Nó khác partition rỗng: chỉ so tổng 0 sẽ không phát hiện việc bỏ mất E5.

## 5. Hạt dữ liệu, khóa và trạng thái audit

Target lưu chi tiết unique, không lưu một hàng tổng hợp cho mỗi ngày. Hạt dữ liệu là:

```text
một hàng cho (product_version, partition_date, event_id)
```

Primary key của target:

```sql
PRIMARY KEY (product_version, partition_date, event_id)
```

`run_id`, `try_number` hoặc timestamp thực chạy không nằm trong khóa nghiệp vụ. Nếu đưa `run_id` vào khóa, replay tạo DagRun mới có thể hợp lệ ở cơ sở dữ liệu nhưng vẫn nhân đôi cùng sự kiện nghiệp vụ.

PostgreSQL primary key bảo đảm tính duy nhất và không null của các cột khóa. Nó không tự biết khóa đã chọn có đúng hạt dữ liệu nghiệp vụ hay không. [Tài liệu PostgreSQL 16 về constraints](https://www.postgresql.org/docs/16/ddl-constraints.html).

Audit lưu **mỗi lần transaction ghi target đã commit**. Audit có thể tăng khi replay; đó là lịch sử thực thi, không phải dữ liệu cần cộng vào báo cáo.

| Bảng | Có tăng khi replay? | Có dùng để tính tổng nghiệp vụ? |
|---|---|---|
| `order_detail` | Không tăng nội dung nếu cùng snapshot/code | Có |
| `write_audit` | Có, mỗi commit có một dòng | Không |
| `baseline_detail` | Không tự thay sau capture | Chỉ đối chiếu |
| `expected_detail` | Oracle cố định | Chỉ đối chiếu |

Không tính `count(*)` trên audit rồi kết luận target ghi trùng.

## 6. Tạo schema và dữ liệu lab một lần

Chạy nguyên SQL bằng công cụ PostgreSQL trong database lab. `CREATE SCHEMA` cố ý không dùng `IF NOT EXISTS`: nếu tên đã tồn tại, dừng và xác định đó có phải lab cũ trước khi làm tiếp. Không có lệnh xóa schema/tables trong bài.

```sql
BEGIN;

CREATE SCHEMA backfill_lab_v1;

CREATE TABLE backfill_lab_v1.raw_events (
    ingest_id integer PRIMARY KEY,
    source_snapshot text NOT NULL,
    event_id text NOT NULL,
    event_at timestamptz NOT NULL,
    amount bigint NOT NULL
);

INSERT INTO backfill_lab_v1.raw_events VALUES
    (1, 'orders-snapshot-v1', 'E0', '2025-05-31T23:59:59+00:00', 5),
    (2, 'orders-snapshot-v1', 'E1', '2025-06-01T00:00:00+00:00', 10),
    (3, 'orders-snapshot-v1', 'E2', '2025-06-01T12:00:00+00:00', 20),
    (4, 'orders-snapshot-v1', 'E2', '2025-06-01T12:00:00+00:00', 20),
    (5, 'orders-snapshot-v1', 'E3', '2025-06-02T00:00:00+00:00', 30),
    (6, 'orders-snapshot-v1', 'E4', '2025-06-02T23:59:59.999999+00:00', 40),
    (7, 'orders-snapshot-v1', 'E5', '2025-06-03T12:00:00+00:00', 0),
    (8, 'orders-snapshot-v1', 'E6', '2025-06-04T00:00:00+00:00', 50);

CREATE TABLE backfill_lab_v1.partition_guard (
    product_version text NOT NULL,
    partition_date date NOT NULL,
    source_snapshot text NOT NULL,
    PRIMARY KEY (product_version, partition_date)
);

INSERT INTO backfill_lab_v1.partition_guard VALUES
    ('daily-orders-v1', '2025-06-01', 'orders-snapshot-v1'),
    ('daily-orders-v1', '2025-06-02', 'orders-snapshot-v1'),
    ('daily-orders-v1', '2025-06-03', 'orders-snapshot-v1');

CREATE TABLE backfill_lab_v1.order_detail (
    product_version text NOT NULL,
    partition_date date NOT NULL,
    event_id text NOT NULL,
    event_at timestamptz NOT NULL,
    amount bigint NOT NULL,
    source_snapshot text NOT NULL,
    PRIMARY KEY (product_version, partition_date, event_id)
);

CREATE TABLE backfill_lab_v1.expected_detail
    (LIKE backfill_lab_v1.order_detail INCLUDING ALL);

INSERT INTO backfill_lab_v1.expected_detail VALUES
    ('daily-orders-v1', '2025-06-01', 'E1', '2025-06-01T00:00:00+00:00', 10, 'orders-snapshot-v1'),
    ('daily-orders-v1', '2025-06-01', 'E2', '2025-06-01T12:00:00+00:00', 20, 'orders-snapshot-v1'),
    ('daily-orders-v1', '2025-06-02', 'E3', '2025-06-02T00:00:00+00:00', 30, 'orders-snapshot-v1'),
    ('daily-orders-v1', '2025-06-02', 'E4', '2025-06-02T23:59:59.999999+00:00', 40, 'orders-snapshot-v1'),
    ('daily-orders-v1', '2025-06-03', 'E5', '2025-06-03T12:00:00+00:00', 0, 'orders-snapshot-v1');

CREATE TABLE backfill_lab_v1.baseline_detail
    (LIKE backfill_lab_v1.order_detail INCLUDING ALL);

CREATE TABLE backfill_lab_v1.write_audit (
    audit_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    dag_id text NOT NULL,
    run_id text NOT NULL,
    task_id text NOT NULL,
    try_number integer NOT NULL,
    product_version text NOT NULL,
    partition_date date NOT NULL,
    source_snapshot text NOT NULL,
    raw_count integer NOT NULL,
    unique_count integer NOT NULL,
    duplicate_count integer NOT NULL,
    before_count integer NOT NULL,
    after_count integer NOT NULL,
    total_amount bigint NOT NULL,
    payload_sha256 text NOT NULL,
    committed_recorded_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

COMMIT;
```

Không thay raw/expected trong quá trình replay. Có thể cấp role task quyền SELECT các bảng đó và hạn chế UPDATE/DELETE. Tên snapshot là một hợp đồng, không tự làm table bất biến nếu tài khoản khác vẫn sửa được nó.

`expected_detail` được nhập độc lập từ đáp án fixture, không được tạo bằng `SELECT * FROM order_detail`. Nếu oracle chỉ sao lại target sai, phép kiểm tra sẽ không phát hiện lỗi.

## 7. Giao thức thay partition

Mỗi lần ghi làm trong một transaction:

```text
khóa hàng guard của đúng product/partition
    -> đọc nguồn snapshot và đúng [start,end)
    -> dedup, kiểm tra payload với fixture
    -> xóa nội dung target của đúng partition
    -> ghi toàn bộ tập unique đã được xác nhận
    -> đọc lại và so nội dung
    -> ghi audit cùng transaction
    -> commit
```

DELETE luôn bị giới hạn bằng product version và partition cụ thể. Không `TRUNCATE` toàn bảng để làm lại một ngày.

Transaction bảo vệ việc thay partition khỏi trạng thái công bố nửa chừng: nếu có lỗi trước commit, các thay đổi của transaction được rollback. [Tài liệu PostgreSQL 16 về transactions](https://www.postgresql.org/docs/16/tutorial-transactions.html).

Hàng guard được `SELECT ... FOR UPDATE` để hai writer tuân cùng giao thức không thay đồng thời cùng partition. Writer của ngày khác khóa hàng guard khác. Khóa được giữ đến khi transaction kết thúc. [Tài liệu PostgreSQL 16 về explicit locking](https://www.postgresql.org/docs/16/explicit-locking.html).

Guard không bảo vệ một writer khác cố ý bỏ giao thức và ghi trực tiếp vào target. Cần quyền và quy trình triển khai phù hợp. Primary key vẫn là lớp ràng buộc cuối cho trùng khóa.

Bài chọn replace partition thay vì chỉ UPSERT để nêu rõ tập đầu ra chính xác. Một UPSERT chỉ thêm/cập nhật có thể để lại hàng đã bị loại khỏi snapshot mới nếu không có bước xử lý hàng cũ. Trong lab snapshot không đổi, nhưng giao thức vẫn công bố trọn tập của partition.

## 8. DAG hoàn chỉnh

Lưu file `lab_backfill_no_duplicates_v1.py` vào nơi triển khai DAG của môi trường Airflow. Schema đã được tạo trước đó; DAG không tự tạo hoặc reset các bảng.

Không cấu hình Connection trả dict cursor cho bài này: code đọc các hàng dưới dạng tuple mặc định.

```python
from __future__ import annotations

from datetime import UTC, timedelta
import hashlib
import json

import pendulum

from airflow.exceptions import AirflowException
from airflow.providers.postgres.hooks.postgres import PostgresHook
from airflow.sdk import (
    DAG,
    CronDataIntervalTimetable,
    get_current_context,
    task,
)


CONNECTION_ID = "backfill_lab_pg"
PRODUCT_VERSION = "daily-orders-v1"
SOURCE_SNAPSHOT = "orders-snapshot-v1"
ALLOWED_PARTITIONS = {"2025-06-01", "2025-06-02", "2025-06-03"}
EXPECTED_METRICS = {
    "2025-06-01": (2, 30),
    "2025-06-02": (2, 70),
    "2025-06-03": (1, 0),
}


def interval_plan(context) -> dict:
    start = context.get("data_interval_start")
    end = context.get("data_interval_end")
    if start is None or end is None:
        raise ValueError("A non-empty data interval is required")
    if (
        start.tzinfo is None or start.utcoffset() is None
        or end.tzinfo is None or end.utcoffset() is None
    ):
        raise ValueError("Interval boundaries must include timezone")
    start = start.astimezone(UTC)
    end = end.astimezone(UTC)
    if (
        start.hour != 0 or start.minute != 0
        or start.second != 0 or start.microsecond != 0
        or end - start != timedelta(days=1)
    ):
        raise ValueError("This lab expects exactly one UTC day")
    partition = start.date().isoformat()
    if partition not in ALLOWED_PARTITIONS:
        raise ValueError("Use the bounded fixture backfill")
    return {
        "start": start,
        "end": end,
        "partition": partition,
        "product_version": PRODUCT_VERSION,
        "source_snapshot": SOURCE_SNAPSHOT,
    }


def normalized_payload(partition: str, rows: list[tuple]) -> bytes:
    value = {
        "product_version": PRODUCT_VERSION,
        "source_snapshot": SOURCE_SNAPSHOT,
        "partition": partition,
        "rows": [
            {
                "event_id": event_id,
                "event_at": event_at.astimezone(UTC).isoformat(
                    timespec="microseconds"
                ),
                "amount": int(amount),
            }
            for event_id, event_at, amount in rows
        ],
    }
    return json.dumps(
        value, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def replace_one_partition(context, plan: dict) -> dict:
    connection = PostgresHook(postgres_conn_id=CONNECTION_ID).get_conn()
    connection.autocommit = False
    try:
        with connection.cursor() as cursor:
            cursor.execute("SET LOCAL TIME ZONE 'UTC'")
            cursor.execute("SET LOCAL lock_timeout = '10s'")
            cursor.execute("SET LOCAL statement_timeout = '60s'")
            cursor.execute(
                """
                SELECT source_snapshot
                FROM backfill_lab_v1.partition_guard
                WHERE product_version = %s AND partition_date = %s::date
                FOR UPDATE
                """,
                (PRODUCT_VERSION, plan["partition"]),
            )
            guard = cursor.fetchone()
            if guard is None or guard[0] != SOURCE_SNAPSHOT:
                raise ValueError("Missing or incompatible partition guard")

            cursor.execute(
                """
                SELECT event_id, event_at, amount
                FROM backfill_lab_v1.raw_events
                WHERE source_snapshot = %s
                  AND event_at >= %s
                  AND event_at < %s
                ORDER BY ingest_id
                """,
                (SOURCE_SNAPSHOT, plan["start"], plan["end"]),
            )
            raw_rows = cursor.fetchall()
            by_event: dict = {}
            for event_id, event_at, amount in raw_rows:
                value = (event_at, int(amount))
                if event_id in by_event and by_event[event_id] != value:
                    raise ValueError(f"Conflicting duplicate: {event_id}")
                by_event[event_id] = value
            selected = [
                (event_id, value[0], value[1])
                for event_id, value in sorted(by_event.items())
            ]

            cursor.execute(
                """
                SELECT event_id, event_at, amount
                FROM backfill_lab_v1.expected_detail
                WHERE product_version = %s
                  AND partition_date = %s::date
                  AND source_snapshot = %s
                ORDER BY event_id
                """,
                (PRODUCT_VERSION, plan["partition"], SOURCE_SNAPSHOT),
            )
            expected = cursor.fetchall()
            if selected != expected:
                raise ValueError("Source selection differs from fixture oracle")
            expected_count, expected_total = EXPECTED_METRICS[plan["partition"]]
            total = sum(row[2] for row in selected)
            if len(selected) != expected_count or total != expected_total:
                raise ValueError("Oracle metrics differ from lab contract")

            cursor.execute(
                """
                SELECT count(*)
                FROM backfill_lab_v1.order_detail
                WHERE product_version = %s AND partition_date = %s::date
                """,
                (PRODUCT_VERSION, plan["partition"]),
            )
            before_count = int(cursor.fetchone()[0])

            cursor.execute(
                """
                DELETE FROM backfill_lab_v1.order_detail
                WHERE product_version = %s AND partition_date = %s::date
                """,
                (PRODUCT_VERSION, plan["partition"]),
            )
            cursor.executemany(
                """
                INSERT INTO backfill_lab_v1.order_detail
                    (product_version, partition_date, event_id,
                     event_at, amount, source_snapshot)
                VALUES (%s, %s::date, %s, %s, %s, %s)
                """,
                [
                    (
                        PRODUCT_VERSION, plan["partition"], event_id,
                        event_at, amount, SOURCE_SNAPSHOT,
                    )
                    for event_id, event_at, amount in selected
                ],
            )

            cursor.execute(
                """
                SELECT event_id, event_at, amount, source_snapshot
                FROM backfill_lab_v1.order_detail
                WHERE product_version = %s AND partition_date = %s::date
                ORDER BY event_id
                """,
                (PRODUCT_VERSION, plan["partition"]),
            )
            actual = cursor.fetchall()
            expected_actual = [
                (event_id, event_at, amount, SOURCE_SNAPSHOT)
                for event_id, event_at, amount in expected
            ]
            if actual != expected_actual:
                raise ValueError("Readback inside transaction failed")
            payload_hash = hashlib.sha256(
                normalized_payload(plan["partition"], selected)
            ).hexdigest()

            cursor.execute(
                """
                INSERT INTO backfill_lab_v1.write_audit
                    (dag_id, run_id, task_id, try_number,
                     product_version, partition_date, source_snapshot,
                     raw_count, unique_count, duplicate_count,
                     before_count, after_count, total_amount, payload_sha256)
                VALUES
                    (%s, %s, %s, %s, %s, %s::date, %s,
                     %s, %s, %s, %s, %s, %s, %s)
                RETURNING audit_id
                """,
                (
                    context["dag"].dag_id,
                    context["run_id"],
                    context["task"].task_id,
                    int(context["ti"].try_number),
                    PRODUCT_VERSION,
                    plan["partition"],
                    SOURCE_SNAPSHOT,
                    len(raw_rows),
                    len(selected),
                    len(raw_rows) - len(selected),
                    before_count,
                    len(actual),
                    total,
                    payload_hash,
                ),
            )
            audit_id = int(cursor.fetchone()[0])

        connection.commit()
        return {
            "audit_id": audit_id,
            "partition": plan["partition"],
            "product_version": PRODUCT_VERSION,
            "source_snapshot": SOURCE_SNAPSHOT,
            "raw_count": len(raw_rows),
            "unique_count": len(selected),
            "duplicate_count": len(raw_rows) - len(selected),
            "before_count": before_count,
            "after_count": len(actual),
            "total": total,
            "payload_sha256": payload_hash,
        }
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


with DAG(
    dag_id="lab_backfill_no_duplicates_v1",
    schedule=CronDataIntervalTimetable("0 0 * * *", timezone="UTC"),
    start_date=pendulum.datetime(2025, 6, 1, tz="UTC"),
    catchup=False,
    is_paused_upon_creation=True,
    max_active_runs=2,
    default_args={
        "retries": 1,
        "retry_delay": timedelta(seconds=30),
        "execution_timeout": timedelta(minutes=3),
    },
    tags=["lab", "backfill", "idempotency"],
) as dag:

    @task
    def publish_partition() -> dict:
        context = get_current_context()
        plan = interval_plan(context)
        fail_after_commit = (
            (context["dag_run"].conf or {}).get("fail_after_commit", False)
        )
        if type(fail_after_commit) is not bool:
            raise ValueError("fail_after_commit must be a JSON boolean")

        committed = replace_one_partition(context, plan)
        print(json.dumps({
            "phase": "COMMITTED",
            "run_id": context["run_id"],
            **committed,
        }, sort_keys=True))

        store = context["task_state_store"]
        injected = store.get("lab_post_commit_failure_v1", default=False)
        if fail_after_commit and not injected:
            store.set(
                "lab_post_commit_failure_v1",
                True,
                retention=timedelta(days=2),
            )
            raise AirflowException(
                "LAB_FAILURE_AFTER_COMMIT: target already contains data; "
                "retry must preserve the business result"
            )
        return committed

    @task(retries=0)
    def verify_partition(committed: dict) -> None:
        context = get_current_context()
        plan = interval_plan(context)
        if committed["partition"] != plan["partition"]:
            raise ValueError("Descriptor belongs to a different partition")
        connection = PostgresHook(postgres_conn_id=CONNECTION_ID).get_conn()
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT event_id, event_at, amount
                    FROM backfill_lab_v1.order_detail
                    WHERE product_version = %s AND partition_date = %s::date
                    ORDER BY event_id
                    """,
                    (PRODUCT_VERSION, plan["partition"]),
                )
                rows = cursor.fetchall()
                cursor.execute(
                    """
                    SELECT event_id, event_at, amount
                    FROM backfill_lab_v1.expected_detail
                    WHERE product_version = %s AND partition_date = %s::date
                    ORDER BY event_id
                    """,
                    (PRODUCT_VERSION, plan["partition"]),
                )
                expected = cursor.fetchall()
            if rows != expected:
                raise ValueError("Post-commit verification differs from oracle")
            digest = hashlib.sha256(
                normalized_payload(plan["partition"], rows)
            ).hexdigest()
            if digest != committed["payload_sha256"]:
                raise ValueError("Post-commit payload hash differs")
            print(json.dumps({
                "status": "PASS",
                "partition": plan["partition"],
                "rows": len(rows),
                "total": sum(row[2] for row in rows),
                "payload_sha256": digest,
            }, sort_keys=True))
        finally:
            connection.close()

    verify_partition(publish_partition())
```

## 9. Vì sao lỗi sau commit là phép thử quan trọng?

Các điểm lỗi khác nhau cho kết quả khác nhau:

```text
trước transaction
    -> chưa có thay đổi

sau DELETE nhưng trước COMMIT
    -> rollback nếu transaction không hoàn tất

sau COMMIT nhưng trước khi Airflow nhận success
    -> dữ liệu đã có, task vẫn có thể retry
```

Ca `fail_after_commit=true` đặt lỗi ở nhánh thứ ba. Retry thực hiện lại replace partition từ cùng snapshot, nên target giữ cùng tập hàng.

Cờ trong task state store chỉ giúp lỗi thí nghiệm xảy ra một lần qua retry. Nó không phải cơ chế chống trùng của sink. Ngay cả nếu cờ không còn và phép ghi lặp thêm lần nữa, giao thức dữ liệu vẫn phải giữ cùng nội dung.

Không dùng cờ “đã chạy” trong bộ nhớ worker để bảo vệ dữ liệu. Cờ đó mất khi worker restart; database transaction và khóa nghiệp vụ mới thực thi các ràng buộc đầu ra của bài.

Audit được ghi cùng transaction target. Nếu commit thành công nhưng phản hồi commit bị mất, Airflow có thể chưa biết; retry vẫn an toàn về trạng thái cuối. Audit có thể ghi nhiều commit cho cùng ý định, đúng với lịch sử quan sát ở sink.

Field `committed_recorded_at` là thời gian ghi audit trong transaction, không phải một phép đo chính xác thời điểm disk commit hoặc thời điểm task success. Không dùng nó làm event time hoặc partition.

## 10. Parse DAG và backfill lần đầu

Kiểm tra trong môi trường Airflow:

```bash
airflow version
airflow dags list-import-errors
airflow dags list
```

DAG mới phải đang paused. Với DAG ID đã tồn tại, `is_paused_upon_creation` không tự áp lại; xem trạng thái thật trước khi chạy.

Xem kế hoạch phạm vi:

```bash
airflow backfill create --dag-id lab_backfill_no_duplicates_v1 --from-date 2025-06-01T00:00:00+00:00 --to-date 2025-06-03T00:00:00+00:00 --reprocess-behavior none --max-active-runs 2 --dry-run
```

Trong UI, chọn **Trigger → Backfill**, nhập cùng From/To, **Missing Runs**, Max active runs = 2. Chọn **Drain** nếu DAG paused để xử lý backfill mà không nhận scheduled run ngoài fixture.

Airflow backfill có lựa chọn tạo run còn thiếu, run lỗi hoặc chạy lại cả run đã hoàn tất. Giới hạn active runs của backfill độc lập với giới hạn DAG, nên đặt rõ cả hai. [Tài liệu Airflow về backfill](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/backfill.html).

Chưa bật `fail_after_commit` trong lần đầu. Cần có ba run với interval D1, D2, D3; log verify tương ứng 2/30, 2/70, 1/0.

Mỗi interval có transaction riêng. Một backfill ba ngày **không** là một transaction chung: D1 có thể commit trước khi D2 thất bại. Bước đối chiếu cuối phải phát hiện thiếu bất kỳ partition nào.

Nếu môi trường không hỗ trợ lựa chọn Drain, dùng quy trình backfill được môi trường hỗ trợ và giữ lịch thường khỏi tạo ngày hiện tại ngoài fixture. Không bỏ guard ngày chỉ để làm task xanh.

## 11. Đối chiếu lần đầu: khóa, số hàng và tổng

Chạy SQL sau trong database lab sau khi cả ba interval đã hoàn tất.

### Tập khóa và giá trị chi tiết

```sql
SELECT partition_date, event_id, event_at, amount
FROM backfill_lab_v1.order_detail
WHERE product_version = 'daily-orders-v1'
ORDER BY partition_date, event_id;
```

Kỳ vọng đúng năm hàng nghiệp vụ:

```text
2025-06-01  E1  ...  10
2025-06-01  E2  ...  20
2025-06-02  E3  ...  30
2025-06-02  E4  ...  40
2025-06-03  E5  ...   0
```

PostgreSQL có thể hiển thị timestamp theo timezone session. Để xem UTC:

```sql
SET TIME ZONE 'UTC';
```

### Metric theo partition, kể cả partition bị thiếu

```sql
WITH requested(partition_date) AS (
    VALUES (DATE '2025-06-01'),
           (DATE '2025-06-02'),
           (DATE '2025-06-03')
)
SELECT r.partition_date,
       count(t.event_id) AS row_count,
       count(DISTINCT t.event_id) AS distinct_keys,
       coalesce(sum(t.amount), 0) AS total_amount
FROM requested AS r
LEFT JOIN backfill_lab_v1.order_detail AS t
  ON t.product_version = 'daily-orders-v1'
 AND t.partition_date = r.partition_date
GROUP BY r.partition_date
ORDER BY r.partition_date;
```

Kỳ vọng:

```text
partition_date | row_count | distinct_keys | total_amount
2025-06-01     | 2         | 2             | 30
2025-06-02     | 2         | 2             | 70
2025-06-03     | 1         | 1             | 0
```

Dùng danh sách requested làm bên trái giúp nhìn thấy ngày bị thiếu. Nếu chỉ GROUP BY target, một partition không có hàng sẽ biến mất khỏi kết quả thay vì hiện count 0.

### Metric toàn sản phẩm phiên bản này

```sql
SELECT count(*) AS rows,
       count(DISTINCT (product_version, partition_date, event_id)) AS keys,
       coalesce(sum(amount), 0) AS total_amount
FROM backfill_lab_v1.order_detail
WHERE product_version = 'daily-orders-v1';
```

Kỳ vọng: rows = 5, keys = 5, total_amount = 100.

Không chỉ lọc ba ngày trong mọi truy vấn rồi bỏ qua dữ liệu ngày lạ. Truy vấn toàn product version và phép so với oracle bên dưới sẽ phát hiện hàng ngoài phạm vi nếu chúng xuất hiện.

### Kiểm tra khóa trùng vật lý

```sql
SELECT product_version, partition_date, event_id, count(*)
FROM backfill_lab_v1.order_detail
GROUP BY product_version, partition_date, event_id
HAVING count(*) > 1;
```

Kỳ vọng 0 hàng. Primary key đã làm lớp cưỡng chế nên truy vấn này thường trả rỗng. Tuy vậy, 0 khóa trùng chưa chứng minh không thiếu khóa hoặc đúng amount.

## 12. Kiểm tra thiếu/thừa khóa và toàn bộ payload

### Tập khóa hai chiều

```sql
WITH actual_keys AS (
    SELECT product_version, partition_date, event_id
    FROM backfill_lab_v1.order_detail
    WHERE product_version = 'daily-orders-v1'
),
expected_keys AS (
    SELECT product_version, partition_date, event_id
    FROM backfill_lab_v1.expected_detail
    WHERE product_version = 'daily-orders-v1'
)
SELECT 'missing_key' AS difference, d.*
FROM (
    SELECT * FROM expected_keys
    EXCEPT
    SELECT * FROM actual_keys
) AS d
UNION ALL
SELECT 'extra_key', d.*
FROM (
    SELECT * FROM actual_keys
    EXCEPT
    SELECT * FROM expected_keys
) AS d;
```

Kỳ vọng 0 hàng.

### Nội dung có xét số lần xuất hiện

```sql
WITH actual AS (
    SELECT product_version, partition_date, event_id,
           event_at, amount, source_snapshot
    FROM backfill_lab_v1.order_detail
    WHERE product_version = 'daily-orders-v1'
),
expected AS (
    SELECT product_version, partition_date, event_id,
           event_at, amount, source_snapshot
    FROM backfill_lab_v1.expected_detail
    WHERE product_version = 'daily-orders-v1'
)
SELECT 'missing_or_changed' AS difference, d.*
FROM (
    SELECT * FROM expected
    EXCEPT ALL
    SELECT * FROM actual
) AS d
UNION ALL
SELECT 'extra_or_changed', d.*
FROM (
    SELECT * FROM actual
    EXCEPT ALL
    SELECT * FROM expected
) AS d;
```

Kỳ vọng 0 hàng.

`EXCEPT ALL` giữ ý nghĩa số lần xuất hiện, hữu ích khi chuyển cùng cách kiểm tra sang sink không có primary key. Trong target hiện tại, primary key đã ngăn duplicate vật lý nhưng phép so payload vẫn phát hiện timestamp/amount/snapshot sai.

Một payload bị đổi amount sẽ thường xuất hiện hai dòng chênh lệch: dòng expected bị thiếu và dòng actual mới bị thừa. Đó là một sai lệch nội dung, không phải hai sự kiện nghiệp vụ mới.

## 13. Capture baseline một lần, sau khi oracle đạt

Baseline dùng để chứng minh replay không làm đổi kết quả đã xác nhận. Nó không thay thế oracle: đầu ra sai ổn định vẫn là sai.

SQL capture sau có guard:

- Target phải khớp toàn bộ oracle.
- Baseline phải còn rỗng.
- Target bị khóa ghi trong thời gian capture ngắn để tránh ảnh chụp xen giữa các writer.

```sql
BEGIN;

LOCK TABLE backfill_lab_v1.order_detail IN SHARE MODE;

DO $capture$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM (
            (
                SELECT product_version, partition_date, event_id,
                       event_at, amount, source_snapshot
                FROM backfill_lab_v1.expected_detail
                WHERE product_version = 'daily-orders-v1'
                EXCEPT ALL
                SELECT product_version, partition_date, event_id,
                       event_at, amount, source_snapshot
                FROM backfill_lab_v1.order_detail
                WHERE product_version = 'daily-orders-v1'
            )
            UNION ALL
            (
                SELECT product_version, partition_date, event_id,
                       event_at, amount, source_snapshot
                FROM backfill_lab_v1.order_detail
                WHERE product_version = 'daily-orders-v1'
                EXCEPT ALL
                SELECT product_version, partition_date, event_id,
                       event_at, amount, source_snapshot
                FROM backfill_lab_v1.expected_detail
                WHERE product_version = 'daily-orders-v1'
            )
        ) AS differences
    ) THEN
        RAISE EXCEPTION 'Target differs from independent oracle';
    END IF;

    IF EXISTS (SELECT 1 FROM backfill_lab_v1.baseline_detail) THEN
        RAISE EXCEPTION 'Baseline already exists; do not recapture';
    END IF;
END
$capture$;

INSERT INTO backfill_lab_v1.baseline_detail
    (product_version, partition_date, event_id,
     event_at, amount, source_snapshot)
SELECT product_version, partition_date, event_id,
       event_at, amount, source_snapshot
FROM backfill_lab_v1.order_detail
WHERE product_version = 'daily-orders-v1';

COMMIT;
```

Không chạy capture lại sau replay. Nếu kết quả sau replay sai rồi baseline được cập nhật theo nó, phép so trước/sau mất ý nghĩa.

Bài không cấp quyền sửa oracle/baseline cho task. Có thể thu hồi quyền ghi các bảng đó khỏi tài khoản task sau khi setup/capture, theo cách quản trị của lab.

## 14. Replay toàn bộ ba interval

Tạo backfill thứ hai trên D1–D3:

| Tham số | Giá trị |
|---|---|
| From | 2025-06-01T00:00:00+00:00 |
| To | 2025-06-03T00:00:00+00:00 |
| Reprocess | All Runs, CLI tương ứng `completed` |
| Max active runs | 2 |
| Config | `fail_after_commit=false` hoặc không truyền |
| DAG paused | Dùng quy trình Drain như lần đầu |

Nếu dùng **Missing Runs**, Airflow có thể không tạo lần chạy mới cho những ngày đã tồn tại. Không thấy dữ liệu tăng trong một backfill không thực sự chạy lại chưa chứng minh khả năng replay.

Sau khi hoàn tất, chạy lại toàn bộ truy vấn ở mục 11–12. Target vẫn phải 5 hàng, 5 khóa, tổng 100, không chênh lệch oracle.

So với baseline:

```sql
WITH actual AS (
    SELECT product_version, partition_date, event_id,
           event_at, amount, source_snapshot
    FROM backfill_lab_v1.order_detail
    WHERE product_version = 'daily-orders-v1'
),
baseline AS (
    SELECT product_version, partition_date, event_id,
           event_at, amount, source_snapshot
    FROM backfill_lab_v1.baseline_detail
    WHERE product_version = 'daily-orders-v1'
)
SELECT 'removed_from_baseline' AS difference, d.*
FROM (
    SELECT * FROM baseline
    EXCEPT ALL
    SELECT * FROM actual
) AS d
UNION ALL
SELECT 'added_to_baseline', d.*
FROM (
    SELECT * FROM actual
    EXCEPT ALL
    SELECT * FROM baseline
) AS d;
```

Kỳ vọng 0 hàng.

Kiểm tra audit:

```sql
SELECT partition_date,
       count(*) AS committed_writes,
       count(DISTINCT payload_sha256) AS payload_versions,
       min(after_count) AS min_rows,
       max(after_count) AS max_rows,
       min(total_amount) AS min_total,
       max(total_amount) AS max_total
FROM backfill_lab_v1.write_audit
WHERE product_version = 'daily-orders-v1'
GROUP BY partition_date
ORDER BY partition_date;
```

Sau hai backfill sạch, mỗi partition thường có 2 committed writes, payload_versions = 1. Nếu có retry kỹ thuật, số commit có thể cao hơn 2; điều cần đối chiếu là payload vẫn thống nhất và target đúng.

Không yêu cầu audit ID liên tiếp. Sequence có thể có khoảng trống nếu transaction rollback; khoảng trống đó không phải bằng chứng mất dữ liệu nghiệp vụ.

## 15. Replay một phần và bảo vệ partition lân cận

Chạy backfill mới chỉ D2:

```text
From = 2025-06-02T00:00:00+00:00
To   = 2025-06-02T00:00:00+00:00
Reprocess = All Runs
```

Sau khi hoàn tất:

- D2 vẫn E3/E4, 2 hàng, tổng 70.
- D1 vẫn E1/E2, 2 hàng, tổng 30.
- D3 vẫn E5, 1 hàng, tổng 0.
- So toàn bộ target với baseline vẫn 0 chênh lệch.
- Audit của D2 có thêm commit, D1/D3 không tăng do backfill này.

Truy vấn audit theo run ID thực tế để xác định phạm vi:

```sql
SELECT run_id, partition_date, before_count, after_count,
       total_amount, payload_sha256
FROM backfill_lab_v1.write_audit
WHERE product_version = 'daily-orders-v1'
ORDER BY audit_id;
```

Nếu replay D2 làm D1/D3 biến mất, nhiều khả năng có DELETE không giới hạn hoặc TRUNCATE toàn bảng. Không sửa bằng cách chạy lại mọi ngày rồi bỏ qua nguyên nhân.

Nếu D2 xanh nhưng không có commit mới, kiểm tra reprocess behavior, run đang queued/running hoặc backfill chưa được thực thi. Cần chứng minh code đã xử lý lại đúng phạm vi.

## 16. Lỗi sau commit rồi retry cùng interval

Tạo backfill riêng chỉ D1, chọn All Runs và Advanced Config:

```json
{
  "fail_after_commit": true
}
```

Diễn biến mong đợi:

1. Attempt đầu thay D1, ghi audit và COMMIT.
2. Log có `phase=COMMITTED`.
3. Task ném `LAB_FAILURE_AFTER_COMMIT`.
4. Task vào chờ retry.
5. Attempt sau đọc cùng data interval, replace lại D1.
6. Cờ thí nghiệm đã lưu nên không ném lỗi lần hai.
7. Downstream verify đạt.

Có thể kiểm tra target khi task đang chờ retry: dữ liệu D1 đã có 2 hàng/tổng 30 dù attempt đang lỗi. Sau retry, vẫn 2/30.

Audit cho hai lần commit của thí nghiệm phải cho thấy:

| Giá trị | Attempt đầu | Attempt sau |
|---|---:|---:|
| before_count | 2 | 2 |
| after_count | 2 | 2 |
| unique_count | 2 | 2 |
| duplicate_count | 1 | 1 |
| total_amount | 30 | 30 |
| payload_sha256 | H | Cùng H |

Trong kịch bản lý tưởng không có retry khác, bốn đợt thực hành lần lượt tạo 3 + 3 + 1 + 2 = 9 dòng audit, trong khi target vẫn 5 hàng. Con số audit là hỗ trợ diễn giải, không phải một điều kiện cứng nếu môi trường có thêm lỗi/retry đã được ghi nhận.

Nếu attempt đầu lỗi trước commit, đó là kiểm tra rollback chứ chưa phải ca lỗi sau commit. Cần đọc log và audit để biết đúng điểm lỗi.

Nếu Airflow đã hết retry nhưng target đúng, không tự đánh dấu toàn pipeline là hoàn tất: task downstream có thể chưa kiểm tra, và trạng thái điều phối vẫn cần được xử lý. Đồng thời không suy task fail nghĩa là target chưa ghi gì.

## 17. Vì sao cần cả khóa, count, tổng và payload?

Các phép đo bổ sung cho nhau:

| Phép kiểm tra | Phát hiện được | Có thể bỏ sót |
|---|---|---|
| Count | Phình hoặc thiếu số hàng | Thiếu một hàng và thừa một hàng khác |
| Distinct key | Trùng khóa hoặc số khóa sai | Sai tập khóa nhưng cùng số lượng |
| Tổng amount | Phình/thiếu giá trị ròng | Sai lệch bù nhau, hàng giá trị 0 |
| Tập khóa hai chiều | Khóa thiếu/thừa | Amount/timestamp sai trên đúng khóa |
| Payload diff | Sai nội dung trong cột được so | Cột không được đưa vào phép so |
| Baseline diff | Thay đổi sau replay | Đầu ra sai ngay từ lần baseline |
| Oracle diff | Sai so với hợp đồng fixture | Oracle cũng bị sửa sai hoặc thiếu phạm vi |

Hai phản ví dụ:

### Thay nhầm khóa nhưng giữ count và tổng

Nếu E1=10 bị thay bằng E99=10:

```text
row_count = 5
distinct_keys = 5
total_amount = 100
```

Ba con số vẫn “đúng”. Tập khóa phát hiện thiếu E1 và thừa E99.

### Hai amount sai bù nhau

Nếu E1 đổi 10 → 11, E2 đổi 20 → 19:

```text
tập khóa = không đổi
row_count = 5
total_amount = 100
```

Chỉ so tổng không thấy lỗi. Payload diff hoặc hash chuẩn hóa của toàn payload phát hiện thay đổi.

Không cần sửa bảng lab thật để hiểu các phản ví dụ. Có thể dựng chúng bằng CTE/biến trong một script độc lập. Giữ baseline nguyên vẹn để bài thực hành chính còn đối chiếu được.

Với D3, xóa E5 làm count từ 1 xuống 0 nhưng tổng vẫn 0. Đây là lý do fixture có giá trị 0 và truy vấn metric dùng danh sách partition được yêu cầu.

Hash SHA-256 trong audit giúp kiểm tra nhanh nội dung chuẩn hóa của một partition nhỏ. Nó là bằng chứng bổ sung, không thay việc xác nhận tập cột, thứ tự chuẩn hóa và oracle. Với quy mô lớn, cần thiết kế digest/phân đoạn và phương pháp đối chiếu phù hợp, không nhất thiết collect toàn bộ vào worker.

## 18. Phân biệt duplicate nguồn với duplicate do ghi lại

Bài có hai nguy cơ riêng:

| Nguy cơ | Ví dụ | Cơ chế xử lý |
|---|---|---|
| Hàng nguồn được giao lại | Hai hàng E2 giống nhau | Dedup trước tính tổng/ghi |
| Cùng kết quả được thực thi lại | Backfill hoặc retry D1 nhiều lần | Khóa đúng hạt dữ liệu + replace partition transaction |

Nếu chỉ sửa sink mà không dedup nguồn, lần đầu D1 có thể tính tổng 50 thay vì 30 hoặc gặp lỗi primary key khi insert hai E2.

Nếu chỉ dedup nguồn nhưng sink append không có bảo vệ, lần đầu có 5 hàng/tổng 100, lần replay có 10 hàng/tổng 200. Business keys vẫn chỉ có 5 giá trị khác nhau, nên chênh lệch count và distinct keys giúp nhìn thấy lỗi.

Trong target có primary key của bài, append lại cùng khóa thường bị cơ sở dữ liệu từ chối thay vì âm thầm tạo duplicate. Khi đó task fail, chưa phải replay thành công. Giao thức replace giúp replay hoàn tất với kết quả đúng, không chỉ dựa vào việc constraint chặn sai.

Không dùng `ON CONFLICT DO NOTHING` để che mọi khác biệt. Một khóa đã có amount sai sẽ vẫn sai nếu bỏ qua bản mới; cần chính sách xác minh/cập nhật phù hợp. “Không insert thêm” chưa đồng nghĩa “đúng nội dung”.

Dedup của DAG hoạt động trên tập nguồn của interval, và oracle cố định xác minh fixture này. Với event ID có thể chuyển ngày hoặc xuất hiện ở nhiều interval trong nguồn production, cần hợp đồng dedup/di chuyển partition toàn cục. Không suy rằng một dictionary trong một task bảo vệ mọi partition lịch sử.

## 19. Snapshot thay đổi: replay không còn là cùng bài toán

Chứng minh idempotency ở đây có dạng:

```text
cùng interval
+ cùng snapshot
+ cùng code/hợp đồng
+ cùng trạng thái tham chiếu
    -> cùng trạng thái đầu ra nghiệp vụ
```

Nếu nguồn nhận dữ liệu muộn hoặc code đổi, output có thể cần khác một cách hợp lệ. Khi đó phải quyết định revision/sản phẩm nào được công bố, không so với baseline cũ rồi tự kết luận mọi thay đổi là duplicate.

Ví dụ sau lab:

- Snapshot v2 bổ sung E7=9 vào D1.
- Tổng đúng của D1 trong v2 là 39.
- Kết quả v1 vẫn là 30 nếu cần giữ lịch sử.
- Cần quy tắc đổi con trỏ công bố hoặc revision, không sửa snapshot v1 âm thầm.

Nếu cập nhật chỉ bằng UPSERT, cũng phải xử lý khóa bị loại hoặc event chuyển partition. Nếu replace, phải bảo đảm tập thay thế đã đầy đủ; replace từ một extract thiếu có thể xóa dữ liệu đúng.

Hàng guard trong bài gắn product/partition với snapshot. Trong production, có thể mở rộng thành registry phiên bản đầu vào/đầu ra, owner và trạng thái công bố. Một field `source_snapshot='v1'` không tự bảo đảm dữ liệu v1 không bị sửa bởi producer.

Code version cũng phải liên kết artifact thực: commit, package hoặc image digest. Đổi logic nhưng giữ tên `daily-orders-v1` làm phép đối chiếu khó diễn giải.

## 20. Đồng thời, tài nguyên và phạm vi nguyên tử

Hai interval khác nhau có thể chạy song song. Hai lần thay cùng interval cần cùng giao thức khóa guard.

Những giới hạn cần hiểu:

- Primary key bảo vệ trùng khóa target, không thay thế toàn bộ kế hoạch đồng thời.
- Guard row chỉ có tác dụng nếu mọi writer cùng khóa đúng hàng.
- Lock timeout có thể làm một attempt fail và retry; nó không cho phép bỏ khóa để “chạy nhanh”.
- Transaction ngắn của fixture không đại diện một lần load hàng tỷ hàng.
- Audit/target commit nguyên tử trong cùng PostgreSQL, nhưng Airflow state không commit chung với chúng.
- Ba interval độc lập không tạo một ảnh công bố nguyên tử cho toàn phạm vi.

Một consumer đọc D1 rồi D2 trong lúc backfill đang tiến triển có thể nhìn trạng thái các partition ở các mốc khác nhau. Nếu sản phẩm yêu cầu cả ba ngày cùng thuộc một epoch đã duyệt, cần manifest/version pointer hoặc quy trình công bố cấp sản phẩm.

Với dữ liệu lớn, thường nên chuẩn bị dữ liệu ngoài transaction khóa ngắn, xác minh staging rồi công bố bằng primitive phù hợp của sink. Không giữ transaction và row lock qua một job Spark dài chỉ để dùng cùng hình thức với fixture nhỏ.

Khi áp dụng cho dbt/Spark:

| Phần | Điều cần giữ |
|---|---|
| Điều phối | Interval/partition được truyền bất biến |
| Đọc | Snapshot/manifest xác định |
| Tính toán | Dedup và chất lượng có hợp đồng |
| Ghi | Transaction, partition replace hoặc version commit phù hợp sink |
| Đối chiếu | Khóa, số hàng, tổng, payload và phạm vi |
| Audit | Liên kết run/attempt/code/input/output |

Không sao chép DELETE+INSERT PostgreSQL sang object storage rồi giả định hai bước nguyên tử. Dùng giao thức của warehouse/lakehouse hoặc cơ chế công bố version tương ứng.

## 21. Khắc phục sự cố theo dấu vết

| Triệu chứng | Bằng chứng cần xem | Hướng xử lý |
|---|---|---|
| Backfill không tạo run mới | Reprocess behavior, run đang active | Chọn đúng All Runs và đợi run trước terminal |
| Một ngày mất khỏi metric | Danh sách requested so với GROUP BY target | Kiểm tra thiếu partition, không bỏ qua ngày 0 |
| D1 tổng 50 | Raw E2 có giao lại, dedup trước tổng chưa? | Xác minh dedup/fingerprint |
| Target count 10, tổng 200 | Sink có append cùng keys? | Sửa giao thức ghi và đối soát bản đã trùng |
| Task fail vì duplicate key | Khóa đúng nhưng insert lặp/dedup chưa đủ | Không chỉ bỏ constraint; sửa idempotent write |
| Một ngày replay xóa ngày khác | DELETE/TRUNCATE và predicate partition | Chặn writer, phục hồi theo snapshot |
| Count/tổng đúng, key diff khác | Sai khóa bù số lượng | Dùng full payload diff và nguồn oracle |
| Baseline đã tồn tại khi capture | Đã từng capture hay lab cũ? | Giữ nguyên, không recapture sau replay |
| Hash đổi nhưng tổng giữ nguyên | Payload, timestamp, snapshot hoặc chuẩn hóa | Đọc diff từng hàng trước khi kết luận |
| Audit tăng, target không tăng | Có nhiều commit replay hợp lệ? | Phân biệt lịch sử attempt và business rows |
| Task lỗi sau COMMITTED | DB đã ghi, Airflow chưa nhận success | Retry an toàn rồi verify; không giả định target rỗng |
| Lock timeout | Writer cùng partition hoặc transaction dài | Điều tra owner, giữ budget và retry có giới hạn |
| Raw thay trong lúc lab | Snapshot contract bị vi phạm | Dừng đối chiếu; không sửa oracle để hợp thức hóa |

Không reset target/baseline để xóa dấu vết sai trước khi ghi nhận nguyên nhân. Nếu cần một lần lab mới, tạo môi trường/schema riêng và thay đồng bộ các định danh trong code sau khi review, không xóa bừa dữ liệu đang dùng.

Không chạy cùng script setup thêm lần nữa trong schema hiện tại. Hành vi dừng ở `CREATE SCHEMA` là tín hiệu lab đã tồn tại, không phải yêu cầu thêm lệnh DROP.

## 22. Bài tập thực hành

1. Vì sao backfill From 01/06 đến To 03/06 có tổng khoảng dữ liệu kết thúc 04/06?
2. E3 tại 02/06 00:00 thuộc interval nào? Predicate nào ngăn cộng hai lần?
3. Raw trong phạm vi có bao nhiêu hàng và tổng bao nhiêu? Target đúng có bao nhiêu hàng/tổng?
4. Vì sao D3 không được xem là “không có dữ liệu” chỉ vì tổng bằng 0?
5. Một target có 5 hàng, 5 distinct keys, tổng 100. Có đủ kết luận đúng không? Nêu phản ví dụ.
6. Tại sao không dùng `run_id` trong primary key của bảng nghiệp vụ?
7. Nếu task đã commit rồi chết trước success, retry an toàn nhờ cơ chế nào?
8. Audit có 9 dòng nhưng target có 5 dòng. Điều đó có tự chứng minh duplicate không?
9. Backfill dùng Missing Runs sau khi đã chạy thành công; target không đổi. Vì sao chưa đủ chứng minh replay?
10. Tại sao baseline phải được kiểm tra với oracle trước capture và không được capture lại sau replay?
11. Một UPSERT cập nhật khóa còn tồn tại nhưng không xóa khóa đã rời snapshot. Điều gì còn thiếu?
12. Nếu producer đổi amount của E2 trong snapshot v1 sau baseline, cần xử lý thế nào?
13. Backfill D2 có làm D1/D3 thay đổi được không? Nêu truy vấn giúp phát hiện.
14. Nếu mọi writer không cùng khóa guard, constraint nào còn bảo vệ và điều gì chưa được bảo vệ?
15. Hãy lập báo cáo gồm số liệu trước/sau cho ba ca: replay toàn bộ, replay một phần và retry sau commit.

## 23. Tự đối chiếu

1. From/To chọn run theo lịch bao gồm mốc ngày cuối. D3 xử lý [03/06,04/06), nên phạm vi hợp là [01/06,04/06).
2. Thuộc D2. D1 dùng event_at < end, nên E3 không nằm trong D1.
3. Trong phạm vi có 6 raw rows, tổng 120 vì E2=20 lặp. Dedup còn 5 rows, tổng 100. Toàn snapshot 8 rows/tổng 175 là phạm vi khác.
4. D3 có E5 amount 0. Bỏ mất nó vẫn tổng 0 nhưng count/key/payload sai.
5. Chưa đủ. E1 có thể bị thay bằng E99 cùng amount 10, hoặc hai amount đổi +1/-1 giữ tổng. Cần exact key/payload comparison.
6. Run mới có ID mới; cùng event nghiệp vụ có thể được chấp nhận thêm lần nữa nếu khóa bao gồm run ID.
7. Cùng interval/snapshot/code được replace trong transaction; primary key và guard kiểm soát hạt dữ liệu/đồng thời. Không phải nhờ task chưa từng thử trước.
8. Không. Audit là lịch sử commit; target là trạng thái nghiệp vụ. Phải kiểm tra khóa và payload của target.
9. Có thể không có task nào thực sự chạy lại. Cần run/attempt/audit mới đúng phạm vi.
10. Baseline sai ổn định không chứng minh đúng; recapture sau replay sẽ xóa bằng chứng trước/sau.
11. Cần chính sách xử lý khóa không còn tồn tại, chẳng hạn delete có giới hạn hoặc replace trọn partition từ snapshot đầy đủ.
12. Đó là vi phạm snapshot bất biến. Dừng lab, điều tra; nếu là điều chỉnh hợp lệ thì tạo snapshot/revision mới và oracle mới có chủ ý.
13. Không theo hợp đồng. So target toàn product với baseline/oracle hai chiều sẽ phát hiện thay đổi ngoài D2.
14. Primary key vẫn ngăn duplicate cùng khóa. Nó không tự serialize cả quy trình thay tập partition hoặc ngăn writer ngoài giao thức xóa/sửa dữ liệu.
15. Báo cáo phải có interval thực tế, run/attempt, oracle/baseline diff và metric target. Audit tăng cần được giải thích riêng.

Bài thực hành mở rộng có thể thêm một partition hoàn toàn rỗng có manifest xác nhận đầy đủ. Khi đó cần một bảng trạng thái partition hoặc manifest để phân biệt “đã công bố rỗng” với “chưa từng được xử lý”; count 0 ở bảng chi tiết chưa đủ phân biệt hai trạng thái này.

## 24. Mẫu báo cáo kết quả

```text
DAG_ID=lab_backfill_no_duplicates_v1
AIRFLOW_VERSION=<thực tế>
POSTGRES_VERSION=<thực tế>
POSTGRES_PROVIDER_VERSION=<thực tế>
PRODUCT_VERSION=daily-orders-v1
SOURCE_SNAPSHOT=orders-snapshot-v1
TIMETABLE=CronDataIntervalTimetable(daily, UTC)

INITIAL:
  INTERVALS=D1,D2,D3
  D1_KEYS=E1,E2
  D1_ROWS=2
  D1_TOTAL=30
  D2_KEYS=E3,E4
  D2_ROWS=2
  D2_TOTAL=70
  D3_KEYS=E5
  D3_ROWS=1
  D3_TOTAL=0
  ROWS=5
  DISTINCT_BUSINESS_KEYS=5
  TOTAL=100
  ORACLE_KEY_DIFF=0
  ORACLE_PAYLOAD_DIFF=0
  BASELINE_CAPTURED=<bằng chứng>

FULL_REPLAY:
  EXECUTED_RUNS=<run IDs>
  ROWS=5
  TOTAL=100
  BASELINE_PAYLOAD_DIFF=0

PARTIAL_REPLAY_D2:
  EXECUTED_RUN=<run ID>
  D1_D3_UNCHANGED=<bằng chứng>
  BASELINE_PAYLOAD_DIFF=0

POST_COMMIT_RETRY_D1:
  COMMIT_BEFORE_TASK_ERROR=<audit/log>
  ATTEMPTS=<số thực tế>
  BEFORE_AFTER_ROWS=2,2
  BEFORE_AFTER_TOTAL=30,30
  PAYLOAD_HASH_MATCH=<bằng chứng>
  BASELINE_PAYLOAD_DIFF=0

AUDIT_COMMITTED_WRITES=<số thực tế và giải thích>
UNRESOLVED_DIFFERENCES=<NONE hoặc danh sách>
BLOCKERS=<nếu có>
```

Chỉ điền kết quả đạt sau khi tự thực hiện và đọc bằng chứng. Kết quả kỳ vọng trong tài liệu không thay số liệu quan sát.

Báo cáo cần giúp người khác phân biệt: có nhiều lần thực thi, có nhiều commit audit, nhưng trạng thái nghiệp vụ được công bố vẫn là cùng một tập khóa và giá trị đã kiểm chứng.

## 25. Phạm vi của kết luận “không ghi trùng”

Sau khi các bước đạt, có thể kết luận cho fixture và cấu hình đã thử:

> Chạy lại ba interval, chạy lại một interval và retry sau commit không làm tăng số hàng nghiệp vụ hoặc thay tập khóa/payload. Kết quả vẫn khớp oracle độc lập và baseline.

Không mở rộng kết luận đó thành bảo đảm exactly once cho mọi hệ thống ngoài, mọi snapshot hoặc mọi thao tác clear/nâng cấp. Dữ liệu vẫn có thể được ghi vật lý nhiều lần, audit tăng và database có chi phí WAL/bảo trì; điều được chứng minh là **trạng thái đầu ra nghiệp vụ không bị nhân đôi**.

Giữ log, audit, SQL diff và định danh code/snapshot. Khi môi trường hoặc giao thức công bố thay đổi, chạy lại các ca phù hợp để xác nhận bảo đảm vẫn còn đúng.
