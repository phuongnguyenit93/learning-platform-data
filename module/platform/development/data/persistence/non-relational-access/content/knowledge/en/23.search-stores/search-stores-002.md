# Phân biệt chỉ mục dẫn xuất với nguồn dữ liệu gốc

## 1. Một đơn hàng đã tồn tại nhưng tìm kiếm không thấy: lỗi ở đâu?

Giả sử ứng dụng Java xử lý đơn hàng `O-1024` của tenant `T-01`. `Order Service` đã lưu trạng thái `PAID` vào MongoDB và trả phản hồi thành công. Ngay sau đó, người dùng gõ tên sản phẩm trên màn hình tìm kiếm nhưng không thấy đơn. Vài giây sau kết quả mới xuất hiện.

Có ít nhất ba trạng thái khác nhau:

1. **Nguồn dữ liệu gốc (source of truth):** MongoDB đã commit đơn hàng và đang giữ trạng thái nghiệp vụ có thẩm quyền.
2. **Chỉ mục tìm kiếm (derived index):** Elasticsearch hoặc OpenSearch có thể vẫn giữ tài liệu cũ, chưa nhận event hoặc chưa refresh bản ghi mới để phục vụ search.
3. **Giao diện người dùng:** kết quả tìm kiếm là một **read model tối ưu cho truy vấn văn bản**, không nhất thiết biểu diễn chính xác nguồn tại cùng thời điểm.

Nếu một developer thấy đơn bị thiếu trong search rồi **tạo lại Order từ thông tin trong Elasticsearch**, thiết kế đã đảo ngược trách nhiệm dữ liệu. Nếu developer lại bắt mọi lệnh lưu MongoDB phải đợi Elasticsearch refresh trước khi trả success, họ có thể làm chậm command path mà vẫn chưa tạo được giao dịch ACID xuyên hai kho.

**Thông điệp trung tâm:** *chỉ mục dẫn xuất là một bản chiếu được tạo từ dữ liệu có thẩm quyền; được phép tái tạo và có thể tạm thời chậm hơn nguồn. Nó không tự động trở thành nguồn dữ liệu gốc chỉ vì hỗ trợ tìm kiếm nhanh.*

Bài thuộc chương **Kho tìm kiếm** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, nơi học Java truy cập các mô hình NoSQL gồm MongoDB (document), Redis (key–value), Cassandra (wide-column) và Neo4j (graph), đồng thời đánh giá chỉ mục, nhất quán, giao dịch, mở rộng, xử lý lỗi và cách chọn driver. Elasticsearch/OpenSearch được dùng như ví dụ cho kho tìm kiếm chuyên dụng để làm rõ sự khác biệt giữa chỉ mục dẫn xuất và nguồn dữ liệu gốc, **không phải như thành phần bắt buộc của mọi ứng dụng**.

**Sau bài học, bạn có thể:**

- Xác định đâu là **nguồn có thẩm quyền**, đâu là **chỉ mục dẫn xuất** và đâu là cache/materialized view.
- Diễn giải vòng đời **command → source commit → outbox/CDC → indexer → refresh → search**.
- Thiết kế search document theo nhu cầu tìm kiếm nhưng vẫn giữ định danh và phiên bản từ nguồn.
- Hiểu **near real-time search**, refresh lag, projection lag, reindex và độ mới của kết quả.
- Làm cho việc ghi lại event, update đến sai thứ tự và xóa dữ liệu **idempotent**, có đối soát.
- Thiết kế Java search adapter/indexer, xử lý bulk failures, pagination, tenant authorization và giám sát.
- Dựng lại chỉ mục từ nguồn khi mapping/analyzer thay đổi hoặc index bị hỏng mà không mất tính đúng nghiệp vụ.

## 2. Phân biệt bốn loại nơi lưu dữ liệu

| Vai trò | Tính chất | Ví dụ trong hệ thống | Có được xem là dữ liệu gốc? |
|---|---|---|---|
| **Nguồn có thẩm quyền** | Quyết định trạng thái hợp lệ, invariant và transaction nghiệp vụ | MongoDB `orders` của Order Service | **Có**, nếu kiến trúc chỉ định nó là owner |
| **Chỉ mục dẫn xuất** | Tối ưu full-text, relevance, facet/filter, search pagination | Elasticsearch/OpenSearch `orders-search` | **Không**, khi dữ liệu được projection từ Order |
| **Cache** | Giảm độ trễ truy cập, có eviction/TTL/miss | Redis `order:{id}` | **Không**, nếu cache-aside/read-through |
| **Read model khác** | Tối ưu một dạng truy vấn cụ thể | Cassandra timeline, Neo4j quan hệ khách–sản phẩm | **Không**, khi chúng được tạo từ event của Order |

Không có quy tắc tuyệt đối “MongoDB luôn là nguồn còn search luôn là bản sao”. Với một hệ log/search chuyên dụng, search store có thể là nơi lưu dữ liệu gốc **nếu ứng dụng chủ động thiết kế nó như vậy**, có retention, backup, ghi/khôi phục và consistency contract tương ứng. Nhưng khi **một owner service đã lưu Order ở MongoDB**, không được tùy tiện chuyển quyền quyết định đơn hàng sang search index.

### 2.1. Dấu hiệu nhận diện source of truth

Hãy hỏi:

1. Ai được quyền **tạo/sửa/xóa** Order và phê duyệt business transition?
2. Hệ thống sẽ **khôi phục trạng thái nghiệp vụ** từ đâu nếu mất một kho?
3. Ai thực thi invariant “không thanh toán hai lần”, “version chỉ tiến” và authorization?
4. Khi dữ liệu ở hai kho khác nhau, **kho nào thắng** trong đối soát?
5. Tính đúng của API `GET /orders/{id}` và command `POST /orders` dựa vào kho nào?

Nếu câu trả lời là Order Service/MongoDB, Elasticsearch/OpenSearch là **index dẫn xuất**, dù tài liệu search có đầy đủ tên, giá và trạng thái.

## 3. Search index lưu cái gì mà database gốc không lưu theo cùng cách?

Một search document có thể lấy thông tin từ nhiều nguồn và **denormalize** để phục vụ query:

~~~json
{
  "tenantId": "T-01",
  "orderId": "O-1024",
  "customerId": "C-71",
  "customerDisplayName": "An",
  "status": "PAID",
  "productNames": ["Java Fundamentals", "Cloud Architecture"],
  "searchText": "Java Fundamentals Cloud Architecture",
  "createdAt": "2026-11-29T09:00:00Z",
  "totalAmount": 1250000,
  "currency": "VND",
  "sourceVersion": 8,
  "schemaVersion": 3,
  "indexedAt": "2026-11-29T09:00:03Z"
}
~~~

Document này có thể chứa `customerDisplayName` và `searchText` **là dữ liệu tổng hợp hoặc chuẩn hóa**. Nó phục vụ:

- Tìm kiếm từ khóa trên `productNames` và `searchText`.
- Lọc theo `tenantId`, `status` hoặc thời gian.
- Sắp xếp theo `createdAt` và kết hợp relevance score.
- Tổng hợp số lượng theo status/category khi dữ liệu và quyền cho phép.

Trong khi đó MongoDB Order có thể lưu line items, payment references, định danh nghiệp vụ và trạng thái chuẩn hóa riêng. **Không cần sao chép nguyên toàn bộ bản ghi nguồn** sang search; giảm tài liệu nhạy cảm, tránh duplicate bí mật và giảm chi phí index.

### 3.1. Mapping search không đồng nghĩa schema nguồn

| Trường | Mục đích search | Kiểu mapping gợi ý |
|---|---|---|
| `tenantId`, `orderId` | Filter chính xác, identity | `keyword` |
| `status`, `currency` | Filter/aggregation | `keyword` |
| `productNames` | Full-text | `text`, analyzer phù hợp ngôn ngữ |
| `customerDisplayName` | Full-text và hiển thị khi được phép | `text` hoặc multi-field |
| `createdAt` | Range/sort | `date` |
| `totalAmount` | Filter/range/sort | `long` khi lưu đơn vị nguyên nhỏ nhất hoặc `scaled_float` có quy tắc |
| `sourceVersion` | Đối soát/ordering | `long` |
| `schemaVersion` | Quản lý phiên bản projection | `integer` |

`text` thường dùng analyzer/tokenization và relevance scoring; `keyword` phục vụ **exact match/filter/aggregation/sort**. Việc chọn analyzer, synonym, normalizer, nested/object, multi-field ảnh hưởng kết quả tìm kiếm nhưng **không đổi business truth**.

Nếu mục tiêu là tìm tiếng Việt có dấu/không dấu, cần kiểm nghiệm analyzer/normalization bằng dữ liệu thật. Không hứa một analyzer sẽ xử lý mọi cách gõ/tiếng lóng/tên riêng đúng nếu chưa đo.

## 4. Sơ đồ dữ liệu: một owner, nhiều bản chiếu

~~~mermaid
flowchart LR
    API["Java Order API"] --> O[("MongoDB orders / authoritative")]
    O --> X[("Transactional outbox")]
    X --> Relay["CDC/Outbox relay"]
    Relay --> Q["Event broker"]
    Q --> IDX["Search indexer"]
    IDX --> S[("Elasticsearch / OpenSearch")]
    Q --> C[("Redis cache")]
    Q --> T[("Cassandra timeline")]
    Q --> G[("Neo4j graph")]
    SearchAPI["Search API"] --> S
    DetailAPI["Order Detail API"] --> O
~~~

Mối quan hệ:

- **Command path:** thao tác nghiệp vụ được xác thực, ghi và commit ở **source owner**.
- **Projection path:** event đã commit dẫn tới cập nhật các read models **bất đồng bộ**.
- **Search path:** UI gửi query tới index và nhận `hits`, có thể chứa dữ liệu chậm hơn nguồn.
- **Detail path:** với trường hợp cần chính xác/đủ quyền, lấy chi tiết từ service có thẩm quyền bằng IDs trả từ index.

Trong một hệ thống khác, owner có thể dùng PostgreSQL/Cassandra/DynamoDB. Nguyên tắc **nguồn duy nhất được chỉ định và chỉ mục có thể dựng lại** vẫn áp dụng, dù adapter/CDC công nghệ khác nhau.

## 5. Hợp đồng dữ liệu giữa source và indexer

Một event đáng tin cần có **identity, thứ tự phiên bản, loại thay đổi và dữ liệu đủ để tái dựng projection**:

~~~json
{
  "eventId": "evt-2026-00042",
  "aggregateType": "Order",
  "tenantId": "T-01",
  "aggregateId": "O-1024",
  "aggregateVersion": 8,
  "eventType": "OrderPaid",
  "occurredAt": "2026-11-29T09:00:01Z",
  "schemaVersion": 2,
  "payload": {
    "status": "PAID",
    "customerId": "C-71"
  }
}
~~~

**Định nghĩa rõ:**

- `eventId`: ID bền của sự kiện, giữ nguyên qua retry/redelivery.
- `aggregateId` + `tenantId`: ID ổn định của đối tượng nghiệp vụ; được dùng để tính search document ID.
- `aggregateVersion`: version tăng theo **một aggregate** tại source, giúp bỏ event cũ.
- `eventType`: upsert/update/delete hoặc một domain fact có ý nghĩa.
- `schemaVersion`: phiên bản cấu trúc event; **khác** version của Order và version của search mapping.
- `occurredAt`: thời gian nguồn, không thay cho thứ tự transaction chắc chắn nếu clock có thể lệch.

### 5.1. Document ID phải ổn định và không trùng tenant

Ví dụ `_id = "T-01::O-1024"`. Tất cả các sự kiện của cùng Order **phải tác động cùng _id** để replay không tạo nhiều documents. Nếu tenantId/orderId có thể chứa dấu phân cách, cần encoding rõ hoặc một hàm hash canonical có kiểm soát va chạm; **không ghép chuỗi mơ hồ**.

~~~java
record OrderKey(String tenantId, String orderId) {
    String searchDocumentId() {
        return tenantId.length() + ":" + tenantId
            + "|" + orderId.length() + ":" + orderId;
    }
}
~~~

`OrderKey` chỉ là value object demo. Trong production, nên dùng cùng thư viện encoding/contract giữa projector, rebuild và delete paths. Không dùng MongoDB `ObjectId` riêng lẻ khi ứng dụng multi-tenant có identity trùng theo phạm vi khác.

### 5.2. Một event không luôn đủ để tạo tài liệu tìm kiếm

Event `OrderPaid` có thể chỉ mang status và version; search document còn cần tên sản phẩm/khách. Có hai hướng:

1. **Event carries projection snapshot:** outbox lưu dữ liệu đủ cho search, đã xử lý PII và schema compatibility.
2. **Indexer loads canonical snapshot:** từ service/source owner bằng `(tenantId,orderId)`, sau đó dựng document bằng một snapshot có version.

Nếu chọn cách 2, event có thể đến v7 nhưng việc đọc snapshot thấy v8. Projector phải ghi **version của snapshot thực sự đã index**, không tự đặt `sourceVersion=7` dựa trên envelope rồi index nội dung v8. Nếu source read có nhiều câu lệnh không cùng snapshot, cần thiết kế consistency của việc dựng view để không trộn dữ liệu các version.

## 6. Tại sao dual-write từ command handler rất mong manh?

**Phản ví dụ:**

~~~java
// PSEUDOCODE: không dùng như một transaction xuyên kho.
orderMongoRepository.save(order);
searchIndexClient.index(toSearchDocument(order));
return Success.INSTANCE;
~~~

Có ít nhất bốn failure windows:

| Tình huống | MongoDB | Search | Hậu quả |
|---|---|---|---|
| Mongo commit, JVM crash trước index | Đã ghi | Chưa ghi | Index thiếu/đọc cũ |
| Search ghi thành công, response mất | Đã ghi | Outcome chưa rõ | Retry có thể ghi lặp/sai version |
| Mongo rollback sau khi search đã ghi trong workflow sai | Chưa commit | Có document | Search chứa “ghost item” |
| Search outage kéo dài | Mongo hoạt động | Không cập nhật | Command bị phụ thuộc khả dụng search |

Một `try/catch` hoặc nhiều lần retry trong HTTP handler **không tạo atomic commit giữa MongoDB và Elasticsearch**. Ngay cả khi ứng dụng trả error, MongoDB có thể đã commit; client retry có thể nhân side effect nếu không có command idempotency.

### 6.1. Transactional outbox: tách commit nguồn và indexing

~~~mermaid
sequenceDiagram
    participant U as User / HTTP
    participant O as Order Service
    participant M as MongoDB
    participant R as Outbox relay
    participant B as Broker
    participant I as Indexer
    participant S as Search store
    U->>O: Pay order O-1024
    O->>M: Transaction: update order + insert outbox event
    M-->>O: Commit successful
    O-->>U: Command accepted/committed at source
    R->>M: Read committed outbox/CDC
    R->>B: Publish event (at-least-once)
    B->>I: Deliver event
    I->>S: Index projection with stable _id/version
    S-->>I: Response
    I->>B: ACK only after effect verified
~~~

Trong MongoDB, outbox và cập nhật Order cần nằm trong **cùng transaction có hỗ trợ của deployment**, hoặc dùng một pattern atomic tương ứng (ví dụ embedded outbox nếu nghiệp vụ/collection model cho phép). Không chỉ “ghi order rồi ghi outbox trong hai lệnh rời” và gọi đó là transactional outbox.

Broker/CDC/consumer có thể giao event **nhiều lần**. Thiết kế at-least-once + idempotent indexer thực tế hơn giả định “mỗi event đúng một lần trên toàn hệ thống”.

### 6.2. Khi nào đồng bộ trực tiếp có thể chấp nhận?

Một tác vụ quản trị nhỏ, offline import hoặc test integration có thể gọi source rồi index đồng bộ nếu đã có reconciliation/retry và contract cho phép. Nhưng với **command nghiệp vụ quan trọng**, không dùng sync dual-write như giải pháp duy nhất bảo vệ tính đúng. Nếu bắt buộc search thấy thay đổi trước phản hồi, phải ghi rõ **SLO/đường chờ và fallback**, không giả làm distributed transaction.

## 7. Near real-time search khác với source commit

Elasticsearch/OpenSearch dựa trên Lucene, ghi document và cập nhật khả năng tìm kiếm theo cơ chế **refresh**. Một indexing request thành công không nhất thiết có nghĩa document đã **searchable ngay** bởi `_search`.

~~~text
T0: MongoDB commits Order v8
T1: Outbox event v8 becomes available
T2: Indexer writes search document v8
T3: Search engine ACKs index operation
T4: Refresh makes v8 visible to search
T5: User search sees v8
~~~

Khoảng thời gian T0→T5 là **độ trễ end-to-end của projection/search visibility**, khác với thời gian T2→T3 của một request index. Thời gian thực còn phụ thuộc broker backlog, retries, mapping refresh policy, hot shards và cluster health.

### 7.1. Refresh parameter không sửa vấn đề outbox lag

Ở Elasticsearch, các API Index/Update/Delete/Bulk có `refresh` policy:

- Mặc định: không ép refresh ngay; document sẽ searchable sau refresh thích hợp.
- `refresh=wait_for`: đợi refresh làm thay đổi của request được nhìn thấy, **không tự ép refresh ngay**.
- `refresh=true`: yêu cầu refresh tức thì trên shard liên quan, có thể tốn tài nguyên nếu áp dụng tràn lan.

**Nhưng:** nếu MongoDB đã commit mà indexer chưa nhận event, `refresh=wait_for` trong một lệnh chưa được gửi **không có gì để đợi**. Cần phân biệt **projection lag** và **refresh lag**. Không dùng refresh force cho mọi document như một “giải pháp nhất quán toàn hệ”.

### 7.2. GET by ID và SEARCH khác semantics

Một số search engines có API GET document theo ID với đặc tính real-time khác `_search`; vì vậy có thể xảy ra “GET _doc thấy nhưng `_search` chưa tìm ra” cho tới refresh. Không coi hai API là chứng minh cùng một độ mới. Trong kiến trúc source-owned, cả hai vẫn không thay thế **Order Service** cho quyết định nghiệp vụ.

## 8. Event đến sai thứ tự: index phải biết bản nào mới hơn

Broker và các consumer song song có thể đưa sự kiện `OrderPaid v8` tới indexer **trước** `OrderCreated v7`. Nếu indexer đơn giản ghi đè toàn document theo thứ tự nhận, `v7` có thể xóa mất trạng thái `PAID` của `v8`.

~~~text
Source Order O-1024:
   v7 = PAYMENT_PENDING
   v8 = PAID

Indexer observes:
   t1: v8 -> search.status=PAID
   t2: v7 -> search.status=PAYMENT_PENDING   ❌
~~~

**Quy tắc:** mọi lần xây projection phải có cách chứng minh **version đang áp dụng không cũ hơn version đã lưu**. Các lựa chọn:

1. **Per-aggregate serial processing:** broker partition theo `(tenantId,orderId)`, consumer áp dụng theo thứ tự và vẫn có idempotency/repair khi restart.
2. **External versioning của search store:** yêu cầu chỉ index phiên bản nguồn cao hơn (cần hiểu semantics engine và delete).
3. **Guard bằng một revision ledger/receipt có thẩm quyền:** giữ highest applied version trong state store, bảo vệ theo CAS/transaction phù hợp.
4. **Read latest snapshot at owner:** event chỉ kích hoạt việc đọc snapshot có version mới nhất rồi xây lại document, có giới hạn tải và consistency hợp lệ.

Không dùng `indexedAt` hoặc đồng hồ Java làm “sourceVersion” vì hai indexers có thể chạy ở máy khác nhau, network delay và retry làm đảo thời gian nhận so với thứ tự business.

### 8.1. External versioning của Elasticsearch/OpenSearch

Khi index một document, một số phiên bản API của Elasticsearch/OpenSearch hỗ trợ `version_type=external`. Engine chỉ chấp nhận tài liệu có **version được cung cấp lớn hơn version đang lưu**; version cũ hoặc bằng sẽ trả **version conflict**.

~~~http
PUT /orders-search-v3/_doc/T-01%3A%3AO-1024?version=8&version_type=external
Content-Type: application/json

{
  "tenantId": "T-01",
  "orderId": "O-1024",
  "status": "PAID",
  "sourceVersion": 8
}
~~~

Ví dụ là **REST minh họa**, với document ID percent-encoded tương ứng `T-01::O-1024`. Trước khi dùng trong SDK/cluster cụ thể, kiểm tra phiên bản server/Java client và endpoint/API tương thích.

Nếu sau đó sự kiện v7 đến:

~~~http
PUT /orders-search-v3/_doc/T-01%3A%3AO-1024?version=7&version_type=external
Content-Type: application/json

{"tenantId":"T-01","orderId":"O-1024","status":"PAYMENT_PENDING","sourceVersion":7}
~~~

Engine có thể trả conflict do `7 < 8`. **Đây có thể là kết quả đúng** (stale event), không phải lỗi cần retry vô hạn.

### 8.2. Vì sao không tùy tiện dùng external_gte?

`version_type=external_gte` có thể cho phép ghi khi incoming version **bằng hoặc lớn hơn** version hiện có. Điều này chỉ an toàn nếu **cùng version bảo đảm cùng nội dung được chuẩn hóa**. Nếu hai workers tạo hai payload khác nhau cho cùng v8 và dùng `external_gte`, một bản có thể ghi đè bản kia dù không phải bản chính xác. Tài liệu Elastic cũng cảnh báo sử dụng `external_gte` không đúng có thể gây mất dữ liệu.

Với `external` strict, replay đúng version có thể trả conflict; adapter cần phân biệt:

- Incoming version nhỏ hơn đã áp dụng → **STALE_EVENT**.
- Incoming version bằng và payload trùng sau một lần commit bị mất ACK → **ALREADY_APPLIED** sau khi xác minh.
- Incoming version bằng nhưng checksum/payload khác → **DATA_CONFLICT** và đối soát.

**Không kết luận mọi HTTP 409 là lỗi hạ tầng.**

### 8.3. Một version phải tương ứng một snapshot nhất quán

Nếu Order v8 có status mới nhưng tên khách được lấy từ dịch vụ profile ở revision khác, cần định nghĩa snapshot search biểu diễn thời điểm nào. Có thể dùng nguồn sự kiện chứa dữ liệu đủ; hoặc dùng các revision/cập nhật riêng cho từng projection component. Không gọi một tài liệu có dữ liệu trộn tùy ý là “snapshot v8” chỉ vì đặt số v8 lên `sourceVersion`.

## 9. Xóa ở nguồn, xóa ở index và nguy cơ “hồi sinh” tài liệu

Khi Order bị xóa hoặc không còn đủ điều kiện tìm kiếm, index phải bỏ tài liệu tương ứng. Nhưng thứ tự event có thể đảo:

~~~text
Source:  v8 = PAID → v9 = DELETED
Indexer: process v9 DELETE
         process delayed v8 UPSERT
Result nếu không có guard: O-1024 xuất hiện trở lại! ❌
~~~

### 9.1. Đừng phụ thuộc một lệnh DELETE đơn giản để chống replay mãi mãi

Search engine có thể giữ **delete tombstone/version metadata** trong một khoảng thời gian để xử lý version conflict. Thời hạn/lifecycle của metadata này không phải một bảng “không bao giờ cho resurrect” do ứng dụng quản lý. Nếu event cũ đến rất lâu sau khi tombstone bị loại bỏ, một lệnh index có thể **tạo lại document** nếu không có nguồn xác minh.

Do đó, các hệ thống có yêu cầu chống hồi sinh mạnh cần một trong:

- **Deletion ledger/receipt** bền với `(tenantId,id,deleteVersion)` ngoài search, có độ giữ phù hợp.
- Projector luôn truy vấn source snapshot/tombstone trước khi index nếu event đến ngoài cửa sổ bảo vệ.
- Chỉ chấp nhận event từ một stream có cursor/progress được bảo vệ và có cơ chế rebuild/repair.
- Thiết kế soft-delete flag tối thiểu **khi chính sách bảo mật/retention cho phép**, kết hợp filter và cleanup; không để PII “đã xóa” mãi trong index.

### 9.2. Xóa vì quyền riêng tư cần đầy đủ hơn “ẩn khỏi kết quả”

Nếu có yêu cầu xóa dữ liệu cá nhân:

1. Source owner quyết định deletion và phát event/receipt bền.
2. Indexer xóa hoặc biến đổi document theo yêu cầu.
3. Tài liệu phải biến mất khỏi các **aliases/index generations** đang được truy vấn, không chỉ index hiện tại.
4. Kiểm tra bản sao, snapshots/backups, log, cache, read replicas, DLQ và kế hoạch retention theo chính sách.
5. Rebuild trong tương lai phải **tôn trọng deletion ledger/source tombstone**, không đưa dữ liệu cũ bị xóa quay trở lại.
6. Quan sát thời gian xử lý deletion và escalation khi vượt SLA.

Không xem indexer phản hồi `DELETE acknowledged` là bằng chứng mọi bản sao và snapshot đã được dọn theo mọi nghĩa; phạm vi xóa thực tế phụ thuộc engine, cluster và chính sách bảo quản dữ liệu.

### 9.3. Delete và search visibility

Một DELETE request thành công không có nghĩa search result sẽ lập tức không hiển thị trước refresh phù hợp. Trong API có yêu cầu loại nội dung ngay vì quyền truy cập, **không chỉ dựa vào độ mới của index**: application có thể kiểm tra authorization/source trạng thái tại lúc lấy chi tiết hoặc dùng denylist/epoch policy khẩn cấp. Khi revoke quyền, tìm kiếm không được phép phơi dữ liệu cũ trong khoảng lag.

## 10. Bulk indexing: một HTTP request không có nghĩa mọi item thành công

Bulk API giúp giảm overhead network/transport khi project nhiều events. Nhưng một **bulk response có thể thành công ở mức HTTP** trong khi **một số operations bên trong thất bại** do version conflict, invalid mapping, throttling, shard unavailable hoặc payload quá lớn.

~~~http
POST /_bulk
Content-Type: application/x-ndjson

{"index":{"_index":"orders-search-v3","_id":"T-01::O-1024"}}
{"tenantId":"T-01","orderId":"O-1024","status":"PAID","sourceVersion":8}
{"index":{"_index":"orders-search-v3","_id":"T-01::O-1025"}}
{"tenantId":"T-01","orderId":"O-1025","status":"PENDING","sourceVersion":3}
~~~

NDJSON có **một dòng action + một dòng document** cho operation index, và mỗi dòng kết thúc bằng newline. Ví dụ dùng payload tối giản; production cần version/concurrency policy riêng, không đơn thuần `index` vô điều kiện như đoạn minh họa.

### 10.1. State machine của mỗi item

| Kết quả item | Diễn giải | Hành động |
|---|---|---|
| Success | Document/operation được chấp nhận | Ghi progress/ACK theo contract |
| Version conflict | Có thể là event cũ/trùng/xung đột | Kiểm tra sourceVersion, checksum, loại event |
| Mapping/validation error | Schema không tương thích | Quarantine/DLQ + sửa transform/migration |
| 429 hoặc lỗi tạm thời | Cluster quá tải | Bounded retry, backoff/jitter, admission |
| Timeout/connection lost | Outcome chưa xác định | Đối soát theo _id/version, retry idempotent có hạn |
| Authorization/index missing | Cấu hình/triển khai | Dừng/alert, không loop retry vô hạn |

**Không ACK cả batch chỉ vì HTTP status 200.** Đọc cờ errors và từng item response, ghi nhận successes, retry **chỉ những records cần retry**; khi gặp lỗi vĩnh viễn, đưa vào workflow sửa/không phát lại vô hạn. Retry nguyên batch thiếu version guard có thể ghi đè records mới hơn.

### 10.2. Sizing và backpressure

Một indexer có thể giới hạn:

- Số documents/bytes trong mỗi batch.
- Số bulk requests **in-flight** trên mỗi instance.
- Thời gian giữ event trước khi flush và queue capacity.
- Số attempts và tổng retry deadline.
- Tốc độ nạp vào cluster so với indexing throughput ổn định.

Lệnh `BulkRequest` lớn không tự tốt hơn một batch vừa phải: có thể tăng heap, timeout, reject từ thread pools hoặc hotspot. Chọn ngưỡng bằng benchmark với mapping, analyzer, payload và shard distribution thật.

## 11. Query ở search store có những bảo đảm gì?

Search engine tối ưu **truy vấn thông tin**, không thực thi toàn bộ invariant nghiệp vụ của Order.

### 11.1. Relevance score không phải thứ tự thời gian hoặc business priority

Một query full-text có thể trả `_score` theo matching/analyzer, sau đó thêm sort `createdAt` hay secondary tie-break. Nếu UI cần thứ tự “mới nhất trước”, phải **định nghĩa rõ sort**, không mặc định `match` trả theo thời gian. Khi nhiều documents cùng timestamp, dùng một **tie-break ổn định** tương thích index để pagination không lặp/bỏ sót.

### 11.2. Filter và ranking mang nghĩa khác nhau

Ví dụ DSL:

~~~json
{
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        {"term": {"tenantId": "T-01"}},
        {"terms": {"status": ["PAID", "SHIPPED"]}}
      ],
      "must": [
        {"match": {"productNames": "java"}}
      ]
    }
  },
  "sort": [
    {"createdAt": "desc"},
    {"orderId": "asc"}
  ]
}
~~~

**Giải thích:** `term`/`terms` thường phù hợp với các fields kiểu `keyword`, còn `match` tìm theo analyzer của field `text`. Mẫu truy vấn này là ví dụ có filter tenant và status; nếu orderId không unique trên toàn index, tie-break cần bổ sung tenant/canonical ID. Mapping phải hỗ trợ sorting trên field không analyzed phù hợp.

### 11.3. Không dùng kết quả search để quyết định quyền/độ tồn tại tuyệt đối

Nếu một tài liệu chưa được index do lag, `hits.total=0` chỉ có nghĩa **không có document phù hợp trong trạng thái search hiện được quan sát**, không chứng minh Order không tồn tại ở nguồn. Nếu một document cũ còn trong index sau revoke quyền, không có nghĩa user vẫn được xem chi tiết.

Đối với thao tác thanh toán, xác nhận giao hàng, hoàn tiền hoặc truy xuất PII, **gọi owner service/authorization**. Có thể dùng search để tìm IDs, nhưng command phải xác minh lại trạng thái mới nhất và invariant ở nguồn.

## 12. Hợp đồng API tìm kiếm: phân biệt “không thấy” và “chưa được index”

Một API search có thể có các mức độ hứa:

| Contract | Kỳ vọng | Cách triển khai |
|---|---|---|
| **Eventual search** | Kết quả có thể trễ nguồn, search hoạt động khi index sẵn sàng | Query search index, hiển thị freshness nếu cần |
| **Search-after-accepted-index** | Khi indexer đã xác nhận và refresh phù hợp, query thấy thay đổi | Ack pipeline/refresh policy, không thay source commit |
| **Read-your-order-write** | User vừa sửa Order phải thấy trạng thái ngay ở màn hình chi tiết | Đọc lại Order owner trực tiếp; search có thể trễ |
| **Wait-for-projection-version** | Chờ một document cụ thể đạt `sourceVersion≥v` | Projector progress/GET by ID có kiểm chứng, bounded deadline |
| **Strong business read** | Quyết định theo trạng thái mới nhất hợp lệ | Đọc source owner/transaction contract, không dựa duy nhất search |

### 12.1. Một response có thể mang thông tin độ mới

~~~json
{
  "query": "java",
  "results": [
    {"orderId":"O-1024","status":"PAID","sourceVersion":8}
  ],
  "searchAsOf": "2026-11-29T09:00:03Z",
  "projectionLagHintSeconds": 2,
  "consistency": "EVENTUAL"
}
~~~

Các fields `searchAsOf`/`projectionLagHintSeconds` là **thiết kế API minh họa**, không được Elasticsearch tự cung cấp như một business watermark hoàn hảo. Muốn công bố chúng phải đo **có nguồn gốc**. Một `indexedAt` nằm trong một document chỉ nói mốc của **document đó**, không chứng minh toàn bộ index đã bắt kịp đến thời điểm ấy.

### 12.2. Khi index outage, API nên làm gì?

- Một tính năng search tùy chọn có thể trả **503/search unavailable** mà không làm các command ghi Order dừng.
- Không fallback thành **Scan toàn MongoDB** cho mọi người dùng chỉ để tránh 503: dễ đánh sập source vào lúc index yếu.
- Với một số query cần exact ID, có thể fallback **GetById ở Order owner** và ghi rõ không phải full-text search.
- Không trả một danh sách “rỗng” như thể không có kết quả nếu thực tế search backend timeout.

Sự tách biệt này là lợi ích lớn của kiến trúc **source + projection**, nhưng chỉ hiệu quả khi API/SDK thực sự không gắn availability của source vào search store.

## 13. Java adapter: giấu search engine khỏi business domain

Không để `ElasticsearchClient`, `SearchResponse` hay Lucene query DSL rò vào domain. Một kiến trúc ports/adapters:

~~~mermaid
flowchart TD
    HTTP["SearchController"] --> PORT["OrderSearchPort"]
    PORT --> ADAPTER["ElasticsearchOrderSearchAdapter"]
    ADAPTER --> ES[("Elasticsearch / OpenSearch")]
    COMMAND["OrderCommandService"] --> OWNER["OrderRepository / MongoDB"]
    OWNER --> OUTBOX["Outbox events"]
    OUTBOX --> INDEXER["OrderIndexProjector"]
    INDEXER --> ES
~~~

Ví dụ port:

~~~java
import java.util.List;

record SearchOrdersQuery(
    String tenantId,
    String text,
    int limit,
    String cursor
) {}

record OrderSearchHit(
    String orderId,
    String status,
    String productLabel,
    long sourceVersion
) {}

record SearchOrdersPage(
    List<OrderSearchHit> hits,
    String nextCursor,
    boolean eventual
) {}

interface OrderSearchPort {
    SearchOrdersPage search(SearchOrdersQuery query);
}
~~~

**Lưu ý:** `cursor` là một opaque handle do API phát hành; không được tin nội dung raw do client gửi. Port không hứa “mọi Order được tạo đều đã có ngay trong index”. Một lớp `OrderCommandPort` độc lập vẫn xử lý thanh toán/cập nhật ở source owner và không phụ thuộc search adapter.

### 13.1. Search document DTO khác domain Order

~~~java
import java.time.Instant;
import java.util.List;

record OrderSearchDocument(
    String documentId,
    String tenantId,
    String orderId,
    String customerId,
    String status,
    List<String> productNames,
    Instant createdAt,
    long sourceVersion,
    int schemaVersion
) {}
~~~

Không dùng một `Order` domain entity có payment tokens, address bí mật hoặc metadata nội bộ làm JSON search document chỉ vì object mapper serialize được. Hãy **chỉ định whitelist** các fields có nhu cầu search. Những fields cần bảo mật phải có policy phân loại, encryption/redaction và authorization rõ.

## 14. Java Elasticsearch API Client: index từ projection đã chuẩn hóa

Elasticsearch cung cấp **Java API Client** chính thức với các lớp trong namespace `co.elastic.clients.elasticsearch`, request/response có kiểu và builder DSL. Nhánh client cần **phù hợp với major/minor Elasticsearch server** đang chạy. OpenSearch có **OpenSearch Java Client** riêng trong namespace khác; **không dùng lẫn** vì API/truyền tải/phương thức xác thực và version compatibility có thể khác.

### 14.1. Ghi document với ID và sourceVersion ổn định

~~~java
import java.io.IOException;
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.VersionType;

final class ElasticsearchOrderProjector {
    private final ElasticsearchClient client;
    private final String writeAlias;

    ElasticsearchOrderProjector(
        ElasticsearchClient client, String writeAlias
    ) {
        this.client = client;
        this.writeAlias = writeAlias;
    }

    void indexSnapshot(OrderSearchDocument document)
        throws IOException {

        if (document.sourceVersion() < 0) {
            throw new IllegalArgumentException("Invalid source version");
        }

        client.index(i -> i
            .index(writeAlias)
            .id(document.documentId())
            .version(document.sourceVersion())
            .versionType(VersionType.External)
            .document(document));
    }
}
~~~

Đoạn này dùng **Elasticsearch Java API Client** và một **alias chỉ tới write index** đã được cấu hình ở cluster. Để serialize Java `record`, cần JSON mapper tương thích (ví dụ Jackson hỗ trợ records). SDK/client **không tự tạo alias, mapping hay connection credentials** từ đoạn code này.

**Đảm bảo cụ thể:** `VersionType.External` yêu cầu version cao hơn version index đang biết. Nếu event đã áp dụng trước đó và bị replay cùng version, client có thể nhận HTTP 409; xử lý thành `ALREADY_APPLIED` **chỉ sau khi xác minh** ID/version/payload theo contract. Nếu event source dùng version âm hoặc một số cho nhiều lần thay đổi khác nhau, cần chuẩn hóa version thay vì ép engine chấp nhận sai.

Đối với sự kiện `DELETED`, phải có **đường delete riêng** và deletion/replay policy phần 9. Không index một bản Order đầy đủ khi source đã báo xóa và không được phép lưu PII.

### 14.2. Đọc bằng Search API: luôn filter tenant

~~~java
import java.io.IOException;
import java.util.List;
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.search.Hit;

final class ElasticsearchOrderSearcher {
    private final ElasticsearchClient client;
    private final String readAlias;

    ElasticsearchOrderSearcher(
        ElasticsearchClient client, String readAlias
    ) {
        this.client = client;
        this.readAlias = readAlias;
    }

    List<OrderSearchDocument> search(
        String authorizedTenantId,
        String userText
    ) throws IOException {
        SearchResponse<OrderSearchDocument> response =
            client.search(s -> s
                .index(readAlias)
                .size(20)
                .query(q -> q.bool(b -> b
                    .filter(f -> f.term(t -> t
                        .field("tenantId")
                        .value(authorizedTenantId)))
                    .must(m -> m.match(mm -> mm
                        .field("productNames")
                        .query(userText))))),
                OrderSearchDocument.class);

        return response.hits().hits().stream()
            .map(Hit::source)
            .filter(java.util.Objects::nonNull)
            .toList();
    }
}
~~~

**Bảo mật:** `authorizedTenantId` phải được suy từ **principal đã được xác thực và phân quyền** tại server, không nhận vô điều kiện từ HTTP query `tenantId` của client. Filter tenant trong DSL vẫn phải kết hợp backend security (role/index/document-level security khi có), resource authorization và DTO whitelist. Không hứa một filter là toàn bộ biện pháp cô lập tenant.

Ví dụ làm rõ API typed client, **chưa có phân trang, timeout, field-level redaction, query sanitization, retry hoặc index alias management**. Các phần đó thuộc adapter thực.

### 14.3. Search indexing không được gọi từ command transaction callback

~~~java
// PHẢN VÍ DỤ: không gọi index bên trong MongoDB
// transaction callback rồi nghĩ MongoDB có thể rollback search.
mongoTransaction(() -> {
    updateOrder();
    elasticsearchProjector.indexSnapshot(snapshot);
});
~~~

`mongoTransaction` và `updateOrder` là pseudo API minh họa. Nếu MongoDB transaction retry/abort, side effect tại Elasticsearch **không tự rollback**. Ghi outbox trong transaction nguồn, publish sau commit và gọi indexer từ projection pipeline.

## 15. Elasticsearch và OpenSearch: cùng khái niệm, khác client và triển khai

Elasticsearch và OpenSearch có nhiều khái niệm REST gần nhau như `_index`, `_id`, `_search`, `_bulk`, mapping và alias. Nhưng không thể giả định **mọi API, plugin, vector/analysis feature, compatibility matrix và Java SDK** là đồng nhất.

| Khía cạnh | Elasticsearch | OpenSearch |
|---|---|---|
| Java SDK chính | Elasticsearch Java API Client (`co.elastic.clients...`) | OpenSearch Java Client (`org.opensearch.client.opensearch...`) |
| REST/JSON search DSL | Query DSL theo phiên bản Elasticsearch | OpenSearch DSL theo phiên bản OpenSearch |
| Authentication/TLS | Phụ thuộc Elastic deployment, API key/user/role | Phụ thuộc OpenSearch/Security plugin/service, IAM/SigV4 trên AWS khi phù hợp |
| Mapping/analyzers | Cấu hình tại index/template | Cấu hình tại index/template |
| Index refresh/bulk | Có NRT refresh và bulk per-item results | Có NRT refresh và bulk per-item results |
| Migration | Kiểm tra server/client/feature compatibility | Kiểm tra server/client/feature compatibility |

**Đừng copy nguyên import ElasticsearchClient sang project dùng OpenSearchClient** hoặc trộn artifacts một cách tùy ý. Hãy khoanh mỗi engine trong một infrastructure adapter thực hiện cùng `OrderSearchPort`/`SearchProjectionPort`. Tầng application biết **kết quả/tính đúng nghiệp vụ**, không phụ thuộc DTO riêng của engine.

### 15.1. Adapter có thể đổi engine, nhưng không đảm bảo kết quả giống hệt

Ngay cả với cùng documents, phân tích từ/tokenization, BM25, synonym mapping, tokenizer tiếng Việt, scoring, permission plugins và default settings có thể cho **rankings khác nhau**. Migration phải có benchmark relevance và test semantic cases, không chỉ so tổng số documents.

### 15.2. Java dependency và client lifecycle

~~~text
Elasticsearch:
  co.elastic.clients:elasticsearch-java:<compatible-version>

OpenSearch:
  org.opensearch.client:opensearch-java:<compatible-version>
~~~

Ví dụ notation dependencies, không phải lệnh build đã chạy. Chọn release tương thích server, định nghĩa transport/JSON mapper/TLS/auth/timeout, tái sử dụng client theo vòng đời service và đóng resource khi shutdown. Đừng tạo client/socket pool mới cho mỗi `GET /search`.

## 16. Reindex từ nguồn: quyền năng của một derived index

Vì search index là **derived** nên có thể dựng lại khi mapping `text`/`keyword` sai, cần analyzer mới, thiếu một batch event, cần đổi shard count hoặc muốn đổi engine. **Khả năng rebuild từ nguồn là phép thử quan trọng:** nếu không thể dựng lại vì không còn dữ liệu gốc, index đã vô tình trở thành nơi duy nhất giữ một thông tin — cần sửa lại ownership hoặc backup contract.

### 16.1. Blue–green index generations

Giả sử alias đọc hiện là `orders-search-read` → `orders-search-v2` và muốn tạo `orders-search-v3`.

~~~mermaid
flowchart TD
    SOURCE[("MongoDB canonical orders")] --> SNAP["Snapshot scan / backfill"]
    SNAP --> V3[("orders-search-v3")]
    EVENTS["CDC/outbox events since watermark"] --> REPLAY["Replay + version guard"]
    REPLAY --> V3
    V2[("orders-search-v2")] --> ALIAS["orders-search-read alias"]
    V3 -. "Sau validation, atomic alias swap" .-> ALIAS
    ALIAS --> API["Java Search API"]
~~~

Các bước triển khai:

1. Tạo `orders-search-v3` với **mapping, analyzer, settings và index template** đã thiết kế; không để dynamic mapping tự suy diễn mọi field.
2. Lưu **snapshot/watermark** đáng tin cậy của source events để xác định phần nào cần replay.
3. Quét **dữ liệu nguồn có thẩm quyền** theo pages/batches giới hạn; build document v3 có stable ID, version, deletion/retention rules và không đưa record bị xóa vào.
4. Đồng thời thu các thay đổi mới từ outbox/CDC, tránh khoảng trống giữa snapshot và end of scan.
5. Replay cho tới khi bắt kịp mốc mục tiêu; áp dụng **update và delete**, không chỉ create.
6. Kiểm chứng counts theo tenant/status, sample IDs/versions, checksum, missing/deleted docs, relevance queries, ACL, p95/p99 và throughput.
7. Chuyển **read alias** bằng một lệnh aliases API atomic add/remove, sau khi new index sẵn sàng.
8. Theo dõi errors sau cutover; chỉ gỡ v2 sau khi có kế hoạch rollback, không xóa ngay khi chưa chắc.

### 16.2. Vì sao không chỉ gọi _reindex từ index cũ?

Elasticsearch `_reindex` có thể **copy documents từ index cũ sang index mới** (với `_source` và mapping đích phù hợp), nhưng **không tự phát hiện các Order chưa từng được index**, không sửa wrong sourceVersion hay phục hồi dữ liệu đã mất khỏi index cũ.

Nếu mục tiêu là **rebuild correctness từ nguồn**, phải đọc canonical snapshot/event log. `_reindex` có ích trong một số migration khi **index cũ được chấp nhận là input hợp lệ**, nhưng không thay thế reconciliation với MongoDB.

### 16.3. Alias swap không có nghĩa v3 đã bắt kịp dữ liệu

~~~http
POST /_aliases
Content-Type: application/json

{
  "actions": [
    {"remove":{"index":"orders-search-v2","alias":"orders-search-read"}},
    {"add":{"index":"orders-search-v3","alias":"orders-search-read"}}
  ]
}
~~~

Alias update chuyển **target của truy vấn** nhất quán ở cấp metadata. Nhưng nó không chứng minh v3 đã đủ documents; đó là trách nhiệm của backfill/catch-up/validation. Nếu indexer vẫn ghi v2 sau khi alias đọc chuyển v3, kết quả mới **có thể bị thiếu**. Cần phối hợp **write alias, dual-project có kiểm soát hoặc CDC fan-out** khi cutover.

### 16.4. Rollback cũng cần catch-up

Nếu v3 nhận event mới mà v2 không nhận, rollback alias đọc về v2 có thể trả **kết quả cũ**. Kế hoạch rollback phải nêu cách duy trì hoặc catch up v2, không chỉ ghi “đổi alias lại”. Lệnh alias chỉ có ý nghĩa sau khi **kiểm chứng độ mới và các invariants** của target index.

### 16.5. Mapping/analyzer thường cần dựng index mới

Ví dụ field `productNames` ban đầu map `keyword`, nay muốn `text` với analyzer tiếng Việt. Inverted index và tokenization đã tạo ảnh hưởng dữ liệu cũ; không phải mọi thay đổi field type/analyzer đều có thể áp dụng trực tiếp cho documents hiện hữu. **Index generation mới + rebuild** cho phép thử nghiệm song song, so chất lượng search và rollback.

## 17. Vì sao cần snapshot + change log, không chỉ quét nguồn rồi bật indexer?

Giả sử backfill quét MongoDB trong 30 phút:

~~~text
09:00  Bắt đầu snapshot scan
09:10  Quét Order O-1024 ở version 7
09:12  Nguồn cập nhật Order O-1024 lên version 8
09:30  Quét xong, chuyển alias sang index mới
~~~

Nếu không phát/replay event version 8 từ lúc snapshot bắt đầu, index mới **chỉ có v7** dù MongoDB là v8. Một scan “đã đọc hết mọi Order” vẫn có thể bỏ qua **thay đổi trong lúc đang scan**.

### 17.1. Protocol có watermark

Một hướng làm:

1. Chọn **source snapshot/stream offset/watermark** đáng tin cậy từ nguồn/CDC.
2. Bắt đầu thu sự kiện từ mốc đó; đảm bảo retention/resume cho backlog.
3. Scan nguồn rồi index snapshots có version; xử lý event chồng lên scan bằng version guard.
4. Replay tới offset mục tiêu và kiểm tra lag trong ngưỡng SLO.
5. Reconcile/validate và chuyển alias; tiếp tục consume sau cutover.

**Không chỉ lấy timestamp của JVM để làm stream offset chính xác.** Một event có thể commit sau khi đọc một partition nhưng mang thời gian nghiệp vụ sớm hơn vì clock skew/delay. Dùng resume token/sequence/transactional watermark phù hợp với MongoDB/outbox/CDC, và hiểu mức snapshot consistency của lựa chọn đó.

### 17.2. Reindex phải có resource budget

- Scan theo pages/partitions và có checkpoint để resume.
- Hạn chế bulk bytes, in-flight operations, source reads và tốc độ ghi search.
- Quarantine documents lỗi mapping/schema, không bỏ qua trong im lặng.
- Đo lag, heap, disk I/O, indexing pressure, shard merge, bulk rejection.
- Không để rebuild chiếm hết capacity khiến search/command đường chính bị ảnh hưởng.

### 17.3. Search document lấy nhiều nguồn: càng cần policy

Nếu tài liệu tìm kiếm lấy Order từ MongoDB và tên Product từ service khác, một snapshot chỉ của Order **không đủ** để tái hiện đúng view tại một revision chung. Có thể:

- Gắn dữ liệu hiển thị cần thiết vào event/snapshot của owner.
- Dùng event `ProductRenamed` và projector fan-out cập nhật những Order có liên quan.
- Theo dõi version/watermark của **mỗi thành phần** enrichment.
- Đọc dữ liệu phụ tại thời điểm projection với contract “best available” đã công bố.

Khi Product đổi tên mà Order không thay đổi, search document vẫn phải cập nhật nếu UI tìm theo tên mới. Đây là **projection dependency** cần chủ sở hữu, không phải lỗi mà inverted index tự giải quyết.

## 18. Phân trang kết quả: search_after, PIT và giới hạn của snapshot

Một API `from=100000&size=20` không phải cách tốt để duyệt sâu: search engine phải giữ/xếp nhiều hits và thường có giới hạn result window. Các cập nhật index giữa các trang cũng có thể làm người dùng nhìn thấy trùng/bỏ sót kết quả.

### 18.1. search_after và sort có tie-break

Ví dụ DSL:

~~~json
{
  "size": 20,
  "query": {
    "bool": {
      "filter": [{"term": {"tenantId": "T-01"}}],
      "must": [{"match": {"productNames": "java"}}]
    }
  },
  "sort": [
    {"createdAt": {"order": "desc"}},
    {"documentId.keyword": {"order": "asc"}}
  ],
  "search_after": ["2026-11-29T09:00:00Z", "T-01::O-1024"]
}
~~~

Mẫu cần mapping có `documentId.keyword` hoặc một **tie-break field duy nhất và có doc values** trong phạm vi truy vấn. Nếu document ID không được lưu làm field sortable, chỉ dùng `_id` tùy tiện có thể không phù hợp để sort trên một số engine/versions. `search_after` phải giữ **đúng sort fields và kiểu sort values** của hit cuối, không tự chuyển format date/number.

### 18.2. Point-in-time (PIT) giữ một view của index để phân trang

Elasticsearch và một số phiên bản OpenSearch hỗ trợ **point-in-time** (PIT) giúp nhiều lệnh `search_after` nhìn vào cùng một trạng thái index trong một thời gian ngắn. Nếu không có PIT, refresh giữa các pages có thể thay đổi tập hit.

**PIT không phải snapshot MongoDB nguồn** và không sửa projection lag. Nó phản ánh trạng thái **đã searchable của index** khi mở PIT, với keep-alive/cost/lifetime riêng. Cần đóng/hết hạn theo API, giới hạn số PIT đang mở và kiểm thử khi index generation/alias đổi.

### 18.3. Bảo vệ cursor cho nhiều tenant

Một API cursor không nên cho client sửa raw PIT ID, sort values hoặc tenantId rồi truy vấn tenant khác. Dùng signed/opaque handle hoặc lưu server-side:

~~~text
Cursor scope = {tenantId, principal/permissions,
                queryHash, sortSpec, indexGeneration,
                pitHandle?, pageSize, issuedAt, expiresAt}
~~~

Đó là **cấu trúc logic**, không phải cú pháp token thực. Phải có integrity/expiry/size limits; không công khai raw token trong log. Số page và tổng dữ liệu trả phải có giới hạn để tránh long-lived PIT/expensive deep search gây quá tải.

## 19. Multi-tenant, phân quyền và nguy cơ lộ dữ liệu qua index

Một search index thường lưu dữ liệu **denormalize nhiều nguồn**, nên nó mở rộng bề mặt rò rỉ thông tin. Cần xử lý cả đường đọc, đường ghi, reindex và snapshots.

### 19.1. Filter tenant bắt buộc nhưng chưa đủ

Với một query Java, service phải:

1. Xác thực caller và tính các tenant/resources mà họ được phép truy cập **tại thời điểm đọc**.
2. Gắn filter tenant **từ server-side auth context**, không tin tenantId do client tự gửi.
3. Bổ sung role/index/document-level security phù hợp với engine/edition/plugin đang dùng.
4. Chỉ trả fields trong DTO allowlist; không serialize nguyên `_source` có PII hoặc payment metadata.
5. Khi hiển thị chi tiết hoặc thực hiện command, kiểm tra quyền lại tại **authoritative service**.

Trong shared index, thiếu một `tenantId` filter có thể làm lộ dữ liệu tenant khác. Một index/tenant hoặc một cluster/tenant đôi khi phù hợp với yêu cầu cô lập, nhưng có chi phí shard/quản trị; không mặc định tách hàng nghìn index là miễn phí.

### 19.2. Quyền bị thu hồi nhanh hơn projection

Admin thu hồi quyền đọc Order lúc 10:00 nhưng search index tới 10:05 mới nhận event ACL. Nếu API dựa **duy nhất vào ACL field cũ của index**, user có thể đọc nội dung lẽ ra bị chặn. Với security-sensitive reads, dùng **authoritative authorization check** hoặc một cơ chế deny/epoch được áp dụng đồng bộ hơn, theo threat model.

**Eventual search freshness không làm nhẹ yêu cầu bảo mật và bảo vệ dữ liệu.**

### 19.3. Kiểm soát đường ghi và vận hành

- Indexer có service identity/role chỉ được ghi vào các indexes/write aliases phù hợp; Search API thường chỉ cần read.
- TLS, certificate validation, key/secret rotation và quyền quản trị alias/delete-by-query được tách biệt.
- Không log nguyên payload/search query chứa PII, raw auth tokens hay thông tin thanh toán.
- Audit việc đổi alias, tạo index mapping, reindex và xóa theo quy định.
- Snapshots/backups của index cũng phải tuân theo retention/xóa dữ liệu, dù index là dẫn xuất.

## 20. Đối soát: chứng minh search vẫn bám theo nguồn

Indexer ACK một batch không chứng minh toàn bộ index đúng; một document có thể bị bỏ vì lỗi mapping, một delete bị mất hoặc một rename chưa được áp dụng.

### 20.1. Những lớp kiểm tra

| Lớp | Kiểm tra | Giới hạn |
|---|---|---|
| **Pipeline** | Last processed offset, retry, DLQ, lag | Không chứng minh search document đúng |
| **Per-document** | `_id`, `sourceVersion`, checksum projected fields | Cần nguồn canonical để đối chiếu |
| **Aggregate** | Counts theo tenant/status/time bucket | Đúng counts vẫn có thể sai danh tính |
| **Sampling** | Chọn IDs từ MongoDB rồi so search | Có thể bỏ sót lỗi hiếm |
| **Full reconcile** | So source snapshot và index theo watermark | Tốn tài nguyên, phải kiểm soát retention |
| **Search semantics** | Relevance, synonyms, sort/filter, ACL | Không thay data consistency |

### 20.2. Một reconciliation loop có checkpoint

~~~text
Input: authoritative source snapshot + deletion ledger
For each (tenantId, orderId) in bounded pages:
    expected = buildSearchDocument(source)
    current = getSearchDocumentByStableId()
    if missing, stale or checksum mismatch:
        enqueue idempotent repair with sourceVersion

For index-only documents:
    verify source deletion/retention/authorization
    enqueue delete or quarantine according to policy

Persist checkpoint, failures and metrics; retry bounded.
~~~

Đây là **pseudocode của tác vụ hậu kiểm**, không phải lệnh tự ý xóa production. Khi thấy index-only document, phân biệt **source đã xóa**, **query sai tenant** và **source read chưa đủ quyền hoặc consistency** trước khi xóa.

### 20.3. Cùng version nhưng khác payload vẫn có vấn đề

Nếu hai documents đều có `sourceVersion=8` mà status khác nhau, “version bằng” không đủ chứng minh nhất quán. So canonical projection signature/checksum theo **schemaVersion** và normalize timestamp, thứ tự danh sách để tránh false positives. Khi conflict, xác minh nguồn có thẩm quyền và event lineage, không chọn document có `indexedAt` mới hơn rồi cho là đúng.

## 21. Lỗi indexer và search API: taxonomy rõ ràng thay vì catch-all

Search và indexing có nhiều kiểu thất bại khác nhau; không thể đơn giản `catch (Exception) { return List.of(); }`.

| Lỗi / trạng thái | Nguyên nhân có thể | Hành động |
|---|---|---|
| Search trả 0 hits | Không có document match **trong index hiện tại** | EMPTY_SEARCH, không tự chứng minh Order không tồn tại |
| Search timeout | Query nặng, cluster chậm hoặc lỗi mạng | SEARCH_UNAVAILABLE/TIMEOUT, không giả làm empty |
| Index version conflict | Event cũ, replay, payload conflict | Đọc/check version/receipt; phân loại |
| Bulk một số items lỗi | Mapping, throttling, shard unavailable | Retry riêng item tạm thời; quarantine lỗi vĩnh viễn |
| Mapping parse error | Sai type/format, schema evolution | Sửa transformer/mapping; DLQ có owner |
| 429/throttle | Indexing/search overload | Backoff, jitter, giảm in-flight, bảo vệ SLO |
| Cluster/index/alias không tồn tại | Rollout hoặc config sai | Dừng và alert; không retry vô hạn |
| Forbidden/unauthorized | Credential/role sai | Không retry như lỗi network |
| Delete được xử lý nhưng document còn trong search | Refresh lag hoặc alternate index generation | Kiểm tra refresh/alias/retention |
| Source v8 nhưng index v7 | Projection lag/event miss/version conflict | So offset, DLQ, reconcile |
| Client timeout sau index/delete | Outcome chưa rõ | Xác minh theo ID/version và retry idempotent có hạn |

### 21.1. Pseudocode xử lý index event

~~~java
// Mẫu logic, không phải mã Java có đủ dependency.
void handleProjectionEvent(OrderEvent event) {
    validateIdentityAndSchema(event);
    SourceSnapshot snapshot = owner.loadCanonical(event.key());

    if (snapshot.isDeleted()) {
        deleteWithVersionOrDeletionLedger(snapshot);
    } else {
        indexWithStableIdAndVersion(
            project(snapshot), snapshot.sourceVersion()
        );
    }

    verifyOrRecordOutcome(event);
    ackEventOnlyAfterSafeOutcome(event);
}
~~~

Trong ví dụ này, `OrderEvent`/`SourceSnapshot` và các method là **pseudocode APIs**. Quan trọng là chuỗi quyết định: identity → canonical snapshot/guard → index/delete → phân loại outcome → ACK. Không ACK “thành công” nếu mapping error dẫn đến vứt bỏ event; cũng không retry vô hạn những events luôn không hợp lệ.

### 21.2. Backpressure và fallback khi search yếu

Một chiến lược:

- **Indexer chậm:** giữ sự kiện trong broker/outbox có retention phù hợp, giảm poll/prefetch/bulk concurrency; theo dõi backlog.
- **Search API chậm:** timeout, circuit breaker hoặc fail fast có kiểm soát; với exact ID mới fallback owner khi được phép.
- **Mapping deploy lỗi:** dừng projector cho index generation đó, quarantine events, không gửi tài liệu không đúng schema.
- **Rebuild backlog dài:** ưu tiên realtime events hoặc chia capacity; công bố độ trễ/giảm chức năng search theo SLO.

Không để worker gửi 10.000 retries trong vài giây khi cluster trả 429. Cũng không mở đường scan toàn source cho mỗi search request khi Elasticsearch down, vì có thể làm **hệ có thẩm quyền** quá tải.

## 22. Metrics cần đo từ source commit đến search visibility

Chỉ đo latency của lệnh `client.index(...)` sẽ bỏ qua phần lớn độ trễ. Một dashboard có ích cần xem **đường end-to-end và sức khỏe index**.

| Metric đề xuất | Mục đích |
|---|---|
| `source_to_index_lag_seconds` | Từ commit ở nguồn tới index ack cho event |
| `source_to_search_visible_lag_seconds` | Độ trễ tới lúc document searchable, khi đo được |
| `outbox_oldest_unprocessed_age_seconds` | Phát hiện relay/consumer tụt lại |
| `projector_processed_events_total` | Throughput phân theo event type |
| `projector_retry_total` | Phân biệt retry tạm thời/version conflict |
| `projector_dlq_count` | Lỗi vĩnh viễn cần xử lý |
| `bulk_item_errors_total` | Thành công một phần trong bulk |
| `search_document_version_gap` | Mức chênh version với source theo sample/aggregate |
| `search_missing_documents_sampled` | Missing index từ đối soát |
| `search_orphan_documents_sampled` | Index-only docs từ đối soát |
| `search_request_p95/p99` | Độ trễ của query theo shape |
| `search_timeout_total` | Không nhầm timeout với empty |
| `search_refresh_wait_seconds` | Chi phí chờ refresh khi có policy này |
| `search_unauthorized_query_total` | Phát hiện quyền hoặc input bất thường |
| `reindex_catchup_lag_seconds` | V3 còn cách nguồn bao xa trước cutover |
| `delete_event_sla_breaches_total` | Độ trễ xóa vượt yêu cầu |

Đây là **tên metric do ứng dụng đề xuất**, không khẳng định Elasticsearch/OpenSearch cung cấp y nguyên tất cả. Với một số metric như “search visible”, đo bằng test/synthetic query hoặc sampling có giới hạn; **index ack time không tự đồng nghĩa visibility time**.

### 22.1. Tách query shape và tránh label cardinality cao

Theo dõi `query_type=product_keyword`, `tenant_tier=large`, `result=success/timeout` thay vì biến mọi `orderId`, email, customerId hoặc raw search text thành Prometheus label. Dùng trace/correlation ID, sampling và log redaction khi điều tra một document cụ thể.

### 22.2. Một “freshness SLO” thực dụng

~~~text
Goal: p99 (source commit -> searchable) < chosen threshold
Report:
  outbox relay lag
  broker pending age
  indexer processing latency
  search engine refresh visibility latency
  DLQ size and oldest unhandled event
  reconcile missing/stale/deleted docs
  projection correctness incidents
~~~

Ngưỡng phải được chọn theo yêu cầu sản phẩm và đo thực tế; không bịa một SLA phổ quát 100 ms hay 5 giây cho mọi index/cluster. Cũng phải lưu ý **mốc p99 trên sample** có thể bỏ sót một số documents không bao giờ được index; chỉ latency của successes là chưa đủ.

## 23. Runbook: “Order đã lưu nhưng không tìm thấy”

~~~mermaid
flowchart TD
    A["User không tìm thấy Order O-1024"] --> B{"Owner MongoDB đã commit?"}
    B -- "Không" --> C["Xử lý lỗi/độ trễ nguồn; không sửa search trước"]
    B -- "Có" --> D{"Outbox event tồn tại và được relay?"}
    D -- "Không" --> E["Kiểm tra transaction, CDC resume, relay lag"]
    D -- "Có" --> F{"Indexer đã xử lý và ACK an toàn?"}
    F -- "Không" --> G["Kiểm tra queue, DLQ, mapping, bulk per-item"]
    F -- "Có" --> H{"Document ID/sourceVersion đúng?"}
    H -- "Không" --> I["Reconcile key/version/replay/delete"]
    H -- "Có" --> J{"Search alias/mapping/refresh/query/ACL đúng?"}
    J -- "Không" --> K["Kiểm tra index generation, refresh, analyzer, filters"]
    J -- "Có" --> L["Kiểm tra yêu cầu và eligibility theo domain"]
~~~

**Thứ tự điều tra:**

1. Từ `tenantId/orderId` xác minh trạng thái ở **owner service**, không dựa vào search.
2. Kiểm tra eventId, aggregateVersion, outbox commit và offset relay.
3. Xác minh consumer có nhận event, có báo bulk per-item failure, DLQ hoặc retry pending.
4. Kiểm tra stable `_id` và `sourceVersion` hiện có trong write index/alias, tránh dùng nhầm generation.
5. Nếu index có document mới mà `_search` chưa thấy, xem **refresh visibility, mapping, analyzer, filters, auth và sort**.
6. Nếu một document được thấy ở old index nhưng không có ở v3, xem **rebuild watermark/catch-up/deletes**.
7. Sửa bằng pipeline/reconciliation idempotent có log, không dùng manual index document để “chữa cháy” mà không cập nhật cơ chế nguồn.

### 23.1. Không dùng “đợi 2 giây rồi thử lại” làm hợp đồng chính

~~~java
// PHẢN VÍ DỤ.
source.save(order);
Thread.sleep(2000);
return search.search(order.getProductName());
~~~

`sleep` cố định vừa tăng latency vừa **không bảo đảm** indexer/refresh đã chạy; khi backlog hơn 2 giây vẫn đọc cũ. Nếu workflow cần đợi projection, dùng **mốc tiến độ có thẩm quyền và timeout có giới hạn**; nếu cần trạng thái Order ngay, đọc từ owner.

## 24. Kiểm thử tích hợp và thử lỗi phân tán

### 24.1. Những gì unit test có thể chứng minh

- `OrderSearchDocument` chỉ gồm whitelist fields và stable _id.
- `sourceVersion` được bảo toàn, không dùng `indexedAt` để thay version.
- Mapping/normalizer tạo query đúng tenant và phân biệt text/keyword.
- Projector phân loại replay, outdated event và unknown outcome.
- Port phân biệt `EMPTY_SEARCH`, `SEARCH_UNAVAILABLE` và `STALE_PROJECTION`.

Unit test **không chứng minh** refresh NRT, outbox transactional delivery, OpenSearch/Elasticsearch mapping hay bulk partial errors trên cluster thật.

### 24.2. Ma trận kiểm thử tích hợp

| Trường hợp | Điều cần chứng minh |
|---|---|
| Source commit nhưng indexer tạm dừng | Command đúng; search có thể tạm chưa thấy |
| Index event v8 rồi v7 | Không ghi lùi status |
| Event v8 phát hai lần | Một document theo stable ID, không nhân side effect |
| Cùng v8 nhưng payload khác | Phân loại conflict/đối soát |
| Index response mất ACK | Không kết luận write thất bại chắc chắn |
| MongoDB transaction abort | Không tạo ghost search document |
| Broker deliver lại sau crash trước ACK | Indexer xử lý idempotent |
| Event DELETE v9 rồi event v8 đến muộn | Không hồi sinh tài liệu |
| Delete sau thời gian giữ tombstone | Có ledger/reconcile bảo vệ |
| Source xóa vì privacy | Search/aliases/generations và restore rules không tái lộ |
| Bulk 100 items, 3 failures | Chỉ retry 3 items phù hợp, không ACK hết |
| Mapping đổi String → Number | Quarantine và migration, không silently cast |
| Search ngay sau index ack nhưng trước refresh | Có thể chưa thấy; contract đúng |
| `refresh=wait_for` | Đợi refresh của request này, không thay outbox lag |
| Query thiếu filter tenant | Test fail/security policy chặn chéo tenant |
| Revoke quyền khi index chưa cập nhật | API không phơi PII nhờ auth owner/deny policy |
| Backfill khi source liên tục cập nhật | Không mất event giữa snapshot và CDC |
| Blue–green alias swap | Query chuyển v2→v3 và indexer tiếp tục ghi đúng |
| Rollback khi v2 cũ hơn v3 | Không mặc định dữ liệu vẫn mới |
| PIT/search_after | Không trùng/bỏ sót do sort thiếu tie-break trong tập thử |
| Search cluster outage | Command source vẫn chạy; search fail rõ |
| Reconcile source→index | Phát hiện missing/stale/orphan docs |

### 24.3. Test có dữ liệu thật và phiên bản tương thích

Với Java, chạy integration tests trên Elasticsearch/OpenSearch phiên bản triển khai, mapping thật, index aliases và analyzer đang sử dụng. Một test trên **single-node với 10 records** không mô phỏng shards/replication, bulk throttle, failover, nhiều consumer hoặc refresh lag dưới tải.

Trong môi trường QA:

1. Dùng dataset có Unicode tiếng Việt, nhiều tenant, document IDs và timestamps trùng.
2. Bật consumer redelivery/out-of-order có kiểm soát.
3. Thử tắt indexer/broker/cluster rồi phục hồi.
4. Dùng synthetic updates/deletes để chứng minh không resurrection.
5. So kết quả với MongoDB canonical snapshot bằng watermark.
6. Đo freshness p95/p99 và lỗi vĩnh viễn, không chỉ throughput thành công.

Không chạy `DELETE index`, `delete-by-query`, bulk phá hủy hoặc chaos network trên production nếu chưa có quy trình được cho phép và giới hạn rõ.

## 25. Bài tập thực hành: Order Search và nguồn dữ liệu gốc

**Bối cảnh:** Java Order Service lưu Order trong MongoDB, dùng Redis cho cache, Cassandra cho timeline, Neo4j cho graph quan hệ và Elasticsearch/OpenSearch làm chỉ mục full-text. Người dùng có thể tìm đơn theo sản phẩm/tên khách và lọc theo status/thời gian. Events từ outbox có thể giao nhiều lần, đến sai thứ tự và indexer đôi khi bị chậm.

### Bài A — Xác định ownership

Một yêu cầu thanh toán Order O-1024 trả success từ MongoDB. Search API chỉ thấy Order O-1024 ở status PENDING. Developer đề xuất:

1. “Ghi thẳng `status=PAID` vào search rồi coi đã sửa đơn.”
2. “Rollback MongoDB vì Elasticsearch chưa thấy PAID.”
3. “Đọc trạng thái mới từ Order owner, để indexer bắt kịp, công bố freshness contract.”

**Yêu cầu:** chọn phương án đúng, giải thích nguồn có thẩm quyền, giao dịch, read-your-writes và khi nào Search API có thể trả eventual results. Thiết kế response khi search backend unavailable mà Order owner vẫn hoạt động.

### Bài B — Vẽ nguồn → index

Viết sơ đồ `Order Service → MongoDB transaction + outbox → relay → broker → indexer → search index`. Nêu rõ:

- Event được tạo ở đâu và khi nào được phép publish?
- Consumer ACK khi nào?
- Nếu crash sau khi Elasticsearch commit nhưng trước ACK, chuyện gì xảy ra?
- Khi MongoDB rollback thì index có được chứa document mới không?
- Một rename của Product ảnh hưởng các Orders trong index ra sao?

### Bài C — Out-of-order và version conflict

Các events cho cùng Order:

~~~json
[
  {"eventId":"e8","tenantId":"T-01","orderId":"O-42","sourceVersion":8,"status":"PAID"},
  {"eventId":"e7","tenantId":"T-01","orderId":"O-42","sourceVersion":7,"status":"PENDING"},
  {"eventId":"e8","tenantId":"T-01","orderId":"O-42","sourceVersion":8,"status":"PAID"}
]
~~~

**Yêu cầu:**

1. Tính stable document ID.
2. Áp dụng `version_type=external` và phân loại từng kết quả.
3. Tại sao một replay e8 có thể báo 409 dù document vẫn đúng?
4. Nếu event e8 thứ ba có status CANCELLED thay vì PAID, có được bỏ qua như duplicate không?
5. So sánh strict external với external_gte, nêu rủi ro data loss.

### Bài D — DELETE rồi document “hồi sinh”

Source xóa Order ở v9. Indexer xử lý DELETE v9 rồi sau một thời gian nhận lại UPSERT v8.

**Yêu cầu:** giải thích vì sao chỉ dựa vào search delete tombstone/version metadata là rủi ro lâu dài; thiết kế deletion ledger/authoritative snapshot check, retention và cách không tái lộ dữ liệu bị xóa khi reindex.

### Bài E — Bulk indexing thành công một phần

Một bulk có 100 actions, HTTP status thành công nhưng response cho biết 2 records lỗi mapping, 1 record throttle, 3 records version conflict.

**Yêu cầu:**

- Có được ACK cả batch không?
- Items nào retry với backoff, items nào cần DLQ/repair và items nào cần xác minh version/payload?
- Làm thế nào tránh nhân retry attempts khi search cluster bị throttled?
- Nếu broker không hỗ trợ ACK từng item trong một message, cần tách đơn vị event/commit như thế nào?

### Bài F — Reindex analyzer tiếng Việt

Search index v2 lưu `productNames` dạng keyword, v3 muốn hỗ trợ tìm có dấu/không dấu và từ đồng nghĩa.

**Yêu cầu:** thiết kế mapping/analyzer thử nghiệm, tạo v3, snapshot MongoDB, CDC catch-up, validation, alias swap và rollback. Nêu vì sao chỉ dùng `_reindex` từ v2 **không sửa được dữ liệu v2 thiếu**.

### Bài G — Cần gì khi user vừa tạo Order và lập tức tìm kiếm?

UI cần hiển thị Order mới ngay sau khi tạo nhưng search index có thể trễ.

**Yêu cầu:** đề xuất ít nhất hai giao diện: một giao diện **chi tiết đọc source** ngay, một giao diện **full-text search eventual**. Khi cần đợi index, phân biệt `refresh=wait_for` với outbox/CDC progress; thiết kế deadline/fallback tránh block command path vô hạn.

### Bài H — Query và phân quyền

Cho index có dữ liệu các tenants T-01 và T-02. Client gọi `GET /search?tenantId=T-02&q=java` nhưng JWT của họ chỉ được phép T-01.

**Yêu cầu:** xác định tenant filter từ context nào, cơ chế index permission/DTO whitelist, nguy cơ lộ PII do index lag sau revoke, và khi nào phải hỏi lại owner service trước khi trả chi tiết.

### Bài I — PIT và cursor

Một UI duyệt 200.000 hits theo `createdAt DESC`; trong lúc duyệt có nhiều Order mới được index.

**Yêu cầu:** giải thích lỗi của offset pagination sâu, dùng `search_after`, tie-break, PIT và cursor có hạn dùng. Nêu rõ vì sao PIT **không chứng minh** tất cả thay đổi trong MongoDB đã được phản ánh.

### Bài J — Java ports/adapters

Thiết kế `OrderSearchPort` cho query và `OrderSearchProjectorPort` cho index/delete operations. Tầng domain có được import `ElasticsearchClient` không? Nếu chuyển sang OpenSearch, lớp nào phải sửa? Viết một test giả lập `SEARCH_TIMEOUT` và khẳng định controller không trả danh sách rỗng như thể search thành công.

### Hướng giải tham khảo

| Bài | Ý chính |
|---|---|
| A | MongoDB Order owner quyết định trạng thái; search chỉ là read model có lag |
| B | Commit source + outbox atomic; delivery có thể lặp; consumer idempotent và có ACK policy |
| C | Stable _id, strict external version; 409 có thể stale/replay; cùng version khác payload là conflict |
| D | Cần deletion ledger/source tombstone; không lệ thuộc tombstone ngắn hạn của search để chống replay mãi mãi |
| E | Bulk per-item handling; retry tạm thời, quarantine validation, kiểm tra conflict; không ACK toàn batch mù |
| F | Blue–green v3 từ nguồn, CDC catch-up, kiểm tra relevance và ACL; alias swap có điều kiện |
| G | Owner read cho read-your-writes; `refresh=wait_for` không làm outbox tự chạy |
| H | Tenant từ principal server-side, quyền chi tiết kiểm tra tại owner khi cần |
| I | PIT/search_after cho ổn định pagination, không phải MongoDB snapshot |
| J | Domain chỉ biết port/DTO và outcome; Elasticsearch/OpenSearch là adapter thay thế được về kỹ thuật, nhưng relevance cần test |

## 26. Ma trận quyết định: nơi nào trả lời câu hỏi nào?

| Người dùng/công việc hỏi | Nơi nên hỏi đầu tiên | Có cần index? |
|---|---|---|
| “Thanh toán này đã hoàn tất chưa?” | Order/Payment owner có thẩm quyền | Không dùng search làm nguồn quyết định |
| “Tìm mọi đơn có sản phẩm tên gần giống ‘java’” | Elasticsearch/OpenSearch | **Có thể**, khi cần full-text/relevance |
| “Tra Order O-1024 bằng exact ID và cần dữ liệu mới” | Order owner | Không nhất thiết |
| “20 sự kiện mới nhất của Order” | Cassandra timeline nếu là read model đã thiết kế | Không liên quan full-text |
| “Khách nào mua sản phẩm liên quan?” | Neo4j graph projection | Search có thể hỗ trợ tìm tên trước |
| “Đọc nhanh status tạm thời” | Redis cache, fallback owner | Search không phải cache thay thế |
| “Tạo/cập nhật Order” | Command owner + transaction | Indexer xử lý sau commit |
| “Chỉ mục thiếu một ngày dữ liệu” | Outbox/source snapshot + reconcile/reindex | Index là đối tượng được sửa/dựng lại |
| “Xóa thông tin cá nhân khỏi mọi bản sao” | Owner điều phối deletion policy + các projections | Search phải xử lý và chứng minh deletion |
| “Tìm kết quả relevance cao nhất” | Search engine với analyzer/scoring đã test | Có, nhưng ranking không là business truth |

**Nguyên tắc:** chọn kho theo **câu hỏi và yêu cầu nhất quán**, không chọn một kho để trả lời mọi loại câu hỏi chỉ vì nó đã có bản sao của dữ liệu.

## 27. Checklist thiết kế và review production

1. **Owner:** đã viết rõ hệ nào quyết định tạo/sửa/xóa từng aggregate?
2. **Derivation:** có thể dựng search index lại từ nguồn đáng tin khi mất toàn bộ index?
3. **Field selection:** chỉ đưa fields cần cho search, không copy bí mật/PII không cần thiết?
4. **Query inventory:** full-text/filter/sort/facet/pagination đã xác định cùng SLO và tenant scope?
5. **Document identity:** `_id` ổn định theo tenant+aggregate, không va chạm và không thay đổi khi retry?
6. **Version:** có `aggregateVersion`/`sourceVersion` từ owner, khác `indexedAt` và search `_version` nội bộ?
7. **Event contract:** eventId, aggregateId, eventType, schemaVersion, timestamp và identity được định nghĩa rõ?
8. **Outbox:** source commit + outbox atomic ở đúng owner; CDC có resume/checkpoint?
9. **At-least-once:** consumer xử lý replay/redelivery mà không nhân records/tác dụng phụ?
10. **Out-of-order:** không cho v7 ghi đè v8, cả khi nhiều workers chạy đồng thời?
11. **Version conflicts:** phân biệt stale event, replay same payload và conflict same version khác payload?
12. **Delete:** xử lý delete event, tombstone lifetime, replay cũ và privacy deletion có chứng minh?
13. **NRT:** phân biệt index ack, refresh visibility và total source→search lag?
14. **Strong reads:** chi tiết/command quan trọng được xác minh ở owner, không dựa duy nhất vào search?
15. **API contract:** kết quả search rỗng không bị diễn giải thành source không tồn tại?
16. **Availability:** search outage không làm transaction nguồn phải rollback hoặc scan toàn owner dưới tải?
17. **Bulk:** kiểm tra per-item errors, retry có backoff và DLQ có owner?
18. **Capacity:** bounded batches/in-flight/queue/timeout, không retry storm?
19. **Java boundary:** domain chỉ dùng search port/DTO, engine SDK ở infrastructure?
20. **Client compatibility:** Java client version hợp engine/cluster, TLS/auth/transport/mapper có lifecycle đúng?
21. **Index schema:** mapping/analyzer/settings/index templates có version và test relevance tiếng Việt?
22. **Reindex:** snapshot/watermark + CDC catch-up, không chỉ sao chép từ index cũ đang sai?
23. **Aliases:** read/write aliases, atomic switch, rollback/catch-up và writer routing đã thiết kế?
24. **Pagination:** `search_after`/PIT/cursor ràng buộc query, tenant, sort, lifetime và index generation?
25. **Authorization:** tenant/server-side auth, document/field security, revoke propagation và detail owner checks?
26. **Retention:** search index, snapshots, logs, DLQ và reindex không tái lộ dữ liệu đã bị xóa?
27. **Reconciliation:** so source snapshot với index theo IDs, versions, checksums và orphan/deletes?
28. **Observability:** đo source→search visibility, lag, retry, DLQ, bulk errors, p95/p99 và missing docs?
29. **Testing:** đã test replay, out-of-order, missing event, bulk partial failure, alias cutover và failover?
30. **Rollout:** có kế hoạch migration, capacity, rollback, owner review và cảnh báo khi index stale quá SLO?

## 28. Ghi nhớ

**Nguồn dữ liệu gốc** là nơi có thẩm quyền quyết định trạng thái và invariant của nghiệp vụ. **Chỉ mục dẫn xuất** là một bản chiếu tối ưu cho truy vấn, có thể **trễ, bị thiếu dữ liệu, phải dựng lại hoặc thay đổi mapping**. Một search document có thể đầy đủ các trường để hiển thị nhưng **không tự trở thành dữ liệu có thẩm quyền**.

Trong Java, hãy viết command ở owner và dùng **transactional outbox/CDC** để tạo search projection sau commit. Dùng **stable document ID, sourceVersion, xử lý replay/out-of-order, delete ledger, bulk per-item error handling, retry có giới hạn và reconciliation**. Search API cần công bố eventual consistency, tách `EMPTY_SEARCH` khỏi `SEARCH_UNAVAILABLE` và không dùng `_search` làm bằng chứng Order không tồn tại.

Khi mapping/analyzer thay đổi, **dựng index thế hệ mới từ nguồn** và đồng bộ CDC cho tới khi bắt kịp, xác minh rồi chuyển alias có kiểm soát. Cân nhắc PIT và `search_after` cho pagination, nhưng **PIT không phải snapshot nguồn**. Quyền truy cập, xóa dữ liệu cá nhân và quyết định nghiệp vụ vẫn phải được bảo vệ bởi những thành phần có thẩm quyền.

Một hệ thống NoSQL đa kho đáng tin không cố làm tất cả dữ liệu xuất hiện đồng thời ở mọi nơi. Nó **định nghĩa ai sở hữu sự thật, các bản chiếu được cập nhật thế nào, mức trễ chấp nhận được và cách phát hiện–sửa những lúc chúng lệch nhau**.

### Tài liệu tham khảo chính thức

- [Elastic — Elasticsearch Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java)
- [Elastic — Indexing single documents with Java](https://www.elastic.co/docs/reference/elasticsearch/clients/java/usage/indexing)
- [Elastic — Searching for documents with Java](https://www.elastic.co/docs/reference/elasticsearch/clients/java/usage/searching)
- [Elastic — Index API và external versioning](https://www.elastic.co/docs/api/elasticsearch/operation/operation-index)
- [Elastic — Refresh parameter và search visibility](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/refresh-parameter)
- [Elastic — Aliases](https://www.elastic.co/docs/manage-data/data-store/aliases)
- [Elastic — Reindex documents](https://www.elastic.co/docs/api/elasticsearch/operation/operation-reindex)
- [OpenSearch — Java Client](https://docs.opensearch.org/latest/clients/java/)
- [OpenSearch — Bulk API](https://docs.opensearch.org/latest/api-reference/document-apis/bulk/)
- [OpenSearch — Index document và refresh/versioning](https://docs.opensearch.org/latest/api-reference/document-apis/index-document/)
