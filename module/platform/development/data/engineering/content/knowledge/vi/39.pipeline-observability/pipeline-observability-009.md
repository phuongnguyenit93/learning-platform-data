# Tích hợp metric, log và thông tin thực thi của các công cụ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **metric**, **log**, **trace**, **metadata thực thi** và **lineage** trong việc quan sát một pipeline dữ liệu.
2. Thiết kế tập trường chung để liên kết các lần chạy của công cụ điều phối, dbt, Spark, Kafka và các hệ thống phục vụ dữ liệu.
3. Thu thập và chuẩn hóa tín hiệu từ nhiều công cụ để trả lời được câu hỏi: **lần chạy nào, bước nào, dữ liệu nào và consumer nào bị ảnh hưởng**.
4. Lựa chọn cách ghi metric và nhãn (label), log có cấu trúc, sự kiện vòng đời và thông tin đầu vào/đầu ra mà không làm tăng chi phí hoặc rò rỉ dữ liệu nhạy cảm.
5. Xây dựng dashboard, truy vấn chẩn đoán, cảnh báo và quy trình điều tra có thể chuyển từ dấu hiệu bất thường đến nguyên nhân và tác động.
6. Kiểm tra chất lượng của chính hệ thống quan sát để tránh nhầm **không có tín hiệu** với **hệ thống vẫn hoạt động bình thường**.

## 1. Vì sao phải tích hợp tín hiệu giữa nhiều công cụ?

Một hệ thống Data Engineering có thể sử dụng Airflow hoặc Dagster để điều phối, Kafka để truyền sự kiện, Spark để xử lý, dbt để biến đổi trong kho dữ liệu và một dashboard để tiêu thụ bảng Gold. Mỗi công cụ có cách định nghĩa job, run, trạng thái, thời gian và định dạng log khác nhau.

Nếu chỉ mở từng giao diện riêng lẻ, người vận hành dễ gặp tình huống:

- DAG báo **SUCCESS** nhưng một model dbt tạo số liệu sai.
- Spark xử lý xong micro-batch nhưng Kafka backlog vẫn tăng.
- Bảng Gold vừa được ghi nhưng dashboard không đọc được do quyền hoặc cache.
- Log cho biết task lỗi mà không chỉ ra **ngày dữ liệu**, **snapshot nguồn** hoặc **các báo cáo downstream** chịu ảnh hưởng.
- Metric biểu thị độ trễ tăng nhưng không biết chính xác lần chạy và câu SQL nào gây ra.

**Quan sát pipeline (pipeline observability)** là khả năng suy luận trạng thái và hành vi của luồng dữ liệu từ các bằng chứng được thu thập một cách nhất quán. **Tích hợp metric, log và thông tin thực thi** không có nghĩa đưa mọi dòng log vào một chỗ rồi tìm thủ công; mục tiêu là tạo một **mô hình liên kết** giữa tín hiệu vận hành, tác vụ, phiên bản dữ liệu và nhu cầu consumer.

Trong module **DATA_ENGINEERING**, quan sát là một lớp xuyên suốt thiết kế warehouse/lakehouse, thu thập batch/streaming, biến đổi bằng dbt/Spark, kiểm soát chất lượng, lineage và vận hành DataOps.

## 2. Năm loại bằng chứng bổ sung cho nhau

| Loại bằng chứng | Trả lời câu hỏi | Ví dụ | Giới hạn |
|---|---|---|---|
| **Metric** | Hệ thống tốt/xấu tới mức nào, thay đổi theo thời gian ra sao? | Số run lỗi/giờ, thời lượng task, backlog, độ trễ xuất bản | Dữ liệu đã tổng hợp; ít bối cảnh của một lỗi cụ thể |
| **Log** | Sự kiện cụ thể nào đã xảy ra và vì sao? | Lỗi schema, số bản ghi bị loại, câu kiểm thử thất bại | Khối lượng lớn, định dạng có thể không đồng nhất |
| **Trace / span** | Một yêu cầu hoặc luồng công việc đi qua những bước nào và tốn thời gian ở đâu? | Ingest → Spark → dbt → publish → consumer probe | Cần truyền correlation context đúng; không phải mọi công cụ tự nối trace |
| **Run/execution metadata** | Bản mã, tham số, dữ liệu đầu vào, bước chạy và kết quả thuộc lần thực thi nào? | run_id, attempt, git_sha, task state, input snapshot, output version | Chỉ đáng tin khi được ghi nhất quán, không phải chỉ lấy log success |
| **Data lineage** | Tập dữ liệu nào được tạo từ nguồn nào, consumer nào phụ thuộc output? | Kafka payment_events → Silver payments → Gold GMV → dashboard | Quan hệ phụ thuộc không tự chứng minh người dùng đã đọc dữ liệu |

Các tín hiệu bổ sung chứ không thay thế nhau:

- Metric **“thời lượng Spark tăng”** giúp phát hiện, trace chỉ ra bước chậm, log cho biết lý do, metadata liên kết lỗi với batch và lineage cho thấy các tài sản bị chậm.
- Log **“dbt test FAIL”** chỉ hữu ích hơn khi kèm tên test, model, phiên bản mã, ngày dữ liệu, run_id và tập dữ liệu đầu vào.
- Lineage cho biết dashboard **có thể** bị ảnh hưởng; log truy cập hoặc consumer probe mới xác nhận dashboard **thực sự** không đọc được hoặc đang thấy snapshot cũ.

### 2.1. Trạng thái công cụ không phải trạng thái nghiệp vụ

Một task có thể kết thúc với exit code bằng 0 và ghi thành công vào object storage nhưng output chưa qua quality gate. Ngược lại, một phiên bản bảng cũ vẫn truy vấn được khi lần chạy mới đã thất bại. Vì vậy nên mô hình hóa các mốc độc lập:

1. **Run state:** scheduled, running, succeeded, failed, cancelled, skipped.
2. **Data quality state:** chưa kiểm tra, PASS, FAIL, không đủ bằng chứng.
3. **Publication state:** chưa công bố, đã commit, đã trở thành phiên bản có thể truy cập.
4. **Consumer state:** truy vấn được, nhìn thấy đúng snapshot/kỳ dữ liệu, độ trễ có đáp ứng hợp đồng không.

Không rút gọn cả bốn thành một nhãn **SUCCESS**.

## 3. Ví dụ xuyên suốt: pipeline GMV mỗi sáng

Giả sử một nền tảng bán hàng xử lý đơn đã thanh toán:

- **PostgreSQL:** bảng orders và order_items; thay đổi được đưa vào khu vực Bronze thông qua CDC.
- **Kafka:** topic payment_events; Spark đọc các thông điệp trạng thái thanh toán.
- **Spark:** chuẩn hóa, khử trùng lặp sự kiện theo khóa nghiệp vụ, tạo lớp Silver.
- **dbt:** tạo **gold.daily_paid_order_gmv** theo **tenant_id + business_date**.
- **Dashboard Tài chính:** đọc bản dữ liệu ngày D vào **09:00 ngày D+1**.

Hợp đồng minh họa: dữ liệu ngày D được chốt theo phạm vi nguồn đã nhận tới **07:30 ngày D+1**, bản Gold hợp lệ phải **công bố trước hoặc đúng 08:30 ngày D+1**, theo múi giờ **Asia/Ho_Chi_Minh**. Có kiểm thử chất lượng, và chỉ phiên bản đạt kiểm thử mới được chuyển sang đường đọc của dashboard.

Các mốc và số liệu trong bài là **dữ liệu học tập giả định**, không phải số liệu của một hệ thống đang vận hành.

### 3.1. Đường xử lý và luồng quan sát

~~~mermaid
flowchart TB
    SRC["PostgreSQL CDC + Kafka"] --> ING["Ingest / Bronze"]
    ING --> SP["Spark / Silver"]
    SP --> DBT["dbt / Gold"]
    DBT --> PUB["Quality gate + Publish"]
    PUB --> BI["Dashboard 09:00"]

    ORC["Orchestrator: DAG/task/run IDs"] -. "metadata" .-> COL["Telemetry collector"]
    ING -. "metric, log, offsets" .-> COL
    SP -. "metric, log, progress" .-> COL
    DBT -. "artifact, log, test" .-> COL
    PUB -. "publication event" .-> COL
    BI -. "consumer probe" .-> COL

    COL --> MET["Time-series metrics"]
    COL --> LOG["Structured log store"]
    COL --> RUN["Run and publication metadata"]
    COL --> LIN["Lineage / catalog"]
    MET --> DASH["Dashboard + alert"]
    LOG --> DASH
    RUN --> DASH
    LIN --> DASH
~~~

Collector ở sơ đồ là **vai trò logic**: có thể là agent, exporter, API, message bus hoặc dịch vụ nhận sự kiện. Không cần ép mọi công cụ ghi vào một database. Điều cần thống nhất là **định danh, ngữ nghĩa trường, thời gian, quyền truy cập và liên kết truy vấn**.

### 3.2. Một sự cố để điều tra

Xét lần chạy dự kiến phục vụ ngày **D = 2026-12-10**, được thực thi vào sáng **11/12/2026**:

| Thời điểm (UTC+07:00) | Tín hiệu thu được | Ý nghĩa sơ bộ |
|---|---|---|
| 07:30 | Đóng phạm vi input, lưu Kafka offsets và CDC checkpoint | Xác định đầu vào của bản đầu |
| 07:35 | Orchestrator bắt đầu run **R-20261211-0730** | Có run_id xuyên suốt |
| 08:04 | Spark ghi Silver: **10.002 dòng, 10.000 event_id duy nhất** | Có **2 dòng dư** do lặp sự kiện |
| 08:11 | dbt model tạo bảng ứng viên thành công | SQL chạy xong, chưa chứng minh dữ liệu đúng |
| 08:13 | Kiểm thử uniqueness trên Silver **FAIL** | Gate chặn công bố |
| **08:30** | Chưa có bản Gold hợp lệ mới cho ngày D | **Trễ hạn công bố**, dù bảng ngày cũ vẫn đọc được |
| 08:43 | Sửa dedup, kiểm thử PASS, bản Gold mới đọc được | Bản ngày D **trễ 13 phút** |

Từ metric chỉ biết “run chậm” hoặc “quality failed”. Từ log kiểm thử biết khóa trùng. Từ metadata truy ngược được Spark application và input checkpoint. Từ lineage xác định dashboard đang chờ Gold. Từ consumer probe xác nhận bản mới chỉ đọc được lúc 08:43.

**Chú ý số liệu:** 10.002 dòng và 10.000 event_id duy nhất cho thấy có **2 dòng vượt số event_id duy nhất**; điều này chưa nói có đúng hai nhóm khóa bị trùng. Một nhóm có thể xuất hiện nhiều lần. Cần truy vấn cụ thể để tìm khóa vi phạm.

## 4. Thiết kế định danh và ngữ cảnh liên kết

### 4.1. Bộ trường chung

Một chuẩn sự kiện nội bộ nên thống nhất các trường sau:

| Trường | Ý nghĩa và ví dụ | Vị trí thích hợp |
|---|---|---|
| **event_time_utc** | Thời điểm sự kiện theo UTC, ví dụ 2026-12-11T01:13:00Z | Log, event, run metadata |
| **observed_at_utc** | Thời điểm hệ thống nhận tín hiệu | Collector metadata |
| **environment** | dev, staging, prod | Metric label, log, metadata |
| **pipeline_id** | daily_paid_order_gmv | Metric label, log, metadata |
| **run_id** | R-20261211-0730 | Log, trace, metadata; **không** là metric label mặc định |
| **task_id, attempt** | spark_silver, lần thử thứ 2 | Log, run/task metadata |
| **business_date** | 2026-12-10 | Log, metadata; chỉ làm metric label khi quản trị được cardinality |
| **tool, tool_run_id** | dbt/invocation ID; Spark/application ID; Airflow/DAG run ID | Log, metadata |
| **git_sha, artifact_version** | Bản mã/ảnh container tạo ra output | Run metadata, log |
| **dataset_id, dataset_version** | Gold asset, snapshot/table version | Metadata, lineage, publication log |
| **trace_id, span_id** | Mối liên kết giữa các bước nếu có distributed tracing | Log, trace |
| **severity, status, error_code** | INFO/WARN/ERROR, PASS/FAIL, mã lỗi có cấu trúc | Log, event, metadata |

Một **run_id logic chung** nên do hệ thống điều phối hoặc tầng tiếp nhận quyết định và truyền vào các job con. Các ID riêng của công cụ vẫn được giữ như **external IDs**, không thay thế run_id chung.

Ví dụ ánh xạ:

| Công cụ | ID công cụ | ID cần liên kết |
|---|---|---|
| Airflow | dag_id, dag_run_id, task_id, try_number | pipeline_id, root run_id, task attempt |
| Spark | applicationId, job/stage ID, streaming query runId, batchId | root run_id, Spark execution ID, batch input range |
| dbt | invocation_id, node unique_id, resource name | root run_id, model/test ID |
| Kafka | topic, partition, offset; consumer group | root run_id hoặc batch ID khi ingest, phạm vi offset |
| Publisher | publication_id, snapshot ID | root run_id, business_date, version có thể đọc |
| Consumer probe | probe_id, consumer role, snapshot nhìn thấy | dataset_id, kỳ dữ liệu và publication ID |

**Quan trọng:** không phải một Kafka event tự nhiên có cùng run_id với một DAG batch. Phải định nghĩa **ranh giới xử lý** (offset range/checkpoint hoặc input snapshot) và tạo ánh xạ giữa message/batch và run được sinh bởi hệ thống điều phối. Tương tự, tracing xuyên các công cụ không tự hoạt động chỉ vì mỗi công cụ đều có log.

### 4.2. Tạo correlation context có chủ đích

~~~text
root_run_id = R-20261211-0730
  orchestrator: dag_run_id = scheduled__2026-12-11T00:30:00Z
    ingest_task:       task_id = wait_inputs, attempt = 1
    spark_task:        app_id = app-20261211-001, attempt = 1
      input_scope:     topic payment_events, partition offsets đã lưu
      produced:        silver.validated_payments, snapshot s-082
    dbt_task:          invocation_id = dbt-inv-411, attempt = 1
      model:           gold.daily_paid_order_gmv
      test:            unique_event_id, result = FAIL
    publish_task:      NOT_PUBLISHED at 08:30
~~~

Đây là **cây quan hệ logic**, không phải định dạng log của bất kỳ sản phẩm nào. Các ID ví dụ được đặt để người học hiểu cách đối chiếu.

Một cách triển khai:

1. Hệ thống điều phối tạo **root_run_id**, **business_date**, **input_cutoff** và **git_sha** trước khi chạy.
2. Truyền ngữ cảnh vào job Spark/dbt qua tham số hoặc biến môi trường **không nhạy cảm**; đồng thời ghi nó trong metadata run.
3. Khi Spark hoặc dbt sinh ID riêng, ghi một **mapping event** từ root run tới ID công cụ.
4. Mọi log lỗi, quality report, publication event đều chứa root_run_id nếu có, cùng ID task và attempt.
5. Dashboard cho phép đi từ biểu đồ metric tổng hợp → tập run lỗi → log/test của một run → output và lineage.

Nếu một job được chạy thủ công, tự chạy lại hoặc tách ra từ một DAG, phải quyết định nó thuộc run gốc hay là **run mới có parent_run_id**. Đừng gộp nhiều lần thử thành một bản ghi thành công duy nhất khiến mất lịch sử retry.

### 4.3. Thời gian và trạng thái phải có ngữ nghĩa rõ

**event_time_utc** và **observed_at_utc** có thể khác nhau khi log gửi muộn. Nên dùng thời gian UTC khi lưu và chỉ đổi sang Asia/Ho_Chi_Minh khi hiển thị deadline; lưu cả **business_date** để không nhầm ngày dữ liệu với ngày chạy.

Đối với duration, dùng đồng hồ đo thời lượng phù hợp trong chính tiến trình thay vì chỉ lấy hiệu timestamp từ nhiều máy có thể lệch đồng hồ. Khi đối chiếu nhiều công cụ, cần quan sát clock skew và độ trễ pipeline thu thập telemetry.

Quy ước một tập trạng thái chung như **SCHEDULED, STARTED, SUCCEEDED, FAILED, CANCELLED, SKIPPED** nhưng giữ **raw_status** của công cụ. Ví dụ job có raw status “success” sau khi trả exit code 0 còn quality gate có thể là FAIL. Không được chuẩn hóa hai trạng thái này thành cùng một kết luận “dữ liệu tốt”.

## 5. Tích hợp metric: đo được, ít nhãn, đúng ngữ nghĩa

### 5.1. Các họ metric quan trọng

| Nhóm | Metric minh họa | Loại / cách hiểu |
|---|---|---|
| **Đếm lần chạy** | pipeline_runs_total{pipeline,env,result} | **Counter** tăng khi một run hoàn tất với kết quả cụ thể |
| **Thời lượng** | pipeline_task_duration_seconds | **Histogram** hoặc summary cho thời gian task |
| **Lần thử đang chạy** | pipeline_active_attempts{pipeline,env,step} | **Gauge** trạng thái hiện tại |
| **Lần thành công cuối** | pipeline_last_success_timestamp_seconds | **Gauge** Unix timestamp của lần thành công |
| **Dòng được xử lý** | pipeline_records_processed_total{pipeline,env,stage} | **Counter** đếm dòng theo ranh giới đã định |
| **Chất lượng** | pipeline_quality_checks_total{pipeline,env,result} | **Counter** số phép kiểm tra PASS/FAIL |
| **Kafka** | consumer_lag_records{group,topic,partition} | **Gauge** backlog theo số bản ghi, chưa phải số giây |
| **Streaming** | pipeline_end_to_end_latency_seconds | **Histogram** độ trễ từ đầu mốc đã định tới output có thể đọc |
| **Công bố** | pipeline_publish_deadline_missed{pipeline,env} | **Gauge** 0/1 cho kỳ đến hạn mới nhất, do monitor lịch tính |
| **Consumer** | data_product_probe_duration_seconds{product,env,result} | **Histogram** độ trễ truy vấn ở đường consumer |

Tên trên là **quy ước minh họa**, không phải metric mặc định do mọi công cụ xuất ra. Đội ngũ phải chuẩn hóa **đơn vị, thời điểm tăng counter, khái niệm một run, cách đếm retry, giá trị khi không có mẫu và chính sách retention** trước khi vẽ dashboard.

**Counter** chỉ tăng cho một chuỗi thời gian trong vòng đời tiến trình; hệ thống truy vấn thường dùng **rate/increase** để tính tốc độ và xử lý reset. **Gauge** biểu thị một giá trị hiện tại có thể tăng giảm. **Histogram** gom quan sát vào bucket để tính phân phối và phân vị tại hệ thống tổng hợp, nhưng cần bucket phù hợp với SLO.

### 5.2. Tránh lỗi nhãn có cardinality cao

Một hệ thống time-series cần ưu tiên nhãn có tập giá trị kiểm soát được:

| Nên cân nhắc làm label | Thường không nên làm label |
|---|---|
| environment, pipeline, stage, result | run_id, invocation_id, application_id |
| Nhóm service được quản trị | order_id, event_id, customer_email |
| Một danh sách nhỏ dataset quan trọng | URL chứa tham số, toàn bộ đường dẫn file hoặc lỗi thô |
| Consumer type có số lượng hữu hạn | Trace ID, timestamp chính xác, UUID của mỗi event |

Nếu tạo một series cho mỗi run_id, số chuỗi thời gian tăng theo mỗi lần chạy, gây chi phí lưu trữ và truy vấn. **run_id thuộc log/trace/run metadata**, còn metric gắn pipeline, step, result để tổng hợp. Với hàng nghìn tenant, cũng không nên tự động dùng tenant_id làm label; cần đánh giá số tổ hợp và phương án phân tầng.

### 5.3. Truy vấn và cảnh báo minh họa

Ví dụ PromQL với metric đã được đội tự xuất:

~~~promql
# Số lần chạy thất bại của pipeline trong 1 giờ.
sum by (pipeline) (
  increase(pipeline_runs_total{env="prod",result="failed"}[1h])
)
~~~

Một monitor kiểm tra mốc 08:30 có thể phát metric:

~~~text
pipeline_publish_deadline_missed{pipeline="daily_paid_order_gmv",env="prod"} 1
~~~

Giá trị **1** nghĩa là kỳ mới nhất **đã đến hạn nhưng chưa có snapshot hợp lệ**; **0** nghĩa là lần kiểm tra kỳ đến hạn gần nhất đạt. Vì đây là **gauge trạng thái**, phải quy định khi nào tính lại, reset thế nào và lưu **business_date, deadline_at, publication_id** trong event metadata thay vì thêm mọi ngày làm nhãn.

**Cảnh báo chỉ theo “không có lần chạy thành công 24 giờ qua” thường không đủ:** một job có thể chạy vào cuối ngày hoặc nghỉ cuối tuần theo lịch. Nên dựa vào **lịch kỳ dữ liệu phải công bố**, rồi dùng publication log và consumer probe để xác định missed deadline thực tế.

Với streaming, **consumer_lag_records = 5.000** không tự động có nghĩa trễ 5.000 giây. Cần biết tốc độ dữ liệu, offset, thời gian sự kiện, trạng thái connector và thời điểm output được truy cập. Chỉ số backlog là tín hiệu chẩn đoán; SLI độ trễ cần đo đầu–cuối đúng định nghĩa.

## 6. Tích hợp log có cấu trúc và lỗi chi tiết

Một log dùng để điều tra nên có trường máy đọc được, không chỉ có chuỗi “Job failed”. Ví dụ:

~~~json
{
  "timestamp": "2026-12-11T01:13:00Z",
  "severity": "ERROR",
  "environment": "prod",
  "pipeline_id": "daily_paid_order_gmv",
  "run_id": "R-20261211-0730",
  "task_id": "dbt_quality_gate",
  "attempt": 1,
  "tool": "dbt",
  "tool_run_id": "dbt-inv-411",
  "business_date": "2026-12-10",
  "dataset_id": "silver.validated_payments",
  "test_id": "unique_payment_event_id",
  "error_code": "DUPLICATE_EVENT_ID",
  "quality_status": "FAIL",
  "input_row_count": 10002,
  "distinct_event_id_count": 10000,
  "message": "Khóa sự kiện thanh toán chưa duy nhất; chặn publish"
}
~~~

Giờ trong log là **UTC 01:13**, tương ứng **08:13** theo giờ Việt Nam. Đoạn JSON là **schema nội bộ minh họa**, không phải bản log dbt phát ra nguyên dạng.

Lợi ích của structured log:

- Lọc chính xác run_id, error_code, task_id hoặc business_date.
- Nhóm lỗi theo nguyên nhân mà không phải tìm chuỗi diễn đạt khác nhau.
- Nối sang dữ liệu kiểm thử, deployment/version và publication event.
- Dễ xây cảnh báo cho lỗi mới, retry liên tiếp hoặc thất bại lặp lại của một dataset.

### 6.1. Mã Python tối thiểu ghi một sự kiện dạng JSON

~~~python
import json
from datetime import datetime, timezone


def emit_pipeline_event(context, event_type, severity, details):
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "pipeline_id": context["pipeline_id"],
        "environment": context["environment"],
        "run_id": context["run_id"],
        "task_id": context["task_id"],
        "business_date": context["business_date"],
        "event_type": event_type,
        "severity": severity,
        "details": details,
    }
    print(json.dumps(record, ensure_ascii=False))


ctx = {
    "pipeline_id": "daily_paid_order_gmv",
    "environment": "dev",
    "run_id": "R-example-001",
    "task_id": "quality_gate",
    "business_date": "2026-12-10",
}

emit_pipeline_event(
    ctx,
    event_type="QUALITY_CHECK_COMPLETED",
    severity="INFO",
    details={"test_id": "unique_payment_event_id", "status": "PASS"},
)
~~~

Đây là ví dụ **chạy được với Python standard library**, chưa tích hợp hệ thống xuất log thực tế. Khi dùng production, nên dùng logging framework và collector phù hợp, bảo đảm stdout được agent thu thập, xử lý lỗi gửi log, điều phối retry và tách ngưỡng log debug/info/error. Không nhét dữ liệu gốc hoặc bí mật vào **details**.

### 6.2. Một log không nên chứa gì?

Không ghi token, password, chuỗi kết nối có credential, thông tin cá nhân, toàn bộ bản ghi khách hàng hoặc dữ liệu nhạy cảm trong stack trace. Khi cần chẩn đoán dữ liệu sai, ưu tiên **mã bản ghi đã băm/ẩn phù hợp**, thống kê, test ID, khoảng offset và input snapshot.

Đối với lỗi SQL, tránh log nguyên câu truy vấn nếu câu truy vấn chứa dữ liệu nhạy cảm trong literal. Cần quy định retention, phân quyền truy cập log, giới hạn export, redaction và audit cho nền tảng observability vì **log cũng là một sản phẩm dữ liệu cần bảo vệ**.

### 6.3. Xử lý log đến muộn và retry

Không được lấy **thứ tự nhận log** làm thứ tự xảy ra sự kiện. Collector có thể nhận log lỗi sau log retry thành công; một worker có thể gửi lại cùng sự kiện nhiều lần. Nếu cần tái dựng timeline, sử dụng event_time, observed_at, attempt và event_id, quy định cơ chế loại trùng. Trạng thái cuối của run phải được suy từ **event lifecycle có kiểm chứng**, không chỉ từ dòng log đến sau cùng.

## 7. Lấy thông tin thực thi từ từng công cụ

### 7.1. Orchestrator (ví dụ Airflow/Dagster)

Những trường cần lấy: **DAG/job ID, run ID, scheduled time, start/end time, task/step ID, attempt, trạng thái, thời lượng chờ, dependency, owner, log URL**.

Điểm cần lưu ý:

- **Scheduled time** khác **actual start time**; độ trễ do xếp hàng cần tách khỏi thời gian xử lý.
- **Retry** làm số lần thử lớn hơn số run logic; không tính mọi attempt thành một kỳ dữ liệu mới.
- Một DAG success có thể xảy ra dù tác vụ kiểm thử dữ liệu bị cấu hình không chặn hoặc một output chưa được consumer công bố.
- Lưu danh tính người kích hoạt manual rerun/backfill và mốc business_date thực thi.

Ví dụ logic chuẩn hóa:

~~~text
orchestrator_run:
  root_run_id: R-20261211-0730
  scheduled_at_utc: 2026-12-11T00:30:00Z
  started_at_utc: 2026-12-11T00:35:00Z
  tool: airflow
  tool_run_id: scheduled__2026-12-11T00:30:00Z
  state: RUNNING
  data_interval_business_date: 2026-12-10
~~~

Đây là **minh họa metadata thống nhất**, không phải file cấu hình YAML của Airflow.

### 7.2. dbt: artifacts, test và model execution

dbt có thể tạo các artifact như **manifest.json**, **run_results.json** và log cho một invocation. Phạm vi và cấu trúc trường cụ thể có thể khác theo phiên bản, nên trình thu thập cần kiểm tra schema artifact mà dự án thực sự sử dụng.

Những thông tin thường hữu ích:

| Nguồn | Trích xuất / sử dụng |
|---|---|
| **manifest** | Node/model/test unique ID, dependency, cấu hình model, metadata biên dịch |
| **run_results** | Trạng thái node được chạy, thời gian thực thi, kết quả test, thời điểm chạy theo phiên bản artifact |
| **dbt invocation ID** | Liên kết các artifact/log thuộc một lần gọi |
| **source freshness result** | Mốc cập nhật nguồn theo khai báo freshness, nếu dự án bật cơ chế này |
| **Log** | Lỗi biên dịch, lỗi SQL, timeout, mô tả test thất bại |

Không chỉ cộng “thời lượng dbt run” rồi kết luận model nào chậm. Cần giữ **node unique_id** và thời gian thực thi của từng node để so sánh cùng loại model giữa các phiên bản.

**Quan trọng:** **source freshness PASS** đo điều kiện đã khai báo cho source; nó không chứng minh bảng Gold được công bố đúng hạn, có quality PASS và dashboard đọc được. Cần gắn thêm metadata publication và consumer probe.

### 7.3. Spark: application, stage, batch và tiến trình streaming

Spark cung cấp thông tin về application, job, stage/task, event log và trạng thái thực thi. Với **Structured Streaming**, một tiến trình truy vấn có thể cung cấp progress của micro-batch gồm các trường như **batchId, numInputRows, inputRowsPerSecond, processedRowsPerSecond, durationMs** và trạng thái nguồn/sink; cấu trúc chính xác phụ thuộc bản Spark và chế độ chạy.

Nên lưu:

- applicationId và query/run ID để nối với root run;
- batch ID, checkpoint location được kiểm soát, phạm vi offset của các nguồn;
- số hàng input/output, lỗi parsing/dedup, thời gian batch và trạng thái commit;
- input snapshot hoặc stream offset range, schema version, watermark, output table version;
- chỉ số tài nguyên khi cần: CPU, memory, spill, shuffle, retries.

**Micro-batch đã xử lý xong** khác **consumer đã đọc được dữ liệu**. Nếu Spark ghi staging thành công nhưng bước publish Gold bị lỗi, pipeline chưa đáp ứng mục tiêu end-to-end. Tương tự, job RUNNING không bảo đảm Kafka lag giảm hoặc dữ liệu đang đủ mới.

### 7.4. Kafka, CDC và lớp lưu trữ

Với Kafka, cần biết **topic, partition, offset, consumer group, lag, thời gian nhận sự kiện, schema ID**, cùng tình trạng connector. Với CDC, cần checkpoint/log sequence, tiến độ snapshot, update/delete, số lần retry và nguồn phát sinh thay đổi.

Với lakehouse, cần **table/snapshot version**, các partition đã thay đổi, số file/row được ghi, thời gian commit, validation result và catalog state. Khi hệ thống có time travel, ghi cụ thể version được dùng; đừng giả định version cũ được lưu vô thời hạn vì retention/vacuum có thể xóa.

### 7.5. Dùng lineage để nối đầu vào và downstream

Một hệ thống có thể phát **sự kiện vòng đời job/dataset** theo mô hình kiểu OpenLineage (START/COMPLETE/FAIL, job, run, input, output, facets). Các sự kiện đó giúp dựng đồ thị phụ thuộc và truy vấn ảnh hưởng.

Ví dụ dữ liệu logic đã chuẩn hóa:

~~~json
{
  "event_type": "COMPLETE",
  "root_run_id": "R-20261211-0730",
  "job_id": "silver_to_gold_gmv",
  "inputs": [
    {"dataset": "silver.validated_payments", "snapshot": "s-082"}
  ],
  "outputs": [
    {"dataset": "gold.daily_paid_order_gmv_candidate", "snapshot": "g-cand-014"}
  ],
  "git_sha": "example-commit-014"
}
~~~

**Đây không phải schema sự kiện OpenLineage chuẩn**, mà là bản rút gọn để thấy thông tin nên mang theo. Khi tích hợp OpenLineage thật, dùng schema và các facets được phiên bản công cụ hỗ trợ. Có thể lấy lineage từ sự kiện runtime, manifest dbt hoặc catalog; đối chiếu với metadata publish vì **model tạo output ứng viên không đồng nghĩa output đã được công bố cho consumer**.

## 8. Lưu trữ và mô hình dữ liệu quan sát

Thường không cần gom raw metrics, log, trace, artifact và lineage vào một bảng phẳng. Có thể giữ ở các hệ thống chuyên biệt và chuẩn hóa một **lớp chỉ mục liên kết**:

| Thực thể | Khóa chính và các trường gợi ý | Vai trò |
|---|---|---|
| **pipeline_run** | root_run_id, pipeline_id, business_date, scheduled_at, started_at, ended_at, release_id | Nối mọi bằng chứng của một kỳ xử lý |
| **task_attempt** | root_run_id, task_id, attempt, tool, tool_run_id, status, duration | Theo dõi retry và điểm lỗi |
| **input_scope** | root_run_id, dataset/source, snapshot/offset range, cutoff | Tái hiện phạm vi đầu vào |
| **quality_result** | root_run_id, test_id, dataset_id, status, observed/expected, artifact_ref | Chứng minh gate pass/fail |
| **publication_event** | publication_id, root_run_id, dataset_id, business_date, snapshot, visible_at, status | Nối kết quả job với dữ liệu thực sự phục vụ |
| **consumer_probe** | probe_id, dataset_id, consumer, checked_at, latency, visible_snapshot, success | Đo khả dụng và tính mới theo góc nhìn người đọc |
| **lineage_edge** | source dataset/version, target dataset/version, run_id nếu có | Phân tích downstream chịu ảnh hưởng |

**Khóa liên kết bắt buộc** là một quyết định thiết kế, không phải giả định mọi nền tảng có sẵn. Với **run_id** trong metadata, có thể lưu URL hoặc định danh truy vấn tới metric/log/trace thay vì sao chép mọi log.

### 8.1. Tối thiểu ba phép kiểm tra chất lượng telemetry

1. **Không có run thiếu root ID:** task attempt và test result phải nối được tới một pipeline_run, hoặc có nhãn orphan để điều tra.
2. **Không có output “được công bố” thiếu version và kiểm chứng:** publication event phải có snapshot/version, quality state, visible_at đáng tin.
3. **Không có thời gian tự mâu thuẫn:** start trước end, attempt hợp lệ, timezone đồng nhất, sự kiện gửi muộn được nhận biết; không bỏ các kỳ scheduled nhưng không tạo run.

Thêm kiểm tra **độ đầy đủ của chính collector**: so sánh số run trong orchestrator với số run được thu thập, kiểm tra heartbeat của exporter và cảnh báo khi metric/log stream mất tín hiệu. Một dashboard không có lỗi vì không nhận được log không đồng nghĩa pipeline khỏe.

### 8.2. Truy vấn chẩn đoán theo run

SQL minh họa trên một lớp metadata quan sát nội bộ, không phải schema mặc định của công cụ:

~~~sql
SELECT
    r.root_run_id,
    r.business_date,
    t.task_id,
    t.attempt,
    t.tool,
    t.status AS task_status,
    q.test_id,
    q.status AS quality_status,
    p.snapshot_id,
    p.visible_at
FROM observability.pipeline_run AS r
LEFT JOIN observability.task_attempt AS t
  ON t.root_run_id = r.root_run_id
LEFT JOIN observability.quality_result AS q
  ON q.root_run_id = r.root_run_id
 AND q.task_id = t.task_id
 AND q.attempt = t.attempt
LEFT JOIN observability.publication_event AS p
  ON p.root_run_id = r.root_run_id
WHERE r.root_run_id = 'R-20261211-0730'
ORDER BY t.task_id, t.attempt;
~~~

Để tránh nhân hàng khi có nhiều test hoặc nhiều lần publish, UI thực tế nên có các tab riêng cho **task, quality, publication** hoặc dùng aggregate có chủ đích. Query trên minh họa cách nối ID để điều tra, không phải một bảng tổng hợp duy nhất để tính SLO.

## 9. Dashboard từ tổng quan đến nguyên nhân

Một dashboard hữu ích cần cho phép chuyển theo các mức:

| Mức | Những gì nên hiển thị | Khi cần điều tra |
|---|---|---|
| **Tổng quan pipeline** | Lịch chạy dự kiến, run success/fail, độ trễ, cảnh báo chưa xử lý | Chọn pipeline bị ảnh hưởng |
| **Chất lượng và thời gian** | Freshness, kỳ đến hạn, test pass/fail, consumer probe, input cutoff | Xác định có vi phạm hợp đồng không |
| **Lần chạy** | root_run_id, attempt, task timeline, git SHA, input snapshot, output version | Chọn run và bước gây lỗi |
| **Chẩn đoán công cụ** | Spark batch/lag, dbt test/SQL, connector, task logs và trace | Khoanh vùng nguyên nhân kỹ thuật |
| **Tác động downstream** | Dataset lineage, dashboard/model/API phụ thuộc, thông tin owner | Xác định người cần thông báo |

Ví dụ giao diện điều tra lỗi ngày 11/12:

~~~text
PIPELINE: daily_paid_order_gmv     ENV: prod
BUSINESS DATE: 2026-12-10          RUN: R-20261211-0730

Delivery deadline: 08:30 +07       Actual visible: 08:43 +07
Delivery SLI for D: FAIL           Consumer read path: PASS at 08:43

Timeline
  07:35  DAG STARTED
  08:04  Spark Silver COMPLETE (10002 rows, 10000 distinct event IDs)
  08:11  dbt model COMPLETE
  08:13  uniqueness FAIL -> quality gate blocks publish
  08:30  MISSED DEADLINE
  08:43  corrected snapshot visible

Navigate:
  Spark application -> dbt invocation -> failing test
  -> input offsets/snapshot -> Gold publication -> dashboard lineage
~~~

**Trạng thái lúc 08:30** và **trạng thái khôi phục lúc 08:43** phải cùng tồn tại. Nếu dashboard chỉ hiển thị cuối cùng “PASS”, người vận hành sẽ bỏ sót lần trễ SLO. Tương tự, **consumer read path PASS lúc 08:43** không xóa việc người dùng chờ dữ liệu từ 08:30.

## 10. Cảnh báo có hành động rõ ràng

Không nên cảnh báo trên mọi metric thô. Một cảnh báo hữu ích gồm **điều kiện, tác động, độ ưu tiên, owner, runbook và đường dẫn tới bằng chứng**.

| Tình huống | Tín hiệu kết hợp | Hành động |
|---|---|---|
| Sắp trễ hạn batch | 08:15 chưa qua quality gate hoặc input chưa đạt cutoff | Báo người trực, kiểm tra upstream và thời lượng còn lại |
| Trễ hạn batch | Lịch kỳ D đến 08:30 nhưng thiếu publication hợp lệ | Ghi missed deadline, thông báo consumer, điều tra run |
| Test critical FAIL | Quality event FAIL + lỗi cụ thể + dataset/run | Chặn publish, mở log/test và lineage |
| Kafka backlog kéo dài | Lag tăng + tốc độ xử lý thấp + output freshness xấu | Kiểm tra connector, Spark capacity, lỗi sink |
| Consumer truy vấn lỗi | Probe thất bại với role thật + endpoint/version | Kiểm IAM, catalog, cache, sự cố engine |
| Mất telemetry | Collector/exporter heartbeat mất hoặc run thiếu metadata | Báo trạng thái UNKNOWN, sửa quan sát trước khi kết luận ổn định |

### 10.1. Phân biệt phát hiện và xác định nguyên nhân

Ví dụ: cảnh báo **“08:30 chưa có snapshot Gold cho ngày D”** là phát hiện hợp lệ. Không nên tự gắn ngay nguyên nhân “Spark chậm”. Có thể nguyên nhân là upstream CDC trễ, test dbt FAIL, publish không commit, catalog chưa refresh hoặc quyền dashboard lỗi.

Một quy trình xử lý:

1. Kiểm tra **lịch dự kiến**, business_date và mốc UTC+07 đã đúng chưa.
2. Mở **root_run_id** và timeline các attempt.
3. Kiểm **source progress**: Kafka offsets, CDC checkpoint, input snapshot, backlog.
4. Xem **Spark/dbt execution**: duration, retry, error code và quality gate.
5. Đối chiếu **publication_event** với **consumer_probe**.
6. Mở lineage để xác định consumer chịu ảnh hưởng; thông báo và lưu incident.

### 10.2. Giảm cảnh báo giả và mệt mỏi vì alert

- Một batch **không chạy theo lịch** cần đối chiếu lịch nghiệp vụ, ngày nghỉ hoặc ngoại lệ đã phê duyệt. Đừng dùng “không thấy run trong 5 phút” cho job chạy mỗi ngày.
- Với streaming, **không có event mới** có thể hợp lệ; dùng heartbeat và tình trạng connector để phân biệt nguồn im lặng với pipeline lỗi.
- Deduplicate alert theo pipeline, business_date và nguyên nhân; không gửi một tin cho từng retry giống nhau.
- Khi metric đến muộn, gắn trạng thái telemetry lag/unknown thay vì biến thành thành công giả.
- Gắn alert với **runbook**, owner, mức ưu tiên và lịch trực; định kỳ rà soát các alert không dẫn tới hành động.

## 11. Bảo mật, chi phí và độ tin cậy của quan sát

### 11.1. Quyền truy cập telemetry

Thông tin quan sát có thể tiết lộ tên bảng nhạy cảm, cấu trúc khách hàng, URI nguồn, SQL chứa giá trị cá nhân, số lượng giao dịch và dấu vết truy cập. Áp dụng phân loại và phân quyền cho chính metrics/logs/artifacts; che bí mật trước khi gửi, hạn chế export, mã hóa truyền/lưu và thiết lập thời hạn giữ dữ liệu.

### 11.2. Cardinality, sampling và retention

- **Metric:** giữ số nhãn hữu hạn; không dùng UUID/run_id/PII làm label.
- **Log:** cân đối mức INFO/DEBUG; có thể lấy mẫu log thông thường nhưng giữ đầy đủ lỗi quan trọng và sự kiện publish/quality để điều tra.
- **Trace:** sampling có thể giảm chi phí nhưng cần bảo đảm các run thất bại hoặc critical spans có đường chẩn đoán thay thế.
- **Execution metadata:** giữ đủ lâu cho replay/backfill, báo cáo SLO và điều tra; không mặc định cùng retention với log debug.
- **Artifact và lineage:** lưu phiên bản, đường dẫn và quyền truy cập, cân nhắc chính sách xóa của dữ liệu và nghĩa vụ bảo vệ thông tin.

**Một quyết định lấy mẫu không được âm thầm làm thay đổi mẫu số SLO.** Nếu số run/record đạt SLO được suy từ sampled logs, kết quả có thể bị lệch. SLI quan trọng nên lấy từ **counter hoặc bảng sự kiện công bố/kiểm chứng đầy đủ** có quy tắc missing-data rõ ràng.

### 11.3. Quan sát hệ thống quan sát

Đặt một bộ chỉ số riêng:

- **collector_ingest_lag_seconds:** độ trễ từ event_time đến observed_at.
- **telemetry_events_dropped_total:** số sự kiện bị loại/bỏ do lỗi parse, queue quá tải hoặc quota.
- **telemetry_source_last_seen_timestamp_seconds:** lần cuối nhận tín hiệu từ exporter nguồn.
- **unlinked_run_events_total:** số event thiếu root_run_id hoặc ánh xạ công cụ.
- **probe_execution_health:** mức độ sẵn sàng của chính bộ kiểm tra consumer.

Đây là **tên metric minh họa**, cần cụ thể hóa theo hệ thống thực. Nếu exporter Spark mất tín hiệu trong khi DAG vẫn chạy, dashboard nên hiện **UNKNOWN – thiếu dữ liệu quan sát**, không hiển thị kết luận “Spark khỏe” vì biểu đồ bằng 0.

## 12. Checklist triển khai tích hợp observability

### Trước khi đưa vào production

1. Thống nhất **pipeline_id, root_run_id, task_id, attempt, dataset_id, business_date, input snapshot và output version**.
2. Kiểm tra từng công cụ có thể cung cấp ID nào, dữ liệu nào cần exporter/parser và phiên bản schema metadata.
3. Tạo metric với tên, loại, đơn vị, nơi ghi và danh sách nhãn được phê duyệt.
4. Chuẩn hóa structured logs, thời gian UTC, event code, severity và redaction.
5. Tạo publication event và consumer probe độc lập với trạng thái job.
6. Nối mapping ID, lineage và dữ liệu kiểm thử; thiết lập retention và quyền xem.

### Sau khi tích hợp

1. Cố ý tạo một lần chạy **PASS**, một lần **FAIL chất lượng** và một lần **thiếu input** trong môi trường thử.
2. Xác nhận dashboard tìm được cả ba bằng root_run_id, không mất task retry hoặc error code.
3. Xác nhận metric tăng đúng số run logic, không đếm thừa do retry.
4. Xác nhận log/test cho thấy nguồn lỗi, data scope và phiên bản code.
5. Xác nhận consumer probe phân biệt **bản cũ vẫn đọc được** với **bản mới trễ hạn**.
6. Ngắt collector thử nghiệm có kiểm soát để xác nhận cảnh báo mất telemetry hoạt động.
7. Kiểm tra đường dẫn runbook, người nhận alert, quyền mở log và quy trình thông báo downstream.

**Definition of Done:** từ một alert trễ hạn, người trực có thể đi tới run, task attempt, log/test, input snapshot, publication và consumer chịu ảnh hưởng bằng liên kết/ID nhất quán; hệ thống còn có khả năng báo khi chính telemetry bị thiếu.

## 13. Bài thực hành

Sử dụng tình huống trong mục 3. Một kỳ dữ liệu D = **2026-12-10** có deadline công bố **08:30 ngày 11/12**, business timezone **Asia/Ho_Chi_Minh**. Hệ thống ghi:

| Nguồn | Giá trị được quan sát |
|---|---|
| Orchestrator | run **R-20261211-0730** bắt đầu 07:35, Spark và dbt task hoàn tất |
| Spark progress | Silver có **10.002 dòng**, **10.000 event_id duy nhất** |
| dbt quality log | Kiểm thử duy nhất event_id **FAIL** lúc 08:13 |
| Publication monitor | Không có snapshot Gold hợp lệ cho ngày D tại 08:30 |
| Publication log | Snapshot đạt quality PASS và visible lúc **08:43** |
| Consumer probe | Bảng ngày cũ vẫn truy vấn được lúc 08:31; bản mới đọc được từ 08:43 |

**Yêu cầu:**

1. Tính số dòng dư so với event_id duy nhất và số phút trễ deadline; nêu vì sao không thể kết luận có đúng hai nhóm event_id bị trùng.
2. Phân loại mỗi tín hiệu trong bảng vào metric/log/run metadata/publication/consumer và chỉ ra ID nào cần dùng để liên kết chúng.
3. Nên hiển thị **pipeline run SUCCESS**, **quality FAIL**, **deadline FAIL** hay chỉ một trạng thái chung “FAILED”? Giải thích.
4. Nếu bạn chỉ có metric “Spark job finished” và một log dbt không chứa run_id, cần thêm trường hoặc bước ánh xạ nào để tìm được nguyên nhân và phạm vi ảnh hưởng?
5. Đề xuất hai cảnh báo có hành động cụ thể và một kiểm tra phát hiện hệ thống quan sát mất dữ liệu.

### Gợi ý tự đối chiếu

1. Có **10.002 − 10.000 = 2 dòng dư** so với tập ID duy nhất. Số **nhóm bị trùng** có thể là một nhóm nhiều lần hoặc hai nhóm, phải dùng truy vấn nhóm theo event_id. Bản mới visible lúc 08:43 nên **trễ 13 phút** so với hạn 08:30.
2. Run/time thuộc orchestrator metadata; số hàng và số distinct có thể thành metric/run thống kê; uniqueness FAIL là quality log và test result; thời điểm visible thuộc publication event; khả năng đọc thuộc consumer probe. Liên kết bằng **pipeline_id, root_run_id, task_id/attempt, tool_run_id, business_date, dataset_id và snapshot/version**.
3. Cần **các trạng thái riêng**. Spark/dbt model có thể SUCCEEDED ở tầng thực thi, nhưng **quality gate FAIL**, dẫn tới **không công bố đúng hạn**. Đến 08:43 quality PASS và consumer đọc được, nhưng lịch sử deadline FAIL vẫn phải được giữ.
4. Truyền root_run_id vào Spark/dbt và structured log; lưu ánh xạ **Spark applicationId / dbt invocation_id → root_run_id**, kèm input offsets, test ID, model và publication ID. Lineage từ Silver tới Gold tới dashboard giúp xác định downstream.
5. Cảnh báo **08:15 có nguy cơ trễ** nếu input chưa đủ hoặc quality gate FAIL; cảnh báo **08:30 missed deadline** nếu thiếu snapshot hợp lệ. Với telemetry, cảnh báo khi **collector heartbeat mất** hoặc số run của orchestrator khác số run nhận vào kho quan sát.

## Ghi nhớ

Quan sát pipeline hiệu quả không phải là tích thật nhiều biểu đồ mà là **ghép đúng bằng chứng**. Metric phát hiện xu hướng; log giải thích sự kiện; trace mô tả đường thực thi; run metadata liên kết mã, tham số và dữ liệu; lineage chỉ ra downstream; publication và consumer probe xác nhận dữ liệu có thật sự sẵn sàng. Khi thống nhất **ID, thời gian, trạng thái, chất lượng và phạm vi dữ liệu** giữa Airflow/Dagster, Spark, Kafka, dbt và lakehouse, đội DataOps có thể chuyển từ một cảnh báo chung thành quyết định xử lý cụ thể, có thể kiểm toán và phù hợp SLO.
