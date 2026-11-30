# Chuyển đổi giữa các loại kho với tiêu chí đối soát được định nghĩa rõ

## 1. Bối cảnh: đổi công nghệ lưu trữ là đổi hợp đồng dữ liệu

Ứng dụng Java có thể lưu cùng một miền nghiệp vụ trong nhiều mô hình NoSQL: **document** trên MongoDB, **key-value** trên Redis, **wide-column** trên Cassandra và **graph** trên Neo4j. Khi hệ thống tăng tải hoặc thay đổi nhu cầu truy vấn, nhóm phát triển có thể muốn chuyển một luồng đọc từ MongoDB sang Cassandra, đưa trạng thái nóng vào Redis, xây graph từ dữ liệu document, hoặc thay đổi cả **kho ghi có thẩm quyền**.

Việc chuyển đổi này không đơn thuần là đọc toàn bộ record từ nguồn rồi `insert` vào đích. Hai hệ có thể khác nhau về khóa, partition, liên kết, giao dịch, thời điểm hết hạn, consistency, thứ tự ghi và khả năng phục hồi. Một migration vẫn có thể báo "100% record được copy" trong khi:

- Một đơn hàng bị ghi trùng khi worker retry, hoặc bị mất khi checkpoint tiến trước khi ghi thành công.
- Số tiền `1250.50` bị đổi thành `1250` do chuyển kiểu sai.
- Quan hệ khách hàng–đơn hàng ở graph bị nối nhầm tenant.
- Bản ghi đã xóa sống lại vì sự kiện cũ được replay sau snapshot.
- Truy vấn "đơn mới nhất theo khách hàng" cho kết quả sai thứ tự do Cassandra clustering key không phản ánh hợp đồng cũ.
- Giao dịch nhiều tài liệu trước đây được bảo đảm bởi MongoDB nhưng không còn bảo đảm tương đương sau khi đưa luồng ghi sang một bảng Cassandra hoặc vài key Redis.

Vì vậy, bài học này đặt **tiêu chí đối soát (reconciliation criteria) được định nghĩa từ trước** làm trung tâm. Chỉ công bố migration thành công khi có bằng chứng cho tính đầy đủ, chính xác, bất biến nghiệp vụ, quyền truy cập, độ mới và hành vi truy vấn ở kho đích; số lượng bản ghi chỉ là một trong nhiều chỉ báo.

Bài thuộc chương **Tiến hóa dữ liệu** trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, tập trung vào Java driver, mô hình document/key-value/wide-column/graph, lựa chọn truy vấn, nhất quán, transaction, mở rộng và xử lý lỗi khi dữ liệu chuyển từ loại kho này sang loại kho khác.

### 1.1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **thay đổi kho ghi chính**, **tạo bản đọc dẫn xuất**, **thay kho cache** và **di chuyển cùng một mô hình sang cluster khác**.
2. Viết **hợp đồng ánh xạ dữ liệu** chỉ rõ khóa, dữ liệu nguồn, biến đổi, khả năng mất thông tin, TTL, xóa, tenant/ACL và phiên bản schema.
3. Thiết kế **bộ tiêu chí đối soát có oracle rõ ràng**, phân biệt exact equality với sai lệch được cho phép và cách đo độ bao phủ.
4. Triển khai luồng **snapshot/backfill + CDC/outbox replay** trong Java mà không tạo khoảng trống hoặc ghi đè phiên bản mới.
5. Lựa chọn phương án chuyển tuyến đọc/ghi, kiểm thử shadow traffic, canary, rollback và tránh hai kho cùng nhận ghi trái phép.
6. Thiết lập bằng chứng nghiệm thu, báo cáo các mismatch, RPO/RTO và cách phân loại sự cố trong khi migration.

## 2. Trước hết xác định đang chuyển cái gì

Một yêu cầu "chuyển MongoDB sang Cassandra" có thể mang bốn ý nghĩa rất khác nhau:

| Loại thay đổi | Ví dụ | Hệ thống có thêm hoặc đổi nguồn có thẩm quyền? | Rủi ro trọng tâm |
|---|---|---|---|
| **Tạo read model** | MongoDB là nguồn; Cassandra lưu `orders_by_customer` | Không: Cassandra là dẫn xuất | Thiếu dòng, stale read, mapping sai |
| **Tạo cache** | MongoDB → Redis cho `orderStatus` | Không, nếu Redis thực sự chỉ là cache | TTL, eviction, stale delete, cache stampede |
| **Tạo graph/search projection** | MongoDB → Neo4j cho quan hệ khách hàng–sản phẩm | Không, nếu mọi quan hệ đều suy ra được từ nguồn | Sai cạnh, cardinality, ACL, logic dựng quan hệ |
| **Đổi system of record** | Ghi đơn hàng trực tiếp từ MongoDB sang Cassandra | Có: chuyển quyền quyết định trạng thái cuối cùng | Bảo đảm giao dịch, uniqueness, idempotency, schema và recovery |
| **Đổi triển khai cùng loại kho** | MongoDB cluster A → MongoDB cluster B | Có thể không đổi semantics, nhưng đổi endpoint/data lifecycle | PITR, CDC gap, sharding/replica, routing |

**Bài đầu tiên cần có một câu trả lời rõ:** sau migration, khi nguồn và đích khác nhau, **bản nào thắng**? Nếu MongoDB là nguồn và Redis là cache, MongoDB thắng. Nếu chuyển kho ghi có thẩm quyền sang Cassandra, phải có **thời điểm chuyển quyền ghi** và cách vô hiệu hóa writer cũ. Nếu cả hai kho tiếp tục là nguồn song song, cần giao thức giải quyết xung đột được thiết kế riêng; không thể coi đó là migration một chiều đơn giản.

### 2.1. Phân biệt dữ liệu gốc và phép chiếu

Một **projection** là dữ liệu được tính từ nguồn theo phép biến đổi xác định: `projection = f(source, mappingVersion)`. Nó có thể được xây dựng lại nếu giữ đủ nguồn, schema, lịch sử xóa và những event cần thiết. Nếu Neo4j cho phép người dùng tự thêm quan hệ mà không ghi vào nguồn hoặc event log, graph đó chứa **dữ liệu có thẩm quyền riêng**, không còn là projection tái tạo đầy đủ.

Một cache Redis có thể thiếu key mà không làm mất đơn hàng; Cassandra `orders_by_customer` có thể không lưu `shippingAddress` vì màn hình danh sách không cần. **Không bắt buộc mọi field nguồn xuất hiện trong mọi dẫn xuất.** Điều bắt buộc là mỗi field **được khai báo trong hợp đồng của target** phải được dựng đúng và đủ cho truy vấn mà target nhận phục vụ.

### 2.2. Một đồ thị phụ thuộc minh họa

~~~mermaid
flowchart LR
    API[Java Order Service] --> M[(MongoDB orders: nguồn)]
    M --> O[(Transactional outbox)]
    O --> LOG[Durable change log]
    M --> BF[Backfill / snapshot]
    BF --> C[(Cassandra: orders_by_customer)]
    BF --> R[(Redis: order status)]
    BF --> N[(Neo4j: relation graph)]
    LOG --> C
    LOG --> R
    LOG --> N
    C --> RC[Reconciliation]
    R --> RC
    N --> RC
    M --> RC
    RC --> CUT[Cutover đọc theo use case]
~~~

Đây là kiến trúc minh họa để diễn tập **migration từ một loại kho sang các mô hình đọc khác nhau**. Đối với thay đổi kho ghi chính, phải thêm một giai đoạn chuyển writer và một phương án duy trì giao dịch/đối soát riêng; chỉ có sơ đồ này chưa đủ.

## 3. Những khác biệt có thể làm mất ngữ nghĩa khi đổi loại kho

| Thuộc tính | MongoDB document | Redis key-value | Cassandra wide-column | Neo4j graph |
|---|---|---|---|---|
| Mô hình dữ liệu | Document lồng nhau, array, collection | String/hash/set/zset/stream và cấu trúc khác | Row theo partition/clustering key | Node, relationship và property |
| Khóa/định danh | `_id`, unique index, business key | Key namespace, hash slot ở Cluster | Partition + clustering key, không tùy ý scan | Node ID nội bộ và business key constraint |
| Đường đọc tối ưu | Filter/aggregation theo index | Lookup theo key, tập hợp có giới hạn | Truy vấn dựa vào partition, mô hình hóa theo access pattern | Traverse/graph pattern theo node và quan hệ |
| Giao dịch | Transaction nhiều document trên topology hỗ trợ | MULTI/EXEC không có rollback tổng quát khi runtime error; Lua atomic theo phạm vi | LWT cho ghi điều kiện; logged batch không là ACID tổng quát xuyên partition | ACID transaction trong database |
| Nhất quán | Read/write concern và session | Replication thường bất đồng bộ; failover có rủi ro mất write | Consistency level tùy replication factor và DC | Routing, bookmarks và transaction visibility |
| Hết hạn | TTL index hoạt động bất đồng bộ trên loại field phù hợp | Key TTL/expire | TTL ở cell/row tùy thao tác và schema | Không có tự động expire chỉ vì property hết hạn |
| Biểu diễn thiếu dữ liệu | Field absent khác `null` theo ngữ cảnh | Key absent, field absent, chuỗi rỗng | `null`/unset và tombstone có khác biệt | Missing property so với missing node/relationship |
| Duy trì thứ tự | Sort theo index và khóa xác định | Sorted set theo score, stream ID | Clustering order trong partition | Query cần ORDER BY nếu yêu cầu thứ tự |

**Không tìm "lệnh SQL tương đương" mà bỏ qua nghiệp vụ**. Chẳng hạn, chọn Cassandra để thay MongoDB có thể yêu cầu thiết kế thêm các bảng theo truy vấn. Chọn Redis để thay collection lưu đơn hàng chính đòi hỏi giải thích persistence, memory budget, secondary access, unique constraints và phục hồi sau mất node. Chọn Neo4j cho mô hình quan hệ không làm các thao tác tổng hợp theo ngày tự nhiên trở nên hiệu quả; có thể cần một read model khác.

### 3.1. Khác biệt về schema và kiểu

Các vấn đề điển hình:

- `ObjectId` MongoDB so với text UUID/ULID/CQL UUID: không đổi ID bằng hash ngẫu nhiên khiến reference mất tính ổn định.
- BSON `Decimal128`, `Int32`, `Int64` và `Date` so với `decimal`, `bigint`, `timestamp`, String trong target; phải có quy tắc cast và precision.
- Date/Instant phải được thống nhất ở **UTC** và cách biểu diễn; ngày làm việc theo timezone địa phương cần field riêng.
- Field missing, explicit null, empty list, empty string có thể mang nghĩa khác nhau; không biến tất cả thành `null` nếu domain phân biệt.
- Document lồng nhau có thể được flatten, chia hàng hoặc tạo graph. Điều đó thay đổi số record: **một document có thể tạo nhiều hàng/cạnh**.
- Tên field, enum, locale, Unicode normalization, làm tròn và số tiền phải được quy định trong mapping, không phụ thuộc default Jackson hoặc driver.

### 3.2. Khác biệt về khóa và tính duy nhất

Một MongoDB collection có unique index trên `(tenantId, orderId)`. Chuyển sang Redis nên namespace key theo **cặp khóa** để không trộn tenant; sang Cassandra phải đưa khóa đó vào primary key hoặc có cơ chế kiểm tra duy nhất tương thích; sang Neo4j nên có uniqueness constraint theo business key. Đừng dùng ID nội bộ của node Neo4j hoặc Cassandra token làm business ID mới, vì client khác và quá trình rebuild có thể không giữ các ID này.

Với tên/giá trị khóa có dấu phân cách, dùng encoding an toàn hoặc length-prefix, chẳng hạn `tenant=<base64url>;order=<base64url>`, tránh trường hợp `a:b` + `c` trùng với `a` + `b:c`. Nếu dùng Redis Cluster, hash tag `{tenant-order}` có ý nghĩa phân bố slot; đặt cùng một tag cho toàn bộ tenant lớn có thể gây hot slot.

### 3.3. Khác biệt về bảo đảm giao dịch

Ví dụ một transaction MongoDB ghi đồng thời `Order` và `OutboxEvent`. Nếu thay bằng Cassandra, một logged batch không tự cung cấp transaction ACID nhiều partition với isolation tương đương; Redis MULTI/EXEC không đảm bảo rollback khi một lệnh chạy lỗi. Muốn đổi kho ghi chính, phải chọn một trong các chiến lược:

1. Thiết kế lại aggregate để nằm trong phạm vi atomic/conditional write được hỗ trợ ở target.
2. Dùng **transactional outbox hoặc durable event log** với ranh giới commit rõ ràng theo thiết kế mới.
3. Dùng workflow có trạng thái, idempotent steps, compensation/reconciliation khi giao dịch phân tán.
4. Thay đổi **hợp đồng sản phẩm** nếu thực sự chấp nhận nhất quán cuối cùng; phải có sự chấp thuận và test nghiệp vụ.

Không có phép đối soát cuối cùng nào biến một thao tác không atomic thành atomic tại thời điểm request. Vì vậy **tiêu chí đối soát phải đi kèm tiêu chí hành vi ở đường ghi**, không chỉ so dữ liệu sau khi chạy xong.

## 4. Định nghĩa tiêu chí đối soát trước khi viết chương trình copy

**Đối soát (reconciliation)** là quá trình so sánh target với một **oracle có thẩm quyền** theo một hợp đồng rõ ràng. Với projection, oracle thường là snapshot nguồn đã chốt cùng các thay đổi hợp lệ sau snapshot, áp dụng qua mapping version cụ thể. Với chuyển nguồn ghi, oracle còn bao gồm các giao dịch được xác nhận bởi API, event log, ledger và hệ thống bên ngoài.

Tiêu chí tốt có năm thuộc tính:

- **Đo được:** dùng truy vấn hoặc chương trình có kết quả định lượng, không dựa vào "trông có vẻ đúng".
- **Có phạm vi:** toàn bộ dữ liệu hay một tập `tenant/date/partition`; thời điểm và version nào.
- **Có chuẩn đúng:** mỗi khác biệt có cách xác định source hay target đúng và quy tắc chuyển đổi.
- **Có ngưỡng:** exact, zero tolerance hay độ trễ/khác biệt có giới hạn với lý do.
- **Có xử lý khi fail:** dừng cutover, retry, rebuild partition, manual reconciliation hay hủy migration.

### 4.1. Mẫu hợp đồng đối soát

~~~yaml
migration_id: order-readmodel-2026-example
mode: materialized-read-model
source: mongodb.orders
targets:
  - cassandra.orders_by_customer_v2
  - redis.order_status_v2
  - neo4j.order_graph_v2
mapping_version: 2
source_snapshot: S0
source_watermarks:
  p0: 124500
  p1: 95200
checkpoint_requirement: each_partition_at_or_beyond_barrier
scope:
  tenants: all
  status: active-and-deleted
invariants:
  missing_required_keys: 0
  unexpected_keys: 0
  duplicate_business_keys: 0
  money_mismatch: 0
  forbidden_acl_leak: 0
  deleted_record_resurrection: 0
  wrong_relation_edges: 0
allowed_event_lag_seconds: 30
allowed_aggregate_count_gap: 0
cutover_gate: all_required_checks_pass
fallback: read_from_authoritative_source
~~~

Các số và tên trong manifest chỉ minh họa. `allowed_event_lag_seconds: 30` có thể phù hợp với dashboard nhưng **không** mặc nhiên phù hợp với kiểm tra tồn kho/ủy quyền truy cập. Không phải target nào cũng lưu mọi record: Redis cache-aside có thể cho phép thiếu key, vì vậy tiêu chí `missing_required_keys: 0` chỉ nên áp dụng cho tập key đã cam kết prewarm, còn hệ thống cache nói chung cần một định nghĩa khác.

### 4.2. Ma trận oracle theo từng loại dữ liệu

| Đối tượng | Oracle | Kiểm tra | Mức sai lệch có thể chấp nhận |
|---|---|---|---|
| Order có thẩm quyền | Source sau snapshot+replay hợp lệ | Mỗi `(tenantId, orderId)` có đúng một trạng thái/version | **0** sai, nếu API yêu cầu exact |
| Số tiền và currency | Ledger/record nguồn | `totalMinorUnits`, currency, rounding | **0** sai nếu là dữ liệu tài chính |
| Cassandra read model | Tập `f(source)` theo customer/date | Key coverage, status, sort/page, row count theo nhóm | **0** sai tại barrier đã chốt |
| Redis cache-aside | Nguồn khi cache hit | Hit trả đúng hoặc stale trong ngưỡng được khai báo; miss fallback nguồn | Có thể thiếu key, **không** được sai quyền/xóa |
| Neo4j graph projection | Danh sách quan hệ xác định từ nguồn | Tập cạnh, cardinality, tenant isolation, ACL | **0** cạnh sai hoặc rò rỉ quyền |
| Event/outbox | Log bền vững + bảng kết quả | Mỗi event ID cần thiết được xử lý, không có gap | Không có gap ảnh hưởng nghiệp vụ |
| Search/vector projection | Mapping/version và tập document nguồn | ACL, ID, metadata, schema; ranking qua bộ test riêng | Metadata/ACL exact; thứ hạng approximate theo ngưỡng chất lượng đã duyệt |
| API cuối | Hợp đồng API trước/sau chuyển | Status, error semantics, latency, pagination | Theo SLO và backward compatibility đã công bố |

Nếu một phép biến đổi cố ý làm mất thông tin (ví dụ chỉ giữ `status` trong Redis), **đối soát trên trường được khai báo của projection**. Không so byte toàn document nguồn với cache. Nếu đổi source of truth và bỏ field chưa được phép bỏ, đó là **mất dữ liệu**, phải chặn thay đổi hoặc có kho giữ trường bị loại.

### 4.3. Tách bốn loại mismatch

| Loại | Minh họa | Hướng xử lý |
|---|---|---|
| **Missing** | Nguồn có order-42, target Cassandra chưa có row | Kiểm tra checkpoint, partition/key mapping, retry/bulk item result |
| **Unexpected** | Source đã xóa order-42 nhưng graph vẫn có cạnh | Kiểm tra tombstone, deletion propagation, replay lịch sử |
| **Value mismatch** | Source `PAID`, target `CREATED` | Kiểm tra version order, field mapping, comparator |
| **Duplicate/conflict** | Hai target key biểu diễn cùng business ID | Kiểm tra unique key, canonical encoding, retry/idempotency |

Cần phân biệt **mismatch tạm thời do lag trong giai đoạn migration** với **mismatch tại checkpoint có cam kết**. Trong khi backfill đang chạy, target thiếu record là dự kiến. Khi đã tuyên bố "đã xử lý đến barrier W1", mọi key thuộc phạm vi W1 phải được kiểm chứng; không được bỏ qua missing bằng cách gọi chung là eventual consistency.

## 5. Một case study xuyên suốt: MongoDB → Cassandra, Redis, Neo4j

Giả sử một dịch vụ Java lưu đơn hàng trong MongoDB:

~~~json
{
  "_id": {"$oid": "6560e3d3d1a37a392cb01324"},
  "tenantId": "shop-01",
  "orderId": "order-42",
  "customerId": "customer-7",
  "status": "PAID",
  "currency": "VND",
  "totalMinorUnits": 125000,
  "createdAt": "2026-11-28T09:30:00Z",
  "updatedAt": "2026-11-28T10:02:00Z",
  "version": 17,
  "deleted": false,
  "lines": [
    {"sku": "P100", "quantity": 2},
    {"sku": "P200", "quantity": 1}
  ]
}
~~~

Ở ví dụ, `totalMinorUnits` là **đơn vị nguyên theo hợp đồng tiền tệ nội bộ** (đơn vị minh họa, không suy ra ISO currency exponent của mọi đồng tiền). Với VND, sản phẩm có thể quy định mỗi đơn vị là một đồng; cần ghi rõ quy tắc theo currency và giữ thống nhất từ nguồn tới target. Số nguyên được ưu tiên khi cần exact integer arithmetic.

Nhóm muốn:

- Đưa danh sách đơn theo khách hàng sang Cassandra với phân vùng theo tenant/customer và ngày, tối ưu phân trang.
- Dùng Redis cache-aside cho trạng thái đơn hàng nóng theo `(tenantId, orderId)`.
- Dựng quan hệ `Customer` → `Order` → `Product` ở Neo4j để hỗ trợ truy vấn quan hệ và đề xuất.
- Giữ MongoDB là source of truth trong giai đoạn đầu; chưa chuyển quyền ghi. Mọi thay đổi đều được ghi nhận trong nguồn và outbox.

### 5.1. Hợp đồng ánh xạ từ nguồn tới các target

| Thuộc tính nguồn | Cassandra | Redis | Neo4j |
|---|---|---|---|
| tenantId/orderId | Primary key thành phần | Một key theo namespace an toàn | Business key constraint trên node Order |
| customerId | Partition key component | Có thể không lưu nếu cache không dùng | Business key của Customer node |
| createdAt | Day bucket và clustering sort key | Không bắt buộc | Property nếu truy vấn cần |
| status | Cột text | Hash field `status` | Order property `status` |
| totalMinorUnits/currency | `bigint`/`text` | Không bắt buộc | Có thể giữ tổng tiền ở Order |
| version | `aggregate_version` để so sánh | `version` và guard atomic | `version` + ordered update |
| deleted | Cơ chế remove/tombstone theo thiết kế | Deleted marker/version ledger | Xóa cạnh, giữ guard hoặc deletion ledger |
| lines[].sku | Bảng chi tiết khác nếu cần | Không bắt buộc | Quan hệ `CONTAINS_PRODUCT` với Product |

Một document nguồn tạo **một row** ở bảng `orders_by_customer`, **không hoặc một cache key** (do cache-aside), **một Order node và nhiều relationship**. Vì vậy `source_count == neo4j_relationship_count` là một tiêu chí sai về mặt mô hình.

### 5.2. Tính toán số lượng kỳ vọng theo công thức

Gọi `S` là tập order nguồn tại recovery/snapshot barrier, `A` là tập order còn hoạt động, `D` là tập order đã xóa, `L(o)` là tập line items của order `o`.

Với chính sách chỉ giữ order đang hoạt động trong read model:

\[
\text{CassandraOrderRowsExpected}=|A|
\]

\[
\text{Neo4jPlacedByEdgesExpected}=|A|
\]

Nếu mỗi order có một cạnh tới mỗi **SKU khác nhau**, không xét quantity và gộp SKU trùng:

\[
\text{Neo4jContainsProductEdgesExpected}=
\sum_{o\in A}|\text{distinctSku}(L(o))|
\]

Redis cache-aside không có định luật `ExpectedKeys=|A|`: cache có thể chứa một tập con `H\subseteq A`. Tiêu chí đúng là **mọi cache hit trả thông tin thuộc phiên bản hợp lệ và mọi miss được xử lý đúng**, không ép đủ số key trừ khi có một chính sách prewarm rõ ràng.

Nếu hệ thống hỗ trợ loại trừ đơn đã xóa theo tombstone mềm và cần giữ lịch sử kiểm toán, công thức thay đổi. Ghi **quy tắc lọc** vào manifest, không tự đổi cách đếm trong quá trình cutover.

## 6. Phát hiện và khóa các điều kiện không thể bảo toàn

Trước khi bắt đầu viết mapper Java, lập danh mục những tính năng chỉ được bảo đảm ở source:

| Tính năng nguồn | Khi đổi loại kho cần hỏi | Ví dụ tiêu chí chấp nhận |
|---|---|---|
| Multi-document transaction | Target có bảo đảm tương đương không? | Không để Order và Outbox bất nhất sau response thành công |
| Unique constraint | Key mới có tránh trùng xuyên mọi writer không? | Cùng tenant+orderId tạo tối đa một order |
| Read-after-write | Route đọc có nhìn thấy commit vừa được xác nhận? | Order detail phản ánh status đã commit theo SLO |
| Pagination/order | Target có cùng điều kiện sort, tie-breaker và page token? | Không mất/nhân dòng khi lật trang trong snapshot xác định |
| TTL/expiresAt | Thời điểm hết hạn nghĩa gì? | Không kéo dài hiệu lực token/phiên sau migration |
| Delete/erasure | Backup, CDC, projection có chặn resurrect không? | Zero forbidden records sau cutover |
| ACID isolation | Target có cùng độ cô lập không? | Invariant concurrency được kiểm thử dưới tải |
| Cross-tenant authorization | Schema target lưu và lọc tenant/ACL đúng? | Zero cross-tenant reads và unauthorized edges |
| Query semantics | Array, regex, null, collation, nested/graph traversal có đổi không? | Golden query result set đúng theo API contract |
| Backups/RPO | Target có hỗ trợ recovery tương xứng không? | RPO/RTO thực đo nằm trong cam kết |

Khi câu trả lời là **không**, phải thay thiết kế, giới hạn scope migration hoặc thay đổi hợp đồng sản phẩm có chủ đích. Không khai báo PASS chỉ vì bản data copy đã chạy xong.

### 6.1. Ví dụ không tương đương dễ bỏ qua

- **MongoDB sang Cassandra:** query động trên trường bất kỳ của document sẽ không tự chuyển thành truy vấn CQL hiệu quả. Phải thiết kế bảng theo access pattern và giới hạn truy vấn được hỗ trợ.
- **MongoDB sang Redis:** nested document có thể serialize thành JSON String nhưng tìm mọi order có `status=PAID` cần thêm index/sets hoặc Redis Search; không phải lệnh `GET` nào cũng tương đương query MongoDB.
- **MongoDB sang Neo4j:** array embedded có thể trở thành nhiều cạnh. Nếu SKU xuất hiện hai lần trong `lines`, quy tắc collapse cạnh hay lưu `lineId` là quyết định nghiệp vụ.
- **Cassandra sang MongoDB:** dữ liệu partition/clustering key có thể không mang thông tin row order toàn cục; nếu API muốn sort toàn bộ tenant, cần index và tiêu chí sort mới.
- **Redis sang kho bền vững:** nếu key đã expire trước khi snapshot, không thể suy ngược giá trị từ Redis trừ khi tồn tại lịch sử/nguồn khác; migration không thể khôi phục thông tin chưa từng được giữ.
- **Neo4j sang document:** chuyển graph thành document có thể cần chọn độ sâu duyệt, xử lý cycle/quan hệ nhiều-nhiều và bảo đảm không tạo vòng lặp vô hạn hoặc phình document quá giới hạn engine.

## 7. Chuẩn hóa so sánh: đừng dùng byte equality giữa hai kho

Một `Document` MongoDB, một Cassandra `Row`, Redis hash và một Neo4j `Record` không thể so trực tiếp byte serialization. Ngay cả khi business value bằng nhau, thứ tự field, encoding, kiểu số, timezone, representation của null và escaping vẫn có thể khác.

### 7.1. Tạo canonical domain view

Khi đối soát đơn hàng, đưa cả nguồn và đích về một **canonical representation** độc lập database:

~~~text
OrderCanonicalV2:
  tenantId: normalized UTF-8 string
  orderId: stable string
  customerId: stable string
  status: one of [CREATED, CONFIRMED, PAID, CANCELED]
  currency: ISO business currency code
  totalMinorUnits: signed 64-bit integer
  createdAt: UTC Instant (millisecond precision in this contract)
  version: positive 64-bit integer
  deleted: boolean
~~~

Phải xác định **canonicalization rule** cho từng field:

| Field | Quy tắc | Bẫy thường gặp |
|---|---|---|
| ID | Chuỗi theo business key, tenant scope; không tự lowercase nếu ID case-sensitive | `AbC` bị trộn với `abc` |
| Decimal/money | Chuyển chính xác theo scale đã công bố, dùng integer minor units hoặc BigDecimal với `RoundingMode.UNNECESSARY` | Dùng `double` tạo sai số |
| Instant | UTC, precision cố định đã lựa chọn | Microsecond và millisecond bị lệch; timezone đổi ngày |
| Unicode | Quy định NFC nếu business cho phép; không tự trim/lowercase mất nghĩa | Hai chuỗi nhìn giống nhưng byte khác |
| Enum | Mapping có version và xử lý unknown value | `PAID` bị default thành `CREATED` |
| Null/missing | Quy định absent khác null hay tương đương | Thay field bị xóa bằng chuỗi rỗng |
| Collections | Xác định có thứ tự hay set/multiset | Sort array đơn hàng làm đổi line position |
| Derived fields | Tính lại theo cùng mapping version | So trực tiếp payload dẫn xuất với source |

### 7.2. Hash chuẩn hóa để đối soát quy mô lớn

Khi hàng chục triệu record, so sánh từng field qua mạng có thể đắt. Có thể dùng một **canonical hash** tính trên các field của hợp đồng và nhóm theo partition. Tuy nhiên:

1. Hash **không thay thế kiểm tra missing/unexpected key**: hai tập cùng tổng count có thể khác ID.
2. Hash phải được tính trên encoding **không nhập nhằng** (length-prefixed, field-order cố định, null marker rõ).
3. Nếu dùng hash cho danh sách nhiều record, phải sort theo canonical key và hash từng record, hoặc dùng cấu trúc Merkle/hierarchical hash có quy tắc xác định. Hash không có thứ tự trên dữ liệu có duplicate có thể gây ảo giác bằng nhau.
4. Với mismatch, phải **drill down** tới từng business key và field bằng comparator độc lập, không chỉ báo "partition checksum khác".
5. Không log nguyên văn PII, payment info, secret hay toàn bộ document trong báo cáo; dùng key đã pseudonymize, aggregate và dữ liệu test synthetic.

### 7.3. Phạm vi và ranh giới thời điểm

So sánh source tại thời điểm 10:00 với target đang xử lý event đến 10:03 chắc chắn tạo ra mismatch tạm thời. Hãy chọn một **watermark chung**:

~~~text
source snapshot S0 tại W0
target backfill từ S0
target replay event W0..W1
source oracle được tính ở trạng thái tương ứng W1
=> so sánh f(source@W1) với target@W1
~~~

Nếu hệ nguồn không hỗ trợ truy vấn trạng thái đúng W1, có thể tạm chặn ghi để chốt barrier, dùng bản snapshot nhất quán, hoặc lấy event log để tái dựng oracle của W1 trong môi trường kiểm thử. **Đọc live source tại W2 > W1** không phải oracle đúng của target W1. Tiêu chí đối soát phải nêu rõ tại sao hai phép đọc đại diện cho cùng tập thay đổi.

## 8. Lập kế hoạch migration bằng các giai đoạn có cổng nghiệm thu

Một migration có thể thất bại ở bất kỳ bước nào: xuất dữ liệu, chuyển kiểu, tạo bảng/constraint, sao chép, cập nhật delta, so sánh, chuyển tuyến hoặc rollback. Kế hoạch tốt không gộp các bước thành một lệnh `migrateAll()` không có checkpoint.

| Giai đoạn | Mục tiêu | Bằng chứng phải có để đi tiếp |
|---|---|---|
| 0. Inventory | Xác định nguồn có thẩm quyền, luồng ghi/đọc, tất cả consumer, backup, yêu cầu pháp lý | Sơ đồ dependency, owner từng luồng, số liệu baseline |
| 1. Contract | Định nghĩa mapping, schema version, key, query và tiêu chí đối soát | Manifest có oracle, ngưỡng, cách xử lý mismatch |
| 2. Prototype | Dựng target, thử truy vấn và tính đúng đắn trên dữ liệu synthetic | Golden tests, hiệu năng mẫu, khả năng restore |
| 3. Capture | Bắt đầu giữ log thay đổi trước/bằng watermark snapshot | Không có gap giữa snapshot và log |
| 4. Backfill | Tạo generation target riêng, copy dữ liệu nguồn theo page/partition | Tiến độ bền vững, write từng target được ACK |
| 5. Catch-up | Replay thay đổi hợp lệ từ W0 đến W1 | Checkpoint theo partition đạt barrier, không còn event bắt buộc chưa giải quyết |
| 6. Reconcile | So expected từ nguồn với actual target | Cổng count/key/value/version/ACL/query đạt |
| 7. Shadow/canary | Thử truy vấn Java với target trong môi trường có kiểm soát | So kết quả và latency theo bộ use case đại diện |
| 8. Cutover | Chuyển tuyến đọc hoặc quyền ghi theo phương án đã được duyệt | Không có split-brain writer; API/SLO và các invariant đạt |
| 9. Soak/rollback window | Theo dõi lag, mismatch và thay đổi mới | Không có regression, rollback/fallback vẫn an toàn |
| 10. Retire | Dọn dữ liệu/consumer cũ khi hết nhu cầu | Có biên bản nghiệm thu, backup/retention đúng quy định |

### 8.1. Một migration manifest tối thiểu

~~~yaml
migration_id: order-read-v2
type: read-projection
source_of_truth: mongo-orders
target: cassandra-orders-by-customer-v2
source_schema_version: 7
target_schema_version: 2
mapping_version: 4
generation: G42
unique_business_key: [tenantId, orderId]
snapshot_boundary: W0
capture_source: durable-outbox
source_event_retention_verified: true
checks:
  exact_keyset: true
  exact_version_and_money: true
  acl_violations_allowed: 0
  stale_delete_allowed: 0
  query_parity_cases: 120
  count_mismatch_allowed: 0
decision:
  cutover_requires: all_mandatory_checks_pass
  on_failure: keep_old_route_and_reconcile
~~~

`query_parity_cases: 120` minh họa số trường hợp được chuẩn bị cho một dự án giả định; muốn kiểm tra có ý nghĩa phải phân tầng theo tenant, kích thước partition, dữ liệu cũ, vùng timezone, null, xóa và các truy vấn biên. Không có số 120 chung bắt buộc cho mọi hệ.

### 8.2. Những quyết định phải khóa trước lần backfill đầu tiên

- **Nguồn nào thắng** khi mismatch xảy ra, ai có thẩm quyền xác nhận?
- Khi nào **dừng ghi, tiếp tục ghi hoặc chuyển quyền writer**?
- Sự kiện thay đổi được lấy từ **CDC, outbox hay log khác**, có giữ đủ thời gian?
- Dữ liệu đã xóa/đến hạn giữ lại có phải được chuyển sang target không?
- Có xử lý được các **field không tồn tại trong target** mà vẫn bảo toàn hợp đồng API không?
- Khi lỗi ở một target, có được tiếp tục public các target khác không, theo use case nào?
- Khi chuyển tuyến thất bại, **rollback route** có an toàn với các cập nhật mới đã ghi hay không?

Trả lời những câu này trước khi đo tốc độ copy, bởi một pipeline chạy nhanh vẫn không giải quyết được mất bảo đảm giao dịch hoặc thiếu oracle.

## 9. Bảo vệ ranh giới snapshot và change log

Nếu nguồn vẫn nhận ghi trong lúc backfill, phải kết hợp một snapshot nhất quán với các thay đổi được lưu bền vững. Đây là điểm thường gây ra lỗi **"copy xong nhưng thiếu những record sinh ra giữa chừng"**.

### 9.1. Mô hình đơn giản: freeze writes

Nếu miền dữ liệu nhỏ hoặc chấp nhận downtime ghi:

1. Dừng hoặc khóa **mọi producer/writer** có thể sửa nguồn và ghi nhận request đang bay.
2. Chờ transaction đang thực hiện hoàn tất hoặc giải quyết unknown commit.
3. Xác lập snapshot nguồn ở mốc **W0**, export và backfill.
4. Đối soát nguồn và target tại W0, chạy shadow reads.
5. Chuyển tuyến; chỉ mở ghi ở writer đã được quyết định.

Lợi ích là dễ tạo oracle cùng thời điểm. Đổi lại, thời gian đóng băng có thể vượt RTO hoặc SLO ghi. Nếu job cần nhiều giờ, chiến lược này có thể không chấp nhận được.

### 9.2. Mô hình liên tục: snapshot + CDC/outbox

~~~mermaid
sequenceDiagram
    participant S as MongoDB source
    participant L as Durable outbox/event log
    participant B as Java backfill worker
    participant T as Target generation G42
    participant V as Reconciler
    Note over S,L: Chốt W0 và bảo đảm log giữ từ W0
    S->>L: Thay đổi mới sau W0
    B->>S: Đọc snapshot S0 theo page
    B->>T: Ghi ảnh chụp với business version
    L-->>B: Replay sự kiện có thể overlap từ W0
    B->>T: Apply-if-newer và tombstone
    Note over L,B: Chốt barrier W1 trên từng partition
    B->>L: ACK/checkpoint sau khi target ghi thành công
    B->>V: Tuyên bố target đã xử lý tới W1
    V->>S: Lấy oracle phù hợp W1
    V->>T: Kiểm tra key, value, version, quyền và truy vấn
    V-->>B: PASS hoặc chi tiết mismatch
~~~

**Thứ tự chính xác:** cơ chế capture phải bao phủ mọi thay đổi xảy ra **sau điểm snapshot**, kể cả khi service tiếp tục ghi hoặc worker vừa khởi chạy. Nếu dùng MongoDB Change Streams, cần hiểu **resume token**, oplog retention và quan hệ token với snapshot. Resume token không tồn tại vô thời hạn và có thể không còn hợp lệ sau một số thao tác restore/recreate cluster; cần xác minh thay vì giả định token từ môi trường cũ có thể dùng được.

Nếu dùng outbox, ghi business record và outbox event trong **cùng MongoDB transaction** khi topology hỗ trợ. Event relay có thể publish lặp khi xảy ra lỗi sau publish nhưng trước checkpoint, vì vậy consumer cần xử lý idempotent.

### 9.3. Chọn watermark và đối soát theo partition

Một log chia `p0`, `p1`, `p2` có ba checkpoint độc lập:

~~~yaml
snapshot: S0
start_offsets:
  p0: 1000
  p1: 2500
  p2: 470
barrier_offsets:
  p0: 1999
  p1: 2800
  p2: 800
acknowledged_target_offsets:
  p0: 2001
  p1: 2800
  p2: 800
backfill_complete: true
ready_for_reconciliation: true
~~~

Các offset trong ví dụ giả định cùng ngữ nghĩa "đã xử lý đến và bao gồm offset". Khi log semantics khác nhau, manifest phải định nghĩa lại rõ: **next-to-read offset** khác **last-acked offset**. Không tính một global maximum của các partition để kết luận đã catch-up.

Nếu không có lịch sử event **liên tục** từ W0 tới W1, cổng catch-up phải FAIL. Cách khắc phục có thể là khởi tạo snapshot mới với chặn ghi ngắn, phục hồi log từ backup hoặc đối soát toàn bộ với một ranh giới nhất quán khác. Chỉ thấy counter `processed_total` tăng không phải bằng chứng không có gap.

### 9.4. Snapshot không ổn định và thay đổi khóa

Quét live collection theo `_id` trong vài giờ **không tạo một snapshot nhất quán toàn cục**: một document có thể bị update sau khi worker đã quét qua, hoặc bị delete trước khi nó tới lượt quét. Điều đó có thể chấp nhận nếu có change log đủ và mọi sink dùng version guard; nếu không, phải dùng cơ chế snapshot được engine hỗ trợ hoặc đóng băng ghi.

Trường hợp khó hơn là **đổi partition key ở target**, ví dụ đơn hàng đổi `customerId`. Một sự kiện update trạng thái không đủ thông tin để xóa row cũ trong Cassandra. Event phải chứa **old key và new key**, hoặc consumer có nguồn để tra cứu row cũ. Nếu chỉ insert bản mới, record sẽ xuất hiện ở cả customer cũ và mới.

## 10. Thiết kế mapping và mã Java cho phép kiểm chứng

Nên tách ba lớp:

1. **Source adapter:** dùng MongoDB Java Driver đọc document, cursor/Change Stream hoặc outbox.
2. **Pure mapper/domain model:** chuẩn hóa kiểu, validate record và quyết định mục tiêu chiếu.
3. **Target adapter + reconciler:** ghi/đọc Redis/Cassandra/Neo4j bằng driver phù hợp, đưa dữ liệu về canonical view để so sánh.

Pure mapper không được gắn với `MongoCollection`, `CqlSession` hoặc `org.neo4j.driver.Record` ở mức domain, vì khi thay driver hoặc chạy unit test mapping ta cần kiểm tra cùng một quy tắc.

### 10.1. Một domain model Java có kiểu dữ liệu rõ ràng

Ví dụ sử dụng Java 17+:

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Objects;

record OrderKey(String tenantId, String orderId) {
    OrderKey {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(orderId);
        if (tenantId.isBlank() || orderId.isBlank()) {
            throw new IllegalArgumentException("Blank business key");
        }
    }
}

record OrderLine(String sku, int quantity) {
    OrderLine {
        Objects.requireNonNull(sku);
        if (sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order line");
        }
    }
}

record CanonicalOrder(
        OrderKey key,
        String customerId,
        String status,
        String currency,
        long totalMinorUnits,
        Instant createdAt,
        long version,
        boolean deleted,
        List<OrderLine> lines) {
    CanonicalOrder {
        Objects.requireNonNull(key);
        Objects.requireNonNull(createdAt);
        Objects.requireNonNull(lines);
        if (version < 1) throw new IllegalArgumentException("Invalid version");
        lines = List.copyOf(lines);
    }
}
~~~

Đây là **canonical order đầy đủ** phục vụ mapping và đối soát. Cassandra view có thể giữ một tập field nhỏ hơn; không bắt buộc đọc hết `lines` từ Cassandra để so nếu API đó không dùng chúng. Chỉ cần có một phép `expectedCassandraProjection(CanonicalOrder)` và một `actualCassandraProjection(Row)` đưa về cùng contract.

### 10.2. Parse MongoDB mà không nuốt lỗi kiểu số

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import org.bson.Document;

final class MongoOrderMapper {
    static CanonicalOrder fromDocument(Document d) {
        String tenantId = requiredText(d, "tenantId");
        String orderId = requiredText(d, "orderId");
        String customer = requiredText(d, "customerId");
        String status = requiredText(d, "status");
        String currency = requiredText(d, "currency");
        long total = exactLong(d, "totalMinorUnits");
        long version = exactLong(d, "version");

        Date created = d.getDate("createdAt");
        if (created == null) {
            throw new IllegalArgumentException("Missing createdAt");
        }
        List<OrderLine> lines = new ArrayList<>();
        List<Document> sourceLines = d.getList("lines", Document.class);
        if (sourceLines != null) {
            for (Document item : sourceLines) {
                lines.add(new OrderLine(
                    requiredText(item, "sku"),
                    Math.toIntExact(exactLong(item, "quantity"))));
            }
        }
        return new CanonicalOrder(
            new OrderKey(tenantId, orderId),
            customer, status, currency, total, created.toInstant(),
            version, Boolean.TRUE.equals(d.getBoolean("deleted")), lines);
    }

    private static String requiredText(Document d, String field) {
        Object value = d.get(field);
        if (!(value instanceof String s) || s.isBlank()) {
            throw new IllegalArgumentException("Invalid " + field);
        }
        return s;
    }

    private static long exactLong(Document d, String field) {
        Object value = d.get(field);
        if (value instanceof Byte || value instanceof Short ||
            value instanceof Integer || value instanceof Long) {
            return ((Number) value).longValue();
        }
        throw new IllegalArgumentException("Invalid exact integer " + field);
    }
}
~~~

Mã ví dụ yêu cầu nguồn đã thống nhất trường `totalMinorUnits`, `createdAt` là BSON Date, `version` và `quantity` thuộc kiểu số nguyên mà `exactLong` hỗ trợ. Nó **cố ý từ chối Float/Double**, vì nếu trường tiền đã được lưu dạng số thực thì đổi thẳng sang `long` có thể im lặng mất precision. Với Decimal128, dùng BigDecimal và `setScale(..., RoundingMode.UNNECESSARY)`/`longValueExact()` theo currency contract. Không tự sửa dữ liệu bẩn thành giá trị mặc định rồi báo migration PASS.

### 10.3. Quét có giới hạn bộ nhớ, checkpoint sau khi sink ACK

Ví dụ sử dụng MongoDB Sync Driver, `_id` là ObjectId và nguồn được giữ ổn định trong lúc quét hoặc có capture changes liên tục để bù:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import org.bson.Document;
import org.bson.types.ObjectId;

interface TargetWriter {
    // Return khi tất cả target bắt buộc đã ACK write hợp lệ.
    void applyIdempotent(CanonicalOrder order);
}

interface BackfillCheckpoint {
    ObjectId completedAfterId(String migrationId);
    void saveAfterAck(String migrationId, ObjectId id);
}

final class MongoToNoSqlBackfill {
    private final MongoCollection<Document> source;
    private final TargetWriter target;
    private final BackfillCheckpoint checkpoint;

    MongoToNoSqlBackfill(
            MongoCollection<Document> source,
            TargetWriter target,
            BackfillCheckpoint checkpoint) {
        this.source = source;
        this.target = target;
        this.checkpoint = checkpoint;
    }

    void run(String migrationId) {
        ObjectId last = checkpoint.completedAfterId(migrationId);
        while (true) {
            var predicate = last == null
                    ? new Document()
                    : Filters.gt("_id", last);
            var page = source.find(predicate)
                    .sort(Sorts.ascending("_id"))
                    .batchSize(500)
                    .limit(500);

            int processed = 0;
            try (MongoCursor<Document> cursor = page.iterator()) {
                while (cursor.hasNext()) {
                    Document doc = cursor.next();
                    ObjectId current = doc.getObjectId("_id");
                    CanonicalOrder order = MongoOrderMapper.fromDocument(doc);

                    target.applyIdempotent(order);      // ACK trước
                    checkpoint.saveAfterAck(migrationId, current);
                    last = current;
                    processed++;
                }
            }
            if (processed == 0) break;
        }
    }
}
~~~

Ví dụ trên minh họa **một luồng backfill tuần tự** chứ chưa phải hệ thống migration production hoàn chỉnh. Những ràng buộc bắt buộc:

- Checkpoint lưu **sau ACK** của sink. Crash giữa ACK và checkpoint dẫn đến replay, do đó sink phải idempotent.
- Nếu target gồm ba kho độc lập, mỗi kho cần **checkpoint riêng** hoặc coordinator chỉ xác nhận khi **cả ba** đã ACK; không cập nhật một checkpoint chung nếu còn một target chưa ghi.
- Không dùng `skip/limit` tăng dần cho tập dữ liệu thay đổi vì insert/delete làm dịch trang; keyset theo ID ổn định dễ checkpoint hơn.
- Nếu worker phân chia theo tenant/dải ID, ghi ranh giới phạm vi của từng worker vào manifest, không để khoảng trống hoặc hai worker tranh ownership.
- Với source đang live, một cursor quét `_id` **không** tự tạo tính nhất quán snapshot; phải có change log từ ranh giới hợp lệ và version/deletion guard.
- Với môi trường lớn, có thể checkpoint theo batch và kiểm tra ACK từng item, nhưng phải bảo đảm một failure giữa batch không làm mất record.

## 11. Cassandra: từ document sang read model theo access pattern

Giả sử cần API `GET /customers/{customerId}/orders?day=...`. Bảng Cassandra có thể nhóm theo customer/day và sắp đơn mới nhất trước:

~~~sql
CREATE TABLE orders_by_customer_v2 (
    tenant_id text,
    customer_id text,
    day_bucket date,
    created_at timestamp,
    order_id text,
    status text,
    currency text,
    total_minor_units bigint,
    aggregate_version bigint,
    deleted boolean,
    PRIMARY KEY (
        (tenant_id, customer_id, day_bucket),
        created_at, order_id
    )
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
~~~

**Điều phải quyết định trước:** `created_at` và `customer_id` có được phép đổi không? Nếu có, row chuyển sang partition/clustering key mới phải đồng thời **xóa/invalidate row cũ** theo đúng semantics. Phần lớn API đơn hàng coi createdAt bất biến, nhưng customerId có thể đổi trong nghiệp vụ merge account; cần event chứa old customer key.

### 11.1. Mapping không tự bảo đảm cập nhật đúng version

Một `INSERT`/upsert Cassandra thông thường không biết `aggregate_version` lớn hơn có nghĩa giá trị mới hơn. Timestamp ghi ở mức cell và cơ chế last-write-wins có thể khiến sự kiện cũ đến sau ghi đè event mới.

Nếu source event version 17 (PAID) rồi worker nhận lại version 16 (CONFIRMED), chỉ `INSERT` version 16 có thể tạo kết quả sai nếu nó mang write timestamp mới hơn.

Các phương án:

1. **Chặn ghi trực tiếp lên generation đang công bố** và dựng generation mới bằng snapshot đã chốt, phát replay có thứ tự theo aggregate. Chuyển route chỉ sau catch-up/validation.
2. **Single ordered writer per aggregate** cộng cơ chế kiểm tra last-processed version bền vững; event cũ phải được bỏ qua, event delta thiếu version không được apply mù.
3. **Conditional writes/LWT** với `INSERT IF NOT EXISTS`, `UPDATE ... IF aggregate_version < incoming` trên row phù hợp. Chấp nhận chi phí concurrency và thiết kế tombstone/retention.
4. Dùng timestamp xác định từ version nghiệp vụ **chỉ khi mapping đơn điệu, phạm vi cell, overflow, TTL và delete đều đã được kiểm chứng**. Không mặc định version == microsecond timestamp.

Khi một logical order đổi từ partition customer A sang B, bảo đảm xóa row A và tạo row B không có một transaction ACID tùy ý xuyên nhiều partition. Nếu yêu cầu API luôn chỉ thấy chính xác một row trong mọi thời điểm, cần thêm sự phối hợp, read gate, transition state hoặc redesign access pattern. Reconciliation sau cùng không thay thế bất biến thời gian thực.

### 11.2. Viết PreparedStatement từ Java

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.time.LocalDate;
import java.time.ZoneOffset;

final class CassandraOrderWriter {
    private final CqlSession session;
    private final PreparedStatement upsert;

    CassandraOrderWriter(CqlSession session) {
        this.session = session;
        this.upsert = session.prepare("""
            INSERT INTO orders_by_customer_v2 (
                tenant_id, customer_id, day_bucket, created_at,
                order_id, status, currency, total_minor_units,
                aggregate_version, deleted
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """);
    }

    void writeForSnapshot(CanonicalOrder order) {
        LocalDate day = order.createdAt()
                .atZone(ZoneOffset.UTC).toLocalDate();
        session.execute(upsert.bind(
            order.key().tenantId(),
            order.customerId(),
            day,
            order.createdAt(),
            order.key().orderId(),
            order.status(),
            order.currency(),
            order.totalMinorUnits(),
            order.version(),
            order.deleted()));
    }
}
~~~

**Phạm vi của ví dụ:** hàm `writeForSnapshot` chỉ dùng cho **snapshot ổn định, target riêng chưa nhận ghi cạnh tranh**. Nó **chưa** có guard chống stale update, chưa có điều phối CDC hay chi tiết CL. Không gọi chính hàm upsert này để xử lý replay chồng lấp với backfill trên bảng đang phục vụ rồi coi đã an toàn. Production writer cần cố định consistency level phù hợp, timeout, retry, idempotency và kiểm tra kết quả.

### 11.3. Bộ kiểm tra riêng cho Cassandra

- Partition key có phân phối đều và bao phủ access pattern thực; không tạo partition quá lớn.
- Clustering order cùng tie-breaker `orderId` đúng với API, nhất là lúc có hai order cùng createdAt.
- Query parity trên mỗi tenant/customer/day, bao gồm phân trang, range ngày và filter trạng thái nếu API hứa hỗ trợ.
- Version và delete không bị sự kiện cũ overwrite; không có row tại customer cũ sau khi chuyển owner theo hợp đồng.
- Consistency level/quorum, retry và timeout sau cutover đáp ứng SLO; test với cluster thực khi cần chịu lỗi.
- Không vô tình dùng Cassandra `TTL` để xóa dữ liệu nghiệp vụ trước retention; backup/snapshot và tombstone policy tương thích với migration.

## 12. Redis: chuyển trạng thái sang cache với TTL và version guard

Redis rất phù hợp cho lookup theo key, nhưng **cache-aside không yêu cầu mọi key đều có mặt**. Do đó đối soát Redis nên chia hai loại:

- **Cache hit correctness:** giá trị trả ra phải tương ứng nguồn theo version/độ trễ đã cam kết; không lộ tenant hoặc bản ghi bị xóa.
- **Cache operation correctness:** miss phải fallback nguồn, cache write có TTL hợp lệ, lỗi Redis không được tạo dữ liệu nghiệp vụ giả hoặc làm API thiết yếu sai.

### 12.1. Namespace và hash tag

Một quy tắc key có version:

~~~text
order-status:G42:{shop-01|order-42}
  status: PAID
  version: 17
  deleted: 0
  updatedAtUtc: 2026-11-28T10:02:00Z
~~~

Đối với Redis Cluster, đoạn trong `{...}` là hash tag; cùng tag sẽ cùng slot. Cần encode tenant/orderId tránh nhập nhằng do dấu `|`; nếu mọi key của một tenant dùng cùng tag thì có thể tạo hot slot. Dù cache schema thay đổi, key nên mang **generation** để consumer cũ không phá dữ liệu thế hệ mới.

### 12.2. Script kiểm tra version trong một key

~~~lua
-- KEYS[1] target Redis hash
-- ARGV[1] incoming aggregate version, ARGV[2] status,
-- ARGV[3] deleted ("1" or "0")
local version = tonumber(ARGV[1])
if not version or version < 1 then
  return redis.error_reply("INVALID_VERSION")
end

local oldVersion = tonumber(
  redis.call("HGET", KEYS[1], "version") or "0")
if version <= oldVersion then
  return 0
end

redis.call("HSET", KEYS[1], "version", version)
if ARGV[3] == "1" then
  redis.call("HDEL", KEYS[1], "status")
  redis.call("HSET", KEYS[1], "deleted", "1")
else
  redis.call("HSET", KEYS[1],
      "status", ARGV[2], "deleted", "0")
end
return 1
~~~

Đây là ví dụ kiểm tra **một key duy nhất** trong một Redis instance/shard, không phải transaction toàn hệ. Trong ứng dụng thật phải kiểm tra ARGV[3], định dạng version, range number và quy tắc expire/tombstone; nếu version vượt khả năng biểu diễn chính xác của Lua number, cần đổi định dạng so sánh hoặc dùng cơ chế khác. Lua script có thể chạy atomic trên Redis nhưng không tự làm replication thành synchronous durable.

**Vấn đề TTL:** nếu hash lưu cả version và trạng thái hết hạn, một replay cũ sau expiration có thể tạo lại status sai vì version guard cũng đã mất. Cần giữ deletion/version ledger đủ dài, áp dụng generation epoch hoặc bảo đảm event cũ không thể truy cập target mới. Nếu status có `businessExpiresAt`, tính TTL từ **thời điểm thực khi nạp**, không đặt lại TTL đầy đủ của đối tượng đã sắp hết hạn.

### 12.3. Tiêu chí đúng cho Redis

| Kiểm tra | Oracle | Điều kiện đạt |
|---|---|---|
| Key namespace | Tenant+orderId canonical | Hai tenant cùng orderId không va chạm |
| Hit value | Canonical status và version | Không vượt sai lệch/lag được chấp nhận |
| Miss fallback | MongoDB nguồn | Trả dữ liệu đúng và không tạo duplicate |
| DELETE | Deletion ledger / source | Không trả lại dữ liệu bị xóa |
| TTL | Business expire vs cache eviction policy | Không kéo dài thời hạn nghiệp vụ |
| Cache memory | Giới hạn bộ nhớ/eviction policy | Không làm quá tải Redis hoặc nguồn khi miss |
| Failover | Topology và client cấu hình phù hợp | Không khẳng định acknowledged write luôn bền vững trong replication bất đồng bộ |

Khi chỉ chuyển cache, không cần đưa tỷ lệ `cache_keys/source_orders` về 100%; đó thường là mục tiêu sai và có thể gây OOM khi prewarm tất cả record.

## 13. Neo4j: chuyển document thành graph theo quan hệ có thể đối soát

Ví dụ mỗi đơn hàng thuộc một customer và chứa các SKU. Khi chuyển MongoDB document sang Neo4j, cần quyết định:

- Một Order node tương ứng `tenantId+orderId` hay `orderId` toàn cục?
- Có tạo một Product node cho mỗi SKU toàn catalog hay mỗi product line?
- Hai line cùng SKU được biểu diễn bằng **một cạnh kèm quantity tổng** hay **hai LineItem node**?
- Order bị xóa thì xóa cạnh nào, giữ tombstone bao lâu?
- Mối quan hệ về quyền truy cập có bị dựng lại theo version mới hay không?

Nếu chưa trả lời, **count cạnh không thể có một giá trị kỳ vọng duy nhất**.

### 13.1. Constraints và thao tác idempotent

Với Neo4j 5, có thể tạo constraints trên business key:

~~~cypher
CREATE CONSTRAINT order_v2_unique IF NOT EXISTS
FOR (o:OrderProjectionV2)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;

CREATE CONSTRAINT customer_v2_unique IF NOT EXISTS
FOR (c:CustomerProjectionV2)
REQUIRE (c.tenantId, c.customerId) IS UNIQUE;
~~~

Khi backfill một order không bị xóa:

~~~cypher
MERGE (o:OrderProjectionV2 {
  tenantId: $tenantId, orderId: $orderId
})
ON CREATE SET o.version = -1
WITH o
WHERE o.version < $version
SET o.status = $status, o.version = $version, o.deleted = false
WITH o
MERGE (c:CustomerProjectionV2 {
  tenantId: $tenantId, customerId: $customerId
})
MERGE (o)-[:PLACED_BY]->(c);
~~~

Cypher này phù hợp để **minh họa logic version guard** cho một writer được điều phối; không tự đảm bảo serializable compare-and-set khi nhiều writer cùng cập nhật một node. Nếu phát triển pipeline song song, phải quyết định cơ chế tuần tự theo aggregate, khóa/transaction hoặc kiểm soát version dưới tranh chấp. `MERGE` kết hợp uniqueness constraint giúp tránh một số duplicate node; không thay thế mọi kiểm chứng quan hệ.

### 13.2. Di chuyển graph không chỉ là đếm node

Bộ reconciliation cho Neo4j phải kiểm tra:

1. Tập `OrderProjectionV2` theo business key, version và deleted state so với `f(source)`.
2. Mỗi order có đúng số cạnh `PLACED_BY` theo thiết kế; customer thuộc cùng tenant.
3. Tập `CONTAINS_PRODUCT` phù hợp distinct SKU hoặc line-item mapping đã được công bố.
4. Không có cạnh mồ côi về mặt nghiệp vụ, cross-tenant edge hoặc quan hệ đã bị thu hồi.
5. Truy vấn duyệt giới hạn chiều sâu, bộ lọc ACL và phân trang trả kết quả theo hợp đồng API.
6. Sau cutover, Java driver dùng routing, bookmark/causal read theo nhu cầu, retry transaction một cách idempotent.

Nếu target graph là **nguồn ghi có thẩm quyền mới**, các quan hệ được thêm trực tiếp ở Neo4j sau cutover phải có cơ chế audit/backup riêng. Không thể tiếp tục dùng MongoDB làm oracle duy nhất cho tất cả graph edit mới.

### 13.3. So tập cạnh, không chỉ tổng số

Giả sử nguồn chứa hai order:

~~~text
shop-01/o1 -> customer c1
shop-01/o2 -> customer c2
~~~

Một graph có hai cạnh:

~~~text
shop-01/o1 -> customer c2
shop-01/o2 -> customer c1
~~~

**Tổng cạnh vẫn bằng 2**, nhưng mọi quan hệ đều sai. Cần đối soát **tuple set**:

~~~text
(tenantId, sourceOrderId, relationshipType, targetEntityId)
~~~

Đối với cạnh có property quan trọng như quantity hoặc role, thêm property canonical vào tuple/hash; với cạnh nhiều phiên bản, ghi version/validFrom hoặc thời hạn hiệu lực theo contract. Không truy vấn graph không giới hạn để xuất toàn bộ dữ liệu sang JVM; phân đoạn theo tenant/ID và streaming kết quả có backpressure.

## 14. Xây reconciler Java để biến tiêu chí thành kết quả kiểm thử

Reconciliation phải có một **bộ so sánh tách khỏi driver**. Với mỗi target, tạo hai luồng kết quả: **expected** được tính từ CanonicalOrder nguồn tại barrier W1 bằng mapping version đã duyệt; **actual** được đọc ở target rồi chuẩn hóa về cùng schema. Chẳng hạn Cassandra read model chỉ chứa customerId, status, currency, totalMinorUnits và version nên không cần so trường lines của nguồn với bảng này.

### 14.1. Comparator cho một partition vừa bộ nhớ

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

record OrderListView(
        OrderKey key,
        String customerId,
        String status,
        String currency,
        long totalMinorUnits,
        long version) {}

record ReconciliationDiff(
        OrderKey key,
        String reason,
        OrderListView expected,
        OrderListView actual) {}

final class OrderListReconciler {
    static OrderListView project(CanonicalOrder o) {
        if (o.deleted()) {
            throw new IllegalArgumentException(
                "Deleted order is excluded from this read model");
        }
        return new OrderListView(
            o.key(), o.customerId(), o.status(), o.currency(),
            o.totalMinorUnits(), o.version());
    }

    static List<ReconciliationDiff> compare(
            Map<OrderKey, OrderListView> expected,
            Map<OrderKey, OrderListView> actual) {

        Set<OrderKey> keys = new HashSet<>(expected.keySet());
        keys.addAll(actual.keySet());

        List<OrderKey> sorted = keys.stream()
            .sorted(Comparator.comparing(OrderKey::tenantId)
                .thenComparing(OrderKey::orderId))
            .toList();

        List<ReconciliationDiff> diffs = new ArrayList<>();
        for (OrderKey key : sorted) {
            OrderListView e = expected.get(key);
            OrderListView a = actual.get(key);
            if (e == null) {
                diffs.add(new ReconciliationDiff(
                    key, "UNEXPECTED_TARGET_KEY", null, a));
            } else if (a == null) {
                diffs.add(new ReconciliationDiff(
                    key, "MISSING_TARGET_KEY", e, null));
            } else if (!e.equals(a)) {
                diffs.add(new ReconciliationDiff(
                    key, "VALUE_OR_VERSION_MISMATCH", e, a));
            }
        }
        return List.copyOf(diffs);
    }
}
~~~

Mã minh họa giả định đầu vào Map đã được kiểm tra **không có duplicate key**. Nếu hai row target cùng biểu diễn một OrderKey, chuyển thẳng vào Map với thao tác overwrite sẽ che giấu duplicate. Adapter phải đếm multiplicity và báo lỗi DUPLICATE_BUSINESS_KEY trước khi tạo map. Với Cassandra, một order có thể nằm ở **hai partition khác nhau** nếu customerId thay đổi; cần so tập target key chứa cả partition key, không chỉ query đúng customer mới.

Đối với tập lớn, giữ hàng triệu row trong Map có thể gây tràn heap. Nên dùng một trong các cách:

- **Sorted streaming merge join:** hai luồng expected/actual được sắp theo business key và so từng record.
- **Partition manifests:** đối chiếu số lượng và canonical hash theo tenant/day/range, khoan sâu partition khác nhau.
- **External sort:** ghi những chunk đã sắp xếp vào storage tạm có quota, rồi merge.
- **Sampling phân tầng** trong thời gian chạy, kết hợp **full key-set reconciliation** trước công bố đối với những miền yêu cầu exact correctness.

Không dùng mỗi tổng row count làm oracle: một missing record và một unexpected record có thể triệt tiêu nhau về tổng.

### 14.2. Test một mismatch có chủ đích

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Map;
import org.junit.jupiter.api.Test;

class OrderListReconcilerTest {
    @Test
    void reportsChangedValueEvenWhenKeyCountMatches() {
        OrderKey key = new OrderKey("shop-01", "order-42");
        OrderListView expected = new OrderListView(
            key, "customer-7", "PAID", "VND", 125000L, 17L);
        OrderListView wrong = new OrderListView(
            key, "customer-7", "CREATED", "VND", 125000L, 16L);

        var diffs = OrderListReconciler.compare(
            Map.of(key, expected), Map.of(key, wrong));

        assertEquals(1, diffs.size());
        assertEquals("VALUE_OR_VERSION_MISMATCH", diffs.get(0).reason());
    }
}
~~~

Đây là **unit test comparator**, chưa chứng minh snapshot, CDC hay transaction/consistency của Cassandra. Cần bổ sung integration test qua driver với các node/cluster thật để kiểm tra retry, timeout, locking và deleted record.

### 14.3. Chỉ tiêu định lượng và cách đọc kết quả

Gọi E và A là tập **business key** expected và actual ở cùng một scope/barrier:

\[
\text{missing}=|E\setminus A|,\quad
\text{unexpected}=|A\setminus E|
\]

Trong giao của hai tập, đếm các key có giá trị hoặc version không khớp thành **valueMismatch**. Coverage được định nghĩa:

\[
\text{coverage}=
\begin{cases}
1,& |E|=0 \text{ và } |A|=0\\
\frac{|E\cap A|}{|E|},& |E|>0.
\end{cases}
\]

Coverage cao có thể hữu ích cho báo cáo tiến độ, nhưng không thay tiêu chí exact đối với order, payment, quyền truy cập và xóa dữ liệu. Với projection cố ý bỏ record đã xóa, phải định nghĩa E bằng **phép chiếu có lọc** từ source, không lấy toàn bộ count của source.

### 14.4. Khi nào chấp nhận sai số?

Sai số có thể được phép với một số phép tổng hợp thống kê hoặc vector search approximate, nhưng **ngưỡng, đơn vị và thời điểm đo** phải công bố:

~~~yaml
checks:
  order_total_minor_units:
    comparison: exact
    allowed_mismatch: 0
  dashboard_conversion_rate:
    comparison: absolute_error
    max_error: 0.001
    window: same_event_time_day_utc
  acl_and_erasure:
    comparison: exact
    allowed_mismatch: 0
~~~

Không dùng tolerance phần trăm cho tiền chỉ vì tỷ lệ sai toàn hệ nhỏ. Nếu API không hứa thứ tự, so tập kết quả; nếu API có pagination/sort, phải so **thứ tự**, tie-breaker và page token.

## 15. Idempotency, version guard, checkpoint và unknown outcome

Worker migration có thể đọc lại record hoặc event nhiều lần sau restart. Dùng semantics **at-least-once + idempotent apply** là chiến lược thực tế với các hệ lưu trữ khác nhau; không mặc định có exactly-once xuyên MongoDB, Redis, Cassandra và Neo4j.

### 15.1. Tối thiểu mỗi thay đổi có ID, version và vị trí log

~~~json
{
  "eventId": "evt-9dc3",
  "aggregateType": "Order",
  "tenantId": "shop-01",
  "orderId": "order-42",
  "aggregateVersion": 18,
  "schemaVersion": 4,
  "operation": "ORDER_CANCELED",
  "sourceCommitRef": "outbox-sequence-9842",
  "occurredAt": "2026-11-28T10:04:00Z"
}
~~~

eventId nhận diện bản phát lại của cùng sự kiện; aggregateVersion thể hiện thứ tự trong phạm vi một order; sourceCommitRef/offset phục vụ checkpoint log. Không dùng offset trên partition A để so với offset của partition B rồi suy ra thứ tự toàn cục.

Nếu sự kiện v18 thiếu field cần dựng target, consumer có thể tải lại full state từ source nhưng phải hiểu kết quả đó có thể đã là version v21; **đọc full state v21 không còn tương đương replay trạng thái v18**.

### 15.2. Ma trận xử lý version và gap

Giả sử version hiện tại của một order ở target là 20:

| Incoming | Trạng thái | Full-state event | Delta event |
|---|---|---|---|
| v19 | Cũ hơn | Bỏ qua nếu guard đủ bền | Bỏ qua/đối soát theo quy tắc |
| v20 cùng eventId | Trùng lặp | Không đổi trạng thái | Không áp hiệu ứng lần hai |
| v20 khác eventId, payload khác | Xung đột | Quarantine, đối chiếu nguồn | Quarantine, không tự chọn |
| v21 | Liền kề | Apply khi hợp lệ | Apply nếu tiền điều kiện đúng |
| v23 | Thiếu v21/v22 | Có thể apply full state v23 nếu contract cho phép, nhưng phải ghi nhận gap | Không áp delta mù, yêu cầu replay/repair |

Với DELETE cần giữ version/tombstone hoặc deletion ledger lâu hơn khoảng mà snapshot/event cũ có thể tới đích. Nếu xóa vật lý cả record và version guard, event v19 có thể resurrect một order đã xóa ở v22.

### 15.3. Checkpoint gắn với ACK của từng target

~~~text
Đọc event v21 @ partition 2 / offset 1560
    -> Validate schema, tenant, version, delete
    -> Apply Cassandra / Redis / Neo4j G42
    -> ACK hoặc xác minh outcome nếu timeout
    -> Đánh dấu từng target đã xử lý
    -> Chỉ commit checkpoint tương ứng sau ACK
~~~

Nếu Cassandra ACK còn Redis timeout, không được tiến checkpoint của Redis. Có thể lưu receipt theo cặp (eventId, target) hoặc dùng một coordinator chờ tất cả target bắt buộc. Với bulk API có partial failure, phải kiểm tra **từng item** trước khi báo batch ACK.

Timeout không chứng minh write chưa xảy ra. Retry một lệnh tăng counter, append event hoặc tạo quan hệ mà không có idempotency có thể nhân đôi hiệu ứng. Sử dụng unique business key, version guard, read-after-error và retry có backoff/deadline.

Một event sai schema có thể vào DLQ có kiểm soát, nhưng không được tự động bỏ qua nếu nó bắt buộc để target đúng. Muốn cutover cần chứng minh **không còn event cần thiết bị thiếu**; chỉ số processed_total tăng không phải bằng chứng đã hội tụ.

### 15.4. Xử lý schema evolution

Source snapshot có thể ở schema version 3 nhưng CDC đã phát event version 4. Mapper cần biết:

1. Cách nâng dữ liệu cũ về canonical model version mới.
2. Field được thêm, loại bỏ hoặc đổi tên có default hợp lệ theo miền hay không.
3. Rounding của money, timezone, enum và null/missing có được bảo toàn?
4. Event cũ có còn deserialize được sau cập nhật Java driver/serializer?
5. Schema target mới có đủ để chứa dữ liệu không thể đảo ngược không?

Lưu **mapping version cùng mỗi migration generation**. Khi phép chiếu thay đổi hành vi đáng kể, tạo thế hệ mới và đối soát lại; không sửa mapper đang chạy giữa job mà không đổi manifest/checkpoint.

## 16. Khi nào được chuyển kho ghi có thẩm quyền?

Tạo bản đọc dẫn xuất và **thay source of truth** khác nhau về rủi ro. Nếu muốn chuyển writer từ MongoDB sang Cassandra hoặc Neo4j, kiến trúc phải đảm bảo tại một thời điểm chỉ có **một đường ghi được phép quyết định trạng thái cuối cùng** cho mỗi aggregate, trừ khi chủ động thiết kế hệ multi-writer với conflict resolution.

### 16.1. Phương án chuyển writer có rào chắn

~~~mermaid
flowchart TD
    A[MongoDB đang là source of truth]
    B[Backfill target thế hệ mới]
    C[Replay CDC và đối soát]
    D{Target đáp ứng contract ghi?}
    D -- Chưa --> X[Giữ writer cũ, sửa thiết kế]
    D -- Đạt --> E[Gating writes, xử lý transaction đang bay]
    E --> F[Chốt barrier W1, catch-up và validate]
    F --> G[Chuyển writer epoch có fencing]
    G --> H[Chỉ target mới nhận ghi]
    H --> I[Canary, theo dõi, reconciliation]
    A --> B --> C --> D
~~~

Một **writer epoch/fencing token** giúp ngăn service cũ tiếp tục ghi sau cutover. Nhưng cơ chế này phải được kiểm tra tại điểm ghi có thẩm quyền; chỉ thay một giá trị config mà process cũ có thể phớt lờ **không đủ** để chống split-brain.

~~~text
writerEpoch=42: chỉ writer MongoDB được phép ghi
chốt W1, chờ in-flight transaction và ACK/outbox
writerEpoch=43: chỉ writer Cassandra được phép ghi
late writer giữ epoch=42: bị fence từ chối
~~~

Nếu target không thể kiểm tra epoch cùng ranh giới atomic write phù hợp, phải dừng writer cũ hoàn toàn hoặc dùng cơ chế điều phối mạnh tương đương trước khi bật writer mới. Không dựa duy nhất vào lock có TTL mà thiếu fencing.

### 16.2. Vì sao dual-write ngây thơ có thể làm lệch dữ liệu?

~~~text
Java API -> write MongoDB OK
         -> write Cassandra TIMEOUT
         -> trả 200 hay 500?
~~~

Timeout không cho biết Cassandra đã ghi hay chưa. Nếu trả thành công, một phía có thể thiếu dữ liệu; nếu trả thất bại và client retry, source có thể nhận command lần hai. Ghi trực tiếp vào hai kho không có transaction chung tạo ra bài toán unknown outcome và conflict.

Những hướng thiết kế có điều kiện:

1. **Một source writer + outbox/CDC:** MongoDB quyết định trạng thái, target theo sau; chỉ chuyển quyền ghi khi đã catch-up và đối soát.
2. **Idempotent command log:** mỗi command có ID ổn định, được lưu ở một nguồn có thẩm quyền rồi áp theo thứ tự lên các projection.
3. **Workflow/saga:** theo dõi các bước, retry và compensation theo nghiệp vụ; có ledger để đối soát.
4. **Dual-write có giao thức receipt:** chỉ nếu mọi outcome và khả năng sửa lệch đã được thiết kế, thử nghiệm và có nguồn thẩm quyền rõ.

Không thể trông đợi một job đối soát chạy ban đêm tự cung cấp atomicity cho transaction nhận request vào ban ngày.

### 16.3. Kiểm thử lại đường ghi sau khi đổi loại kho

Khi Cassandra trở thành nguồn đơn hàng, phải thiết kế lại:

- Tính duy nhất của tenantId+orderId dưới nhiều Java worker, request retry và timeout.
- Atomicity hoặc workflow thay thế cho thay đổi Order + Outbox.
- Cập nhật trạng thái có điều kiện và concurrency control; LWT có chi phí và phạm vi riêng.
- Các query API mà MongoDB từng hỗ trợ nhưng Cassandra không cung cấp trực tiếp, ví dụ filter động qua nhiều field.
- Backup/restore, replication factor, consistency level, compaction/tombstone, khả năng chịu lỗi và RPO/RTO.
- Đường rebuild Redis/Neo4j từ nguồn mới cùng log thay đổi đủ để phát lại.

**Logged batch Cassandra không thay thế transaction nhiều document với isolation của MongoDB.** Nếu một nghiệp vụ vẫn phụ thuộc guarantee đó, target chưa đủ điều kiện làm nguồn chính theo contract hiện tại.

## 17. Shadow read, canary và cutover có thể kiểm chứng

Sau khi backfill, catch-up và reconciliation đạt, target có thể nhận **shadow read** trước khi chuyển response thật của người dùng.

### 17.1. Shadow read không làm thay đổi nghiệp vụ

Một request Java lấy danh sách order:

~~~text
Production response -> MongoDB route hiện hành
Shadow read         -> Cassandra generation G42
Normalize           -> cùng OrderListView contract
Compare             -> keyset, version, field, sort/page, latency
Report              -> diff đã pseudonymize, không lộ PII
Return              -> chỉ production response
~~~

Shadow read cần timeout, concurrency quota và rate limit riêng; không làm tăng p99 của request chính hoặc gây side effect lên dữ liệu. Với eventual consistency được phép, so tại cùng barrier hoặc dùng ngưỡng lag đã định nghĩa; so hai kết quả live ở thời điểm khác nhau có thể tạo false positive.

### 17.2. Canary theo từng use case

| Giai đoạn | Phạm vi | Điều kiện để tăng tỷ lệ |
|---|---|---|
| Shadow | 0% response từ target | Query parity, lag và latency đã đo; không có dữ liệu cấm |
| Canary nhỏ | Một nhóm tenant/request có fallback | Không có mismatch bắt buộc, lỗi/p99 trong SLO |
| Canary rộng | Tăng nhóm tenant/region theo bước | DLQ, checkpoint, version và memory ổn định |
| Full read cutover | Target xử lý request chính | Reconciliation đã đạt và rollback route sẵn sàng |
| Soak | Theo dõi đủ chu kỳ tải/ngày/tuần | Không có regression ở update, DELETE, ACL và truy vấn hiếm |

Đảm bảo **request affinity** hoặc gắn generation vào pagination token: một người dùng chuyển trang qua hai kho có thể thấy duplicate/missing record do hai page token khác nhau. Nếu API yêu cầu read-your-writes, cần kiểm thử session consistency/bookmark/consistency level tương ứng, không chỉ một GET độc lập.

### 17.3. Chọn generation qua Java repository

~~~java
enum ReadGeneration { LEGACY, V2 }

interface OrderListRepository {
    List<OrderListView> findByCustomer(
        String tenantId,
        String customerId,
        String pageToken,
        int limit);
}

// Lấy route snapshot ở đầu request để tránh trộn version.
ReadGeneration generation = routeProvider.forTenant(tenantId);
OrderListRepository repo =
        generation == ReadGeneration.V2
            ? cassandraOrderListRepository
            : mongoOrderListRepository;

return repo.findByCustomer(
        tenantId, customerId, pageToken, requestedLimit);
~~~

Đoạn trên minh họa một phần service method, với routeProvider và các repository là thành phần dự án, không phải Java SDK có sẵn. Page token nên mang **generation và mapping version**, bởi Cassandra paging state không thể dùng trực tiếp làm MongoDB cursor, và ngược lại. Nếu client giữ token từ trước cutover, phải quy định giữ route cũ cho đến hết trang, chuyển token có kiểm chứng hoặc trả lỗi yêu cầu phân trang lại.

### 17.4. Rollback chỉ an toàn khi dữ liệu không bị bỏ lại phía sau

Nếu MongoDB vẫn là source và Cassandra chỉ là projection, có thể quay read route về MongoDB nếu nó còn khả năng phục vụ và dữ liệu đã được xác nhận đúng. Nhưng nếu đã chuyển **writer** sang Cassandra, không thể đơn giản bật lại MongoDB từ snapshot cũ: mọi write mới sau W1 có thể bị mất khỏi route quay về.

Rollback writer phải có:

- Durable log/command ledger kể từ thời điểm chuyển quyền.
- Cơ chế reverse catch-up hoặc migration ngược cho dữ liệu mới, có quy tắc conflict.
- Một barrier mới, đối soát hai phía và xử lý unknown commit outcome.
- Fencing writer hiện tại trước khi bật writer cũ.
- Đánh giá dữ liệu đã xóa, quyền truy cập và side effect ngoài hệ thống.

Nếu không chứng minh được rollback an toàn, giữ writer mới và dùng **forward fix**, hoặc tạm ngừng ghi để khắc phục. Rollback một tuyến đọc đã lỗi không phải lý do để đảo ngược transaction nghiệp vụ đã cam kết với khách hàng.

## 18. Đo hiệu năng cùng tính đúng đắn

Giả sử chuyển **12 triệu order** với throughput backfill hiệu dụng **4.000 order/giây**:

\[
T_{\mathrm{ideal}}=\frac{12\,000\,000}{4\,000}
=3\,000\text{ giây}=50\text{ phút}
\]

Đây chỉ là thời gian lý tưởng cho backfill, chưa tính snapshot, validation, index build, CDC catch-up, mismatch repair, shadow test hay cutover. Một order có thể sinh nhiều graph edges nên số write target lớn hơn số document nguồn.

### 18.1. Giới hạn tài nguyên

| Tài nguyên | Thứ phải giới hạn | Hậu quả nếu bỏ qua |
|---|---|---|
| JVM heap | Page/batch size, object chưa ACK, queue in-flight | OutOfMemory, GC pause kéo dài |
| MongoDB | Cursor, connection pool, read IOPS, p99 | Source bị nghẽn khi còn phục vụ user |
| Cassandra | Request concurrency, partition size, CL, compaction | Hot partition, timeout và writes không ổn định |
| Redis | Memory, eviction, network, key TTL | Cache storm, mất version guard |
| Neo4j | Transaction size, degree, contention, heap | Lock contention, memory spike |
| CDC log | Retention thời gian/byte, consumer lag | W0 bị cắt trước khi catch-up |
| Reconciler | Sorted join memory, temp storage | Quá tải JVM hoặc đối soát không đầy đủ |

Backfill nên dùng concurrency **có giới hạn**, batch phù hợp và backpressure; không tạo vô hạn CompletableFuture rồi chờ tất cả ở cuối. Có thể song song hóa theo tenant hoặc khoảng khóa nếu mọi worker dùng checkpoint riêng và không tranh ghi cùng aggregate.

### 18.2. Chỉ số tiến độ và đúng đắn

~~~text
migration_source_read_total
migration_mapped_total
migration_target_write_acked_total{target,generation}
migration_target_write_failed_total{target,reason}
migration_checkpoint_lag_records{partition,target}
migration_expected_key_total{target,scope}
migration_missing_key_total{target,scope}
migration_unexpected_key_total{target,scope}
migration_value_mismatch_total{target,field}
migration_duplicate_key_total{target}
migration_forbidden_deleted_record_total{target}
migration_acl_violation_total{target}
migration_shadow_query_mismatch_total{query_family}
migration_canary_error_rate
migration_canary_p99_latency_seconds
~~~

Đừng dùng bytes read làm đại diện cho records đã ACK, hoặc records written thay cho records đã đối soát. Metric labels cần cardinality thấp như target, generation, environment, partition nhóm; không log orderId, email, token hay full payload nhạy cảm vào label.

### 18.3. RPO/RTO và mức sẵn sàng theo loại migration

- Với **read projection migration**, mục tiêu chính có thể là migration lag, thời hạn cutover và độ mới API; RPO nguồn vẫn phụ thuộc backup/CDC của nơi có thẩm quyền.
- Với **writer migration**, phải định nghĩa rõ thời gian gián đoạn ghi, transaction đã ACK được bảo toàn và khả năng phục hồi sau failover.
- Với **rollback**, đo thời gian trở lại trạng thái an toàn; route cũ bật lên nhanh nhưng thiếu write mới không đạt yêu cầu.

Thời gian job copy không phải toàn bộ thời gian migration. Báo cáo cần ghi cả validation, canary, cắt tuyến và đối soát sau cutover.

## 19. Bảo vệ dữ liệu cá nhân, quyền truy cập và chính sách xóa

Một migration có thể vượt qua tất cả kiểm tra về count và throughput nhưng vẫn là lỗi nghiêm trọng nếu chuyển sai quyền hoặc tái hiện thông tin đã bị xóa. Trong hệ NoSQL nhiều loại kho, tenant/ACL có thể được biểu diễn khác nhau:

- MongoDB lọc tenantId trong query và có chính sách cấp quyền của service.
- Cassandra partition key chứa tenantId nhưng **việc có tenantId trong khóa không tự là authorization**.
- Redis dùng namespace theo tenant; application phải ngăn đọc key của tenant khác.
- Neo4j có thể chứa quan hệ truy cập trực tiếp hoặc graph projection; dữ liệu quan hệ nhạy cảm cần kiểm chứng cả node và edge.

### 19.1. Không bao giờ lấy key prefix làm bằng chứng bảo mật

Một URI hoặc key chứa tenantId không chứng minh requester được quyền truy cập tenant đó. Trước và sau migration, service phải kiểm tra authorization theo **ngữ cảnh người dùng đã xác thực**. Các query shadow hoặc reconcile cần quyền đọc có kiểm soát và không trả dữ liệu giữa tenant ngay cả khi script mapping bị lỗi.

Ví dụ một lỗi cần bắt:

~~~text
source:
  tenant shop-01 / order-42 -> customer-7
  tenant shop-02 / order-42 -> customer-9

target sai:
  Redis key order-42 -> PAID
  Neo4j Order(orderId=42) -> customer-9

target đúng:
  mỗi business key bao gồm tenantId + orderId
  quan hệ graph không băng qua tenant khi domain không cho phép
~~~

Đối soát nên có **zero cross-tenant violations** làm cổng bắt buộc, không lấy tỷ lệ phần trăm nhỏ để chấp nhận lộ quyền.

### 19.2. Đặc biệt xử lý dữ liệu bị xóa và TTL

Giả sử source snapshot S0 chứa customer có yêu cầu xóa ở W0+1, còn backfill chạy chậm và ghi document cũ sau DELETE event. Nếu target không có version/tombstone, dữ liệu có thể xuất hiện trở lại.

Tiêu chí cần có:

1. DELETE/tombstone mang business key, version và thời điểm hợp lệ.
2. Projection chặn version thấp hơn tạo lại bản ghi; tránh bỏ deletion ledger trước replay horizon.
3. Khi restore/migrate từ backup cũ, phải áp lại các yêu cầu xóa có hiệu lực theo nguồn có thẩm quyền.
4. TTL ở Redis, Cassandra hay MongoDB không thay thế chính sách xóa nghiệp vụ; rebuild không được kéo dài hiệu lực session hoặc dữ liệu có hạn.
5. Các hệ tìm kiếm, index, backup, log và graph đọc phải được kiểm tra riêng trước công bố.

Nếu một bản dẫn xuất không thể chắc chắn đã xử lý DELETE/ACL revocation, **không bật lại endpoint đọc** chỉ vì phần lớn bản ghi khác khớp.

### 19.3. Lưu chứng cứ mà không lộ dữ liệu

Trong migration logs/metrics:

- Không ghi full document, payment card, secret, access token hoặc PII nhạy cảm.
- Dùng migrationId, generation, scope, partition, checkpoint, field name và mã lỗi.
- Khi bắt buộc truy vết business key, dùng pseudonymized ID hoặc hệ thống lưu bằng chứng có phân quyền/retention.
- Phân biệt audit log phục vụ giải trình với operational log có thời hạn ngắn; giới hạn quyền tải báo cáo mismatch.
- Kiểm chứng quyền truy cập của các tài khoản backfill và reconciler, bởi chúng thường có quyền đọc phạm vi rộng hơn API bình thường.

## 20. Ma trận kiểm thử migration và fault injection

Không nên gọi một migration là PASS chỉ vì tập dữ liệu nhỏ chạy một lần thành công. Cần kiểm thử những thời điểm mà các hệ phân tán thường báo kết quả không chắc chắn và những trường hợp ánh xạ dễ mất ngữ nghĩa.

| Mã | Fixture/điều kiện | Tác động | Oracle và kết quả mong muốn |
|---|---|---|---|
| M01 | Nguồn có 100.000 order và 2 tenant trùng orderId | Backfill sang Cassandra | Mỗi tenant/orderId xuất hiện đúng tại partition được quy định, không trộn tenant |
| M02 | Nguồn có 20.000 record, hai record cùng giá trị nhưng khác ID | Mapping và dedup | Không gộp record hợp lệ chỉ vì hash nội dung giống nhau |
| M03 | Field tiền Decimal128 theo scale nghiệp vụ | Chuyển sang integer minor units | Mọi conversion chính xác hoặc báo validation error; không làm tròn âm thầm |
| M04 | Nguồn có missing, null, empty string | Map sang target | Giữ khác biệt theo contract; không tự chọn default sai |
| M05 | Một order có hai line cùng SKU | Build Neo4j edges | Số cạnh đúng theo quy tắc distinct SKU hoặc line-item ID đã chọn |
| M06 | Hai order cùng createdAt | Query Cassandra có phân trang | Tie-breaker orderId ổn định; không lặp/thiếu dòng |
| M07 | Source snapshot W0, thay đổi v11/v12 sau W0 | Backfill và replay CDC | Target hội tụ tới đúng trạng thái tại W1, không gap |
| M08 | Event v17 đến trước event v16 | Replay ngược thứ tự | Không ghi đè v17 bằng v16 |
| M09 | Consumer nhận duplicate cùng eventId | Phát lại và retry | Không nhân đôi row/counter/edge |
| M10 | Sự kiện v23 nhưng thiếu v22 | Thử delta operation | Dừng/quarantine/repair gap; không áp delta mù |
| M11 | DELETE v22 tới trước backfill v20 | Worker backfill ghi chậm | Record đã xóa không resurrect |
| M12 | Cache value hết TTL trước replay | Phát sự kiện cũ | Guard/epoch chặn stale status quay lại |
| M13 | Cassandra cập nhật partition key customerId | Di chuyển order sang khách hàng mới | Không còn row ở customer cũ khi trạng thái cuối cùng đã được chốt |
| M14 | MongoDB transaction thành công nhưng relay publish chậm | Reconnect và replay outbox | Không mất event, không tạo duplicate side effect |
| M15 | Sink ACK rồi worker crash trước checkpoint | Restart từ checkpoint cũ | Replay idempotent, không mất/nhân bản record |
| M16 | Sink timeout sau khi đã ghi một phần batch | Retry hoặc reconcile | Kiểm tra từng item, repair đúng phần còn thiếu |
| M17 | CDC log retention không đủ từ W0 | Đợi catch-up | Gate FAIL; không công bố target thiếu lịch sử |
| M18 | Graph và source có cùng node/edge count nhưng cạnh sai | Reconcile tuple set | Phát hiện sai quan hệ dù count bằng |
| M19 | API nguồn yêu cầu query động chưa thiết kế trên Cassandra | Query parity test | Contract fail hoặc hạn chế tính năng được phê duyệt trước cutover |
| M20 | Neo4j node cùng orderId ở hai tenant | MERGE thiếu tenantId cố ý | Test phát hiện cross-tenant collision, migration FAIL |
| M21 | Transaction MongoDB nhiều document | Chuyển writer sang target không có guarantee tương đương | Test concurrency/atomicity fail, chặn writer cutover |
| M22 | Canary 5% request thực | Chuyển route theo tenant | Query parity, error rate/p99 và ACL đạt theo ngưỡng |
| M23 | Rollback read route sau 1 giờ | Cho source tiếp tục ghi | Route fallback đọc source đủ mới, không mất dữ liệu đã ACK |
| M24 | Rollback writer sau nhiều giao dịch mới | Thử bật writer cũ chưa catch-up | Gate từ chối; không tạo split-brain hoặc mất write |
| M25 | Schema event cũ version 1 và mới version 4 | Replay từ W0 | Mapper tương thích hoặc quarantine có lý do; không silent default |
| M26 | Nguồn có dữ liệu cá nhân đã xóa sau snapshot | Migrate từ backup cũ | Suppression xóa còn hiệu lực trên mọi target trước công bố |
| M27 | Tải nguồn cao, Cassandra compaction và Redis eviction | Backfill có rate limit | Không tràn heap, không phá SLO nguồn, checkpoint tiến |
| M28 | Migration job mất điện rồi khởi động lại | Resume từ checkpoint | Tiến độ chính xác, không mất hoặc ghi trùng dữ liệu |

### 20.1. Kiểm thử bằng dữ liệu tổng hợp

Tạo dataset cố ý chứa tình huống biên:

- Nhiều tenant cùng orderId và customerId, ID Unicode/có dấu phân cách.
- Số tiền sát giới hạn kiểu long, Decimal128 không vừa scale, giá trị âm nếu miền hỗ trợ hoàn tiền.
- Ngày ở sát nửa đêm UTC, timezone khác, cùng timestamp, createdAt thay đổi (nếu miền cho phép).
- Document thiếu field, null, array rỗng và duplicate SKU.
- Record có deleted=true, tombstone version cao, event cũ đến muộn.
- Document/cạnh lớn, customer có số order rất nhiều, hot partition.
- Event retry, DLQ, duplicate eventId, payload khác nhau cùng version.

Đừng dùng dữ liệu production nhạy cảm trong CI nếu không có quy trình khử định danh và phân quyền phù hợp.

### 20.2. Phân biệt unit, integration và fault tests

| Tầng test | Kiểm tra tốt nhất | Không chứng minh được chỉ bằng tầng này |
|---|---|---|
| Unit | Pure mapper, canonical equality, key encoding, tolerance | CQL/Redis/Neo4j semantics và durability |
| Integration một node | Java driver, schema, prepared query, basic transaction/TTL | Replication/failover và đủ quorum |
| Integration nhiều node | Redis Cluster/Sentinel, Cassandra CL/RF, Neo4j routing, MongoDB replica set | Tất cả sự cố production và backup ngoài cluster |
| Fault injection | Timeout, crash sau ACK, mất log, đổi primary, recovery | Invariant của dữ liệu nếu chỉ xem log mà không đối soát |
| Canary/shadow | Query parity và độ trễ với workload thật | Tính đúng của mọi record nếu chỉ sampling |
| Recovery drill | Backup/restore, rebuild, RPO/RTO, cutover/rollback | Các lỗi chưa bao phủ bởi kịch bản diễn tập |

Một unit test giả lập Redis HSET hoặc Cassandra INSERT có thể cho kết quả đúng theo mapper nhưng bỏ qua TTL/timestamp/consistency. Với các invariant phụ thuộc storage engine, phải test bằng hệ thật trong môi trường cô lập phù hợp.

## 21. Runbook vận hành và cổng quyết định

Runbook nên đủ rõ để một nhóm khác có thể thực hiện lại cùng migration bằng manifest và kết quả test mà không đoán ý người triển khai.

| Bước | Việc thực hiện | Bằng chứng phải lưu |
|---|---|---|
| 01. Nhận diện owner | Xác định source of truth, read/write paths, phụ thuộc | Sơ đồ service–database, contact owner |
| 02. Chốt contract | Mapping version, business key, sort, null/TTL/DELETE, ACL và giao dịch | Migration manifest có tiêu chí đối soát |
| 03. Kiểm tra backup | Snapshot và log đủ, quyền/KMS/schema tương thích | Thử restore cô lập và checksum |
| 04. Dựng target | Tạo table/index/constraint và generation | Schema migration ID, capacity baseline |
| 05. Bắt thay đổi | Giữ durable CDC/outbox từ trước W0 | Watermark, retention horizon |
| 06. Backfill | Quét keyset/partition và ghi target có giới hạn | Checkpoint, write ACK, lỗi từng item |
| 07. Catch-up | Replay event hợp lệ đến barrier W1 | Offset từng partition, DLQ/gap đã xử lý |
| 08. Reconcile | So keyset/field/version/count/quan hệ/TTL/ACL | Mismatch report theo từng scope và ngưỡng |
| 09. Shadow read | So truy vấn thực nhưng giữ response cũ | Parity, latency, error metrics |
| 10. Canary | Chuyển route theo tenant/use case | SLO đạt, rollback route khả dụng |
| 11. Writer cutover nếu có | Fence writer cũ, chuyển authority có barrier | Writer epoch, kết quả commit, API tests |
| 12. Soak và follow-up | Theo dõi lag, stale records, update/delete mới | Biên bản RPO/RTO và errors sau cutover |
| 13. Retire | Dọn dữ liệu cũ khi đủ điều kiện, không mất bằng chứng | Approval/retention, chính sách xóa |

### 21.1. Mẫu biên bản nghiệm thu

~~~yaml
migration_id: order-read-v2
generation: G42
mapping_version: 4
source_snapshot: S0
target_barrier: W1
checks:
  expected_required_keys: 100000
  actual_required_keys: 100000
  missing: 0
  unexpected: 0
  duplicate_business_keys: 0
  wrong_money: 0
  stale_version: 0
  forbidden_deleted_records: 0
  acl_violations: 0
  wrong_graph_edges: 0
  query_parity_failed: 0
  required_partitions_caught_up: true
cutover:
  mode: read_projection
  state: READY
  rollback: authoritative_mongodb
observability:
  latency_slo: PASSED
  canary_error_slo: PASSED
~~~

Đây là dữ liệu minh họa, không phải kết quả test thật. Trong report production cần kèm **thời gian**, **tập tenant/partition**, **cách tính expected**, **hash/ID manifest**, **log/cảnh báo** và artifact test để người đánh giá xác minh được số liệu. Nếu zero mismatch chỉ dựa trên sampling nhỏ, không được ghi như full data reconciliation.

### 21.2. Điều kiện chặn cutover

**Bắt buộc dừng** nếu có một trong các dấu hiệu:

- Không xác định được nguồn có thẩm quyền hoặc chưa giải quyết khác biệt transaction semantics.
- Thiếu đoạn CDC/outbox cần thiết giữa snapshot và barrier.
- Sai business key hoặc mapping mất thông tin mà contract không cho phép.
- Cross-tenant access, privacy deletion resurrection, ACL mismatch.
- Unknown outcome khiến không thể chứng minh business write đã commit đúng một lần.
- Missing/duplicate/stale record còn vượt ngưỡng của target.
- Java query parity fail ở API bắt buộc hoặc target không đáp ứng SLO dưới canary.
- Rollback plan không bảo toàn write sau thời điểm chuyển writer.

Nếu một read-only analytics view cố ý eventual, có thể chỉ cho phép cutover phần đó theo ngưỡng lag/correctness được duyệt; không hạ ngưỡng của order/payment/authorization chỉ để mở toàn hệ thống.

## 22. Các sai lầm dễ gặp khi chuyển loại kho

| Sai lầm | Vì sao sai | Cách khắc phục |
|---|---|---|
| Chỉ so tổng số document và row | Missing/unexpected có thể bù nhau | So keyset, value/version và query-level parity |
| Coi Cassandra là MongoDB với cú pháp khác | Query và transaction model khác | Thiết kế bảng theo access pattern, kiểm thử bảo đảm được yêu cầu |
| Dùng Redis cache count = source count | Cache-aside không bắt buộc đầy đủ | Kiểm tra hit correctness và miss fallback |
| Chuyển ObjectId sang ID mới không có mapping | Mất liên kết với event và graph | Duy trì business ID ổn định, mapping ID có thể tra ngược |
| Hash JSON byte trực tiếp của driver | Field order/encoding/precision khác | Canonical schema, encoding và comparator versioned |
| Bỏ qua null vs missing | Tạo giá trị không tồn tại hoặc xóa field sai | Quy tắc chuẩn hóa và golden cases |
| Ghi tiền bằng double rồi round | Có thể sai số tài chính | BigDecimal/integer minor units với exact conversion |
| Bắt đầu CDC sau snapshot quá muộn | Tạo gap không thể bù bằng retry | Chốt W0 và giữ log từ trước ranh giới |
| Quét live source rồi coi đó là snapshot | Có update/delete vượt qua cursor | Snapshot nhất quán hoặc log liên tục kèm version guard |
| Ghi Cassandra upsert khi event tới lệch thứ tự | Write timestamp có thể ghi đè giá trị mới | Conditional/ordered writer, conflict handling |
| Dùng Neo4j node ID nội bộ làm khóa nghiệp vụ | ID không ổn định qua rebuild | Business key và uniqueness constraint |
| Chỉ đếm cạnh graph | Cạnh có thể nối sai customer/tenant | So canonical tuple set và thuộc tính |
| Đặt TTL trên Redis version guard quá ngắn | Event cũ có thể resurrect dữ liệu | Deletion/version ledger hoặc generation isolation |
| Save checkpoint trước sink ACK | Crash làm mất event chưa ghi | Save sau ACK, replay idempotent |
| Bỏ qua bulk per-item failure | Một phần target thiếu dữ liệu dù batch trả kết quả | Kiểm tra từng item và reconcile |
| Dual-write thẳng hai DB không có receipt | Unknown outcome và diverged state | Một authority + CDC/outbox hoặc giao thức bù |
| Quay writer về nguồn cũ sau cutover | Mất write đã xảy ra trên target mới | Reverse catch-up, barrier mới và fencing |
| Chuyển page token hai driver cho nhau | Token/sort semantics khác | Token có generation và adapter tương thích |
| Shadow read có side effect | Tạo dữ liệu hai lần hoặc tăng tải chính | Read-only, quota và timeout riêng |
| Đối soát bằng sampling rồi khai báo 100% đúng | Không phát hiện lỗi hiếm/ảnh hưởng quyền | Full keyset khi cần exact, sampling chỉ hỗ trợ |
| Giữ log/PII trong mismatch report không kiểm soát | Rò rỉ dữ liệu trong chính migration | Pseudonymize, RBAC, retention và redaction |

## 23. Bài thực hành tự đánh giá

### Bài A — Document sang wide-column: đúng truy vấn và đúng dữ liệu

**Bối cảnh:** MongoDB chứa 1 triệu đơn hàng, ứng dụng cần danh sách đơn theo tenant/customer/ngày trên Cassandra.

**Yêu cầu:**

1. Định nghĩa Cassandra primary key/clustering order và tie-breaker để truy vấn ngày có phân trang ổn định.
2. Viết mapper canonical, quy tắc ObjectId/businessId, số tiền, timestamp, null và deleted.
3. Backfill theo page có checkpoint sau ACK; thêm một worker CDC/outbox theo partition.
4. Chạy tình huống version 17 rồi nhận lại version 16 và tình huống customerId đổi partition.
5. Reconcile expected/actual trên keyset, version, tiền và danh sách truy vấn theo customer/day.

**Điều kiện đạt:** không missing/duplicate/stale order ở W1; query parity, CL, latency đều đạt SLO đã chọn.

### Bài B — Document sang Redis: cache không đồng nghĩa source of truth

**Bối cảnh:** trạng thái nóng của order được cache ở Redis, nguồn vẫn là MongoDB.

**Yêu cầu:** quy định key có tenant scope và generation, viết logic version guard/tombstone, cache miss fallback, TTL; mô phỏng cache value expire và event cũ replay.

**Điều kiện đạt:** mọi hit trả trạng thái được phép; miss phục vụ đúng; DELETE không resurrect; không yêu cầu số cache key bằng tổng source record.

### Bài C — Document sang graph: đối soát bằng tập quan hệ

**Bối cảnh:** mỗi order có customer và list SKU; Neo4j biểu diễn cạnh PLACED_BY và CONTAINS_PRODUCT.

**Yêu cầu:** quyết định duplicate SKU sinh một hay nhiều cạnh, tạo business-key constraints, viết query idempotent, sinh tuple set expected từ source và so với graph.

**Điều kiện đạt:** số cạnh đúng **và** từng cạnh nối đúng business key/tenant; graph không có quan hệ mồ côi, ACL sai hoặc bản xóa sống lại.

### Bài D — Chuyển kho ghi chính có điểm dừng

**Bối cảnh:** đội muốn bỏ MongoDB và ghi trực tiếp đơn hàng vào Cassandra.

**Yêu cầu:** liệt kê bất biến trước đây dựa trên MongoDB transaction/unique constraints, thiết kế phương án thay thế hoặc nêu lý do dừng dự án; xác định writer epoch, outbox/command log, unknown outcome, rollback và cách đo RPO/RTO.

**Điều kiện đạt:** mọi tiêu chí đường ghi được kiểm chứng bằng test concurrency/fault; không có hai writer cùng quyền; không tuyên bố hoàn thành chỉ vì data copy.

### Bài E — Diễn tập mismatch và quyết định cutover

Tạo source có 50.000 key. Cố tình:

- Bỏ 3 key, thêm 2 key không có ở nguồn, sửa số tiền 1 key.
- Làm một dòng Neo4j nối nhầm customer.
- Giữ Redis deleted record sau khi source đã xóa.
- Chặn một partition CDC không vượt W1.

**Yêu cầu:** chạy reconciler, xuất biên bản missing/unexpected/value mismatch/ACL/deletion, rồi quyết định cutover. Với contract exact, kết quả phải **BLOCKED**; cần sửa và chạy đối soát lại đến khi pass. Ghi rõ vì sao chỉ so total count hoặc chỉ xem processed_total không thể thay quyết định này.

## 24. Checklist hoàn tất migration

- [ ] Phân biệt rõ source-of-truth migration, read model, cache và graph/search projection.
- [ ] Owner miền nghiệp vụ xác nhận bên có thẩm quyền khi source/target khác nhau.
- [ ] Mapping version, business key, schema, kiểu, null/missing, currency, timezone và TTL đã được định nghĩa.
- [ ] Query/API contract, giao dịch, concurrency, unique key và retention được so sánh giữa hai kho.
- [ ] Snapshot W0 và log thay đổi từ W0 có bằng chứng liên tục; không có gap chưa giải thích.
- [ ] Backfill có batch/partition giới hạn, checkpoint bền vững lưu sau sink ACK.
- [ ] Bulk partial failures và unknown outcomes được xử lý idempotent.
- [ ] Mọi target có version guard/tombstone hoặc chính sách đồng bộ thay thế chứng minh được.
- [ ] Xử lý được schema evolution và event version cũ.
- [ ] Expected/actual được chuẩn hóa cùng contract và cùng thời điểm/barrier.
- [ ] Đối soát cả keyset, value, money, version, duplicate, delete, ACL và quan hệ.
- [ ] Query parity gồm filter, sort, pagination, tie-breaker, giới hạn và hiệu năng.
- [ ] Cassandra partition/clustering/LWT/timestamp được kiểm chứng theo access pattern thật.
- [ ] Redis cache semantics/TTL/miss fallback và memory được kiểm chứng.
- [ ] Neo4j relationship tuple, tenant constraint, cardinality và xóa được kiểm chứng.
- [ ] Sự kiện trong DLQ hoặc thiếu log đã được giải quyết theo độ quan trọng nghiệp vụ.
- [ ] Shadow/canary dùng read-only traffic có quota; error rate và p99 đạt SLO.
- [ ] Nếu chuyển writer, có fencing/epoch và test rằng không tồn tại split-brain.
- [ ] Rollback/forward fix không làm mất write mới, không tái hiện dữ liệu bị xóa.
- [ ] Báo cáo nghiệm thu có migrationId, scope, W0/W1, generation, mapping version và số liệu đo thật.
- [ ] Backup, change log, audit và dữ liệu cũ được giữ/dọn theo lịch retention có kiểm soát.

## 25. Kết luận và tài liệu tham khảo

Khi chuyển từ document sang key-value, wide-column hoặc graph, dữ liệu thường phải thay **cách biểu diễn, khóa và bảo đảm đọc/ghi**. Mỗi target phải được định nghĩa bằng một phép chiếu hoặc hợp đồng nguồn mới có thể kiểm chứng. Quy trình có thể áp dụng nhất quán là **xác định nguồn có thẩm quyền → định nghĩa mapping và oracle → chốt snapshot/log → backfill → replay → đối soát → shadow/canary → cutover → theo dõi và rollback an toàn**.

Điều kiện cốt lõi để kết luận migration thành công là **một tập bất biến được chứng minh bằng phép kiểm tra phù hợp với đúng thời điểm dữ liệu**, không phải trạng thái hoàn tất của một script. Một chỉ số 100% records copied không chứng minh tiền, quyền, trạng thái xóa, quan hệ hoặc transaction vẫn đúng. Ngược lại, một sự khác biệt có chủ đích (như cache miss hoặc approximate vector ranking) có thể hợp lệ nếu scope và ngưỡng được ghi rõ từ đầu.

Tài liệu chính thức nên đối chiếu theo phiên bản engine/driver đang triển khai:

- MongoDB Manual — Data Model, Transactions, Change Streams, Indexes: https://www.mongodb.com/docs/manual/
- Redis Documentation — Keys, Expiration, Lua Scripting, Streams, Cluster: https://redis.io/docs/latest/
- Apache Cassandra Documentation — Data Modeling, Consistency, CQL, LWT, Tombstones: https://cassandra.apache.org/doc/
- Neo4j Cypher Manual và Java Driver Manual — Constraints, MERGE, Transactions, Routing: https://neo4j.com/docs/
- Testcontainers for Java — Môi trường integration test với database thật: https://java.testcontainers.org/
