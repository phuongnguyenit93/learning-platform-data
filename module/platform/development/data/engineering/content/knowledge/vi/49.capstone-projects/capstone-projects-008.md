# Điều phối batch, dbt và Spark bằng DAG có backfill

## 1. Mục tiêu của bài thực hành tổng hợp

Một pipeline chạy thành công hôm nay chưa chắc xử lý đúng dữ liệu của ba ngày trước. Bài capstone này thuộc phạm vi **DATA_ENGINEERING**: kết hợp thiết kế tầng dữ liệu, biến đổi bằng Spark, mô hình hóa bằng dbt, kiểm tra chất lượng và vận hành bằng một DAG có thể chạy lại an toàn.

Sau bài học, bạn cần chứng minh được rằng:

- Mỗi lần chạy xử lý đúng một khoảng thời gian dữ liệu, không phụ thuộc đồng hồ của máy thực thi.
- Spark và dbt dùng cùng ngày nghiệp vụ, phiên bản đầu vào và mã lần chạy.
- Retry không tạo bản ghi trùng; backfill không xóa dữ liệu của ngày khác.
- Chất lượng không đạt thì dữ liệu chưa được đưa sang tầng phục vụ.
- Có thể truy ngược một chỉ số về snapshot nguồn, mã nguồn và lần chạy đã xuất bản nó.

Đây là bài thực hành batch. Không biến nó thành bài streaming chỉ vì có sự kiện đến muộn. Không cần triển khai dịch vụ đám mây hay dùng dữ liệu thật. Toàn bộ tình huống dưới đây dùng dữ liệu giả lập và có thể chạy trong môi trường container cục bộ.

## 2. Tình huống và dữ liệu kiểm chứng

Một nhóm phân tích cần doanh thu đơn hàng theo ngày UTC. Nguồn cung cấp snapshot đầy đủ trạng thái đơn hàng thuộc một ngày, có thể phát hành lại snapshot đã sửa.

### 2.1. Hợp đồng dữ liệu

| Trường | Ý nghĩa |
|---|---|
| `order_id` | Khóa đơn hàng, không tái sử dụng |
| `event_time` | Thời điểm đặt hàng, có múi giờ, không đổi trong vòng đời đơn |
| `updated_at` | Thời điểm cập nhật trạng thái hoặc số tiền |
| `amount` | Giá trị đơn, đơn vị tiền tệ giả lập, tối đa hai chữ số thập phân |
| `status` | `completed` hoặc `cancelled` |

Quy ước của bài:

1. Ngày nghiệp vụ lấy từ `event_time` theo UTC, không lấy từ `updated_at`.
2. Với cùng `order_id`, giữ bản ghi có `updated_at` lớn nhất.
3. Hai bản ghi cùng khóa và cùng `updated_at` nhưng khác nội dung là lỗi nguồn. Không tùy tiện chọn một bản.
4. Doanh thu chỉ tính đơn ở trạng thái mới nhất là `completed`.
5. Tiền dùng kiểu thập phân chính xác; bài này không xử lý hoàn tiền hay nhiều loại tiền.
6. Snapshot là bản đầy đủ của ngày, không phải một tập delta. Vì vậy có thể thay toàn bộ ngày khi chạy lại.

Nếu nguồn chỉ cung cấp delta, thao tác “xóa ngày rồi nạp delta” sẽ làm mất các đơn không xuất hiện trong delta. Khi đó phải thiết kế lại bước hợp nhất trạng thái trước khi áp dụng bài này.

### 2.2. Bộ dữ liệu cơ sở

Các dòng sau biểu diễn dữ liệu nguồn của hai ngày liên tiếp:

| order_id | event_time | updated_at | amount | status |
|---|---|---|---:|---|
| O1001 | 2025-01-15T08:00:00Z | 2025-01-15T08:01:00Z | 100.00 | completed |
| O1002 | 2025-01-15T09:00:00Z | 2025-01-15T09:01:00Z | 50.00 | cancelled |
| O1002 | 2025-01-15T09:00:00Z | 2025-01-15T10:00:00Z | 80.00 | completed |
| O1003 | 2025-01-16T00:00:00Z | 2025-01-16T00:01:00Z | 40.00 | completed |

Snapshot ngày 15 chứa ba dòng đầu. Dòng đúng 00:00 ngày 16 thuộc snapshot ngày 16, không thuộc ngày 15. Snapshot ngày 17 rỗng nhưng có manifest xác nhận đã hoàn tất.

Mỗi snapshot có manifest, ví dụ:

```json
{
  "business_date": "2025-01-15",
  "window_start": "2025-01-15T00:00:00Z",
  "window_end": "2025-01-16T00:00:00Z",
  "revision": "v1",
  "complete": true,
  "row_count": 3,
  "sha256": "<sha256-cua-tep-du-lieu>"
}
```

Giá trị `sha256` phải được tính từ tệp thực tế, không giữ nguyên chuỗi minh họa. Manifest không thay thế việc kiểm tra schema, timestamp và chất lượng dữ liệu.

Tạo thêm revision `v2` cho ngày 15: thay số tiền ở bản cập nhật mới nhất của O1002 từ 80.00 thành 90.00, giữ nguyên các dữ kiện còn lại. Không sửa trực tiếp snapshot `v1` đã dùng cho một lần chạy.

## 3. Kiến trúc và ranh giới xuất bản

Chọn một cấu hình lab cụ thể:

- Airflow điều phối, với cú pháp DAG minh họa dành cho nhánh 2.10.
- Spark xử lý CSV nguồn và tạo Parquet trung gian.
- PostgreSQL chứa tầng silver, bảng dbt nội bộ và bảng serving.
- dbt Core cùng adapter PostgreSQL tương thích với nhau.
- Một volume dùng chung cho dữ liệu lab và artifact.

Khóa phiên bản chính xác của image, Spark, dbt và adapter trong repository thực hành. Ví dụ bên dưới là bộ khung tích hợp, không phải bộ Docker Compose cài đặt sẵn; các chương trình hỗ trợ được mô tả bằng hợp đồng để bạn triển khai và kiểm thử.

```mermaid
flowchart LR
    A[Snapshot bất biến + manifest] --> B[Spark chuẩn hóa và khử trùng]
    B --> C[Parquet theo lần chạy]
    C --> D[Kiểm tra và thay ngày trong silver]
    D --> E[dbt tạo bảng candidate]
    E --> F[dbt test và đối soát]
    F --> G[Xuất bản serving trong transaction]
    G --> H[Dashboard chỉ đọc serving]
```

Phân biệt ba trạng thái:

- **Đã tính toán:** Spark hoặc dbt đã tạo kết quả.
- **Đã kiểm tra:** dữ liệu thỏa các điều kiện chất lượng.
- **Đã xuất bản:** transaction cập nhật serving và sổ phát hành đã commit.

Một DAG không tạo ra transaction bao trùm tất cả các công cụ. Silver có thể đã được cập nhật trong khi dbt thất bại. Bảng candidate cũng có thể chứa kết quả chưa đạt kiểm tra. Vì vậy dashboard không được đọc trực tiếp hai tầng này.

Giữ riêng `serving.daily_sales`. Chỉ tác vụ cuối mới thay dữ liệu phục vụ sau khi toàn bộ gate đã qua. Nếu gate thất bại, phiên bản serving trước đó vẫn được giữ nguyên.

### 3.1. Bố trí artifact

```text
/opt/capstone/
  jobs/                         # chương trình hỗ trợ
  dbt/                          # project dbt
  data/raw/<date>/<revision>/    # dữ liệu và manifest bất biến
  data/work/<execution_key>/     # artifact riêng của một DAG run
  artifacts/<execution_key>/     # log, dbt manifest, run_results, đối soát
```

Worker của Airflow và tiến trình Spark phải nhìn thấy cùng dữ liệu. Một tệp chỉ có trên máy scheduler không tự xuất hiện trên executor. Khi chuyển sang cluster, thay đường dẫn cục bộ bằng storage dùng chung và cơ chế publish thích hợp.

Không truyền DataFrame hoặc nội dung CSV qua XCom. Chỉ truyền hoặc ghi những metadata nhỏ như URI, checksum, ngày xử lý và số dòng.

## 4. Thời gian: điều quan trọng nhất của backfill

DAG dùng lịch ngày theo UTC. Mỗi run xử lý khoảng nửa mở:

```text
[data_interval_start, data_interval_end)
```

Run cho ngày nghiệp vụ 2025-01-15 xử lý từ 00:00 ngày 15 đến trước 00:00 ngày 16. Trong lịch ngày này, logical date gắn với đầu khoảng, còn run theo lịch thường chỉ đủ điều kiện được tạo sau khi khoảng đã kết thúc.

Không dùng:

```python
# Sai cho backfill: ngày thực thi không phải ngày dữ liệu.
batch_date = datetime.now().date()
```

Dùng `data_interval_start` và `data_interval_end` do bộ điều phối cung cấp. Ngày trong tên thư mục, bộ lọc Spark, biến dbt và điều kiện DELETE phải được suy ra từ cùng hai giá trị này.

Nếu đổi sang ngày nghiệp vụ ở Asia/Ho_Chi_Minh, phải định nghĩa lại ranh giới lịch và phép ánh xạ timestamp nhất quán. Không chỉ cộng thêm bảy giờ ở một tác vụ.

### 4.1. Bốn khái niệm không nên đánh đồng

| Thao tác | Mục đích | Dữ liệu đầu vào |
|---|---|---|
| Retry task | Khôi phục lỗi tạm thời của một task | Cùng snapshot đã ghim cho run |
| Chạy lại run | Tính lại cùng khoảng đã xử lý | Phải nêu rõ revision giữ nguyên hay thay đổi |
| Catchup | Tự tạo các khoảng lịch còn thiếu theo cấu hình | Theo chính sách chọn snapshot |
| Backfill | Xử lý có chủ đích một dải khoảng lịch quá khứ | Danh sách ngày và revision đã được duyệt |

`catchup=False` tránh tự tạo một loạt run cũ khi đưa DAG lên lần đầu. Nó không thay thế quy trình backfill có kiểm soát và không có nghĩa pipeline không được phép xử lý quá khứ.

## 5. Thiết kế tính chạy lại an toàn

### 5.1. Khóa nghiệp vụ và khóa thực thi

- `business_date` xác định phạm vi dữ liệu được thay thế.
- `order_id` xác định đơn hàng.
- `execution_key` xác định một DAG run, dùng cho log và staging.
- `source_revision` cùng checksum xác định đầu vào thực tế.

Không dùng `execution_key` làm khóa nghiệp vụ để tránh trùng dữ liệu. Hai run khác nhau của cùng ngày vẫn phải tạo cùng kết quả nghiệp vụ nếu dùng cùng revision và mã nguồn.

Một run phải ghim revision vào manifest riêng ngay khi bắt đầu. Retry không được tự chuyển từ `v1` sang “latest”. Nếu revision không còn đọc được hoặc checksum thay đổi, fail thay vì âm thầm đọc dữ liệu khác.

### 5.2. Phạm vi thay thế

Trong lab, silver và serving đều thay toàn bộ một ngày bằng transaction:

```text
kiểm tra staging -> BEGIN -> khóa ghi -> DELETE ngày D
                 -> INSERT toàn bộ kết quả ngày D -> COMMIT
```

DELETE và INSERT không được commit riêng. Nếu không, người đọc có thể nhìn thấy một ngày rỗng hoặc một ngày mới nạp dở.

Không dùng append mù, và cũng không giả định MERGE theo khóa luôn xử lý được các dòng đã biến mất khỏi snapshot. Với snapshot đầy đủ, kết quả mới có thể phải xóa một đơn cũ không còn trong nguồn.

### 5.3. Cô lập lần thử Spark

Mỗi lần thử ghi vào một thư mục mới, ví dụ `work/<execution_key>/spark/<attempt_uuid>/`. Chỉ sau khi job hoàn tất mới đăng ký thư mục đó trong manifest đầu ra của run.

Một thư mục Parquet tồn tại không đủ chứng minh nó hoàn chỉnh. Khi retry, không đọc ngẫu nhiên thư mục dở của lần trước và không đánh dấu thành công chỉ dựa vào số tệp.

Với volume cục bộ có cùng filesystem, có thể thay manifest nhỏ bằng thao tác rename nguyên tử sau khi ghi xong. Không suy rộng rằng rename thư mục hoặc rename object là nguyên tử trên mọi object storage.

## 6. Bộ khung DAG tham chiếu

Để ưu tiên đúng đắn hơn tốc độ, lab chạy tối đa một DAG run cùng lúc. Mỗi chương trình hỗ trợ nhận cùng bộ biến môi trường và trả exit code khác 0 khi vi phạm hợp đồng.

```python
from datetime import timedelta
import hashlib
import json
import os
import subprocess

import pendulum
from airflow import DAG
from airflow.operators.python import PythonOperator

ROOT = "/opt/capstone"
DBT = f"{ROOT}/dbt"

def run_job(kind, data_interval_start=None,
            data_interval_end=None, run_id=None):
    start = data_interval_start.in_timezone("UTC")
    end = data_interval_end.in_timezone("UTC")
    if end - start != timedelta(days=1):
        raise ValueError("DAG nay chi nhan khoang mot ngay UTC")
    if start.hour or start.minute or start.second or start.microsecond:
        raise ValueError("Dau khoang phai la nua dem UTC")

    date = start.strftime("%Y-%m-%d")
    key = hashlib.sha256(
        f"capstone_batch_orders|{run_id}".encode("utf-8")
    ).hexdigest()[:24]

    env = dict(os.environ)
    env.update({
        "BUSINESS_DATE": date,
        "WINDOW_START": start.isoformat(),
        "WINDOW_END": end.isoformat(),
        "EXECUTION_KEY": key,
        "WORK_ROOT": f"{ROOT}/data/work/{key}",
        "ARTIFACT_ROOT": f"{ROOT}/artifacts/{key}",
    })

    # profiles.yml doc thong tin ket noi tu secret/env, khong tu ma DAG.
    dbt_common = [
        "--project-dir", DBT,
        "--profiles-dir", f"{ROOT}/config",
        "--vars", json.dumps({"batch_date": date}),
    ]
    commands = {
        "snapshot": ["python", f"{ROOT}/jobs/prepare_input.py"],
        "spark": [
            "spark-submit", f"{ROOT}/jobs/transform_orders.py"
        ],
        "silver": ["python", f"{ROOT}/jobs/publish_silver.py"],
        "dbt_run": [
            "dbt", "run", "--select", "mart_daily_sales_candidate",
            *dbt_common,
        ],
        "dbt_test": [
            "dbt", "test", "--select", "mart_daily_sales_candidate",
            *dbt_common,
        ],
        "reconcile": ["python", f"{ROOT}/jobs/reconcile.py"],
        "serving": ["python", f"{ROOT}/jobs/publish_serving.py"],
    }
    subprocess.run(
        commands[kind], env=env, cwd=ROOT, check=True,
        timeout=1800,
    )

with DAG(
    dag_id="capstone_batch_orders",
    start_date=pendulum.datetime(2025, 1, 1, tz="UTC"),
    schedule="0 0 * * *",
    catchup=False,
    max_active_runs=1,
    max_active_tasks=2,
    dagrun_timeout=timedelta(hours=2),
    default_args={
        "retries": 2,
        "retry_delay": timedelta(minutes=2),
        "retry_exponential_backoff": True,
        "execution_timeout": timedelta(minutes=35),
    },
    tags=["capstone", "batch", "backfill"],
) as dag:
    tasks = {}
    for kind in (
        "snapshot", "spark", "silver", "dbt_run",
        "dbt_test", "reconcile", "serving"
    ):
        tasks[kind] = PythonOperator(
            task_id=kind,
            python_callable=run_job,
            op_kwargs={"kind": kind},
            pool="capstone_batch",
            do_xcom_push=False,
        )

    (
        tasks["snapshot"] >> tasks["spark"] >> tasks["silver"]
        >> tasks["dbt_run"] >> tasks["dbt_test"]
        >> tasks["reconcile"] >> tasks["serving"]
    )
```

Điều kiện chạy ví dụ:

- Tạo pool `capstone_batch` với một slot trước khi chạy.
- Worker có Python, Spark CLI, Java, dbt CLI và driver kết nối cần thiết.
- Bản dbt project trong worker phải đúng commit dùng cho run.
- Mỗi script tạo thư mục artifact cần thiết và phát sinh lỗi rõ ràng nếu thiếu cấu hình.
- Không đặt mật khẩu hoặc token trực tiếp vào DAG, biến CLI hay log.

Code không gọi mạng ở thời điểm import DAG. Nó dùng danh sách đối số cho subprocess thay vì ghép một chuỗi shell từ dữ liệu đầu vào.

Tất cả các cạnh dùng quy tắc mặc định `all_success`. Không thêm một task cuối luôn thành công với `all_done` rồi coi trạng thái xanh của task đó là bằng chứng toàn pipeline thành công. Trong Airflow, cách tổ chức task lá có thể ảnh hưởng kết quả DagRun; hãy kiểm thử cả nhánh lỗi.

### 6.1. Hợp đồng của các chương trình hỗ trợ

| Chương trình | Trách nhiệm bắt buộc |
|---|---|
| prepare_input.py | Chọn revision theo kế hoạch; ghim manifest vào WORK_ROOT; kiểm checksum, complete và khoảng dữ liệu |
| transform_orders.py | Đọc manifest đã ghim; chuẩn hóa, kiểm dữ liệu, dedup; ghi Parquet vào attempt riêng và đăng ký output khi hoàn tất |
| publish_silver.py | Nạp Parquet vào staging tạm; kiểm lại schema, khóa, phạm vi; thay đúng ngày trong silver bằng một transaction |
| reconcile.py | So sánh candidate với control độc lập và manifest; lưu kết quả; exit khác 0 nếu lệch |
| publish_serving.py | Chỉ nhận đối soát PASS của đúng run; khóa ghi; thay ngày serving và ghi sổ phát hành trong cùng transaction |

dbt và Spark chỉ ghi ở phạm vi được cấp. Tài khoản đọc dashboard chỉ có quyền đọc serving. Nếu không có phân quyền hoặc tách schema tương đương, ranh giới “chưa xuất bản” chỉ là quy ước, không phải hàng rào kỹ thuật.

## 7. Biến đổi Spark: đúng grain trước khi tính doanh thu

Phần cốt lõi dưới đây giả định wrapper đã kiểm checksum, đọc CSV bằng schema khai báo và lấy `input_path`, `attempt_path` từ manifest. Đây là đoạn tích hợp vào `transform_orders.py`, không phải script độc lập.

```python
from pyspark.sql import functions as F, Window

spark.conf.set("spark.sql.session.timeZone", "UTC")

# raw co cac cot order_id, event_time, updated_at, amount, status.
# amount ban dau la chuoi de loi cast khong bi che khuat.
df = raw.select(
    F.trim("order_id").alias("order_id"),
    F.to_timestamp("event_time").alias("event_ts"),
    F.to_timestamp("updated_at").alias("updated_ts"),
    F.col("amount").cast("decimal(18,2)").alias("amount"),
    F.col("status"),
)

invalid = (
    F.col("order_id").isNull() | (F.col("order_id") == "")
    | F.col("event_ts").isNull()
    | F.col("updated_ts").isNull()
    | F.col("amount").isNull()
    | (F.col("amount") < 0)
    | F.col("status").isNull()
    | (~F.col("status").isin("completed", "cancelled"))
)
if df.filter(invalid).limit(1).count():
    raise ValueError("Du lieu khong hop le")

# window_start/window_end la ISO timestamp co UTC offset tu DAG.
outside = (
    (F.col("event_ts") < F.to_timestamp(F.lit(window_start)))
    | (F.col("event_ts") >= F.to_timestamp(F.lit(window_end)))
)
if df.filter(outside).limit(1).count():
    raise ValueError("Snapshot chua du lieu ngoai khoang")

conflicts = (
    df.groupBy("order_id", "updated_ts")
      .agg(F.countDistinct(
          F.struct("event_ts", "amount", "status")
      ).alias("variants"))
      .filter(F.col("variants") > 1)
)
if conflicts.limit(1).count():
    raise ValueError("Cung khoa/thoi diem cap nhat nhung khac noi dung")

moved = (
    df.groupBy("order_id")
      .agg(F.countDistinct("event_ts").alias("event_versions"))
      .filter(F.col("event_versions") > 1)
)
if moved.limit(1).count():
    raise ValueError("event_time cua don hang bi thay doi")

w = Window.partitionBy("order_id").orderBy(
    F.col("updated_ts").desc()
)
silver = (
    df.withColumn("_rn", F.row_number().over(w))
      .filter(F.col("_rn") == 1)
      .drop("_rn")
      .withColumn("business_date", F.to_date("event_ts"))
)
silver.write.mode("errorifexists").parquet(attempt_path)
```

Wrapper còn phải:

- Đối chiếu số dòng raw với manifest trước khi công nhận kết quả.
- Kiểm biểu diễn số tiền đầu vào có tối đa hai chữ số thập phân trước khi cast; nếu không, cast có thể làm tròn thay vì báo lỗi.
- Khai báo chế độ đọc CSV để không âm thầm bỏ dòng hỏng; kiểm cả header, số cột và trường bắt buộc.
- Lưu số dòng nguồn, số khóa sau dedup, số đơn completed và tổng tiền vào artifact.
- Ghi nhận revision, checksum, phiên bản mã và schema đầu ra.
- Chỉ đăng ký output sau khi Spark ghi thành công, kể cả khi kết quả hợp lệ là rỗng.

Không lọc `status = completed` trước khi lấy bản cập nhật mới nhất. Nếu bản cũ là completed nhưng bản mới là cancelled, lọc quá sớm sẽ cộng nhầm đơn đã hủy.

Các bản sao hoàn toàn giống nhau ở cùng thời điểm có thể được chọn tùy dòng vật lý nhưng cho cùng nội dung nghiệp vụ. Bản ghi khác nội dung ở cùng thời điểm phải bị chặn như đoạn code trên.

## 8. Xuất bản silver có transaction

Tầng silver lưu một dòng cho mỗi đơn, gồm cả completed và cancelled. Với PostgreSQL, bảng đích có thể được chuẩn bị như sau:

```sql
CREATE SCHEMA IF NOT EXISTS silver;

CREATE TABLE silver.orders (
    order_id        text PRIMARY KEY,
    business_date   date NOT NULL,
    event_ts        timestamptz NOT NULL,
    updated_ts      timestamptz NOT NULL,
    amount          numeric(18,2) NOT NULL CHECK (amount >= 0),
    status          text NOT NULL
                    CHECK (status IN ('completed', 'cancelled')),
    source_revision text NOT NULL,
    execution_key   text NOT NULL
);

CREATE INDEX orders_business_date_idx
    ON silver.orders (business_date);
```

`publish_silver.py` mở một connection, tạo temporary staging table, đọc Parquet theo batch và nạp vào staging bằng cơ chế bulk load. Không gom toàn bộ dữ liệu lớn thành một danh sách Python trong bộ nhớ.

Sau khi kiểm staging, thực hiện cùng transaction:

```sql
-- Placeholder la bind parameter cua chuong trinh ket noi,
-- khong phai chuoi ghep tu giao dien.
BEGIN;

SELECT pg_advisory_xact_lock(73001, 0);

DELETE FROM silver.orders
WHERE business_date = %(batch_date)s::date;

INSERT INTO silver.orders (
    order_id, business_date, event_ts, updated_ts,
    amount, status, source_revision, execution_key
)
SELECT
    order_id, business_date, event_ts, updated_ts,
    amount, status, %(source_revision)s, %(execution_key)s
FROM stage_orders;

COMMIT;
```

`stage_orders` phải thuộc đúng connection/transaction, không có ngày khác, khóa trùng hoặc giá trị ngoài hợp đồng. Khóa advisory ở ví dụ là khóa toàn pipeline; mọi đường ghi có liên quan phải cùng tuân theo giao thức này. Nó không ngăn một tài khoản khác cố tình bỏ qua khóa.

Primary key `order_id` còn giúp phát hiện trường hợp nguồn đưa một đơn vốn thuộc ngày khác sang ngày hiện tại. Trong tình huống này phải rollback và điều tra, không tự xóa bản ghi của ngày khác.

Nếu process mất kết nối sau COMMIT nhưng trước khi Airflow nhận thành công, retry sẽ thay lại cùng ngày bằng cùng snapshot. Đó là lý do phải thiết kế an toàn trước tình huống “không biết commit đã xảy ra hay chưa”.

## 9. dbt: thay ngày cũ, không chỉ thêm các khóa mới

### 9.1. Khai báo source và kiểm tra bảng candidate

```yaml
version: 2

sources:
  - name: silver
    schema: silver
    tables:
      - name: orders

models:
  - name: mart_daily_sales_candidate
    columns:
      - name: business_date
        tests:
          - not_null
          - unique
      - name: order_count
        tests:
          - not_null
      - name: revenue
        tests:
          - not_null
```

Tạo macro `macros/delete_current_batch.sql`:

```sql
{% macro delete_current_batch() %}
  {% if is_incremental() %}
    delete from {{ this }}
    where business_date = '{{ var("batch_date") }}'::date
  {% else %}
    select 1
  {% endif %}
{% endmacro %}
```

Tạo model `models/marts/mart_daily_sales_candidate.sql`:

```sql
{{
  config(
    materialized="incremental",
    incremental_strategy="append",
    pre_hook="{{ delete_current_batch() }}"
  )
}}

select
    '{{ var("batch_date") }}'::date as business_date,
    count(*)::bigint as order_count,
    coalesce(sum(amount), 0)::numeric(18,2) as revenue
from {{ source("silver", "orders") }}
where business_date = '{{ var("batch_date") }}'::date
  and status = 'completed'
```

Lưu ý triển khai:

- `batch_date` chỉ nhận chuỗi ngày ISO đã được kiểm tra, như ngày suy ra từ interval trong DAG. Không đưa nội dung tùy ý vào SQL template.
- Model không GROUP BY nên vẫn tạo đúng một dòng tổng bằng 0 cho một ngày hợp lệ không có đơn.
- Lần đầu, dbt tạo bảng từ ngày đang xử lý. Các lần sau, pre-hook xóa ngày đó rồi incremental append chèn kết quả thay thế.
- Cách này dựa trên hành vi transaction của adapter PostgreSQL: hook mặc định và câu chèn phải nằm trong cùng transaction. Không dùng hook chạy ngoài transaction; phải kiểm thử rollback trên bộ phiên bản đã khóa.
- Không áp dụng nguyên xi cho adapter có ngữ nghĩa transaction khác.
- Không dùng `--full-refresh` trong DAG theo ngày. Model đang lọc một ngày; full refresh sẽ tái tạo bảng chỉ từ ngày đó và làm mất lịch sử candidate.

Nếu cần dựng lại toàn bộ lịch sử, tạo một quy trình rebuild riêng có kiểm soát hoặc chạy tuần tự các ngày vào bảng mới, kiểm tra rồi chuyển bảng phục vụ. Không sửa tạm biến của DAG đang chạy.

### 9.2. Một kiểm tra đối soát trong dbt

Tạo singular test, ví dụ `tests/assert_daily_sales_matches_silver.sql`:

```sql
with expected as (
    select
        '{{ var("batch_date") }}'::date as business_date,
        count(*)::bigint as order_count,
        coalesce(sum(amount), 0)::numeric(18,2) as revenue
    from {{ source("silver", "orders") }}
    where business_date = '{{ var("batch_date") }}'::date
      and status = 'completed'
),
actual as (
    select business_date, order_count, revenue
    from {{ ref("mart_daily_sales_candidate") }}
    where business_date = '{{ var("batch_date") }}'::date
)
select
    coalesce(e.business_date, a.business_date) as business_date
from expected e
full outer join actual a using (business_date)
where e.business_date is null
   or a.business_date is null
   or e.order_count is distinct from a.order_count
   or e.revenue is distinct from a.revenue
   or a.order_count < 0
   or a.revenue < 0
```

Test thành công khi không trả dòng nào. Kiểm tra unique bổ sung việc phát hiện hai dòng candidate cho cùng ngày, kể cả trường hợp hai dòng có cùng giá trị.

Test này chứng minh dbt tính đúng từ silver, nhưng chưa chứng minh silver đầy đủ so với nguồn. `reconcile.py` phải đối chiếu thêm với control độc lập từ snapshot đã ghim. Với fixture nhỏ, có thể dùng một chương trình đọc CSV riêng và tính bằng kiểu Decimal, rồi so với các kết quả kỳ vọng của bộ đề.

Không coi checksum là một phép đối soát doanh thu: checksum chỉ nhận diện đầu vào. Cũng không coi một tổng được tính lại bằng đúng code đang kiểm tra là bằng chứng độc lập mạnh.

## 10. Tầng serving và sổ phát hành

Chuẩn bị bảng phục vụ và sổ phát hành:

```sql
CREATE SCHEMA IF NOT EXISTS serving;
CREATE SCHEMA IF NOT EXISTS ops;

CREATE TABLE serving.daily_sales (
    business_date date PRIMARY KEY,
    order_count bigint NOT NULL CHECK (order_count >= 0),
    revenue numeric(18,2) NOT NULL CHECK (revenue >= 0)
);

CREATE TABLE ops.batch_release (
    business_date date PRIMARY KEY,
    execution_key text NOT NULL,
    source_revision text NOT NULL,
    source_sha256 text NOT NULL,
    code_version text NOT NULL,
    published_at timestamptz NOT NULL DEFAULT now()
);
```

Trước khi ghi, `publish_serving.py` phải kiểm:

1. Đối soát của đúng `execution_key`, ngày và checksum có kết quả PASS.
2. Candidate của ngày đó có đúng một dòng.
3. Model và kiểm tra dbt thuộc đúng project version và run đang xuất bản.
4. Không có run khác được phép thay candidate giữa lúc kiểm và lúc sao chép.

Trong lab, `max_active_runs=1`, một pool slot và cấm chạy dbt ngoài đường điều phối tạo ra điều kiện thứ tư. Đây là giới hạn chủ động, không phải giải pháp cho mọi hệ thống nhiều writer.

Transaction xuất bản:

```sql
BEGIN;

SELECT pg_advisory_xact_lock(73001, 0);

DELETE FROM serving.daily_sales
WHERE business_date = %(batch_date)s::date;

INSERT INTO serving.daily_sales (
    business_date, order_count, revenue
)
SELECT business_date, order_count, revenue
FROM analytics.mart_daily_sales_candidate
WHERE business_date = %(batch_date)s::date;

INSERT INTO ops.batch_release (
    business_date, execution_key, source_revision,
    source_sha256, code_version
)
VALUES (
    %(batch_date)s::date, %(execution_key)s, %(source_revision)s,
    %(source_sha256)s, %(code_version)s
)
ON CONFLICT (business_date) DO UPDATE
SET execution_key = excluded.execution_key,
    source_revision = excluded.source_revision,
    source_sha256 = excluded.source_sha256,
    code_version = excluded.code_version,
    published_at = now();

COMMIT;
```

Cấu hình dbt profile để bảng candidate nằm đúng schema `analytics` như SQL này; nếu chọn schema khác, cập nhật nhất quán nơi đọc. Không giả định schema tự khớp chỉ từ tên model.

Trong triển khai thật, nên kiểm lại số dòng và điều kiện trước COMMIT bằng cùng connection. Lỗi ở bất kỳ bước nào phải rollback cả serving lẫn sổ phát hành. Không ghi “published” ở một transaction riêng trước khi dữ liệu được commit.

`ops.batch_release` là con trỏ phát hành mới nhất theo ngày, không phải lịch sử đầy đủ. Lưu thêm nhật ký attempt bất biến và artifact theo run nếu muốn kiểm toán từng lần retry, thất bại hay thay revision.

## 11. Quy trình backfill có kiểm soát

### 11.1. Lập kế hoạch trước khi chạy

Với ba ngày 15, 16 và 17 tháng 1 năm 2025:

1. Ghim revision `v1` và checksum của từng ngày.
2. Xác nhận ngày 17 có snapshot hoàn tất với 0 dòng, không phải snapshot bị thiếu.
3. Đo thời gian và dung lượng của một ngày trước khi mở dải.
4. Kiểm tra dung lượng staging, giới hạn kết nối và tài nguyên Spark.
5. Xác định người nhận cảnh báo, điều kiện dừng và phạm vi được phép thay thế.
6. Chụp kết quả serving hiện có hoặc giữ phiên bản xuất bản để có thể phục hồi.

Trong môi trường Airflow 2.10 của ví dụ, có thể tạo backfill bằng CLI:

```bash
airflow dags backfill capstone_batch_orders \
  --start-date 2025-01-15 \
  --end-date 2025-01-17
```

Lệnh dành cho môi trường lab đã chuẩn bị, không phải yêu cầu chạy trên hệ thống thật. Xác nhận kế hoạch có đúng ba logical date, tương ứng các khoảng [15,16), [16,17), [17,18) theo UTC.

Các phiên bản Airflow khác có thể dùng giao diện và lệnh backfill khác; dùng lệnh phù hợp bộ phiên bản của lab. Không sao chép tùy chọn reset hoặc xóa DagRun chỉ để ép scheduler chạy.

Nếu run đã thành công và cần replay, kiểm tra các run đã tồn tại rồi dùng cơ chế chạy lại/clear được môi trường hỗ trợ, giới hạn đúng ngày và các task downstream cần thiết. Chỉ chạy lại task cuối không tái tạo snapshot hoặc sửa được một kết quả Spark cũ.

### 11.2. Cùng revision và revision mới

**Replay cùng v1:** kết quả nghiệp vụ không đổi. Số lần thử, thời điểm xuất bản hoặc mã run có thể khác; đừng đưa metadata biến động vào phép so sánh kết quả nghiệp vụ.

**Sửa ngày 15 bằng v2:** tạo kế hoạch mới ghim đúng v2, chạy lại chuỗi cần thiết và đối soát. Không đổi file v1 trong khi một run đang chạy. Không cho phép riêng một retry tự chọn revision mới.

**Phục hồi về v1:** nếu v2 sai, phát lại v1 cùng phiên bản mã đã biết đúng, rồi xuất bản sau các gate. Tua lại dữ liệu không đồng nghĩa xóa lịch sử attempt.

### 11.3. Ngày độc lập hay có phụ thuộc?

Model trong bài là tổng theo từng ngày độc lập, nên xử lý lại ngày 15 không buộc tính lại ngày 16.

Nếu thay bằng số dư cuối ngày hoặc số lũy kế, sửa ngày 15 có thể làm sai tất cả ngày sau. Khi đó cần xác định closure của các ngày bị ảnh hưởng, thứ tự chạy và điều kiện chặn các ngày phụ thuộc. Không bật `depends_on_past=True` như một cách chữa mọi lỗi backfill; nó cũng có thể tạo chuỗi chờ khó khôi phục nếu không thiết kế rõ.

## 12. Thử lỗi và tiêu chí nghiệm thu

### 12.1. Kịch bản phải tự thực hiện

| Kịch bản | Kết quả cần quan sát |
|---|---|
| Chạy v1 cho ngày 15 | Hai đơn completed, doanh thu 180.00 |
| Chạy v1 cho ngày 16 | Một đơn completed, doanh thu 40.00 |
| Chạy v1 cho ngày 17 | Một dòng serving với 0 đơn, doanh thu 0.00 |
| Replay v1 ngày 15 | Vẫn hai đơn và 180.00, không nhân đôi |
| Backfill cả ba ngày | Mỗi ngày có đúng một dòng serving |
| Phát hành v2 ngày 15 | Ngày 15 thành 190.00; ngày 16 và 17 không đổi |
| Thiếu snapshot hoặc complete=false | Dừng trước khi thay silver; không xuất bản serving |
| Snapshot sai checksum | Dừng và báo rõ revision/URI lỗi |
| Hai bản ghi xung đột cùng updated_at | Spark hoặc gate nguồn thất bại |
| Spark chết khi đang ghi Parquet | Không đăng ký output dở; retry dùng attempt mới |
| Lỗi sau DELETE silver, trước INSERT | Rollback; silver không bị xóa dở |
| dbt test thất bại | Không chạy bước serving; bản serving cũ còn nguyên |
| Process chết sau COMMIT serving | Retry không làm trùng, sổ phát hành vẫn khớp dữ liệu |
| Snapshot rỗng thay snapshot từng có đơn | Ngày đó về 0 nếu snapshot mới thật sự complete |

Dữ liệu quá khứ phải được bảo toàn ngoài phạm vi ngày đang sửa. Kiểm tra điều này bằng so sánh trước/sau của các ngày lân cận, không chỉ nhìn ngày mục tiêu.

### 12.2. SQL kiểm chứng tối thiểu

```sql
SELECT business_date, count(*) AS rows_per_day
FROM serving.daily_sales
GROUP BY business_date
HAVING count(*) <> 1;

SELECT business_date, order_count, revenue
FROM serving.daily_sales
WHERE business_date BETWEEN DATE '2025-01-15' AND DATE '2025-01-17'
ORDER BY business_date;
```

Truy vấn đầu phát hiện trùng nhưng không phát hiện ngày bị thiếu. Bổ sung kiểm tra lịch kỳ vọng:

```sql
WITH expected AS (
    SELECT generate_series(
        DATE '2025-01-15',
        DATE '2025-01-17',
        INTERVAL '1 day'
    )::date AS business_date
)
SELECT e.business_date
FROM expected e
LEFT JOIN serving.daily_sales s USING (business_date)
WHERE s.business_date IS NULL;
```

Sau v1, kết quả truy vấn chỉ số phải là:

| business_date | order_count | revenue |
|---|---:|---:|
| 2025-01-15 | 2 | 180.00 |
| 2025-01-16 | 1 | 40.00 |
| 2025-01-17 | 0 | 0.00 |

Sau khi sửa riêng ngày 15 bằng v2, chỉ doanh thu ngày 15 đổi thành 190.00. Tổng ba ngày đổi từ 220.00 thành 230.00; không phải 410.00 hay 450.00 do cộng chồng kết quả các lần chạy.

## 13. Quan sát, lineage và xử lý sự cố

Mỗi task nên ghi log có cấu trúc với:

- DAG, task, logical interval, run ID, execution key và attempt.
- Revision, checksum, đường dẫn manifest và phiên bản mã.
- Số dòng nguồn, số khóa sau dedup, số dòng bị từ chối.
- Số đơn completed, tổng tiền và kết quả đối soát.
- Thời lượng, tài nguyên sử dụng và thời điểm commit phục vụ.

Giữ `manifest.json` và `run_results.json` của dbt trong thư mục artifact riêng cho run. Vì lệnh dbt tiếp theo có thể ghi đè artifact trong target, wrapper phải sao lưu chúng ngay sau mỗi lệnh, kể cả khi lệnh thất bại. Không suy luận kết quả của `dbt run` từ artifact đã bị `dbt test` thay thế.

Lineage tối thiểu cần nối được:

```text
snapshot/revision/checksum
    -> output Spark
    -> silver ngày D
    -> model dbt + code version
    -> kết quả test/đối soát
    -> serving ngày D + release ledger
```

Khi có cảnh báo, bắt đầu từ ngày và revision bị ảnh hưởng:

1. Xác định tác vụ lỗi và cửa sổ dữ liệu.
2. Kiểm snapshot đã ghim trước khi xem “latest”.
3. Xác định serving đã commit chưa bằng sổ phát hành và dữ liệu thực tế.
4. Sửa nguyên nhân, không chỉ tăng retries.
5. Chạy lại phạm vi phụ thuộc tối thiểu nhưng đầy đủ.
6. So sánh ngày sửa và ngày lân cận sau khôi phục.

Không đưa mật khẩu, connection string chứa secret hoặc dữ liệu khách hàng vào artifact. Có chính sách giữ staging và dọn dữ liệu orphan sau một thời gian an toàn; không dọn artifact đang được run hoạt động sử dụng.

## 14. Khi tăng quy mô

Bộ khung cố ý tuần tự để bảo vệ tính đúng đắn. Khi cần song song hóa:

- Chuyển staging và candidate sang namespace theo run hoặc theo phiên bản, thay vì chia sẻ một candidate mutable.
- Đặt khóa theo partition và kiểm thử hai run cùng ngày, không chỉ hai ngày khác nhau.
- Tách giới hạn kết nối database khỏi giới hạn tài nguyên Spark.
- Với lakehouse, dùng transaction/snapshot của định dạng bảng và giao thức catalog được chọn; không coi việc ghi xong một nhóm tệp là commit bảng.
- Xuất bản bằng con trỏ phiên bản hoặc thay partition nguyên tử nếu hệ thống hỗ trợ, đồng thời giữ audit.
- Thiết lập độ ưu tiên để backfill không chiếm hết tài nguyên của các run ngày hiện tại.

Nếu hai ngày cùng đóng góp vào một aggregate toàn kỳ hoặc một bảng dimension có cập nhật chung, chúng không còn độc lập chỉ vì tên thư mục khác nhau.

## 15. Sản phẩm cần nộp

Nộp một repository hoặc gói artifact gồm:

1. DAG, các script hỗ trợ, project dbt và cấu hình phiên bản đã khóa.
2. Fixture v1, v2 cùng manifest và mô tả hợp đồng nguồn.
3. Migration tạo schema/bảng, quyền truy cập và pool cần thiết.
4. Bằng chứng chạy bình thường, retry, backfill và sửa dữ liệu bằng revision mới.
5. Kết quả thử lỗi trước commit, sau commit và tại quality gate.
6. SQL đối soát, artifact lineage và runbook phục hồi ngắn gọn.

Không chỉ nộp ảnh DAG màu xanh. Một bài làm đạt yêu cầu phải giải thích được vì sao chạy hai lần không cộng đôi tiền, vì sao ngày rỗng khác ngày bị thiếu, vì sao dữ liệu chưa qua kiểm tra không đến dashboard, và cách chứng minh một ngày đã sửa không làm hỏng các ngày khác.
