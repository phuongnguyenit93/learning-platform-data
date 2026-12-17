# Theo dõi consumer, nhu cầu truy cập và mức sử dụng thực tế

Một bảng Gold có thể được cập nhật đúng hạn, vượt qua tất cả kiểm thử chất lượng, nhưng không có ai sử dụng. Ngược lại, một dashboard được xem hàng nghìn lần mỗi ngày có thể tạo rất ít truy vấn xuống warehouse nhờ cache; hoặc một service account duy nhất có thể đại diện cho hàng trăm người dùng. Nếu chỉ đếm số query hay số quyền truy cập được cấp, nhóm Data Engineering dễ đánh giá sai mức độ quan trọng của sản phẩm dữ liệu, không phát hiện consumer bị ảnh hưởng khi thay đổi schema và tối ưu chi phí không đúng chỗ.

**Theo dõi consumer, nhu cầu truy cập và mức sử dụng thực tế** là quá trình xác định **ai/ứng dụng nào tiêu thụ dữ liệu, sử dụng sản phẩm nào, để làm gì, thường xuyên đến đâu, có đạt yêu cầu hay không và tốn những tài nguyên gì**. Nó kết hợp danh mục consumer được khai báo với dấu vết thực thi và phản hồi người dùng, không biến số lần truy vấn thành thước đo duy nhất của giá trị dữ liệu.

Bài học thuộc chương **Cung cấp dữ liệu** trong module **DATA_ENGINEERING**, bao quát warehouse/lakehouse, pipeline batch/stream, dbt, Spark, điều phối, kiểm tra chất lượng, lineage và DataOps. Các ví dụ sử dụng những hệ thống giả định; cách lấy query history, access log, metadata và billing phụ thuộc engine, BI platform, broker và quyền quan sát của tổ chức.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân loại consumer là con người, dashboard, API, ứng dụng, notebook, pipeline khác hoặc ứng dụng streaming và xác định ranh giới sở hữu.
2. Xây dựng **consumer inventory** liên kết data product, owner, contract, identity, kênh truy cập, mục đích và mức độ quan trọng.
3. Thiết kế sự kiện telemetry để phân biệt **nhu cầu ở lớp người dùng**, **lượt truy vấn tại warehouse**, **cache hit**, **pipeline nội bộ** và **bản xuất dữ liệu**.
4. Định nghĩa chỉ số adoption, hoạt động, hiệu năng, chất lượng, dữ liệu đến đúng hạn, độ tin cậy và chi phí với mẫu số chính xác.
5. Phân tích query patterns, thời gian cao điểm, consumer ít dùng hoặc rủi ro phụ thuộc bị ẩn, đồng thời không làm lộ thông tin truy vấn nhạy cảm.
6. Dùng bằng chứng sử dụng, lineage và phản hồi consumer để ưu tiên tối ưu, thay đổi contract, phân bổ nguồn lực và deprecate dữ liệu an toàn.

## 2. Consumer là ai và đâu là hành vi tiêu thụ?

**Consumer** là bên sử dụng dữ liệu hoặc kết quả của một data product thông qua một giao diện được công bố. Consumer có thể là người dùng cuối hoặc một workload tự động. Cần phân biệt **bên sở hữu nhu cầu nghiệp vụ**, **ứng dụng trung gian** và **identity thực thi**.

| Loại consumer | Kênh phục vụ | Ví dụ nhu cầu | Dấu vết nên thu thập |
|---|---|---|---|
| **BI/dashboard** | Semantic layer, SQL warehouse, cache | Theo dõi doanh thu theo ngày | Dashboard views, refresh, warehouse queries, danh sách owner |
| **Nhà phân tích** | SQL editor/notebook | Truy vấn ad hoc, điều tra dữ liệu | Query history, workspace, project, dataset sử dụng |
| **API/ứng dụng** | Metric API, REST, GraphQL hoặc dịch vụ truy vấn | Hiển thị KPI cho một ứng dụng nghiệp vụ | HTTP requests, cache, trace, latency/error, identity ứng dụng |
| **Pipeline downstream** | Table/view, file, stream | Đọc Silver/Gold để tạo data product mới | DAG lineage, input snapshots, service account, job runs |
| **Consumer streaming** | Topic/subscription | Nhận sự kiện phục vụ xử lý thời gian thực | Consumer group, topic, lag, fetch/commit rate và trạng thái ứng dụng |
| **Đối tác/khách hàng dữ liệu** | Export, share, API, data clean room | Sử dụng sản phẩm theo thỏa thuận | Export/delivery receipts, quyền, hợp đồng, lần truy cập được phép |
| **Mô hình ML/feature pipeline** | Feature table, offline dataset, online store | Huấn luyện hoặc suy luận | Feature lineage, training/snapshot version, serving requests |

Một nhóm có thể vừa là producer của một data product, vừa là consumer của sản phẩm upstream. **Không coi các tác vụ nội bộ như vacuum, compaction, dbt build hay kiểm thử chất lượng là nhu cầu sử dụng nghiệp vụ cuối**, dù chúng có tạo truy vấn và chi phí. Vẫn phải ghi chúng trong telemetry vận hành và attribution riêng.

### 2.1. Ba cấp định danh cần tách

- **Business consumer:** bộ phận hoặc đội sở hữu mục đích, ví dụ `sales-analytics`.
- **Application/client:** dashboard, API hoặc job, ví dụ `sales-daily-dashboard`.
- **Execution principal:** service account, database role, OAuth subject hoặc nhóm consumer stream, ví dụ `svc_bi_shared_prod`.

Một service account có thể đại diện cho nhiều dashboard hoặc người dùng. Nếu chỉ nhóm theo `principal`, toàn bộ nhu cầu bị gộp thành một “người dùng” giả. Ngược lại, nhiều principal của cùng một API (sau rotation hoặc triển khai đa vùng) vẫn thuộc **một consumer logic**. Cần một bảng ánh xạ được quản trị từ identity/runtime tới application và owner, có ngày hiệu lực.

### 2.2. Phân biệt đăng ký với sử dụng thực tế

| Câu hỏi | Loại thông tin | Sai lầm cần tránh |
|---|---|---|
| Consumer nào **được cấp quyền** đọc? | IAM/GRANT, catalog subscription | Có quyền không có nghĩa đã đọc |
| Consumer nào **tuyên bố phụ thuộc** vào data product? | Contract/subscription, dbt exposure, owner đăng ký | Đăng ký không bảo đảm đang chạy |
| Consumer nào **đã truy cập thật**? | Query/audit logs, API telemetry, export/download records | Một query không chứng minh báo cáo đã được xem |
| Dữ liệu nào **được dùng trong quyết định**? | BI usage, phản hồi, workflow nghiệp vụ | Khó suy ra chỉ từ số request |
| Consumer nào **không còn hoạt động**? | Không thấy sử dụng trong cửa sổ quan sát đã chọn | Không thấy log không đồng nghĩa không có sử dụng |

Để quyết định thay đổi hoặc xóa sản phẩm dữ liệu, nên kết hợp **quyền được cấp + khai báo phụ thuộc + sử dụng ghi nhận + xác nhận của owner**.

## 3. Kiến trúc quan sát hành vi tiêu thụ end-to-end

Một hệ thống theo dõi consumer cần nhìn xuyên qua các lớp trung gian:

```mermaid
flowchart LR
    U["Người dùng / nghiệp vụ"] --> BI["BI / dashboard"]
    U --> NB["Notebook / SQL editor"]
    APP["Ứng dụng"] --> API["Metric / data API"]
    BI --> CA["Cache / semantic layer"]
    API --> CA
    CA --> WH["Warehouse / lakehouse"]
    NB --> WH
    ETL["Downstream Spark/dbt"] --> WH
    ST["Streaming consumer"] --> TOP["Broker / topic"]
    WH --> DP["Data products / snapshots"]
    TOP --> DP
    L1["BI + API logs"] -.-> OBS["Consumption telemetry"]
    L2["Query history + warehouse audit"] -.-> OBS
    L3["Catalog + lineage + contract"] -.-> OBS
    L4["Billing + resource metrics"] -.-> OBS
    L5["Consumer registry / feedback"] -.-> OBS
    OBS --> GOV["Usage dashboard + impact analysis + governance"]
```

**Không dùng một nguồn log để đại diện mọi hành vi:** BI có thể trả kết quả cache mà không tạo warehouse query; notebook có thể tải một file rồi xử lý offline nhiều lần; công cụ SQL có thể query một view mà lineage tới bảng gốc chỉ hiện khi phân tích plan hoặc metadata. Vì thế cần phối hợp telemetry ở **client**, **semantic/API**, **warehouse**, **storage/share** và **metadata**.

### 3.1. Bốn câu hỏi mà dashboard cần trả lời

1. **Ai?** Consumer ID, business owner, app, môi trường, identity/tenant, quyền và trạng thái đăng ký.
2. **Cái gì?** Data product/dataset/metric ID, version, snapshot, contract, các chiều và phạm vi hợp lệ.
3. **Khi nào và bằng cách nào?** Thời điểm, số requests/query, kênh, thành công/thất bại, cache, tần suất, concurrency, độ trễ.
4. **Ảnh hưởng và giá trị?** Consumer có đạt freshness/SLO? Chi phí, phản hồi, phụ thuộc downstream và quyết định liên quan?

Đối với dữ liệu nhạy cảm, **không bắt buộc phải ghi từng cá nhân người dùng vào dashboard quan sát chung**. Có thể tổng hợp theo đội/ứng dụng và tách audit danh tính chi tiết vào hệ thống có quyền hạn, retention và mục đích được phê duyệt.

## 4. Thiết lập consumer inventory và quan hệ phụ thuộc

Một bản ghi inventory tối thiểu cần:

| Nhóm trường | Ví dụ | Công dụng |
|---|---|---|
| **Consumer ID** | `sales-daily-dashboard` | Định danh logic ổn định, không dùng trực tiếp tên service account |
| **Consumer type / channel** | `dashboard / BI` | Đo đúng đơn vị hoạt động |
| **Business + technical owner** | Sales Analytics và BI Platform | Có người xác nhận nhu cầu và chịu trách nhiệm khi lỗi |
| **Upstream data product** | `gold.daily_orders`, `metric.net_order_value_usd` | Dựng dependency và blast radius |
| **Contract/version** | `gold.daily_orders@v2` | Biết interface nào đang được sử dụng |
| **Purpose / business criticality** | Báo cáo điều hành, critical | Ra quyết định ưu tiên khi dữ liệu trễ |
| **Identity & access scope** | `svc_bi_prod`, read/view, phạm vi vùng | Đối chiếu IAM và kiểm toán |
| **Freshness/availability needs** | Trước 08:00 mỗi ngày, P95 query dưới 5 giây | Định nghĩa data/service SLO và thời điểm cảnh báo |
| **Last confirmed owner + usage evidence** | Owner xác nhận tháng 12; event ngày 15/12 | Phân biệt hồ sơ cũ với hoạt động quan sát mới |
| **Lifecycle** | Active, onboarding, deprecated, retiring | Quản lý cảnh báo và kế hoạch deprecation |

Mẫu mô tả inventory **mang tính thiết kế**, không phải định dạng chuẩn của bất kỳ catalog nào:

```yaml
consumer_id: sales-daily-dashboard
type: dashboard
business_owner: sales-analytics
technical_owner: bi-platform
environment: production
purpose: "Theo dõi đơn hàng và giá trị đơn đã thanh toán"
consumes:
  - data_product: gold.daily_orders
    contract_version: 2
    mode: query
  - metric: net_order_value_usd
    metric_version: 1
access:
  principal_ref: svc_bi_prod
  permitted_scope: aggregated_sales
service_expectations:
  data_ready_by: "08:00 Asia/Ho_Chi_Minh"
  latency_p95_ms: 5000
usage_tracking:
  client_event_source: bi_activity_logs
  query_event_source: warehouse_query_history
status: active
```

YAML này chỉ có giá trị khi liên kết được với **identity thật**, metric, catalog và chính sách runtime. Ghi `status: active` trong registry không chứng minh dashboard được mở trong tháng này. Registry cần dữ liệu quan sát và ngày được owner xác nhận.

### 4.1. Vai trò của lineage và dbt exposures

Lineage mô tả quan hệ producer–consumer: bảng nào tạo bởi job nào, mô hình dbt nào tham chiếu nguồn nào, dashboard nào đọc data product nào. Trong dbt, **exposure** có thể khai báo dashboard hoặc ứng dụng downstream phụ thuộc model; metadata này hữu ích cho impact analysis.

Tuy nhiên:

- Exposure được **khai báo** và cần cập nhật khi dashboard thay đổi.
- Lineage suy từ SQL có thể không bao phủ export ngoại tuyến, truy cập qua API hoặc SQL động.
- Query history cho biết truy vấn xảy ra nhưng không phải lúc nào truy được business owner từ service account.
- Một bảng ít được query trực tiếp có thể **cực kỳ quan trọng** vì nằm trên đường đi của một data product được dùng nhiều.

Khi tính **consumer impact**, phải dùng dependency graph và xác minh owner, không chỉ xếp hạng bảng theo số query trực tiếp.

## 5. Thiết kế sự kiện đo lường: request, query, publish, export

Tối thiểu cần phân biệt các loại sự kiện:

| Event type | Đơn vị đếm | Ví dụ | Cần tránh |
|---|---|---|---|
| `client_request` | Một request từ client/BI/API | Người dùng mở trang báo cáo, API gọi metric | Đánh đồng với SQL query |
| `warehouse_query_completed` | Một lần truy vấn engine kết thúc | SELECT từ semantic API xuống warehouse | Tính cả retry là nhiều người dùng |
| `dataset_read` hoặc audit read | Hoạt động truy cập dataset nếu nền tảng quan sát được | Đọc bảng/view/snapshot | Không giả định log đầy đủ cho mọi kiểu storage |
| `data_export` | Một lần xuất/share/download đã ghi nhận | Export CSV cho đối tác | Bỏ qua việc sử dụng offline sau export |
| `stream_consumer_progress` | Một lần quan sát consumer group | Lag, offset, records/s | Xem lag bằng 0 như bằng chứng dữ liệu được dùng đúng |
| `data_product_published` | Một phiên bản dataset sẵn sàng cho consumer | Snapshot Gold được kiểm thử đạt | Nhầm với lượt đọc của consumer |

Để nối sự kiện xuyên lớp, dùng **correlation/request ID** hoặc trace context nơi hỗ trợ. Không ép mọi tầng đều tạo log per-row; ưu tiên telemetry theo request/query/batch và metadata có thể tương quan.

### 5.1. Ví dụ sự kiện query an toàn để phân tích

```json
{
  "event_id": "qe-20261216-000123",
  "event_type": "warehouse_query_completed",
  "timestamp_utc": "2026-12-16T01:15:24Z",
  "environment": "prod",
  "consumer_id": "sales-daily-dashboard",
  "application_id": "bi-sales",
  "principal_ref": "svc_bi_prod",
  "request_id": "rq-abc123",
  "data_product_id": "gold.daily_orders",
  "contract_version": 2,
  "query_fingerprint": "fp-a1b2c3",
  "outcome": "success",
  "duration_ms": 850,
  "bytes_scanned": 12582912,
  "compute_pool": "bi-serving",
  "data_as_of": "2026-12-15",
  "is_internal_pipeline": false
}
```

Đây là **schema minh họa**. `query_fingerprint` là mã đại diện cho hình dạng truy vấn, không chứa literal truy vấn; `request_id` và `event_id` dùng trong log/audit chi tiết, **không đưa làm label cardinality cao trong hệ thống metrics tổng hợp**. `data_as_of` là ngày dữ liệu đã xác nhận, không được suy từ timestamp query. Tùy nền tảng, bytes scanned, dataset lineage hoặc consumer ID có thể chưa sẵn tại cùng thời điểm và cần bổ sung bằng phép nối dữ liệu có kiểm soát.

### 5.2. Thu thập ở đâu?

1. **BI:** dashboard page views, report opens, refresh jobs, số người dùng có quyền, thời gian tương tác theo phân quyền. Không thu nội dung màn hình hoặc dữ liệu cá nhân ngoài mục đích.
2. **API gateway/semantic service:** authenticated requests, endpoint/metric, status, cache hit/miss, latency, rate limit, tenant/application nếu được phép.
3. **Warehouse/query engine:** query history, principal, query ID, start/end, rows/bytes scanned, queue/execution time, errors, resource group, bảng/view truy cập nếu có.
4. **Orchestrator/dbt/Spark:** job/run ID, dataset đầu vào/đầu ra, artifact, quality gate, consumer pipeline downstream; đánh dấu đây là xử lý nội bộ hay serving.
5. **Storage/broker:** access audit, export manifests, file read khi khả dụng, consumer group, lag/fetch/commit, nhưng không suy ra tác động người dùng chỉ từ offset.
6. **Catalog và quản trị:** owner, classification, data contract, lineage, subscriptions, metadata deprecation và exception.
7. **FinOps/billing:** scan bytes, credits/slot-ms, storage/egress, cache, maintenance và shared compute.

**Khoảng trống quan sát phải được ghi công khai.** Ví dụ warehouse audit chỉ lưu 30 ngày còn vòng đời báo cáo là hằng quý; một nhóm tải file một lần rồi tự phân tích offline; BI dùng cache khiến SQL logs thấp. Không được khẳng định “không có consumer” chỉ vì thiếu log.

## 6. Phân biệt truy cập được cấp, nhu cầu truy cập và mức sử dụng

Sử dụng một data product có ít nhất bốn chiều:

- **Entitlement / quyền:** bao nhiêu principal, nhóm, ứng dụng được phép truy cập.
- **Demand / nhu cầu:** số yêu cầu trực tiếp, lượt mở dashboard, yêu cầu onboarding, yêu cầu cấp quyền và use case được người dùng xác nhận.
- **Execution / thực thi:** số query, số lần đọc, bytes scanned, request cache hit, export, batch/stream consumption.
- **Impact / giá trị:** khả năng đáp ứng nghiệp vụ, quyết định dựa trên dữ liệu, số sản phẩm downstream quan trọng, chi phí và mức độ hài lòng.

Không có phép suy một chiều chắc chắn giữa các con số đó. Ví dụ **50 người có quyền** nhưng chỉ **10 người dùng trong tuần** có thể phù hợp với hệ thống báo cáo hàng tháng. Ngược lại, **2 service accounts** có thể phục vụ **20.000 API requests/ngày**.

### 6.1. Định nghĩa đơn vị đo hoạt động

| Metric vận hành | Mẫu số/đơn vị đúng | Lưu ý |
|---|---|---|
| **Active consumers** | Số `consumer_id` có ít nhất một hành vi hợp lệ trong cửa sổ | Cần loại test traffic và xác định các consumer logic |
| **Weekly active human users** | Số danh tính người dùng đã được phép thống kê, có hành vi tương tác trong tuần | Không lấy số database principals làm số người |
| **Request volume** | Số client requests theo app/metric/window | Tách request thành công/thất bại và retry |
| **Executed query count** | Số query engine thực thi, theo thành phần/consumer | Một request có thể tạo 0, 1 hoặc nhiều SQL query |
| **Query success rate** | Successful query executions / total query executions trong cùng phạm vi | Không phải tỉ lệ thành công end-to-end của client |
| **Client success rate** | Client requests thành công / tổng client requests hợp lệ | Cần định nghĩa HTTP/gateway outcome và error nghiệp vụ |
| **Cache hit rate** | Requests phục vụ từ cache / cache-eligible requests | Không suy trực tiếp từ request–query count nếu có batching hoặc nhiều query/request |
| **Adoption rate** | Consumers đã sử dụng / consumers đủ điều kiện trong cohort đã xác định | Phải có denominator và mục tiêu; không lấy toàn nhân viên |
| **Data product utilization** | Sản phẩm có ghi nhận tiêu thụ hợp lệ / tổng sản phẩm trong phạm vi đánh giá | “Không dùng” có thể do báo cáo theo quý hoặc chưa được instrument |
| **Retention / repeat usage** | Tỷ lệ cohort quay lại ở kỳ tiếp theo | Cần phân biệt dashboard tự refresh với người dùng quay lại |

**“Request thành công” cũng cần định nghĩa:** HTTP 200 trả một kết quả stale hoặc sai ngữ nghĩa không đương nhiên là phục vụ dữ liệu thành công. Với KPI quan trọng, thêm kiểm tra `quality_status`, `data_as_of`, freshness và metric contract của dữ liệu được trả về.

### 6.2. Đo adoption theo cohort, không chỉ một con số tổng

Theo dõi các nhóm **đăng ký nhưng chưa dùng**, **mới dùng lần đầu**, **dùng lặp lại**, **ngừng sử dụng**, và **phụ thuộc hoạt động tự động**. Một consumer API gửi nhiều request mỗi phút không nên khiến hệ thống kết luận toàn bộ tổ chức đã áp dụng metric dùng chung. Có thể đo:

```text
adoption_rate_in_cohort
  = distinct_eligible_consumers_with_valid_use
    / distinct_eligible_consumers_in_defined_cohort

repeat_use_rate
  = consumers_active_in_both_period_A_and_period_B
    / consumers_active_in_period_A
```

Định nghĩa “valid use” phải thống nhất: mở dashboard có đọc dữ liệu mới, gọi API với mục đích nghiệp vụ hay chạy query thành công. Nếu người dùng chỉ thử một lần, có thể phân biệt **activation** với **sử dụng đều đặn**. Tỷ lệ này giúp ưu tiên tài liệu/hỗ trợ, không nên trở thành mục tiêu ép tăng lượt click.

## 7. Phân tích nhu cầu truy cập theo kiểu workload

Mục đích của phân tích nhu cầu là hiểu **cách dùng** để chọn thiết kế phục vụ, không chỉ biết dataset nào được query nhiều nhất.

| Kiểu truy cập | Dấu hiệu | Hướng quyết định kỹ thuật |
|---|---|---|
| Dashboard lặp lại cùng KPI/ngày/vùng | Query fingerprint lặp, thời gian cao điểm cố định | Cache/pre-aggregation, warehouse serving pool, semantic layer |
| SQL ad hoc quét lịch sử | Predicate đa dạng, scan lớn, query dài | Partition/clustering phù hợp, quota, docs và self-service dataset |
| API tra cứu thường xuyên | Nhiều request nhỏ, p95 latency chặt | Cache, materialized view, serving index hoặc store chuyên dụng khi phù hợp |
| Batch downstream mỗi đêm | Ít lần đọc nhưng khối lượng lớn và phụ thuộc chặt | Dữ liệu có version/snapshot, deadline, hợp đồng publish và quyền riêng |
| Streaming subscription | Liên tục fetch/commit, cần dữ liệu thời gian thực | Consumer lag, event-time freshness, partition/capacity, retention/replay |
| External export định kỳ | Ít truy vấn nhưng mỗi lần xuất lớn | Export manifest, contract, audit, phê duyệt và egress cost |
| Feature training hoặc model refresh | Theo chu kỳ, cần snapshot có thể tái hiện | Time travel/snapshot, lineage và giới hạn truy cập nhạy cảm |

### 7.1. Ba lớp thời gian phải đo

1. **Client-observed latency:** từ khi client gửi request tới khi nhận kết quả dùng được; bao gồm mạng, cache, API và backend.
2. **Warehouse query latency:** gồm queue time, execution time và retrieval theo định nghĩa của engine.
3. **Data freshness/timeliness:** dữ liệu phản ánh đến thời điểm nào và có được publish đúng deadline không.

Query 100 ms có thể trả dữ liệu của ngày hôm qua. Ngược lại, query 8 giây có thể hợp lệ với báo cáo chuyên sâu nhưng không hợp lệ cho API cần p95 dưới 1 giây. Mọi ngưỡng phải gắn với **loại consumer và hợp đồng**.

### 7.2. Peak usage, concurrency và query fingerprints

- Nhìn biểu đồ requests/query theo **giờ trong ngày, ngày trong tuần, kỳ chốt sổ** và múi giờ được thống nhất.
- Đo **active concurrent queries**, queued time, saturation, throttling, timeout và retry rate; tính cho nhóm ứng dụng thay vì gộp mọi workload.
- Nhóm query có hình dạng tương tự bằng **fingerprint đã loại literal nhạy cảm**, sau đó xác định predicate/filter, nhóm dimension, join, scan và kế hoạch thực thi.
- Phân tích **lượt đọc trực tiếp so với gián tiếp qua view/metric API**, tránh xem bảng upstream ít query trực tiếp là không cần thiết.
- Quan sát query duration qua phân phối p50/p95/p99; **không lấy trung bình các p95** riêng lẻ để suy ra p95 toàn hệ thống.

Không phải mọi nguồn telemetry đều có khả năng chuẩn hóa SQL fingerprint. Nếu tự xây, cần xử lý bình thường hóa truy vấn đúng ngữ cảnh (parameterization, literals, comments, whitespace) và giữ nguyên quy tắc bảo mật.

### 7.3. Những câu hỏi định tính cần bổ sung

Dữ liệu log không tự giải thích **vì sao** người dùng bỏ sản phẩm dữ liệu. Có thể hỏi owner:

- Metric/dataset nào họ tìm nhưng chưa có hoặc khó hiểu?
- Có phải SQL chậm, quyền cấp chậm, documentation không rõ, freshness không đủ hay hợp đồng khó dùng?
- Họ có đang tải dữ liệu về Excel/CSV vì thiếu API hoặc semantic layer phù hợp?
- Khi bảng thay đổi, ai và kênh nào cần được thông báo trước?
- Consumer cần lịch sử snapshot, dữ liệu gần thời gian thực hay báo cáo đã chốt kỳ?

Chỉ nên thu thập thông tin cần thiết, có mục đích và quyền hạn rõ; phản hồi về người dùng không nên trở thành hoạt động giám sát cá nhân không cần thiết.

## 8. Gộp dữ liệu đo lường và chuẩn hóa cách đếm

Trước khi tạo dashboard usage, hãy xây một **mô hình sự kiện chuẩn hóa** có những trường như:

```text
event_id
event_time_utc
event_type                  # client_request, warehouse_query, export, ...
environment
consumer_id
application_id
data_product_id
metric_id_or_contract_version
execution_principal_ref
request_id                 # correlation, không dùng làm metric label
outcome                    # success, denied, error, timeout, ...
latency_ms
bytes_scanned
cache_result               # hit, miss, not_applicable, unknown
is_internal_pipeline
source_event_locator
```

Mỗi field có thể không áp dụng cho một event; dùng `NULL` hoặc giá trị `not_applicable` có tài liệu, **không tự điền 0** nếu không đo được. Một số bản ghi đến muộn hoặc được gửi lại; khi ingest telemetry cần **khóa idempotency**, dedupe có kiểm soát và hiển thị độ mới của dữ liệu quan sát.

### 8.1. Ví dụ SQL đếm query theo consumer

Giả sử bảng nội bộ `observability.serving_events` có **một dòng cho mỗi sự kiện đã dedupe**, và chỉ event `warehouse_query_completed` có `bytes_scanned` cùng outcome cần tính:

```sql
SELECT
    consumer_id,
    COUNT(*) AS executed_queries,
    SUM(CASE WHEN outcome = 'success' THEN 1 ELSE 0 END)
        AS successful_queries,
    SUM(CASE WHEN outcome = 'success' THEN 1 ELSE 0 END)
        * 1.0 / NULLIF(COUNT(*), 0) AS query_success_rate,
    SUM(COALESCE(bytes_scanned, 0)) AS observed_bytes_scanned
FROM observability.serving_events
WHERE event_type = 'warehouse_query_completed'
  AND environment = 'prod'
  AND is_internal_pipeline = FALSE
  AND event_time_utc >= TIMESTAMP '2026-12-01 00:00:00'
  AND event_time_utc <  TIMESTAMP '2027-01-01 00:00:00'
GROUP BY consumer_id;
```

Đây là SQL minh họa; biểu thức thời gian và phép ép kiểu có thể cần điều chỉnh theo warehouse. `COALESCE(bytes_scanned, 0)` chỉ phục vụ **tổng trên các quan sát hiện có**; phải báo thêm tỷ lệ query **thiếu metadata bytes** trước khi gọi kết quả là dung lượng quét đầy đủ. Nếu event đã chứa retry attempts, mẫu số là **lượt thực thi query**, không phải unique client requests. Không dùng truy vấn này để kết luận người dùng BI hoạt động nếu service account BI thực hiện mọi query.

### 8.2. Tính đủ dữ liệu quan sát

Một báo cáo nên thể hiện thêm:

- **Telemetry coverage:** tỷ lệ workload/kênh đã instrument theo danh mục đã phê duyệt; không lấy số consumer đo được làm toàn bộ vũ trụ.
- **Missing event periods:** cửa sổ không có telemetry do agent/exporter lỗi và mức độ mất dữ liệu.
- **Identity mapping coverage:** phần trăm query có consumer_id đáng tin, thay vì chỉ có principal chung.
- **Lineage completeness:** mức độ tự động hoặc đã được owner xác nhận của quan hệ data product–consumer.
- **Event deduplication status:** tỷ lệ retry/resend và kết quả loại trùng của telemetry.

Đặc biệt, `usage = 0` chỉ có nghĩa **không có lượt sử dụng được ghi nhận trong phạm vi và chất lượng đo hiện tại**, không đồng nghĩa dữ liệu chắc chắn không còn được dùng.

## 9. Đo chi phí theo consumer và ngăn tối ưu sai

Mức sử dụng cao chưa chắc gây chi phí cao: hàng nghìn cache hits có thể rẻ hơn một full scan hàng trăm TB. Ngược lại một job hàng tháng có một lượt đọc nhưng là đầu vào bắt buộc của một báo cáo quan trọng.

### 9.1. Mô hình phân bổ chi phí

| Thành phần chi phí | Nguồn dữ liệu đo | Cách quy trách nhiệm |
|---|---|---|
| Query scan / billed bytes | Query history, billing export | Gắn query ID, consumer_id, data product và đơn giá thực |
| Compute warehouse/cluster | Credits, node-hours, slot-ms, runtime | Phân bổ theo hoạt động hoặc mô hình chargeback/showback được thống nhất |
| API/cache/serving | Requests, compute, memory, traffic | Gắn ứng dụng/tenant và nhu cầu |
| Storage & retention | Dung lượng lưu, số phiên bản, snapshot | Theo data product/owner; không nhất thiết theo query consumer |
| Maintenance | Compaction, clustering, statistics, tests | Chia theo sản phẩm hoặc owner nền tảng, tránh đếm trùng |
| Network/egress | Bytes xuất/download/share | Gắn workflow, đối tác hoặc consumer đã được phê duyệt |
| Support & incident | Số ticket, thời gian xử lý, SLO vi phạm | Dùng làm tín hiệu mức độ vận hành, không tự đặt đơn giá nếu chưa có mô hình thống nhất |

Một công thức **showback** đơn giản để thảo luận:

```text
attributed_consumption_cost
  = direct_query_cost
  + allocated_shared_compute_cost
  + attributed_api_or_egress_cost

total_product_operating_cost
  = attributed_consumption_cost
  + storage_and_retention_cost
  + maintenance_and_data_quality_cost
```

Cần công bố **quy tắc phân bổ và phần chi phí chưa phân bổ**. Nếu warehouse dùng capacity trả trước, `bytes_scanned × giá giả định` không tự tương đương hóa đơn; nếu một query phục vụ nhiều dashboard hoặc chạy qua shared service account, phải xác định quy tắc attribution và không đếm trùng. Số liệu chi phí có thể được quy về cost center, nhưng đánh giá giá trị nghiệp vụ không nên chỉ dựa trên số tiền compute.

### 9.2. Đặt cost bên cạnh SLO và mức sử dụng

Để ưu tiên tối ưu:

1. Tính `cost_per_valid_serving_request` hoặc `cost_per_data_product_release` khi mẫu số có ý nghĩa.
2. Xem P95 latency, timeout, cache hit, query scan, data freshness và metric correctness trên **cùng consumer**.
3. Đánh giá khả năng pre-aggregate, partition/clustering, incremental updates, serving cache hoặc tách workload.
4. Đo lợi ích thực của thay đổi trên **query suite đại diện**; thêm chi phí viết, refresh, maintenance và nguy cơ stale cache.
5. Quyết định cùng business owner: một báo cáo ít dùng nhưng có nghĩa vụ kiểm toán hoặc rủi ro cao **không nên bị xóa chỉ vì query count thấp**.

## 10. Bảo mật và riêng tư khi thu thập usage

Telemetry truy cập dữ liệu cũng là **dữ liệu có thể nhạy cảm**. Full SQL text đôi khi chứa email, mã khách hàng, tham số truy vấn; thông tin BI có thể tiết lộ hành vi nhân viên và lĩnh vực kinh doanh.

Các nguyên tắc:

- **Tối thiểu hóa:** thu consumer ID, fingerprint/query shape, dataset ID, kết quả, thời gian, bytes và classification thay vì raw SQL hay từng giá trị hàng dữ liệu khi không cần.
- **Phân tách audit và analytics:** audit danh tính chi tiết có quyền truy cập hạn chế, còn dashboard usage cho DataOps dùng tổng hợp theo ứng dụng/nhóm.
- **Không ghi secrets và payload:** tránh tokens, SQL literals, query parameters chứa PII, file export và response body trong metrics/log.
- **Bảo vệ identity mapping:** chỉ những vai trò được duyệt mới nối identity người dùng với consumer hoặc bản ghi audit.
- **Áp retention và encryption:** lưu theo mục đích/quy định, hạn chế xuất/copy từ kho telemetry; không thu vô thời hạn.
- **Kiểm thử quyền:** người xem usage của một domain không tự nhiên có quyền nhìn hoạt động hoặc dữ liệu chi tiết của domain khác.
- **Xem xét mục đích:** sử dụng số liệu phục vụ chất lượng sản phẩm và an toàn vận hành; việc đo lường nhân sự phải theo chính sách được thông báo và phê duyệt phù hợp.

Các metric monitoring chỉ nên dùng nhãn cardinality thấp và ổn định (environment, service, consumer nhóm, outcome). ID có cardinality cao như request ID, query ID, email hoặc SQL literal cần nằm trong **audit/log/tracing được bảo vệ**, không phải label Prometheus.

## 11. Kết nối mức sử dụng với SLI/SLO và trải nghiệm consumer

Một data product phục vụ tốt cần đúng **nội dung**, đúng **thời gian** và đủ **khả năng truy cập**. Cấu hình SLO nên theo loại consumer:

| Consumer | SLI/SLO minh họa | Điều kiện vi phạm |
|---|---|---|
| Dashboard điều hành | Gold đã qua quality gate trước 08:00; p95 load dưới 5 giây ở thời gian đo đã thống nhất | Dữ liệu trễ hoặc dashboard không xem được đúng ngữ nghĩa |
| Metric API | P95 latency dưới 1,5 giây; tỷ lệ request thành công ít nhất 99,7% trong cửa sổ | Timeout, 5xx, kết quả stale không được phép |
| Pipeline downstream batch | Snapshot đúng kỳ, đủ dữ liệu, publish trước deadline upstream contract | Không có bản dữ liệu hợp lệ cho lần chạy |
| Streaming consumer | Event-time freshness dưới ngưỡng; không lag quá budget đã thống nhất | Consumer không theo kịp, dữ liệu phát hành trễ |
| Data science offline | Snapshot/version có thể tái hiện, dữ liệu đúng quyền và đầy đủ | Dataset mất version, schema thay đổi phá pipeline |

Đây là **ngưỡng minh họa**, không phải chuẩn chung. Một API có p95 0,8 giây nhưng trả dữ liệu chưa được validate vẫn chưa đạt yêu cầu consumer. Cần tách các sự cố **availability/performance**, **freshness** và **correctness**, sau đó kết hợp để quyết định mức ảnh hưởng.

### 11.1. Các tín hiệu nên cảnh báo

| Dấu hiệu | Nguy cơ | Hướng kiểm tra |
|---|---|---|
| Số truy vấn tới một metric sụt mạnh | Dashboard hỏng, chuyển đường truy cập hoặc instrumentation mất | Đối chiếu BI views, cache, deploy và query logs |
| Truy vấn thất bại tăng sau sửa schema | Consumer chưa thích nghi contract mới | So sánh query fingerprints, contract/version, data lineage |
| Nhiều `access_denied` | Thiếu grant, đổi role hoặc truy cập trái phép | Đối chiếu yêu cầu cấp quyền, audit và security policy |
| P95 tăng vào 08:00–09:00 | Nhiều người dùng đồng thời, queue/compute thiếu | Query queue, bytes scan, warehouse pool, cache |
| Cache hit cao nhưng dữ liệu stale | Invalidation/snapshot policy lỗi | Kiểm tra data_as_of, quality status, key cache, publisher |
| Data product không xuất hiện trong log | Có thể không dùng, hoặc thiếu telemetry | Xác minh coverage, owner, subscriptions và export |
| Chi phí scan tăng không đi cùng giá trị sử dụng | Query pattern xấu hoặc thay đổi downstream | Fingerprints, data volumes, join, partition pruning, cost |

Cảnh báo phục vụ vận hành phải có **ngưỡng duy trì**, owner, severity, dashboard và runbook. Không kích hoạt incident nặng chỉ vì một người dùng ngừng mở một báo cáo ít quan trọng trong một ngày.

## 12. Phân tích nhu cầu và ra quyết định sản phẩm dữ liệu

### 12.1. Phân loại theo giá trị và sức khỏe vận hành

Một danh mục thực tế có thể gồm:

| Nhóm | Dấu hiệu | Hướng hành động |
|---|---|---|
| **Được dùng nhiều, đúng SLO** | Consumer ổn định, ít lỗi, chi phí hợp lý | Duy trì, cải thiện nhỏ, mở rộng documentation |
| **Được dùng nhiều, chưa đạt SLO** | Lỗi/latency/freshness tác động lớn | Ưu tiên xử lý nghẽn, tăng khả năng phục vụ và quality |
| **Ít dùng nhưng thiết yếu** | Audit, khóa sổ, báo cáo pháp lý hay sự kiện khẩn | Giữ theo nghĩa vụ, test định kỳ, xác nhận owner |
| **Đăng ký nhưng khó bắt đầu** | Nhiều yêu cầu cấp quyền, ít successful requests | Cải thiện onboarding, tài liệu, semantic API và quyền |
| **Ít dùng và không rõ owner** | Không thấy access trong cửa sổ đo; metadata cũ | Điều tra lineage/các kênh offline, xác minh owner trước deprecation |
| **Nhiều truy vấn nhưng giá trị thấp** | Refresh tự động hoặc retry không cần thiết | Tối ưu tần suất, caching, truy vấn, quota |

Thước đo quan trọng nhất không phải “bảng nào nhiều query nhất” mà là **sản phẩm nào đang tạo giá trị đủ tin cậy cho consumer đã được xác định**, và bao nhiêu tài nguyên đang được dùng để đáp ứng nhu cầu đó.

### 12.2. Quy trình ưu tiên backlog

1. Tập hợp top pain points từ logs, usage dashboards, SLO violations, ticket và phỏng vấn consumer.
2. Gắn với data product, owner, contract và dependencies.
3. Ước lượng ảnh hưởng: consumer critical, số request hợp lệ, mức trễ, số kỳ vi phạm và chi phí có thể tiết kiệm.
4. Chọn can thiệp: documentation, cấp quyền đúng, semantic metric, materialized view, cache, partition/cluster, tách pool, tăng quality gate.
5. Chạy thử với snapshot và query patterns đại diện, đo trước/sau **cùng tập workload**.
6. Thu phản hồi consumer và cập nhật inventory/contract; không chỉ nhìn đồ thị CPU hoặc số click.

Ưu tiên dựa vào chi phí và usage không được bỏ qua data governance: một tập dữ liệu nhạy cảm “ít dùng” vẫn có thể phải giữ vì nghĩa vụ lưu trữ, hoặc phải xóa theo lịch retention bất chấp mức độ sử dụng.

## 13. Thay đổi giao diện và deprecation dựa trên bằng chứng tiêu thụ

Đây là ứng dụng quan trọng của consumer monitoring: trước khi đổi cột, metric, đường dẫn dataset hoặc API, nhóm Data Engineering cần biết **ai đang phụ thuộc vào giao diện cũ**.

### 13.1. Quy trình đề xuất

1. **Liệt kê phạm vi:** data product, contract, semantic metric, view và các phiên bản sẽ thay đổi.
2. **Khám phá consumer:** subscriptions, lineage, dbt exposures, BI assets, query history, API access, export/delivery records và owner khai báo.
3. **Phân tầng mức độ ảnh hưởng:** critical/regulated, thường xuyên, ít dùng nhưng theo kỳ, consumer chưa có telemetry và những principal dùng chung.
4. **Thông báo và cung cấp lựa chọn:** thay đổi tương thích nếu được, hoặc phiên bản `v2`/view tương thích, tài liệu chuyển đổi, thời hạn đủ dài cho consumer.
5. **Quan sát giai đoạn chuyển tiếp:** tỷ lệ query sang `v2`, lỗi `v1`, client version, data freshness và hồi quy kết quả.
6. **Xác nhận từ owner:** các consumer quan trọng đã chuyển hoặc có ngoại lệ được phê duyệt.
7. **Deprecate/retire:** chặn truy cập mới khi phù hợp, đóng giao diện cũ sau thời hạn, lưu audit và kế hoạch rollback.

**Không lấy “0 query trong 30 ngày” làm tiêu chuẩn duy nhất để xóa:** báo cáo quý có thể không được mở trong tháng, consumer có cache dài hạn hoặc còn đang dùng file export. Cần có cửa sổ quan sát tối thiểu theo **chu kỳ sử dụng** và xác nhận từ business owner.

### 13.2. Phân biệt tương thích kỹ thuật và tương thích nghiệp vụ

Đổi tên `gross_amount` thành `total_amount` có thể phá SQL dù dữ liệu giữ nghĩa; đổi `total_amount` từ trước thuế sang sau thuế có thể còn nguy hiểm hơn dù schema không đổi. Consumer inventory giúp tìm ai phải migrate; contract tests xác minh giao diện, semantic regression xác minh KPI và thực tế usage giúp biết phiên bản còn hoạt động.

Nếu không thể tìm đầy đủ consumer, thay đổi nên ưu tiên **giao diện phiên bản song song** và giám sát lỗi truy cập thay vì phá bỏ ngay lập tức.

## 14. Bài toán định lượng: tách request, query, cache và chi phí

Giả sử trong **30 ngày liên tiếp**, data product `gold.daily_orders` được dùng qua ba kênh. Mỗi client request trong bài toán hoặc **được phục vụ từ cache**, hoặc **gây đúng một warehouse query**; không có batching hay retry, các cache response đều thành công, một warehouse query kết thúc thành công thì client request tương ứng cũng thành công. Đây là giả định có chủ ý để phép tính minh bạch, **không mặc định đúng trong hệ thống thật**.

| Consumer/kênh | Client requests | Warehouse queries | Query thành công | Bytes scanned | P95 query latency |
|---|---:|---:|---:|---:|---:|
| Sales BI dashboard | 12.000 | 3.000 | 2.940 | 7,5 TB | 2,5 giây |
| Orders Metric API | 20.000 | 4.000 | 3.960 | 8 TB | 1,2 giây |
| Analyst notebooks | 600 | 600 | 570 | 4,5 TB | 25 giây |
| **Tổng** | **32.600** | **7.600** | **7.470** | **20 TB** | *Không cộng hoặc trung bình p95* |

Đơn vị TB trong bài toán sử dụng quy ước **hệ thập phân**; toàn bộ bytes scanned là giá trị từ query history đã đầy đủ. Giả định phí mô phỏng là **1,5 đơn vị chi phí/TB scan**, chưa tính compute cố định, cache, storage, maintenance và egress.

### 14.1. Bước 1 — cache hit theo giả định

Vì mỗi request được cache hoặc sinh đúng một query:

```text
BI_cache_served  = 12.000 - 3.000 = 9.000 requests
BI_cache_ratio   = 9.000 / 12.000 = 75%

API_cache_served = 20.000 - 4.000 = 16.000 requests
API_cache_ratio  = 16.000 / 20.000 = 80%

Notebook_cache_served = 600 - 600 = 0 requests
```

Trong hệ thống thật, phải đo `cache_hit` **trực tiếp**: một request có thể tạo nhiều query, cache hit một phần, prefetch hoặc bị retry. Không áp dụng công thức trên khi giả định không còn đúng.

### 14.2. Bước 2 — query success và client success là hai metric

```text
total_warehouse_success_rate
  = 7.470 / 7.600
  ≈ 98,29%

successful_client_requests
  = cache_served_BI + cache_served_API
    + successful_warehouse_queries
  = 9.000 + 16.000 + 7.470
  = 32.470

client_success_rate
  = 32.470 / 32.600
  ≈ 99,60%
```

Hai tỷ lệ khác nhau vì **25.000 requests được phục vụ từ cache** trong mô hình bài toán và không cần thực thi query. Cả hai số vẫn **chưa** nói gì về freshness hoặc tính đúng đắn dữ liệu cache. Ví dụ nếu Sales dashboard yêu cầu kết quả dưới 5 giây nhưng dữ liệu cũ hai ngày, tỷ lệ request thành công kỹ thuật không đủ chứng minh đạt data SLO.

### 14.3. Bước 3 — chi phí scan mô phỏng

```text
BI_scan_cost       = 7,5 * 1,5 = 11,25 đơn vị
API_scan_cost      = 8   * 1,5 = 12,00 đơn vị
Notebook_scan_cost = 4,5 * 1,5 =  6,75 đơn vị
Total_scan_cost    = 20  * 1,5 = 30,00 đơn vị
```

Notebook chỉ có **600 query** nhưng quét **4,5 TB**; không thể xem nó là consumer “không đáng quan tâm” chỉ vì số request nhỏ. Tương tự, API có số client requests lớn nhưng phần đáng kể được cache. Muốn tối ưu chi phí thực, cần đối chiếu mô hình thanh toán thật và query patterns, không lấy phép tính scan mô phỏng làm hóa đơn.

### 14.4. Đọc kết quả với ngữ cảnh

| Kết luận có cơ sở | Kết luận không đủ cơ sở |
|---|---|
Theo giả định, BI có tỷ lệ phục vụ từ cache 75% | “75% người dùng không đọc dữ liệu mới” |
Query success toàn hệ thống xấp xỉ 98,29% | “Data product đạt 98,29% data correctness” |
API tạo nhiều query nhất trong ba nhóm | “API tạo giá trị nghiệp vụ cao nhất” |
Notebook quét 4,5 TB với 600 query | “Phải chặn notebook ngay lập tức” |
Warehouse query P95 của notebook cao hơn BI | “P95 end-to-end của mọi consumer là trung bình ba p95” |

Các bước tiếp theo nên là xem query fingerprints và scan efficiency của notebook, freshness/cache policy của BI/API, và liên hệ business owner để hiểu mức độ quan trọng cùng kỳ vọng SLO.

## 15. Bài thực hành thiết kế hệ thống theo dõi consumer

Một doanh nghiệp xây lakehouse dùng Spark, dbt và warehouse. Nhóm Data Platform có ba data product:

| Data product | Mục đích | Consumer đã đăng ký |
|---|---|---|
| `gold.daily_orders` | Đơn hàng và KPI theo ngày | Sales BI, Orders API, notebooks |
| `gold.monthly_revenue` | Báo cáo chốt sổ tài chính hàng tháng | Finance dashboard, quy trình xuất báo cáo quý |
| `gold.customer_segments` | Phân nhóm khách hàng phục vụ chiến dịch | Marketing activation service |

Các sự kiện quan sát giả định trong 30 ngày:

- `gold.daily_orders` có các con số client/query/cache trong mục 14.
- `gold.monthly_revenue` chỉ được query trực tiếp **2 lần**, nhưng Finance xác nhận đây là đầu vào bắt buộc của báo cáo chốt sổ; một báo cáo quý có thể truy cập nó ít thường xuyên hơn.
- `gold.customer_segments` không có query được ghi nhận tại warehouse, nhưng có **1 lần xuất file được duyệt** tới Marketing mỗi tuần; file được sử dụng trong hệ thống bên ngoài không có telemetry chi tiết.
- BI đang dùng service account chung cho nhiều dashboard; mapping dashboard–query mới đạt khoảng **80% query có consumer_id tin cậy**.
- Nhóm vận hành cân nhắc đổi `gold.daily_orders` sang contract v3 và xóa `gold.monthly_revenue` để tiết kiệm chi phí.

**Yêu cầu:**

1. Thiết kế consumer inventory cho ba data product: owner, business purpose, kênh, identity, contract, lịch sử sử dụng và SLO cần xác nhận.
2. Vẽ luồng telemetry từ BI/API/notebook, warehouse, export, catalog/lineage và billing tới một dashboard usage; chỉ rõ chỗ thiếu quan sát.
3. Chọn **ít nhất tám metric** có định nghĩa tử số/mẫu số hoặc đơn vị, gồm adoption, requests, query success, cache, p95, freshness, cost và usage coverage.
4. Tính cache ratio, warehouse query success và scan cost của ba consumer `gold.daily_orders` từ dữ liệu mục 14; không cộng các p95.
5. Giải thích vì sao **2 query/tháng** không đủ để quyết định xóa `gold.monthly_revenue` và vì sao `0 query` không đồng nghĩa Marketing không dùng `gold.customer_segments`.
6. Thiết kế cách gắn consumer_id cho query qua BI shared service account mà không phải ghi email hoặc SQL literals vào metric labels.
7. Lập kế hoạch đổi contract v3 của `gold.daily_orders`: xác định consumer chịu ảnh hưởng, kiểm thử, thời hạn deprecation v2 và bằng chứng có thể ngừng v2.
8. Viết runbook khi dashboard usage đột ngột báo không có request trong một ngày, nhưng Data Platform chưa biết đây là sụt nhu cầu thật hay exporter/log ingestion lỗi.

### Gợi ý tự đối chiếu

Từ mục 14, theo giả định không có batching/retry: cache BI **75%**, API **80%**; tổng query success **7.470/7.600 ≈ 98,29%**; tổng client success kỹ thuật **32.470/32.600 ≈ 99,60%**; tổng scan cost mô phỏng **30 đơn vị**. Query P95 cần báo riêng theo kênh hoặc tính lại từ phân phối toàn bộ query.

Finance có nhu cầu theo **chu kỳ tháng/quý**, nên ít query trực tiếp không chứng minh không còn sử dụng hoặc không quan trọng. Marketing đã nhận **bản xuất dữ liệu** nên dấu vết warehouse query bằng 0 vẫn không phản ánh toàn bộ usage. Inventory phải liên kết tất cả kênh, kỳ sử dụng và business owner trước khi deprecate.

Với dữ liệu BI ánh xạ được consumer_id ở **80% query**, hãy hiển thị **mapping coverage=80%** và phần `unknown`, không phân bổ 20% còn lại tùy tiện cho dashboard “gần giống”. Để cải thiện, truyền application/dashboard identifier qua query tags hoặc correlation ID khi nền tảng hỗ trợ, và duy trì registry ánh xạ với quyền quản trị.

Khi thay contract v3, phải có kế hoạch bảo vệ BI, API và notebook; kiểm tra cả các consumer batch/đối tác có thể chưa quan sát được. Khi mất dữ liệu usage một ngày, trước hết kiểm tra **độ mới của telemetry, health của exporter, lượng event nguồn và cửa sổ retention** trước khi kết luận nhu cầu thực đã giảm.

## 16. Runbook khi mức sử dụng hoặc khả năng truy cập bất thường

1. **Xác định phạm vi:** consumer/data product nào, kênh nào, thời gian và môi trường nào; chỉ một dashboard hay cả API/warehouse?
2. **Kiểm tra telemetry health:** exporter, log pipeline, dữ liệu quan sát mới nhất, schema event, IAM và lịch ingest; phân biệt `missing` với số 0.
3. **Đối chiếu nhiều nguồn:** BI views, API requests, query history, export receipts, scheduled jobs và catalog owner.
4. **Kiểm tra thay đổi gần đây:** deploy của BI/API, thay đổi metric/contract, IAM, schema, warehouse role, cache, query tagging hoặc billing.
5. **Phân loại ảnh hưởng:** mất truy cập, performance chậm, cache stale, consumer ngừng dùng, hay chỉ sai attribution?
6. **Khắc phục có kiểm soát:** restore connector/exporter, sửa role/contract đúng phê duyệt, invalidate cache nếu cần; không mở quyền rộng để “hết lỗi”.
7. **Đối soát:** client requests, query executions, freshness, chất lượng, thời gian và owner mapping; đánh dấu các cửa sổ telemetry thiếu.
8. **Thông báo và ghi nhận:** cập nhật consumer owner, incident, dashboard, runbook và test chống tái diễn.

Không dùng một con số truy vấn thấp hoặc cao đơn lẻ để định nghĩa sự cố. Kết luận phải căn cứ vào **điều kiện phục vụ đã cam kết và các bằng chứng tương quan**.

## 17. Checklist vận hành

- [ ] Có inventory các consumer logic, kênh, owner, contract, mức quan trọng và lifecycle của từng data product.
- [ ] Đã phân biệt business consumer, application và execution principal; service account dùng chung có mapping được kiểm soát.
- [ ] Có telemetry ở BI/API/warehouse/export/streaming phù hợp; biết rõ kênh nào chưa được quan sát.
- [ ] Sự kiện có correlation ID, consumer ID, data product, version, outcome, latency và nguồn đối soát theo quyền hợp lệ.
- [ ] Metric adoption, active usage, request success, query success, cache hit, latency và cost đều có mẫu số/cửa sổ đo rõ ràng.
- [ ] Tách xử lý nội bộ, kiểm thử, job backfill, query tự động và hành vi consumer cuối trong báo cáo.
- [ ] Đo freshness/timeliness/correctness cùng client latency; không coi API HTTP 200 là dữ liệu đã đúng.
- [ ] Query fingerprint, labels và logs được sàng lọc dữ liệu nhạy cảm, có quyền truy cập, retention và audit.
- [ ] Query/usage dashboard chỉ hiển thị các số đã có coverage; trạng thái `unknown` không bị giả làm 0.
- [ ] Phân tích peak concurrency, query pattern, scan cost và cache để tối ưu theo nhu cầu thật và data SLO.
- [ ] Có vòng phản hồi từ consumer owner và cách ghi nhận use case quan trọng nhưng ít truy vấn.
- [ ] Trước khi đổi/xóa giao diện có impact analysis qua lineage, registry, access logs, export receipts và xác nhận consumer.
- [ ] Có runbook khi usage giảm đột ngột, lỗi truy cập tăng, cache stale, semantic contract breaking hoặc telemetry bị thiếu.

**Điểm cần nhớ:** Consumer monitoring không phải bảng xếp hạng truy vấn. Đó là **hệ thống bằng chứng về nhu cầu, mức sử dụng, chất lượng phục vụ, chi phí và phụ thuộc dữ liệu**. Khi liên kết inventory, hành vi ở client, query history, lineage, data contract và phản hồi người dùng, Data Engineering có thể phục vụ đúng nhu cầu, ưu tiên tối ưu hợp lý và thay đổi data product mà không làm tổn hại những consumer quan trọng nhưng khó nhìn thấy trong log.
