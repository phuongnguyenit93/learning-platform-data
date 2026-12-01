# Kiểm kê dữ liệu quan trọng, nguồn chuẩn và chủ sở hữu

Một dịch vụ có thể triển khai thành công nhưng vẫn chưa sẵn sàng vận hành nếu nhóm không biết dữ liệu quan trọng đang nằm ở đâu, hệ thống nào có quyền ghi chính thức, thành phần nào chỉ giữ bản sao và ai chịu trách nhiệm khi dữ liệu sai lệch. Khi xảy ra sự cố, việc không xác định được nguồn chuẩn có thể khiến đội vận hành sửa nhầm bản sao, ghi đè dữ liệu mới bằng dữ liệu cũ hoặc không thể đối soát giao dịch. Vì vậy, kiểm kê dữ liệu, xác định nguồn chuẩn và phân công chủ sở hữu là một phần của Operational Readiness Review (ORR).

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, quản lý dữ liệu liên kết với độ tin cậy, khả năng phục hồi, bảo mật, tính nhất quán, ứng phó sự cố và bàn giao. Bài học này hướng dẫn cách nhận diện dữ liệu quan trọng theo hành trình dịch vụ, lập bản đồ nguồn tạo và tiêu thụ dữ liệu, xác định system of record cho từng miền dữ liệu, phân công data owner/steward/custodian, ghi nhận luồng và quy tắc nhất quán, rồi tập hợp bằng chứng để reviewer xác minh.

## 1. Vì sao cần kiểm kê dữ liệu trước khi vận hành?

Trong một hệ thống phân tán, cùng một thông tin có thể xuất hiện ở nhiều nơi: cơ sở dữ liệu giao dịch, read replica, cache, search index, data warehouse, event stream, file export hoặc hệ thống của đối tác. Các bản sao có thể được cập nhật ở những thời điểm khác nhau và phục vụ mục đích khác nhau. Nếu không ghi rõ vai trò từng nơi, người vận hành khó biết nơi nào được phép thay đổi và nơi nào cần được tái tạo từ nguồn khác.

Kiểm kê dữ liệu giúp trả lời các câu hỏi:

- Dữ liệu nào là thiết yếu để dịch vụ cung cấp chức năng hoặc đáp ứng nghĩa vụ?
- Dữ liệu được tạo ở đâu, ai được phép ghi và hệ thống nào có thẩm quyền đối với từng thuộc tính?
- Những thành phần nào lưu bản sao, cache, projection hoặc dữ liệu đã biến đổi?
- Dữ liệu đi qua những luồng nào và thành phần nào phụ thuộc vào nó?
- Mức độ mới, chính xác và nhất quán cần đạt là gì?
- Nếu dữ liệu bị mất, sai lệch hoặc không truy cập được, ai quyết định và ai khôi phục?
- Có thể đối soát và chứng minh dữ liệu đã được phục hồi đầy đủ không?

Không phải mọi bảng hoặc file đều cần mức kiểm soát như nhau. Nhóm nên ưu tiên dữ liệu ảnh hưởng đến giao dịch, danh tính, quyền truy cập, trạng thái nghiệp vụ, tính toàn vẹn, nghĩa vụ lưu trữ hoặc khả năng khôi phục dịch vụ.

### 1.1. Dữ liệu quan trọng theo hành trình người dùng

Hãy bắt đầu từ hành trình và kết quả người dùng cần nhận được, sau đó lần theo dữ liệu hỗ trợ kết quả đó.

| Hành trình | Dữ liệu quan trọng | Rủi ro nếu sai hoặc mất |
|---|---|---|
| Đăng nhập | User ID, credential reference, trạng thái tài khoản, phiên và MFA state. | Người dùng không truy cập được hoặc tài khoản bị cấp quyền sai. |
| Đặt hàng | Order ID, dòng hàng, giá tại thời điểm đặt, trạng thái đơn, địa chỉ giao hàng. | Đơn hàng sai, trùng, thiếu hoặc không thể xử lý. |
| Thanh toán | Payment intent/transaction ID, số tiền, currency, provider reference, trạng thái đối soát. | Thu tiền trùng, mất giao dịch hoặc hiển thị trạng thái sai. |
| Tồn kho | SKU, số lượng khả dụng, reservation và movement record. | Bán vượt tồn hoặc giữ hàng không chính xác. |
| Quyền truy cập | Principal, role binding, entitlement và policy version. | Truy cập trái phép hoặc người dùng hợp lệ bị khóa. |
| Cấu hình vận hành | Feature state, routing rule, threshold và version. | Hành vi dịch vụ không nhất quán giữa các replica. |
| Audit | Actor, action, target, timestamp và kết quả. | Không thể điều tra hoặc chứng minh thao tác đã xảy ra. |

### 1.2. Phân loại theo mức độ quan trọng

Có thể phân loại dữ liệu theo tác động nếu mất, sai, lộ hoặc không truy cập được:

| Mức tham khảo | Đặc điểm | Ví dụ | Kỳ vọng vận hành |
|---|---|---|---|
| Critical | Ảnh hưởng trực tiếp đến giao dịch, danh tính, quyền hoặc nghĩa vụ pháp lý. | Payment transaction, order state, account identity. | Owner rõ, integrity check, backup/restore, reconciliation và kiểm soát truy cập chặt. |
| High | Cần thiết cho chức năng quan trọng nhưng có thể tái tạo hoặc khôi phục từ nguồn khác trong điều kiện xác định. | Search projection, inventory read model, customer preference. | Có lineage, freshness objective, rebuild procedure và owner. |
| Operational | Hỗ trợ giám sát, điều phối và vận hành. | Queue metadata, job status, deployment state. | Có retention, khả năng truy vết và hướng dẫn khôi phục. |
| Derived / disposable | Có thể tạo lại từ nguồn chuẩn với chi phí và thời gian chấp nhận được. | Cache, temporary aggregation, precomputed view. | Xác định nguồn tái tạo, điều kiện invalidation và tác động khi mất. |

Tên mức và tiêu chí cụ thể tùy chính sách tổ chức. Một bản sao có thể là dữ liệu derived nhưng vẫn rất quan trọng trong thời gian phục hồi nếu việc tái tạo mất nhiều giờ. Mức quan trọng cần xét cả tác động kinh doanh và thời gian cần để tái tạo.

## 2. Phân biệt nguồn dữ liệu, system of record và bản sao

Các hệ thống thường có nhiều nguồn cung cấp dữ liệu. Điều quan trọng là xác định vai trò và thẩm quyền của từng nguồn, không chỉ liệt kê tên database.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Data source** | Nơi phát sinh hoặc cung cấp dữ liệu cho một luồng xử lý. | API đối tác gửi trạng thái giao dịch, ứng dụng tạo yêu cầu đặt hàng. |
| **System of record (SoR)** | Hệ thống được chỉ định làm nơi lưu giữ bản ghi chính thức cho một miền dữ liệu hoặc thuộc tính cụ thể. | Order Service sở hữu trạng thái đơn hàng. |
| **Authoritative source / nguồn chuẩn** | Nguồn được tổ chức công nhận là có thẩm quyền khi xác định giá trị đúng cho dữ liệu hoặc thuộc tính. | Payment ledger là nguồn chuẩn cho trạng thái ghi nhận thanh toán. |
| **Producer** | Thành phần tạo hoặc phát dữ liệu. | Order API phát sự kiện `OrderCreated`. |
| **Consumer** | Thành phần nhận và sử dụng dữ liệu. | Inventory Service tiêu thụ `OrderCreated` để giữ hàng. |
| **Replica** | Bản sao được duy trì từ nguồn khác, thường phục vụ khả năng đọc, tính sẵn sàng hoặc phân vùng. | Read replica của database đơn hàng. |
| **Cache** | Bản lưu tạm nhằm giảm độ trễ hoặc tải truy vấn. | Cache thông tin sản phẩm. |
| **Read model / projection** | Dữ liệu được biến đổi để phục vụ truy vấn hoặc một góc nhìn nghiệp vụ. | Search index hoặc customer order history. |
| **Data warehouse / lake** | Nơi tập hợp dữ liệu cho phân tích, báo cáo hoặc xử lý dữ liệu. | Kho dữ liệu tổng hợp doanh thu. |

### 2.1. Nguồn chuẩn cần được xác định theo miền hoặc thuộc tính

Không phải lúc nào cũng có một database duy nhất làm nguồn chuẩn cho toàn bộ một đối tượng. Một bản ghi khách hàng có thể chứa thông tin định danh do Identity Service sở hữu, địa chỉ giao hàng do Customer Profile Service quản lý và trạng thái ưu đãi do Loyalty Service quyết định. Khi đó, cần xác định thẩm quyền theo miền hoặc thuộc tính, đồng thời ghi cách tổng hợp thành một góc nhìn.

Ví dụ với đơn hàng:

- Order Service là nguồn chuẩn cho trạng thái vòng đời đơn hàng.
- Payment Service hoặc ledger là nguồn chuẩn cho trạng thái ghi nhận giao dịch thanh toán.
- Inventory Service là nguồn chuẩn cho reservation và số lượng tồn kho theo SKU.
- Search index chỉ là projection phục vụ tìm kiếm, không được dùng để quyết định trạng thái thanh toán.

Khi hai nguồn mâu thuẫn, không nên chọn bản ghi mới hơn theo timestamp một cách máy móc. Cần dựa vào quy tắc ownership, transaction semantics, event version, idempotency và reconciliation đã được thiết kế.

### 2.2. Bản sao không có quyền ghi tùy tiện

Read replica, cache, search index và data warehouse thường không phải nơi sửa dữ liệu nghiệp vụ gốc. Nếu người vận hành sửa trực tiếp một projection, thay đổi có thể bị ghi đè khi pipeline chạy lại hoặc tạo ra sai lệch giữa các hệ thống.

Trước khi sửa dữ liệu, hãy xác định:

1. Hệ thống nào là nguồn chuẩn cho thuộc tính bị ảnh hưởng?
2. Có API hoặc workflow được hỗ trợ để thay đổi dữ liệu không?
3. Thay đổi có cần audit, phê duyệt hoặc dual control không?
4. Các bản sao được cập nhật bằng event, CDC, batch hay rebuild?
5. Cần đối soát những hệ thống tiêu thụ nào sau khi sửa?

Nếu dữ liệu ở projection sai, hướng xử lý thường là khắc phục nguồn hoặc pipeline rồi replay/rebuild projection theo quy trình. Cách làm cụ thể phụ thuộc khả năng replay, idempotency và thời hạn lưu event.

## 3. Lập bản đồ luồng dữ liệu và lineage

Data lineage mô tả dữ liệu được tạo, biến đổi, truyền và sử dụng qua các thành phần. Lineage có thể ở mức hệ thống, dataset, bảng, event hoặc thuộc tính. Mức chi tiết cần phù hợp với rủi ro và khả năng điều tra.

Một bản đồ luồng nên thể hiện:

- Nguồn phát sinh và điểm ghi đầu tiên.
- API, event, message topic, CDC, batch hoặc ETL truyền dữ liệu.
- Các bước validation, enrichment, masking, aggregation và transformation.
- Hệ thống lưu bản chính, replica, cache, projection và archive.
- Consumer quan trọng và hành động họ thực hiện.
- Độ trễ, thứ tự, retry, deduplication và cơ chế xử lý lỗi.
- Điểm kiểm tra integrity, reconciliation và audit.

```mermaid
flowchart LR
    U[Checkout API] --> O[(Order SoR)]
    O --> E[OrderCreated event]
    E --> I[Inventory Service]
    E --> P[Payment Orchestrator]
    O --> R[(Read replica)]
    R --> H[Order History API]
    E --> S[CDC / Analytics pipeline]
    S --> W[(Data Warehouse)]
    P --> L[(Payment Ledger SoR)]
    L --> Q[Payment status event]
    Q --> O
```

Sơ đồ chỉ minh họa. Với dịch vụ thực tế, cần ghi rõ chiều dữ liệu và thẩm quyền của từng thành phần. Ví dụ Payment Service phát trạng thái thanh toán; Order Service có thể cập nhật trạng thái tổng hợp đơn hàng theo event nhưng không được tự suy diễn rằng request timeout đồng nghĩa thanh toán thất bại.

### 3.1. Ghi rõ loại luồng

| Loại luồng | Đặc điểm | Rủi ro cần ghi nhận |
|---|---|---|
| Synchronous API | Caller chờ response từ provider. | Timeout, retry, partial failure và trạng thái không xác định. |
| Event/message | Producer phát event, consumer xử lý bất đồng bộ. | Duplicate, out-of-order, consumer lag và message poison. |
| Change Data Capture (CDC) | Ghi nhận thay đổi từ database log hoặc cơ chế tương đương. | Replication lag, schema change và checkpoint lỗi. |
| Batch/ETL | Đọc, biến đổi và ghi dữ liệu theo lịch hoặc đợt. | Job trùng, dữ liệu đến muộn, partial load và rerun. |
| Replication | Đồng bộ bản ghi giữa các node/vùng. | Lag, split brain, conflict và failover behavior. |
| Cache refresh | Làm mới bản sao tạm. | Stale data, invalidation race và cache stampede. |

### 3.2. Những metadata quan trọng của một luồng

Mỗi luồng nên ghi source, destination, protocol, schema/version, trigger, tần suất hoặc throughput, expected latency, ordering guarantee, delivery semantics, retry/DLQ, owner và cách kiểm tra. Với luồng quan trọng, cần nêu rõ nếu consumer chậm thì producer có thể tiếp tục đến mức nào và backlog được lưu ở đâu.

### 3.3. Phụ thuộc dữ liệu và tác động lan truyền

Một dataset có thể được nhiều dịch vụ sử dụng. Khi schema hoặc semantics thay đổi, tác động có thể lan tới consumer chưa được biết. Inventory cần ghi consumer chính và cách phát hiện consumer khác, chẳng hạn schema registry, access logs, query logs hoặc hợp đồng API. Trước khi ngừng field hoặc thay đổi kiểu dữ liệu, cần kiểm tra consumer và phiên bản đang sử dụng.

## 4. Xác định chủ sở hữu và trách nhiệm dữ liệu

Một dataset quan trọng phải có người hoặc vai trò chịu trách nhiệm. “Team Platform” hoặc “Engineering” quá chung nếu không chỉ ra ai quyết định định nghĩa, quyền truy cập, chất lượng và xử lý sự cố.

### 4.1. Các vai trò chính

| Vai trò | Trách nhiệm chính | Ví dụ quyết định |
|---|---|---|
| **Data owner** | Chịu trách nhiệm cuối cùng về mục đích, định nghĩa, mức quan trọng, quyền sử dụng và rủi ro của miền dữ liệu. | Ai được dùng dữ liệu thanh toán? Trường nào là trạng thái chính thức? |
| **Data steward** | Duy trì định nghĩa, metadata, quy tắc chất lượng, phân loại và quy trình xử lý sai lệch. | Quy tắc kiểm tra currency, trạng thái hợp lệ và duplicate key là gì? |
| **Data custodian / platform owner** | Quản lý hạ tầng lưu trữ, backup, access control, encryption, retention và phục hồi kỹ thuật. | Restore database ở đâu, quyền nào được phép và log audit lưu bao lâu? |
| **Service owner** | Chịu trách nhiệm dịch vụ sử dụng hoặc cung cấp dữ liệu trong bối cảnh vận hành. | Dịch vụ có thể tiếp tục hoạt động khi data store suy giảm không? |
| **Producer owner** | Bảo đảm dữ liệu được tạo/phát đúng schema và semantics. | Event có đúng version, key và timestamp không? |
| **Consumer owner** | Bảo đảm cách tiêu thụ, retry, deduplication và xử lý dữ liệu phù hợp hợp đồng. | Consumer có xử lý event duplicate hoặc out-of-order an toàn không? |
| **Security / privacy** | Hướng dẫn kiểm soát bảo mật, quyền truy cập, dữ liệu nhạy cảm và yêu cầu bảo vệ. | Có cần masking, encryption, audit hoặc hạn chế truy cập không? |

Trong nhóm nhỏ, một người có thể kiêm nhiều vai trò. Dù vậy, cần phân biệt trách nhiệm quyết định nghiệp vụ với trách nhiệm vận hành nền tảng. Người quản trị database không mặc nhiên là người có quyền quyết định ý nghĩa nghiệp vụ của dữ liệu.

### 4.2. RACI tham khảo

| Hoạt động | Data owner | Data steward | Custodian/platform | Service owner | Security/privacy |
|---|---|---|---|---|---|
| Định nghĩa dữ liệu và nguồn chuẩn | A | R | C | C | C |
| Phân loại và quy tắc chất lượng | A | R | C | C | C |
| Backup/restore kỹ thuật | C | C | R/A theo cơ chế tổ chức | C | C |
| Cấp quyền sử dụng dữ liệu | A | C | R | C | C |
| Điều tra sai lệch nghiệp vụ | A | R | C | R | C |
| Điều tra mất dữ liệu/hạ tầng | C | C | R | A/R | C |
| Thay đổi schema/hợp đồng | A | R | C | R | C |
| Chấp nhận rủi ro dữ liệu | A hoặc decision authority được ủy quyền | C | C | C | C |

RACI chỉ là ví dụ để bắt đầu thảo luận. Tổ chức cần chỉ định một người chịu trách nhiệm cuối cùng cho mỗi quyết định quan trọng; không để nhiều vai trò cùng được ghi A mà không có quy tắc phân xử.

### 4.3. Owner phải có khả năng hành động

Tên owner trong catalog không đủ nếu người đó không có quyền điều phối hoặc không biết cách liên hệ. Với mỗi owner, ghi nhóm, kênh liên hệ, người thay thế, phạm vi quyết định và escalation path. Với dữ liệu critical, xác định ai có thể phê duyệt thay đổi khẩn cấp, restore, correction hoặc replay.

## 5. Metadata cần có trong data inventory

Data inventory là danh mục có thể tra cứu, dùng để hiểu dữ liệu, nơi lưu, quyền hạn, chất lượng và phụ thuộc. Không cần đưa giá trị dữ liệu thực hoặc bản ghi khách hàng vào inventory.

Các trường metadata nên cân nhắc:

| Nhóm | Trường metadata | Mục đích |
|---|---|---|
| Định danh | Dataset/entity name, ID, domain, description, schema/version. | Biết đang nói về loại dữ liệu nào và phiên bản nào. |
| Nghiệp vụ | Business purpose, criticality, user journey, process owner. | Hiểu dữ liệu hỗ trợ chức năng gì và tác động nếu lỗi. |
| Ownership | Data owner, steward, custodian, producer/consumer owner, contact. | Biết ai quyết định và ai xử lý. |
| Authority | System of record, authoritative attributes, write path, correction process. | Biết nơi có thẩm quyền và cách sửa đúng. |
| Storage | Database/bucket/topic/table, region, environment, replica/cache. | Biết dữ liệu nằm ở đâu và các bản sao nào tồn tại. |
| Flow/lineage | Producer, consumer, transformation, transport, schedule. | Truy vết luồng và tác động thay đổi. |
| Consistency | Consistency model, ordering, idempotency, freshness, replication lag. | Biết mức nhất quán và độ trễ được chấp nhận. |
| Quality/integrity | Validation rules, uniqueness, referential integrity, reconciliation. | Xác minh dữ liệu đúng và đầy đủ. |
| Security/privacy | Classification, sensitivity, access group, encryption, masking. | Bảo vệ dữ liệu và giới hạn sử dụng. |
| Lifecycle | Retention, archive, deletion, legal hold, backup. | Quản lý dữ liệu từ tạo đến xóa. |
| Recovery | RPO, RTO, backup source, restore procedure, rebuild strategy. | Đánh giá khả năng phục hồi. |
| Observability | Freshness metric, lag, error count, reconciliation status, alert. | Phát hiện dữ liệu chậm, thiếu hoặc sai. |
| Evidence | Catalog link, schema registry, backup report, test result, last review. | Cho reviewer xác minh nhận định. |

Chọn metadata theo rủi ro. Với cache có thể tái tạo, owner, source, TTL, invalidation và rebuild procedure có thể quan trọng hơn retention dài hạn. Với payment ledger, integrity, audit, access, retention, reconciliation và restore evidence thường quan trọng hơn mô tả storage chung.

### 5.1. Mẫu data inventory

| Data ID | Miền / dataset | Nguồn chuẩn | Owner | Consumer chính | Mức quan trọng |
|---|---|---|---|---|---|
| DATA-ORD-01 | Order state | Order Service database | Commerce Data Owner | Order API, History, Fulfillment | Critical |
| DATA-PAY-02 | Payment ledger | Payment Ledger | Payments Data Owner | Reconciliation, Order Orchestrator | Critical |
| DATA-INV-03 | Inventory reservation | Inventory Service | Supply Data Owner | Checkout, Fulfillment | Critical |
| DATA-CAT-04 | Product search projection | Catalog source → Search index | Catalog Data Owner | Search API | High / derived |
| DATA-ANA-05 | Sales aggregate | Warehouse pipeline | Analytics Data Owner | Reporting | Operational / derived |

Các tên trên là ví dụ. Trong inventory thực tế, mỗi bản ghi cần link đến schema, nơi lưu, môi trường, region, lineage, retention, access policy và ngày rà soát.

### 5.2. Mẫu YAML metadata

```yaml
data_asset:
  id: DATA-ORD-01
  name: order_state
  domain: commerce
  description: Trạng thái vòng đời chính thức của đơn hàng
  criticality: critical
  system_of_record:
    service: order-service
    datastore: orders-primary
    authoritative_attributes:
      - order_status
      - order_total
      - order_version
  ownership:
    data_owner: commerce-data-owner
    steward: commerce-data-steward
    custodian: database-platform
    service_owner: commerce-service-owner
  consumers:
    - fulfillment-service
    - order-history-api
    - customer-notification
  consistency:
    model: authoritative-write-with-eventual-read-models
    read_your_writes: true
    read_model_freshness_target: "5 seconds"
  integrity:
    rules:
      - order_id_unique
      - order_total_matches_line_items
      - state_transition_valid
  recovery:
    rpo: "5 minutes"
    rto: "30 minutes"
  lifecycle:
    retention_policy: "commerce-order-retention-policy"
  evidence:
    schema: "schema-registry/order-state/v3"
    lineage: "catalog/commerce/order-state"
    last_reviewed: "2026-12-01"
```

Đây là ví dụ metadata, không phải schema bắt buộc. Các mục tiêu RPO/RTO và freshness phải được xác định theo yêu cầu thực tế. Không đưa dữ liệu cá nhân, credential hoặc bản ghi nghiệp vụ vào file catalog nếu không cần thiết.

## 6. Xác định quy tắc nhất quán và chất lượng dữ liệu

Biết nguồn chuẩn chưa đủ; nhóm còn phải hiểu các bản sao cập nhật như thế nào và người dùng có thể quan sát dữ liệu cũ trong bao lâu. Mức nhất quán cần phù hợp với ý nghĩa nghiệp vụ.

### 6.1. Các mô hình nhất quán thường gặp

| Mô hình | Ý nghĩa | Trường hợp có thể phù hợp |
|---|---|---|
| Strong consistency | Sau khi thao tác ghi hoàn tất theo hợp đồng, các lần đọc liên quan quan sát được giá trị mới nhất theo mô hình hệ thống. | Trạng thái cần quyết định giao dịch hoặc quyền truy cập tức thời. |
| Eventual consistency | Nếu không có cập nhật mới và hệ thống tiếp tục hoạt động, các bản sao sẽ hội tụ sau một khoảng thời gian. | Search index, analytics projection hoặc read model có freshness objective. |
| Read-your-writes | Client đọc lại thấy thay đổi do chính mình vừa ghi theo phạm vi được đảm bảo. | Cập nhật hồ sơ hoặc trạng thái người dùng cần hiển thị ngay cho người vừa thao tác. |
| Monotonic reads | Một client không quan sát phiên bản dữ liệu lùi về cũ hơn trong cùng ngữ cảnh được đảm bảo. | Timeline hoặc trạng thái giao dịch được đọc qua nhiều replica. |
| Causal consistency | Các thao tác có quan hệ nhân quả được quan sát theo thứ tự tương ứng. | Luồng event hoặc dữ liệu phân tán có quan hệ phụ thuộc. |

Đây là các khái niệm ở mức mô hình. Cơ sở dữ liệu và hệ thống message có thể cung cấp bảo đảm khác nhau theo transaction, session, key, region hoặc cấu hình. Không nên gắn nhãn “strong” hay “eventual” cho cả ứng dụng nếu các đường đọc/ghi có semantics khác nhau.

### 6.2. Freshness và replication lag

Freshness mô tả dữ liệu có mới đủ cho mục đích sử dụng hay không. Replication lag hoặc consumer lag là độ trễ giữa nguồn và bản sao/consumer. Một read model có thể chấp nhận trễ vài giây, nhưng payment status hoặc access revocation có thể yêu cầu mức chặt hơn.

Với mỗi bản sao, ghi:

- Nguồn chuẩn và phương pháp đồng bộ.
- Độ trễ mục tiêu và ngưỡng cảnh báo.
- Cách đo lag (timestamp, offset, sequence/version hoặc watermark).
- Hành vi khi lag vượt ngưỡng: hiển thị stale marker, đọc từ source, chờ hoặc từ chối thao tác.
- Cách rebuild/replay và kiểm tra dữ liệu sau phục hồi.

Không dùng timestamp đơn lẻ nếu đồng hồ giữa các hệ thống có thể lệch. Offset, transaction sequence hoặc version từ nguồn có thể đáng tin cậy hơn để so sánh tiến độ.

### 6.3. Quy tắc integrity và data quality

Các quy tắc phổ biến:

- **Completeness:** trường hoặc bản ghi bắt buộc không bị thiếu.
- **Uniqueness:** khóa hoặc định danh không tạo bản ghi trùng ngoài quy tắc cho phép.
- **Validity:** giá trị nằm trong miền, schema hoặc trạng thái hợp lệ.
- **Consistency:** các trường và hệ thống liên quan không mâu thuẫn theo quy tắc nghiệp vụ.
- **Referential integrity:** tham chiếu đến entity tồn tại và hợp lệ.
- **Accuracy:** dữ liệu phản ánh đúng sự kiện hoặc thực thể trong thế giới nghiệp vụ.
- **Freshness:** dữ liệu được cập nhật trong thời gian yêu cầu.
- **Reconciliation:** tổng hợp hoặc đối chiếu giữa nguồn và bản sao khớp theo tiêu chí.

Một rule tốt cần mô tả phạm vi, cách tính, ngưỡng, tần suất, owner và hành động khi vi phạm. Ví dụ, `order_total_matches_line_items` phải nêu cách tính thuế, giảm giá, phí vận chuyển và rounding; nếu không, hai hệ thống có thể cho kết quả khác nhau nhưng đều nghĩ mình đúng.

## 7. Xác định quyền ghi và xử lý xung đột

Một trong những rủi ro lớn nhất là nhiều thành phần cùng có thể ghi một thuộc tính mà không có quy tắc phân xử. Inventory cần ghi rõ write authority và cách xử lý conflict.

### 7.1. Single-writer và multi-writer

- **Single-writer:** một hệ thống/leader được chỉ định xử lý ghi chính thức cho một miền hoặc partition. Các consumer khác gửi command hoặc event đến nguồn đó.
- **Multi-writer:** nhiều node hoặc hệ thống có thể ghi; cần cơ chế conflict resolution, versioning, causal ordering hoặc quy tắc nghiệp vụ rõ.

Multi-writer không tự động sai, nhưng làm tăng độ phức tạp. Cần xác định conflict có thể xảy ra, cách phát hiện, ai quyết định giá trị đúng và cách tránh mất cập nhật. Last-write-wins có thể không phù hợp với dữ liệu tài chính hoặc trạng thái nghiệp vụ nếu timestamp không phản ánh thứ tự sự kiện thật.

### 7.2. Version, optimistic concurrency và idempotency

Version hoặc sequence number giúp phát hiện cập nhật dựa trên bản ghi cũ. Optimistic concurrency có thể từ chối ghi nếu version hiện tại khác version caller đọc. Idempotency key giúp một thao tác gửi lại không tạo side effect lặp.

Với event, cần ghi event ID, aggregate/entity ID, version/sequence, event time và schema version. Consumer nên có cơ chế deduplicate và xử lý event out-of-order theo hợp đồng. Không phải mọi broker bảo đảm exactly-once end-to-end; cần mô tả delivery semantics thực tế và cách ứng dụng đạt kết quả nghiệp vụ mong muốn.

### 7.3. Reconciliation

Reconciliation so sánh các nguồn hoặc bản sao để phát hiện chênh lệch. Quy trình cần xác định:

- Nguồn nào được coi là chuẩn cho phép đối chiếu.
- Khóa ghép và cửa sổ dữ liệu.
- Cách xử lý late-arriving event và transaction chưa hoàn tất.
- Ngưỡng sai lệch và phân loại lỗi.
- Ai phê duyệt correction và cách audit.
- Cách xác nhận chênh lệch đã được xử lý.

Không tự động ghi đè dữ liệu chỉ vì hai hệ thống khác nhau. Trước hết cần xác định đó là lag hợp lệ, dữ liệu chưa hoàn tất, duplicate, lỗi transform hay sai lệch thực sự.

## 8. Phân loại, bảo vệ và vòng đời dữ liệu

Data inventory cần ghi phân loại dữ liệu và các kiểm soát liên quan. Dữ liệu có thể chứa thông tin công khai, nội bộ, bí mật kinh doanh, dữ liệu cá nhân, dữ liệu xác thực hoặc dữ liệu có nghĩa vụ lưu trữ. Việc phân loại cần theo chính sách tổ chức và quy định áp dụng.

Các câu hỏi cần trả lời:

- Dữ liệu có nhạy cảm hoặc có thể nhận diện cá nhân không?
- Ai được phép đọc, ghi, export hoặc xóa?
- Có cần encryption at rest/in transit, masking hoặc tokenization không?
- Audit log cần lưu sự kiện truy cập và thay đổi nào?
- Dữ liệu được giữ trong bao lâu, khi nào archive hoặc xóa?
- Có legal hold, data residency hoặc yêu cầu xóa trên bản sao không?
- Backup, replica, cache và warehouse có cùng quy tắc retention không?

Xóa dữ liệu khỏi nguồn chính không đồng nghĩa dữ liệu đã biến mất khỏi mọi bản sao. Cần hiểu retention của backup, archive, CDC log, analytics, export và cache. Quy trình xóa phải xác định cách xử lý các bản sao và thời điểm dữ liệu hết hạn theo policy.

## 9. Quy trình kiểm kê dữ liệu trước ORR

### Bước 1: Chốt phạm vi dịch vụ và hành trình

Ghi rõ service, release, môi trường, chức năng trọng yếu và các hành trình người dùng. Xác định những trạng thái nghiệp vụ hoặc dữ liệu nếu mất/sai sẽ ảnh hưởng đến availability, integrity, security hoặc khả năng phục hồi.

### Bước 2: Thu thập danh sách dataset/entity

Lấy thông tin từ schema, database catalog, event/topic registry, API contract, object storage, config catalog, data pipeline và tài liệu kiến trúc được duy trì. Liệt kê dataset quan trọng cùng mô tả, schema/version, nơi lưu và môi trường. Đừng dừng ở tên database; cần chỉ ra entity hoặc miền dữ liệu có ý nghĩa.

### Bước 3: Xác định nguồn chuẩn và write authority

Với mỗi miền hoặc thuộc tính, xác định SoR, thành phần được phép ghi, cách thay đổi chính thức, transaction boundary và quy tắc xử lý conflict. Ghi rõ replica/cache/projection chỉ là bản sao hay có vai trò đặc biệt nào.

### Bước 4: Vẽ lineage và consumer

Lần theo dữ liệu từ producer qua API/event/CDC/batch đến storage và consumer. Ghi schema, version, ordering, delivery semantics, retry, lag và owner. Xác định consumer quan trọng có thể bị ảnh hưởng khi schema hoặc dữ liệu thay đổi.

### Bước 5: Chỉ định owner và steward

Chọn data owner có thẩm quyền nghiệp vụ, steward duy trì metadata/chất lượng và custodian quản lý nền tảng. Xác nhận contact, backup contact, quyền quyết định và escalation.

### Bước 6: Xác định consistency và quality objectives

Ghi consistency model theo từng luồng đọc/ghi, freshness target, integrity rules, reconciliation cadence, duplicate/out-of-order behavior và các ngưỡng cảnh báo. Liên kết mục tiêu với SLI/SLO hoặc acceptance criteria phù hợp.

### Bước 7: Kiểm tra lifecycle, access và recovery

Xác nhận classification, access policy, encryption, audit, retention, backup, RPO/RTO, restore test và rebuild procedure. Đảm bảo dữ liệu critical có thể phục hồi và đối soát trong mục tiêu đã duyệt.

### Bước 8: Xác minh bằng chứng

Reviewer kiểm tra schema/catalog, policy, lineage, backup/restore result, quality metrics và reconciliation evidence. Phân biệt bằng chứng hiện hành với tài liệu thiết kế chưa được triển khai.

### Bước 9: Ghi gap và quyết định

Mỗi khoảng trống cần có mức tác động, owner, hạn, hành động và điều kiện đóng. Nếu chưa xác định được nguồn chuẩn hoặc không có owner cho dữ liệu critical, cần ghi rõ ảnh hưởng đến readiness và chuyển đúng decision owner.

## 10. Bằng chứng cần lưu trong hồ sơ ORR

| Nhóm | Bằng chứng | Điều reviewer cần xác minh |
|---|---|---|
| Data inventory | Catalog/danh sách dataset có owner và classification. | Dataset trọng yếu đã được nhận diện và có owner. |
| System of record | Architecture decision, data contract hoặc service ownership record. | Nguồn chuẩn và write authority rõ cho từng miền/thuộc tính. |
| Schema and contract | Schema registry, API/event contract, version policy. | Producer/consumer hiểu cùng semantics và thay đổi có kiểm soát. |
| Lineage | Sơ đồ luồng, CDC/ETL metadata, consumer list. | Có thể truy vết producer, transform, storage và consumer. |
| Consistency | Tài liệu semantics, freshness/lag dashboard và test. | Mức nhất quán đáp ứng hành trình và sai lệch được phát hiện. |
| Data quality | Validation rules, integrity checks và reconciliation report. | Quy tắc quan trọng được thực thi và có owner xử lý lỗi. |
| Ownership | Owner/steward/custodian list, contact và RACI. | Người có thẩm quyền và người xử lý được xác định. |
| Access/security | Access policy, encryption, audit, masking và review. | Dữ liệu chỉ được truy cập theo quyền và được bảo vệ. |
| Lifecycle | Retention/deletion policy và archive/backup scope. | Dữ liệu và bản sao được quản lý đúng vòng đời. |
| Recovery | Backup report, restore test, RPO/RTO và rebuild procedure. | Dữ liệu critical có thể khôi phục và xác minh. |
| Operations | Runbook xử lý drift, lag, duplicate, replay và correction. | Người trực biết cách điều tra mà không sửa nhầm nguồn. |

Evidence register nên ghi mã, tiêu chí liên quan, nguồn, thời điểm, môi trường, owner, reviewer và giới hạn. Không đưa dữ liệu khách hàng thật, password, token hoặc private key vào gói ORR. Dùng dữ liệu mẫu đã ẩn danh hoặc metadata đủ để xác minh.

### 10.1. Mẫu data ownership matrix

| Data domain | System of record | Data owner | Steward | Custodian | Escalation |
|---|---|---|---|---|---|
| Orders | Order Service DB | Commerce Data Owner | Order Steward | Database Platform | Commerce on-call |
| Payments | Payment Ledger | Payments Data Owner | Payments Steward | Payments Platform | Payments incident lead |
| Inventory | Inventory Service DB | Supply Data Owner | Inventory Steward | Database Platform | Supply on-call |
| Identity | Identity Provider | Identity Data Owner | IAM Steward | Security Platform | Security on-call |

### 10.2. Mẫu evidence record

```yaml
evidence_id: EV-DATA-001
criterion_id: ORR-DATA-OWNERSHIP-01
asset_id: DATA-ORD-01
title: Nguồn chuẩn và owner của trạng thái đơn hàng
source: "Catalog / architecture decision / schema registry reference"
captured_at: "2026-12-01T10:00:00+07:00"
scope:
  environment: production
  service: order-service
  dataset: order_state
evidence_owner: commerce-data-steward
reviewer: orr-reviewer
result: accepted
limitations:
  - "Read model history có độ trễ eventual consistency theo mục tiêu riêng"
```

Đây là cấu trúc minh họa. `source` nên trỏ đến nguồn nội bộ có thể truy cập và có thẩm quyền; không dùng placeholder trong hồ sơ review thực tế.

## 11. Ví dụ xuyên suốt: dữ liệu đơn hàng và thanh toán

Giả sử hệ thống thương mại điện tử có Checkout API, Order Service, Payment Service, Inventory Service, Search/History projection và Data Warehouse.

### 11.1. Xác định nguồn chuẩn

| Dữ liệu | Nguồn chuẩn | Bản sao/consumer | Quy tắc quan trọng |
|---|---|---|---|
| Order state | Order Service database | Order History, Fulfillment, Warehouse | Chỉ Order Service cập nhật state theo state machine đã duyệt. |
| Payment transaction | Payment Ledger | Order Orchestrator, Reconciliation, Warehouse | Payment status được xác định từ provider/ledger; timeout không đồng nghĩa thất bại. |
| Inventory reservation | Inventory Service | Checkout, Fulfillment | Reservation có expiry và release/commit rule. |
| Product search document | Catalog source → Search index | Search API | Index là projection, có thể rebuild từ catalog. |
| Sales aggregate | Order/Payment events → Warehouse | Reporting | Dữ liệu phân tích có freshness target riêng, không dùng làm trạng thái giao dịch realtime. |

### 11.2. Trường hợp trạng thái không rõ

Checkout gửi yêu cầu thanh toán và nhận timeout. Payment Provider có thể đã xử lý giao dịch nhưng response không đến. Order Service không được tự đánh dấu payment failed chỉ dựa trên timeout. Nó cần giữ trạng thái pending/unknown theo mô hình nghiệp vụ, dùng idempotency/reference để truy vấn hoặc đối soát với Payment Service/ledger, rồi cập nhật order theo event hoặc kết quả xác minh.

Nếu Order History projection vẫn hiển thị pending trong vài giây sau khi ledger đã ghi success, đây có thể là lag hợp lệ nếu nằm trong freshness objective. Nếu lag vượt ngưỡng, cần cảnh báo và điều tra consumer lag. Không sửa trực tiếp search/history projection để “làm cho màn hình đúng”; cần kiểm tra event pipeline và rebuild/replay theo quy trình.

### 11.3. Bằng chứng readiness

Trước ORR, nhóm cần chứng minh:

- Order Service và Payment Ledger có owner và write authority rõ.
- Event contract có version, event ID, entity ID và semantics trạng thái.
- Consumer xử lý duplicate và out-of-order theo hợp đồng.
- Payment reconciliation phát hiện giao dịch pending hoặc lệch trạng thái.
- Read model có freshness objective và metric lag.
- Backup/restore của nguồn chuẩn đã được thử; kết quả đối soát sau restore được xác minh.
- Runbook mô tả cách xử lý giao dịch không xác định mà không tạo charge/order trùng.

## 12. Quản lý thay đổi schema và hợp đồng dữ liệu

Schema thay đổi có thể ảnh hưởng đến producer, consumer, ETL, reporting và các công cụ vận hành. Một thay đổi nhỏ như đổi tên field hoặc thay ý nghĩa enum có thể làm consumer cũ đọc sai dữ liệu.

Trước khi thay đổi schema:

1. Xác định data owner và producer/consumer owner liên quan.
2. Tra lineage và consumer inventory để biết phạm vi tác động.
3. Xác định compatibility policy: backward, forward hoặc full compatibility theo nền tảng.
4. Dùng versioning hoặc migration strategy phù hợp.
5. Kiểm thử consumer hiện tại và phiên bản mới trong giai đoạn overlap.
6. Theo dõi lỗi parse, unknown field/enum, lag và data quality sau rollout.
7. Chỉ loại bỏ field/version cũ khi consumer đã chuyển đổi và có bằng chứng.

Với thay đổi có nguy cơ mất dữ liệu, cần backup, migration rehearsal, rollback/forward-fix plan và người phê duyệt. Rollback ứng dụng không phải lúc nào cũng đảo ngược được schema/data migration; phải đánh giá tính tương thích hai chiều.

## 13. Xử lý dữ liệu sai lệch, thiếu owner hoặc chưa rõ nguồn chuẩn

Không phải mọi khoảng trống đều là lỗi đã xác định. Hãy phân biệt câu hỏi cần làm rõ với finding đã chứng minh.

| Tình huống | Cách ghi nhận | Bước tiếp theo |
|---|---|---|
| Chưa biết dataset có owner hay không | Clarification | Tra catalog và yêu cầu service/domain lead xác nhận người chịu trách nhiệm. |
| Hai hệ thống cùng tuyên bố là nguồn chuẩn | Finding hoặc clarification tùy mức độ đã xác minh | Làm rõ ownership theo miền/thuộc tính và quyết định có thẩm quyền. |
| Read model lag vượt mục tiêu | Finding | Kiểm tra consumer lag, partition, retry, throughput và freshness impact. |
| Không có reconciliation cho giao dịch critical | Finding | Thiết kế đối soát, owner, cadence, threshold và quy trình correction. |
| Backup tồn tại nhưng chưa restore test | Finding / gap | Thực hiện restore exercise và xác minh integrity/RPO/RTO. |
| Schema có consumer không rõ | Clarification | Kiểm tra registry, access/query logs và xác nhận consumer owner. |
| Dữ liệu nhạy cảm xuất hiện trong log/export | Finding | Giới hạn truy cập, masking/redaction, retention và kiểm tra bản sao. |

### 13.1. Cấu trúc clarification

Một câu hỏi làm rõ nên ghi:

- Mã tham chiếu và dataset/field liên quan.
- Điều đã biết cùng nguồn bằng chứng.
- Điểm chưa rõ hoặc mâu thuẫn.
- Câu hỏi cụ thể cần owner trả lời.
- Bằng chứng cần bổ sung.
- Người phụ trách và hạn.
- Tác động đến readiness nếu chưa làm rõ.

Ví dụ: “Order Service và Reporting DB đều được tài liệu nhóm ghi là nguồn chuẩn cho `order_status`. Hãy xác nhận hệ thống có thẩm quyền ghi trạng thái và cách Reporting DB nhận thay đổi. Cần data contract hoặc architecture decision và owner xác nhận trước ORR.”

### 13.2. Cấu trúc finding

Finding cần có mô tả vấn đề, tiêu chí liên quan, bằng chứng, tác động, mức độ, hành động, owner, hạn và điều kiện đóng. Nếu rủi ro được chấp nhận, phải ghi decision owner, lý do, phạm vi, biện pháp giảm thiểu và thời điểm xem xét lại.

Không đánh dấu finding đóng chỉ vì đã tạo ticket hoặc sửa một bản sao. Cần kiểm tra nguồn chuẩn, pipeline, consumer và kết quả đối soát sau khắc phục.

## 14. Duy trì inventory và ownership trong vận hành

Data inventory dễ lỗi thời khi dịch vụ thêm bảng, event, consumer hoặc vùng triển khai. Cần tích hợp cập nhật catalog vào quy trình thay đổi thay vì chỉ rà soát một lần trước production.

Các trigger nên yêu cầu xem lại inventory:

- Thêm hoặc bỏ dataset, table, topic, bucket, event hoặc API field.
- Thay system of record, write path, database, region hoặc data platform.
- Thêm consumer, ETL, CDC hoặc tích hợp đối tác.
- Thay consistency model, replication topology, retention hoặc RPO/RTO.
- Thay owner, steward, custodian hoặc nhóm trực.
- Thay schema, semantics, classification hoặc access policy.
- Sự cố dữ liệu, restore, reconciliation hoặc phát hiện sai lệch.

Trong vận hành định kỳ, theo dõi:

- Dataset quan trọng chưa có owner hoặc owner không còn hoạt động.
- Consumer không rõ hoặc không còn sử dụng.
- Schema/version cũ vẫn được gọi.
- Replication/consumer lag vượt mục tiêu.
- Data quality rule thất bại hoặc reconciliation drift.
- Backup/restore test quá hạn theo chính sách.
- Access review, retention hoặc deletion task chưa hoàn tất.
- Catalog metadata không khớp cấu hình thực tế.

Service owner nên bảo đảm inventory được cập nhật khi thay đổi dịch vụ; data owner chịu trách nhiệm về định nghĩa và thẩm quyền; steward duy trì metadata/chất lượng; custodian cung cấp bằng chứng kỹ thuật. Nếu trách nhiệm thay đổi, phải bàn giao rõ ràng trước khi owner cũ rời vai trò.

## 15. Điều kiện nghiệm thu cho data inventory và ownership

| ID | Điều kiện nghiệm thu | Bằng chứng |
|---|---|---|
| DATA-INV-01 | Các dataset/entity trọng yếu của hành trình production được nhận diện và phân loại. | Data inventory có criticality, purpose và scope. |
| DATA-SOR-02 | Nguồn chuẩn và write authority được xác định theo miền hoặc thuộc tính. | Service/data contract, architecture decision và owner confirmation. |
| DATA-LINEAGE-03 | Producer, consumer, transformation và luồng dữ liệu quan trọng có thể truy vết. | Lineage diagram, schema registry, event/CDC/ETL metadata. |
| DATA-OWN-04 | Mỗi dataset critical có data owner, steward và custodian/đầu mối vận hành phù hợp. | Ownership matrix, contact và escalation path. |
| DATA-CONS-05 | Consistency model, freshness target và replication/consumer lag được định nghĩa. | Data contract, metrics, alert rule và test. |
| DATA-QUAL-06 | Quy tắc integrity/quality và reconciliation cho dữ liệu quan trọng có owner. | Validation, reconciliation report và finding workflow. |
| DATA-ACCESS-07 | Classification, access policy, encryption, audit và retention phù hợp. | Policy, access review và kiểm tra cấu hình. |
| DATA-REC-08 | Backup/restore hoặc rebuild của dữ liệu critical được kiểm chứng theo RPO/RTO. | Restore exercise, integrity check và recovery record. |
| DATA-SCHEMA-09 | Schema change có compatibility/versioning và kiểm tra consumer. | Migration plan, contract test và rollout evidence. |
| DATA-OPS-10 | Runbook xử lý drift, lag, duplicate, replay và correction có thể thực hiện. | Runbook đã review/diễn tập và owner xác nhận. |

Ngưỡng freshness, RPO/RTO, retention và mức chất lượng phải được đặt theo yêu cầu dịch vụ. Không dùng giá trị minh họa trong bài làm tiêu chuẩn chung. Một tiêu chí chỉ đạt khi bằng chứng áp dụng đúng môi trường, phiên bản, dataset và luồng được đánh giá.

## 16. Những nhầm lẫn thường gặp

**Một database duy nhất là nguồn chuẩn cho mọi dữ liệu.** Nhiều miền hoặc thuộc tính có owner riêng. Hãy xác định thẩm quyền theo domain/attribute và quy tắc tổng hợp.

**Bản sao mới nhất luôn là đúng.** Timestamp có thể lệch, event có thể đến sai thứ tự và projection có thể chứa dữ liệu biến đổi. Dựa vào write authority, version và reconciliation.

**Read replica có thể sửa trực tiếp để khắc phục dữ liệu.** Thay đổi có thể bị ghi đè hoặc tạo divergence. Sửa qua nguồn chuẩn và pipeline được hỗ trợ.

**Có schema nghĩa là đã có lineage.** Schema chỉ mô tả cấu trúc; lineage còn cần producer, consumer, transformation, transport và owner.

**Có tên owner trong catalog là đủ.** Owner cần thẩm quyền, contact, người thay thế và khả năng điều phối quyết định.

**Eventual consistency nghĩa là có thể trễ tùy ý.** Cần freshness objective, lag metric, alert và hành vi khi vượt ngưỡng.

**Exactly-once của broker đảm bảo nghiệp vụ không trùng.** Kết quả end-to-end còn phụ thuộc transaction boundary, consumer side effect, retry và idempotency.

**Backup thành công chứng minh dữ liệu khôi phục được.** Cần restore test, integrity check và reconciliation sau khôi phục.

**Xóa dữ liệu khỏi database là xóa khỏi mọi nơi.** Backup, archive, cache, export và warehouse có vòng đời riêng cần được quản lý.

**Sửa projection là cách nhanh nhất để đồng bộ.** Cần khắc phục nguồn hoặc pipeline rồi replay/rebuild có kiểm soát để giữ lineage.

## 17. Checklist thực hành trước ORR

- [ ] Đã xác định hành trình và dataset/entity quan trọng cho production.
- [ ] Mỗi dataset có mô tả, domain, schema/version, criticality và purpose.
- [ ] Nguồn chuẩn và quyền ghi được xác định theo miền hoặc thuộc tính.
- [ ] Replica, cache, projection, warehouse và archive được phân biệt với SoR.
- [ ] Producer, consumer, transformation, event/API/CDC/batch flow có thể truy vết.
- [ ] Data owner, steward, custodian và service owner có contact/escalation rõ.
- [ ] Consistency model, ordering, idempotency, freshness và lag objective được ghi.
- [ ] Integrity/data quality rule và reconciliation có owner, cadence và ngưỡng.
- [ ] Schema contract/versioning và consumer compatibility được kiểm tra.
- [ ] Classification, access, encryption, audit, retention và deletion được xác định.
- [ ] Backup, restore/rebuild, RPO/RTO và integrity verification có bằng chứng.
- [ ] Runbook xử lý drift, duplicate, out-of-order, lag, replay và correction đã được review.
- [ ] Các khoảng trống có finding/clarification, owner, hạn và điều kiện đóng.
- [ ] Evidence có nguồn, timestamp, scope, reviewer và giới hạn rõ ràng.
- [ ] Thay đổi ownership hoặc kiến trúc có cơ chế cập nhật inventory.

Một dịch vụ sẵn sàng về dữ liệu khi nhóm biết dữ liệu nào cần bảo vệ, hệ thống nào có thẩm quyền đối với từng miền, ai chịu trách nhiệm, dữ liệu đi qua những luồng nào và các bản sao cần đáp ứng mức nhất quán ra sao. Inventory chỉ có giá trị khi được cập nhật theo thay đổi và liên kết với bằng chứng vận hành, phục hồi và đối soát. Điều đó giúp người trực đưa ra quyết định có căn cứ khi dữ liệu sai lệch, bị trễ hoặc cần khôi phục.
