# Thiết lập dashboard từ nguồn đến sản phẩm dữ liệu

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Thiết kế **dashboard quan sát đầu-cuối (end-to-end observability)** cho hành trình dữ liệu từ nguồn qua ingest, Spark, dbt, lakehouse đến sản phẩm dữ liệu được consumer sử dụng.
2. Chọn và định nghĩa đúng các chỉ số về **tính sẵn sàng, độ mới, độ trễ, thông lượng, tính đầy đủ, chất lượng, độ tin cậy và kết quả phân phối** thay vì chỉ hiển thị trạng thái job.
3. Thiết kế bộ telemetry gồm **metrics, logs, traces, metadata/lineage và data-quality results**, có khóa liên kết giữa các tầng.
4. Lập dashboard theo vai trò, từ KPI sản phẩm đến biểu đồ dòng chảy và trang điều tra chi tiết, đồng thời quy định cảnh báo, owner và runbook.
5. Đối soát số bản ghi qua các tầng khi có **deduplication, quarantine, late arrival, cập nhật CDC, backfill và aggregation**, tránh kết luận sai từ số dòng đơn thuần.

Trong **Data Engineering**, Spark có thể chạy thành công, dbt có thể build xong và warehouse vẫn truy vấn được, nhưng dashboard kinh doanh lại dùng dữ liệu thiếu 20 phút hoặc nhân đôi doanh thu. **Quan sát pipeline** là khả năng trả lời: dữ liệu đến từ đâu, qua những bước nào, đã đến sản phẩm hay chưa, có đáp ứng cam kết về thời gian và chất lượng không, sự cố bắt đầu ở đâu và ai chịu trách nhiệm xử lý.

Một dashboard tốt phải nối **hoạt động kỹ thuật** với **tác động lên sản phẩm dữ liệu**. Nó không chỉ là tập các đồ thị CPU, memory hay “job xanh/đỏ”; nó cần cung cấp bằng chứng từ hệ thống nguồn đến nơi người dùng thực sự đọc dữ liệu.

> Toàn bộ tên dataset, ngưỡng SLO, số liệu và cú pháp cấu hình trong bài là **ví dụ đào tạo**. Lựa chọn triển khai cụ thể phụ thuộc vào stack đang sử dụng (Spark, dbt, orchestrator, Kafka/CDC, lakehouse, BI, hệ thống metrics/log/tracing và catalog). Ví dụ YAML và một số truy vấn được ghi rõ là minh họa, không phải cấu hình được một công cụ bất kỳ tự thực thi.

## 1. Dashboard đầu-cuối phải bắt đầu từ sản phẩm dữ liệu

### 1.1. Mô hình đường đi của dữ liệu

Giả sử doanh nghiệp cung cấp sản phẩm dữ liệu `gold.hourly_order_sales` phục vụ báo cáo doanh số đơn hàng theo giờ. Đường đi giả định:

~~~mermaid
flowchart LR
    SRC["Nguồn Orders DB<br/>CDC / outbox"] --> BROKER["Kafka / CDC connector"]
    BROKER --> BR["Bronze<br/>order_events"]
    BR --> SP["Spark validation<br/>dedup / normalize"]
    SP --> SI["Silver<br/>orders/events chuẩn hóa"]
    SI --> DBT["dbt model + tests"]
    DBT --> GO["Gold<br/>hourly_order_sales"]
    GO --> BI["BI dashboard / API<br/>data product"]
    CAT["Catalog + data contract<br/>lineage + owner"] -.-> BR
    CAT -.-> SI
    CAT -.-> GO
    OBS["Telemetry collector<br/>metrics + logs + trace"] -.-> BROKER
    OBS -.-> SP
    OBS -.-> DBT
    OBS -.-> BI
~~~

Mỗi nút cần có **định danh tài sản, môi trường, owner, lịch hoạt động và phiên bản dữ liệu**; mỗi cạnh cần có tín hiệu cho biết dữ liệu có đi qua, đi qua khi nào và kết quả có được kiểm tra hay không.

| Tầng | Tín hiệu chính | Câu hỏi nghiệp vụ |
| --- | --- | --- |
| Nguồn | Thời điểm sự kiện mới nhất, số event/transaction phát sinh, tình trạng CDC/outbox | Nguồn có dữ liệu mới hay thực sự đang yên lặng? |
| Ingest/broker | Throughput, consumer lag, retry, dead-letter queue, số event nhận | Dữ liệu có mắc ở connector/topic không? |
| Bronze | Số event tiếp nhận, bản ghi lỗi parse, offset/watermark, commit snapshot | Dữ liệu nguồn đã vào vùng lưu thô đầy đủ chưa? |
| Spark/Silver | Lỗi job, thời gian xử lý, dedup, quarantine, phép kiểm tra quality | Dữ liệu đã chuẩn hóa và loại lỗi đúng quy tắc chưa? |
| dbt/Gold | Trạng thái model/test, freshness, đóng góp đầu vào, thời gian build | Bảng sản phẩm đã tính đúng và được công bố chưa? |
| BI/API | Phiên bản sản phẩm đang phục vụ, độ trễ hiển thị, truy vấn lỗi, người tiêu dùng bị ảnh hưởng | Người dùng thực sự nhìn thấy dữ liệu mới, đáng tin chưa? |

**Phạm vi đầu-cuối** phải được chốt: bắt đầu từ lúc event được commit tại nguồn hay lúc broker nhận event? Kết thúc khi Gold commit hay khi BI cache được refresh? Hai lựa chọn có thể tạo số đo chênh lệch lớn. Với sản phẩm dữ liệu, nên có một chỉ số đến **điểm đọc của consumer**, thay vì chỉ đến khi job ETL kết thúc.

### 1.2. Ba lớp quan sát bổ sung nhau

- **Operational observability:** job có chạy đúng, tốc độ và tài nguyên có bất thường, kết nối có lỗi, checkpoint/offset có tiến triển?
- **Data observability:** dữ liệu có đủ, mới, đúng schema, duy nhất, hợp lệ và có thể đối soát về nguồn hay không?
- **Product observability:** consumer nhận được snapshot nào, sản phẩm có đáp ứng SLO và thay đổi dữ liệu có gây ảnh hưởng nghiệp vụ hay không?

Không một lớp nào thay thế lớp còn lại. Một bảng có thể truy vấn được nhưng dữ liệu stale; một pipeline có thể chậm nhưng dữ liệu vẫn trong SLO; một dashboard kỹ thuật có thể hoàn toàn xanh dù BI đang giữ cache cũ.

## 2. Xác định SLI/SLO và ngữ nghĩa thời gian trước khi dựng biểu đồ

**SLI (Service Level Indicator)** là phép đo thực tế; **SLO (Service Level Objective)** là mục tiêu đo lường mà đội dữ liệu cam kết nội bộ; SLA có thể là cam kết dịch vụ/hợp đồng với hậu quả riêng. Không gọi một ngưỡng tùy chọn trong Grafana là SLA nếu các bên chưa thống nhất.

### 2.1. Những mốc thời gian dễ nhầm

Với một event đơn hàng giả định:

| Mốc | Timestamp UTC | Ý nghĩa |
| --- | --- | --- |
| `event_time` | 10:02:00 | Đơn được tạo tại nguồn |
| `source_committed_at` | 10:02:10 | Transaction được commit |
| `broker_received_at` | 10:03:00 | Event đến broker |
| `bronze_committed_at` | 10:04:00 | Event có mặt trong snapshot Bronze |
| `silver_committed_at` | 10:07:00 | Event hợp lệ đã chuẩn hóa |
| `gold_published_at` | 10:11:00 | Snapshot Gold có đóng góp của event |
| `consumer_visible_at` | 10:14:00 | BI/API đọc được phiên bản dữ liệu tương ứng |

Trong ví dụ, độ trễ từ event time đến BI là **12 phút**, còn từ source commit đến BI là **11 phút 50 giây**. Hai phép đo khác nhau; dashboard phải đặt tên, định nghĩa và chọn một mốc chuẩn. Tương tự, metric “pipeline lag” có thể là Kafka offset lag, chênh lệch watermark hoặc chênh lệch thời điểm phát hành — không đồng nghĩa nhau.

**Thời gian sự kiện (event time)** mô tả khi nghiệp vụ xảy ra; **thời gian xử lý (processing time)** mô tả khi hệ thống quan sát/ghi dữ liệu; **watermark** là cơ chế biểu thị tiến độ xử lý event time và chính sách sự kiện đến muộn. Một số pipeline vẫn phải phát hành bản sửa (correction) sau khi watermark tiến lên.

### 2.2. Bộ SLI/SLO minh họa cho sản phẩm

| SLI | Định nghĩa cần đo | SLO minh họa | Điểm đo |
| --- | --- | --- | --- |
| **Availability** | Tỷ lệ lần thử truy vấn được ủy quyền thành công vào bảng/API sản phẩm | ≥ 99,9% theo tháng | Query engine/API |
| **End-to-end visibility lag** | `consumer_visible_at - source_committed_at` cho event hợp lệ, đã đối soát | P95 ≤ 15 phút trong cửa sổ 24 giờ | Nguồn và điểm đọc consumer |
| **Hourly delivery** | Tỷ lệ các giờ dữ liệu đã đến hạn có snapshot Gold đạt kiểm tra trước H+20 phút | ≥ 99% trong 30 ngày | Release manifest/catalog |
| **Completeness** | Tỷ lệ khóa/event được kỳ vọng đã nhận sau cutoff và chính sách late arrival | ≥ 99,9% ở mỗi giờ chốt | Manifest nguồn ↔ Bronze |
| **Validity** | Tỷ lệ event không vi phạm các test bắt buộc; có báo cáo lỗi được phân loại | Ngưỡng do owner duyệt, ví dụ ≥ 99,5% | DQ tests/quarantine |
| **Freshness of product** | Tuổi của cửa sổ nghiệp vụ mới nhất đã được công bố và consumer nhìn thấy | Cửa sổ H có sẵn trước H+20 | BI/Gold release |

SLO thời gian không nên chỉ tính những event đã đến đích, vì như vậy **event bị mất hoàn toàn sẽ vô hình** đối với đo latency. Phải có SLI riêng về completeness/delivery hoặc theo dõi event chưa đến đích sau deadline. Phân vị P95 cũng không đại diện cho sự cố nghiêm trọng của nhóm 5% còn lại; nên đi kèm maximum lag, backlog hoặc tỉ lệ vượt hạn.

### 2.3. Trường hợp nguồn thật sự không phát event

Không thể mặc định “không có event mới trong 10 phút” là pipeline hỏng. Có thể đơn hàng không phát sinh, nguồn đang nghỉ theo lịch hoặc ingestion đã dừng.

Hệ thống cần một **source health signal** độc lập như heartbeat, CDC connector status, database commit offset hoặc lịch xuất batch. Dashboard phân biệt:

| Trạng thái | Bằng chứng | Cách hiển thị |
| --- | --- | --- |
| **Nguồn yên lặng hợp lệ** | Source heartbeat và offset vẫn khỏe, không có transaction mới | No new business events — không tự báo dữ liệu mất |
| **Nguồn có event nhưng ingest chưa theo kịp** | Offset nguồn tăng, Bronze/consumer không tiến | Ingest lag / backlog |
| **Nguồn không quan sát được** | Heartbeat hoặc kiểm tra nguồn mất tín hiệu | UNKNOWN — cần điều tra, không suy đoán sạch lỗi |
| **Batch chưa đến lịch** | Chưa qua thời điểm giao hàng cam kết | PENDING, không tính vi phạm sớm |
| **Đã qua hạn mà thiếu sản phẩm** | Cửa sổ đến hạn, chưa có snapshot qua gate | SLO BREACH |

## 3. Chuẩn hóa telemetry để kết nối nhiều hệ thống

Một dashboard có thể lấy metrics từ Prometheus/OpenTelemetry, logs từ hệ thống tập trung, Spark event logs, dbt artifacts, orchestrator metadata, catalog và query history. Điều quan trọng là **cùng định danh được workflow và tài sản**, không nhất thiết dùng một sản phẩm cho mọi tín hiệu.

### 3.1. Tập trường dùng chung

| Thuộc tính | Ví dụ | Lưu ý |
| --- | --- | --- |
| `environment` | prod | Có tập giá trị nhỏ, không nhập nhằng staging/prod |
| `pipeline_id` | order-sales-e2e | ID ổn định xuyên các lần triển khai |
| `asset_id` | lakehouse.prod.silver.orders | Gắn với catalog và lineage |
| `stage` | source, broker, bronze, silver, gold, consumer | Không nên đặt tên lại tùy hứng theo dashboard |
| `window_start_utc`, `window_end_utc` | 10:00–11:00 UTC | Khoảng nửa mở `[start, end)`; tránh đếm ranh giới hai lần |
| `run_id`, `batch_id` | spark-run-704 | Hữu ích cho logs/traces; **không nên** là label metrics tăng vô hạn |
| `code_version`, `contract_version` | Git SHA / contract v2 | Biết thay đổi nào gây biến động |
| `input_snapshot`, `output_snapshot` | bronze-120, gold-208 | Chứng minh phiên bản dữ liệu được xử lý |
| `event_count`, `accepted_count`, `quarantine_count` | Số nguyên | Định nghĩa và grain phải thống nhất |
| `event_occurred_at`, `recorded_at` | UTC | Phân biệt sự kiện với thời điểm collector ghi nhận |
| `status`, `reason_code` | success, failed, partial, unknown | Phân biệt lỗi logic, timeout, không có dữ liệu |

Đừng gắn `order_id`, `customer_id`, email, `run_id` hay full query vào **label** của Prometheus: cardinality sẽ tăng theo số bản ghi và có nguy cơ lộ dữ liệu. Trong metrics, ưu tiên `pipeline`, `stage`, `environment`, `result` và `error_class` có tập giá trị kiểm soát. Các ID chi tiết dùng trong **logs/traces** có quyền truy cập và thời hạn lưu riêng.

### 3.2. Chọn đúng dạng tín hiệu

| Tín hiệu | Dùng khi nào? | Ví dụ |
| --- | --- | --- |
| **Counter** | Đếm tích lũy các sự kiện, không giảm trong vòng đời process | `records_processed_total`, `records_quarantined_total` |
| **Gauge** | Trạng thái/đại lượng tại một thời điểm | `consumer_lag`, `latest_published_window_end_timestamp` |
| **Histogram** | Phân phối thời gian/kích thước, hỗ trợ percentile | `end_to_end_lag_seconds_bucket` |
| **Structured logs** | Diễn biến chi tiết của một lần chạy | `runId`, exception class, input/output snapshot, retry |
| **Distributed traces** | Định vị chặng chậm theo request hoặc batch | Span ingest → Spark → publish; sampling có chủ đích |
| **Lineage + catalog** | Quan hệ tài sản, owner, phân loại và phụ thuộc | Bronze → Silver → Gold → BI |
| **Data-quality results** | Bằng chứng quy tắc trên tập dữ liệu thực tế | unique, not_null, referential integrity, reconciliation |

Không xem một metric “test passed = 1” là bằng chứng đầy đủ nếu chưa biết **test chạy trên snapshot nào**. Logs và test artifacts phải cung cấp liên kết ngược tới data version, run ID và policy/contract version.

### 3.3. Ví dụ sự kiện telemetry từ một job

JSON minh họa dưới đây có thể gửi đến collector hoặc evidence store, không phải một event schema chuẩn của nhà cung cấp:

~~~json
{
  "event_type": "STAGE_COMPLETED",
  "schema_version": "1.0",
  "pipeline_id": "order-sales-e2e",
  "environment": "prod",
  "stage": "silver",
  "asset_id": "lakehouse.prod.silver.order_events_clean",
  "run_id": "spark-run-704",
  "window_start_utc": "2026-12-16T10:00:00Z",
  "window_end_utc": "2026-12-16T11:00:00Z",
  "code_version": "git:example-commit",
  "input_snapshot": "bronze-120",
  "output_snapshot": "silver-157",
  "input_events": 9950,
  "duplicate_events": 170,
  "quarantined_events": 40,
  "accepted_events": 9740,
  "status": "passed",
  "quality_report_ref": "observability://runs/spark-run-704/quality",
  "occurred_at_utc": "2026-12-16T11:11:00Z",
  "recorded_at_utc": "2026-12-16T11:11:02Z"
}
~~~

Số đếm ở đây thuộc **một cửa sổ và một snapshot đã xác nhận**. Nếu job chạy lại, phải dùng định danh attempt/transaction và idempotency để tránh dashboard cộng hai lần số dòng của cùng một cửa sổ. Các định danh `example-...` mang tính minh họa.

### 3.4. Tương quan lỗi xuyên tầng

Để nhấp từ một ô đỏ trên dashboard đến nguyên nhân, cần nối được:

\[
\text{data product} \rightarrow \text{output snapshot}
\rightarrow \text{pipeline run} \rightarrow \text{input snapshot/offset}
\rightarrow \text{source}.
\]

Hãy lưu cả `pipeline_id` và `asset_id`, cùng `run_id`/span ID khi thực thi. Với job Spark nhiều task, một tracing span cho từng record thường quá tốn kém; dùng **span theo batch/stage**, metrics theo partition đã giới hạn cardinality và drill-down đến Spark UI/query ID khi cần.

## 4. Các chỉ số quan trọng và công thức đúng

### 4.1. Throughput, latency và backlog

**Throughput** là số đơn vị công việc qua một chặng trong một khoảng thời gian, ví dụ 10.000 event/phút. Với CDC, phân biệt số source transaction, CDC messages và số dòng được ghi sau merge: một transaction có thể tạo nhiều messages, và một row có thể được cập nhật nhiều lần.

**Backlog** là công việc chờ xử lý, ví dụ độ lệch offset giữa broker log và consumer group. Offset lag là **số record**, không tự động là số giây; quy đổi sang thời gian khi dùng thông tin timestamp/tốc độ phù hợp và vẫn phải thận trọng với burst traffic, partition lệch và idle topic.

**Processing latency** đo thời gian một stage xử lý; **queueing latency** là thời gian chờ; **end-to-end lag** là chênh lệch từ mốc nguồn đến nơi consumer nhìn thấy. Chỉ nhìn thời gian chạy Spark sẽ bỏ sót lúc event xếp hàng trong Kafka và lúc BI chưa refresh.

### 4.2. Freshness

Có hai phép đo thường cần cùng lúc:

- **Asset freshness:** độ tuổi của dữ liệu mới nhất được xác minh và có thể đọc, dựa trên mốc thời gian định nghĩa cho asset.
- **Delivery timeliness:** một cửa sổ dữ liệu đã đến hạn có được công bố trước deadline và qua quality gates hay không.

Ví dụ SLO “cửa sổ giờ H có trước H+20 phút” phải kiểm tra cả **snapshot đã commit** và **consumer visibility**. Một lần chạy Gold lúc 11:05 nhưng BI cache còn dữ liệu đến 10:00 vẫn có thể vi phạm.

Không áp dụng `now() - max(event_time)` một cách mù quáng cho nguồn ít traffic. Nếu cần theo dõi freshness hoạt động hệ thống, có thể dùng heartbeat/commit progress; nếu muốn kiểm tra dữ liệu kinh doanh, dùng kỳ vọng nguồn phát dữ liệu.

### 4.3. Completeness và reconciliation

Định nghĩa đơn giản, chỉ sử dụng khi cùng grain và cùng cửa sổ:

\[
\text{Completeness} =
\frac{\text{số khóa/event được quan sát ở đích}}
{\text{số khóa/event được kỳ vọng ở nguồn}} \times 100\%.
\]

Nhưng bảng Silver có thể **deduplicate** các sự kiện lặp, quarantine bản ghi sai hoặc cập nhật trạng thái hiện tại (CDC), còn Gold có thể **aggregate** nhiều event thành một dòng. Vì vậy:

\[
\text{source events}
- \text{missing/unarrived}
- \text{duplicates}
- \text{invalid/quarantine}
= \text{eligible events contributing to product}
\]

chỉ đúng trong trường hợp các nhóm đã được định nghĩa **loại trừ lẫn nhau** và không còn các nguyên nhân loại trừ khác. Nếu một event đồng thời bị trùng và sai schema, cần một thứ tự phân loại chuẩn hoặc đếm theo tập hợp để không trừ hai lần.

Số dòng Gold **không bằng** số sự kiện nguồn nếu Gold nhóm theo giờ/cửa hàng. Nên đo thêm **contributing event count** hoặc nguồn gốc tập khóa đầu vào cho mỗi lần build, kết hợp kiểm tra số liệu tổng hợp đúng quy tắc. Số tiền cũng cần phân biệt gross/net, hoàn tiền, hủy và cập nhật lại để tránh cộng sai.

### 4.4. Data quality và trạng thái chưa xác minh

| Chỉ số | Phép đo | Điều kiện đo |
| --- | --- | --- |
| Null-rate | Số row null ở cột bắt buộc / số row thuộc phạm vi | Có thống nhất cách xử lý missing field hay không |
| Duplicate-rate | Số bản ghi được xác định trùng / số record nhận | Cần khóa/sequence và quy tắc ưu tiên khi trùng |
| Quarantine-rate | Số record bị cách ly / số record đã phân loại | Cần reason code và khả năng replay |
| Test pass-rate | Số kiểm tra đạt / số kiểm tra đã thực thi | Không tính test **không chạy** là PASS |
| Referential-integrity gap | Số khóa thiếu tham chiếu sau cutoff / số khóa cần kiểm | Cần chờ dimension/event đến muộn |
| Reconciliation gap | Số event hoặc giá trị không giải thích được giữa các tầng | Phân biệt lỗi thật với dedup/filter hợp lệ |

Đối với một quality gate bắt buộc, trạng thái **UNKNOWN** (không lấy được artifact kiểm tra, timeout, collector lỗi) không đồng nghĩa **PASS**. Dashboard phải biểu diễn riêng `PASS`, `FAIL`, `PENDING` và `UNKNOWN`.

## 5. Ví dụ đối soát nguồn → Bronze → Silver → Gold

Chọn một cửa sổ đã chốt **10:00–11:00 UTC ngày 16/12/2026**. Dưới đây là số liệu **giả định** sau khi nguồn và pipeline đã qua khoảng chờ cho late arrival. **Quy ước quan trọng:** mỗi message được nguồn ghi vào manifest có một `source_event_id` duy nhất để đối soát truyền tải; hai message khác ID vẫn có thể mô tả **cùng một nghiệp vụ và cùng phiên bản cập nhật**, nên Spark có thể đánh dấu trùng theo **khóa nghiệp vụ + source version**. Nhờ tách hai loại khóa, 50 message ID chưa tới Bronze và 170 message trùng nghiệp vụ là hai nhóm khác nhau, không bị trừ hai lần.

| Mốc kiểm tra | Số event | Ý nghĩa |
| --- | ---: | --- |
| Source event manifest | 10.000 | Số event ID nguồn được kỳ vọng |
| Bronze nhận được | 9.950 | Có 50 event nguồn chưa xuất hiện trong Bronze |
| Spark xác định bản lặp | 170 | Bản ghi khác `source_event_id` nhưng trùng khóa sự kiện nghiệp vụ và phiên bản |
| Spark cách ly vì dữ liệu không hợp lệ | 40 | Không phát hành vào Silver hợp lệ |
| Silver nhận event hợp lệ | 9.740 | Đã loại 170 trùng và 40 lỗi khỏi 9.950 event |
| Gold input contributions | 9.740 | Số event hợp lệ được ghi nhận đã đóng góp vào phép tổng hợp |
| Gold rows | 28 | Số nhóm giờ/cửa hàng sau aggregation, **không phải** 9.740 dòng |

Các phép đối soát:

\[
9\,950-170-40=9\,740.
\]

\[
\text{Source}\rightarrow\text{Bronze gap}
= \frac{50}{10\,000}\times100\% = 0{,}5\%.
\]

\[
\text{Quarantine rate}
= \frac{40}{9\,950}\times100\%
\approx 0{,}402\%.
\]

Nếu mục tiêu completeness nguồn → Bronze là **99,9%** sau cutoff, thực tế **99,5%** nên **vi phạm**. Tuy nhiên, việc Silver có 9.740 event và Gold có 28 dòng không tự chứng minh mất thêm dữ liệu, vì đó là hệ quả đã giải thích của dedup, quarantine và aggregation.

### 5.1. Chỉ rõ cái gì “mất” và cái gì bị loại đúng chủ đích

- **50 source IDs chưa có ở Bronze**: có thể do connector lag, retry, offset commit sai hoặc thiếu bản ghi thực sự. Cần tra manifest/offset theo ID và thời hạn chờ; chưa kết luận “bị mất vĩnh viễn” nếu mới đang pending.
- **170 duplicate**: là kết quả dedup có chủ đích, cần công bố rule để tránh đếm trùng và ghi metric để phát hiện nguồn phát lặp bất thường.
- **40 quarantine**: là dữ liệu vi phạm quy tắc, không được làm biến mất khỏi hệ thống giám sát. Tạo backlog cần xử lý, owner và thời hạn; có thể ảnh hưởng completeness nghiệp vụ.
- **9.740 contributions vào Gold**: cần ghi attribution/count riêng khi build. Gold 28 dòng có thể đúng vì group-by theo cửa hàng và giờ.

### 5.2. Phép kiểm tra tìm event chưa đến Bronze

Giả sử nguồn có bảng **manifest ID** đáng tin cậy, chứa event IDs đã commit; truy vấn minh họa:

~~~sql
-- SQL minh họa; cú pháp tham số và cách đọc snapshot tùy engine.
-- Dữ liệu nguồn/đích phải cùng cửa sổ, cutoff và phiên bản đã chốt.
WITH expected AS (
  SELECT DISTINCT event_id
  FROM ops.source_event_manifest
  WHERE committed_at_utc >= :window_start_utc
    AND committed_at_utc <  :window_end_utc
),
observed AS (
  SELECT DISTINCT source_event_id AS event_id
  FROM lakehouse.prod.bronze.order_events
  WHERE source_committed_at_utc >= :window_start_utc
    AND source_committed_at_utc <  :window_end_utc
)
SELECT e.event_id
FROM expected AS e
LEFT JOIN observed AS b
  ON e.event_id = b.event_id
WHERE b.event_id IS NULL;
~~~

Truy vấn trả các ID chênh lệch để điều tra; **không đẩy toàn bộ ID vào metric labels hay dashboard công khai**. Với nguồn không có manifest đáng tin, chỉ so sánh count có thể bỏ sót trường hợp một event bị mất và event khác bị nhân đôi; lúc đó cần bổ sung source audit/offset/transaction ID có thể đối soát.

Đối với Bronze/Silver, dùng quy tắc phân loại loại trừ lẫn nhau và đối chiếu:

~~~sql
-- Một bản ghi điều khiển thống kê theo cửa sổ, không phải row Silver thực tế.
SELECT
  bronze_events,
  deduplicated_events,
  quarantined_events,
  accepted_silver_events,
  bronze_events
    - deduplicated_events
    - quarantined_events
    - accepted_silver_events AS unexplained_gap
FROM ops.pipeline_window_reconciliation
WHERE pipeline_id = 'order-sales-e2e'
  AND window_start_utc = TIMESTAMP '2026-12-16 10:00:00';
~~~

Kết quả mong đợi của ví dụ là `unexplained_gap = 0`. Đây là **bằng chứng tính nhất quán nội bộ** của Bronze → Silver, chưa giải quyết 50 event thiếu từ nguồn. Nếu logic quality/dedup thay đổi, phải cập nhật cả định nghĩa các counter và version của phép đối soát.

## 6. Thiết kế dashboard theo hành trình điều tra

### 6.1. Trang tổng quan cho sản phẩm

Người dùng dashboard cần trả lời được ba câu trong vài giây: **sản phẩm nào bị ảnh hưởng**, **vi phạm điều gì**, **đội nào cần hành động**. Một bố cục đề xuất:

~~~text
┌─────────────────────────────────────────────────────────────────┐
│ DATA PRODUCT: gold.hourly_order_sales  | owner | env | version    │
├─────────────────────────────────────────────────────────────────┤
│ Freshness      │ Delivery SLO   │ Completeness │ Quality gate    │
│ 12m            │ PASS / BREACH  │ 99.5%        │ PASS / FAIL     │
├─────────────────────────────────────────────────────────────────┤
│ Timeline: kỳ nào đến hạn, đã publish, đang late/correction?       │
├─────────────────────────────────────────────────────────────────┤
│ Source → Broker → Bronze → Silver → Gold → BI                     │
│ 10,000    ...     9,950    9,740    9,740 contrib.   snapshot ID │
├─────────────────────────────────────────────────────────────────┤
│ Alerts + số consumer ảnh hưởng + owner + link runbook            │
│ Drill-down: run ID | quality report | lineage | query | logs    │
└─────────────────────────────────────────────────────────────────┘
~~~

Đây là wireframe mô tả **thứ tự thông tin**, không phải giao diện hoàn chỉnh. Nhãn chính nên có `as_of`, timezone và trạng thái **UNKNOWN** khi mất telemetry. Không dùng màu xanh duy nhất để thể hiện “job chạy thành công” trong khi dữ liệu chưa được kiểm chứng.

| Panel trên trang tổng quan | Chỉ số/chi tiết | Quyết định hỗ trợ |
| --- | --- | --- |
| **Sản phẩm và cam kết** | Tên, owner, data contract, mục đích, lịch công bố, SLO | Có đúng sản phẩm và ngưỡng đang xem không? |
| **Freshness/timeliness** | Cửa sổ mới nhất đã xác minh, trễ so với deadline, BI-visible version | Có nên dùng dữ liệu cho báo cáo lúc này? |
| **Source-to-product funnel** | Expected, ingested, duplicate, quarantine, accepted, contributions | Thất thoát/loại dữ liệu xảy ra ở chặng nào? |
| **Quality health** | Kết quả dbt/Spark tests, schema drift, test chưa chạy | Dữ liệu đạt cam kết chất lượng không? |
| **Run & lineage** | Stage status, run ID, snapshot ID, upstream/downstream | Click ở đâu để tìm nguyên nhân? |
| **Consumer impact** | Dashboard/API đang dùng snapshot cũ, lần query thất bại, owner | Ai cần được thông báo? |

### 6.2. Trang chi tiết theo từng chặng

| Tầng | Biểu đồ/góc nhìn nên có | Drill-down phù hợp |
| --- | --- | --- |
| Nguồn/CDC | Source commit rate, connector heartbeat, transaction log offset | CDC connector status, source audit |
| Kafka/broker | Record in/out rate, consumer offset lag theo partition, retry/DLQ | Consumer group, partition, error class |
| Bronze | Thời điểm commit, số event ID nhận, parse failures, snapshot | Object/partition manifest, job ingest |
| Spark/Silver | Batch duration, input/output, skew, spill, duplicate/quarantine reasons | Spark UI, structured log, chất lượng per batch |
| dbt/Gold | Model run/test states, build duration, lineage, contribution count | dbt results, SQL/query history, model version |
| BI/API | Cache refresh, query errors/latency, phiên bản Gold đang phục vụ | Cache/log API, report owner, link product |

Đồ thị infrastructure (CPU, RAM, executor count) là **công cụ điều tra thứ cấp**: khi SLO freshness đỏ thì drill-down mới cần cho thấy liệu Spark thiếu tài nguyên hay Kafka lag. Không để quá nhiều đồ thị tài nguyên che khuất chỉ số sản phẩm.

### 6.3. Lineage thành công cụ điều hướng

Một lineage graph hữu ích cần hiển thị **trạng thái tại thời điểm chọn** (ví dụ từ 10:00–11:00), không chỉ danh sách asset từng liên kết trong quá khứ. Khi chọn node `gold.hourly_order_sales`, cần truy được:

- Snapshot Gold đang phục vụ và run dbt đã tạo snapshot đó.
- Những phiên bản Silver đầu vào và job Spark đã sinh chúng.
- Manifest/offset của nguồn liên quan đến cửa sổ đang kiểm tra.
- Consumer phụ thuộc và tình trạng cache/cutover.

Nếu lineage chưa đủ hoặc metadata quá cũ, phải gắn nhãn **lineage coverage chưa đầy đủ**, không tự giả định mọi đường phụ thuộc đều đã tìm thấy.

## 7. Hệ thống metrics, logs và traces: ví dụ triển khai

### 7.1. Danh mục metric tham khảo

| Metric giả định | Loại | Label có kiểm soát | Ý nghĩa |
| --- | --- | --- | --- |
| `de_pipeline_records_processed_total` | Counter | pipeline, stage, result, env | Tổng record xử lý theo loại kết quả |
| `de_pipeline_window_expected_events` | Gauge | pipeline, stage, env | Số event kỳ vọng theo cửa sổ mới nhất đã chốt |
| `de_pipeline_window_observed_events` | Gauge | pipeline, stage, env | Số event quan sát cùng cửa sổ |
| `de_pipeline_consumer_lag_records` | Gauge | pipeline, consumer_group, env | Offset lag theo consumer group |
| `de_data_product_latest_verified_window_end_seconds` | Gauge | product, env | Unix timestamp cuối kỳ nghiệp vụ đã verified |
| `de_data_product_visibility_lag_seconds` | Histogram | product, env | Phân phối độ trễ đến consumer cho event đã đối soát |
| `de_data_quality_test_failures_total` | Counter | asset_group, rule_class, env | Số lần kiểm tra không đạt |
| `de_pipeline_stage_last_success_timestamp_seconds` | Gauge | pipeline, stage, env | Lần stage thành công gần nhất |

Lưu ý: gauge dựa trên “cửa sổ gần nhất” có thể bị sai khi job backfill xuất bản dữ liệu cũ sau job realtime. Nên phát các observation theo **window ID trong evidence/event store**, sau đó metric exporter chỉ tổng hợp cửa sổ **đến hạn hiện hành**, có định nghĩa rõ. Với Prometheus, tránh label `window_id` hoặc partition động không giới hạn.

### 7.2. Truy vấn PromQL minh họa

Ví dụ tỷ lệ record bị quarantine trên record đã phân loại trong 15 phút:

~~~promql
sum(increase(de_pipeline_records_processed_total{
  pipeline="order-sales-e2e",stage="silver",result="quarantined"
}[15m]))
/
sum(increase(de_pipeline_records_processed_total{
  pipeline="order-sales-e2e",stage="silver",result=~"accepted|quarantined|duplicate"
}[15m]))
~~~

Đây là tỷ lệ từ **mức tăng của counter trong 15 phút**. Phép `increase` có thể nội suy khi các lần scrape không trùng thời điểm cửa sổ; muốn đối soát dữ liệu chốt chính xác, dùng count theo batch/window từ evidence store. Khi mẫu số bằng 0, không tự thay thành 1 để tô xanh dashboard: hãy hiển thị **NO DATA/INSUFFICIENT DATA** hoặc đánh giá nguồn có thực sự cần phát sinh sự kiện. Nếu mẫu số quá nhỏ, nên tránh kết luận tỷ lệ chỉ từ vài bản ghi.

Ví dụ P95 end-to-end lag từ histogram, nếu các bucket được cấu hình phù hợp:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, product) (
    rate(de_data_product_visibility_lag_seconds_bucket{
      product="gold.hourly_order_sales"
    }[1h])
  )
)
~~~

Với hệ thống histogram kiểu khác (native histogram), cách truy vấn sẽ khác. Và nếu 50 event bị mất thì latency histogram **chỉ chứa event đã quan sát**, nên luôn đặt cạnh completeness/deadline-breach.

Ví dụ kiểm tra đã lâu chưa có stage hoàn thành:

~~~promql
time()
- max(de_pipeline_stage_last_success_timestamp_seconds{
    pipeline="order-sales-e2e",stage="gold"
  })
~~~

Phép đo này phải gắn với **lịch vận hành**: job theo ngày không cần hoàn thành mỗi 5 phút; pipeline không có event không nhất thiết là lỗi. Không có series do telemetry outage cũng cần alert riêng, tránh biến thành “không có lỗi”.

### 7.3. Structured log có chủ đích

Một bản ghi lỗi tốt nên có:

~~~json
{
  "level": "ERROR",
  "pipeline_id": "order-sales-e2e",
  "stage": "bronze",
  "run_id": "ingest-run-701",
  "window_start_utc": "2026-12-16T10:00:00Z",
  "window_end_utc": "2026-12-16T11:00:00Z",
  "error_class": "SOURCE_BRONZE_RECONCILIATION_GAP",
  "expected_count": 10000,
  "observed_count": 9950,
  "unexplained_gap": 50,
  "source_manifest_ref": "audit://source/orders/2026-12-16T10",
  "bronze_snapshot_ref": "bronze-120",
  "owner": "orders-data-platform"
}
~~~

Không log payload đơn hàng, email hoặc token truy cập để minh họa lỗi. Nếu cần điều tra event IDs, dùng artifact bảo vệ quyền và thời hạn lưu cụ thể. Nên dùng `error_class` ổn định để tạo alert và phân nhóm, trong khi thông điệp lỗi tự do chỉ là thông tin bổ sung.

## 8. Cảnh báo, ownership và runbook

**Dashboard để quan sát; alert để thúc đẩy hành động.** Một alert nên có vấn đề, tác động, owner, mức ưu tiên, điều kiện dừng cảnh báo và đường dẫn đến dữ liệu/chặng cần điều tra.

| Tín hiệu | Quy tắc minh họa | Mức ưu tiên | Hành động đầu tiên |
| --- | --- | --- | --- |
| Gold/BI chưa có cửa sổ đã đến hạn | Quá deadline H+20 và không có snapshot verified | Cao khi ảnh hưởng báo cáo chính | Kiểm tra product release pointer → dbt → Silver |
| Source-to-Bronze completeness thấp | < 99,9% sau cutoff và sau thời gian chờ late arrival | Cao nếu gap không giải thích được | So manifest IDs và offset CDC |
| Quarantine tăng đột biến | Vượt baseline và ngưỡng owner phê duyệt | Trung bình/cao tùy trường dữ liệu | Xem reason code, xác định schema drift |
| Spark stage fail hoặc retry nhiều lần | Số lần lỗi tăng, freshness có nguy cơ vi phạm | Theo mức ảnh hưởng SLO | Spark UI/log, resource skew, input schema |
| BI query thành công nhưng cache stale | Query success; product version vẫn cũ | Cao nếu dashboard nghiệp vụ phụ thuộc | Xem BI refresh/release pointer |
| Collector ngừng phát tín hiệu | Không có telemetry trong khi nguồn/job vẫn hoạt động | Cao cho khả năng chẩn đoán | Kiểm tra collector, không kết luận sản phẩm khỏe |

Ngưỡng cần dựa trên **kỳ vọng hoạt động, baseline và SLO**, kết hợp cửa sổ duy trì để tránh cảnh báo nhiễu. Với SLO có error budget, có thể cảnh báo theo **burn rate** thay vì chỉ một điểm vượt ngưỡng. Không áp một ngưỡng duy nhất cho batch hằng ngày, streaming liên tục và nguồn có mùa vụ.

### 8.1. Tránh cảnh báo kép khi lỗi dây chuyền

Nếu nguồn mất kết nối, Bronze, Silver, Gold và BI có thể lần lượt đỏ. Gửi bốn cuộc gọi trực ban độc lập vừa nhiễu vừa làm chậm xử lý. Nên liên kết các alert với **upstream dependency và incident ID** để nhóm vận hành nhận một cảnh báo nguyên nhân có kèm danh sách sản phẩm bị ảnh hưởng.

Điều này **không có nghĩa tắt alert cho consumer impact**: đội sở hữu sản phẩm vẫn cần biết thời hạn ảnh hưởng, dữ liệu cuối cùng đang phục vụ và khi nào được kiểm chứng lại.

### 8.2. Runbook điều tra từ sản phẩm về nguồn

~~~mermaid
flowchart TD
    A["BI/Product SLO đỏ"] --> B{"Có verified Gold snapshot mới?"}
    B -->|Có| C["Kiểm tra BI cache/API và quyền đọc"]
    B -->|Không| D{"dbt model và quality gate đạt?"}
    D -->|Không| E["Kiểm tra SQL/test, schema, source refs"]
    D -->|Có| F["Kiểm tra publish pointer/release metadata"]
    E --> G{"Silver đủ và đúng freshness?"}
    G -->|Không| H["Spark logs, dedup, quarantine, watermark"]
    H --> I{"Bronze/ingest đủ nguồn?"}
    I -->|Không| J["Kafka lag, CDC offset, source manifest"]
    I -->|Có| K["Tìm lỗi transform hoặc contract"]
    G -->|Có| F
    C --> L["Khắc phục và verify consumer-visible version"]
    F --> L
    J --> L
    K --> L
~~~

Quy trình thực hành:

1. Chọn **một kỳ dữ liệu cụ thể** bị ảnh hưởng; ghi UTC window, giờ địa phương nếu dùng, product ID và expected deadline.
2. Xác định version hiện được consumer nhìn thấy; xem có vi phạm delivery/freshness hay dữ liệu đúng mà chỉ giao diện lỗi.
3. Từ output snapshot và lineage, tìm dbt run, Silver snapshot, Spark run và offset/manifest nguồn.
4. Đối soát counts theo **cùng grain và cửa sổ**, giải thích duplicate, invalid, late và downstream filters trước khi gọi là data loss.
5. Quyết định backfill/replay, sửa code/schema hoặc cập nhật BI cache tùy nguyên nhân; không rerun cả lịch sử nếu chỉ một giờ sai.
6. Kiểm chứng lại **trên bản đã publish và đường đọc của consumer**, cập nhật incident, owner và trạng thái SLO; thông báo phần dữ liệu còn đang chờ correction.

Một incident chưa được coi là phục hồi chỉ vì Spark job chuyển từ FAILED sang SUCCESS. Cần chứng minh data product đã đạt lại tiêu chí tại điểm tiêu thụ.

## 9. Backfill, late arrival và tính đúng của dashboard

### 9.1. Phân tách processing modes

Một pipeline có thể chạy cùng mã nhưng theo ba mục đích:

- **Realtime/regular**: ingest và công bố dữ liệu theo lịch thông thường.
- **Replay/backfill**: tái xử lý một khoảng dữ liệu lịch sử bằng input snapshot/version đã định.
- **Correction**: chỉnh sửa kết quả đã phát hành vì late events hoặc lỗi nghiệp vụ.

Telemetry cần đánh dấu `processing_mode`, `source_window`, `run_id`, `input_snapshot` và `output_snapshot`. Không để backfill tuần trước làm `latest_source_event_time` thụt lùi hoặc làm throughput thường ngày tăng ảo. Số đếm throughput nên phân loại theo mode, còn completeness của kỳ cụ thể cần tính theo **kết quả cuối sau dedup/idempotent correction**, không cộng tổng số lần xử lý.

### 9.2. Khi nào cửa sổ được coi là đã chốt?

Một cửa sổ sự kiện 10:00–11:00 có thể được:

1. Công bố **bản ban đầu** sau mốc 11:20 theo SLO.
2. Sửa sau khi có event đến muộn trong cửa sổ correction đã thỏa thuận.
3. Đánh dấu **final** khi hết correction window và không có exception cần xử lý.

Dashboard nên hiển thị `INITIAL_PUBLISHED`, `CORRECTED`, `FINAL`, `PARTIAL`, `FAILED` hoặc `UNKNOWN` cùng bản timestamp/snapshot. Nếu consumer sử dụng bản ban đầu, ghi rõ số liệu có thể thay đổi; nếu dùng bản final, có thể chờ lâu hơn và cần SLO riêng. Không trộn lẫn “đã công bố sớm” với “đã hoàn toàn cố định”.

### 9.3. Versioned output và quality gates

Khi backfill sửa Gold, chỉ cập nhật release pointer sau khi candidate snapshot qua:

- Schema/data-contract tests, tính duy nhất của khóa ở grain sản phẩm.
- Reconciliation theo số event hợp lệ **và** quy tắc aggregation tiền/trạng thái.
- So sánh delta trước/sau, đánh giá ảnh hưởng lên consumer và quality exceptions.
- Kiểm tra BI/API có thể nhìn thấy phiên bản mới, không có cache sai.

Nếu có hai writer chạy đồng thời, cần transactional/optimistic concurrency hoặc quy trình khóa/phân vùng để tránh backfill cũ ghi đè dữ liệu mới. Một dashboard tốt giúp nhìn được **phiên bản nào đang được công bố**, không chỉ thời điểm một job backfill kết thúc.

## 10. Lộ trình triển khai dashboard trong dự án DataOps

### Giai đoạn 1 — Xác định sản phẩm và đường đi

Chọn một data product có owner, consumer và SLO rõ ràng. Lập đồ thị nguồn → ingest → Bronze → Silver → Gold → BI, thống nhất asset ID, cửa sổ dữ liệu, event ID/khóa dedup và điểm cuối consumer visibility. Chỉ số đầu tiên nên là **latest verified product version** và **đúng/vi phạm deadline**, vì chúng gắn trực tiếp tác động đến người dùng.

### Giai đoạn 2 — Đo lường có kiểm chứng

Thu thập run/commit metadata từ orchestrator, Spark, dbt, storage, query engine, source audit. Chuẩn hóa schema telemetry và những counter có grain xác định; lưu snapshot/run refs ở event store để drill-down. Bổ sung checks nguồn ↔ Bronze, Bronze ↔ Silver, Silver contributions ↔ Gold và Gold ↔ BI. Không đánh dấu test chưa chạy là PASS.

### Giai đoạn 3 — Dashboard và alert

Xây trang tổng quan theo sản phẩm, các panel theo stage và link trực tiếp tới runbook, log, Spark UI, dbt test report và lineage. Định nghĩa alert theo SLO; phân biệt lỗi có tác động thực và tình trạng không có dữ liệu hợp lệ. Thiết lập ownership, escalation, maintenance schedule và kênh thông báo consumer.

### Giai đoạn 4 — Thực hành sự cố

Diễn tập connector tạm ngừng, Kafka lag, schema drift, test dbt fail, late events, BI cache không refresh và telemetry collector mất dữ liệu. Xác nhận dashboard không báo “xanh” sai, mỗi alert có đường hành động và đã giảm thời gian tìm nguyên nhân.

### Giai đoạn 5 — Vận hành và cải tiến

Định kỳ xem độ chính xác của SLO, alert noise, missing telemetry, high-cardinality metric cost, các phụ thuộc lineage chưa được đo và nhu cầu consumer. Có thể mở rộng sang error budget, dự báo độ trễ hoặc phát hiện anomaly, nhưng **không thay các ngưỡng minh bạch bằng mô hình khó giải thích** khi chưa có nền tảng đo ổn định.

## 11. Bộ tiêu chí chấp nhận dashboard

| Nhóm | Câu hỏi kiểm tra | Bằng chứng đạt |
| --- | --- | --- |
| Product SLO | Dashboard nói đúng phiên bản Gold mà BI đang đọc không? | Test bản Gold mới được publish nhưng BI cache chưa refresh |
| Scope & time | Các phép đo dùng cùng UTC window/cutoff và deadline không? | Test event sát ranh giới giờ, late arrivals |
| Source completeness | Có nguồn sự thật để so số event kỳ vọng với Bronze không? | Manifest/offset được đối soát, có ví dụ event thiếu |
| Transformation accounting | Dedup và quarantine có giải thích chênh lệch không? | Reconciliation 9.950 - 170 - 40 = 9.740 |
| Aggregation | Gold rows không bị so trực tiếp với raw events? | Panel ghi 28 rows, 9.740 contributions |
| Quality | Test không chạy có được hiển thị UNKNOWN? | Giả lập timeout ở dbt test hoặc collector |
| Drill-down | Một ô đỏ có mở được run, snapshot, error class và owner không? | Đi từ product → Gold → Silver → Bronze → source |
| Security | Dashboard/log có tránh đưa PII làm label và có phân quyền không? | Kiểm thử truy cập và kiểm tra label cardinality |
| Backfill | Replay không làm sai real-time freshness và throughput? | Chạy lại cửa sổ lịch sử trong sandbox |
| Incident | Người trực ban tìm được nguyên nhân, xác minh phục hồi tại consumer? | Kết quả diễn tập và cập nhật runbook |

## 12. Bài tập thực hành và gợi ý tự đối chiếu

### Đề bài

Một nhóm Data Engineering quản lý pipeline `orders-cdc → Kafka → bronze.order_events → Spark → silver.order_events_clean → dbt → gold.hourly_order_sales → BI`. Sản phẩm Gold phục vụ báo cáo doanh số theo giờ; khi cửa sổ H kết thúc, bản ban đầu phải hiển thị trên BI trước **H+20 phút**. Nhóm có source manifest chứa event IDs đã commit, đồng thời theo dõi Spark dedup, quarantine và đóng góp vào Gold.

Với cửa sổ **14:00–15:00 UTC ngày 16/12/2026**, số liệu giả định sau cutoff:

| Dữ kiện | Giá trị |
| --- | ---: |
| Source manifest | 12.000 event |
| Bronze received | 11.940 event |
| Spark duplicate | 90 event |
| Spark quarantine | 30 event |
| Silver accepted | 11.820 event |
| Gold contributions | 11.800 event |
| Gold rows | 32 nhóm tổng hợp |
| Gold published at | 15:12 UTC |
| BI visible at | 15:24 UTC |
| Source heartbeat | Healthy; source manifest đã chốt |
| dbt model job | SUCCESS, nhưng chưa đối soát 20 contributions thiếu |

Yêu cầu:

1. Tính **source-to-Bronze completeness**, số event còn thiếu ở nguồn → Bronze và tỷ lệ quarantine trên Bronze. Nêu rõ SLO completeness 99,9% có đạt không.
2. Đối soát Bronze → Silver; tìm chênh lệch **Silver → Gold contributions** và giải thích vì sao không so **11.820** với **32 Gold rows** để kết luận dữ liệu mất.
3. Xác định sản phẩm có đạt deadline **H+20** tại điểm BI hay không. Tách kết luận về dbt job, Gold commit và consumer visibility.
4. Thiết kế trang dashboard với ít nhất năm panel và một tuyến drill-down để điều tra 60 event chưa đến Bronze cùng 20 contributions chưa có ở Gold.
5. Đề xuất hai alert, mỗi alert có owner, hành động đầu tiên và điều kiện tắt sau khi đã kiểm chứng phục hồi. Nêu cách dashboard xử lý một đợt backfill của ngày hôm trước chạy đồng thời.

### Gợi ý tự đối chiếu

- Completeness nguồn → Bronze: `11.940 / 12.000 × 100% = 99,5%`, **không đạt** 99,9%; thiếu **60 event**. Quarantine-rate: `30 / 11.940 × 100% ≈ 0,2513%`. Nên truy source manifest IDs với Bronze IDs sau cutoff, không chỉ xem số lượng.
- Bronze → Silver khớp vì **11.940 - 90 - 30 = 11.820**. Silver → Gold còn **20 đóng góp chưa giải thích**; cần kiểm tra quy tắc lọc, window/grouping, version input và trạng thái correction trước khi khẳng định mất dữ liệu. Gold chỉ có **32 dòng** do aggregation.
- Deadline của cửa sổ 14:00–15:00 UTC là **15:20 UTC**. Gold commit lúc 15:12 là đúng hạn ở tầng Gold, nhưng BI chỉ thấy lúc **15:24**, muộn **4 phút** ở điểm consumer. `dbt SUCCESS` không đồng nghĩa product SLO đạt và cũng chưa giải quyết 20 contributions.
- Panel cần có phiên bản BI-visible, delivery SLO, expected/observed funnel, completeness/quality, source heartbeat/Kafka lag, dbt run/lineage và alert/owner. Drill-down từ BI snapshot → Gold model → Silver snapshot → Spark quality → Bronze/source manifest.
- Alert có thể là **consumer visibility quá deadline** (owner BI/platform) và **source-to-Bronze completeness dưới 99,9% sau cutoff** (owner ingest). Chỉ đóng khi đã xác minh bản BI hiện hành và các IDs/đợt sửa dữ liệu phù hợp; backfill phải gắn `processing_mode=backfill` và cửa sổ lịch sử riêng, không làm sai metric kỳ realtime.

## 13. Checklist trước khi đưa dashboard vào vận hành

1. Có thể xác định **source, các stage, product, consumer, owner, SLO và lịch** của một đường dữ liệu cụ thể?
2. Mọi KPI đều có **định nghĩa, đơn vị, grain, window, timezone, cutoff và nguồn đo**?
3. Có tách **event time**, **processing time**, **publish time** và **consumer-visible time**?
4. Có khả năng đối soát **expected → ingested → dedup/quarantine → accepted → contributed**, thay vì so số dòng không cùng grain?
5. Có phân biệt trạng thái **PASS, FAIL, PENDING, UNKNOWN** và không tự coi mất telemetry là thành công?
6. Có thể drill-down từ product SLO đỏ đến lineage, input/output snapshot, run logs, quality tests và nguồn?
7. Alert có ngưỡng hợp lý, người trực, tác động lên consumer, runbook và điều kiện xác nhận phục hồi?
8. Backfill, retry, late events, source quiet periods và BI cache có được đo đúng cách?
9. Telemetry có tránh PII, high-cardinality labels và được bảo vệ bởi quyền truy cập phù hợp?
10. Dashboard đã qua ít nhất một lần diễn tập lỗi đầu-cuối, bao gồm việc chứng minh kết quả ngay tại điểm đọc BI/API?

**Kết luận:** Thiết lập dashboard từ nguồn đến sản phẩm dữ liệu nghĩa là quan sát một **chuỗi cam kết có thể kiểm chứng**, không phải ghép các trạng thái job thành một trang. Khi có định danh tài sản, telemetry, quality checks, lineage, đối soát theo grain, thời điểm công bố và SLO tại consumer, đội Data Engineering mới biết dữ liệu **đã đến, đã đúng và đã sẵn sàng sử dụng**. Dashboard trở thành nền tảng để trực vận hành, khắc phục sự cố và cải tiến DataOps cho batch lẫn streaming.
