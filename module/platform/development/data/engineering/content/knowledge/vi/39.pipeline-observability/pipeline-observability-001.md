# Thiết kế log có cấu trúc theo dataset, task và run ID

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Thiết kế **log có cấu trúc (structured logging)** để truy vết một lần chạy pipeline từ tác vụ điều phối đến dataset nguồn và đầu ra.
2. Phân biệt `pipeline_id`, `run_id`, `task_id`, `task_run_id`, `attempt` và định danh dataset; chọn đúng trường làm khóa liên kết.
3. Xác định **event taxonomy**, trường bắt buộc, trường tùy chọn và quy tắc nhất quán giữa Spark, dbt, bộ điều phối và job kiểm tra chất lượng.
4. Áp dụng ghi log JSON, tìm sự cố bằng truy vấn theo run/dataset/task, đồng thời tránh nhầm trạng thái thực thi với trạng thái dữ liệu đã được công bố.
5. Kiểm soát chất lượng, chi phí, độ trễ, khả năng liên kết và bảo mật của hệ thống thu thập log.

Bài thuộc chương **Quan sát pipeline** của module **DATA_ENGINEERING**: thiết kế kho dữ liệu và lakehouse, xây dựng luồng thu thập và biến đổi dữ liệu theo lô hoặc thời gian thực, điều phối tác vụ, kiểm tra chất lượng, theo dõi lineage và vận hành với dbt, Spark cùng công cụ DataOps.

## 1. Vì sao chỉ ghi chuỗi thông báo là chưa đủ?

Một pipeline dữ liệu có thể trải qua nhiều thành phần:

- Scheduler kích hoạt DAG theo ngày nghiệp vụ.
- Spark đọc dữ liệu nguồn và xử lý một hoặc nhiều phân vùng.
- dbt tạo model/bảng tổng hợp từ đầu ra đã chuẩn hóa.
- Bộ kiểm tra chất lượng đánh giá tính đầy đủ, duy nhất và độ mới dữ liệu.
- Bước publish cung cấp bảng hoặc snapshot đã được kiểm tra cho consumer.

Nếu các thành phần chỉ ghi:

~~~text
Starting...
Processed 1500 rows
Done
Failed with exception
~~~

người vận hành không thể biết dòng `Done` thuộc **pipeline nào**, **lần chạy nào**, **task nào**, hay có tạo ra **đúng phiên bản dataset được báo cáo sử dụng** hay không. Khi scheduler retry hoặc hai ngày được chạy backfill cùng lúc, log nhiều job có thể xen kẽ, khiến điều tra theo thời gian trở nên thiếu tin cậy.

Ghi log có cấu trúc biến thông điệp thành một **sự kiện máy đọc được** gồm những trường được định nghĩa nhất quán:

~~~json
{
  "schema_version": "1.0",
  "event_time_utc": "2026-12-16T01:05:20.000Z",
  "level": "INFO",
  "event_type": "DATASET_READ",
  "service": "data_engineering",
  "environment": "prod",
  "pipeline_id": "sales_daily_revenue",
  "run_id": "run-20261216-0100",
  "task_id": "spark_aggregate_orders",
  "task_run_id": "task-run-a1",
  "attempt": 1,
  "event_id": "evt-0002",
  "dataset_id": "catalog://prod/sales/raw/orders",
  "dataset_role": "INPUT",
  "dataset_partition": "business_date=2026-12-15",
  "dataset_version": "orders-v129",
  "row_count": 1500
}
~~~

Tất cả thời điểm, tên và số liệu trong bài là **dữ liệu ví dụ giả định**, không phải log thực tế. `catalog://...` là quy ước định danh được chọn để minh họa, không phải URI chuẩn bắt buộc của một nền tảng.

Từ JSON này, hệ thống log có thể lọc `run_id`, nhóm theo `task_id`, tìm tất cả sự kiện đọc `dataset_id`, nối với bản ghi run và dựng lại chuỗi vận hành. Không cần đoán thông tin bằng regex trên một câu thông báo tự do.

## 2. Mô hình định danh: dataset, task và run không thể dùng thay nhau

Một mô hình định danh chuẩn là nền tảng của khả năng quan sát.

| Trường | Ý nghĩa | Vòng đời định danh | Ví dụ |
| --- | --- | --- | --- |
| `service` | Hệ thống hoặc dịch vụ phát log | Ổn định theo sản phẩm/vận hành | `data_engineering` |
| `environment` | Môi trường tạo sự kiện | Ổn định theo không gian triển khai | `prod` |
| `pipeline_id` | Định danh logic của pipeline | Không đổi qua nhiều lần chạy | `sales_daily_revenue` |
| `run_id` | Một lần thực thi logic của pipeline | Riêng cho từng lần chạy; kể cả backfill | `run-20261216-0100` |
| `task_id` | Tác vụ logic trong pipeline/DAG | Lặp lại giữa các run | `spark_aggregate_orders` |
| `task_run_id` | Một lần thực thi task cụ thể | Riêng cho từng lần thực thi/attempt | `task-run-a1` |
| `attempt` | Số lần thử của task trong run | 1, 2, 3... theo quy ước | `1` |
| `dataset_id` | Dataset logic đang được tác động | Ổn định giữa các run nếu cùng dataset | `catalog://prod/sales/raw/orders` |
| `dataset_partition` | Phần dữ liệu được xử lý | Có thể thay đổi theo run | `business_date=2026-12-15` |
| `dataset_version` | Phiên bản/snapshot/commit khi hệ thống biết | Cụ thể cho trạng thái dữ liệu | `orders-v129` |
| `event_id` | Một sự kiện log | Duy nhất trong nguồn phát hoặc phạm vi đã quy định | `evt-0002` |

**Không gộp `task_id` với `task_run_id`.** Task `spark_aggregate_orders` có thể chạy hằng ngày và được retry hai lần trong cùng ngày. Nếu ghi mọi sự kiện dưới một `task_id` mà thiếu `run_id` và `attempt`, người vận hành khó biết lần nào thất bại và lần nào thật sự tạo đầu ra.

**Không coi `run_id` là ngày nghiệp vụ.** Một ngày có thể được chạy lại vì sửa lỗi hoặc backfill. Hai run có cùng tham số `business_date=2026-12-15` vẫn là hai sự kiện thực thi riêng.

**Không coi tên dataset là phiên bản dữ liệu.** `catalog://prod/sales/raw/orders` định danh bảng logic; `orders-v129` định danh snapshot đã đọc trong ví dụ. Một phiên chạy có thể đọc nhiều dataset, mỗi input có version độc lập. Nếu không có snapshot thực tế từ engine, trường `dataset_version` nên vắng mặt hoặc mang trạng thái chưa xác minh; không tự điền giá trị “latest”.

### 2.1. Đặt quy ước xuyên công cụ

Trong hệ thống thực tế, Airflow có DAG/task run ID, dbt có invocation ID, Spark có application ID, còn lakehouse có commit/snapshot ID. Những ID này phục vụ mục đích khác nhau:

- Giữ **`run_id` do hệ thống quan sát quy định** làm khóa liên kết logic toàn pipeline.
- Ghi **`orchestrator_run_id`, `dbt_invocation_id`, `spark_app_id`** trong các trường riêng khi có.
- Nếu một pipeline được chia nhiều job độc lập, lưu quan hệ **parent/child run** hoặc liên kết tác vụ tường minh.
- Truyền `run_id` và `task_run_id` vào từng tầng bằng cấu hình/context được kiểm soát; không tạo lại ID chỉ vì chuyển từ scheduler sang Spark.
- Dùng `dataset_id` có namespace, môi trường và tên chuẩn tắc; tránh trùng một tên như `orders` giữa prod/dev hoặc hai domain.
- Với streaming liên tục, thêm `stream_query_id`, `micro_batch_id`, checkpoint/offset hoặc window khi phù hợp; không giả định mọi stream đều kết thúc sau một run ngắn.

Một định danh có thể hiển thị trong log nhưng **không nhất thiết được đưa vào nhãn metric**: `run_id` và `task_run_id` có cardinality rất cao, khiến số series trong hệ metrics tăng nhanh. Chúng phù hợp làm trường tìm kiếm log/trace; metric tổng hợp thường chỉ cần nhãn `pipeline_id`, `task_id`, `environment` và loại kết quả.

## 3. Định nghĩa schema log tối thiểu và mở rộng

Không nên để mỗi team tùy ý đặt `jobRunId`, `run-id`, `execution` cho cùng một khái niệm. Hãy lập **schema contract cho log** và quản lý phiên bản của nó.

### 3.1. Các trường nền bắt buộc

| Trường | Kiểu gợi ý | Yêu cầu |
| --- | --- | --- |
| `schema_version` | string | Phiên bản định dạng và ý nghĩa trường, ví dụ `1.0` |
| `event_time_utc` | timestamp ISO 8601 UTC | Thời điểm sự kiện xảy ra, có múi giờ; không dùng giờ địa phương thiếu offset |
| `level` | enum/string | `DEBUG`, `INFO`, `WARN`, `ERROR` theo quy ước |
| `event_type` | enum/string | Mã sự kiện ổn định, dễ xử lý máy |
| `event_id` | string | Dùng nhận diện sự kiện và hỗ trợ deduplicate khi collector nhận lặp |
| `service`, `environment` | string | Nguồn log và môi trường; phải có giá trị |
| `pipeline_id`, `run_id` | string | Liên kết run pipeline; với sự kiện tiền chạy, nêu rõ trường hợp không có run |
| `task_id`, `task_run_id` | string | Bắt buộc với sự kiện thuộc task; có thể không có ở sự kiện toàn pipeline |
| `attempt` | integer | Bắt buộc với event thực thi một attempt cụ thể |

Log chỉ báo cấu hình pipeline trước lúc tạo run có thể chưa có `run_id`, nhưng đó là **ngoại lệ được khai báo trong schema**, không nên tự phát event `TASK_FAILED` không có khóa liên kết.

### 3.2. Trường theo ngữ cảnh

| Nhóm | Trường tùy chọn | Thời điểm phù hợp |
| --- | --- | --- |
| Dataset | `dataset_id`, `dataset_role`, `dataset_partition`, `dataset_version` | Đọc, ghi, kiểm tra hoặc publish dataset |
| Thực thi | `duration_ms`, `rows_read`, `rows_written`, `bytes_processed` | Kết thúc thao tác với số đo được quan sát |
| Trạng thái | `status`, `error_code`, `retryable` | Kết thúc, thất bại và retry |
| Quan sát phân tán | `trace_id`, `span_id`, `parent_span_id` | Khi đã instrument tracing |
| Nguồn công cụ | `orchestrator_run_id`, `dbt_invocation_id`, `spark_app_id` | Liên kết tới log/tool gốc |
| Dữ liệu nghiệp vụ | `business_date`, `watermark_utc`, `source_offset_start/end` | Batch theo kỳ hoặc streaming |
| Quản trị | `data_contract_version`, `code_revision`, `quality_check_id` | Cần đối chiếu logic và chất lượng |

Các trường mở rộng không phải lúc nào cũng có: ví dụ Spark task bắt đầu trước khi đọc dataset chưa có snapshot đầu vào để ghi; event `DATASET_READ` mới cần mang thông tin đã quan sát được.

### 3.3. Quy tắc định dạng và kiểu dữ liệu

- **Máy có thể truy vấn được:** số dòng và thời lượng là số nguyên, không là chuỗi `"1,500 rows"` hoặc `"3 seconds"`.
- **Đơn vị nằm trong tên trường:** dùng `duration_ms`, `bytes_processed`; không ghi `duration=3` rồi để mỗi dịch vụ hiểu một đơn vị.
- **Thời điểm UTC:** ví dụ `2026-12-16T01:05:20.000Z`; nếu cần mốc nghiệp vụ theo múi giờ khác, ghi trường riêng như `business_date` và `business_timezone`.
- **Tên trường nhất quán:** khuyến nghị `snake_case`; enum có danh sách giá trị được version hóa.
- **ID không chứa dữ liệu nhạy cảm:** không biến `email` hoặc số điện thoại thành `run_id`, `dataset_partition`, `trace_id`.
- **Không dùng message làm nguồn sự thật:** trường `event_type` và các trường số/ID phải đủ cho truy vấn; `message` nếu có chỉ dành cho người đọc và được kiểm soát.
- **Không dùng `NULL` giả làm version:** thiếu thông tin phải thể hiện đúng “chưa biết” hoặc dùng một trường trạng thái rõ nghĩa.

## 4. Thiết kế taxonomy sự kiện theo vòng đời pipeline

Một nhóm event type rõ ràng giúp tách hành vi và trạng thái:

| `event_type` | Khi nào phát? | Trường cần bổ sung |
| --- | --- | --- |
| `RUN_STARTED` | Pipeline bắt đầu thực thi | `run_id`, tham số nghiệp vụ được phép log, revision |
| `TASK_STARTED` | Một attempt của task bắt đầu | `task_id`, `task_run_id`, `attempt` |
| `DATASET_READ` | Đã xác định hoặc hoàn thành thao tác đọc nguồn theo quy ước | `dataset_id`, `dataset_role=INPUT`, partition/version đã quan sát |
| `DATASET_WRITTEN` | Đầu ra đã được ghi theo ý nghĩa được công bố, nên có commit thành công | `dataset_id`, `dataset_role=OUTPUT`, partition, commit/snapshot |
| `QUALITY_CHECK_COMPLETED` | Một kiểm tra chất lượng kết thúc | `quality_check_id`, `status`, số vi phạm tổng hợp |
| `TASK_SUCCEEDED` | Attempt kết thúc thành công | `duration_ms` và số lượng liên quan nếu có |
| `TASK_FAILED` | Attempt thất bại | `error_code`, `retryable`, context đã làm sạch |
| `TASK_SKIPPED` | Task được bỏ qua theo quyết định scheduler | Lý do dạng mã đã định nghĩa |
| `PUBLISH_COMPLETED` | Bản dữ liệu được công bố/hiển thị cho consumer theo cơ chế publish | dataset/version/commit và quality gate đã đạt |
| `RUN_COMPLETED` | Pipeline có kết quả tổng kết | `status`, `duration_ms`, tham chiếu các đầu ra |

### 4.1. Ví dụ luồng sự kiện cùng một run

Giả sử pipeline chạy để tạo doanh thu ngày nghiệp vụ `2026-12-15`. Hệ thống phát các sự kiện sau, đã giản lược trường chung để dễ đọc:

~~~text
01:00:00  RUN_STARTED              run-20261216-0100
01:00:02  TASK_STARTED             spark_aggregate_orders / attempt=1
01:00:10  DATASET_READ             raw.orders / snapshot=orders-v129
01:01:05  DATASET_WRITTEN          silver.orders_daily / commit=silver-v55
01:01:06  TASK_SUCCEEDED           spark_aggregate_orders / attempt=1
01:01:08  TASK_STARTED             dbt_build_revenue / attempt=1
01:02:30  DATASET_WRITTEN          mart.daily_revenue / commit=mart-v89
01:02:34  TASK_SUCCEEDED           dbt_build_revenue / attempt=1
01:02:35  QUALITY_CHECK_COMPLETED  mart.daily_revenue / status=PASS
01:02:39  PUBLISH_COMPLETED        mart.daily_revenue / commit=mart-v89
01:02:40  RUN_COMPLETED            status=SUCCEEDED
~~~

Mốc giờ chỉ mang tính minh họa và **không phải bản ghi log đã chuẩn hóa đầy đủ**. Mỗi dòng thực tế phải có schema, timestamp UTC, ID, event code và những trường theo ngữ cảnh tương ứng. `TASK_SUCCEEDED` của dbt không đủ để nói `mart.daily_revenue` đã publish: event `PUBLISH_COMPLETED` chỉ phát khi chất lượng và điều kiện xuất bản đã thỏa.

### 4.2. Ví dụ một event ghi đầu ra

~~~json
{
  "schema_version": "1.0",
  "event_time_utc": "2026-12-16T01:02:30.000Z",
  "level": "INFO",
  "event_type": "DATASET_WRITTEN",
  "event_id": "evt-0085",
  "service": "data_engineering",
  "environment": "prod",
  "pipeline_id": "sales_daily_revenue",
  "run_id": "run-20261216-0100",
  "task_id": "dbt_build_revenue",
  "task_run_id": "task-dbt-a1",
  "attempt": 1,
  "dataset_id": "catalog://prod/sales/mart/daily_revenue",
  "dataset_role": "OUTPUT",
  "dataset_partition": "business_date=2026-12-15",
  "dataset_version": "mart-v89",
  "rows_written": 24,
  "duration_ms": 82000,
  "code_revision": "git:31ad26b",
  "dbt_invocation_id": "invocation-demo-003"
}
~~~

`rows_written=24` là số hàng đầu ra được quan sát trong ví dụ; nếu engine chỉ trả số hàng **dự kiến** mà chưa xác nhận commit, không gắn nhãn như đã ghi thành công. Khi một câu lệnh ghi file staging thành công nhưng transaction publish thất bại, cần dùng event biểu diễn **staging completed** riêng, tránh phát `DATASET_WRITTEN` với ngữ nghĩa “đã commit” nếu chưa có commit.

## 5. Triển khai log JSON trong ứng dụng Python

Python có thể ghi log thành JSON Lines: **một JSON object trên mỗi dòng**, để collector dễ đọc, lọc và đưa vào hệ thống phân tích. Ví dụ dưới dùng chuẩn thư viện Python và **chỉ nhận những trường nằm trong danh sách cho phép**.

~~~python
import json
import logging
import re
from datetime import datetime, timezone

ALLOWED_EVENTS = {
    "TASK_STARTED",
    "DATASET_READ",
    "DATASET_WRITTEN",
    "TASK_SUCCEEDED",
    "TASK_FAILED",
}

TEXT_FIELDS = {
    "pipeline_id",
    "run_id",
    "task_id",
    "task_run_id",
    "dataset_id",
    "dataset_partition",
    "dataset_version",
    "error_code",
}
INTEGER_FIELDS = {"attempt", "rows_read", "rows_written", "duration_ms"}
SAFE_ID = re.compile(r"^[A-Za-z0-9_./:=\\-]{1,180}$")


class JsonEventFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        # Không đưa record.getMessage(), record.args hay exc_info
        # trực tiếp vào JSON vì chúng có thể chứa payload/secret.
        event_type = record.msg
        if event_type not in ALLOWED_EVENTS:
            event_type = "UNAPPROVED_LOG_EVENT"

        incoming = getattr(record, "structured_fields", {})
        if not isinstance(incoming, dict):
            incoming = {}

        safe = {}
        for key in TEXT_FIELDS:
            value = incoming.get(key)
            if isinstance(value, str) and SAFE_ID.fullmatch(value):
                safe[key] = value

        for key in INTEGER_FIELDS:
            value = incoming.get(key)
            if type(value) is int and value >= 0:
                safe[key] = value

        payload = {
            "schema_version": "1.0",
            "event_time_utc": datetime.fromtimestamp(
                record.created, timezone.utc
            ).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "level": record.levelname,
            "event_type": event_type,
            "service": "data_engineering",
            "environment": "prod",
            **safe,
        }
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


handler = logging.StreamHandler()
handler.setFormatter(JsonEventFormatter())

logger = logging.getLogger("data_engineering.example")
logger.setLevel(logging.INFO)
logger.addHandler(handler)
logger.propagate = False  # Tránh chuyển tiếp sang handler khác trong ví dụ.

logger.info(
    "TASK_SUCCEEDED",
    extra={
        "structured_fields": {
            "pipeline_id": "sales_daily_revenue",
            "run_id": "run-20261216-0100",
            "task_id": "spark_aggregate_orders",
            "task_run_id": "task-run-a1",
            "attempt": 1,
            "rows_read": 1500,
            "duration_ms": 65000,
        }
    },
)
~~~

**Giới hạn quan trọng của ví dụ:**

- Đây là ví dụ thiết kế định dạng, **chưa phải thư viện logging production**. Nó không sinh `event_id`, không kiểm tra tính hợp lệ của toàn bộ schema, không truyền context giữa thread/process và chỉ chấp nhận một tập event/field nhỏ. Muốn vận hành thật phải thêm các phần này.
- Quy tắc ký tự `SAFE_ID` giúp hạn chế giá trị tự do trong log, nhưng **không xác nhận nội dung có phải dữ liệu cá nhân hoặc bí mật hay không**. ID do hệ thống sinh và được phân loại vẫn an toàn hơn giá trị đến từ người dùng.
- Không được gán exception thô vào trường `error_code`. Dùng mã lỗi hữu hạn như `SOURCE_TIMEOUT` hoặc `SCHEMA_MISMATCH`; stack trace chuyên sâu cần kênh được kiểm soát và rà soát trước khi xuất.
- Không cấu hình cùng handler lặp nhiều lần nếu chương trình được khởi tạo lại; trong ứng dụng thật nên quản lý cấu hình logging tại điểm bootstrap.
- Dù code tránh phát payload trong formatter này, thư viện/framework khác vẫn có thể ghi vào root logger, stdout, Spark executor log hoặc query history. Cần kiểm tra **luồng log đầu-cuối**.

### 5.1. Truyền context qua các bước

Nếu mỗi hàm phải tự nhập `run_id` hoặc `task_id` thủ công, rất dễ thiếu hoặc sai. Trên một worker Python, có thể dùng logger adapter/context của framework để gắn các khóa ổn định. Với Spark phân tán, phải **truyền context qua cấu hình/job arguments hoặc cơ chế tracing hỗ trợ** tới executor; đừng trông đợi một biến global ở driver tự có trên mọi process.

Một workflow thường truyền:

~~~text
orchestrator:
  pipeline_id = sales_daily_revenue
  run_id = run-20261216-0100
  task_id = spark_aggregate_orders
  attempt = 1

spark application:
  pipeline_id, run_id, task_id, task_run_id, attempt
  spark_app_id được lấy từ runtime

dbt invocation:
  pipeline_id, run_id, task_id, task_run_id, attempt
  dbt_invocation_id từ artifact/runtime
~~~

Thông tin này phải được liên kết có kiểm chứng: nếu một job Spark được retry, `run_id` có thể giữ nguyên nhưng `task_run_id` hoặc `attempt` thay đổi. Nếu chạy backfill cho ngày cũ, `business_date` không được dùng thay `run_id`.

## 6. Nối log với metrics, traces và lineage

Structured log là **một nguồn quan sát**, không thay thế tất cả các cơ chế khác.

| Nguồn quan sát | Trả lời tốt câu hỏi | Khóa nối nên có |
| --- | --- | --- |
| **Logs** | Sự kiện cụ thể xảy ra khi nào, tại bước nào và mã lỗi gì? | `run_id`, `task_id`, `task_run_id`, `event_id` |
| **Metrics** | Tỷ lệ lỗi, thời lượng, số bản ghi, backlog hoặc độ mới biến động ra sao? | Nhãn tổng hợp như `pipeline_id`, `task_id`, `environment` |
| **Traces** | Thời gian đi qua dịch vụ, kết nối, bước đọc/ghi phân tán như thế nào? | `trace_id`, `span_id`; liên kết với `run_id` nếu có |
| **Data lineage** | Dataset nào sinh ra dataset nào, từ job/run và snapshot nào? | `dataset_id`, `dataset_version`, `run_id` |
| **Data quality report** | Dữ liệu đạt các quy tắc kiểm tra hay không? | `run_id`, `dataset_id`, `dataset_version`, `quality_check_id` |
| **Orchestration metadata** | DAG/task nào được lên lịch, retry, bỏ qua hoặc kết thúc? | `orchestrator_run_id`, `task_id`, `attempt` |

Ví dụ, khi nhận cảnh báo `pipeline_task_failures_total{pipeline_id="sales_daily_revenue"}` tăng, người trực vận hành mở log theo `pipeline_id` và khoảng thời gian, tìm `run_id` lỗi, sau đó tra run lineage để biết dataset/partition bị ảnh hưởng.

### 6.1. Đặt ID đúng nơi

Một lỗi kiến trúc phổ biến là đưa `run_id` hoặc `order_id` vào label Prometheus hoặc nhãn cardinality cao tương đương. Mỗi giá trị mới tạo thêm chuỗi thời gian, tăng chi phí và gây khó vận hành hệ metrics. Thực hành thường phù hợp:

- **Metric:** `pipeline_id`, `task_id`, `environment`, `status`, `error_category` hữu hạn.
- **Log:** `run_id`, `task_run_id`, `dataset_id`, `dataset_version` dùng cho tìm kiếm chi tiết.
- **Trace:** `trace_id`, `span_id` để liên kết lời gọi; có thể gắn `run_id` làm thuộc tính đã được kiểm soát.
- **Catalog/lineage:** định danh dataset, job, run, input/output và snapshot theo khả năng instrument.

### 6.2. Log không mặc nhiên tạo data lineage

Một log `DATASET_READ` có thể cung cấp bằng chứng một lần chạy đã đọc dataset, nhưng nó **không tự suy ra đầy đủ lineage cấp cột**, biểu thức SQL hay tính đúng của đầu ra. Với hệ thống dùng OpenLineage hoặc nguồn tương đương, nên liên kết event chuẩn của job/run/dataset với ID trong log; metadata nào công cụ không hỗ trợ thì ghi độ phủ, không giả vờ đã có.

Một event `DATASET_WRITTEN` cũng không chứng minh consumer đã thấy bảng mới nếu bước publish còn cache, cần refresh hoặc chưa commit view. Giữ event về việc **đọc/ghi**, **kiểm tra chất lượng** và **công bố** với ngữ nghĩa khác nhau.

## 7. Truy vấn log để tìm và giải quyết sự cố

Giả sử collector chuẩn hóa các bản ghi thành bảng `observability.pipeline_events` có cột typed tương ứng schema ở trên. Đây là **bảng giả định để minh họa truy vấn**, không phải bảng mặc định của Spark, dbt hay một nhà cung cấp log cụ thể.

### 7.1. Xem mọi event của một run

~~~sql
SELECT
    event_time_utc,
    event_type,
    task_id,
    attempt,
    dataset_id,
    dataset_version,
    error_code
FROM observability.pipeline_events
WHERE environment = 'prod'
  AND pipeline_id = 'sales_daily_revenue'
  AND run_id = 'run-20261216-0100'
ORDER BY event_time_utc, attempt, event_id;
~~~

Truy vấn giúp dựng timeline có liên kết. Tuy nhiên, **thứ tự timestamp giữa các máy khác nhau có thể lệch do clock skew hoặc ingest trễ**. Nếu cần chứng minh thứ tự nhân quả của các thao tác, dùng thêm sequence number, parent span hoặc quan hệ task và commit; không suy luận tuyệt đối chỉ từ dấu thời gian.

### 7.2. Tìm kết quả cuối cùng của task có retry

Giả sử task lần 1 phát `TASK_FAILED`, lần 2 `TASK_SUCCEEDED`. Nếu chỉ đếm số event thất bại, dễ kết luận nhầm run cuối cùng thất bại. Khi muốn xem **kết quả terminal của attempt mới nhất**:

~~~sql
WITH terminal_events AS (
    SELECT
        run_id,
        task_id,
        task_run_id,
        attempt,
        event_type,
        event_time_utc,
        event_id,
        ROW_NUMBER() OVER (
            PARTITION BY run_id, task_id
            ORDER BY attempt DESC, event_time_utc DESC, event_id DESC
        ) AS rn
    FROM observability.pipeline_events
    WHERE pipeline_id = 'sales_daily_revenue'
      AND event_type IN (
          'TASK_SUCCEEDED', 'TASK_FAILED', 'TASK_SKIPPED'
      )
      AND event_time_utc >= TIMESTAMP '2026-12-01 00:00:00'
      AND event_time_utc < TIMESTAMP '2027-01-01 00:00:00'
)
SELECT
    run_id,
    task_id,
    task_run_id,
    attempt,
    event_type AS latest_terminal_event,
    event_time_utc
FROM terminal_events
WHERE rn = 1;
~~~

Cách này **giả định** attempt tăng dần và event terminal được phát đúng với mọi attempt. Nếu collector làm rơi event, pipeline có trạng thái `RUNNING`/`RETRYING` hoặc scheduler điều chỉnh số attempt, phải đối chiếu metadata điều phối để có trạng thái cuối đáng tin. Dải thời gian trong ví dụ lọc theo **event time**, nên có thể không chứa attempt nằm ở tháng khác của một run dài.

### 7.3. Tìm những run đã ghi một dataset/partition

~~~sql
SELECT
    event_time_utc,
    pipeline_id,
    run_id,
    task_id,
    dataset_partition,
    dataset_version,
    rows_written
FROM observability.pipeline_events
WHERE environment = 'prod'
  AND dataset_id = 'catalog://prod/sales/mart/daily_revenue'
  AND dataset_partition = 'business_date=2026-12-15'
  AND event_type = 'DATASET_WRITTEN'
ORDER BY event_time_utc DESC;
~~~

Một partition có thể được ghi qua nhiều lần retry, backfill hoặc sửa dữ liệu; cần đối chiếu với **commit hiện đang phục vụ consumer**, cùng các event publish, khi muốn tìm nguồn gốc bản đang hiển thị. Log cũng có thể mất dữ liệu hoặc nhận lặp; không dùng riêng sự tồn tại một event như bằng chứng duy nhất của trạng thái storage.

### 7.4. Tính tỷ lệ lỗi task đúng mẫu số

Khi tính tỷ lệ lỗi, quy ước rõ mẫu số là **attempt**, **task execution cuối cùng**, hay **pipeline run**. Ví dụ:

- 10 pipeline run, một run có task lỗi lần đầu nhưng retry thành công.
- Nếu đếm attempts thất bại, kết quả có ít nhất một lần lỗi.
- Nếu đếm pipeline run thất bại cuối cùng, có thể là **0/10** nếu tất cả kết thúc thành công.
- Nếu đếm số run đã trải qua retry, kết quả là **1/10** trong ví dụ này.

Cả ba là các chỉ số khác nhau, phục vụ những câu hỏi khác nhau. Cần định nghĩa trước khi xây dashboard và alert để tránh “sửa” số liệu bằng cách chỉ chọn lần retry cuối.

## 8. Thiết kế thu thập, lưu trữ và chất lượng log

Một pipeline quan sát thường có cấu trúc:

~~~mermaid
flowchart LR
    ORCH["Scheduler / orchestration"] --> COL["Agent / collector"]
    SP["Spark driver & executors"] --> COL
    DBT["dbt / warehouse adapter"] --> COL
    DQ["Data-quality checks"] --> COL
    COL --> VAL["Validate schema + redact"]
    VAL --> SINK["Central log store"]
    SINK --> Q["Search / dashboard / alert"]
    VAL -. "lỗi cấu trúc" .-> DL["Dead-letter metadata<br/>có quyền truy cập hạn chế"]
~~~

### 8.1. Những thuộc tính vận hành cần xác định

| Thuộc tính | Câu hỏi kiểm soát | Biện pháp |
| --- | --- | --- |
| **Độ phủ** | Tỷ lệ run/task có event bắt đầu/kết thúc? | Theo dõi coverage theo pipeline/task, cảnh báo missing terminal event |
| **Độ trễ** | Event đến trung tâm sau bao lâu? | Đo `ingested_at_utc - event_time_utc` và backlog collector |
| **Độ tin cậy** | Collector thất bại thì log có mất? | Buffer/retry/backpressure theo thiết kế; theo dõi tỷ lệ drop |
| **Nhận lặp** | Retry collector có tạo event trùng? | `event_id` và cơ chế deduplicate có giới hạn |
| **Thứ tự** | Event từ nhiều task có đến không theo thứ tự? | Sử dụng run/attempt/sequence/trace context |
| **Schema drift** | Một team đổi tên `run_id` hoặc kiểu `attempt`? | Version hóa schema, validation và contract tests |
| **Chi phí** | Event theo từng dòng dữ liệu có làm log bùng nổ? | Log theo batch/task/partition, aggregate count, sampling có chủ đích |
| **Bảo mật** | Log có chứa PII/secret hoặc SQL literal nhạy cảm? | Allowlist field, redaction lớp bổ sung, ACL và retention |
| **Lưu giữ** | Log còn đủ lâu cho điều tra mà không tồn tại vô hạn? | Chính sách retention theo mức quan trọng và yêu cầu liên quan |

Các sự kiện **bắt đầu/kết thúc run, kết quả task, quality gate, publish** thường có giá trị cao và nên được bảo toàn với mức tin cậy phù hợp. Những log `DEBUG` lặp dày có thể được giới hạn hoặc lấy mẫu. Nếu lấy mẫu các sự kiện terminal quan trọng, đội vận hành có nguy cơ kết luận sai rằng một run đã không kết thúc.

### 8.2. Cách diễn giải event thiếu

Nếu nhìn thấy `TASK_STARTED` mà không có `TASK_SUCCEEDED`/`TASK_FAILED`, có nhiều khả năng:

- Task còn đang chạy.
- Process bị kill trước khi phát event.
- Collector mất log hoặc đến trễ.
- Task bị ngắt nhưng scheduler không phát sự kiện terminal theo quy ước.
- Run hoặc attempt ID bị truyền sai nên event kết thúc nằm ở khóa khác.

Do đó trạng thái **`UNKNOWN` hoặc `STALE`** có ý nghĩa. Không tự suy ra `FAILED` chỉ từ việc thiếu event; cần đối chiếu với scheduler, heartbeat và thời hạn timeout. Cũng không tự khẳng định `SUCCEEDED` chỉ vì event cuối là `DATASET_WRITTEN`.

### 8.3. Log bất biến về sự kiện, linh hoạt về schema

Một cách quản lý schema bền vững:

1. Ban hành contract `schema_version=1.0` và bộ event code được phép.
2. Kiểm tra producer qua contract tests ở CI, tránh sự kiện thiếu `run_id` hoặc sai kiểu `attempt`.
3. Bổ sung trường mới theo hướng tương thích khi có thể; consumer không được vỡ nếu trường tùy chọn xuất hiện.
4. Nếu đổi ngữ nghĩa trường hoặc cấu trúc bắt buộc, tăng phiên bản tương ứng và có giai đoạn chuyển tiếp.
5. Lưu parser/normalizer của collector theo version để xử lý log cũ một cách có giải thích.

**Không chỉnh sửa quá khứ bằng cách viết lại log gốc để “trông đồng nhất”.** Nếu có parser mới, nên ghi nhận bản normalized tương ứng và bảo toàn khả năng kiểm chứng nguồn sự kiện theo chính sách lưu giữ.

## 9. Bảo mật log và giới hạn chi phí trong Data Engineering

Log phục vụ vận hành nên **không trở thành đường sao chép dữ liệu cá nhân**.

### 9.1. Không đưa payload vào sự kiện observability

Không ghi:

~~~python
# KHÔNG DÙNG với dữ liệu production nhạy cảm:
logger.info("task completed, sample=%s", df.limit(5).collect())
logger.error("bad row: %r", raw_customer_record)
logger.exception("request failed with customer payload")
~~~

Những dòng trên có thể làm lộ email, địa chỉ, token, số tài khoản hoặc nội dung truy vấn, kể cả khi bảng đích đã được phân quyền.

Thay bằng:

~~~text
event_type=TASK_FAILED
run_id=run-20261216-0100
task_id=spark_aggregate_orders
attempt=1
error_code=INPUT_SCHEMA_MISMATCH
dataset_id=catalog://prod/sales/raw/orders
affected_row_count=25
~~~

Các trường ví dụ là **metadata đã kiểm soát**. Nếu cần giữ các bản ghi lỗi để phân tích, lưu vào kho cách ly có ACL, encryption và retention phù hợp, rồi ghi **tham chiếu được cấp quyền** thay vì in dữ liệu vào log trung tâm. Cần kiểm tra cả stack trace, SQL/query history, Spark UI/event log, scheduler XCom và notebook output, vì chúng có thể ghi dữ liệu ngoài cơ chế logging chính.

### 9.2. Kiểm soát cardinality và khối lượng log

- Không log một JSON cho **mỗi bản ghi đơn hàng** khi mục tiêu là đánh giá tiến độ batch; dùng `row_count`/`error_count` và tham chiếu partition.
- Không biến `order_id`/`email` thành metric label hoặc log field mặc định.
- Giới hạn trường `message` nếu có, tránh giá trị tự do dài và payload.
- Phân tầng log level: `INFO` cho milestone/task state, `WARN/ERROR` cho mã lỗi có hành động, `DEBUG` tạm thời và có quyền giới hạn.
- Xem chi phí lưu trữ/tìm kiếm, retention, sampling và số lượng sự kiện trên mỗi run, nhưng tránh bỏ các event thiết yếu để tái dựng timeline sự cố.

### 9.3. Những lựa chọn vận hành cần ghi thành quyết định

Đội vận hành nên thống nhất bằng tài liệu ngắn: owner schema log, danh sách trường được phép, cách phát ID, nơi lưu, ai được truy cập, retention, yêu cầu độ trễ, event phải giữ, quy tắc fallback khi collector lỗi và chính sách xử lý sự cố dữ liệu lộ qua log.

Khi log dùng làm bằng chứng kiểm toán hoặc hỗ trợ lineage, cần kiểm tra mức độ toàn vẹn và khả năng đối chiếu với **job metadata** và **dataset commit**. Một dòng log tự phát từ ứng dụng không tự chứng minh dữ liệu thật đã được commit thành công hay đúng về mặt nghiệp vụ.

## 10. Bài tập thực hành

### Đề bài

Pipeline giả định `sales_daily_revenue` tạo dataset `catalog://prod/sales/mart/daily_revenue` cho ngày nghiệp vụ `2026-12-15`. Từ scheduler và Spark, nhóm vận hành thu được các thông tin:

| Thời gian UTC | Task | Attempt | Sự kiện | Chi tiết |
| --- | --- | ---: | --- | --- |
| 01:00:00 | Toàn pipeline | – | `RUN_STARTED` | `run_id=run-20261216-0100` |
| 01:00:02 | `spark_aggregate_orders` | 1 | `TASK_STARTED` | `task_run_id=task-a1` |
| 01:00:10 | `spark_aggregate_orders` | 1 | `DATASET_READ` | `raw.orders`, `orders-v129` |
| 01:00:20 | `spark_aggregate_orders` | 1 | `TASK_FAILED` | `error_code=STORAGE_TIMEOUT` |
| 01:00:25 | `spark_aggregate_orders` | 2 | `TASK_STARTED` | `task_run_id=task-a2` |
| 01:01:15 | `spark_aggregate_orders` | 2 | `TASK_SUCCEEDED` | Đã ghi `silver-v55` |
| 01:02:30 | `dbt_build_revenue` | 1 | `DATASET_WRITTEN` | `mart-v89`, 24 dòng |
| 01:02:35 | `dq_daily_revenue` | 1 | `QUALITY_CHECK_COMPLETED` | `PASS` |
| 01:02:39 | Toàn pipeline | – | `PUBLISH_COMPLETED` | `mart-v89` |
| 01:02:40 | Toàn pipeline | – | `RUN_COMPLETED` | `SUCCEEDED` |

Các sự kiện trên **chưa đầy đủ schema JSON**; dùng chúng làm dữ kiện để thiết kế.

**Yêu cầu:**

1. Đề xuất trường bắt buộc cho `TASK_FAILED` ở attempt 1 và `DATASET_WRITTEN` ở attempt dbt, bao gồm khóa nối, trạng thái và dataset/version khi phù hợp.
2. Một dashboard chỉ có nhóm theo `task_id` sẽ gặp vấn đề gì khi cùng task được retry? Cần thêm trường nào?
3. Nếu `TASK_FAILED` attempt 1 tồn tại nhưng attempt 2 thành công, **trạng thái cuối** của task là gì? Đếm ra sao trong metric số lần retry và số run thất bại?
4. Nếu thiếu event `PUBLISH_COMPLETED`, có thể dựa vào `DATASET_WRITTEN` để khẳng định dữ liệu đã được công bố không?
5. Viết một truy vấn lọc tất cả sự kiện theo `run_id`, sắp xếp cho dễ điều tra.
6. Nêu hai rủi ro khi đưa `run_id` thành metric label và hai biện pháp bảo vệ log khỏi dữ liệu nhạy cảm.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. `TASK_FAILED` cần `event_time_utc`, `event_type`, `event_id`, `pipeline_id`, `run_id`, `task_id`, `task_run_id=task-a1`, `attempt=1`, `level=ERROR`, `error_code=STORAGE_TIMEOUT` cùng schema/service/environment. `DATASET_WRITTEN` cần các khóa cùng `dataset_id`, `dataset_role=OUTPUT`, `dataset_partition`, `dataset_version=mart-v89`, `rows_written=24`; chỉ phát với ngữ nghĩa ghi/commit đã được xác nhận.
2. `task_id` lặp giữa attempt và run. Cần `run_id`, `task_run_id` và `attempt`; giữ `pipeline_id` và `environment` khi tra cứu.
3. Nếu attempt 2 kết thúc thành công và không còn bước thất bại, trạng thái task cuối là **`SUCCEEDED`**. Có **một retry/attempt thất bại ban đầu** nhưng không mặc nhiên có một **run cuối cùng thất bại**.
4. **Không.** `PUBLISH_COMPLETED` còn phụ thuộc gate chất lượng và thao tác làm dữ liệu sẵn sàng cho consumer; cần đối chiếu metadata commit/publish.
5. Lọc `WHERE run_id = 'run-20261216-0100'`, thêm `environment` và `pipeline_id` nếu cần, sắp xếp theo `event_time_utc`, `attempt` và `event_id`; lưu ý event đến trễ/clock skew.
6. Nhãn metric quá phân mảnh làm tăng cardinality và chi phí; trong log có nguy cơ lộ ID nếu chứa dữ liệu cá nhân. Dùng allowlist trường, mã lỗi cố định, không ghi payload, ACL, encryption/retention và kiểm tra các sink/phát sinh log bên thứ ba.

</details>

## 11. Checklist cho log pipeline có cấu trúc

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Mọi thành phần có cùng định nghĩa `pipeline_id`, `run_id` và `task_id`? | Quy ước ID xuyên scheduler, Spark, dbt |
| Retry có phân biệt `task_run_id` và `attempt`? | Sự kiện của các attempt không bị gộp |
| Dataset ID chuẩn hóa, có namespace và môi trường? | Catalog mapping nhất quán |
| Event liên quan dữ liệu có partition/snapshot/commit khi thực sự quan sát được? | Log và job/commit metadata đối chiếu được |
| Có schema version, UTC timestamp, event code và số liệu đúng kiểu? | Contract và sample JSON Lines |
| Các event started/terminal/publish có ngữ nghĩa rõ ràng? | Event taxonomy và test instrumentation |
| Có truy được một run và một dataset qua nhiều công cụ? | Query/dashboard theo `run_id` và `dataset_id` |
| Có phân biệt task success, quality pass và publish success? | Các event/gate riêng biệt |
| Có giám sát coverage, ingestion delay và collector drop? | Metric hệ thu thập log |
| Đã kiểm tra cardinality metric và volume log? | Quy tắc nhãn và log level |
| Không ghi raw payload, token, email, SQL literal nhạy cảm? | Allowlist/redaction, log review, access policy |
| Có retention, phân quyền và xử lý log trùng/đến muộn? | Cấu hình storage/collector và runbook |
| Có truy vấn thử cho retry, missing terminal event và sự cố publish? | Ca thử và kết quả đối chiếu |

**Ghi nhớ:** Log có cấu trúc hiệu quả phải trả lời được **“sự kiện gì, ở task nào, trong run nào, trên dataset và phiên bản nào?”**. Hãy đặt `run_id` làm khóa liên kết xuyên pipeline, `task_run_id`/`attempt` để tách retry, `dataset_id`/`dataset_version` để xác định dữ liệu, và `event_type` với ngữ nghĩa rõ ràng để phân biệt xử lý, kiểm tra và công bố. Kết hợp log với metrics, trace, lineage và data-quality sẽ giúp tìm lỗi nhanh hơn mà vẫn giữ an toàn dữ liệu.

