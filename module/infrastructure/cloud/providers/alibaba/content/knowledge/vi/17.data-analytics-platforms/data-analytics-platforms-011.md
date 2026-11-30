# Theo dõi SLA pipeline và chi phí xử lý dữ liệu trên Alibaba Cloud

> **Chương:** Nền tảng dữ liệu và phân tích  
> **Mô-đun:** `CLOUD_PROVIDERS_ALIBABA`  
> **Bối cảnh:** Xây dựng và vận hành hệ thống Java/Spring Boot trên Alibaba Cloud, với dữ liệu nghiệp vụ ở RDS, object trên OSS, pipeline tích hợp bằng DTS/DataWorks, xử lý trên EMR/Spark hoặc MaxCompute, metadata qua DLF và dữ liệu tổng hợp cho API/BI. Trọng tâm là **định nghĩa, đo lường và vận hành cam kết chất lượng cung cấp dữ liệu (SLA/SLO/SLI)** đồng thời **kiểm soát chi phí xử lý end-to-end**.

## 1. Vấn đề: pipeline báo thành công nhưng dashboard vẫn trễ

Một nền tảng thương mại điện tử có chuỗi xử lý:

1. Spring Boot `order-service` ghi giao dịch vào Alibaba Cloud RDS MySQL.
2. Job DTS/CDC hoặc ETL đưa sự kiện lên OSS Raw.
3. DataWorks điều phối Spark/EMR hoặc MaxCompute để làm sạch và tổng hợp.
4. Bảng được đăng ký/cập nhật metadata trong Data Lake Formation (DLF).
5. Báo cáo BI và API đọc doanh thu theo ngày từ tầng Serving/Gold.

Nhóm kinh doanh yêu cầu: **“Trước 08:00 mỗi ngày theo giờ Việt Nam, số liệu hôm qua phải đầy đủ, sai số trong giới hạn đã thống nhất và có thể xem được.”**

Nhưng lúc 07:55, màn hình DataWorks hiển thị *Success*, trong khi dashboard vẫn đang đọc partition cũ vì bước publish catalog lỗi. Một ngày khác, báo cáo xuất hiện đúng hạn nhưng không chứa các giao dịch đến muộn. Tháng sau, SLA vẫn đạt nhưng chi phí compute tăng gấp đôi do job chạy lại liên tục.

**Bài toán vận hành thực:** Không thể chỉ đếm job xanh. Cần kết hợp **freshness**, **completeness**, **correctness**, **availability**, **timeliness**, **recovery**, **cost** và **business impact** trên toàn đường đi của dữ liệu.

### 1.1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt SLA, SLO, SLI, OLA, error budget và chỉ số hiệu năng thông thường.
2. Viết data contract theo dataset, mốc thời gian, timezone, watermark, business owner và người nhận.
3. Đo độ trễ ingest/transform/publish, dữ liệu thiếu, duplicate, schema drift, availability và cost.
4. Thiết kế tracing/lineage/correlation ID xuyên RDS → DTS → OSS → DataWorks/EMR → DLF → BI.
5. Xây dựng dashboard và cảnh báo có ngưỡng thực tế, giảm false positives, theo dõi error budget.
6. Xử lý pipeline chậm, dữ liệu đến muộn, lỗi publish, backfill và phục hồi an toàn.
7. Giải thích các thành phần chi phí: dịch vụ ingest/compute, OSS storage/requests, scan, transfer, catalog/logging, backup và retry.
8. Tối ưu chi phí mà không làm giảm tính đúng đắn dữ liệu hoặc vi phạm SLA.
9. Hoàn thành lab đo SLI, phát hiện vi phạm, so sánh chi phí hai phương án và viết runbook.

**Lưu ý:** DataWorks, DTS, EMR, MaxCompute, DLF, Hologres, OSS, CloudMonitor, SLS và ARMS có nhiều phiên bản, billing models, Region và chức năng. **Tên menu, khả năng cảnh báo SLA, tích hợp metrics, mức giá và API phải đối chiếu tài liệu chính thức của sản phẩm đang dùng**. Các biểu mẫu và mã giả trong bài này là kiến trúc/hợp đồng thực hành, không tự khẳng định là cấu hình OpenAPI hợp lệ.

## 2. Kiến trúc tham chiếu và phạm vi đo

```mermaid
flowchart LR
    App["Spring Boot order-service"] --> RDS[("RDS MySQL\nOLTP truth")]
    RDS --> DTS["DTS / CDC\ncapture"]
    DTS --> Raw["OSS Raw\nappend + checkpoints"]
    Raw --> ETL["DataWorks orchestration\nEMR Spark / MaxCompute"]
    ETL --> Curated["OSS Silver\nvalidated dataset"]
    Curated --> Gold["Gold / serving tables"]
    Gold --> BI["BI dashboard / API"]
    DLF["DLF Catalog"] -. "Schema/partition metadata" .-> Curated
    DLF -. "Metadata for readers" .-> Gold
    Monitor["SLI monitor + CloudMonitor/SLS\nbilling + alerts"] -. "Collect events" .-> DTS
    Monitor -. "Job status/duration" .-> ETL
    Monitor -. "Publish/read checks" .-> Gold
    Monitor -. "Business verification" .-> BI
```

**Điểm đo quan trọng:** RDS transaction commit, CDC source position, object arrival on OSS, ETL job completion, data quality pass, table snapshot/partition publish, catalog visibility và thời điểm truy vấn downstream trả dữ liệu mới.

Không nhầm đường điều khiển với đường dữ liệu:

- **Control plane thành công:** scheduler đã chạy, job báo `Succeeded`.
- **Data plane sẵn sàng:** dữ liệu đúng đã được publish và engine đọc được.
- **Business outcome:** dashboard/API dùng đúng phiên dữ liệu, tính toán đúng và đủ theo contract.

### 2.1. Ví dụ contract của một dataset

```text
Dataset: commerce.daily_revenue
Business owner: Finance Analytics
Technical owner: Data Platform
Source of truth: RDS orders/payment ledger
Grain: business_date + currency + tenant_scope
Business day timezone: Asia/Ho_Chi_Minh
Delivery deadline: 08:00 daily on next calendar day
Freshness target: latest committed reporting partition by deadline
Completeness: >= 99.9% eligible records by agreed watermark
Correctness: reconciled net_revenue per finance rule
Availability: approved query endpoint serves valid dataset
Late data policy: corrections accepted up to 72 hours
Recovery objective: agreed with owners per severity
Cost budget: approved cost per day and per successful partition
```

Đây là **mẫu data contract**, không phải YAML hay schema do Alibaba Cloud áp đặt. Số 99,9% và 72 giờ là giả định cần được **thỏa thuận với nghiệp vụ**, không phải giá trị mặc định.

## 3. Phân biệt SLA, SLO, SLI, KPI và OLA

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **SLI** — Service Level Indicator | Số đo khách quan phản ánh mức phục vụ | Tỷ lệ ngày có dataset đúng trước 08:00 |
| **SLO** — Service Level Objective | Mục tiêu nội bộ của SLI trong một cửa sổ | ≥ 99% các kỳ giao dữ liệu đủ điều kiện |
| **SLA** — Service Level Agreement | Cam kết giữa bên cung cấp và bên sử dụng, có thể có hậu quả nếu vi phạm | Báo cáo tài chính sẵn sàng đúng hạn theo hợp đồng |
| **OLA** — Operational Level Agreement | Thỏa thuận hỗ trợ giữa các nhóm nội bộ | ETL nhận dữ liệu đầu vào trước 06:30 |
| **KPI** | Thước đo hoạt động/kinh doanh rộng hơn | Chi phí / triệu bản ghi hợp lệ, số pipelines |
| **Error budget** | Phần không đạt SLO có thể chấp nhận theo cửa sổ | 1 lần không đạt trên 100 kỳ khi SLO 99% |

SLA không nên được viết bằng một câu mơ hồ “DataWorks job thành công 99,9%” nếu người dùng cần **dataset có thể sử dụng**. Job success chỉ là một trong các signals.

### 3.1. Tính toán theo kỳ giao hàng

Một pipeline chạy 100 kỳ báo cáo trong cửa sổ:

- SLO: đúng hạn và đúng dữ liệu ≥ 99%.
- Số kỳ tối đa không đạt khi áp tỷ lệ toàn bộ cửa sổ: 1 kỳ.
- Nếu 2 kỳ thất bại: tỷ lệ thực = 98/100 = 98%, **không đạt**.

```text
delivery_sli = successful_eligible_deliveries / eligible_deliveries

Example:
  successful = 98
  eligible = 100
  delivery_sli = 98 / 100 = 98%
```

Nếu cửa sổ chỉ có 30 kỳ/ngày, **một kỳ thất bại** khiến tỷ lệ 29/30 ≈ 96,67%, thấp hơn SLO 99%. Không áp khái niệm error budget vào lượng mẫu nhỏ mà bỏ qua tính rời rạc.

### 3.2. Tính availability theo time buckets

Với một dịch vụ truy vấn dữ liệu liên tục, có thể đo availability bằng các **time buckets** đủ điều kiện, ví dụ 1 phút:

```text
availability_sli = good_1_minute_buckets / eligible_1_minute_buckets

SLO 99.5% trong 24 giờ:
  total = 24 × 60 = 1440 buckets
  tolerated bad duration ≈ 1440 × 0.005 = 7.2 phút
```

7,2 phút là cách diễn giải gần đúng theo tỷ lệ; nếu chỉ đếm bucket 1 phút với pass/fail, việc làm tròn cần được xác định trong SLO policy. **Không cộng SLA theo kỳ batch và SLA theo phút thành một con số** nếu mẫu số, tiêu chí và ý nghĩa khác nhau.

## 4. Chọn đúng đơn vị đo: run, partition, record và business result

Một pipeline có thể chạy nhiều lần cho một kỳ dữ liệu (retry, rerun, backfill). Chọn đơn vị đo sai sẽ tô hồng kết quả.

| Đơn vị | Dùng cho | Sai lầm thường gặp |
| --- | --- | --- |
| Scheduler run | Điều tra sự kiện vận hành | Retry nhiều lần làm denominator thay đổi |
| Dataset delivery | SLA người tiêu dùng | Không ghi đúng dữ liệu, chỉ tính job succeeded |
| Partition/time window | Freshness & completeness | Partition tồn tại nhưng chưa hoàn chỉnh |
| Business record | Correctness, duplicate, missing | Đếm các event trùng như bản ghi hợp lệ |
| Query response | Availability và serving latency | Một query “200 OK” nhưng dùng snapshot cũ |
| Byte/GB scanned | Cost efficiency | Dữ liệu scan giảm nhưng tiền tổng tăng do retries |
| Business value | Sai số doanh thu/tồn kho | Kiểm tra row count mà bỏ qua giá trị tiền |

**Khuyến nghị:** SLO báo cáo theo **kỳ giao dataset** (một business date có deadline), kết hợp SLI completeness/correctness. Job run metrics dùng để chẩn đoán và vận hành, không thay thế SLA nghiệp vụ.

### 4.1. Xác định eligible windows

Không đưa những kỳ chưa đến hạn hoặc ngày không chạy vào mẫu số theo cảm tính. Ví dụ pipeline chạy mỗi ngày, nhưng ngày lễ vẫn phải giao báo cáo hay không? Nếu bên sử dụng đồng ý chỉ giao ngày làm việc, phải mô tả lịch, timezone, cơ chế holiday calendar và các ngoại lệ trong contract.

## 5. SLA pipeline end-to-end: không thể chỉ đo một stage

Một chuỗi giả định:

```mermaid
sequenceDiagram
    participant DB as RDS
    participant CDC as DTS/CDC
    participant Lake as OSS Raw
    participant Job as EMR/Spark
    participant Meta as DLF/Publish
    participant BI as BI/API
    DB->>DB: Commit order event at T0
    DB->>CDC: Source change captured
    CDC->>Lake: Raw persisted at T1
    Lake->>Job: Scheduled transformation starts
    Job->>Lake: Curated/Gold written at T2
    Job->>Meta: Publish partition/snapshot at T3
    Meta->>BI: New version visible/readable at T4
    Note over DB,BI: User-facing freshness is measured at T4
```

Nếu ETL hoàn thành lúc 07:30 nhưng DLF metadata chưa cập nhật đến 09:00, pipeline **không đạt** giao hàng trước 08:00. Nếu catalog cập nhật trước file hoàn tất và người dùng đọc nửa dataset, cũng không đạt.

### 5.1. Dự trù độ trễ từng stage

```text
source_change_to_raw_latency = T1 - T0
raw_to_transform_latency     = T2 - T1
publish_latency              = T3 - T2
consumer_visibility_latency  = T4 - T3

end_to_end_freshness_lag     = T4 - T0
```

Tính toán trên một **event hoặc watermark đã xác định**, không cộng bừa latency p95 từng stage rồi cho là p95 end-to-end; percentile của tổng không bằng tổng các percentile riêng.

### 5.2. Định nghĩa “success” chặt chẽ

Một kỳ được coi là thành công khi đồng thời:

1. Source period đóng theo quy tắc watermark/lateness đã thỏa thuận.
2. Pipeline tạo output version/partition đúng kỳ.
3. Schema phù hợp contract và data quality checks pass.
4. Count/sum reconciliation đạt ngưỡng.
5. Output được publish nhất quán theo table format/manifest.
6. Metadata DLF và query engine nhìn thấy phiên bản đúng.
7. Approved consumer identity có thể đọc dữ liệu.
8. Hoàn tất **trước deadline** được quy định.

Đây là **hợp đồng logic của đội dữ liệu**; tổ chức có thể có tập điều kiện khác, nhưng phải định nghĩa và đo được.

## 6. Freshness: “mới đến đâu” có nhiều cách đo

**Freshness** có thể là:

- Độ trễ giữa source event time và lúc dữ liệu xuất hiện ở nơi phục vụ.
- Khoảng cách giữa thời điểm hiện tại và watermark cuối đã được xử lý/publish.
- Tuổi của version/partition mới nhất đã kiểm chứng.
- Tính đúng hạn của một batch theo business deadline.

### 6.1. Event time, ingestion time và processing time

| Thời điểm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Event time | Nghiệp vụ xảy ra lúc nào? | RDS commit/payment occurrence |
| Ingestion time | Khi nào hệ thống nhận event vào pipeline? | DTS/stream collector nhận |
| Processing time | Khi nào job transform event? | Spark batch xử lý |
| Publish time | Khi nào người dùng có thể thấy? | Gold table snapshot ready |
| Observation time | Khi nào hệ thống đo? | Monitor query kiểm tra dataset |

Nếu mobile/offline source gửi event trễ 2 giờ, pipeline có thể xử lý ngay khi nhận nhưng event time vẫn cũ. Cần chọn loại freshness theo yêu cầu người dùng.

### 6.2. Watermark không đồng nghĩa max timestamp

**Watermark** thường là một ranh giới event time mà hệ thống tin rằng dữ liệu trước đó đã được xử lý theo policy late arrivals, tùy engine. Một event có timestamp rất mới không chứng minh tất cả event cũ hơn đã tới.

Ví dụ:

```text
Events observed: 10:01, 10:04, 10:09
Maximum event time: 10:09
Watermark policy (lateness 5 min): roughly 10:04
```

Đây là minh họa trực giác. Thuật toán watermark của Spark Streaming, Flink hoặc pipeline batch có semantics khác nhau. Không tự lấy `MAX(event_time)` thay “đã đủ sự kiện” nếu nguồn có out-of-order delivery.

### 6.3. Timezone của ngày báo cáo

Báo cáo “doanh thu ngày 29/11 theo giờ Việt Nam” cần mốc `Asia/Ho_Chi_Minh`, không đồng nhất với ngày UTC.

```text
Business day: 2026-11-29 Asia/Ho_Chi_Minh
UTC start:    2026-11-28T17:00:00Z
UTC end:      2026-11-29T17:00:00Z (exclusive)
```

Định nghĩa business day và deadline riêng; ví dụ ngày 29/11 được yêu cầu giao **08:00 ngày 30/11 theo giờ Việt Nam**, tương đương `2026-11-30T01:00:00Z`. Đây là ví dụ thời điểm, không ngầm thay policy cho mọi tenant/Region.

Dùng `ZoneId`/IANA time zone cho các thị trường có DST; không lấy offset hiện tại để tính lại mọi ngày lịch sử.

## 7. Completeness, accuracy và correctness

Một job đúng hạn nhưng thiếu 2% đơn hàng có thể nghiêm trọng hơn job chậm vài phút. Cần đo riêng:

- **Completeness:** tỷ lệ bản ghi/đơn vị dữ liệu được cung cấp so với nguồn hợp lệ ở một cutoff nhất quán.
- **Uniqueness:** số bản ghi trùng theo business key sau dedup.
- **Validity:** tỷ lệ field/schema/range hợp lệ.
- **Consistency:** các bảng/tầng có cùng quan hệ nghiệp vụ không.
- **Accuracy:** giá trị đúng với nguồn tin cậy theo cách reconciliation đã thống nhất.
- **Timeliness:** publish đúng kỳ/hạn không.
- **Availability:** query và quyền đọc theo access contract có hoạt động không.

### 7.1. Mẫu số của completeness rất quan trọng

Giả sử 1.000 đơn trong RDS ở cutoff đã thống nhất, trong đó 20 đơn hủy. Dataset `paid_orders` chỉ được phép chứa 800 đơn `PAID` tại cùng cutoff. So completeness với tổng 1.000 sẽ sai; cần định nghĩa đối tượng eligible trước.

```text
completeness =
  distinct_eligible_business_keys_in_curated
  /
  distinct_eligible_business_keys_in_source_at_same_cutoff

Example:
  expected_paid_orders = 800
  delivered_unique_paid_orders = 796
  completeness = 796 / 800 = 99.5%
```

Số bản ghi nguồn cũng thay đổi liên tục do update/delete/refund. **Phải cố định checkpoint, snapshot, CDC offset hoặc watermark có thể tái lập** để mẫu số không dịch chuyển trong lúc đo.

### 7.2. Reconciliation tiền và số lượng

So sánh giữa RDS snapshot và Gold theo cùng semantics:

```sql
-- SQL khung minh họa; dùng trên engine thích hợp.
SELECT
    business_date,
    currency,
    COUNT(DISTINCT order_id) AS orders,
    SUM(net_amount) AS revenue
FROM commerce.orders_curated
WHERE business_date = '2026-11-29'
  AND status = 'PAID'
GROUP BY business_date, currency;
```

`net_amount` là trường theo hợp đồng nghiệp vụ; hoàn tiền, thuế, phí và tỷ giá có thể yêu cầu biểu thức khác. Không kết luận đã chính xác vì `COUNT(*)` bằng nhau nhưng tiền bị nhân đôi hoặc hoàn tiền bị bỏ qua.

### 7.3. Cảnh báo thiếu bản ghi khi nguồn chưa chốt

Nếu CDC đang trễ 20 phút, so với trạng thái RDS hiện tại sẽ thấy thiếu dù pipeline vẫn trong latency budget. Monitor nên ghi **cutoff nguồn được dùng** và so sánh **cùng một thời điểm logic**, sau đó đánh giá deadline chung.

## 8. Availability của dữ liệu và metadata

Có ít nhất bốn loại availability:

1. Scheduler/DataWorks/API quản lý job truy cập được.
2. Compute engine chạy và query hoàn tất.
3. DLF catalog trả đúng table/schema/partition.
4. Dữ liệu thật có thể được người dùng được cấp quyền đọc.

Sự cố DLF metadata API có thể làm một số engine không load được table ngay cả khi OSS còn đủ objects. Ngược lại, metadata còn nhưng OSS permission hết hiệu lực hoặc objects bị xóa khiến query fail.

### 8.1. Synthetic query từ đúng principal

Không chỉ kiểm tra bảng có tồn tại qua tài khoản administrator. Dùng một **read-only principal đại diện người dùng** (được cấp quyền hợp lệ) thực thi query nhỏ trên một partition đã publish:

```sql
SELECT COUNT(*) AS available_rows
FROM commerce_analytics.daily_revenue
WHERE business_date = '2026-11-29';
```

Câu query phải được điều chỉnh theo dialect engine, schema và partition thực; đọc 0 row có thể là thành công kỹ thuật nhưng **không** phải dữ liệu hợp lệ nếu kỳ đó đáng lẽ có giao dịch. Nên kết hợp kiểm tra version, manifest, reconciliation và dữ liệu thử.

## 9. Định nghĩa SLI/SLO thành data contract có thể máy đọc

```yaml
# HỢP ĐỒNG NỘI BỘ MINH HỌA, KHÔNG PHẢI YAML API DATAWORKS.
dataset: commerce.daily_revenue
environment: production
owner:
  technical: data-platform
  business: finance-analytics
schedule:
  frequency: daily
  business_zone: Asia/Ho_Chi_Minh
  data_period: previous_local_calendar_day
  publish_deadline: "08:00"
eligibility:
  calendar: all_calendar_days
  maintenance_exclusions: only_explicitly_approved
service_level_objectives:
  on_time_delivery_ratio: 0.99
  minimum_completeness: 0.999
  max_duplicate_business_keys: 0
  finance_reconciliation: "exact per approved rounding rule"
  availability_probe: "approved reader can query published version"
source_cutoff:
  policy: "defined CDC watermark / consistent snapshot"
late_data:
  allowed_window_hours: 72
  restatement_policy: versioned correction
alerting:
  warn_before_deadline_minutes: 30
  critical_at_deadline: true
ownership:
  escalation: data-oncall
  runbook: internal-owned-runbook
cost:
  daily_budget: approved-by-finance
  measurement: by_dataset_and_pipeline_run
```

Số liệu, tần suất, format và đường runbook cần được chủ sở hữu thỏa thuận. Chỉ đánh dấu trạng thái `ready` sau khi đạt tất cả cổng chất lượng theo policy. Đừng trộn một **cấu hình ví dụ** với API sản phẩm có thể dùng trực tiếp.

### 9.1. Version hợp đồng SLA

Khi thay deadline từ 08:00 sang 07:00 hoặc đổi business timezone, cần:

- Phê duyệt giữa business/data platform.
- Ghi version và effective date.
- Không hồi tố thời hạn mới lên những kỳ đã đóng trừ khi được đồng ý.
- Cập nhật job schedule, monitor logic và alert routing.
- Kiểm tra các dependent reports/BI consumers.

## 10. Thiết kế metadata theo từng pipeline run

Mỗi run cần có một identifier bất biến, kết nối với input/output và owner.

```text
pipeline_id
run_id
attempt_id
dataset_id
environment
code_version
configuration_version
source_snapshot_or_cdc_offset
source_cutoff_utc
data_period_start_utc
data_period_end_utc
job_started_at_utc
job_finished_at_utc
output_location_or_table_snapshot
publish_at_utc
consumer_visible_at_utc
row_count_input
row_count_output
distinct_business_keys
data_quality_status
delivery_status
compute_resource_usage
bytes_read_written
cost_allocation_tags
```

### 10.1. Run và attempt là hai đối tượng khác nhau

Một run `daily-revenue:2026-11-29` có thể có 3 attempts vì lỗi mạng/retry. SLA delivery chỉ có **một kết quả** cho ngày, còn cost phải tính cả **ba attempts**, kể cả những lần thất bại.

Không dùng `attempt_id` làm denominator của delivery SLI, vì pipeline thất bại nhiều lần sẽ tạo thêm attempts và làm ý nghĩa SLA biến dạng.

### 10.2. State machine minh họa

```mermaid
flowchart TD
    Planned["PLANNED"] --> Running["RUNNING"]
    Running --> Failed["FAILED / RETRYABLE"]
    Failed --> Running
    Running --> Validating["VALIDATING"]
    Validating --> Quarantine["QUALITY_REJECTED"]
    Validating --> Publish["PUBLISHING"]
    Publish --> Ready["READY\nversion committed + query verified"]
    Ready --> Restate["RESTATED\nlate correction"]
    Restate --> Ready
    Failed --> Incident["INCIDENT / MANUAL INTERVENTION"]
    Quarantine --> Incident
```

Các trạng thái trên là **mô hình nội bộ**; không khẳng định DataWorks/EMR/DLF có cùng enum trạng thái. Cần đồng bộ theo event của hệ thống và có cơ chế xử lý khi monitor/observer bị lỗi.

## 11. Quy trình công bố dữ liệu có gating

Một pipeline không nên ghi thẳng vào bảng Gold và báo thành công ngay khi tác vụ cuối cùng trả exit code 0.

**Luồng nên có:**

1. Ingest vào Raw với ID/cutoff và nguồn kiểm chứng.
2. Transform vào staging hoặc snapshot chưa công bố.
3. Validate schema, row count, uniqueness, totals, tenant boundaries.
4. Publish output **atomically theo table format nếu hỗ trợ**; với Parquet thường cần manifest/gating riêng.
5. Cập nhật partition/table metadata DLF hoặc catalog integration theo phiên bản.
6. Chờ/refresh query engine metadata khi cần.
7. Test dataset bằng approved query principal.
8. Ghi `READY` và `consumer_visible_at_utc`.
9. Phát event báo cáo sẵn sàng và cập nhật SLI.
10. Chỉ sau đó đánh giá deadline và gửi notification.

### 11.1. OSS object PUT thành công chưa có nghĩa có snapshot nhất quán

OSS là object storage; copy/delete/move nhiều object không phải một transaction trên toàn prefix. Nếu viết file vào thư mục final khi chưa xong, downstream có thể scan một phần dữ liệu. Với Iceberg/Hudi/Delta theo stack được hỗ trợ, sử dụng cơ chế commit/snapshot của table format; với plain Parquet, dùng manifest hoặc publish gating được thiết kế rõ.

### 11.2. Không tự đánh dấu Ready từ scheduler

Một task ETL có thể ghi exit code 0 trong khi post-processing DLF catalog update lỗi. Hãy có **consumer-facing verifier** riêng, đặc biệt cho báo cáo tài chính.

## 12. DataWorks: scheduler, dependency, quality và operations

Alibaba Cloud **DataWorks** có thể đóng vai trò điều phối và quản lý workflow dữ liệu tùy phiên bản, Region và edition. Khi dùng DataWorks, cần kiểm tra:

- Workflow/task schedule và dependency giữa các node.
- Lịch chạy so với business calendar/timezone.
- Khả năng timeout/retry/backfill và chính sách retry khi nguồn chưa sẵn.
- Data quality/monitoring/SLA/alerting features được edition hỗ trợ.
- Logs của node, chủ sở hữu, notification và API.
- Resource groups và chi phí thuộc từng nhóm.
- Permission isolation dev/staging/production.
- Hạn mức/concurrency khi chạy nhiều backfill.

**Không suy rằng một DataWorks “SLA rule” trong mọi edition tự đo sự đầy đủ và tính đúng đắn của business dataset.** Nếu có chức năng SLA management, cấu hình sao cho bao trùm consumer visibility và data quality thông qua checks/monitoring phù hợp; bổ sung external monitor nếu chưa có.

### 12.1. Lịch phụ thuộc mẫu

```text
01:30 VN  CDC checkpoint reviewed
02:00 VN  Raw batch cut-off + landing
03:00 VN  Silver transformation
04:30 VN  Gold aggregation
05:00 VN  Data quality/reconciliation
06:00 VN  Publish table/snapshot
06:15 VN  DLF/catalog read verification
07:30 VN  Near-deadline alert if not READY
08:00 VN  Business delivery deadline
```

Chỉ là kịch bản minh họa. Số giờ có thể không phù hợp volume thực. Lịch UTC của scheduler và lịch business `Asia/Ho_Chi_Minh` phải được chuyển đổi rõ; cron expression của một sản phẩm không mặc nhiên chạy theo giờ địa phương.

## 13. DTS/CDC: theo dõi source lag, backlog và replay

Với RDS → DTS/CDC:

- **Source capture lag:** chênh lệch giữa source commit/offset và vị trí CDC đã đọc.
- **Delivery lag:** CDC record mất bao lâu để nằm trong Raw/stream sink.
- **Backlog:** số bản ghi/bytes chờ xử lý.
- **Error/retry:** network, schema changes, permission và maintenance.
- **Checkpoint:** offset/position có thể khởi động lại mà không bỏ/gộp dữ liệu sai.
- **Late events:** event time có thể cũ dù vừa được ingest.
- **Duplicate events:** at-least-once khiến cần dedup/upsert dựa business keys.

Một job DTS báo `Running` không chứng minh lag = 0 hoặc mọi sự kiện đã tới Gold. Metrics cụ thể và API/event availability phụ thuộc loại DTS task và Region.

### 13.1. Source checkpoint quan trọng hơn max timestamp

Một bảng có event time lớn nhất gần `NOW()` vẫn có thể thiếu hàng nghìn bản ghi ở partition cũ. Để chứng minh completeness cần checkpoint nguồn, reconciliation theo range hoặc manifest/data-quality checks, không chỉ query `MAX(paid_at)`.

### 13.2. Nếu binlog/CDC retention không đủ

Nếu pipeline bị dừng lâu hơn retention log nguồn, không nên tự “resume từ vị trí mới nhất” rồi coi không mất dữ liệu. Cần backfill/snapshot/reconciliation có kiểm soát. Backfill dùng tài nguyên RDS và có thể ảnh hưởng OLTP; chọn read replica/cửa sổ/giới hạn truy vấn theo khả năng để không phá SLO ứng dụng.

## 14. EMR/Spark/MaxCompute: đo compute stage

Đối với xử lý dữ liệu, các nhóm số đo thường gồm:

| Nhóm | Ví dụ | Vì sao |
| --- | --- | --- |
| Duration | Total runtime, queue wait, stage duration | Xác định job chậm ở đâu |
| Compute | vCPU-hours, memory-hours, billed compute units tùy model | Cost và capacity |
| I/O | Bytes read/written, OSS GET/PUT/LIST | Scan và storage cost |
| Shuffle | Shuffle bytes/spill, skew, task stragglers | Spark efficiency |
| Files | File count/size, partition count, compaction ratio | Small-file problem |
| Data | Records input/output/rejected, duplicate keys | Chất lượng |
| Attempts | Failures, retries, reruns, speculation | Chi phí bị nhân |
| Resource wait | Scheduler queue, available worker capacity | Deadline risk |
| Version | Code/config/SQL hash, table snapshot | Reproduce |
| Downstream | Publish/reconciliation/catalog visibility | Consumer SLA |

**Bắt buộc xác định nguồn metric**: EMR Spark UI/event logs, DataWorks task logs, MaxCompute job details, CloudMonitor hoặc billing records. Không coi metric có cùng tên là cùng đơn vị giữa các engine.

### 14.1. Job chậm không chỉ vì thiếu CPU

Nguyên nhân có thể là:

- Nguồn RDS bị khóa/thiếu indexes.
- Data skew khiến một Spark task phải xử lý phần lớn dữ liệu.
- Quá nhiều tiny files làm driver/listing chậm.
- Shuffle spill/GC/serialization.
- OSS/network traffic cross-region.
- Quota/concurrency resource group.
- DLF metadata API delay.
- Data quality pass quá tốn thời gian.
- Một upstream chưa publish, job chờ dependency.

Đo **critical path**, không chỉ tổng số node/task trong DAG.

## 15. Critical path và budget thời gian

Một pipeline có nhiều tác vụ song song; SLA chốt theo **đường dài nhất ảnh hưởng publish**, không phải tổng duration của tất cả tasks.

```mermaid
flowchart LR
    Ingest["Ingest 40m"] --> Clean["Clean 65m"]
    Ingest --> Enrich["Enrich 30m"]
    Clean --> Join["Join 50m"]
    Enrich --> Join
    Join --> Quality["DQ 25m"]
    Quality --> Publish["Publish/verify 20m"]
```

Với DAG ví dụ, critical path là Ingest 40 + Clean 65 + Join 50 + DQ 25 + Publish 20 = **200 phút**. Path qua Enrich chỉ 165 phút nếu không có các ràng buộc khác. Dành buffer cho queue, retries, network và incidents; không lập lịch kết thúc đúng 08:00 mà không còn thời gian phục hồi.

### 15.1. Công thức kế hoạch deadline

```text
required_start_by =
  delivery_deadline
  - expected_critical_path_duration
  - retry_and_variance_buffer
  - verification_and_publish_buffer
```

Ví dụ deadline 08:00, critical path 200 phút, dự phòng 40 phút → bắt đầu muộn nhất khoảng 04:00 nếu mọi giả định đúng. Tốt hơn dùng percentile của duration từ dữ liệu lịch sử, không chỉ trung bình.

### 15.2. Near-deadline detection

Không đợi 08:01 mới báo:

- **Early warning:** predicted completion time vượt deadline trừ ngưỡng bảo vệ.
- **Critical:** deadline đến và dataset chưa `READY`.
- **Recovering:** quá hạn nhưng replay/backfill đang xử lý, cập nhật ETA có căn cứ.
- **Resolved:** consumer query xác nhận version đúng; không chỉ job restart thành công.

## 16. Thiết kế alert chính xác và giảm alert fatigue

| Signal | Warning | Critical | Owner |
| --- | --- | --- | --- |
| CDC source lag | Tăng liên tục / gần ngưỡng | Có nguy cơ lỡ cutoff | Ingestion |
| Raw not landed | Gần giờ ETL bắt đầu | Đã quá dependency deadline | Ingestion |
| Spark critical path | ETA vượt buffer | Không thể kịp publish theo dự báo | Data platform |
| DQ completeness | Giảm dưới threshold khi cutoff đã cố định | Không đủ dữ liệu publish | Dataset owner |
| Gold publish | Snapshot/catalog chưa visible | Quá 08:00 và không `READY` | Data on-call |
| Serving availability | Query failure tăng | Người dùng không đọc được | Engine/on-call |
| Cost per successful run | Tăng bất thường | Vượt budget/billing guardrail | Platform/FinOps |
| Retry/backfill | Attempts vượt baseline | Recursive retry storm, nguồn quá tải | Pipeline owner |

### 16.1. Alert semantics cần có

Một alert hữu ích nên chứa: dataset/run/date, deadline zone, signal/actual/threshold, stage chậm, last healthy run, source cutoff, owner, severity, link logs/metrics, runbook và cách kiểm tra dữ liệu đã publish.

Tránh gửi thông báo có raw PII hoặc cloud secret. Chỉ dùng identifiers opaque và đường link theo đúng quyền.

### 16.2. Không coi missing metric là healthy

Nếu monitor không nhận job status vì credential hết hạn, trạng thái `unknown` phải được coi là lỗi quan sát, không tự động PASS. Ghi last observation timestamp và monitor heartbeat.

### 16.3. Định nghĩa error budget và ưu tiên sự cố

Nếu SLO giao hàng là 99% trên 100 kỳ, đã lỡ 1 kỳ thì hết budget. Những thay đổi có nguy cơ cao (DDL, major version, thay mô hình partition) nên qua review chặt hơn. Khi đã cạn budget, cân nhắc ưu tiên reliability work thay vì thêm feature nhiều rủi ro, theo chính sách tổ chức.

## 17. Cảnh báo dự báo: ETA dựa trên lịch sử

Thay vì chỉ kiểm tra job có chạy chưa, ước tính:

```text
predicted_finish =
  current_time
  + estimated_remaining_critical_path
  + expected_publish_and_verification

deadline_margin = delivery_deadline - predicted_finish
```

Nếu `deadline_margin < 0`, pipeline có khả năng không đạt. Nhưng ước tính remaining duration phải xét bytes/records còn lại, queue time, file count, data skew và retry. **Không hứa ETA chính xác** nếu chỉ ngoại suy từ một run trước đó.

### 17.1. Dùng percentiles hợp lý

Dùng p90/p95/p99 stage duration hoặc phân phối lịch sử để có buffer. Tuy nhiên, tổng p95 từng stage không phải p95 toàn workflow; tốt hơn đo **actual end-to-end completion time** từng kỳ và phân tích critical path bằng traces/job events.

## 18. Theo dõi lineage và tác động khi SLA vi phạm

Lineage giúp trả lời: “Một task bị chậm sẽ làm dashboard nào sai?”

Ví dụ:

```text
RDS orders
  → DTS ingestion
  → OSS raw.orders_events
  → Spark silver.orders_curated
  → Gold daily_revenue
  → BI revenue dashboard
  → Spring Boot reporting API
```

Khi `silver.orders_curated` không đạt DQ, cần ngăn publication của `gold.daily_revenue`, hoặc cho phép dùng phiên bản trước **nếu contract cho phép stale** và hiển thị rõ as-of timestamp.

**Không mặc định DLF tự thu lineage cho mọi DataWorks/EMR/BI asset.** Nếu tích hợp tự động không hỗ trợ, lưu lineage qua job manifests/data contract hoặc công cụ governance được phê duyệt. Lineage phải gắn business owners, không chỉ graph các SQL tables.

## 19. Runbook khi pipeline lỡ deadline

### 19.1. Phân loại trước khi chữa

1. Ghi pipeline/dataset, business date, timezone, deadline và `run_id`.
2. Xác định consumer-visible snapshot gần nhất.
3. Xem stage đầu tiên có trạng thái delay/error.
4. Kiểm tra RDS/DTS source lag và cutoff.
5. Kiểm tra OSS Raw partition/file có đầy đủ chưa.
6. Kiểm tra DataWorks workflow dependency, retry, queue.
7. Kiểm tra Spark/MaxCompute query/job logs và resource contention.
8. Kiểm tra DQ results và dữ liệu quarantine.
9. Kiểm tra publish snapshot, DLF partition metadata, OSS access và query engine.
10. Ước lượng business impact: doanh thu/đơn hàng/tenant nào bị thiếu.

### 19.2. Ổn định người tiêu dùng

- Hiển thị rõ **last successful data version** hoặc timestamp.
- Nếu contract cho phép, phục vụ snapshot cũ kèm nhãn `stale`, không âm thầm trả như mới.
- Tạm ngừng báo cáo nhạy cảm nếu completeness/correctness không đạt.
- Gửi thông tin dựa trên ETA có căn cứ và phạm vi ảnh hưởng.
- Không sửa trực tiếp Gold rows bằng SQL thủ công mà không lưu audit và reconciliation.

### 19.3. Khôi phục pipeline

- Rerun từ checkpoint an toàn hoặc backfill theo khoảng thời gian được phê duyệt.
- Bảo đảm idempotent output: cùng `run_id/business_date` không nhân đôi rows hoặc overwrite bản hợp lệ ngoài ý muốn.
- Không quét lại toàn bộ RDS vào giờ cao điểm nếu có thể gây outage OLTP.
- Validate lại schema, count, unique keys, totals và tenant isolation.
- Publish phiên bản mới qua cơ chế atomic/manifest được hỗ trợ.
- Verify từ approved consumer identity.
- Ghi observed delivery lateness và cost của retry/backfill.

### 19.4. Postmortem

Phân biệt **trigger** (ví dụ RDS failover) với **root cause** (không có reconnect/backoff/capacity/monitor). Đề xuất hành động sửa tại nguồn, test chaos/restore và alert tuning. Không chỉnh SLO hồi tố để xóa sự cố.

## 20. Backfill và late data: đúng dữ liệu nhưng rất dễ tăng chi phí

Backfill là xử lý lại dữ liệu lịch sử vì:

- CDC mất một khoảng sự kiện.
- Schema/logic cũ có bug.
- Late-arriving events làm báo cáo thiếu.
- Business rule thay đổi hợp lệ.
- Dữ liệu đã publish không đạt quality.
- Partition metadata/file bị lỗi cần tái tạo.

### 20.1. Backfill phải có ranh giới

Trước khi chạy:

1. Chốt input period, source checkpoint và business correction policy.
2. Xác định output table/snapshot và downstream consumers.
3. Ước lượng bytes, partitions, compute hours và OSS requests.
4. Đặt concurrency, budget, quota và priority để không chặn batch ngày mới.
5. Chạy một partition mẫu, kiểm tra tính idempotent.
6. Có trạng thái `reprocessing` và data version cho BI/API.
7. Không ghi đè phiên bản gần nhất chỉ vì backfill hoàn thành muộn.

### 20.2. Chi phí của rerun

Một ngày có 1 run thành công sau 3 lần thất bại: delivery SLI có thể vẫn PASS nếu đúng hạn, nhưng cost của 4 attempts đều phát sinh. Do đó phải đo **cost per successful delivery**, retry count và data scanned per attempt.

### 20.3. SLA của sửa số liệu lịch sử

Nếu hợp đồng chấp nhận điều chỉnh số liệu trong 72 giờ, cần đánh dấu hai loại:

- **Initial on-time SLA:** phiên bản đầu có đủ điều kiện vào deadline không?
- **Correction SLA:** phát hiện late event lúc nào và cập nhật báo cáo cuối cùng trong bao lâu?

Không đổi ngày báo cáo đã giao mà không có change/version log; với tài chính, cần chính sách restatement và notification.

## 21. Mô hình chi phí xử lý end-to-end

```mermaid
flowchart TD
    Input["RDS / events"] --> Ingest["DTS/ingestion cost"]
    Ingest --> Store["OSS GET/PUT/LIST + storage"]
    Store --> Compute["EMR / Spark / MaxCompute\ncompute/scan cost"]
    Compute --> Publish["DLF metadata/catalog\nAPI/requests if billed"]
    Publish --> Serve["BI / SQL serving"]
    Logs["CloudMonitor / SLS / logs"] --> Total["Total data pipeline cost"]
    Ingest --> Total
    Store --> Total
    Compute --> Total
    Publish --> Total
    Serve --> Total
    DR["Backups / replicas / egress"] --> Total
```

Tổng chi phí phụ thuộc sản phẩm, instance/edition/Region, billable unit, storage tier, resource group, network path và retention. **Không có một công thức hóa đơn cố định áp chung cho mọi Alibaba Cloud analytics stack.**

### 21.1. Các nhóm chi phí

| Thành phần | Unit cần quan sát | Tác nhân tăng phí |
| --- | --- | --- |
| Data ingestion/DTS | Job duration, instance/spec, transfer theo model | CDC backlog, task chạy 24/7 |
| DataWorks orchestration/resource groups | Resource-time, nhóm tài nguyên hoặc pricing unit được cung cấp | Workflow retries, nhiều node đồng thời |
| EMR/Spark | Node/instance resource-time, CPU/memory, disk | Overprovision, idle cluster, skew |
| MaxCompute | Compute/query/scan/storage theo charging mode | Full scans, excessive recomputation |
| OSS | Stored bytes, GET/PUT/LIST, retrieval, egress | Small files, retention, cross-region |
| DLF/catalog | API/metadata storage/queries nếu sản phẩm tính phí | Crawl/partition listing quá thường xuyên |
| Hologres/serving | Compute/instance/scan/storage theo model | Dashboard refresh/query concurrency |
| Observability | Ingested logs, retention, metrics/traces | Verbose debug logs, unbounded labels |
| Backup/DR | Copies, snapshots, cross-region transfer | Giữ bản sao quá hạn |
| Security/KMS | Encryption operations và related services nếu billable | Tần suất đọc/ghi, key management |

Các cách tính phí và hạng mục trên là **danh mục phân tích**, không phải bảng giá hiện hành. Đọc billing và price calculator chính thức theo Region/edition tại thời điểm triển khai.

### 21.2. Cost attribution theo dataset/run

Mỗi chi phí nên truy về:

- Environment/project/owner.
- Pipeline/dataset.
- Run ID và attempt ID.
- Resource group/cluster/job/application tags.
- Time interval và source billable usage.
- Business partition hoặc data delivery version.

Với shared EMR cluster hoặc resource group, không thể tự chia hóa đơn chính xác chỉ bằng số jobs. Cần quy tắc phân bổ (resource usage time, slot/CPU, bytes scanned) và ghi mức sai số. Đừng vừa phân bổ full cluster cost cho mỗi job vừa cộng cluster cost một lần nữa.

## 22. Chỉ số hiệu quả chi phí: không chỉ tổng hóa đơn

| Chỉ số | Công thức khái niệm | Lưu ý |
| --- | --- | --- |
| Cost per successful delivery | Total pipeline cost / số kỳ dataset giao thành công | Bao gồm retry/failed attempts |
| Cost per million valid records | Total processing cost / valid records × 1.000.000 | Chỉ so workload tương đương |
| Cost per GiB processed | Cost / GiB input scan/processed | Không thể so xuyên pricing model tùy tiện |
| Retry amplification factor | Total attempt compute / successful baseline compute | Tách retry do lỗi và rerun hợp lệ |
| Scan amplification | Bytes scanned / output bytes hữu ích | Cần hiểu joins/aggregation |
| Storage amplification | All lake copies / logical retained dataset | Tính raw/silver/gold/backup |
| SLA cost efficiency | Đổi chi phí lấy phần SLO cải thiện | Phải định nghĩa SLO và risk |
| Pipeline utilization | Useful workload time / provisioned time | Idle capacity có thể cần cho deadline |

**Không dùng số “bản ghi” như proxy cost duy nhất:** một bản ghi JSON 10 KB chứa nested structures có thể đắt hơn bản ghi Parquet 100 byte; filter/joins cũng thay đổi compute.

## 23. Ví dụ dự toán resource-time có kiểm chứng

Giả sử lab có một job Spark xử lý **500 GiB dữ liệu đầu vào mỗi ngày** với **8 vCPU và 32 GiB RAM**, chạy **1,5 giờ** cho mỗi kỳ. Tháng giả định 30 ngày:

```text
Data input per 30 days:
  500 GiB/day × 30 = 15,000 GiB

Baseline compute per successful day:
  8 vCPU × 1.5 h = 12 vCPU-hours
  32 GiB × 1.5 h = 48 GiB-hours

Baseline compute in 30 days:
  360 vCPU-hours
  1,440 GiB-hours

If 2 failed full-duration retries in that period:
  extra = 2 × 12 = 24 vCPU-hours
  extra = 2 × 48 = 96 GiB-hours

Total including retries:
  384 vCPU-hours
  1,536 GiB-hours
```

Đây là **mức tiêu thụ tài nguyên giả định**, không phải số tiền Alibaba Cloud tính cho EMR. Giá thực có thể theo node type, instance hours, capacity units, compute/resource groups, billing granularity hoặc unit khác; phí lưu trữ, network, overhead/driver, reservation/discount và OSS requests chưa tính.

### 23.1. Không cộng nhầm vCPU-hours và GiB-hours như hai khoản bill độc lập

Nếu cluster tính giá theo một instance có cấu hình CPU/memory cố định, chi phí instance có thể đã bao gồm cả hai tài nguyên. Phân rã resource usage chỉ nhằm điều tra capacity; **không nhân hai đơn giá CPU/RAM rồi cộng vào hóa đơn node** nếu pricing model không làm vậy.

### 23.2. Chi phí trên một kỳ giao thành công

Giả sử tổng phí được phân bổ cho pipeline trong tháng là `C` và có 29 ngày đạt delivery, một ngày trễ:

```text
cost_per_successful_delivery = C / 29
on_time_delivery_sli = 29 / 30 ≈ 96.67%
```

Chi phí xử lý ngày trễ vẫn nằm trong `C`. Một tháng có 30 kỳ nhưng SLO 99% sẽ không đạt vì một lần trễ, dù chi phí thấp.

## 24. Phương pháp tối ưu chi phí theo bottleneck

Không có một “mẹo tiết kiệm” luôn hiệu quả. Cần so sánh trước/sau trên cùng output correctness và SLO.

### 24.1. Storage format và partition pruning

- Dùng Parquet/ORC cho dữ liệu phù hợp columnar.
- Partition theo filter phổ biến, tránh cardinality cực cao.
- Đảm bảo SQL filter trực tiếp cột partition (khi engine hỗ trợ).
- Kiểm tra query scan bytes và kế hoạch truy vấn, không chỉ nhìn độ dài SQL.
- Tránh đọc full table khi cần một ngày.

```sql
-- Một ví dụ Spark/SQL engine đọc bảng có partition dt:
SELECT currency, SUM(net_amount) AS revenue
FROM commerce_analytics.orders_curated
WHERE dt = '2026-11-29'
  AND status = 'PAID'
GROUP BY currency;
```

Nếu `dt` là UTC ingestion date nhưng báo cáo dùng business date tại Việt Nam, chỉ lọc `dt='2026-11-29'` có thể **thiếu event**. Tối ưu scan không được làm sai semantics; chọn partition strategy, time range và lookback phù hợp.

### 24.2. Small files và compaction

Hàng trăm nghìn file nhỏ gây overhead list/open/scheduler. Compaction có thể giảm requests và stage planning time nhưng tạo compute/IO, thêm output files tạm và có thể ảnh hưởng snapshot readers.

Chỉ compaction khi:

- Có chỉ số file count/sizes và query cost.
- Table format hỗ trợ publish/cleanup đúng semantics.
- Có headroom trong deadline.
- Có retention và không xóa snapshot đang được đọc.
- Tính cost of compaction so với tiết kiệm dài hạn.

### 24.3. Resource sizing và elasticity

- Chạy right-sizing qua CPU utilization, memory pressure, shuffle spill và queue time.
- Với ETL batch, điều chỉnh concurrency và tắt scale idle/cluster sau job theo khả năng sản phẩm.
- Dùng compute elasticity/serverless modes khi phù hợp workload và tính năng thật.
- Đặt max concurrency cho backfill để batch ngày mới không bị starvation.
- Không thu hẹp cluster đến mức job lỡ 08:00; so total cost bao gồm incident và rerun.

### 24.4. Incremental processing thay full recompute

Thay vì mỗi ngày đọc toàn bộ 3 năm dữ liệu, có thể cập nhật partition chịu ảnh hưởng bởi CDC/late events. Nhưng incremental model phải xử lý:

- Update/delete và dedup.
- Late events làm thay đổi partition cũ.
- Business logic changes yêu cầu backfill.
- Checkpoint và idempotent retries.
- State/manifest consistency giữa output và catalog.

Incremental processing giảm scan nếu implementation đúng; nếu không có reconciliation, nó dễ tạo **số liệu sai với chi phí thấp**.

### 24.5. Giảm observability cost có trách nhiệm

- Log structured events theo run/stage, không dump toàn bộ rows/PII.
- Sampling traces/logs khi hợp lý, **không** sample bỏ audit events bắt buộc.
- Có retention/metric cardinality limits.
- Dùng aggregate metrics, tránh label per-user/per-order gây nổ series.
- Giữ high-value business SLA measurements và data quality evidence.

## 25. Tối ưu lịch chạy và resource group

Nhiều job đồng thời có thể tạo queue và đẩy chi phí vì:

- Cluster overprovision để phục vụ một peak ngắn.
- Cạnh tranh CPU/IO/OSS throughput, khiến tất cả jobs chạy lâu.
- Retry cascade khi downstream chậm.
- RDS bị quét trong giờ OLTP cao điểm.
- Metadata/catalog API chịu request spike.

### 25.1. Bài toán điều phối

```text
Gold revenue deadline: 08:00 VN
Source capture must finish: before Gold cut-off
Silver dependency: paid orders + refunds + exchange rates
Compute capacity: finite
Priority: Gold finance > experimental analytics
Backfill concurrency: limited
```

Thiết kế critical-path-aware scheduling, dependency checks, priority và worker allocation. Nếu dùng DataWorks resource groups hoặc MaxCompute quotas, kiểm tra chính xác loại quyền và metric mà edition hỗ trợ.

### 25.2. Chi phí cơ hội khi batch trễ

Một pipeline giá 100 đơn vị tiền rẻ hơn nhưng trễ báo cáo tài chính có thể đắt hơn pipeline 120 đơn vị luôn đúng hạn. Do đó so **total cost of ownership** và business risk, không chỉ compute instance bill.

## 26. Dự báo chi phí và chống bill shock

Đặt ba cấp guardrail:

1. **Planning:** budget theo dataset/owner, dự toán scan bytes, run duration, retries và ngày backfill.
2. **Runtime:** giới hạn resource/concurrency/quota, timeout, checkpoint, retry policy, cost-aware approval.
3. **Post-run:** phân bổ billing, so với baseline, cảnh báo anomaly và review cost per successful dataset.

### 26.1. Ví dụ kiểm soát replay

```yaml
# Kế hoạch nội bộ minh họa, không phải API DataWorks/EMR.
backfill_request:
  dataset: commerce.daily_revenue
  period: ["2026-11-01", "2026-11-15"]
  reason: corrected-refund-rule
  estimated_input_gib: 7500
  maximum_concurrent_jobs: 2
  maximum_attempts_per_partition: 2
  require_approval_above_budget: true
  protect_daily_0800_sla: true
  output_mode: versioned-publish
  rollback: restore_previous_published_snapshot
  owner: data-platform
```

Nếu backfill cost vượt ngưỡng, đừng tự xóa dữ liệu hoặc bỏ quality checks để tiết kiệm. Tạm dừng sau checkpoint và có approval/priority changes.

### 26.2. Cost alert chưa chắc là stop switch

Billing dữ liệu có độ trễ; một cảnh báo ngân sách không nhất thiết dừng job tự động. Muốn guardrail cứng cần tự thiết kế/cấu hình quota/concurrency/job controls **được nền tảng hỗ trợ**, test trong môi trường không production và có quy định bảo vệ dữ liệu khi cancel.

## 27. Tách chi phí dự kiến và thực tế

Một bảng dashboard nên có:

| Cột | Ý nghĩa |
| --- | --- |
| `period` | Ngày/tháng báo cáo, timezone rõ |
| `owner` | Đơn vị chịu chi phí |
| `dataset_id` | Dataset được phân bổ |
| `run_id` | Kỳ xử lý |
| `attempt_count` | Số lần chạy gồm retries |
| `processing_input_gib` | Dữ liệu đọc |
| `compute_resource_time` | Tài nguyên/giờ theo model |
| `oss_request_count` | GET/PUT/LIST nếu lấy được |
| `published_version` | Snapshot/partition được giao |
| `delivery_sli_good` | Pass/fail theo contract |
| `allocated_cost` | Chi phí phân bổ |
| `cost_confidence` | Độ chính xác của phân bổ shared resources |

**Không kết luận “bill tăng vì Spark” từ correlation đơn giản.** Đối chiếu billing line items, resource group usage, data scanned, retries, change events và traffic cross-region.

### 27.1. Khi nào anomaly là hợp lệ?

- Bắt buộc backfill do bug correctness.
- Tăng dữ liệu 3 lần vì chiến dịch bán hàng.
- Thêm bảng phục vụ hợp đồng mới.
- Thử restore/DR định kỳ.
- Chuyển edition/Region và đơn giá thay đổi.

Cần phân biệt giá đơn vị, khối lượng workload và lỗi vận hành thay vì tự hạ quality threshold.

## 28. Kết hợp Spring Boot để công bố trạng thái dữ liệu

Trong kiến trúc microservices, một Spring Boot reporting API không nên tự quét nhiều TB dữ liệu mỗi request. Nó có thể đọc **manifest trạng thái** của dataset, rồi trả thông tin snapshot hiện hành cho người dùng.

### 28.1. JSON contract trả về người dùng

```json
{
  "dataset": "commerce.daily_revenue",
  "businessDate": "2026-11-29",
  "businessZone": "Asia/Ho_Chi_Minh",
  "status": "READY",
  "publishedVersion": "gold-revenue-20261129-v2",
  "sourceCutoffUtc": "2026-11-30T00:30:00Z",
  "consumerVisibleAtUtc": "2026-11-30T00:42:12Z",
  "deadlineUtc": "2026-11-30T01:00:00Z",
  "dataQuality": "PASS",
  "lateCorrectionsPending": false
}
```

Dữ liệu hoàn toàn giả định; không phải schema DLF/DataWorks API. Người dùng có thể hiển thị “Số liệu cập nhật đến ...” thay vì suy rằng request API 200 nghĩa dữ liệu mới nhất.

### 28.2. Spring Boot DTO minh họa

```java
import java.time.Instant;
import java.time.LocalDate;

public record DatasetDeliveryStatus(
        String dataset,
        LocalDate businessDate,
        String businessZone,
        String status,
        String publishedVersion,
        Instant sourceCutoffUtc,
        Instant consumerVisibleAtUtc,
        Instant deadlineUtc,
        String dataQuality) {

    public boolean onTimeAndReady() {
        return "READY".equals(status)
                && "PASS".equals(dataQuality)
                && consumerVisibleAtUtc != null
                && deadlineUtc != null
                && !consumerVisibleAtUtc.isAfter(deadlineUtc);
    }
}
```

Logic trên là **ví dụ nhỏ**, không thay đầy đủ SLA contract: chưa xét completeness, uniqueness, source reconciliation, eligibility hoặc late corrections. Đừng dùng DTO này làm bằng chứng duy nhất để thanh toán SLA với khách hàng.

### 28.3. Tránh rò rỉ thông tin nội bộ

API công khai không cần hiển thị OSS bucket private path, RAM principal, job logs, cost center hoặc raw customer data. Chỉ trả metadata đã được phép và kiểm tra tenant authorization. Endpoint dành cho operator có thể giàu chi tiết hơn nhưng phải kiểm soát quyền.

## 29. SQL mẫu: bảng audit các lần giao dữ liệu

Có thể lưu trạng thái điều phối vào RDS hay một kho metadata bền vững với transaction phù hợp. Ví dụ **MySQL lab**, không phải DLF schema:

```sql
CREATE TABLE pipeline_delivery_audit (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    dataset_id VARCHAR(200) NOT NULL,
    business_date DATE NOT NULL,
    contract_version VARCHAR(64) NOT NULL,
    run_id VARCHAR(128) NOT NULL,
    attempt_count INT NOT NULL,
    deadline_at_utc DATETIME(6) NOT NULL,
    source_cutoff_at_utc DATETIME(6),
    published_at_utc DATETIME(6),
    consumer_visible_at_utc DATETIME(6),
    delivery_status VARCHAR(32) NOT NULL,
    data_quality_status VARCHAR(32) NOT NULL,
    expected_records BIGINT,
    delivered_records BIGINT,
    UNIQUE KEY uk_dataset_period_contract
        (dataset_id, business_date, contract_version)
) CHARACTER SET utf8mb4;
```

**Giới hạn:** bảng cho một record theo dataset/date/contract version. Nếu cần lưu nhiều snapshots/corrections/attempts, dùng bảng event/attempt riêng và một bản summary hiện hành; không overwrite audit history. `DATETIME(6)` không tự mang time zone: quy ước *_utc phải được enforce qua code/session/driver tests.

### 29.1. Truy vấn tỷ lệ giao đúng hạn

```sql
-- Ví dụ MySQL trên audit summary đã được finalize.
SELECT
    COUNT(*) AS eligible_deliveries,
    SUM(CASE
        WHEN delivery_status = 'READY'
         AND data_quality_status = 'PASS'
         AND consumer_visible_at_utc <= deadline_at_utc
        THEN 1 ELSE 0
    END) AS on_time_deliveries
FROM pipeline_delivery_audit
WHERE dataset_id = 'commerce.daily_revenue'
  AND business_date >= '2026-11-01'
  AND business_date < '2026-12-01';
```

Sau đó SLI = `on_time_deliveries / eligible_deliveries`. Phải đảm bảo bảng chỉ gồm các kỳ **eligible và finalized**, không bỏ những ngày fail hoàn toàn chưa insert record. Nếu không tạo record `PLANNED` từ lịch kỳ vọng, phép tính trên có nguy cơ bỏ qua các kỳ không chạy và báo SLO quá đẹp.

### 29.2. Monitor cần calendar kỳ vọng

Khởi tạo records theo business calendar và contract trước deadline; vì như vậy khi pipeline không chạy, delivery vẫn được tính là fail. Một job không tạo event không có nghĩa ngày đó được phép biến mất khỏi mẫu số.

## 30. Metrics abstraction: chuẩn hóa trước khi gửi vào monitoring

Không nhất thiết mọi dịch vụ Alibaba Cloud có metric tên giống nhau. Chuẩn hóa ở tầng monitor nội bộ:

```text
pipeline_delivery_on_time{dataset,env} 0|1
pipeline_source_lag_seconds{pipeline,env}
pipeline_publish_lag_seconds{dataset,env}
pipeline_data_completeness_ratio{dataset,env}
pipeline_quality_failed_checks{dataset,env}
pipeline_run_attempts{pipeline,env}
pipeline_last_success_timestamp_seconds{dataset,env}
pipeline_cost_allocated{dataset,env,billing_period}
pipeline_input_bytes{pipeline,env}
pipeline_failed_run_count{pipeline,env}
```

Đây là **tên chỉ số do đội đề xuất**, không phải metrics mặc định của CloudMonitor/DataWorks. Khi hiện thực qua SLS queries, CloudMonitor custom metrics, ARMS/Prometheus hoặc hệ thống khác, cần kiểm tra supported ingestion, unit, dimensions, quotas và phí.

### 30.1. Cẩn thận cardinality

Không gắn `run_id`, `order_id`, email hoặc tenant tùy ý làm label Prometheus metric có lifetime dài: có thể sinh hàng triệu time series và tốn phí. Lưu run/attempt IDs chi tiết trong logs/audit table; metrics thường chỉ dùng dimensions cardinality có kiểm soát.

### 30.2. Chỉ số giá trị cuối không đủ

Nếu `pipeline_last_success_timestamp_seconds` vẫn là hôm qua, cảnh báo phải kiểm tra khoảng cách tới deadline, không đợi giá trị chuyển về 0. Tương tự, nếu không có metric mới vì job không chạy, monitor heartbeat phải phản ánh trạng thái unknown/failure.

## 31. Dashboard đề xuất cho data on-call

Một dashboard hiệu quả đặt **người nhận dữ liệu và SLA lên đầu**:

| Khu vực | Widget/chỉ số | Mục đích |
| --- | --- | --- |
| Delivery status | READY/NOT READY, as-of, deadline | Biết dataset nào đã giao |
| SLA trend | On-time delivery ratio 7/30/90 kỳ | Xu hướng reliability |
| Data quality | Completeness, duplicates, reconciliation | Chống “xanh nhưng sai” |
| Critical path | Stage durations, queue, retries | Tìm bottleneck |
| Freshness | Source cutoff, watermark, publish lag | Biết dữ liệu mới tới đâu |
| Serving | Query success, p95, permission errors | Kiểm tra người đọc thật |
| Incident | Open incidents, ETA, impacted datasets | Điều phối xử lý |
| Cost | Cost/run, cost/success, scan bytes, retry amplification | Phát hiện chi phí bất thường |
| Governance | Owner, contract version, schema drift, lineage | Giải thích số liệu |

### 31.1. Hai drill-down cần thiết

**Delivery→run:** chọn ngày trễ → xem stage, attempt, resource group, logs, DQ checks, publish metadata, consumer query.  
**Cost→resource:** chọn ngày tốn phí → xem retries, scanned bytes, cluster uptime, OSS requests, cross-region transfer, backfill reason.

Không đánh giá pipeline bằng dashboard duy nhất có “Success Count”; cần drill-down tới dữ liệu thực.

## 32. Lab 1 — Định nghĩa SLO và tính on-time delivery

**Môi trường:** học viên dùng dữ liệu synthetic, không cần can thiệp production. Có thể thực hiện bằng SQL ở MySQL lab hoặc bảng dữ liệu thử; mục tiêu kiểm chứng công thức và mẫu số.

### 32.1. Đề bài

Mười kỳ báo cáo liên tiếp (giả lập):

```text
Day   Deadline(VN)  Consumer-ready(VN)   DQ      Result
01    08:00         07:35                PASS    GOOD
02    08:00         07:58                PASS    GOOD
03    08:00         08:12                PASS    LATE
04    08:00         07:42                PASS    GOOD
05    08:00         07:50                FAIL    BAD_DATA
06    08:00         07:34                PASS    GOOD
07    08:00         missing              N/A     NO_DELIVERY
08    08:00         07:59                PASS    GOOD
09    08:00         07:48                PASS    GOOD
10    08:00         07:30                PASS    GOOD
```

Có **7 ngày GOOD trên 10**, tức SLI = 70%; ngày 03 trễ, ngày 05 dữ liệu không đạt DQ, ngày 07 không giao. Nếu thay denominator bằng 9 ngày “có run”, kết quả 7/9 ≈ 77,78% vẫn sai vì ngày không có run phải tính là fail trong lịch bắt buộc.

### 32.2. Tiêu chí hoàn thành

- Phân biệt delivery pass với job technical success.
- Tính đúng denominator theo business calendar.
- Xác định SLO 99% không đạt trong mẫu.
- Ghi lỗi DQ, late và no-delivery là ba nguyên nhân khác nhau.
- Đề xuất alert trước 08:00 và action cho từng nguyên nhân.
- Lưu contract version và timezone.

## 33. Lab 2 — Xây pipeline synthetic trên OSS, Spark và DLF

**Điều kiện:** Alibaba Cloud account/Region lab được cấp phép, bucket OSS private, một Spark/EMR hoặc engine tương thích, DLF metadata integration nếu available. Không dùng dữ liệu khách hàng.

### 33.1. Chuẩn bị data

Một dataset giả:

```json
{"order_id":"o-001","business_date":"2026-11-29","net_amount":"120000.00","currency":"VND","status":"PAID"}
{"order_id":"o-002","business_date":"2026-11-29","net_amount":"80000.00","currency":"VND","status":"PAID"}
{"order_id":"o-003","business_date":"2026-11-29","net_amount":"0.00","currency":"VND","status":"CANCELLED"}
```

Đây là **JSON Lines**, không phải một JSON array. Lưu ở Raw prefix của OSS lab qua đường dữ liệu được cấp quyền; không giả lập rằng đổi suffix thành `.parquet` tự chuyển định dạng.

### 33.2. PySpark ví dụ

```python
from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql import types as T

spark = SparkSession.builder.appName("revenue-sla-lab").getOrCreate()
spark.conf.set("spark.sql.session.timeZone", "UTC")

schema = T.StructType([
    T.StructField("order_id", T.StringType(), False),
    T.StructField("business_date", T.StringType(), False),
    T.StructField("net_amount", T.StringType(), False),
    T.StructField("currency", T.StringType(), False),
    T.StructField("status", T.StringType(), False),
])

rows = [
    ("o-001", "2026-11-29", "120000.00", "VND", "PAID"),
    ("o-002", "2026-11-29", "80000.00", "VND", "PAID"),
    ("o-003", "2026-11-29", "0.00", "VND", "CANCELLED"),
]

df = spark.createDataFrame(rows, schema)
typed = df.withColumn(
    "net_amount", F.col("net_amount").cast("decimal(18,2)"))

paid = typed.where(F.col("status") == "PAID")
revenue = paid.groupBy("business_date", "currency").agg(
    F.sum("net_amount").alias("net_revenue"),
    F.countDistinct("order_id").alias("paid_orders"))

revenue.show(truncate=False)
```

Kết quả với dữ liệu giả: **2 đơn PAID, tổng 200000.00 VND**. Code minh họa logic; muốn dùng OSS và DLF thật cần cấu hình connector, permissions, storage format và publish protocol tương thích. `show()` chỉ được dùng trong lab vì in dữ liệu ra stdout; production cần sink được bảo vệ.

### 33.3. Bổ sung SLA signals

1. Ghi `run_id` và `source_cutoff_utc`.
2. Tạo output staging với row count và sum.
3. Chạy test uniqueness và total reconciliation.
4. Publish một snapshot/partition theo định dạng hỗ trợ.
5. Đăng ký/cập nhật metadata DLF nếu cần.
6. Query bằng approved reader và ghi `consumer_visible_at_utc`.
7. So với deadline UTC đã được chuyển từ `Asia/Ho_Chi_Minh`.
8. Đặt một bản ghi synthetic lỗi schema để kiểm tra quarantine/DQ rejection.
9. Mô phỏng DLF metadata update bị trì hoãn và xác nhận delivery chưa PASS.
10. Dọn OSS prefix, compute resources, metadata test theo phê duyệt.

### 33.4. Kết quả cần nộp

Một delivery manifest gồm: dataset/run/version, source cutoff, expected/actual counts, DQ results, output location/snapshot, publish time, consumer visibility, deadline, SLA good/bad và estimated cost.

## 34. Lab 3 — Phát hiện critical path và lỡ deadline

**Kịch bản giả:** có DAG:

```text
Raw capture: 40m
Clean:       65m
Enrich:      30m (parallel with Clean)
Join:        50m (waits for Clean and Enrich)
DQ:          25m
Publish:     20m
```

Học viên:

1. Vẽ DAG và tìm critical path 200 phút.
2. Giả định job bắt đầu 04:30, deadline 08:00 → còn 210 phút; chỉ có 10 phút buffer.
3. Giả định Join chậm thêm 20 phút → dự kiến hoàn thành 08:10, trễ deadline.
4. Thiết kế warning lúc ETA vượt 08:00, không chờ job fail.
5. Đề xuất thay đổi: pre-start sớm hơn, giảm data skew, xử lý incremental hoặc thêm capacity nếu hiệu quả.
6. Ghi lại chi phí gia tăng nếu tăng compute.
7. Chứng minh cải thiện bằng run history và data quality, không chỉ bằng ETA giả định.

## 35. Lab 4 — Tính chi phí và lựa chọn phương án xử lý

Giả sử hai cấu hình Spark lab, tất cả số tiền **đơn vị giả định** để so sánh chứ không phải giá Alibaba Cloud:

| Phương án | Tài nguyên | Thời gian/run | Chi phí giả định/run | Đạt deadline? |
| --- | --- | --- | --- | --- |
| A | 4 vCPU, 16 GiB | 3 giờ | 60 units | Có nếu bắt đầu đủ sớm |
| B | 8 vCPU, 32 GiB | 1,5 giờ | 80 units | Có, buffer lớn hơn |
| C | 16 vCPU, 64 GiB | 1,2 giờ | 140 units | Có, nhưng hiệu quả giảm |

Yêu cầu:

1. Đặt thêm queue/publish/DQ buffers và so với deadline thực.
2. Tính monthly cost nếu 30 kỳ/tháng và có 2 full reruns.
3. Tính cost per successful delivery với giả định tỷ lệ pass khác nhau.
4. Xem khi A có khả năng lỡ SLA vì 3h và không còn buffer, có đáng trả 20 units để dùng B?
5. Nếu B có 10% runs bị skew, ước lượng chi phí retries và tối ưu skew.
6. Tách cost cố định của resource group khỏi job-level billing nếu shared cluster.
7. Chọn phương án bằng **cost + SLO + recovery risk**.
8. Ghi lại assumptions; không đưa những unit giả định vào bảng chi phí thật của Alibaba Cloud.

### 35.1. Tính thử khi có 32 full attempts

```text
A: 32 × 60 = 1,920 assumed units
B: 32 × 80 = 2,560 assumed units
C: 32 × 140 = 4,480 assumed units
```

Số trên **chưa tính** OSS request/storage, DTS, DLF, BI, SLS, KMS, transfer, reserved compute hoặc sự khác biệt billing granularity. Mục tiêu là cho thấy tối ưu chi phí dựa trên kết quả end-to-end, không tự suy rằng cấu hình chậm hơn luôn tốt hơn.

## 36. Lab 5 — Incident response, backfill và cost guardrail

**Chỉ trên môi trường test:**

1. Tạo ngày báo cáo synthetic với 1.000 events và 20 events đến muộn.
2. Công bố Gold đúng hạn từ 980 events hợp lệ theo cutoff đã ghi.
3. Mô phỏng bổ sung 20 events sau cutoff; xác định policy có tính đó là lỗi SLA ban đầu hay nằm trong late-correction window.
4. Chạy backfill một partition với `run_id` mới nhưng business date cũ.
5. Đảm bảo kết quả không nhân đôi 980 rows ban đầu.
6. Ghi correction version và consumer-visible timestamp mới.
7. Tạo một retry giả và xác nhận **cost vẫn cộng attempt lỗi**.
8. Đặt max concurrent backfills để không tranh resource với daily 08:00 job.
9. Kiểm tra monitor dùng version mới nhưng giữ lịch sử initial SLA.
10. Viết mini-postmortem: root cause, affected datasets, RPO/RTO nếu liên quan, SLO, cost delta.

## 37. Ma trận nghiệm thu production

| Tiêu chí | Bằng chứng |
| --- | --- |
| SLA có chủ | Business owner và technical owner ký xác nhận |
| SLI hợp lệ | Numerator/denominator, eligibility, timezone, window |
| Deadline đúng | Thời điểm UTC đã chuyển từ business zone |
| Data completeness | Đối chiếu nguồn theo cùng checkpoint/cutoff |
| Data correctness | Totals, uniqueness, null checks, currency/refund |
| Consumer availability | Query thử từ approved identity |
| Publish integrity | Version/snapshot/manifest, không đọc dữ liệu dở |
| Metadata freshness | DLF partition/table visible theo engine |
| Lineage | RDS → Raw → Silver → Gold → BI |
| Alerting | Cảnh báo trước deadline và critical khi vượt hạn |
| Recovery | Rerun/backfill idempotent, có rollback |
| Audit | Run/attempt, config/code hash, approvals |
| Cost attribution | Dataset owner, attempt usage, allocated cost |
| Cost efficiency | Cost per success/record/scan, retry amplification |
| Guardrail | Max concurrency, quotas, budget anomaly alerts |
| Security | RAM/OSS/engine least privilege, PII redaction |
| Disaster recovery | Checkpoint, OSS/table/metadata recovery tests |
| Cleanup | Không còn test jobs/OSS objects/resource group tính phí |

## 38. Checklist triển khai vận hành

- [ ] Mỗi dataset quan trọng có định nghĩa business-ready rõ ràng, không chỉ job succeeded.
- [ ] SLA/SLO/SLI được phân biệt, có owner, timezone và sample window.
- [ ] Eligible calendar được khai báo, ngày không chạy không bị bỏ khỏi denominator.
- [ ] Source cutoff/CDC offset và late data policy rõ.
- [ ] Có đo source→raw→transform→publish→consumer visibility.
- [ ] Không đo freshness chỉ bằng `MAX(event_time)`.
- [ ] Completeness/reconciliation cùng cutoff và business semantics.
- [ ] Duplicate keys và refund/foreign currency logic được kiểm tra.
- [ ] Publish data và DLF/engine metadata phối hợp nhất quán.
- [ ] Consumer query probe không dùng quyền admin thay cho user.
- [ ] Schema evolution có contract/version, tests, lineage và rollback.
- [ ] Metrics có dimensions/units/retention và cardinality phù hợp.
- [ ] Alert warning trước deadline, critical khi not-ready, monitor heartbeat.
- [ ] Cảnh báo không bị tắt chỉ vì thiếu metric.
- [ ] Có runbook khi CDC lag, Spark skew, quality fail, partition stale, permission denied.
- [ ] Backfill có concurrency cap, approvals, checkpoint/idempotency.
- [ ] Không overwrite lịch sử publication/SLA khi sửa dữ liệu trễ.
- [ ] Tính chi phí ingest, compute, OSS, DLF/catalog, BI, observability, network và DR.
- [ ] Retry và failed attempts được phân bổ vào chi phí đúng.
- [ ] Shared compute cost allocation không double-count.
- [ ] Query scan, small files và partition design được đo trước khi tối ưu.
- [ ] Có cost per successful delivery và resource utilization dashboards.
- [ ] Không hạ chất lượng/sự đầy đủ dữ liệu để làm hóa đơn giảm.
- [ ] Tách staging/prod và không dùng tài khoản root để monitor/deploy.
- [ ] Có đánh giá security và data residency với OSS, RAM/KMS và logs.
- [ ] Có audit cho thay đổi deadline, business metric, pipeline và DQ thresholds.
- [ ] Định kỳ test recovery metadata/OSS/checkpoints và SLO after failover.
- [ ] Có owner chịu trách nhiệm dữ liệu khi pipeline chậm, không chỉ ops server.

## 39. Câu hỏi ôn tập

1. SLA, SLO, SLI và OLA khác nhau ở điểm nào?
2. Vì sao DataWorks job `Succeeded` không đồng nghĩa dataset `READY`?
3. Tại sao đếm attempts làm mẫu số delivery SLI có thể sai?
4. Một pipeline không chạy hôm nay có nên bị bỏ khỏi SLA denominator?
5. Khác biệt giữa event time, ingestion time và publish time?
6. Watermark khác `MAX(event_time)` như thế nào?
7. Vì sao report ngày Việt Nam cần chuyển UTC bounds chính xác?
8. Completeness phải so với nguồn ở cutoff nào?
9. Trong doanh thu, row count đúng nhưng monetary sum sai có được PASS không?
10. Consumer-visible time khác job finish time ở đâu?
11. DLF metadata có thể làm pipeline lỡ deadline dù OSS files đã đủ không?
12. Vì sao OSS object publish nhiều file không tự là transaction atomic?
13. Một SLA theo kỳ batch khác availability SLA theo minute bucket thế nào?
14. Error budget có ý nghĩa gì với cửa sổ 30 kỳ mà SLO 99%?
15. Predicted completion ETA có thể cảnh báo sớm ra sao?
16. Tại sao p95 của end-to-end latency không bằng tổng p95 từng stage?
17. Data lineage giúp xác định blast radius của sự cố như thế nào?
18. Một backfill có thể tạo duplicate dữ liệu hay không?
19. Vì sao late corrections nên có SLA riêng?
20. Cost per successful delivery được tính thế nào khi có failed runs?
21. Giữa CPU-hours và instance-hours, có nguy cơ double billing trong spreadsheet dự toán không?
22. Vì sao tăng cluster size không luôn giảm total cost?
23. Small-file problem ảnh hưởng latency và OSS request cost thế nào?
24. Incremental ETL khi nào tiết kiệm và khi nào gây sai số?
25. Vì sao không dùng per-order label trong Prometheus?
26. Một budget alert có tự dừng DataWorks job không?
27. Security/OSS permissions có thể làm consumer query fail dù DLF table tồn tại không?
28. Vì sao cùng một SLO 99% nhưng một lần trễ trên 30 kỳ đã đủ không đạt?
29. Khi dataset lỗi completeness, có nên âm thầm phục vụ bản hôm qua không?
30. Sau khi thay rule refund, cần những bước nào để backfill mà không phá số liệu đã publish?

## 40. Đồ án tổng hợp: điều hành SLA và FinOps cho nền tảng dữ liệu

**Bối cảnh:** ứng dụng Java/Spring Boot chạy trên Alibaba Cloud ACK hoặc SAE, giao dịch tại RDS, hóa đơn trên OSS, DTS/CDC nạp vào Raw, DataWorks điều phối Spark/EMR/MaxCompute, DLF quản lý catalog và báo cáo tại Gold/BI.

Yêu cầu business: dashboard doanh thu hôm trước phải sẵn sàng trước **08:00 Asia/Ho_Chi_Minh**, cho phép late corrections trong 72 giờ, tổng chi phí xử lý theo ngân sách và không ảnh hưởng OLTP.

**Nhiệm vụ:**

1. Xây data contract có owner, timezone, cutoff, deadline, completeness, correctness, access control.
2. Vẽ DAG stages và critical path, tính earliest safe start.
3. Chọn SLI/SLO cho data delivery, quality và query availability riêng.
4. Thiết kế audit schema với `run_id`, `attempt_id`, partition, watermark và output version.
5. Tạo synthetic events, Spark transform và published manifest.
6. Viết SQL tính on-time delivery từ đầy đủ eligible calendar, không bỏ ngày fail.
7. Tạo data quality checks với unique business keys, totals và late event handling.
8. Kiểm tra DLF table/partition visibility từ approved consumer identity.
9. Thiết kế dashboard 7/30/90 kỳ và near-deadline alert.
10. Tạo runbook xử lý CDC lag, Spark skew và metadata publish fail.
11. Thiết kế idempotent backfill có concurrency/budget limit.
12. Ước lượng OSS GET/PUT/LIST, storage, compute, retries, logging và cross-region charges.
13. So sánh ít nhất hai compute configurations theo cost/SLO/risks.
14. Chứng minh từng thay đổi tối ưu không làm sai dữ liệu hoặc vi phạm SLA.
15. Viết kế hoạch DR nếu mất metadata catalog, OSS partition hoặc CDC checkpoint.

**Đầu ra:** sơ đồ kiến trúc, data contract, event/audit model, bảng SLI/SLO, bảng metric/alert, nhật ký thử nghiệm, reconciliation query, kịch bản backfill và mô hình chi phí có assumptions.

**Tiêu chí đạt:** pipeline được coi đạt khi dữ liệu thật sự sẵn sàng cho consumer **đúng, đủ, đúng hạn, đúng quyền**; các khoản xử lý/rerun có thể truy chi phí về dataset và owner; khi thất bại có observability, ứng cứu và khôi phục có kiểm chứng.

## 41. Tài liệu chính thức cần đối chiếu trước khi áp dụng

Tra tài liệu đúng **sản phẩm, phiên bản/edition, Region và pricing model**:

- **Alibaba Cloud DataWorks:** workflow orchestration, scheduling/dependencies, monitoring/alerts, data quality, SLA management nếu edition hỗ trợ, resource groups và billing.
- **Alibaba Cloud Data Transmission Service (DTS):** replication/CDC synchronization latency, task states, checkpoint/retention, monitoring và resumption.
- **Alibaba Cloud EMR / Spark:** job metrics, event logs, resource sizing, shuffle tuning, autoscaling và OSS integration.
- **Alibaba Cloud MaxCompute:** job monitoring, resource plans, SQL scan/cost model, quotas và billing.
- **Alibaba Cloud Data Lake Formation (DLF):** table/partition metadata, catalog permissions, supported engines, API/audit và billing nếu có.
- **Alibaba Cloud Object Storage Service (OSS):** object requests, storage classes, lifecycle, network transfer, encryption, versioning và pricing.
- **Alibaba Cloud CloudMonitor / Simple Log Service (SLS) / ARMS:** metrics, custom monitoring, log collection, dashboards, alerts và usage billing.
- **Alibaba Cloud RAM / KMS / ActionTrail:** least-privilege authorization, encryption and audit.
- **Alibaba Cloud RDS:** OLTP monitoring, backups, CDC source settings và connection/load safety.
- **Apache Spark Structured Streaming / batch:** watermarks, event time, checkpoint, data quality và jobs.
- **Apache Iceberg/Hudi/Delta documentation:** snapshot commit, table maintenance, schema evolution và backfill semantics nếu được engine hỗ trợ.
- **Spring Boot, Micrometer và Java Time API:** API status publication, metrics, `Instant`, `ZoneId` và robust exception handling.

**Nguyên tắc cuối cùng:** **Một pipeline có giá trị khi người tiêu dùng nhận được dữ liệu đúng, đủ và đúng hạn — không phải khi scheduler báo xanh. SLA được đo ở điểm người dùng có thể sử dụng dữ liệu; chi phí được đo cho cả các lần thử thất bại, lưu trữ, truy vấn và phục hồi.** Trên Alibaba Cloud, chỉ tối ưu compute/storage sau khi có business contract, quan sát end-to-end, quyền truy cập và quy trình backfill/rollback đã được kiểm chứng.
