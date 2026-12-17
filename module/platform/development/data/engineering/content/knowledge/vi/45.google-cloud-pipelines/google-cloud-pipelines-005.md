# Ghép tải nguồn, load job, dbt và công bố mart thành DAG Airflow có đầu ra gắn với từng data interval

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích ý nghĩa **data interval**, logical date và thời điểm chạy thực tế trong Airflow; dùng thống nhất khoảng thời gian `[data_interval_start, data_interval_end)`.
2. Thiết kế một DAG trên **Google Cloud** nối **trích xuất nguồn → Cloud Storage → BigQuery load job → dbt → kiểm thử → phát hành data mart**, có phụ thuộc và bằng chứng chạy rõ ràng.
3. Gắn **khóa interval** với đường dẫn tệp, BigQuery partition, bảng ứng viên dbt, kết quả chất lượng và bản ghi phát hành; không lấy “ngày hôm nay” làm khóa chính.
4. Xử lý **retry, catchup, backfill, dữ liệu đến muộn và nhiều lần chạy cùng kỳ** mà không nhân bản hoặc ghi đè nhầm các kỳ khác.
5. Xác định các ranh giới transaction và quality gate để **mart chưa kiểm chứng không lộ ra cho consumer**; kiểm tra lineage, IAM, tính mới và chi phí.
6. Viết DAG Airflow minh họa, SQL/dbt và bài tập tính cửa sổ dữ liệu, kiểm thử idempotency và công bố.

**Bối cảnh Data Engineering:** Tổ chức có dữ liệu đơn hàng từ nguồn OLTP hoặc CDC, vùng landing trên **Cloud Storage (GCS)**, bảng landing trong **BigQuery**, mô hình **dbt** để tạo mart và Airflow (có thể chạy trong **Cloud Composer**) để điều phối. Spark/Dataproc hoặc Dataproc Serverless có thể thay nhiệm vụ chuẩn hóa/biến đổi lớn; nguyên tắc về interval và phát hành không thay đổi. Đầu ra mong muốn không chỉ là “DAG xanh”, mà là **mart ứng với kỳ nào, đọc từ snapshot nào, đã qua kiểm tra gì và consumer nhìn thấy phiên bản nào**.

> Tên dự án, bucket, tài khoản, bảng, số liệu và mẫu cấu hình trong bài là **giả định**. Mẫu DAG hướng đến **Airflow 3.x Task SDK** và các Google provider tương thích; môi trường Airflow 2.x sẽ cần điều chỉnh import và kiểm tra API theo phiên bản đã pin. Các Cloud Run Jobs, bucket và bảng được giả định **đã triển khai bằng IaC**, không được tạo ngầm bởi DAG mẫu. Các tác vụ ví dụ cần thử trong môi trường thử nghiệm, không coi là lệnh production chạy trực tiếp.

## 1. Bắt đầu từ hợp đồng đầu ra và đường đi dữ liệu

Ta xây một mart `mart.sales_daily` có **mỗi dòng là một ngày UTC**. Hai metric minh họa là:

- `paid_orders`: số `order_id` phân biệt có trạng thái mới nhất trong snapshot là `PAID` hoặc `COMPLETED`.
- `booked_sales_vnd`: tổng `amount_vnd` của chính những đơn đủ điều kiện, **trước hoàn tiền, thuế và các điều chỉnh ngoài mẫu**. Không coi đây là doanh thu kế toán nếu nghiệp vụ chưa phê duyệt.

Mỗi lần chạy `orders_daily_mart` xử lý **một ngày nguồn** theo UTC, có khoảng nửa mở `[start, end)`. Trong mẫu đào tạo, nguồn trả dữ liệu phiên bản của các đơn có `ordered_at_utc` nằm trong ngày đó, tại **snapshot/cutoff đã chốt**. Những thay đổi đến muộn sau cutoff cần chạy correction/backfill có kiểm soát; không tự thay đổi lịch sử của một lần chạy cũ.

~~~mermaid
flowchart LR
    SRC["Orders source / CDC<br/>snapshot at cutoff"] --> CR["Cloud Run extractor<br/>interval [start,end)"]
    CR --> GCS["GCS immutable export<br/>orders.ndjson + _READY.json"]
    GCS --> MAN["Check source manifest<br/>schema/count/snapshot"]
    MAN --> LOAD["BigQuery load job<br/>raw.orders_cdc partition D"]
    LOAD --> LOADQ["Check loaded partition<br/>count/time bounds"]
    LOADQ --> DBT["Cloud Run dbt build<br/>stage candidate D"]
    DBT --> DQ["Check dbt artifacts<br/>and candidate DQ"]
    DQ --> PUB["BigQuery transaction<br/>publish mart partition D"]
    PUB --> VERIFY["Confirm release metadata<br/>and consumer-facing table"]
~~~

**Quy tắc phát hành:** chỉ task `publish_mart` được cập nhật bảng phục vụ chung. `load` và `dbt build` ghi vào vùng raw/staging; consumer không có quyền đọc các bảng ứng viên chưa xác minh. Trong ví dụ, publish dùng **giao dịch BigQuery** để thay riêng ngày D và cập nhật bản ghi phát hành. Nếu hạ tầng hoặc mart phức tạp hơn không hỗ trợ transaction cần thiết, dùng **versioned outputs + active release pointer**, không công bố từng bảng rời rạc.

### 1.1. Tài nguyên và người chịu trách nhiệm

| Thành phần | Trách nhiệm | Đầu ra có thể đối soát |
| --- | --- | --- |
| Source exporter (Cloud Run Job) | Đọc nguồn ở snapshot/cursor đã chốt, viết file bất biến | GCS objects + source manifest |
| GCS | Lưu file NDJSON, checksum, generation, thời điểm sẵn sàng | URI gắn interval và generation |
| Airflow/Composer | Lịch chạy, dependencies, retry, context, vận hành | DAG run + task states + data interval |
| BigQuery load job | Nạp GCS vào đúng raw partition, báo lỗi parse/schema | BigQuery job ID, destination partition, statistics |
| dbt chạy trong Cloud Run Job | Tạo candidate mart, chạy data tests | Candidate table + `manifest.json`/`run_results.json` |
| Data quality gate | So sánh input/output, kiểm grain/số tiền/trạng thái | PASS/FAIL + snapshot refs |
| BigQuery publishing task | Commit kỳ D vào mart được consumer đọc | Mart partition D + release manifest |
| BI/API/công cụ SQL | Đọc bản đã công bố và làm mới cache nếu có | Phiên bản thực sự consumer nhìn thấy |

Airflow chỉ **điều phối**; không nên đưa hàng triệu bản ghi qua XCom hoặc xử lý Spark/dbt nặng trong scheduler/worker. Dùng GCS/BigQuery/lakehouse cho dữ liệu lớn, XCom chỉ cho các khóa/đường dẫn/số đếm nhỏ. Tránh tải nguồn ngay tại thời điểm **parse DAG**.

## 2. Hiểu data interval, logical date và run time

### 2.1. Một run đại diện cho khoảng nào?

Giả sử DAG dùng `schedule="@daily"`, timezone **UTC**, và một run xử lý:

\[
[\text{2026-12-15T00:00:00Z},\ \text{2026-12-16T00:00:00Z}).
\]

| Trường trong Airflow | Giá trị của run minh họa | Ý nghĩa |
| --- | --- | --- |
| `data_interval_start` | 2026-12-15 00:00 UTC | **Bao gồm** các event đúng tại mốc này |
| `data_interval_end` | 2026-12-16 00:00 UTC | **Loại trừ** event từ mốc này trở đi |
| `logical_date` | Thông thường trùng mốc bắt đầu trong cron daily này | Định danh logical của run; không phải đồng hồ job thực chạy |
| `scheduled run after` | Không sớm hơn 2026-12-16 00:00 UTC | Airflow thường kích hoạt **sau khi interval kết thúc** |
| `task started_at` | Có thể 00:03, 00:20 hoặc muộn hơn | Thời gian thực, chịu scheduling/backlog |
| `business date` (mẫu này) | 2026-12-15 (UTC) | Ngày mart và BigQuery partition phải cùng khớp |

Một đơn phát sinh `2026-12-15 23:59:59.999Z` thuộc interval này. Đơn ở `2026-12-16 00:00:00Z` thuộc interval kế tiếp, **không nằm ở cả hai**.

\[
\text{belongs}(t,I) =
(t \ge I.start)\ \land\ (t < I.end).
\]

**Không dùng `datetime.now()` hoặc `CURRENT_DATE()` làm khóa ngày xử lý.** Một retry lúc 02:00 và một backfill ba tuần sau vẫn phải xử lý cùng ngày `2026-12-15` nếu chúng thuộc cùng interval.

### 2.2. Các giá trị có thể giống nhau nhưng không đồng nghĩa

Airflow cung cấp `data_interval_start`, `data_interval_end` và `logical_date`. Với DAG cron daily đơn giản, `ds` thường biểu diễn ngày logical date, có thể bằng ngày bắt đầu interval. Nhưng `ds` **không đủ mô tả** cả cửa sổ và không phải định danh duy nhất của run trong mọi kiểu lịch. Với **manual trigger, asset-triggered DAG hoặc custom timetable**, quan hệ giữa các trường có thể khác; đọc đúng timetable và thông số run thay vì giả định mọi run luôn là `@daily`.

Trong cả DAG và SQL, nên truyền **hai cận UTC có timezone** và `interval_key` rõ ràng:

~~~text
interval_start_utc = 2026-12-15T00:00:00Z
interval_end_utc   = 2026-12-16T00:00:00Z
interval_key       = 20261215
window_semantics   = [start, end)
business_tz        = UTC   # chỉ đúng cho ví dụ này
~~~

Nếu sản phẩm cần ngày Việt Nam, hãy dùng timetable theo `Asia/Ho_Chi_Minh` hoặc ánh xạ mốc UTC sang ngày nghiệp vụ với quy tắc chính thức; **không** chỉ đổi nhãn trên dashboard. Ví dụ 00:00 ngày 16/12 ở Việt Nam là 17:00 UTC ngày 15/12; cửa sổ ngày Việt Nam khác cửa sổ ngày UTC.

### 2.3. Một khóa interval dẫn xuyên suốt DAG

| Vật thể | Tên/giá trị gợi ý cho interval 15/12 UTC |
| --- | --- |
| Source query | `ordered_at_utc >= 2026-12-15T00Z AND < 2026-12-16T00Z`, đọc tại snapshot/cutoff |
| GCS | `gs://demo-orders-landing/orders/window=20261215/orders.ndjson` |
| GCS ready manifest | `gs://demo-orders-landing/orders/window=20261215/_READY.json` |
| BigQuery raw | Partition `demo_project.raw.orders_cdc` ngày **20261215** |
| dbt variables | `window_date=2026-12-15`, `candidate_suffix=20261215` |
| Candidate table | `demo_project.mart_stage.sales_daily_candidate_20261215` |
| Public mart | Partition `demo_project.mart.sales_daily` với `business_date = 2026-12-15` |
| Release record | `ops.sales_daily_releases.business_date=2026-12-15` và cả `interval_start/end` |

**Lưu ý phân vùng:** partition của GCS ở ví dụ dựa trên **interval của việc xuất dữ liệu**, raw BigQuery dùng ingestion-time partition được chỉ định bằng decorator, còn mart Gold dùng **cột `business_date`**. Các khóa có thể trùng ngày nhưng biểu diễn các khái niệm khác nhau; không âm thầm coi ingestion time là event time trong sản phẩm thật.

## 3. Hợp đồng nguồn và tính bất biến khi retry

### 3.1. Không chỉ đợi file có mặt

File `orders.ndjson` có thể xuất hiện khi extractor vẫn đang ghi. Bước tiếp theo không được chỉ kiểm `exists(file)` rồi load, vì như vậy có thể đọc bản chưa hoàn tất. Một phương pháp:

1. Exporter cố định snapshot/source cursor và nhận interval `[start,end)`.
2. Ghi tệp vào **staging bất biến theo version/generation**; xác minh row count, hash, schema, bound timestamps.
3. Xuất bản object `orders.ndjson` chính thức theo điều kiện không ghi đè nhầm (ví dụ GCS generation precondition), hoặc tạo một release pointer đến immutable generation.
4. **Sau cùng** ghi `_READY.json` làm dấu hoàn tất, chứa các file đã chốt và checksum/generation.
5. Consumer DAG chỉ load **danh sách file chính xác** trong manifest, hoặc một tên file xác định; tránh wildcard vô tình nhận file của retry/cửa sổ khác.

GCS object generation giúp định danh phiên bản object, nhưng **BigQuery load từ GCS URI không nhận generation number trong URI như một snapshot pin**. Vì vậy cần giữ path bất biến hoặc dùng một vùng file không thể bị ghi đè trong thời gian load; lưu generation trong manifest để kiểm tra, **không** gắn `#generation` vào `sourceUris` rồi tưởng load job sẽ dùng nó.

### 3.2. Ví dụ ready manifest cho interval

~~~json
{
  "manifest_version": "1.0",
  "pipeline_id": "orders_daily_mart",
  "window_start_utc": "2026-12-15T00:00:00Z",
  "window_end_utc": "2026-12-16T00:00:00Z",
  "interval_key": "20261215",
  "source_snapshot_ref": "orders-source-snapshot-example-153",
  "source_extraction_mode": "point_in_time_snapshot",
  "schema_version": "orders-export-v1",
  "row_count": 5,
  "objects": [
    {
      "name": "orders/window=20261215/orders.ndjson",
      "generation": "example-generation-id",
      "sha256": "placeholder-to-be-calculated"
    }
  ],
  "complete": true
}
~~~

**Các giá trị số đếm/hash/snapshot trong JSON là ví dụ**, không phải kết quả đọc từ GCS. Hệ thống thật phải tính hash, kiểm định tên object, đối soát generation và bảo đảm `complete=true` chỉ xuất hiện sau khi mọi file đã được xác minh. Manifest nên có `source_cursor` hoặc CDC LSN nếu nguồn hỗ trợ; cũng có thể lưu `extracted_at` và `code_version`.

### 3.3. Điều kiện để replay một interval lịch sử

Với nguồn OLTP có thể thay đổi, câu lệnh:

~~~sql
-- Chỉ mô tả lọc thời gian; KHÔNG đủ để tái tạo snapshot lịch sử.
SELECT *
FROM source.orders
WHERE ordered_at_utc >= :interval_start_utc
  AND ordered_at_utc < :interval_end_utc;
~~~

**Không bảo đảm tái tạo được dữ liệu gốc sau một tháng**: trạng thái đơn/giá có thể đã đổi. Để backfill đúng, phải dùng immutable CDC/outbox, snapshot phiên bản, log nguồn có thứ tự hoặc phương pháp snapshot-as-of được nguồn hỗ trợ. Với nguồn chỉ có trạng thái hiện hành, phải đánh dấu phép tái chạy là **recompute-as-of-new-cutoff**, không giả là replay lịch sử bit-for-bit.

Với dữ liệu có cập nhật/hủy sau ngày phát sinh, một interval theo `ordered_at_utc` có thể phải sửa **ngày đã công bố trước đó**. Quy trình production cần phát hiện affected business dates từ CDC và xử lý correction của mart; ví dụ của bài cố ý giới hạn một ngày không có thay đổi ngoài snapshot để minh họa quan hệ các task.

## 4. BigQuery load job: nạp đúng một phân vùng

### 4.1. Phân biệt job và bảng đích

BigQuery **load job** là công việc server-side đọc file trên GCS và ghi vào bảng BigQuery. Airflow operator chờ trạng thái hoàn thành; **không** cần tự tải tất cả bytes qua Airflow worker.

Trong ví dụ, bảng `raw.orders_cdc` phải được **tạo sẵn và partition theo ingestion time, granularity DAY**, với schema phù hợp NDJSON:

~~~sql
-- DDL BigQuery minh họa; deploy bằng IaC/migration trước khi DAG chạy.
CREATE TABLE IF NOT EXISTS `demo_project.raw.orders_cdc` (
  order_id STRING NOT NULL,
  ordered_at_utc TIMESTAMP NOT NULL,
  source_committed_at_utc TIMESTAMP NOT NULL,
  source_seq INT64 NOT NULL,
  order_status STRING NOT NULL,
  amount_vnd NUMERIC NOT NULL
)
PARTITION BY _PARTITIONDATE
OPTIONS (
  require_partition_filter = TRUE,
  description = 'Immutable source-snapshot rows by scheduled UTC interval'
);
~~~

**`_PARTITIONDATE` ở đây là khóa phân vùng vật lý**, không phải thuộc tính event time. Mẫu dùng partition decorator `orders_cdc$20261215` khi load để **ghi đè đúng partition 15/12** (`WRITE_TRUNCATE` trên partition đích). Nếu bỏ decorator mà đặt `WRITE_TRUNCATE` cho **cả bảng**, có thể xóa tất cả các ngày đã xử lý.

Với bảng **partition theo cột DATE/TIMESTAMP**, decorator có quy tắc tương thích với giá trị cột; cần chọn thiết kế và kiểm chứng theo BigQuery, không áp dụng nguyên mẫu ingestion-time này một cách máy móc. Ghi raw theo event-date, commit-date hay ingestion-date là một lựa chọn kiến trúc cần mô tả rõ.

### 4.2. Các thiết lập an toàn của load job

| Thiết lập | Giá trị/ý nghĩa gợi ý | Nếu thiết kế sai |
| --- | --- | --- |
| `sourceUris` | URI chính xác theo interval và manifest | Gộp file kỳ khác/phiên bản khác |
| `sourceFormat` | `NEWLINE_DELIMITED_JSON` | Parser hiểu sai định dạng |
| `schema_fields` / schema đích | Có kiểu/nullable rõ ràng, không đoán vô hạn | Drift hoặc sai kiểu tiền/timestamp |
| `max_bad_records` | `0` cho luồng yêu cầu đủ số dòng | Bỏ qua lỗi nhưng báo SUCCESS |
| `destination` | `orders_cdc$YYYYMMDD` | Ghi nhầm ngày hoặc cả bảng |
| `write_disposition` | `WRITE_TRUNCATE` **riêng partition** | `WRITE_APPEND` tạo lặp sau retry |
| `location` | Vùng BigQuery cùng phạm vi GCS hợp lệ | Lỗi location hoặc chi phí truyền |
| `job_id` / task attempt | Có chiến lược retry, reattach và tránh submit trùng | Job bị nạp hai lần, khó đối soát |
| `labels`/audit | Pipeline, môi trường, loại công việc | Không gắn được chi phí và nguyên nhân |

Một load job DONE và **không có lỗi terminal** mới được xem là load thành công. Vẫn cần kiểm thêm số dòng, khóa, timestamps và input manifest; load thành công không chứng minh dữ liệu Gold đúng. ID job giúp truy vết, nhưng **idempotent output** (ghi đè đúng partition) và **idempotent execution** (không submit lại job) là hai mục tiêu khác nhau.

Theo phiên bản Airflow/provider, `BigQueryInsertJobOperator` và transfer operator có cơ chế job ID, `force_rerun`, `reattach_states`, hoặc durable execution khác nhau. **Pin phiên bản và thử riêng tình huống worker chết sau submit, task retry và clear task thành công**, không coi một tham số là bảo đảm “exactly once” cho mọi môi trường.

## 5. DAG Airflow minh họa: Cloud Run → GCS → BigQuery → dbt → mart

### 5.1. Điều kiện trước khi chạy mẫu

Giả định những tài nguyên sau đã có:

- GCP project `demo_project`, BigQuery location `US`, bucket `demo-orders-landing` có vị trí tương thích; dùng tên thực tế của project, bucket và region khi áp dụng.
- Cloud Run Job `orders-extract` có container tên `extractor`; nhận `WINDOW_START`, `WINDOW_END`, `OUTPUT_PREFIX` và tạo `orders.ndjson` + `_READY.json`.
- Cloud Run Job `orders-dbt` có container tên `dbt`; image đã chứa dbt Core, adapter BigQuery, profiles và code dự án; `dbt` là entrypoint để nhận arguments `build --select ... --vars ...`.
- Datasets `raw`, `mart_stage`, `mart`, `ops`; bảng `raw.orders_cdc` partitioned và `mart.sales_daily` partitioned theo `business_date`, cùng bảng `ops.sales_daily_releases`.
- Tài khoản thực thi dùng **Workload Identity/impersonation** và quyền tối thiểu. Không nhúng service-account keys vào DAG.
- Cài provider Google và các thư viện thích hợp trong Composer; code bên dưới dùng `airflow.sdk` cho Airflow 3.x. Trong Airflow 2.x, cách import `DAG`, `task`, `get_current_context` khác.

### 5.2. Mã DAG

~~~python
# dags/orders_daily_mart.py
# Ví dụ Airflow 3.x; phải pin/test versions ở môi trường đích.
import json
from datetime import timedelta

import pendulum
from airflow.sdk import DAG, get_current_context, task
from airflow.providers.google.cloud.hooks.gcs import GCSHook
from airflow.providers.google.cloud.operators.bigquery import BigQueryInsertJobOperator
from airflow.providers.google.cloud.operators.cloud_run import CloudRunExecuteJobOperator
from airflow.providers.google.cloud.transfers.gcs_to_bigquery import GCSToBigQueryOperator
from google.cloud import bigquery

PROJECT = "demo_project"
BUCKET = "demo-orders-landing"
BQ_LOCATION = "US"
CLOUD_RUN_REGION = "us-central1"  # Chỉ minh họa, cần xem vị trí và chính sách.
CONN = "google_cloud_default"

DAY_KEY = "{{ data_interval_start.strftime('%Y%m%d') }}"
DAY_ISO = "{{ data_interval_start.strftime('%Y-%m-%d') }}"
PREFIX = "orders/window=" + DAY_KEY


def current_day_and_bounds():
    context = get_current_context()
    start = context["data_interval_start"].in_timezone("UTC")
    end = context["data_interval_end"].in_timezone("UTC")
    if end - start != timedelta(days=1):
        raise ValueError("This example only supports one-day UTC data intervals")
    return start, end, start.strftime("%Y%m%d")


with DAG(
    dag_id="orders_daily_mart",
    start_date=pendulum.datetime(2026, 12, 1, tz="UTC"),
    schedule="@daily",
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
    render_template_as_native_obj=True,
    tags=["data-engineering", "orders", "bigquery", "dbt"],
) as dag:

    extract_source = CloudRunExecuteJobOperator(
        task_id="extract_source",
        project_id=PROJECT,
        region=CLOUD_RUN_REGION,
        job_name="orders-extract",
        gcp_conn_id=CONN,
        overrides={
            "container_overrides": [{
                "name": "extractor",
                "env": [
                    {"name": "WINDOW_START",
                     "value": "{{ data_interval_start.isoformat() }}"},
                    {"name": "WINDOW_END",
                     "value": "{{ data_interval_end.isoformat() }}"},
                    {"name": "OUTPUT_PREFIX",
                     "value": "gs://" + BUCKET + "/" + PREFIX},
                ],
            }]
        },
    )

    @task(task_id="validate_source_manifest")
    def validate_source_manifest() -> int:
        start, end, day_key = current_day_and_bounds()
        folder = f"orders/window={day_key}"
        hook = GCSHook(gcp_conn_id=CONN)
        name = f"{folder}/_READY.json"
        data_name = f"{folder}/orders.ndjson"
        if not hook.exists(bucket_name=BUCKET, object_name=name):
            raise ValueError("Source manifest is missing")
        if not hook.exists(bucket_name=BUCKET, object_name=data_name):
            raise ValueError("Source object is missing")

        raw = hook.download(bucket_name=BUCKET, object_name=name)
        manifest = json.loads(raw.decode("utf-8"))
        if manifest.get("complete") is not True:
            raise ValueError("Export not committed")
        if pendulum.parse(manifest["window_start_utc"]) != start:
            raise ValueError("Wrong start of interval")
        if pendulum.parse(manifest["window_end_utc"]) != end:
            raise ValueError("Wrong end of interval")
        if manifest.get("interval_key") != day_key:
            raise ValueError("Wrong interval key")
        if len(manifest.get("objects", [])) != 1:
            raise ValueError("Expected exactly one immutable source object")
        if manifest["objects"][0]["name"] != data_name:
            raise ValueError("Manifest object and interval path mismatch")
        if not manifest.get("source_snapshot_ref"):
            raise ValueError("Missing pinned source snapshot")
        if manifest.get("schema_version") != "orders-export-v1":
            raise ValueError("Unexpected source contract version")
        count = int(manifest["row_count"])
        if count <= 0:
            # Sản xuất phải có nhánh NO_DATA được phê duyệt, không
            # giả làm lô dữ liệu đầy đủ rồi load file rỗng.
            raise ValueError("Zero-row interval needs an explicit no-data policy")
        return count  # XCom chỉ mang con số nhỏ, không mang dữ liệu gốc.

    expected_rows = validate_source_manifest()
    extract_source >> expected_rows

    load_partition = GCSToBigQueryOperator(
        task_id="load_partition",
        bucket=BUCKET,
        source_objects=[PREFIX + "/orders.ndjson"],
        destination_project_dataset_table=(
            PROJECT + ".raw.orders_cdc$" + DAY_KEY
        ),
        source_format="NEWLINE_DELIMITED_JSON",
        schema_fields=[
            {"name": "order_id", "type": "STRING", "mode": "REQUIRED"},
            {"name": "ordered_at_utc", "type": "TIMESTAMP", "mode": "REQUIRED"},
            {"name": "source_committed_at_utc", "type": "TIMESTAMP",
             "mode": "REQUIRED"},
            {"name": "source_seq", "type": "INTEGER", "mode": "REQUIRED"},
            {"name": "order_status", "type": "STRING", "mode": "REQUIRED"},
            {"name": "amount_vnd", "type": "NUMERIC", "mode": "REQUIRED"},
        ],
        autodetect=False,
        create_disposition="CREATE_NEVER",
        write_disposition="WRITE_TRUNCATE",
        max_bad_records=0,
        location=BQ_LOCATION,
        gcp_conn_id=CONN,
    )
    expected_rows >> load_partition

    @task(task_id="verify_loaded_partition")
    def verify_loaded_partition(expected: int) -> None:
        start, end, _ = current_day_and_bounds()
        client = bigquery.Client(project=PROJECT)
        sql = """
          SELECT
            COUNT(*) AS n,
            COUNTIF(
              ordered_at_utc < @start_ts
              OR ordered_at_utc >= @end_ts
            ) AS out_of_window
          FROM `demo_project.raw.orders_cdc`
          WHERE _PARTITIONDATE = @day
        """
        cfg = bigquery.QueryJobConfig(query_parameters=[
            bigquery.ScalarQueryParameter("start_ts", "TIMESTAMP", start),
            bigquery.ScalarQueryParameter("end_ts", "TIMESTAMP", end),
            bigquery.ScalarQueryParameter("day", "DATE", start.date()),
        ])
        result = next(iter(client.query(
            sql, job_config=cfg, location=BQ_LOCATION
        ).result()))
        if result.n != expected or result.out_of_window != 0:
            raise ValueError("Load count/window differs from source manifest")

    loaded_ok = verify_loaded_partition(expected_rows)
    load_partition >> loaded_ok

    dbt_build_candidate = CloudRunExecuteJobOperator(
        task_id="dbt_build_candidate",
        project_id=PROJECT,
        region=CLOUD_RUN_REGION,
        job_name="orders-dbt",
        gcp_conn_id=CONN,
        overrides={
            "container_overrides": [{
                "name": "dbt",
                "args": [
                    "build", "--select", "sales_daily_candidate",
                    "--target", "prod",
                    "--vars",
                    '{"window_date": "' + DAY_ISO +
                    '", "candidate_suffix": "' + DAY_KEY + '"}',
                ],
            }]
        },
    )
    loaded_ok >> dbt_build_candidate

    @task(task_id="verify_candidate")
    def verify_candidate() -> None:
        start, _, day_key = current_day_and_bounds()
        client = bigquery.Client(project=PROJECT)
        candidate = (
            f"`{PROJECT}.mart_stage.sales_daily_candidate_{day_key}`"
        )
        sql = f"""
          SELECT COUNT(*) AS row_count,
                 COUNTIF(
                   business_date != @day OR paid_orders < 0
                   OR booked_sales_vnd < 0
                 ) AS bad_rows
          FROM {candidate}
        """
        cfg = bigquery.QueryJobConfig(query_parameters=[
            bigquery.ScalarQueryParameter("day", "DATE", start.date())
        ])
        result = next(iter(client.query(
            sql, job_config=cfg, location=BQ_LOCATION
        ).result()))
        if result.row_count != 1 or result.bad_rows != 0:
            raise ValueError("Candidate not ready to publish")
        # Production: also reconcile distinct order IDs, money,
        # dbt run_results.json and documented exceptions.

    candidate_ok = verify_candidate()
    dbt_build_candidate >> candidate_ok

    publish_mart = BigQueryInsertJobOperator(
        task_id="publish_mart",
        project_id=PROJECT,
        location=BQ_LOCATION,
        gcp_conn_id=CONN,
        configuration={
            "query": {
                "useLegacySql": False,
                "query": """
BEGIN TRANSACTION;
DELETE FROM `demo_project.mart.sales_daily`
WHERE business_date = DATE('{{ data_interval_start.strftime('%Y-%m-%d') }}');

INSERT INTO `demo_project.mart.sales_daily`
  (business_date, paid_orders, booked_sales_vnd)
SELECT business_date, paid_orders, booked_sales_vnd
FROM `demo_project.mart_stage.sales_daily_candidate_{{ data_interval_start.strftime('%Y%m%d') }}`
WHERE business_date = DATE('{{ data_interval_start.strftime('%Y-%m-%d') }}');

MERGE `demo_project.ops.sales_daily_releases` AS tgt
USING (
  SELECT DATE('{{ data_interval_start.strftime('%Y-%m-%d') }}') AS business_date,
         TIMESTAMP('{{ data_interval_start.isoformat() }}') AS interval_start_utc,
         TIMESTAMP('{{ data_interval_end.isoformat() }}') AS interval_end_utc,
         'sales_daily_candidate_{{ data_interval_start.strftime('%Y%m%d') }}' AS candidate_id,
         CURRENT_TIMESTAMP() AS published_at_utc
) AS src
ON tgt.business_date = src.business_date
WHEN MATCHED THEN
  UPDATE SET interval_start_utc = src.interval_start_utc,
             interval_end_utc = src.interval_end_utc,
             candidate_id = src.candidate_id,
             published_at_utc = src.published_at_utc
WHEN NOT MATCHED THEN
  INSERT (business_date, interval_start_utc, interval_end_utc,
          candidate_id, published_at_utc)
  VALUES (src.business_date, src.interval_start_utc, src.interval_end_utc,
          src.candidate_id, src.published_at_utc);
COMMIT TRANSACTION;
                """,
            }
        },
    )
    candidate_ok >> publish_mart

    @task(task_id="confirm_published_mart")
    def confirm_published_mart() -> None:
        start, _, _ = current_day_and_bounds()
        client = bigquery.Client(project=PROJECT)
        sql = """
          SELECT COUNT(*) AS release_count
          FROM `demo_project.ops.sales_daily_releases`
          WHERE business_date = @day
        """
        cfg = bigquery.QueryJobConfig(query_parameters=[
            bigquery.ScalarQueryParameter("day", "DATE", start.date())
        ])
        result = next(iter(client.query(
            sql, job_config=cfg, location=BQ_LOCATION
        ).result()))
        if result.release_count != 1:
            raise ValueError("Release record missing or duplicated")
        # Nếu BI có cache/API riêng, bổ sung bước xác minh
        # phiên bản thực sự consumer nhìn thấy, không suy từ BigQuery.

    published_ok = confirm_published_mart()
    publish_mart >> published_ok
~~~

**DAG minh họa có chủ ý**: tạo ra đường đi và ranh giới trách nhiệm, không đóng giả đã có hạ tầng thật. Nhánh `validate_source_manifest` chỉ kiểm **một file, số hàng > 0**, không tính hash trong code; để lên production phải kiểm generation/hash và trạng thái nguồn. `verify_candidate` kiểm hình thức/số dòng, còn reconciliation đầy đủ phải đặt thành quality gate hoặc dbt tests có bằng chứng. `confirm_published_mart` kiểm release record, không thể chứng minh BI cache đã cập nhật nếu chưa hỏi trực tiếp API/BI.

**Các chi tiết phụ thuộc phiên bản cần kiểm tra khi triển khai:**

- `CloudRunExecuteJobOperator` có thể nhận `overrides` theo container name, args và env. Tên container trong job thật phải đúng; image phải có code/entrypoint nhận các tham số.
- `GCSToBigQueryOperator` hỗ trợ template cho `source_objects` và `destination_project_dataset_table`. Bảng đích phải tạo trước đúng partitioning; `schema_fields` phải khớp NDJSON và BigQuery schema.
- Trong Airflow 3.x dùng `airflow.sdk`; một số môi trường Cloud Composer/Airflow 2.x dùng `from airflow import DAG`, `from airflow.decorators import task` và `from airflow.operators.python import get_current_context`.
- `sourceUris` không tham chiếu object generation. Muốn pin nội dung phải làm path/snapshot **bất biến**, có manifest và kiểm hash.
- Phần SQL BigQuery giả định DML transaction và các bảng mart/release đã tồn tại; hãy chạy test dry-run/thiết lập quyền và transaction trong sandbox trước.
- Không dùng sample này để suy rằng mọi BigQuery load/job đều được chấp nhận qua vùng dữ liệu khác nhau; cấu hình bucket/BigQuery locations phải tương thích.

### 5.3. Chú ý quan hệ phụ thuộc

~~~text
extract_source
    ↓
validate_source_manifest
    ↓
load_partition
    ↓
verify_loaded_partition
    ↓
dbt_build_candidate
    ↓
verify_candidate
    ↓
publish_mart
    ↓
confirm_published_mart
~~~

Mỗi mũi tên là **gate bắt buộc**. Tránh đặt task publish có `trigger_rule="all_done"` để “luôn chạy” khi một upstream fail: điều đó có thể công bố dữ liệu chưa đạt điều kiện. Nếu cần task gửi alert/cleanup chạy dù lỗi, tách chúng khỏi đường phát hành, tránh làm DAG Run báo thành công giả chỉ vì một leaf task `all_done` hoàn thành.

## 6. dbt: tạo candidate đúng interval, không đụng mart đang phục vụ

### 6.1. Mô hình SQL tham khảo

Giả sử `target=prod` trong dbt profile chỉ tới BigQuery dataset `mart_stage`, model `sales_daily_candidate` có thể viết như sau:

~~~sql
-- models/marts/sales_daily_candidate.sql (BigQuery SQL + dbt Jinja)
{{ config(
    materialized='table',
    alias='sales_daily_candidate_' ~ var('candidate_suffix')
) }}

WITH dedup AS (
    SELECT
        order_id,
        ordered_at_utc,
        source_committed_at_utc,
        source_seq,
        order_status,
        amount_vnd
    FROM `demo_project.raw.orders_cdc`
    WHERE _PARTITIONDATE = DATE('{{ var("window_date") }}')
      AND ordered_at_utc >= TIMESTAMP('{{ var("window_date") }}')
      AND ordered_at_utc < TIMESTAMP(
          DATE_ADD(DATE('{{ var("window_date") }}'), INTERVAL 1 DAY)
      )
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY order_id
        ORDER BY source_seq DESC, source_committed_at_utc DESC
    ) = 1
)

SELECT
    DATE('{{ var("window_date") }}') AS business_date,
    COUNTIF(order_status IN ('PAID', 'COMPLETED')) AS paid_orders,
    COALESCE(
        SUM(IF(
            order_status IN ('PAID', 'COMPLETED'),
            amount_vnd,
            CAST(0 AS NUMERIC)
        )),
        CAST(0 AS NUMERIC)
    ) AS booked_sales_vnd
FROM dedup
~~~

Mô hình này **định nghĩa một dòng một ngày** và dedup theo `order_id` dựa trên `source_seq` tăng đơn điệu trong source contract. Nếu `source_seq` không bảo đảm hoặc một đơn xuất hiện từ nhiều hệ thống, phải bổ sung khóa/priority và phát hiện xung đột; không lấy tùy ý dòng “mới nhất” theo timestamp có thể trùng. Đây là số liệu **booked sales trên snapshot đã chốt**, không tự tính hoàn tiền hay các thay đổi trạng thái xuất hiện sau cutoff.

**Các điều kiện cần xác nhận:** `amount_vnd` dùng `NUMERIC` với đơn vị VND, không âm theo nghiệp vụ; `ordered_at_utc` và `source_committed_at_utc` là TIMESTAMP UTC; các nguồn có thể có đơn hủy/đổi trạng thái. Việc lọc trạng thái phải phù hợp định nghĩa đã duyệt. Query `COUNTIF` và `SUM` không được tính các phiên bản trùng.

### 6.2. dbt build và quality artifacts

Tác vụ Cloud Run chạy tương đương lệnh shell đã truyền vào container:

~~~bash
dbt build \
  --target prod \
  --select sales_daily_candidate \
  --vars '{"window_date": "2026-12-15", "candidate_suffix": "20261215"}'
~~~

`dbt build` xây và kiểm các resource được chọn theo dependency/test selection, nhưng **chỉ những test được định nghĩa và thực thi mới có giá trị**. Cần thu thập `manifest.json`, `run_results.json` và invocation ID vào GCS/artifact store gắn interval, code SHA và input snapshot. Trong mô hình này, bản candidate `mart_stage.sales_daily_candidate_20261215` **chưa phải dữ liệu công khai**.

Một khai báo dbt cơ bản:

~~~yaml
# models/marts/schema.yml; cú pháp test có thể cần điều chỉnh theo phiên bản dbt.
version: 2
models:
  - name: sales_daily_candidate
    description: "One row for the selected UTC data interval"
    columns:
      - name: business_date
        data_tests:
          - not_null
          - unique
      - name: paid_orders
        data_tests:
          - not_null
      - name: booked_sales_vnd
        data_tests:
          - not_null
~~~

Những test trên **chưa đủ** bảo đảm đúng nghiệp vụ; phải bổ sung test tổng tiền đối soát source/fact, `source_seq` không xung đột, count sau dedup, trạng thái hợp lệ, không có ngày ngoài interval và cơ chế ghi exception.

### 6.3. Chỉ tạo một candidate mỗi ngày có đủ an toàn?

Mẫu trên tạo tên candidate theo ngày, giúp dễ đọc nhưng có giới hạn:

- Khi rerun cùng ngày, `materialized=table` có thể ghi lại candidate; nếu job khác đồng thời publish, sẽ có race.
- `max_active_runs=1` ngăn chồng các scheduled runs **trong cùng DAG**, không ngăn DAG khác hoặc người dùng bên ngoài ghi vào bảng.
- Đối với backfill/correction nhiều phiên bản, nên thêm **`release_version`, `input_snapshot_id` hoặc `candidate_generation`** vào tên candidate hoặc dùng bảng partitioned có version; phát hành bằng pointer/snapshot có kiểm soát.
- Nếu chỉ đặt version trong tên file nhưng dữ liệu nguồn không pin, retry vẫn có thể đọc nội dung khác.

Ví dụ production nên ghi:

~~~text
interval_key=20261215
source_snapshot=orders-snap-153
dbt_code_sha=7e8d... (minh họa)
candidate_generation=candidate-20261215-002
quality_report=gs://.../quality/20261215/candidate-002.json
active_release=mart-sales-20261215-002
~~~

## 7. Công bố mart: giao dịch, version và bằng chứng

### 7.1. Tại sao không cho dbt ghi thẳng vào mart?

Nếu dbt sửa trực tiếp `mart.sales_daily` rồi kiểm thử ở task sau, consumer có thể nhìn thấy một bản **chưa qua quality gate** trong lúc task kiểm tra đang fail. Cách an toàn hơn:

1. `dbt build` ghi **candidate tách biệt** và kiểm.
2. Kiểm lại candidate theo business contract và source manifest.
3. Publish riêng ngày D vào bảng phục vụ hoặc đổi active version pointer một cách nhất quán.
4. Ghi release manifest và xác nhận cổng đọc có bản mới.

Ví dụ `publish_mart` dùng transaction:

~~~sql
-- SQL BigQuery minh họa, tham số ngày D đã được truyền từ Airflow.
BEGIN TRANSACTION;

DELETE FROM `demo_project.mart.sales_daily`
WHERE business_date = DATE('2026-12-15');

INSERT INTO `demo_project.mart.sales_daily`
  (business_date, paid_orders, booked_sales_vnd)
SELECT business_date, paid_orders, booked_sales_vnd
FROM `demo_project.mart_stage.sales_daily_candidate_20261215`
WHERE business_date = DATE('2026-12-15');

-- Trong cùng transaction, MERGE release record cho kỳ D.
-- Cấu trúc MERGE chi tiết có trong DAG mẫu ở Mục 5.
COMMIT TRANSACTION;
~~~

**Phạm vi atomicity:** transaction này giúp thay partition D và release record thành một lần commit trong BigQuery, nhưng **không đồng thời điều khiển GCS, Cloud Run, dbt artifacts hoặc BI cache**. Nếu BI cần API cache/materialization riêng, thêm bước consumer-visible confirmation hoặc phương pháp phát hành theo release pointer và quy trình invalidation.

Khi một task SQL fail trước `COMMIT`, các thay đổi trong transaction không nên được xem là đã phát hành. Cần xác nhận **job status và snapshot thực tế** thay vì chỉ tin log “task started”.

### 7.2. Những trường phải nằm trong release manifest

| Thuộc tính | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `data_interval_start_utc/end_utc` | Định danh cửa sổ nửa mở | 15/12 → 16/12 UTC |
| `business_date` | Grain vật lý/logic của mart | 2026-12-15 |
| `source_snapshot_ref` | Phiên bản nguồn đã xử lý | orders-snap-153 |
| `gcs_manifest_ref`, `object_generations` | File nào được nạp | `_READY.json`, generation/sha |
| `bigquery_load_job_id`, `raw_partition` | Bằng chứng load | job ID, `raw.orders_cdc` ngày 15/12 |
| `dbt_invocation_id`, `code_sha` | Logic và kết quả build | ID thực và Git SHA |
| `candidate_table`, `quality_report_ref` | Bản đã kiểm | candidate-002 + PASS |
| `published_version`, `published_at` | Bản mart hiện hành | release-002, UTC time |
| `consumer_visible_at` | Khi consumer đọc được bản | BI/API confirmation |
| `processing_mode`, `run_id` | Scheduled/backfill/correction | scheduled hoặc backfill |

Mã DAG rút gọn chỉ ghi một vài trường vào `ops.sales_daily_releases`; **để vận hành thật phải mở rộng** theo bảng trên hoặc gắn tới immutable manifest đầy đủ. Nếu có hai bản cùng ngày, cần lưu cả **lịch sử release**, không chỉ hàng current pointer. Cơ chế rollback phải biết chính xác bản nào để phục hồi.

### 7.3. Đo freshness và SLA/SLO

Với dữ liệu ngày D (UTC) kết thúc `2026-12-16T00:00Z`, giả sử business owner đặt SLO **mart nhìn thấy trước 00:30 UTC ngày 16/12**:

- Airflow task extract bắt đầu 00:03, xong 00:09.
- BigQuery load xong 00:12; dbt build/test xong 00:22.
- Quality gate xong 00:24; BigQuery publish commit 00:26.
- BI cache chỉ hiển thị phiên bản mới lúc 00:33.

**Kết luận đúng:** BigQuery mart publish trước deadline 4 phút, nhưng **consumer-visible SLO vi phạm 3 phút** nếu cam kết tính tới BI; không gọi toàn tuyến đạt SLO chỉ vì Airflow DAG SUCCESS lúc 00:26. Phải định nghĩa điểm đo rõ ràng.

## 8. Retry, catchup, backfill và late-arriving data

### 8.1. Một lần retry phải làm gì?

| Stage | Retry an toàn khi nào? | Cần tránh |
| --- | --- | --- |
| Extract source | Cùng snapshot/cursor; kiểm file/hash hoặc output immutable | Dùng NOW() đọc trạng thái nguồn mới mà vẫn mang khóa interval cũ |
| GCS write | Object generation precondition/manifest version, không viết lẫn file lỗi | Overwrite nội dung đang được BigQuery load |
| BigQuery load | Ghi đè đúng partition D hoặc thực hiện job attach an toàn | `WRITE_APPEND` mà không dedup |
| dbt build | Candidate cho đúng interval/source generation; full recompute idempotent | Build lẫn dữ liệu kỳ khác vì SQL dùng `CURRENT_DATE()` |
| Quality tests | Re-run trên **cùng candidate snapshot** | Test trên bảng thay đổi sau khi đã kiểm |
| Publish | Transaction/compare-and-swap hoặc pointer có version | Cập nhật mart ngày khác, publish bản cũ đè bản mới |
| Notification/BI refresh | Có `release_id` chống gửi trùng hoặc cập nhật nhầm cache | Gửi “thành công” trước khi đã verify |

Không đồng nhất **Airflow retry** với bảo đảm transactional; mỗi external system cần idempotency riêng. Đối với BigQuery job ID, cần phân biệt retry của **task instance đang chạy** và manual re-run ở **một DAG run khác**, vì cơ chế attach/idempotence theo từng provider/version có thể khác.

### 8.2. Catchup và backfill

`catchup=False` trong code mẫu giúp tránh tự chạy toàn bộ các interval trước đó chỉ vì DAG được bật muộn. Nó **không cấm** một backfill lịch sử được lên kế hoạch có chủ ý. Khi chạy backfill:

1. Chọn rõ khoảng interval và thứ tự, ví dụ 14/12 và 15/12 UTC.
2. Xác nhận nguồn có **snapshot/cursor tái hiện lịch sử**, nếu không phải gắn nhãn recomputation với cutoff mới.
3. Pin code/contract/input version; phân biệt `processing_mode=backfill`.
4. Tránh chạy song song ghi cùng partition của DAG scheduled hoặc một backfill khác.
5. Dùng candidate và release riêng; chỉ cutover sau khi quality gates đạt và consumer impact được duyệt.
6. Quan sát chi phí BigQuery load, dbt queries, GCS storage và ảnh hưởng đến pipeline thường ngày.

**Manual triggering có data interval không nhất thiết bằng logical date do người dùng nhập.** Trước khi chạy nhiều kỳ, kiểm `data_interval_start/end` mà scheduler/timetable tạo ra, không chỉ nhìn chuỗi run ID hoặc `ds`.

### 8.3. Dữ liệu đến muộn và cập nhật trạng thái

Có ít nhất hai khái niệm thời gian:

- `ordered_at_utc`: đơn được tạo (event/business time).
- `source_committed_at_utc`: phiên bản cập nhật được commit vào nguồn (change time).

Một đơn tạo ngày 15/12 nhưng bị hủy ngày 17/12 **không nằm trong snapshot ngày 15/12 đã chốt** nếu chỉ quét các change phát sinh trước cutoff. Khi nguồn gửi change của ngày 17/12, pipeline correction phải biết **đơn nào/ngày kinh doanh nào bị ảnh hưởng**, cập nhật fact và tính lại partition mart ngày 15/12 có kiểm soát. Không đưa sự kiện hủy vào mart ngày 17/12 như thể một đơn mới.

Với luồng CDC liên tục, có thể dùng BigQuery ingestion theo **source commit interval** thay vì order-created interval, sau đó dùng **tập `affected_business_dates`** để quyết định những partition Gold cần làm lại. Điều này khác ví dụ đơn giản một interval → một mart partition; cần nêu sự khác biệt trong contract và DAG của production.

### 8.4. Kịch bản cạnh tranh bản phát hành

Giả sử backfill D=15/12 dùng source snapshot cũ, chạy chậm và hoàn thành **sau** correction mới cho ngày đó. Nếu publish chỉ có `DELETE+INSERT` theo ngày D, bản cũ có thể ghi đè bản mới. Cần thêm:

- `source_revision` hoặc `release_generation` có thứ tự tin cậy.
- Kiểm `candidate_revision >= active_revision` theo **business policy**, dùng transaction/compare-and-swap để không đảo thứ tự.
- Lịch sử release và khả năng rollback; phân quyền publish chỉ qua một cổng.
- Kiểm lại current source version ngay trước cutover nếu downstream yêu cầu luôn mới nhất.

`max_active_runs=1` chỉ giảm cạnh tranh trong một DAG, **không thay được** kiểm version ở nơi lưu dữ liệu chung.

## 9. Bảo mật, IAM và chi phí

### 9.1. Phân quyền theo chặng

| Danh tính chạy | Quyền cần có (theo khả năng provider) | Không nên có |
| --- | --- | --- |
| Composer/Airflow scheduler/worker | Được phép execute Cloud Run Jobs, tạo BigQuery load/query jobs, đọc manifest GCS | Owner toàn project nếu không cần |
| Extractor Cloud Run Job SA | Read-only nguồn, ghi đúng prefix GCS staging, metadata theo policy | Ghi mart production |
| dbt Cloud Run Job SA | Read raw/Silver và ghi candidate staging; đủ quyền chạy SQL/tests | Quyền publish/ghi đè mart consumer nếu chưa qua gate |
| Publisher SA | Được cập nhật đúng mart/release table, đọc candidate đã kiểm | Quyền đọc dữ liệu nguồn không liên quan |
| BI consumer SA/user | Chỉ đọc published mart hoặc authorized serving view | Đọc raw/staging/candidate và credentials |

Quyền thực tế bao gồm `bigquery.jobs.create`, quyền dữ liệu trên datasets thích hợp, `storage.objects.get` và quyền execute Cloud Run jobs; phải triển khai theo nguyên tắc **ít quyền nhất** và kiểm tra khả năng impersonation. Không gắn service-account keys vào biến môi trường nếu có thể dùng identity được quản lý.

### 9.2. Chi phí và giới hạn

- BigQuery load job và BigQuery query/dbt có mô hình tính phí khác nhau; kiểm billing/quota theo dịch vụ và cấu hình thực.
- Partition filter giúp tránh quét cả raw/mart; trong ví dụ `_PARTITIONDATE` và `business_date` đều phải được lọc theo interval.
- Tài nguyên Cloud Run, GCS storage/requests, logging, dbt query scan và Composer luôn chạy có thể phát sinh chi phí ngoài SQL.
- Không lưu các NDJSON/lịch sử candidate vô thời hạn mà không có retention, nhưng cũng không xóa bằng chứng trước thời hạn cần replay/audit.
- Dùng pool/`max_active_runs`, giới hạn số backfill và dự báo quota để không làm nghẽn các pipeline khác.

## 10. Quan sát DataOps: từ run đến data product

### 10.1. Những sự kiện cần ghi

Một record `ops.pipeline_window_runs` hoặc hệ thống telemetry có thể chứa:

~~~json
{
  "pipeline_id": "orders_daily_mart",
  "environment": "prod",
  "data_interval_start_utc": "2026-12-15T00:00:00Z",
  "data_interval_end_utc": "2026-12-16T00:00:00Z",
  "interval_key": "20261215",
  "processing_mode": "scheduled",
  "source_snapshot_ref": "orders-source-snapshot-example-153",
  "gcs_manifest_ref": "gs://demo-orders-landing/orders/window=20261215/_READY.json",
  "source_row_count": 5,
  "bigquery_raw_partition": "raw.orders_cdc:20261215",
  "loaded_row_count": 5,
  "dbt_candidate": "mart_stage.sales_daily_candidate_20261215",
  "candidate_paid_orders": 2,
  "candidate_booked_sales_vnd": 800,
  "quality_gate": "passed",
  "release_id": "sales-20261215-release-example",
  "published_at_utc": "2026-12-16T00:26:00Z",
  "consumer_visible_at_utc": "2026-12-16T00:33:00Z"
}
~~~

Số liệu trong JSON thuộc **ví dụ bài tập ở Mục 11**, không phải log thật. Thời điểm publish/consumer là giả định phục vụ phân biệt SLA. Trong production, thêm code SHA, GCS object generations, job IDs, dbt artifacts và input snapshot checksums; không chỉ dựa vào tên table/ngày.

### 10.2. Các panel và alert

| Panel | Chỉ số | Alert phù hợp |
| --- | --- | --- |
| Interval coverage | Kỳ nào đến hạn, có source manifest và release chưa | Thiếu kỳ đến hạn hoặc no-data không được xác minh |
| Source → raw reconciliation | Source rows, loaded rows, rejects, duplicated events | Count không khớp sau cutoff |
| dbt & candidate quality | Model/test status, candidate ID, business metrics | Test không chạy/FAIL/UNKNOWN |
| Publication | `active_release`, published-at, version/source snapshot | Publish cũ đè mới, không có release record |
| Freshness tại consumer | `consumer_visible_at - data_interval_end` | Trễ deadline mart hoặc BI |
| Cost & performance | Cloud Run duration, load bytes, BigQuery bytes processed, retry | Chi phí bất thường/backfill nặng |
| Lineage | Source manifest → BQ job → dbt invocation → release | Thiếu liên kết hoặc không tái tạo được |

Đặc biệt, một task `dbt_build_candidate` SUCCESS nhưng `publish_mart` chưa chạy không có nghĩa data product đã được cập nhật; ngược lại, một bảng `mart.sales_daily` có ngày D chưa chắc đúng phiên bản mới nhất khi BI cache vẫn cũ. Cần tách ba trạng thái **BUILD VERIFIED**, **MART PUBLISHED** và **CONSUMER VISIBLE**.

### 10.3. Runbook khi có kỳ bị thiếu

~~~mermaid
flowchart TD
    A["Interval D quá deadline"] --> B{"Có release D + consumer thấy?"}
    B -->|Có| C["Kiểm BI cache và metric/quality"]
    B -->|Không| D{"Candidate D đã qua gate?"}
    D -->|Có| E["Kiểm publish transaction và release pointer"]
    D -->|Không| F{"BigQuery raw D đối soát source?"}
    F -->|Có| G["Kiểm dbt model/tests/source versions"]
    F -->|Không| H{"GCS _READY + load job D?"}
    H -->|Có| I["Kiểm schema, target partition, load errors"]
    H -->|Không| J["Kiểm exporter/cursor/source availability"]
    E --> K["Chạy lại đúng interval, verify consumer"]
    G --> K
    I --> K
    J --> K
    C --> K
~~~

Điều tra theo **interval cụ thể** và lưu từng job ID; không “rerun latest” bừa bãi. Nếu nguồn không thể tái lập snapshot, ghi rõ bất định và xin quyết định re-compute có kiểm soát.

## 11. Bài tập thực hành: lắp DAG và kiểm dữ liệu theo interval

### Đề bài

Hệ thống quản lý đơn hàng dùng DAG `orders_daily_mart` chạy daily UTC. Mỗi run xuất dữ liệu đơn hàng thành NDJSON trên GCS, load vào BigQuery raw partition, dùng dbt dedup và cộng tổng doanh số, sau đó publish mart nếu pass quality gates. **Không có late correction ngoài khoảng snapshot của tình huống này.**

Ngày cần xử lý là **15/12/2026 UTC**. Giả sử nguồn đã chốt snapshot, có **5 change records** thuộc cùng `ordered_at_utc` ngày 15/12:

| order_id | ordered_at_utc (UTC) | source_seq | order_status | amount_vnd |
| --- | --- | ---: | --- | ---: |
| O21 | 02:00 | 1 | PAID | 300 |
| O22 | 08:30 | 1 | PAID | 400 |
| O22 | 08:30 | 2 | CANCELLED | 400 |
| O23 | 22:59 | 1 | COMPLETED | 500 |
| O24 | 23:30 | 1 | FAILED | 900 |

Đây là **dữ liệu đào tạo**, không phải doanh số của doanh nghiệp thật. Cả năm record đều nằm trong interval; O22 có hai phiên bản, khi tính mart chỉ lấy `source_seq` lớn nhất. Với đơn `FAILED` hoặc `CANCELLED`, không tính vào `booked_sales_vnd`.

1. Xác định `data_interval_start`, `data_interval_end`, `interval_key` và thời điểm sớm nhất Airflow có thể schedule run `@daily` của ngày này.
2. Viết đường dẫn GCS `orders.ndjson`, `_READY.json`; chỉ định partition raw BigQuery, tên candidate dbt và khóa partition mart.
3. Tính số record trong source manifest, số record được load vào raw, số `order_id` sau dedup, `paid_orders` và `booked_sales_vnd`.
4. Nếu `GCSToBigQueryOperator` dùng `WRITE_APPEND` và được chạy lại, cần kiểm/đổi gì để không nhân bản? Nếu dùng `WRITE_TRUNCATE` nhưng **bỏ partition decorator**, nguy cơ là gì?
5. Nếu dbt candidate tạo xong nhưng test chất lượng FAIL, `publish_mart` và BI phải ở trạng thái nào? Nêu cách chứng minh điều đó.
6. Giả sử publish BigQuery lúc **00:26** ngày 16/12, BI nhìn thấy lúc **00:33**, SLO yêu cầu nhìn thấy trước **00:30**. Tầng nào đạt/chưa đạt? Tính độ trễ.
7. Xây test cho **backfill ngày 15/12 sau khi ngày 16/12 đã công bố**: partition nào được phép thay đổi, thông tin lineage nào phải bất biến, làm sao phát hiện bản snapshot cũ ghi đè bản mới?

### Gợi ý tự đối chiếu

**1. Interval:** `[2026-12-15T00:00:00Z, 2026-12-16T00:00:00Z)`, khóa `20261215`. Run daily thông thường **không bắt đầu trước 00:00 UTC ngày 16/12** (còn tùy scheduler và tài nguyên).

**2. Đích theo kỳ:** `gs://demo-orders-landing/orders/window=20261215/orders.ndjson`; manifest cùng prefix `_READY.json`; raw partition `raw.orders_cdc$20261215` trong bảng partitioned; candidate `mart_stage.sales_daily_candidate_20261215`; Gold `mart.sales_daily` tại `business_date = DATE '2026-12-15'`.

**3. Số liệu:** manifest **5 change records**, raw **5 dòng**. Sau chọn `source_seq` mới nhất cho mỗi đơn còn **4 đơn duy nhất**: O21 PAID, O22 CANCELLED, O23 COMPLETED, O24 FAILED. Do đó `paid_orders=2` và `booked_sales_vnd=300+500=800` VND. **Không** cộng O22 PAID cũ hoặc O24 FAILED.

**4. Retry:** `WRITE_APPEND` có thể tạo **10 raw rows** sau lần load thứ hai, làm tăng phí và cần dedup; tốt hơn là partition-scoped `WRITE_TRUNCATE`, source path bất biến và chiến lược job ID/reattach rõ ràng. Bỏ decorator có thể **truncate toàn bảng**, làm mất các ngày khác.

**5. Gate:** dbt FAIL hoặc test chưa chạy/UNKNOWN thì candidate không được publish, mart bản đang phục vụ phải giữ nguyên; cần audit trạng thái task, candidate/release manifest và truy vấn mart/BI trước–sau. Task `publish_mart` dùng `all_success` từ quality gate.

**6. Timeliness:** BigQuery publish 00:26 **đúng hạn** ở tầng mart; BI nhìn thấy 00:33 **trễ 3 phút** so với deadline 00:30. Từ interval end 00:00 tới BigQuery publish là **26 phút**, tới BI là **33 phút**. Nếu SLO kết thúc tại BI, toàn tuyến **không đạt**.

**7. Backfill:** chỉ được cập nhật **business_date=2026-12-15** và release của interval tương ứng, không sửa 16/12; cần pin source snapshot/manifest hash, object generations, code/dbt versions, load job, candidate ID và test evidence. Dùng source/release revision + transactional compare để bản cũ không override bản đã correction.

## 12. Checklist triển khai production

1. **Interval contract:** đã xác định timezone, timetable, khoảng nửa mở và business date khác UTC nếu có?
2. **Nguồn:** snapshot/CDC cursor, sự kiện đến muộn và tái lập lịch sử có được mô tả không?
3. **GCS:** đã có immutable file(s), `_READY` manifest, hash/generation và chiến lược chống file viết dở?
4. **Load:** đúng BigQuery location/schema/format/partition decorator, count reconciliation và job retry?
5. **dbt:** có parameter truyền `window_date` hoặc hai cận, candidate riêng, `manifest/run_results` và data quality?
6. **Publish:** không cho consumer đọc candidate, có atomic partition replace/release pointer và kiểm cạnh tranh với backfill?
7. **DataOps:** có lineage từ source snapshot tới consumer-visible version, monitor/alert cho interval thiếu, lỗi và cost?
8. **Retry:** task có idempotent output, xử lý partial effects, file bất biến và phân biệt task retry với manual re-run?
9. **Security:** service account/tables/buckets/cloud run jobs dùng IAM least privilege, không có secrets trong DAG/log?
10. **Testing:** đã thử boundary `[start,end)`, zero-row, schema drift, timeout, retry, backfill, duplicate source_seq và publish rollback?
11. **Consumer:** đã thử quyền đọc, query latency, BI cache/invalidation và thời điểm consumer thực sự thấy bản mới?
12. **Version:** đã pin Airflow/Google provider/dbt versions, kiểm migration trên sandbox và giữ tài liệu tương thích?

## Tài liệu tham khảo chính thức

- [Airflow — Dag Runs và Data Interval](https://airflow.apache.org/docs/apache-airflow/stable/dag-run.html)
- [Airflow — Templates Reference](https://airflow.apache.org/docs/apache-airflow/stable/templates-ref.html)
- [Airflow — Best Practices và idempotent tasks](https://airflow.apache.org/docs/apache-airflow/stable/best-practices.html)
- [Google provider — GCS to BigQuery Operator](https://airflow.apache.org/docs/apache-airflow-providers-google/stable/operators/transfer/gcs_to_bigquery.html)
- [Google provider — BigQuery Operators](https://airflow.apache.org/docs/apache-airflow-providers-google/stable/operators/cloud/bigquery.html)
- [Google provider — Cloud Run Operators](https://airflow.apache.org/docs/apache-airflow-providers-google/stable/operators/cloud/cloud_run.html)
- [BigQuery — Load data into partitioned tables](https://docs.cloud.google.com/bigquery/docs/load-data-partitioned-tables)
- [dbt — dbt build command](https://docs.getdbt.com/reference/commands/build)

**Kết luận:** Một DAG Airflow tốt không chỉ xâu chuỗi `extract → load → dbt → publish`: nó làm cho **mỗi đầu ra có thể truy ngược về đúng data interval và nguồn dữ liệu đã chốt**. Dùng `data_interval_start/end` cho mọi chặng, GCS manifest bất biến, BigQuery load đúng partition, dbt candidate được kiểm thử và publish có transaction/release record sẽ giúp retry và backfill an toàn hơn. Khi thêm phân quyền, lineage, observability và xác minh tại điểm đọc consumer, đội Data Engineering có thể vận hành pipeline Google Cloud **có kiểm soát thời gian, chất lượng và phiên bản**, thay vì chỉ dựa vào trạng thái DAG xanh.
