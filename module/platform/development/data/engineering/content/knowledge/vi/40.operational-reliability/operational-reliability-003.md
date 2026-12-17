# Giới hạn phạm vi ảnh hưởng khi nguồn hoặc một pipeline thất bại

Một nguồn dữ liệu đơn hàng ngừng gửi sự kiện không nhất thiết phải làm dừng toàn bộ nền tảng phân tích. Ngược lại, nếu mọi pipeline chia sẻ cùng một hàng đợi xử lý, tài khoản có quyền rộng, cụm Spark không có giới hạn tài nguyên và một workflow điều phối gắn chặt tất cả đầu ra, lỗi ở một nguồn có thể kéo theo hàng loạt bảng Gold, dashboard hoặc dịch vụ dữ liệu khác. Khả năng **giới hạn phạm vi ảnh hưởng** (*blast radius containment*) là yếu tố quan trọng của độ tin cậy vận hành: nhận biết sự cố, chặn lan truyền, giữ những phần độc lập còn hoạt động và khôi phục dữ liệu bị ảnh hưởng có kiểm chứng.

Bài học thuộc chương **Độ tin cậy vận hành** của module **DATA_ENGINEERING**, trong bối cảnh thiết kế kho dữ liệu/lakehouse, pipeline thu thập và biến đổi theo lô hoặc thời gian thực, tác vụ Spark/dbt, điều phối, kiểm tra chất lượng, theo dõi lineage và DataOps. Các hệ thống và số liệu bên dưới là tình huống giả định để học cách ra quyết định. Biện pháp thực tế phụ thuộc cam kết nghiệp vụ, định dạng dữ liệu, sink, khả năng giao dịch và nền tảng triển khai.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **lỗi cục bộ**, **vùng lỗi** (*failure domain*), **phụ thuộc** và **phạm vi ảnh hưởng** tới dataset/consumer.
2. Xác định điểm lan truyền sự cố qua nguồn, broker, tài nguyên compute, workflow, storage, catalog và lớp phục vụ dữ liệu.
3. Thiết kế ranh giới ở cấp nguồn, pipeline, tài nguyên, phân vùng dữ liệu, quyền truy cập và lần phát hành.
4. Áp dụng phù hợp các kỹ thuật *bulkhead*, timeout, retry có giới hạn, backpressure, circuit breaker, quarantine và kiểm soát đồng thời.
5. Phân biệt trạng thái chạy job với trạng thái chất lượng và tính sẵn sàng của dataset; đưa ra quy tắc **fail closed**, **partial release** hoặc sử dụng snapshot cũ theo hợp đồng.
6. Lập quy trình xử lý sự cố, replay/backfill idempotent và kiểm thử lỗi có chủ đích để xác nhận vùng ảnh hưởng không vượt ngoài thiết kế.

## 2. Từ lỗi kỹ thuật đến phạm vi ảnh hưởng

**Lỗi cục bộ** là sự cố ở một thành phần, chẳng hạn API nguồn trả HTTP 503, một file malformed, một executor hết bộ nhớ hoặc một bảng staging thiếu dữ liệu. **Phạm vi ảnh hưởng** là toàn bộ tài nguyên, dataset, chức năng và consumer chịu hậu quả, trực tiếp hoặc gián tiếp, do lỗi đó.

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Failure domain – vùng lỗi** | Thành phần nào có thể hỏng chung vì chia sẻ tài nguyên hoặc phụ thuộc? | Một Spark cluster, một broker, một IAM role, một storage account |
| **Dependency – phụ thuộc** | Sự cố nào bắt buộc phải ngăn thành phần downstream? | `fct_revenue` cần cả dữ liệu Orders và Payments đã đối soát |
| **Blast radius – phạm vi ảnh hưởng** | Những dataset, kỳ dữ liệu và người dùng nào không còn dùng được hoặc không đáng tin? | Bảng doanh thu ngày bị chậm, nhưng bảng vận chuyển vẫn cập nhật |
| **Fault isolation – cách ly lỗi** | Cơ chế nào ngăn lỗi lan sang phần độc lập? | Namespace/queue riêng, quota, IAM riêng, data quality gate |
| **Graceful degradation – giảm mức phục vụ có kiểm soát** | Có thể phục vụ một phần mà vẫn đúng hợp đồng không? | Dashboard hiển thị snapshot cuối cùng kèm dấu thời gian và cảnh báo |
| **Recovery – khôi phục** | Làm sao đưa hệ thống về trạng thái đúng, tránh mất/trùng dữ liệu? | Replay theo mốc có đối soát rồi publish lại snapshot hợp lệ |

Một DAG có năm task nhưng cùng dùng một service account có quyền xóa tất cả bucket **không được cách ly đủ** chỉ vì mỗi task nằm trong một file riêng. Ngược lại, hai pipeline chạy trên cùng cụm có thể tương đối độc lập nếu scheduler áp quota, worker pool và quyền được phân tách, tuy nhiên vẫn chia sẻ một số failure domain của cụm.

### 2.1. Ba loại ảnh hưởng phải đo riêng

- **Khả dụng:** pipeline hoặc dataset không thể dùng đúng lúc, ví dụ Gold quá hạn 08:00.
- **Tính đúng đắn:** dữ liệu bị thiếu, trùng, sai schema/đơn vị hoặc lẫn kỳ; kết quả có thể sai dù job báo thành công.
- **Bảo mật và quản trị:** dữ liệu hoặc quyền truy cập lan sang phạm vi không được phép; một bản sao ở vùng kém bảo vệ cũng là sự cố.

Đừng đánh đồng **“chỉ một job thất bại”** với **“chỉ một nhóm bị ảnh hưởng”**. Một job duy nhất có thể là dependency của 30 data product. Lineage và danh sách consumer là công cụ xác định phạm vi thực tế.

## 3. Vẽ đường lan truyền để tìm ranh giới cách ly

Giả sử nguồn Orders, Payments và Inventory cùng cung cấp dữ liệu cho lakehouse:

```mermaid
flowchart LR
    O["Orders source"] --> OI["Orders ingestion"]
    P["Payments source"] --> PI["Payments ingestion"]
    V["Inventory source"] --> VI["Inventory ingestion"]
    OI --> OR["Orders raw / Silver"]
    PI --> PR["Payments raw / Silver"]
    VI --> VR["Inventory raw / Silver"]
    OR --> OG["Gold: Orders"]
    OR --> REV["Gold: Revenue"]
    PR --> REV
    VR --> STOCK["Gold: Stock"]
    OG --> B1["Orders dashboard"]
    REV --> B2["Finance dashboard"]
    STOCK --> B3["Warehouse dashboard"]
    M["Observability + lineage + quality"] -.-> OR
    M -.-> PR
    M -.-> REV
    M -.-> STOCK
```

Nếu Payments lỗi, **Gold Revenue** có thể phải dừng vì thiếu một nguồn bắt buộc. Nhưng Gold Orders và Gold Stock không phụ thuộc Payments nên **không nên bị chặn chỉ bởi lỗi đó**. Tuy nhiên, nếu cả ba ingestion chia sẻ cùng cụm xử lý không có quota và một nguồn phát đột biến dữ liệu, lỗi có thể gián tiếp làm các nhánh khác chậm. Sơ đồ dependency cần được kết hợp với sơ đồ **tài nguyên chia sẻ**.

### 3.1. Hai loại phụ thuộc thường bị bỏ sót

1. **Phụ thuộc dữ liệu:** một mô hình dbt đọc một bảng upstream; có thể kiểm tra qua `source`/`ref`, lineage và data contract.
2. **Phụ thuộc vận hành:** nhiều pipeline dùng chung broker, cụm compute, lịch điều phối, khóa, secret manager, catalog, warehouse, đường mạng hoặc CI/CD runner. Lỗi quota hoặc IAM có thể ảnh hưởng các nhánh không liên quan về dữ liệu.

Hãy ghi một **bản đồ rủi ro** tối thiểu gồm node, owner, resource pool, dữ liệu/consumer phụ thuộc và giới hạn có thể chấp nhận. Phân biệt lỗi tại **control plane** (scheduler không gửi job) và **data plane** (job chạy nhưng đọc/ghi lỗi); cách ứng phó khác nhau.

## 4. Phân loại sự cố và phạm vi chặn phù hợp

| Tình huống | Nguyên nhân có thể | Ranh giới chặn phù hợp | Không nên làm |
|---|---|---|---|
| Một record sai định dạng | Producer phát payload/schema không hợp lệ | Kiểm tra input và đưa record sang **quarantine/DLQ** theo chính sách | Retry mãi record không thể parse |
| Một partition/file lỗi | File thiếu, checksum sai, dữ liệu một kỳ không đủ | Cách ly partition/kỳ, chặn publish chính xác phần phụ thuộc | Đánh dấu toàn bộ dataset hợp lệ nếu kỳ lỗi là bắt buộc |
| Một nguồn batch không sẵn sàng | API quá tải, token hết hạn, file đến muộn | Timeout, retry có ngân sách; chặn nhánh cần nguồn đó | Tự động cho tất cả workflow success giả |
| Broker/queue backlog cao | Producer nhanh hơn consumer; downstream chậm | Quota/consumer group riêng, backpressure, phân bổ capacity | Reset offset/xóa checkpoint để số lag về 0 |
| Spark job chiếm hết compute | Skew, spill, retry dồn dập hoặc thiếu quota | Pool/queue/namespace riêng, giới hạn concurrency và runtime | Cho phép một job starve toàn bộ cluster |
| Warehouse quá tải | Query nặng, cạnh tranh BI/ETL | Resource group/warehouse riêng, workload management | Tắt mọi quality test để phát hành cho kịp |
| Data contract breaking | Đổi tên trường, ngữ nghĩa hoặc enum | Version/contract gate, consumer migration, giữ bản hợp lệ | Đọc im lặng trường `NULL` rồi coi như đúng |
| Sink publish nửa chừng | Commit không nguyên tử, retry không idempotent | Staging + atomic publish khi nền tảng hỗ trợ, manifest/batch ID | Gắn `SUCCESS` chỉ vì phần lớn file đã ghi |
| Quyền hoặc cấu hình sai | Identity đổi IAM, cấu hình nhầm môi trường | Tách role/workload/môi trường, policy và kiểm thử deny | Mở quyền toàn hệ thống để “chạy cho xong” |

**Cách ly có giới hạn** không có nghĩa bỏ qua lỗi. Cần vừa duy trì các nhánh độc lập vừa hiển thị rõ những đầu ra bị chậm hoặc không đáng tin. Quyết định dừng ở cấp record, partition, bảng, nhánh hay toàn hệ thống phải xuất phát từ **hợp đồng dữ liệu và mức nghiêm trọng**, không chỉ từ tiện ích của scheduler.

## 5. Thiết kế ranh giới theo nhiều cấp

### 5.1. Ranh giới dữ liệu: nguồn, topic, bảng, kỳ và snapshot

- **Nguồn/contract:** mỗi nguồn có schema version, owner, chất lượng và deadline riêng; consumer xác thực giao diện trước khi dùng.
- **Topic/queue:** cấu hình consumer group, quota và quyền riêng cho workload có tầm quan trọng khác nhau; nếu dùng chung broker, phải tính đến tình huống lỗi toàn cluster.
- **Partition/data interval:** ghi và kiểm thử theo kỳ ngày/giờ hoặc business key xác định. Một partition hỏng chỉ được cách ly riêng khi các consumer chấp nhận tính độc lập đó.
- **Bảng/namespace:** bảng staging và bảng serving tách rõ; không để job đang ghi dở làm người dùng thấy một phần dữ liệu.
- **Snapshot/version:** ghi lại phiên bản xuất bản có kiểm thử để biết người dùng nhìn thấy dữ liệu nào và có điểm phục hồi.

Với dashboard tài chính yêu cầu **đủ mọi vùng bán hàng** cho cùng một kỳ, không thể tự ý công bố tổng từ 7/8 vùng như thể đó là số liệu toàn quốc. Nếu hợp đồng cho phép các **bảng khu vực độc lập**, chỉ vùng lỗi có thể bị giữ lại; tổng toàn quốc vẫn phải đợi hoặc hiển thị trạng thái chưa hoàn tất.

### 5.2. Ranh giới workload và tài nguyên

| Tài nguyên chung | Biện pháp giới hạn | Đánh đổi |
|---|---|---|
| Spark/YARN/Kubernetes | Pool/queue, quota, priority, autoscaling có giới hạn, node pool riêng khi cần | Tài nguyên dự phòng tốn chi phí; hạn mức quá thấp gây trễ |
| Broker/Kafka | Client quota, hạn mức producer, consumer group độc lập, partition capacity planning | Không khắc phục được broker cluster lỗi toàn bộ |
| Warehouse/SQL engine | Compute pool/warehouse hoặc resource group riêng cho ETL quan trọng | Tốn thêm compute; có thể vẫn chia sẻ metadata/storage |
| Orchestrator | Task concurrency, pool, giới hạn retry, DAG ownership và timeout | Hạn mức thấp làm tăng thời gian chờ nếu thiết kế thiếu capacity |
| Storage/object store | Prefix/table policy, quota, request retry budget, tránh tạo quá nhiều file nhỏ | Tách prefix không bảo vệ khỏi lỗi chung của storage service |
| IAM/secrets | Identity tối thiểu theo job và môi trường, secret scope riêng | Tăng số định danh cần quản trị và audit |

Ranh giới phải có **bằng chứng thực thi**. Đặt hai DAG ở hai thư mục không cách ly CPU; đặt dữ liệu ở hai prefix nhưng cấp role chung quyền xóa cả bucket cũng không cách ly quyền. Kiểm thử thực tế cần chứng minh workload vượt quota bị giới hạn và một service account không thể đụng dữ liệu ngoài phạm vi.

### 5.3. Ranh giới phát hành và thay đổi

Lỗi không chỉ đến từ dữ liệu đầu vào. Một thư viện Spark chung, macro dbt hoặc cấu hình IAM mới có thể phá nhiều pipeline cùng lúc. Cần version artifact, triển khai theo canary/nhóm nhỏ, kiểm thử compatibility và có khả năng dừng rollout khi SLI hoặc quality gate xấu đi. Với contract breaking, dùng giai đoạn **mở rộng → chuyển consumer → thu hẹp**, không buộc toàn bộ consumer chuyển trong cùng một thời điểm nếu có thể tránh.

## 6. Kiểm soát đầu vào: quarantine, DLQ và dữ liệu đến muộn

Tại ranh giới ingestion, hãy phân biệt lỗi **tạm thời** với lỗi **dữ liệu không hợp lệ**:

| Loại lỗi | Ví dụ | Cách xử lý ưu tiên |
|---|---|---|
| Tạm thời, có thể phục hồi | HTTP 503, kết nối đứt, broker leader chuyển | Retry có giới hạn, backoff + jitter và deadline; theo dõi nguồn |
| Không hợp lệ hoặc không tương thích | JSON thiếu khóa bắt buộc, enum lạ, chữ ký/schema sai | Quarantine/DLQ với nguyên nhân; cảnh báo producer; không retry vô hạn |
| Đến muộn nhưng hợp lệ | Sự kiện của 09:00 đến lúc 10:30 | Xử lý theo watermark, late-data policy và backfill khi cần |
| Bản ghi lặp do retry | Producer gửi lại cùng `event_id` | Dedupe/idempotent write trên khóa phù hợp, không mặc định phải loại mọi record trùng khóa nghiệp vụ |
| Một file hoặc partition lỗi | File thiếu dòng/chưa hoàn tất, checksum không đạt | Giữ kỳ/partition đó ở staging, không publish phần chưa đạt |

**Dead-letter queue (DLQ)** hoặc vùng **quarantine** là nơi giữ bản ghi lỗi để điều tra, không phải nơi “làm biến mất” dữ liệu. Metadata tối thiểu cần có: nguồn, schema version, mốc thời gian, identity workload, offset/file ID, rule lỗi, lần xử lý và trạng thái khắc phục. Payload nhạy cảm phải được lưu ở vùng bảo mật tương ứng; tránh đưa toàn bộ payload vào log hoặc dashboard.

Một chính sách ví dụ:

```yaml
# Pseudocode chính sách ingest, không phải cấu hình chạy trực tiếp.
source: orders.completed
contract_version: 2
retry:
  max_attempts: 4
  initial_backoff_seconds: 2
  max_elapsed_seconds: 60
quarantine:
  on_errors:
    - invalid_schema
    - invalid_timestamp
    - unsupported_enum
  destination: restricted.orders_quarantine
  preserve_source_locator: true
publish_gate:
  critical_checks:
    - order_id_not_null
    - valid_event_id
  on_failure: block_affected_data_interval
```

Trong ví dụ, `max_attempts` và `max_elapsed_seconds` phải được code thực thi với timeout thực; YAML tự nó không bảo vệ hệ thống. Nếu 0,01% record bị quarantine, quyết định cho phép publish phần còn lại phụ thuộc **ngưỡng hợp đồng và tác động của record thiếu**. Với sổ cái thanh toán, thiếu một giao dịch trọng yếu vẫn có thể là lỗi critical.

### 6.1. Giữ nguyên khả năng replay

Thiết kế raw/bronze nên bảo toàn định danh nguồn, thời điểm nạp, phiên bản schema và vị trí bản ghi (`topic/partition/offset` hoặc file/checksum). Khi reprocess, dùng khóa idempotency và watermark/cửa sổ replay có kiểm soát. **Xóa hoặc reset checkpoint** để “sửa nhanh” có thể làm đếm hai lần, bỏ qua dữ liệu hoặc vi phạm thứ tự xử lý.

Không đặt chính sách retention của broker/raw ngắn hơn cửa sổ phục hồi thực tế nếu hệ thống cần replay từ nguồn đó. Đối với dữ liệu cần lưu theo quy định, retention còn bị ràng buộc bởi chính sách quản trị và pháp lý riêng.

## 7. Ngăn lỗi quá tải lan truyền: bulkhead, backpressure, timeout và circuit breaker

Các kỹ thuật sau phát huy tác dụng khi **được gắn đúng failure domain**:

| Kỹ thuật | Cách hoạt động | Phù hợp khi | Giới hạn/điểm cần lưu ý |
|---|---|---|---|
| **Bulkhead** | Chia tài nguyên thành pool/queue/quota, một nhánh không chiếm hết hệ thống | Pipeline BI và ingestion quan trọng tranh CPU/warehouse | Không ngăn lỗi của hạ tầng chung bên dưới |
| **Backpressure** | Điều chỉnh tốc độ đọc/xử lý theo năng lực downstream | Streaming ingest nhanh hơn sink hoặc Spark | Backlog vẫn tăng nếu nguồn liên tục vượt capacity; cần cảnh báo và kế hoạch phục hồi |
| **Timeout/deadline** | Giới hạn thời gian một yêu cầu/task chờ tài nguyên | API nguồn, warehouse query, task DAG treo | Timeout ngắn có thể chặn yêu cầu hợp lệ; cần đo thực tế |
| **Retry có ngân sách** | Thử lại lỗi tạm thời với backoff, jitter và số lần giới hạn | Lỗi mạng, dịch vụ tạm bận | Retry storm làm nặng sự cố; thao tác ghi cần idempotent |
| **Circuit breaker** | Tạm ngừng gọi một dependency liên tục lỗi, sau đó thăm dò phục hồi | API nguồn hoặc dịch vụ ngoài bị lỗi kéo dài | Không thể thay thế dữ liệu còn thiếu; trạng thái open/half-open cần giám sát |
| **Load shedding** | Từ chối/hoãn tác vụ ít ưu tiên khi gần quá tải | Query ad hoc cạnh tranh với Gold deadline | Không bỏ bản ghi nghiệp vụ cần thiết nếu chưa có cơ chế bù đắp |
| **Bounded concurrency** | Giới hạn số task/job đang chạy một lúc | Backfill nhiều partition hoặc gọi API theo lô | Cần tính đủ năng lực để không vi phạm SLO |

### 7.1. Vì sao retry có thể làm lan sự cố?

Giả sử nguồn chỉ xử lý được 100 request/s nhưng pipeline gửi 150 request/s. Nếu tất cả yêu cầu lỗi đều retry ngay, request bổ sung có thể khiến nguồn càng quá tải. Cần giới hạn tổng ngân sách retry, timeout và tốc độ gọi; sử dụng exponential backoff kèm jitter, phân biệt HTTP 429/503 với lỗi dữ liệu 4xx không nên thử lại. Điều chỉnh phải dựa vào khả năng của nguồn và các hợp đồng thực tế, không có một dãy số retry chung cho mọi dịch vụ.

### 7.2. Circuit breaker không tạo dữ liệu thay thế

Khi circuit mở, nhánh phụ thuộc API tạm dừng gọi nguồn, ghi trạng thái **dependency unavailable** và lưu lại nhu cầu replay theo kỳ. Những nhánh không phụ thuộc nguồn có thể tiếp tục. Consumer yêu cầu dữ liệu từ nguồn đó phải nhận trạng thái trễ/không sẵn sàng, không được mặc định điền giá trị `0` hoặc đọc dữ liệu hôm trước mà không nói rõ.

### 7.3. Backpressure trong streaming

Với Spark Structured Streaming, kiểm soát tốc độ intake cần xét connector, trigger, số partition, batch duration, giới hạn throughput và sức chịu tải của sink. Có thể điều chỉnh giới hạn đọc mỗi trigger khi nguồn hỗ trợ, nhưng **chỉ giảm tốc độ đọc sẽ làm backlog ở broker tăng** nếu nguồn vẫn ghi nhanh. Cần theo dõi consumer lag, end-to-end freshness, retention và khả năng mở rộng consumer/sink. Đảm bảo dữ liệu vẫn có thể replay trước khi hết retention.

## 8. Điều phối có nhận thức về sự cố

Một workflow đáng tin cậy không chỉ có các task nối bằng mũi tên. Nó cần phân biệt **nhánh độc lập**, **điều kiện công bố dữ liệu** và **trạng thái thất bại có ý nghĩa**.

```mermaid
flowchart TD
    OA["Load Orders"] --> OT["Validate Orders"]
    PA["Load Payments"] --> PT["Validate Payments"]
    IA["Load Inventory"] --> IT["Validate Inventory"]
    OT --> OG["Publish Gold Orders"]
    OT --> RG["Build Revenue staging"]
    PT --> RG
    RG --> RQ{"Revenue quality gate"}
    RQ -- "PASS" --> RP["Atomic publish Revenue"]
    RQ -- "FAIL" --> RH["Hold Revenue + alert"]
    IT --> SG["Publish Stock Gold"]
```

Trong thiết kế này, Orders và Inventory vẫn được phát hành khi Payments lỗi **nếu** hai đầu ra đó thực sự không phụ thuộc dữ liệu Payments và quality gate của chúng đạt. Revenue giữ bản publish hợp lệ gần nhất, trạng thái kỳ mới là **blocked/stale**; không được đánh dấu hoàn tất cho kỳ mới.

### 8.1. Định nghĩa trạng thái theo kỳ dữ liệu

| Trạng thái | Ý nghĩa | Có thể phục vụ cho kỳ mới? |
|---|---|---|
| `PENDING` | Chưa đủ nguồn/điều kiện bắt đầu | Không |
| `RUNNING` | Đang tạo dữ liệu staging | Không, trừ khi hợp đồng công bố theo phần |
| `QUARANTINED` | Một số dữ liệu bị giữ để điều tra | Chỉ khi hợp đồng cho phép và ngưỡng critical đã đạt |
| `FAILED` | Tác vụ hoặc quality gate không đạt | Không |
| `BLOCKED_UPSTREAM` | Bị chặn vì nguồn/phụ thuộc bắt buộc lỗi | Không |
| `VALIDATED` | Dữ liệu staging đạt kiểm thử bắt buộc | Chưa chắc; cần bước publish |
| `PUBLISHED` | Snapshot/partition hợp lệ được commit và mở cho consumer | Có, đúng phạm vi đã ghi |
| `STALE` | Bản hợp lệ cũ còn sẵn, nhưng kỳ mới chưa đạt | Chỉ nếu consumer chấp nhận và thấy timestamp/cảnh báo |

`SUCCESS` ở scheduler chỉ nói task kết thúc theo quy tắc executor. Nó **không đồng nghĩa** dataset đã qua kiểm thử và sẵn sàng cho báo cáo. Không cấu hình trigger rule khiến task publish vẫn chạy khi dependency critical `FAILED`, trừ khi đã định nghĩa rõ chính sách dự phòng được phê duyệt.

### 8.2. Tách lịch phục hồi khỏi nhánh bình thường

- Không để backfill nhiều năm chiếm toàn bộ worker pool dành cho dữ liệu ngày hiện tại.
- Áp quota, concurrency và mức ưu tiên riêng cho reprocessing; chia thành khoảng thời gian có thể kiểm thử, dừng/tiếp tục có kiểm soát.
- Ghi data interval, source locator, snapshot, code/config version và run ID để biết chính xác phần nào đã sửa.
- Nếu dữ liệu đến muộn, định nghĩa chính sách mở lại một kỳ, cập nhật các bảng phụ thuộc và phát lại snapshot với lineage đầy đủ.
- Giới hạn tự động retry và cảnh báo khi nhiều kỳ liên tiếp bị chặn; tránh tạo hàng nghìn job retry vô ích.

## 9. Ghi dữ liệu và phát hành: không để thấy trạng thái nửa chừng

Một thao tác xử lý thường có ba giai đoạn: **chuẩn bị đầu ra → kiểm thử/đối soát → công bố**. Thiết kế này đặc biệt quan trọng khi một batch hoặc nhánh thất bại giữa chừng.

### 9.1. Staging, quality gate và publish

```mermaid
flowchart LR
    A["Nguồn đã chốt phạm vi"] --> B["Ghi bảng/partition staging"]
    B --> C["Đối soát số lượng + schema + keys + nghiệp vụ"]
    C --> D{"Critical checks PASS?"}
    D -- "Không" --> E["Hold, quarantine, incident"]
    D -- "Có" --> F["Commit / switch pointer / publish snapshot"]
    F --> G["Ghi metadata phiên bản + thông báo consumer"]
```

Trong các định dạng bảng giao dịch như Delta Lake/Iceberg/Hudi, khả năng atomic commit và cách đọc snapshot phụ thuộc table format, engine và phạm vi transaction. **Một commit ở một bảng không tự tạo transaction nguyên tử cho nhiều bảng**. Nếu Gold gồm ba bảng phải nhất quán theo cùng kỳ, cần manifest/release marker hoặc cơ chế orchestration phù hợp để consumer chỉ đọc tập phiên bản đồng bộ đã được công bố.

Khi lưu dữ liệu vào file/object storage thông thường, ghi file vào prefix đích **không bảo đảm** mọi reader chỉ thấy một tập đầy đủ, trừ khi áp dụng manifest/pointer/partition publication hoặc giao thức commit có tính nguyên tử phù hợp. Không xóa snapshot cũ trước khi chắc chắn bản mới được kiểm thử và publish thành công.

### 9.2. Idempotency khi retry và backfill

Mục tiêu: cùng sự kiện hoặc cùng partition được xử lý lại mà **không cộng hoặc ghi đôi** ngoài quy tắc nghiệp vụ.

- Định nghĩa khóa sự kiện bất biến (`event_id`) hoặc tổ hợp nguồn–partition–offset khi phù hợp; phân biệt `event_id` với `order_id` nếu một đơn hàng có nhiều sự kiện.
- Với batch, dùng khóa kỳ và source snapshot/version để biết cùng input đã được nạp hay chưa.
- Với sink có upsert, dùng `MERGE` hoặc thao tác idempotent phù hợp, bảo đảm dữ liệu đầu vào đã dedupe theo khóa. Không giả định mọi SQL engine hỗ trợ cùng cú pháp.
- Với streaming, bảo đảm mối quan hệ giữa checkpoint/progress và sink. Cơ chế “exactly once” có điều kiện theo source, sink, transaction và phiên bản; không mặc định `foreachBatch` ghi sang mọi dịch vụ ngoài đều exactly-once.

Ví dụ SQL minh họa cơ chế `MERGE`, giả sử `source_events_deduplicated` đã được kiểm tra có **duy nhất một hàng mỗi `event_id`**, và warehouse hỗ trợ cú pháp tương ứng:

```sql
MERGE INTO silver.order_events AS target
USING source_events_deduplicated AS source
ON target.event_id = source.event_id
WHEN MATCHED THEN UPDATE SET
    order_id = source.order_id,
    event_time = source.event_time,
    amount = source.amount,
    currency = source.currency
WHEN NOT MATCHED THEN INSERT
    (event_id, order_id, event_time, amount, currency)
VALUES
    (source.event_id, source.order_id, source.event_time,
     source.amount, source.currency);
```

Đây là **mẫu ý tưởng**, không đủ để đảm bảo an toàn cho mọi trạng thái nghiệp vụ. Nếu sự kiện là bất biến, cập nhật payload của `event_id` cũ có thể che lỗi producer; khi đó nên báo vi phạm thay vì overwrite. Cần thêm điều kiện version/order để tránh sự kiện đến muộn ghi đè trạng thái mới hơn khi mô hình đích là bảng trạng thái hiện hành.

### 9.3. Phương án dự phòng khi mất nguồn

| Hợp đồng của consumer | Lựa chọn khi nguồn mới chưa sẵn | Điều kiện bắt buộc |
|---|---|---|
| Dashboard khám phá chấp nhận dữ liệu trễ | Tiếp tục phục vụ snapshot cuối đã qua kiểm thử | Hiển thị `as_of` và trạng thái `STALE`, không đánh tráo kỳ dữ liệu |
| Báo cáo tài chính cần đủ nguồn/cùng kỳ | Chặn publish mới, giữ bản cũ nếu được phép | Không trộn dữ liệu hiện tại của nguồn A với nguồn B từ kỳ cũ mà không nêu rõ |
| Báo cáo theo từng khu vực độc lập | Có thể publish khu vực đạt quality gate | Contract cho phép release từng khu vực; consumer nhận biết coverage |
| Dashboard rủi ro cần thời gian thực | Tạm ẩn chỉ số/hiện cảnh báo “không có dữ liệu hợp lệ” | Không tự thay giá trị mất bằng `0` hay suy đoán tình trạng bình thường |

Đây là lựa chọn **theo hợp đồng**: việc duy trì snapshot cũ không luôn phù hợp. Một số trường hợp an toàn phải **fail closed**: không phục vụ số liệu có thể dẫn tới quyết định sai nghiêm trọng.

## 10. Đo phạm vi ảnh hưởng bằng SLI và metadata

Để chứng minh cách ly hiệu quả, cần theo dõi cả lỗi gốc và số consumer/dataset bị ảnh hưởng:

| Nhóm SLI/metric | Cách đo gợi ý | Ý nghĩa |
|---|---|---|
| **Affected data products** | Số data product có kỳ mới `BLOCKED`, `FAILED` hoặc `STALE` | Phạm vi lan truyền tới consumer |
| **Blast radius ratio** | Số data product ảnh hưởng / số data product nằm trong phạm vi đánh giá | So sánh tác động; cần công bố mẫu số |
| **Timeliness SLO** | Số kỳ publish đạt quality gate trước deadline / số kỳ dự kiến | Ảnh hưởng thật tới cam kết vận hành |
| **Recovery time** | Thời điểm khôi phục dữ liệu hợp lệ trừ thời điểm sự cố bắt đầu | Bao gồm reprocess/đối soát, không chỉ job restart |
| **Replay backlog** | Số partition, file hoặc offset/kỳ còn chưa xử lý lại | Khả năng bắt kịp sau sự cố |
| **Quarantine volume** | Số bản ghi lỗi theo source, rule, interval | Phân biệt lỗi nguồn có hệ thống và trường hợp cá biệt |
| **Resource contention** | CPU/slot/queue wait, quota throttle theo workload | Kiểm tra một pipeline có làm nghẽn phần khác |
| **Cross-boundary access failure** | Số thao tác truy cập bị từ chối ngoài phạm vi | Kiểm chứng một phần ranh giới quyền/bảo mật |

**Blast radius ratio** cần mẫu số được định nghĩa có ý nghĩa: ví dụ “số data product Gold quan trọng thuộc nhóm Orders, Payments, Inventory”. Nếu chọn mẫu số gồm hàng nghìn bảng nội bộ không liên quan, tỷ lệ nhìn nhỏ nhưng không phản ánh mức ảnh hưởng thực.

Các trường metadata giúp nối từ sự cố tới kết quả:

```yaml
# Event vận hành minh họa, không chứa dữ liệu khách hàng.
incident_id: INC-2026-042
environment: prod
failed_dependency: payments_source
affected_data_interval: "2026-12-15"
affected_products:
  - gold.daily_revenue
unaffected_products:
  - gold.daily_orders
  - gold.stock_summary
root_status: dependency_unavailable
gold_release_status: blocked_upstream
last_valid_snapshot: "revenue-snapshot-2026-12-14"
owner: finance-data-oncall
replay_required: true
```

Kết quả “unaffected” cần được chứng minh bằng quality gate và SLO của các nhánh đó, không chỉ dựa vào việc chúng không nối trực tiếp với nguồn lỗi trên sơ đồ lineage.

## 11. Runbook khi một nguồn hoặc pipeline thất bại

### 11.1. Nhận diện và khoanh vùng

1. **Xác nhận tín hiệu:** API nguồn có lỗi, consumer lag tăng, task thất bại, dữ liệu đến muộn, quality gate không đạt hay chỉ là mất telemetry?
2. **Chốt phạm vi:** source, topic, partition, data interval, contract version, job/run ID, bảng staging, snapshot Gold và consumer liên quan.
3. **Xem dependency:** lineage cấp bảng/cột và danh sách workload/tài nguyên dùng chung để xác định những nhánh có nguy cơ.
4. **Phân loại độ nghiêm trọng:** dữ liệu bị cũ, sai, thiếu, trùng hay lộ? Có chạm deadline hoặc dữ liệu quan trọng về an toàn/tài chính không?

### 11.2. Chặn lan truyền trước khi sửa

5. **Ngừng công bố phần không đáng tin:** giữ dữ liệu lỗi ở staging/quarantine; vô hiệu hóa publish mới cho data product phụ thuộc.
6. **Giữ những nhánh độc lập:** dùng quota/pool để nguồn lỗi không chiếm compute, không bật retry vô hạn, không dừng toàn cụm nếu chưa cần.
7. **Thông báo trạng thái:** cập nhật catalog/dashboard `STALE`/`BLOCKED` cùng `as_of`, owner, ảnh hưởng và phương án phục hồi; tránh phát một bản dữ liệu có nhãn “thành công” sai.
8. **Giữ bằng chứng:** log, metrics, contract/schema, config, artifact digest, checkpoint metadata, source locator và snapshot.

### 11.3. Phục hồi và xác nhận

9. **Khắc phục nguyên nhân:** sửa nguồn/schema/quyền/resource/sink theo lỗi thực tế; kiểm thử trên phạm vi nhỏ trước.
10. **Replay hoặc backfill có giới hạn:** chọn đúng kỳ, sử dụng input còn tồn tại, đảm bảo idempotency; kiểm soát concurrency và thứ tự khi nghiệp vụ yêu cầu.
11. **Đối soát:** số lượng bản ghi, khóa, unique, checksum hoặc tổng nghiệp vụ, thời điểm sự kiện, late data và data contract; không chỉ xem exit code.
12. **Publish có kiểm soát:** commit snapshot/manifest mới sau quality gate, xác minh consumer đã đọc đúng kỳ rồi chuyển trạng thái sang `PUBLISHED`.
13. **Đóng sự cố:** cập nhật root cause, blast radius thực tế, thời gian phục hồi, dữ liệu bị ảnh hưởng và biện pháp phòng ngừa.

### 11.4. Trách nhiệm trong ca trực

| Vai trò | Trách nhiệm |
|---|---|
| **Producer/data owner** | Xác nhận dữ liệu nguồn và ngữ nghĩa, cam kết thời điểm nguồn khôi phục |
| **Data Engineering on-call** | Khoanh vùng pipeline, xử lý ingestion/transform, replay/backfill và đối soát |
| **Platform/SRE** | Xử lý tài nguyên cluster, broker, warehouse, network, điều phối và quota |
| **Analytics/data product owner** | Quyết định chính sách công bố, ảnh hưởng KPI, trạng thái dataset và thông báo consumer |
| **Security/Governance** | Xử lý nếu sự cố liên quan quyền, dữ liệu nhạy cảm hoặc retention |

Một người có thể đảm nhận nhiều vai trò trong nhóm nhỏ, nhưng vẫn phải xác định **ai ra quyết định publish** và **ai xác nhận dữ liệu đã đúng**, đặc biệt khi cần thông báo bản dữ liệu cũ hoặc chưa đầy đủ.

## 12. Kiểm thử để xác nhận phạm vi ảnh hưởng

Chỉ vẽ sơ đồ kiến trúc chưa đủ. Cần thử các failure mode đã dự đoán trước khi production hoặc trong môi trường diễn tập an toàn:

| Tình huống kiểm thử | Hành động mô phỏng | Điều kiện PASS |
|---|---|---|
| Nguồn Payments chậm | Giả lập API timeout trong staging | Revenue bị `BLOCKED`; Gold Orders/Stock độc lập vẫn publish |
| Một bản ghi poison | Gửi payload sai schema có định danh truy vết | Vào quarantine đúng quyền; không tạo vòng retry vô hạn |
| Broker backlog | Giảm tốc consumer theo kiểm thử kiểm soát | Backpressure/lag alert hoạt động; không mất dữ liệu ngoài chính sách |
| Spark executor OOM | Tạo tải tổng hợp vượt giới hạn một pool | Pool khác vẫn có năng lực dành riêng; job lỗi được báo đúng |
| Warehouse queue quá tải | Tạo query cạnh tranh bằng dữ liệu giả | Resource group quan trọng không bị starve; cảnh báo tăng queue |
| Sink ghi nửa chừng | Giả lập lỗi trước bước publish | Consumer vẫn thấy snapshot hợp lệ trước, không thấy release dở |
| Replay một kỳ hai lần | Chạy lại bằng cùng source snapshot | Số dòng/khóa và KPI không nhân đôi; kết quả đối soát đạt |
| Nhầm quyền giữa pipeline | Identity của job A thử đọc bucket Restricted của job B | Bị từ chối và có audit |
| Consumer dùng dữ liệu cũ | Ngừng một nguồn, truy vấn dashboard | Có nhãn `as_of`/`STALE` hoặc chặn theo hợp đồng, không phát số liệu giả |

Đo bằng dữ liệu tổng hợp/fixture, công cụ fault injection và runbook đã được phê duyệt. Không tự đưa lỗi phá hủy vào nguồn production hoặc xóa checkpoint để “kiểm thử” khi chưa có vùng thử nghiệm và phương án phục hồi.

### 12.1. Bộ kiểm tra trước khi phát hành Gold

Một cổng chất lượng tối thiểu nên kiểm tra:

- **Đúng nguồn và phiên bản:** input của các dependency bắt buộc thuộc đúng data interval và contract version được hỗ trợ.
- **Đủ dữ liệu:** xác nhận có đủ partition/file hoặc watermark theo hợp đồng; không tự hiểu zero records là thành công.
- **Đúng khóa và ngữ nghĩa:** not-null, uniqueness, quan hệ, miền giá trị, đơn vị tiền tệ và đối soát tổng hợp.
- **Đúng quyền:** đầu ra chứa dữ liệu ở phân loại/zone phù hợp; không vô tình mở toàn bộ raw cho consumer.
- **Đúng lần phát hành:** snapshot/manifest được commit, có run ID, timestamp và lineage; consumer thấy cùng tập dữ liệu đã qua test.

## 13. Bài thực hành: giới hạn lỗi Payments trong lakehouse

Một nền tảng gồm ba nhánh nhập dữ liệu và ba Gold data product:

| Data product | Đầu vào bắt buộc | Cam kết khi phát hành |
|---|---|---|
| `gold.daily_orders` | `silver.orders` | Một kỳ ngày phải có đủ Orders và qua test critical |
| `gold.daily_revenue` | `silver.orders` + `silver.payments` | Phải đối soát hai nguồn cùng kỳ, không thiếu giao dịch trọng yếu |
| `gold.stock_summary` | `silver.inventory` | Phải có Inventory cùng kỳ và test critical đạt |

Giả định ngày **15/12/2026**:

- Orders và Inventory hoàn tất, chất lượng đạt; pipeline của hai nguồn độc lập.
- Payments có **8 partition** dự kiến, mỗi partition có **10.000 sự kiện**. Chỉ **7 partition** đọc được; partition thứ 8 thất bại do file chưa hoàn tất, nên **10.000 sự kiện** của partition này chưa được xác nhận. Các partition khác qua kiểm tra sơ bộ.
- Kho dữ liệu hiện có bản Gold Revenue **hợp lệ** cho ngày **14/12/2026**.
- Chính sách Finance yêu cầu **đủ 8/8 partition Payments** và đối soát Orders–Payments mới được công bố doanh thu ngày 15/12. Dashboard Finance có thể hiển thị snapshot ngày trước **nếu chỉ rõ ngày dữ liệu và trạng thái STALE**.
- Spark ingestion Payments, Orders và Inventory dùng cùng một cụm nhưng được cấu hình ba workload pool với hạn mức riêng. Một lỗi ở pool Payments không nên chiếm hết tài nguyên của hai pool còn lại.
- Deadline publish các bảng Gold là **08:00 ngày 16/12/2026**, theo `Asia/Ho_Chi_Minh`.

**Yêu cầu:**

1. Vẽ dependency graph và xác định data product nào có thể publish kỳ mới, sản phẩm nào cần bị chặn. Giải thích tại sao.
2. Tính tỷ lệ partition Payments sẵn sàng và số sự kiện tối thiểu còn thiếu theo giả định mỗi partition có 10.000 sự kiện.
3. Chọn trạng thái vận hành cho `gold.daily_revenue`, ghi rõ `as_of` khi dashboard hiển thị snapshot cũ; quyết định có được dùng số tiền Revenue ngày 15/12 trong KPI toàn công ty hay không.
4. Thiết kế cơ chế retry và quarantine cho partition lỗi, giới hạn concurrent backfill, cách lưu source locator/contract version và điều kiện retry an toàn.
5. Đề xuất **ít nhất năm metric/SLI** chứng minh lỗi Payments không làm ảnh hưởng Orders/Stock. Nêu rõ metric nào đo nguyên nhân, metric nào đo ảnh hưởng người dùng.
6. Viết runbook 6–8 bước từ phát hiện tới phục hồi, gồm kiểm tra chất lượng, idempotency và cập nhật catalog/consumer.
7. Đề xuất hai bài diễn tập: một kiểm thử lỗi dữ liệu (file hỏng), một kiểm thử tranh chấp tài nguyên (Spark pool Payments quá tải). Viết điều kiện PASS cụ thể.

### Gợi ý tự đối chiếu

Theo giả định:

```text
available_partitions = 7 / 8 = 87,5%
missing_partitions   = 8 - 7 = 1
missing_events       = 1 * 10.000 = 10.000
expected_events      = 8 * 10.000 = 80.000
```

**Không được suy ra** rằng đã có 87,5% giá trị doanh thu hoặc 87,5% số tiền thanh toán: partition có thể chứa giao dịch giá trị khác nhau. Vì Finance yêu cầu đủ 8/8, `gold.daily_revenue` ngày 15/12 phải bị chặn đến khi dữ liệu hoàn tất và đối soát đạt. Dashboard được phép hiển thị bản 14/12 với nhãn `as_of=2026-12-14` và `STALE`; không trình bày nó như doanh thu ngày 15/12.

`gold.daily_orders` và `gold.stock_summary` có thể publish ngày 15/12 nếu quality gate và lịch vận hành riêng đã đạt. Cần xác nhận bằng metric rằng tài nguyên pool Orders/Inventory không bị starve và các bản publish thật sự đúng hạn. Nếu một data product khác có dependency ngầm tới Payments, kết luận phải cập nhật theo lineage thực tế.

Khi file thứ tám được sửa, reprocess theo partition và snapshot đầu vào đã xác định, kiểm tra idempotency, số lượng, unique, đối soát nghiệp vụ rồi mới publish Revenue. Không tự lấp giao dịch còn thiếu bằng `0` hoặc thay đổi ngưỡng critical để đủ deadline.

## 14. Checklist triển khai giới hạn phạm vi ảnh hưởng

- [ ] Đã vẽ dependency graph dữ liệu **và** bản đồ tài nguyên chung, có owner cho từng nguồn, workload và data product.
- [ ] Mỗi nguồn/pipeline có contract, data interval, retry/timeout budget, quy tắc quarantine và cơ chế xử lý late data.
- [ ] Worker pool, compute, queue, quota và identity giảm khả năng một job chiếm hết tài nguyên hoặc quyền của nhóm khác.
- [ ] Batch/streaming có state/checkpoint/source locator, idempotency và chính sách replay/backfill an toàn.
- [ ] Task publish chỉ chạy khi đầu vào và quality gate bắt buộc đạt; có staging, snapshot hoặc manifest để tránh thấy dữ liệu dở.
- [ ] Có quy tắc rõ cho `FAILED`, `BLOCKED`, `STALE`, partial release, cùng cách hiển thị `as_of` và coverage cho consumer.
- [ ] Dashboard/alert đo cả hạ tầng, backlog, affected products, data quality, freshness và timeliness.
- [ ] Sự cố được khoanh vùng theo source/partition/kỳ, gắn owner, severity, consumer impact và thời gian khôi phục.
- [ ] Đã diễn tập lỗi nguồn, poison record, compute starvation, sink failure và replay hai lần với điều kiện PASS kiểm chứng được.
- [ ] Không mở rộng quyền, bỏ quality gate hay reset checkpoint/offset để xử lý sự cố khi chưa có đánh giá tác động và phương án phục hồi.
- [ ] Sau khôi phục đã đối soát bản ghi, snapshot, lineage và cập nhật trạng thái catalog/consumer.

**Điểm cần nhớ:** Độ tin cậy vận hành không đòi hỏi mọi thành phần luôn chạy thành công. Nó đòi hỏi **một lỗi được nhận diện đúng, không phá các nhánh độc lập, không biến dữ liệu thiếu/sai thành kết quả “thành công”, và có đường khôi phục được kiểm chứng**. Trong Data Engineering, giới hạn phạm vi ảnh hưởng phải được thiết kế đồng thời ở lớp dữ liệu, compute, điều phối, quyền và lần phát hành, rồi xác nhận bằng telemetry, kiểm thử và runbook.
