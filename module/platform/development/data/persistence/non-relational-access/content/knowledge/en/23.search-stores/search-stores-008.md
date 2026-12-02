# Bulk indexing và kiểm tra lỗi của từng tài liệu

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao **bulk indexing** giảm số lần gọi mạng nhưng **không biến nhiều tài liệu thành một transaction nguyên tử**.
- Tạo đúng định dạng **NDJSON** cho Bulk API (`index`, `create`, `update`, `delete`), phân biệt action metadata và phần nội dung đi kèm.
- Đọc chính xác **HTTP status**, cờ `errors`, danh sách `items`, `status`, `error.type` và `error.reason` của **từng thao tác**.
- Phân loại kết quả thành **thành công**, **xung đột cần quyết định nghiệp vụ**, **lỗi dữ liệu không nên retry**, **lỗi tạm thời có thể retry** và **chưa rõ kết quả**.
- Viết Java sử dụng **Elasticsearch Java API Client** hoặc giao thức HTTP để tạo bulk, bảo toàn tương quan giữa command đầu vào và kết quả từng item.
- Xây dựng **retry queue có cận, exponential backoff kèm jitter, dead-letter queue (DLQ), checkpoint** và cơ chế đối soát để không mất dữ liệu.
- Phân biệt **idempotency**, `_id` ổn định, thứ tự event, optimistic concurrency/version, soft delete và nguy cơ tài liệu cũ xuất hiện trở lại.
- Chọn batch size theo số operations, số byte, thời gian gom batch, concurrency, bộ nhớ và sức khỏe cụm tìm kiếm; kiểm tra **refresh/near-real-time visibility**.
- Thiết kế bài kiểm thử integration/fault injection và quan sát pipeline tìm kiếm được đồng bộ từ MongoDB, Redis, Cassandra hoặc Neo4j.

## 1. Đặt vấn đề: 1 request thành công, 3 tài liệu thất bại

Module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** khảo sát ứng dụng Java truy cập các mô hình NoSQL: document (MongoDB), key-value (Redis), wide-column (Cassandra), graph (Neo4j); đồng thời đánh giá chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Trong chương **Kho tìm kiếm**, dữ liệu có thể được chuẩn hóa và sao chép sang một hệ tìm kiếm như **Elasticsearch** hoặc **OpenSearch** để phục vụ tìm kiếm toàn văn, lọc, xếp hạng và tổng hợp.

Ví dụ một công ty thương mại lưu hồ sơ sản phẩm trong MongoDB và lập chỉ mục chúng vào Elasticsearch:

~~~text
MongoDB (nguồn có thẩm quyền)
    |
    | ProductCreated / ProductUpdated / ProductDeleted
    v
Outbox hoặc CDC -> Message broker -> Java indexer
                                        |
                                        v
                                  Bulk API
                                        |
                         +--------------+--------------+
                         |              |              |
                         v              v              v
                      Product A      Product B       Product C
                      status 201     status 400      status 429
                      thành công     mapping lỗi     quá tải tạm
~~~

API tìm kiếm có thể trả **HTTP 200** cho bulk request và đồng thời cho biết **một hoặc nhiều item đã lỗi**. Nếu Java chỉ nhìn HTTP 200 rồi xác nhận offset Kafka hoặc đánh dấu cả batch hoàn thành, hai tài liệu B/C có thể **mất khỏi chỉ mục tìm kiếm** mà không có đường khôi phục.

> **Nguyên tắc cốt lõi:** một bulk request là **đơn vị truyền tải**, còn **đơn vị kiểm tra thành công và retry phải là từng operation/tài liệu**. Trạng thái của batch không thay thế trạng thái của từng phần tử.

### 1.1. Phân biệt ba loại dữ liệu và ba trách nhiệm

| Thành phần | Ví dụ | Trách nhiệm |
| --- | --- | --- |
| Source of truth | MongoDB Products, Cassandra device state, Neo4j graph | Quyết định nội dung và phiên bản hợp lệ |
| Search projection | `products-v3` trong Elasticsearch/OpenSearch | Phục vụ truy vấn nhanh và ranking, có thể trễ |
| Indexer/reconciliation pipeline | Java bulk worker + queue + DLQ | Đưa projection dần hội tụ, quan sát và sửa lỗi |

Trong kiến trúc này, kết quả tìm kiếm trễ **không tự chứng minh** bản ghi nguồn không tồn tại. Nếu một nghiệp vụ cần xác nhận thanh toán, quyền truy cập hoặc trạng thái thiết bị tức thời, phải hỏi nguồn có thẩm quyền theo consistency contract phù hợp.

### 1.2. Ví dụ yêu cầu

~~~text
Sự kiện nguồn:
  e-101  product p-01 version 7 -> ACTIVE
  e-102  product p-02 version 3 -> ACTIVE
  e-103  product p-03 version 12 -> DISABLED

Java Bulk Indexer:
  gửi 3 operations
  nhận 1 response HTTP
  phải xác định kết quả riêng cho e-101/e-102/e-103
~~~

Một consumer đúng đắn không nhất thiết retry tất cả, vì operation đã thành công có thể bị áp lại, hoặc thứ tự version có thể thay đổi giữa hai lần gửi.

## 2. Bulk API là gì, và không phải là gì?

### 2.1. Gộp operations để giảm overhead

Bulk API cho phép gửi nhiều thao tác dữ liệu trong một HTTP request, thay vì:

~~~text
POST /products/_doc/p-01    -> một round trip
POST /products/_doc/p-02    -> một round trip
POST /products/_doc/p-03    -> một round trip
...
~~~

thì gửi:

~~~http
POST /_bulk
Content-Type: application/x-ndjson

<chuỗi action lines và source lines>
~~~

Bulk giảm chi phí connection/HTTP/serialization và tận dụng xử lý theo batch, đặc biệt với luồng ghi nhiều tài liệu.

### 2.2. Không có all-or-nothing cho toàn batch

Một bulk có thể:

- Index A thành công.
- Tạo B thất bại vì mapping.
- Update C thất bại vì document không tồn tại.
- Index D thất bại do shard tạm quá tải.
- Delete E được chấp nhận.

Hệ thống **không rollback toàn batch** chỉ vì B hoặc C lỗi. Kết quả từng operation được trả trong `items`. Nếu HTTP request thất bại trước khi nhận body (mất kết nối/timeout), client có thể **không biết chính xác item nào đã được áp dụng**, cần idempotency/reconciliation.

### 2.3. Bulk và transaction của nguồn dữ liệu

Một MongoDB transaction có thể commit một sản phẩm và event outbox trong cùng nguồn. Điều đó **không làm** bulk request sau này thành cùng transaction. Tương tự:

- LWT ở Cassandra chỉ bảo vệ phạm vi điều kiện của Cassandra.
- Redis Lua có atomicity theo cơ chế Redis, không commit đồng bộ Elasticsearch.
- Neo4j managed transaction có thể retry callback, không nên gọi Bulk API làm ngoại tác trong callback rồi trông chờ rollback.

Chọn **at-least-once delivery + idempotent projection + reconciliation** là mô hình dễ vận hành hơn việc giả định có transaction xuyên kho.

### 2.4. Elasticsearch và OpenSearch

Hai hệ có Bulk API tương tự về **NDJSON, action, `items`, `errors`**, nhưng phiên bản, server distribution, Java client, data stream, quota, security plugin, mapping và một số tùy chọn có thể khác. Ví dụ trong bài mô tả **giao thức chung** và dùng **Elasticsearch Java API Client** ở đoạn riêng; không giả định có thể thay Java client mà không kiểm tra tương thích phiên bản.

## 3. NDJSON: định dạng chính xác quan trọng hơn vẻ đẹp JSON

### 3.1. Một action thường có một hoặc hai dòng

Bulk API dùng **newline-delimited JSON (NDJSON)**: mỗi dòng là một JSON object độc lập, phân cách bằng ký tự xuống dòng thật.

~~~text
{ "index":  { "_index": "products-v3", "_id": "shop-a|p-01" } }
{ "tenantId": "shop-a", "productId": "p-01", "name": "Bơm công nghiệp", "version": 7 }
{ "create": { "_index": "products-v3", "_id": "shop-a|p-02" } }
{ "tenantId": "shop-a", "productId": "p-02", "name": "Van khóa", "version": 1 }
{ "delete": { "_index": "products-v3", "_id": "shop-a|p-03" } }
{ "update": { "_index": "products-v3", "_id": "shop-a|p-04" } }
{ "doc": { "status": "ACTIVE" } }
~~~

Quy tắc:

- `index`, `create` có **metadata line + document source line**.
- `update` có **metadata line + update body line** (`doc`, `script`, `upsert` theo semantics).
- `delete` chỉ có **metadata line**.
- Mỗi dòng phải là JSON hợp lệ **trên một dòng**; không pretty-print một document trải nhiều dòng.
- **Dòng cuối của request phải kết thúc bằng newline**, kể cả khi operation cuối là `delete`.
- Dùng `Content-Type: application/x-ndjson` theo giao thức hỗ trợ của server.

### 3.2. Số dòng không bằng số operations

Với ví dụ trên: **4 operations**, nhưng **7 dòng NDJSON**. Nếu Java chia batch theo số dòng hoặc ghép sai action/source, dữ liệu có thể bị hiểu nhầm hoặc request trả lỗi parse.

Phải luôn giữ cấu trúc:

~~~text
Operation envelope:
  action (index/create/update/delete)
  target index/alias
  document ID
  optional routing/version/seq_no/primary_term
  optional source/update body
  stable event/operation ID phía Java
~~~

`eventId` phía Java không tự là `_id` của tài liệu. Một tài liệu sản phẩm có thể nhận nhiều event khác nhau và vẫn phải cập nhật cùng `_id="shop-a|p-01"`.

### 3.3. Ví dụ cURL trong môi trường test

Tạo một tệp `.ndjson` **ở môi trường thực hành riêng**:

~~~text
{"index":{"_index":"products-v3","_id":"shop-a|p-01"}}
{"tenantId":"shop-a","productId":"p-01","name":"Bơm công nghiệp","version":7}
{"index":{"_index":"products-v3","_id":"shop-a|p-02"}}
{"tenantId":"shop-a","productId":"p-02","name":"Van khóa","version":1}
~~~

Gửi (URI, TLS và thông tin xác thực được cấu hình theo môi trường):

~~~bash
curl -sS -X POST "https://search.example.test/_bulk?refresh=false" \
  -H "Content-Type: application/x-ndjson" \
  -H "Authorization: ApiKey ${SEARCH_API_KEY}" \
  --data-binary "@products.ndjson"
~~~

`--data-binary` giữ nguyên dấu xuống dòng; dùng `-d` với tệp có thể thay đổi newline làm request không hợp lệ. Không chạy ví dụ trên endpoint production khi chưa có tài khoản/test index được phép. Đừng đưa API key vào log hoặc lịch sử lệnh công khai.

### 3.4. Các lỗi định dạng thường gặp

| Lỗi | Hậu quả |
| --- | --- |
| Quên newline cuối cùng | Bulk request có thể không parse được |
| `pretty print` document thành nhiều dòng | Parser nhầm các dòng thành actions mới |
| `delete` kèm source line | Thao tác tiếp theo bị lệch |
| `update` không có body | Lỗi parse/validation |
| Escape JSON bằng nối chuỗi thủ công | Hỏng dữ liệu tiếng Việt, dấu quote, newline trong field |
| Trộn `_index` do user gửi tự do | Nguy cơ ghi sai index/tenant |
| Request quá lớn | HTTP 413 hoặc memory/network pressure |
| Gửi đồng thời quá nhiều bulk | Queue/shard write pressure và HTTP 429 |

Trong Java, ưu tiên serializer JSON/client chính thức; nếu tự dùng HTTP, serialize từng object JSON một cách đúng chuẩn rồi ghép bằng `\n`.

## 4. Các action và semantics khi bị gửi lại

### 4.1. Ma trận action

| Action | Ý nghĩa | Nếu lặp cùng request |
| --- | --- | --- |
| `index` | Tạo mới hoặc **thay thế toàn bộ document** cùng `_id` | Có thể ghi lại cùng source, nhưng timestamp/version có thể thay đổi; stale event có thể ghi đè mới |
| `create` | Chỉ tạo khi `_id` chưa tồn tại | Replay thường trả **409 conflict** nếu đã tạo trước |
| `update` | Partial update/script/upsert theo body | Script tăng đếm có thể chạy lặp, không idempotent |
| `delete` | Xóa document theo `_id` | Delete lần hai có thể trả **404 not_found**; xem semantics nghiệp vụ |

Đây là hành vi về **documents trong search index**, không phải chứng minh event đã xử lý đúng một lần. `index` giữ nguyên `_id` khi retry chỉ ngăn tạo **hai documents với hai ID khác nhau**; nó **không tự ngăn một event cũ overwrite event mới**.

### 4.2. `index` có thể gây mất phiên bản mới hơn

~~~text
Event v8: product p-01 name="Mẫu mới"
Event v7: product p-01 name="Mẫu cũ"

Nếu v8 index thành công trước, v7 index đến sau:
  cùng _id, ordinary index -> v7 có thể thay thế v8.
~~~

Để bảo vệ thứ tự nghiệp vụ cần:

1. Một source sequence/version tăng đáng tin.
2. **Version-aware indexing** theo khả năng API, hoặc serialize operations theo aggregate key.
3. Consumer có thể phát hiện stale event và bỏ qua một cách được kiểm chứng.
4. Reconciliation từ source of truth để sửa projection lệch.

Không dùng wall-clock tùy tiện từ nhiều producer làm version chuẩn.

### 4.3. `create` và xung đột 409

~~~text
{"create":{"_index":"products-v3","_id":"shop-a|p-01"}}
{"name":"Bơm công nghiệp"}
~~~

Nếu `_id` đã tồn tại, item có thể trả status **409** và `version_conflict_engine_exception`. Với event “chỉ tạo một lần”, có hai khả năng:

- **Replay cùng operation/payload:** duplicate có thể là kết quả chấp nhận được, sau khi đối soát ID/fingerprint/source.
- **Hai operation khác nhau dùng cùng ID:** conflict thực sự cần giải quyết hoặc sửa key strategy.

**Không coi mọi 409 là success** mà không kiểm tra event ID/payload/version.

### 4.4. `update` script có thể gây double effect

~~~text
{"update":{"_index":"products-v3","_id":"shop-a|p-01"}}
{"script":{"source":"ctx._source.views += params.delta","params":{"delta":1}}}
~~~

Nếu gửi lại vì timeout sau commit không rõ, `views` có thể tăng hai lần. Có thể dùng cơ chế idempotency/sequence riêng cho nghiệp vụ; đừng dùng search index làm nguồn duy nhất cho counter chính xác dưới replay.

`retry_on_conflict` trong action `update` giải quyết **một số race condition optimistic concurrency** tại server, **không giải quyết** việc cùng business operation bị phát lại sau network timeout.

### 4.5. `delete` và nguy cơ resurrection

~~~text
T1: ProductDeleted(p-01, version=10) -> document bị xóa.
T2: ProductUpdated(p-01, version=9) đến trễ.
T3: ordinary index lại document p-01 -> tài liệu xuất hiện trở lại!
~~~

Muốn ngăn stale resurrection, có thể dùng **logical tombstone/generation** ở pipeline projection, version-aware write và event ordering; chú ý version tombstone nội bộ của search engine có thời hạn lưu giữ trong một số cơ chế. Không mặc nhiên rằng external versioning của một physical delete sẽ chặn mọi stale event mãi mãi.

### 4.6. Data streams có quy tắc khác

Với Elasticsearch **data stream**, Bulk API thường chỉ hỗ trợ action **`create`** khi ghi trực tiếp vào data stream; muốn update/delete tài liệu hiện hữu phải nhắm đúng backing index theo quy tắc/version được hỗ trợ. Vì vậy không copy bulk `index`/`update` của bảng product thông thường sang data stream logs mà không đổi contract.

## 5. Response: nhìn HTTP 200 là chưa đủ

### 5.1. Response mẫu có partial failure

~~~json
{
  "took": 31,
  "errors": true,
  "items": [
    {
      "index": {
        "_index": "products-v3",
        "_id": "shop-a|p-01",
        "status": 201,
        "result": "created"
      }
    },
    {
      "index": {
        "_index": "products-v3",
        "_id": "shop-a|p-02",
        "status": 400,
        "error": {
          "type": "mapper_parsing_exception",
          "reason": "failed to parse field [price]"
        }
      }
    },
    {
      "index": {
        "_index": "products-v3",
        "_id": "shop-a|p-03",
        "status": 429,
        "error": {
          "type": "es_rejected_execution_exception",
          "reason": "rejected execution of indexing operation"
        }
      }
    }
  ]
}
~~~

Đây là **response minh họa**, tên exception và các field chi tiết có thể khác giữa Elasticsearch/OpenSearch phiên bản khác nhau.

Kết quả:

- `p-01`: thành công.
- `p-02`: lỗi nội dung/mapping; retry cùng payload thường không chữa được.
- `p-03`: bị quá tải/queue; có thể retry với backoff và ngân sách.
- **HTTP 200 + `errors: true`** là tình huống hợp lệ và rất quan trọng.

### 5.2. Ý nghĩa các trường

| Vị trí | Ý nghĩa |
| --- | --- |
| HTTP status | Trạng thái **toàn request ở tầng giao thức** |
| `took` | Thời gian xử lý phía server được báo, không bao gồm đầy đủ queue/network/client time |
| `errors` | Có ít nhất một bulk item lỗi hay không |
| `items[i]` | Kết quả **operation thứ i**, theo thứ tự gửi |
| `items[i].index/create/update/delete` | Loại action đã xử lý |
| `status` trong item | Trạng thái riêng của operation |
| `result` | Ví dụ `created`, `updated`, `deleted`, `noop`, `not_found` tùy action |
| `_id`, `_index` | ID và index mà server xử lý |
| `error.type`, `error.reason` | Phân loại/chẩn đoán lỗi để quyết định khắc phục |

Chú ý `result=noop` có thể là một kết quả xử lý hợp lệ cho một `update`, còn `delete` `not_found` thường đi kèm status khác. **Chấp nhận hay không** phụ thuộc domain contract, không chỉ tên trường.

### 5.3. Vị trí `items` và tương quan với inputs

Bulk API giữ thứ tự các **operation results** tương ứng thứ tự actions gửi. Nếu input:

~~~text
Index 0 -> operationId e-101 -> p-01
Index 1 -> operationId e-102 -> p-02
Index 2 -> operationId e-103 -> p-03
~~~

thì:

~~~text
items[0] -> e-101
items[1] -> e-102
items[2] -> e-103
~~~

Hãy giữ một danh sách `OperationEnvelope` **bất biến và theo đúng thứ tự** khi tạo bulk. Kiểm tra `items.size() == operations.size()` trước khi zip. Đừng dùng `_id` một mình làm khóa ánh xạ kết quả, vì **một bulk có thể chứa nhiều operations trên cùng `_id`** và cần phân biệt từng event.

### 5.4. Cờ `errors=false` không có nghĩa mọi thứ đã searchable ngay

Bulk write có thể được ACK nhưng kết quả **chưa hiện ra trong `_search`** vì near-real-time refresh chưa diễn ra. Mục 14 phân biệt **write acknowledgement** với **search visibility**. Không retry write chỉ vì search ngay lập tức chưa thấy document nếu thiếu kiểm tra refresh/consistency.

### 5.5. Có hai nhánh xử lý lớn

~~~mermaid
flowchart TB
    A[Java gửi batch] --> B{Nhận HTTP response với body hợp lệ?}
    B -->|Không| U[Unknown/whole-request failure; phân loại và đối soát]
    B -->|Có| C{Bulk request đã được server xử lý?}
    C -->|Không: 4xx/5xx ở tầng request| R[Kiểm tra request-level error, không đọc items mù quáng]
    C -->|Có| D[Đọc errors và toàn bộ items]
    D --> E[Map items theo index sang từng OperationEnvelope]
    E --> F[Success -> mark processed]
    E --> G[Permanent failure -> quarantine hoặc DLQ]
    E --> H[Retryable -> retry subset có cận]
    E --> I[Conflict -> version/fingerprint reconciliation]
~~~

**Không bao giờ coi tất cả item thành công chỉ vì đã có response HTTP.**

## 6. Phân loại từng item theo status và error

### 6.1. Ma trận xử lý thực hành

| Item status / tín hiệu | Nguyên nhân thường gặp | Hành động mặc định |
| --- | --- | --- |
| `200`, `201` thành công với `index/create/update` | Ghi được áp dụng | Mark success; đừng retry |
| `200` với `result=noop` | Cập nhật không làm thay đổi nội dung | Có thể success nếu domain cho phép |
| `200` delete thành công | Xóa được áp dụng | Success |
| `404` trên `update` | Document không tồn tại; thứ tự event/bảng chưa sẵn sàng | Kiểm tra nguồn và chính sách upsert/order; không retry vô hạn |
| `404` trên `delete` | Document đã vắng | Có thể coi desired-state success nếu xóa idempotent, ghi rõ contract |
| `400` mapper/validation | Sai kiểu dữ liệu, mapping/ingest pipeline | Quarantine/DLQ; sửa dữ liệu/schema trước retry |
| `401`/`403` tầng request hoặc item | Authentication/authorization | Dừng/alert; không backoff vô hạn |
| `409` version conflict / create duplicate | Điều kiện OCC/uniqueness không đạt | Đối soát version hoặc fingerprint; không coi mọi 409 là transient |
| `413` cả HTTP request | Payload quá lớn | Chia batch nhỏ; một document quá lớn phải sửa dữ liệu |
| `429` | Queue/indexing pressure/rejection | Retry **chỉ item lỗi** có backoff + jitter, giảm concurrency |
| `502`/`503`/`504` hoặc một số `5xx` | Node/shard/network tạm lỗi | Retry có giới hạn nếu có thể, xét outcome chưa rõ |
| HTTP timeout/connection lost, không có response | Không biết item nào đã được xử lý | Dùng stable IDs/versions, retry replay-safe hoặc reconcile |

Đây là **khung chính sách**, không phải bảng phân loại tuyệt đối cho mọi version/extension. Một status có thể đi kèm error cause đặc biệt; cần đọc `error.type`, `caused_by`, thông điệp đã được lọc thông tin nhạy cảm và trạng thái cluster.

### 6.2. `400` thường cần sửa gốc, không tăng số lần retry

Một mapping:

~~~json
{
  "properties": {
    "priceMinor": { "type": "long" },
    "createdAt": { "type": "date" },
    "tags": { "type": "keyword" }
  }
}
~~~

Một document lỗi:

~~~json
{
  "productId": "p-02",
  "priceMinor": "không xác định",
  "createdAt": "ngày hôm qua"
}
~~~

Nếu ingest mapping/pipeline không thể parse, gửi lại cùng payload mười nghìn lần chỉ tạo **poison message loop** và tải hệ thống. Cần:

1. Lưu error code/type, operation ID, source reference và schema version.
2. Chuyển document sang quarantine/DLQ.
3. Cảnh báo producer hoặc quy trình transform.
4. Sửa dữ liệu tại nguồn hoặc transformer và **replay có kiểm soát**.

Tránh tự động mở mapping thành `dynamic=true` ở production để che mọi lỗi dữ liệu; điều đó có thể dẫn đến mapping explosion, xung đột kiểu và chi phí tìm kiếm tăng.

### 6.3. `429` cần giảm áp lực chứ không nhân tải

Một batch trả:

~~~text
1000 items:
  860 success
  140 status=429
~~~

Consumer nên **mark 860 success và chỉ đưa 140 lỗi vào retry subset**. Việc gửi lại nguyên batch 1.000 tăng tải không cần thiết và có thể ghi lại những operations vốn đã thành công.

Chính sách retry có thể dùng:

\[
\text{delay}_n = \min(\text{maxDelay}, \text{base} \cdot 2^n)
\]

Sau đó thêm **jitter** và áp dụng **retry budget/deadline tổng**. Khi tỷ lệ reject tăng, giảm số bulk in-flight/batch size, cho phép queue tạo backpressure, thay vì tăng số worker để “bù” lỗi.

### 6.4. `409` là tín hiệu ra quyết định, không là retry mặc định

Ba trường hợp:

1. `create` gặp duplicate ID cùng event ID/payload: đã có thể áp dụng trước; **đối soát** rồi ghi nhận duplicate hợp lệ.
2. `create` gặp ID hiện hữu nhưng payload/tenant khác: **xung đột dữ liệu thật**.
3. `index`/`delete` dùng `if_seq_no`/`if_primary_term` hay version, gặp stale version: có thể **đúng là phải bỏ event cũ**, không phải thử lại với quyền ghi mạnh hơn.

**Không tự tăng `_version`, bỏ OCC hay tạo `_id` ngẫu nhiên mới** chỉ để biến 409 thành 201.

### 6.5. Lỗi whole-request khác lỗi từng item

HTTP 413, lỗi authentication, payload NDJSON sai hoặc cluster trả gateway error có thể **không có mảng `items` hợp lệ**. Không được chạy logic zip `items[i]` với input trên body lỗi bất kỳ.

Ví dụ:

~~~text
HTTP 413: batch quá lớn
  -> split batch theo bytes, giữ operation IDs

HTTP 400: parse_error của NDJSON
  -> fail builder/schema test, không retry nguyên nội dung mãi

HTTP timeout/transport failure:
  -> unknown outcome, đọc lại source/version hoặc replay-safe retry
~~~

### 6.6. Retry policy nên khai báo rõ ở cấp domain

Một outcome có thể được biểu diễn:

~~~java
enum Disposition {
    SUCCESS,
    RETRYABLE,
    CONFLICT_RECONCILE,
    PERMANENT_FAILURE,
    UNKNOWN
}
~~~

Đây là trạng thái **quy trình indexer**, không trùng hoàn toàn với HTTP status. `404 delete` có thể map thành `SUCCESS` khi mục tiêu là “không còn tài liệu”; `404 update` thường cần đọc nguồn, không tự map thành `SUCCESS`.

## 7. Cách thiết kế `OperationEnvelope` để không mất tương quan

### 7.1. Không chỉ lưu document JSON

Một envelope hữu ích:

~~~java
record IndexCommand(
        String eventId,
        String tenantId,
        String documentId,
        String targetAlias,
        long sourceVersion,
        String operationType,
        String payloadHash,
        String jsonSource) {}
~~~

`sourceVersion` phải đến từ **nguồn cấp version có quy tắc** (transaction counter, sequence của aggregate, offset phù hợp theo key, v.v.). Không lấy timestamp local của indexer làm version và giả định thứ tự toàn cầu giữa nhiều consumer.

`targetAlias` cũng không nên lấy tùy ý từ input không tin cậy; server chọn từ cấu hình và mapping tenant được phép, rồi xác minh quyền ghi.

### 7.2. Batch phải bảo toàn thứ tự metadata

~~~text
batch:
  0 -> (event=e-101, id=shop-a|p-01, version=7)
  1 -> (event=e-102, id=shop-a|p-02, version=3)
  2 -> (event=e-103, id=shop-a|p-03, version=12)

response.items:
  0 -> index status=201
  1 -> index status=400
  2 -> index status=429
~~~

Java thực hiện `zip` theo index của **bản immutable batch đã gửi**. Nếu response có ít/nhiều item khác số đã gửi, hoặc action type/ID không khớp, đó là **protocol/correlation failure** cần fail closed và đối soát; không tự ý gán kết quả của item 1 cho item 2.

### 7.3. Vì sao map theo `_id` có thể sai?

~~~text
Operation 0: index p-01 version=7
Operation 1: index p-01 version=8
~~~

Hai operations có cùng `_id` nhưng là **hai event khác nhau**. Một `Map<_id, status>` sẽ ghi đè mất một kết quả. Với search projection đúng, nên tránh batch có nhiều update cùng document nếu có thể, hoặc đảm bảo event version và thứ tự thật; nhưng trong mọi trường hợp cần tương quan theo **vị trí operation/event ID**, không theo `_id` đơn lẻ.

### 7.4. Logging an toàn

Log:

~~~text
eventId=e-102
targetAlias=products-write
operation=index
status=400
errorType=mapper_parsing_exception
schemaVersion=3
batchId=b-117
attempt=1
~~~

Không log nguyên `_source` nếu chứa email, địa chỉ, số điện thoại, token, giá trị thanh toán nhạy cảm; `error.reason` đôi khi có thể chứa giá trị dữ liệu bị lỗi. Cần lọc/scrub thông tin và giới hạn độ dài trước khi gửi log/metric.

## 8. Java: sử dụng Elasticsearch Java API Client để bulk index

### 8.1. Phạm vi ví dụ

Đoạn này dùng package **`co.elastic.clients.elasticsearch.*`** của Elasticsearch Java API Client hiện đại. Nó **không phải** là ví dụ dùng thư viện OpenSearch Java client: cú pháp và class có thể khác. Kiểm tra tương thích **server/client version** và dependency BOM trong dự án thực tế.

Giả sử dependency/client đã được cấu hình, `ElasticsearchClient` được tạo và quản lý lâu sống bởi ứng dụng, có TLS/auth/API key phù hợp. Không mở một client/connection pool mới mỗi batch.

### 8.2. DTO, immutable input và `BulkRequest`

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.BulkRequest;
import co.elastic.clients.elasticsearch.core.BulkResponse;
import co.elastic.clients.elasticsearch.core.bulk.BulkResponseItem;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record ProductSearchDoc(
        String tenantId,
        String productId,
        String name,
        long version) {}

record BulkInput(
        String eventId,
        String documentId,
        ProductSearchDoc document) {}

record BulkItemOutcome(
        BulkInput input,
        int status,
        String errorType,
        String errorReason) {
    boolean success() {
        return status >= 200 && status < 300;
    }
}

final class ProductBulkRepository {
    private final ElasticsearchClient client;
    private final String writeAlias;

    ProductBulkRepository(
            ElasticsearchClient client, String writeAlias) {
        this.client = Objects.requireNonNull(client);
        this.writeAlias = Objects.requireNonNull(writeAlias);
    }

    List<BulkItemOutcome> indexBatch(
            List<BulkInput> input) throws IOException {
        if (input == null || input.isEmpty()) {
            return List.of();
        }

        List<BulkInput> submitted = List.copyOf(input);
        BulkRequest.Builder builder = new BulkRequest.Builder();

        for (BulkInput command : submitted) {
            Objects.requireNonNull(command);
            Objects.requireNonNull(command.document());
            builder.operations(op -> op.index(idx -> idx
                .index(writeAlias)
                .id(command.documentId())
                .document(command.document())));
        }

        BulkResponse response = client.bulk(builder.build());
        if (response.items().size() != submitted.size()) {
            throw new IllegalStateException(
                "Bulk response has unexpected item count");
        }

        List<BulkItemOutcome> outcomes = new ArrayList<>();
        for (int i = 0; i < submitted.size(); i++) {
            BulkResponseItem item = response.items().get(i);
            String type = item.error() == null
                    ? null : item.error().type();
            String reason = item.error() == null
                    ? null : item.error().reason();

            if (!Objects.equals(
                    item.id(), submitted.get(i).documentId())) {
                throw new IllegalStateException(
                    "Bulk response item ID mismatch");
            }

            outcomes.add(new BulkItemOutcome(
                submitted.get(i), item.status(), type, reason));
        }
        return List.copyOf(outcomes);
    }
}
~~~

**Các giả định và giới hạn của ví dụ:**

1. Đây là phương thức đồng bộ minh họa **một batch đã giới hạn**, chưa phải worker có retry, checkpoint, size limit và version-aware ordering hoàn chỉnh.
2. `response.items()` được kiểm tra **cho tất cả input**, bất kể `response.errors()` là `true` hay `false`. Với item status 4xx/5xx, caller phải phân loại; code này **không tự coi batch thành công**.
3. Nếu `client.bulk(...)` ném exception hoặc response không hợp lệ, **không có danh sách kết quả tin cậy**; phải xử lý whole-request failure/unknown outcome ở tầng cao hơn.
4. `index` dùng `_id` cố định, nhưng **chưa bảo vệ stale event overwrite**. Mục 12 sẽ đề xuất chính sách version.
5. `record ProductSearchDoc` có thể được JSON mapper của client serialize; với mapper tùy chỉnh hoặc phiên bản thư viện khác, test serialization.
6. Không nên serialize một batch hàng triệu items trong bộ nhớ; phải chia đầu vào trước.

### 8.3. Kiểm tra `errors` và nhóm item

API cung cấp:

~~~java
BulkResponse response = client.bulk(request);

if (response.errors()) {
    for (BulkResponseItem item : response.items()) {
        if (item.error() != null) {
            // Ghi nhận item thất bại, không tự retry mọi thứ.
        }
    }
}
~~~

`errors` hữu ích làm cờ kiểm tra nhanh. Nhưng một worker cần **biết từng input nào tương ứng với từng item**, kể cả success, vì chỉ sau đó mới ghi checkpoint/ack đúng.

### 8.4. Không phải mọi status 2xx đều chứng minh kết quả cuối đúng nghiệp vụ

Một `index` phiên bản 7 có thể trả 200 sau khi đã overwrite document phiên bản 8 nếu không có kiểm soát thứ tự. Do đó:

~~~text
transport success     != projection latest version
document write ack    != immediately searchable
one bulk succeeded    != source of truth synced in all read models
~~~

Thực hiện **version-aware indexing và reconciliation** thay vì coi cờ `success()` trong ví dụ là bằng chứng toàn pipeline chính xác.

## 9. BulkIngester: gom batch tự động và giới hạn tải

### 9.1. Khi nào dùng helper?

Elasticsearch Java API Client cung cấp `BulkIngester` để:

- Gom một số operations tối đa trước khi flush.
- Gom theo số bytes nếu cấu hình.
- Flush theo khoảng thời gian (khi có cấu hình).
- Giới hạn số bulk requests chạy đồng thời.
- Gọi listener trước/sau bulk để nhận response/failure.
- Gắn **context** với mỗi item, giúp correlate errors.

Đây là lựa chọn thuận tiện hơn việc mỗi message tự gọi `client.bulk()`.

### 9.2. Ví dụ listener theo event ID

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._helpers.bulk.BulkIngester;
import co.elastic.clients.elasticsearch._helpers.bulk.BulkListener;
import co.elastic.clients.elasticsearch.core.BulkRequest;
import co.elastic.clients.elasticsearch.core.BulkResponse;
import co.elastic.clients.elasticsearch.core.bulk.BulkResponseItem;
import java.util.List;
import java.util.concurrent.TimeUnit;

BulkListener<String> listener = new BulkListener<>() {
    @Override
    public void beforeBulk(
            long executionId,
            BulkRequest request,
            List<String> contexts) {
        // contexts[i] tương ứng operation thứ i.
    }

    @Override
    public void afterBulk(
            long executionId,
            BulkRequest request,
            List<String> contexts,
            BulkResponse response) {
        if (response.items().size() != contexts.size()) {
            throw new IllegalStateException(
                "Unexpected number of bulk result items");
        }
        for (int i = 0; i < contexts.size(); i++) {
            BulkResponseItem item = response.items().get(i);
            recordResultForCoordinator(
                contexts.get(i), item.status(), item.error());
        }
    }

    @Override
    public void afterBulk(
            long executionId,
            BulkRequest request,
            List<String> contexts,
            Throwable failure) {
        for (String eventId : contexts) {
            recordUnknownOutcome(eventId, failure);
        }
    }
};

BulkIngester<String> ingester = BulkIngester.of(b -> b
    .client(client)
    .maxOperations(500)
    .flushInterval(1, TimeUnit.SECONDS)
    .listener(listener));
~~~

`recordResultForCoordinator` và `recordUnknownOutcome` là **các helper cần tự hiện thực**, không phải method có sẵn. Listener cần tránh blocking dài và phải đẩy outcome đến một coordinator/queue bền vững; một callback chỉ ghi log **chưa** phải hệ xử lý retry đáng tin.

Các API cụ thể (`BulkIngester` builder, các tham số bytes/concurrency) phụ thuộc version. Ví dụ giữ lại những method phổ biến và không ngầm khẳng định default/bounds cố định cho mọi bản phát hành.

### 9.3. Đưa operation kèm context

~~~java
ingester.add(op -> op.index(idx -> idx
        .index("products-write")
        .id("shop-a|p-01")
        .document(new ProductSearchDoc(
                "shop-a", "p-01", "Bơm", 7))),
        "event-e-101");
~~~

`event-e-101` là context để correlate, không tự xuất hiện trong document/index nếu bạn không ghi nó vào `_source`.

### 9.4. Shutdown và flush có bảo đảm gì?

~~~java
ingester.close();
~~~

Việc đóng helper giúp flush/chờ các operations chưa gửi theo contract của thư viện. Tuy nhiên:

- Nó **không biến** các item lỗi trong response thành success.
- Nó không tự durable nếu process crash khi operations đang nằm trong RAM.
- Nó không thay thế offset checkpoint theo source event.
- Nó không tạo atomic commit giữa Kafka và Elasticsearch.

Nếu sử dụng helper, listener và coordinator phải xác định item nào đã thành công, thất bại vĩnh viễn, retryable hoặc unknown trước khi quyết định commit nguồn.

### 9.5. Khi nào nên tự xây batch coordinator?

Khi cần giữ chặt:

- Thứ tự version theo document ID.
- Kiểm soát offset per Kafka partition, không vượt quá event chưa xử lý.
- Durable retry queue và DLQ.
- Batching theo nhiều tenant/index có quotas khác nhau.
- Mỗi operation có deadline và trạng thái audit.
- Backpressure theo tải thực tế của cluster.

Khi đó có thể vẫn dùng `BulkIngester` làm transport, nhưng lớp quản lý trạng thái/chính sách retry cần được thiết kế riêng.

## 10. Tái thử theo subset và ngân sách thất bại

### 10.1. Không retry cả batch khi có partial failure

Giả sử:

~~~text
Bulk #117 (10 operations):
  0 success
  1 success
  2 mapping error 400
  3 success
  4 overloaded 429
  5 success
  6 version conflict 409
  7 success
  8 overloaded 429
  9 success
~~~

Quy trình:

~~~text
0,1,3,5,7,9 -> mark success
2           -> DLQ/quarantine + alert schema/source
6           -> compare source version/fingerprint, resolve
4,8         -> retry queue; backoff with jitter
~~~

Chỉ sau khi mỗi event có **outcome theo policy** (success, resolved conflict, terminal quarantined, hoặc retry persisted) mới xét khả năng ghi checkpoint nguồn. Tùy business, gửi DLQ có thể cho phép tiếp tục stream nhưng phải đảm bảo **không mất trách nhiệm sửa dữ liệu lỗi**.

### 10.2. Phân loại lỗi có thể viết thành hàm thuần

~~~java
enum Disposition {
    SUCCESS,
    RETRYABLE,
    CONFLICT,
    PERMANENT
}

final class BulkErrorClassifier {
    static Disposition classify(
            String action, int status, String errorType) {
        if (status >= 200 && status < 300) {
            return Disposition.SUCCESS;
        }
        if (status == 404 && "delete".equals(action)) {
            // Chỉ đúng nếu contract là desired state: không còn doc.
            return Disposition.SUCCESS;
        }
        if (status == 409) {
            return Disposition.CONFLICT;
        }
        if (status == 429 || status == 502
                || status == 503 || status == 504) {
            return Disposition.RETRYABLE;
        }
        if (status >= 500) {
            // Còn phải xét errorType và cluster state thực tế.
            return Disposition.RETRYABLE;
        }
        return Disposition.PERMANENT;
    }
}
~~~

Hàm là **policy skeleton**, không phải danh sách đầy đủ cho mọi service/version. `errorType` được đưa vào signature để có thể mở rộng phân loại theo mã cụ thể; bản đơn giản trên chưa tận dụng nó. Với status 404 update, có thể cần điều tra event ordering; với status 400 do index chưa sẵn sàng/mapping migration, policy cũng có thể thay đổi theo bối cảnh. Không tự retry mọi lỗi 5xx mãi.

### 10.3. Bảo vệ retry budget

~~~java
record RetryContext(
        int attempt,
        long firstSeenEpochMillis,
        long nextEligibleEpochMillis) {}
~~~

Chính sách ví dụ:

- `maxAttempts=6` (tính cả lần đầu, điều chỉnh theo SLO).
- `maxAge=15 minutes` cho retry tạm, riêng migration có thể dài hơn.
- `baseDelay=200 ms`, `cap=30 seconds`, thêm full jitter.
- Không mở hơn N bulk đồng thời per index/tenant.
- Sau khi hết budget, chuyển sang **DLQ/quarantine bền vững**, không xóa silently.

### 10.4. Full-jitter backoff

~~~java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

static Duration nextDelay(int retryNumber) {
    if (retryNumber < 1) {
        throw new IllegalArgumentException("retryNumber must be >= 1");
    }
    long baseMillis = 200;
    int exponent = Math.min(retryNumber - 1, 15);
    long ceiling = Math.min(
            30_000L,
            baseMillis * (1L << exponent));

    long jitterMillis = ThreadLocalRandom.current()
            .nextLong(ceiling + 1);
    return Duration.ofMillis(jitterMillis);
}
~~~

Hàm minh họa tính delay cục bộ. Worker không nên `Thread.sleep` ngay trên network callback hoặc pool xử lý event tốc độ cao; dùng scheduler/delayed queue với số work items hữu hạn. Nếu server trả hướng dẫn retry phù hợp, xem xét nhưng không vượt application retry/deadline policy.

### 10.5. Không retry vô hạn trên `mapper_parsing_exception`

Đối với lỗi mapping, cách xử lý đúng thường là:

~~~text
mark PERMANENT (với payload hiện tại)
  -> lưu event pointer + reason đã lọc
  -> cảnh báo schema mismatch
  -> sửa mapping/transformer/source
  -> replay có version/cursor
~~~

`PERMANENT` nghĩa là **không retry nguyên payload tự động**; không có nghĩa dữ liệu nên bị xóa khỏi nguồn hoặc bỏ qua vĩnh viễn.

## 11. Không nhận được response: unknown outcome

### 11.1. Điều gì có thể xảy ra khi timeout?

~~~mermaid
sequenceDiagram
    participant J as Java bulk worker
    participant G as Gateway/Coordinator
    participant S as Search primary shards
    J->>G: POST /_bulk
    G->>S: item A, B, C
    S-->>G: A success, B success, C rejected
    G--xJ: Response bị mất
    Note over J: Không biết item nào đã ghi
~~~

Nếu client thấy `SocketTimeoutException`, không thể kết luận **0 documents** đã được xử lý. Một bulk bị gửi lại toàn bộ với ordinary `index` có thể gây stale overwrite; một bulk chứa `update` tăng counter có thể gây tác động kép.

### 11.2. Cách xử lý theo loại operation

| Loại command | Khả năng replay | Bảo vệ cần có |
| --- | --- | --- |
| `index` toàn document với `_id` ổn định, không có writer cạnh tranh | Có thể chấp nhận khi cùng payload/version | Định danh ổn định, kiểm tra ordering khi thực tế có concurrency |
| `index` khi event cũ có thể đến sau | Không an toàn chỉ với `_id` | Version/sequence guard, source reconciliation |
| `create` cùng `_id` | Retry có thể trả 409 | Đối soát existing document/receipt/payload hash |
| `update` script tăng giảm | Có nguy cơ lặp tác động | Operation ID/dedup ở nguồn, hoặc đổi sang deterministic full state |
| `delete` idempotent desired-state | Thường có thể replay theo contract | Chống stale event tạo lại sau delete |

### 11.3. Đối soát bằng source of truth

Nếu trạng thái của `p-01` chưa rõ:

1. Tra **MongoDB authoritative** bằng khóa `(tenant, productId)`.
2. Lấy **version hiện tại** và payload canonical để index.
3. So với version/generation/receipt trong search projection nếu có.
4. Áp document hiện tại theo version-aware strategy, thay vì đoán trạng thái một lần gửi.
5. Nếu source đã delete, áp deletion/tombstone theo chính sách version/retention.

Một `GET /index/_doc/id` sau timeout có thể kiểm tra hiện trạng search store, nhưng nếu có writer khác chạy đồng thời, thấy document không chứng minh **chính operation vừa gửi** thành công; phải xét version/event ID.

### 11.4. Giao thức at-least-once và trách nhiệm idempotency

Với Kafka, outbox hoặc message queue, thực tế thường là:

~~~text
Source event có thể được giao lại.
Bulk có thể thành công một phần.
Transport response có thể mất.
Indexer process có thể crash trước khi ack source.
~~~

Đó là lý do **at-least-once + dedup/version-aware projection** thường thực tế hơn lời hứa exactly-once end-to-end khi không có transaction xuyên hệ.

## 12. Kiểm soát version, thứ tự và conflict theo tài liệu

### 12.1. Document ID có tính xác định

Với product:

~~~text
documentId = tenantId + "|" + productId
~~~

Điều kiện:

- `tenantId` là phạm vi tin cậy, không lấy tự do từ client.
- Escape/encode separator để tránh va chạm.
- Cùng một aggregate luôn ra cùng ID.
- Có chính sách khi entity chuyển tenant hoặc đổi business key.
- Không gắn `eventId` làm `_id` nếu mục tiêu là **một document hiện trạng**.

Đối với event log/search timeline, mỗi event có một document riêng thì `_id=eventId` lại có thể phù hợp.

### 12.2. `if_seq_no` và `if_primary_term`

Elasticsearch có **optimistic concurrency control (OCC)** theo `_seq_no` và `_primary_term` của document. Một bulk `index`/`delete` có thể mang điều kiện:

~~~text
{"index":{
  "_index":"products-v3",
  "_id":"shop-a|p-01",
  "if_seq_no":12,
  "if_primary_term":3
}}
{"tenantId":"shop-a","productId":"p-01","name":"Mẫu mới"}
~~~

Metadata được pretty-print ở đây **chỉ để dễ đọc**; khi gửi NDJSON thực, toàn bộ action metadata phải trên **một dòng**.

Điều kiện trên phát hiện document đã bị thay đổi kể từ lần đọc lấy `_seq_no`/`_primary_term`. Nó hữu ích khi ứng dụng đọc trước, rồi cập nhật theo OCC, nhưng **không tự so sánh version nguồn MongoDB** nếu app không gắn logic nghiệp vụ.

### 12.3. External versioning

Trong các phiên bản Elasticsearch/OpenSearch hỗ trợ, metadata Bulk `index`/`delete` có thể mang external version và `version_type` theo quy tắc engine:

~~~text
{"index":{"_index":"products-v3","_id":"shop-a|p-01","version":8,"version_type":"external"}}
{"tenantId":"shop-a","productId":"p-01","name":"Mẫu mới","sourceVersion":8}
~~~

Với kiểu external version thông dụng, chỉ một version **cao hơn** version đã lưu mới được áp dụng; event v7 đến sau v8 có thể nhận 409. Cần hiểu:

- Version phải tăng đơn điệu **theo cùng document/aggregate**.
- Version 0, missing version, tái sử dụng sau restore hoặc đổi nguồn version đều có thể phá logic.
- `external_gte` (nếu dùng) có thể cho phép **version bằng nhau** và vì vậy có nguy cơ overwrite bằng payload khác nếu version không bảo đảm duy nhất/mang cùng nội dung.
- Cơ chế retention tombstone khi xóa ảnh hưởng khả năng chống stale resurrection lâu dài.
- Data streams, index API và server/version khác nhau có ràng buộc riêng; test trên bản triển khai.

Không bật external versioning chỉ để “cho hết conflict” mà chưa có **source sequence** đáng tin.

### 12.4. Thứ tự theo aggregate

Một thiết kế tốt:

~~~text
Kafka partition key = tenantId + ":" + productId
     |
     v
Event v7 -> v8 -> v9 theo thứ tự trong partition
     |
     v
Worker có tối đa một in-flight mutation cho cùng aggregate
     |
     v
Bulk gửi nhiều aggregate khác nhau song song
~~~

**Nhưng** source queue có thứ tự chưa đủ nếu:

- Consumer có nhiều bulk in-flight và bulk sau hoàn tất trước bulk trước.
- Retry của bulk cũ đến sau lần ghi mới.
- Hai pipeline/migration cùng ghi một alias.
- Event nguồn không thực sự tăng version.

Chọn giới hạn concurrency per key và bảo vệ bằng version tại sink để có nhiều lớp an toàn.

### 12.5. Tại sao 409 có thể là tín hiệu tích cực?

~~~text
Source version v9 đã được index.
Retry event v8 -> external version conflict 409.
~~~

Nếu đã kiểm tra source projection v9 hoặc version >= v8 và cùng entity, v8 **có thể được coi là stale/superseded** theo business policy, không cần retry cho tới khi thắng. Nhưng cần log đây là `STALE_SKIPPED`/`SUPERSEDED`, không báo “v8 đã index thành công”. Với create duplicate, cần xác minh fingerprint.

### 12.6. Xóa và giữ tombstone logic

Nếu source xóa `product p-01` ở v10, một cách thiết kế là lập chỉ mục tombstone document:

~~~json
{
  "tenantId": "shop-a",
  "productId": "p-01",
  "sourceVersion": 10,
  "deleted": true,
  "deletedAt": "2026-11-29T10:00:00Z"
}
~~~

Search query mặc định phải **lọc `deleted=false`** hoặc không đưa tombstone vào search index phục vụ người dùng. Đây chỉ là một lựa chọn; nó bảo vệ version/generation tại projection nhưng vẫn lưu một tài liệu logic. Nếu phải xóa dữ liệu nhạy cảm theo retention/privacy, giữ lại mọi field trong tombstone là không phù hợp; chỉ lưu metadata tối thiểu ở kho kiểm soát phù hợp hoặc chọn cơ chế version/ledger khác.

Tombstone logic không thay chính sách xóa vật lý, backup, index lifecycle hoặc quyền riêng tư.

## 13. Tối ưu batch size, bytes, concurrency và backpressure

### 13.1. Không có batch size tối ưu cho mọi cluster

Một bulk 100 operations có thể chỉ 100 KB hoặc 80 MB tùy kích thước document. Một bulk chứa một document rất lớn có thể gây lỗi dù chỉ có 1 item.

Các biến cần xét:

| Biến | Nếu quá thấp | Nếu quá cao |
| --- | --- | --- |
| `maxOperations` | Nhiều round trips, overhead | Response lớn, thời gian chờ lâu, nhiều lỗi chung |
| `maxBytes` | Khó khai thác băng thông | 413, heap/GC và memory pressure |
| `flushInterval` | Gửi batch nhỏ quá thường xuyên | Độ trễ index cao |
| `maxInFlightBulks` | Ít throughput | Indexing pressure, 429, queue bão hòa |
| `maxRetryAttempts` | Dễ thất bại với lỗi ngắn | Retry storm và poison loop |
| Queue memory | Backpressure sớm | OOM khi downstream chậm |

Một cấu hình **khởi điểm để benchmark**, không phải giá trị khuyến nghị cố định:

~~~text
maxOperations = 500
maxBytes = 5 MiB
flushInterval = 1 second
maxInFlightBulks = 2
retryMaxAttempts = 6
retryDelay = exponential with full jitter
~~~

Phải đo trên kích thước document, ingest pipeline, shard/replica, ổ đĩa, indexing rate và search traffic thực. Giới hạn HTTP request size phía server/gateway có thể thấp hơn hoặc khác theo cấu hình; đừng trông chờ một ngưỡng duy nhất cho mọi deployment.

### 13.2. Cách chia batch theo số operations và bytes

Một thuật toán:

~~~text
batch = []
batchBytes = 0

for each OperationEnvelope:
  serializedBytes = measureNDJSON(actionLine + sourceLine)
  if serializedBytes > hardMaxBytes:
      quarantine oversize document
      continue

  if batch not empty and
      (batch.size == maxOperations
       or batchBytes + serializedBytes > maxBytes):
      flush(batch)
      batch = []
      batchBytes = 0

  append operation to batch
  batchBytes += serializedBytes

flush remaining batch
~~~

Đếm **byte UTF-8 sau serialization**, không chỉ `String.length()` của Java (UTF-16 code units). Tính cả action metadata, newline và overhead; giữ headroom dưới giới hạn gateway/server.

### 13.3. Bounded queues và backpressure

~~~text
Kafka/Event source
       |
       v
Bounded intake queue (capacity 10k events)
       |
       v
Batcher max 500 items / 5 MiB
       |
       v
Semaphore: max 2 in-flight bulks
       |
       +------> Search cluster
       |
       +------> Retry delay queue (bounded/durable)
       |
       +------> DLQ (durable)
~~~

Nếu cluster chậm, producer/consumer phải **giảm tốc độ lấy mới hoặc ghi queue bền vững**, không tiếp tục tạo futures vô hạn rồi làm cạn heap. Số 10k, 500, 5 MiB và 2 chỉ là ví dụ có thể đo chỉnh.

### 13.4. Không chỉ tăng thread pool khi bị 429

Khi `429` tăng:

1. Giảm in-flight bulk concurrency.
2. Kiểm tra hot shards/indexing pressure.
3. Kiểm tra ingest pipeline tốn CPU và disk/merge backlog.
4. Giảm size/ops nếu request quá dài.
5. Bật retry theo lỗi item với jitter, có budget.
6. Tạm hãm nguồn nạp theo khả năng chịu tải.

Tăng số worker thường làm 429 trầm trọng hơn nếu nút nghẽn nằm trong cluster.

### 13.5. Chọn index alias và shard phân tải

Một alias/index có thể ghi tới nhiều primary shards, nhưng cùng `_routing`/ID nóng có thể tạo tải lệch. Đừng tự đổi routing của document sau khi đã index mà không hiểu **cách định vị document** lúc update/delete; có thể tạo bản trùng logic hoặc không tìm được document cũ khi dùng routing không nhất quán.

Shard count, replica count và mapping cũng ảnh hưởng ingestion; tối ưu nên dựa trên metric, không “càng nhiều shards càng nhanh”.

## 14. `refresh`: ghi thành công chưa chắc tìm thấy ngay

### 14.1. Near-real-time search

Search engine thường có sự khác biệt giữa:

1. **Index operation accepted/acknowledged**.
2. **Document có thể thấy qua realtime GET (theo API/thiết kế)**.
3. **Document xuất hiện trong search query sau refresh**.

Một bulk trả success và ngay sau đó `_search` chưa thấy `p-01` **không chứng minh Bulk API mất dữ liệu**.

### 14.2. Các giá trị `refresh` thường gặp

| Tùy chọn | Ý nghĩa | Đánh đổi |
| --- | --- | --- |
| `refresh=false` (thường mặc định) | Không bắt buộc refresh ngay bởi request | Throughput tốt; search visibility trễ |
| `refresh=wait_for` | Chờ refresh phù hợp khiến mutation có thể search được | Tăng response latency; có điều kiện phụ thuộc refresh interval |
| `refresh=true` | Yêu cầu refresh các shards liên quan | Dễ tạo nhiều segments nhỏ; đắt khi gọi thường xuyên |

`refresh=wait_for` không tự ép refresh tức thì như `true`; nếu refresh tự động bị tắt hoặc đang bị trì hoãn, thời gian chờ có thể tăng và phụ thuộc cấu hình, timeout/refresh listeners.

### 14.3. Không bật `refresh=true` cho mọi bulk throughput cao

Việc refresh rất thường xuyên có thể làm tăng segment churn, merge pressure và chi phí search/indexing. Với pipeline đồng bộ bất đồng bộ, thường để refresh policy mặc định hoặc có refresh interval phù hợp SLO.

Nếu một bài kiểm thử cần bảo đảm search visibility, có thể chọn `refresh=wait_for` **ở request test có kiểm soát**, không tự áp dụng cấu hình đó lên mọi workload production.

### 14.4. ACK, độ bền và replica khác search visibility

`wait_for_active_shards`, replica availability, translog/durability settings và sự cố shard là các mối quan tâm **khác** refresh. Đừng suy:

~~~text
refresh=wait_for => mọi replica đã đồng bộ mọi thứ
~~~

hoặc:

~~~text
HTTP 200 => mọi downstream Redis/Neo4j/Cassandra đã cập nhật
~~~

Mỗi tầng có acknowledgment, visibility và durability contract riêng; hãy công bố rõ chúng trong hệ thống.

## 15. Mapping, ingest pipelines và lỗi dữ liệu cần phát hiện sớm

### 15.1. Mapping không phải chỉ là chuyện query

Ví dụ index mapping:

~~~json
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "tenantId": { "type": "keyword" },
      "productId": { "type": "keyword" },
      "name": { "type": "text" },
      "status": { "type": "keyword" },
      "priceMinor": { "type": "long" },
      "sourceVersion": { "type": "long" },
      "updatedAt": { "type": "date" }
    }
  }
}
~~~

Với `dynamic: strict`, một field mới không khai báo có thể khiến document bị từ chối thay vì lặng lẽ tạo mapping. Đó là **bảo vệ schema**, nhưng cũng đòi quy trình migration khi producer thêm field.

### 15.2. Các lỗi item có thể do nhiều tầng

- JSON không hợp lệ.
- Field sai kiểu (`long` nhận chuỗi không parse được).
- Ngày giờ sai format.
- Field name không hợp lệ hoặc không nằm trong mapping strict.
- Document vượt giới hạn nội bộ/quota.
- Ingest pipeline processor ném lỗi hoặc thiếu field bắt buộc.
- `script_exception` khi `update` script sai hoặc gặp type bất ngờ.
- `version_conflict_engine_exception` từ optimistic concurrency.
- Shard indexing rejection do pressure.

Không gộp tất cả thành `INDEX_FAILED` rồi retry chung; ghi **error class, schema version, pipeline version** và hành động khắc phục phù hợp.

### 15.3. Test mapping trước bulk lớn

Một đường triển khai có thể:

1. Tạo index/template test với mapping version mới.
2. Chạy mẫu documents thường và **edge cases** (unicode, null, array, nested, timestamp, số cực lớn).
3. Chạy ingest pipeline test/simulate nếu hệ hỗ trợ.
4. Bulk 100 tài liệu đại diện, kiểm từng item.
5. Phát hiện document bị từ chối và sửa transformer/schema.
6. Sau đó mới backfill dataset lớn, có checkpoint và rollback plan.

Không dùng production bulk 10 triệu bản ghi như cách đầu tiên để khám phá schema mismatch.

### 15.4. DLQ cần lưu thông tin gì?

~~~json
{
  "eventId": "e-102",
  "tenantIdHash": "safe-tenant-ref",
  "documentKey": "safe-id-ref",
  "sourceVersion": 3,
  "targetAlias": "products-write",
  "operation": "index",
  "schemaVersion": 4,
  "errorType": "mapper_parsing_exception",
  "retryAttempts": 1,
  "sourcePointer": "outbox/e-102"
}
~~~

Đây là schema minh họa; cần có đường từ `sourcePointer` để lấy lại payload được cấp quyền sau khi sửa lỗi. Không đưa toàn bộ dữ liệu nhạy cảm vào DLQ mà không có chính sách mã hóa, access control, retention, xóa và audit.

### 15.5. DLQ không phải bãi rác không ai kiểm tra

DLQ cần:

- Metrics theo error type/index/transformer version.
- Owner và SLA xử lý poison documents.
- Re-drive tool có quyền hạn và rate limit.
- Fingerprint/idempotency để replay an toàn.
- Tránh replay dữ liệu cũ ghi đè version mới.
- Chính sách dừng nếu lỗi schema hàng loạt.

Khi một ngày có 100.000 documents lỗi, đó có thể là **sự cố triển khai mapping**, không phải 100.000 bản ghi riêng lẻ người vận hành phải sửa tay.

## 16. Checkpoint và commit offset khi bulk có lỗi từng tài liệu

### 16.1. Mục tiêu không phải chỉ ghi index, mà còn không mất event

Giả sử một Kafka partition chứa:

~~~text
offset 100: p-01 version=7
offset 101: p-02 version=3
offset 102: p-03 version=12
offset 103: p-04 version=8
~~~

Worker gom bốn events vào một Bulk API request. Kết quả:

~~~text
offset 100: success
offset 101: status 400 (poison data)
offset 102: status 429 (retryable)
offset 103: success
~~~

Nếu consumer **commit offset 104** ngay sau khi nhận HTTP 200, offsets 101/102 có thể **mất trách nhiệm xử lý**. Nhưng giữ toàn bộ partition bị kẹt mãi cũng có thể phá throughput và SLA.

Một thiết kế đúng cần **ghi nhận outcome bền vững cho từng event trước khi checkpoint**.

### 16.2. Trạng thái xử lý gợi ý

~~~text
RECEIVED
   |
   v
SUBMITTED
   |
   +-- status 2xx ----------> APPLIED
   |
   +-- status 429/5xx ------> RETRY_PENDING (durable)
   |
   +-- status 400 ---------> QUARANTINED (durable)
   |
   +-- status 409 ---------> RECONCILING -> APPLIED/SUPERSEDED/FAILED
   |
   +-- no response --------> OUTCOME_UNKNOWN -> RECONCILING/RETRY_PENDING
~~~

Hệ thống có thể **ack event nguồn** sau khi sự kiện đã đạt terminal state được chấp nhận **hoặc đã được bàn giao chắc chắn** sang một durable retry/DLQ có ownership rõ. Đây là quyết định kiến trúc cần kiểm thử crash window; không chỉ gọi `queue.publish(...)` không đợi xác nhận rồi commit Kafka.

### 16.3. Contiguous offset và nguy cơ ack vượt lỗ hổng

Kafka offset commit có semantics **tiến độ liên tục trong một partition**:

~~~text
100 processed
101 unresolved
102 processed
103 processed
~~~

Không thể commit vị trí 104 và mong Kafka tự giao lại riêng offset 101. Có hai chiến lược:

1. **Chặn checkpoint** cho đến khi 101 xong, có retry cap để tránh treo vĩnh viễn.
2. **Persist durable handoff** riêng cho 101 (retry queue/DLQ), xác nhận handoff thành công rồi checkpoint tiến, với ownership chuyển sang hệ đó.

Trong cả hai cách, nếu worker crash giữa handoff, ack và ghi source offset, event có thể lặp; **sink phải replay-safe**.

### 16.4. Checkpoint ở cấp outbox/CDC

Nếu nguồn là MongoDB Change Streams, outbox RDBMS hoặc CDC, ý tưởng tương tự:

~~~text
source cursor/LSN/offset
      |
      v
transform -> bulk operations
      |
      v
per-item outcomes -> retry durable / quarantine
      |
      v
advance source checkpoint when safe
~~~

Resume token/offset không tự đảm bảo search index đã đồng bộ; nó chỉ là vị trí nguồn đọc. Trong lỗi backlog lớn, phải bảo đảm retention của event log đủ dài để kịp replay hoặc có đường snapshot/backfill.

### 16.5. Một document có thể có nhiều events trong cùng batch

Nếu `p-01` nhận v7, v8, v9 trong cùng bulk, item results được trả riêng từng operation, nhưng điều đó không tự tạo **thứ tự ứng dụng nghiệp vụ** giữa các concurrent bulk requests. Một chiến lược an toàn:

- Coalesce nhiều event của cùng aggregate thành **state mới nhất** nếu event type và business contract cho phép.
- Hoặc serialize writes **theo aggregate key** qua pipeline.
- Hoặc dùng versioning tại sink để stale write bị từ chối.
- Nếu event là lịch sử bắt buộc phải lưu mọi bản, dùng `_id=eventId`/event index thay vì chỉ một current-state doc.

Không coalesce các nghiệp vụ **không giao hoán** hoặc cần audit mọi sự kiện mà chưa xác nhận nguồn dữ liệu cho phép.

## 17. Java: một coordinator kiểm tra outcome và tách retry subset

### 17.1. Không để HTTP handler tự quyết định retry từng tài liệu

Tầng domain nên nhận danh sách outcome:

~~~text
List<BulkItemOutcome> từ adapter
        |
        v
Policy classifier theo action/status/error/aggregate version
        |
        +--> success
        +--> conflict reconciliation
        +--> retry pending
        +--> quarantine
        |
        v
Durable outcome + source checkpoint
~~~

Tách tầng giúp thay transport **Elasticsearch Java API Client** bằng **OpenSearch Java client** hoặc HTTP mà vẫn giữ policy cụ thể của ứng dụng.

### 17.2. Phân loại kết quả bằng enum

~~~java
import java.util.ArrayList;
import java.util.List;

record ClassifiedBatch(
        List<BulkItemOutcome> succeeded,
        List<BulkItemOutcome> retryable,
        List<BulkItemOutcome> conflicted,
        List<BulkItemOutcome> permanent) {}

final class BulkOutcomePlanner {
    static ClassifiedBatch classify(
            List<BulkItemOutcome> input) {
        List<BulkItemOutcome> success = new ArrayList<>();
        List<BulkItemOutcome> retry = new ArrayList<>();
        List<BulkItemOutcome> conflict = new ArrayList<>();
        List<BulkItemOutcome> permanent = new ArrayList<>();

        for (BulkItemOutcome outcome : input) {
            // Ví dụ ProductBulkRepository dùng "index".
            Disposition disposition = BulkErrorClassifier.classify(
                    "index", outcome.status(), outcome.errorType());
            switch (disposition) {
                case SUCCESS -> success.add(outcome);
                case RETRYABLE -> retry.add(outcome);
                case CONFLICT -> conflict.add(outcome);
                case PERMANENT -> permanent.add(outcome);
            }
        }
        return new ClassifiedBatch(
            List.copyOf(success),
            List.copyOf(retry),
            List.copyOf(conflict),
            List.copyOf(permanent));
    }
}
~~~

Code trên áp dụng cho `index` operations của ví dụ mục 8; trong implementation tổng quát, mỗi `BulkInput` phải mang `action`, `sourceVersion` và contract để `delete 404`, `update 404`, `create 409` được xử lý đúng khác nhau.

### 17.3. Chỉ gửi lại những item cần retry

~~~java
ClassifiedBatch plan = BulkOutcomePlanner.classify(outcomes);

List<BulkInput> retryInputs = plan.retryable().stream()
        .map(BulkItemOutcome::input)
        .toList();

// Một coordinator bền vững chịu trách nhiệm:
// 1. Ghi successes với eventId.
// 2. Đẩy retryInputs sang delayed queue có xác nhận.
// 3. Đẩy permanent sang DLQ.
// 4. Phân xử conflict/unknown bằng source version.
// 5. Chỉ ack source checkpoint khi an toàn.
~~~

Đây là code minh họa pipeline outcome; các thao tác durable queue/checkpoint không được thực hiện trong snippet, vì phụ thuộc Kafka/RabbitMQ/outbox và storage cụ thể.

### 17.4. Nếu response có `errors=false` thì sao?

Khi `response.errors()==false`, phần lớn operations có thể xử lý nhanh theo success path. Nhưng implementation production vẫn nên kiểm tra số item và correlation khi cần ghi checkpoint per event. Một response thiếu/malformed hoặc action mismatch phải bị coi là **protocol error**, không suy ra toàn bộ thành công.

### 17.5. Tránh lỗi khó thấy với async callbacks

Trong Java async, kết quả bulk có thể đến **khác thứ tự các batch đã gửi**:

~~~text
Batch A chứa p-01 v7 -> gửi trước
Batch B chứa p-01 v8 -> gửi sau

Response B đến trước response A
~~~

Không lấy thời điểm callback hoàn tất làm thứ tự nghiệp vụ. Cần per-aggregate serialization/version guard. Không chia sẻ một `ArrayList` mutable giữa nhiều concurrent callbacks nếu không có đồng bộ; dùng immutable contexts hoặc thread-safe coordinator.

## 18. Java HTTP mức thấp: tạo NDJSON và đọc từng item

### 18.1. Vì sao vẫn cần hiểu HTTP dù có Java Client?

Elasticsearch/OpenSearch client abstractions có thể thay đổi giữa phiên bản. Hiểu NDJSON và cấu trúc response giúp:

- Debug request bị sai dòng.
- Xác minh per-item error khi client helper bị cấu hình thiếu listener.
- Kết nối với proxy/gateway hoặc nền tảng search tương thích API.
- Test contract và quan sát status ở tầng mạng.

Nhưng với production, ưu tiên client được hỗ trợ, TLS/auth chuẩn và tránh tự triển khai retry/connection pooling không cần thiết.

### 18.2. Xây NDJSON bằng JSON serializer

Ví dụ dùng **Jackson** với JDK 17:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;
import java.util.Map;

final class NdjsonEncoder {
    private final ObjectMapper mapper = new ObjectMapper();

    String encode(
            String targetIndex,
            List<ProductSearchDoc> products) throws Exception {
        StringBuilder out = new StringBuilder();

        for (ProductSearchDoc product : products) {
            String docId =
                    product.tenantId() + "|" + product.productId();

            Map<String, Object> action = Map.of(
                "index", Map.of(
                    "_index", targetIndex,
                    "_id", docId));

            out.append(mapper.writeValueAsString(action))
                    .append('\n');
            out.append(mapper.writeValueAsString(product))
                    .append('\n');
        }
        return out.toString();
    }
}
~~~

`ObjectMapper` xử lý escape các dấu quote và ký tự đặc biệt trong JSON. Nếu document chứa newline trong một string, JSON serializer escape thành ký tự thích hợp trong JSON line, thay vì chèn raw newline vào giữa một document NDJSON.

Đoạn minh họa chưa giới hạn bytes và chưa chuẩn hóa/escape doc ID được ghép; ứng dụng phải validate tenant và ID từ nguồn tin cậy.

### 18.3. Gửi HTTP có timeout và Content-Type

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

final class RawBulkHttp {
    private final HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

    HttpResponse<String> send(
            URI bulkEndpoint,
            String ndjson,
            String authorizationHeader) throws Exception {

        if (!ndjson.endsWith("\n")) {
            throw new IllegalArgumentException(
                    "Bulk NDJSON must end with newline");
        }

        HttpRequest request = HttpRequest.newBuilder(bulkEndpoint)
                .timeout(Duration.ofSeconds(15))
                .header("Content-Type", "application/x-ndjson")
                .header("Authorization", authorizationHeader)
                .POST(HttpRequest.BodyPublishers.ofString(
                        ndjson, StandardCharsets.UTF_8))
                .build();

        return http.send(
                request, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));
    }
}
~~~

Đây là **mẫu giao thức**, không phải khuyến nghị viết HTTP client thay toàn bộ security/retry/connection pool của SDK. `authorizationHeader` phải lấy từ credential provider/secret manager, không hardcode. Cần kiểm soát TLS certificate, proxy, endpoint allowlist, payload size và quyền theo index.

### 18.4. Kiểm tra từng item trong JSON response

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;
import java.util.Map;

record RawItemStatus(
        String eventId,
        String action,
        String documentId,
        int status,
        String errorType) {}

final class BulkJsonResponseReader {
    private final ObjectMapper mapper = new ObjectMapper();

    List<RawItemStatus> parse(
            int httpStatus,
            String responseBody,
            List<IndexCommand> submitted) throws Exception {

        if (httpStatus < 200 || httpStatus >= 300) {
            throw new IllegalStateException(
                    "Request-level failure: " + httpStatus);
        }

        JsonNode root = mapper.readTree(responseBody);
        JsonNode items = root.path("items");
        if (!items.isArray()
                || items.size() != submitted.size()
                || !root.path("errors").isBoolean()) {
            throw new IllegalStateException(
                    "Malformed bulk response");
        }

        var outcomes = new java.util.ArrayList<RawItemStatus>();
        for (int i = 0; i < items.size(); i++) {
            JsonNode wrapper = items.get(i);
            IndexCommand command = submitted.get(i);
            String action = command.operationType();
            JsonNode item = wrapper.path(action);

            if (!item.isObject()
                    || !item.path("status").isInt()) {
                throw new IllegalStateException(
                    "Action/status mismatch at item " + i);
            }

            String id = item.path("_id").asText();
            if (!id.equals(command.documentId())) {
                throw new IllegalStateException(
                    "Document ID mismatch at item " + i);
            }

            String errorType = item.path("error")
                    .path("type").asText(null);
            outcomes.add(new RawItemStatus(
                    command.eventId(), action, id,
                    item.path("status").asInt(), errorType));
        }
        return List.copyOf(outcomes);
    }
}
~~~

Điều quan trọng ở ví dụ:

- **Không** dùng `errors==false` để bỏ kiểm tra correlation khi checkpoint.
- **Không** dựa vào thứ tự keys JSON của một object; dùng action name đúng của input.
- **Không** giả response lỗi tầng request có `items`.
- **Không** lấy payload từ một index giả/đã bị caller đổi tùy ý.
- **Không** dùng `error.reason` như chuỗi an toàn để trả thẳng cho end user.

Code tập trung vào response chuẩn và mới kiểm `_id`, `action`, `status`; production nên kiểm target `_index`, metadata option, error schema và xử lý duplicate action context khi cần. Nếu nhận HTTP success nhưng response corrupt, xử lý thành **unknown/protocol failure**, không ghi checkpoint thành công.

## 19. Alias, migration và reindex an toàn

### 19.1. Không hardcode mọi write vào physical index

Một thiết kế:

~~~text
products-write (write alias) -> products-v3
products-read  (read alias)  -> products-v3
~~~

Khi thay mapping/analyzer/schema cần index mới:

~~~text
products-v3 -> current production
products-v4 -> new mapping, backfill in progress
~~~

Application nên chọn alias được cấu hình có quyền ghi; nếu nhiều backing indices cùng nằm dưới alias, write alias phải được cấu hình đúng **một write index** theo semantics hệ tìm kiếm. Không để một bulk ghi vào alias không xác định nơi nào nhận mutation.

### 19.2. Quy trình reindex nhiều bước

1. Tạo index `products-v4` với mapping và analyzer đúng, không để dynamic mapping tình cờ.
2. Chạy sample transform/index, kiểm từng item status và search correctness.
3. Backfill từ **source of truth**, phân trang có checkpoint, batch bounded.
4. Đồng thời bắt các events mới trong một outbox/change log với version/sequence.
5. Reconcile late events, deletes, duplicate và version conflicts.
6. Xác minh doc counts (có điều chỉnh delete), sample checksums/source versions, query relevance.
7. Cut over read/write aliases theo kế hoạch có thể rollback; kiểm tra index permission, routing, refresh.
8. Theo dõi errors, lag, stale documents, rollback readiness.
9. Chỉ dọn index cũ sau khi source/cursor/backup/retention đã cho phép.

### 19.3. Tại sao `errors=false` của backfill vẫn chưa đủ?

Có thể:

- Chỉ 80% source events được đưa vào batch do lỗi cursor.
- Một index alias sai khiến document được ghi vào physical index cũ.
- Event delete không được phản ánh, để lại stale results.
- GSI/CDC/outbox source lag làm thiếu tail events.
- Backfill doc v3 overwrite live doc v4 nếu không dùng version guard.
- Bulk 100% successful về HTTP/item nhưng `_source` transformer tạo sai trường search.

Do đó kiểm tra migration gồm **completeness, freshness, mapping correctness và query relevance**, không chỉ số lỗi Bulk API.

### 19.4. Một alias switch không đóng băng write pipeline

Nếu nhiều Java workers ghi thẳng `products-v3`, chuyển read alias sang `products-v4` không tự chuyển các workers đó. Cần xác định:

- Worker ghi **alias** hay physical index?
- Retry subset từ batch cũ mang target index/alias nào?
- Bản ghi version cũ có thể được replay vào index mới sau cutover không?
- Có giai đoạn dual-write hay replay event log bù hay không?

Nếu retry của batch trước cutover bị chuyển target sang index mới, phải **tái quyết định theo source version** và migration policy, không chỉ thay chuỗi index trong payload cũ.

### 19.5. Reindex không phải transaction xuyên hai indices

Việc source index, target index và event log không cùng commit nghĩa là có crash windows. Dùng checkpoint, deterministic ID, version, tail replay, audit counts và rollback plan. Không tuyên bố “zero downtime” chỉ vì API alias update là một thao tác quản trị nguyên tử trong phạm vi riêng.

## 20. Bảo mật khi bulk nhiều tenant

### 20.1. Tenant-scoped document IDs

Ví dụ:

~~~text
documentId = encode(tenantId, productId)
~~~

Nếu các tenants có thể dùng cùng product ID, `_id=productId` một mình có thể gây **cross-tenant overwrite** khi chung index. Cần encoding collision-safe và validation cả ID/tenant.

### 20.2. Chặn index injection

Không tin dữ liệu như:

~~~json
{
  "tenant": "shop-a",
  "targetIndex": "sensitive-payments-index",
  "source": {
    "name": "..."
  }
}
~~~

HTTP request của người dùng không được tự quyết định `_index`, `_routing`, pipeline name hoặc quyền `delete`. Java worker chọn target theo cấu hình và principal/consumer identity đã xác thực. IAM/RBAC/index privileges nên giới hạn hành động và alias được phép.

### 20.3. PII trong source và error logs

Bulk errors có thể chứa:

- Giá trị field sai định dạng.
- Payload snippet.
- Script/transform details.
- Index name và document ID có yếu tố định danh.

Không dùng `logger.error("{}", response)` trên toàn BulkResponse ở production mà không kiểm tra nhạy cảm. Ghi error class và reference, scrub nguyên nhân, giới hạn độ dài log, mã hóa DLQ và có retention policy.

### 20.4. Không dùng search index làm nơi kiểm tra quyền truy cập cuối

Một search index có thể trễ so với nguồn. Nếu quyền truy cập sản phẩm/thiết bị đã bị thu hồi ở nguồn nhưng tài liệu vẫn searchable trong một khoảng ngắn, chỉ dựa vào thuộc tính `allowed=true` trong search projection là rủi ro.

Ứng dụng phải:

- Áp dụng tenant filter nghiêm ngặt khi search.
- Không lộ field nhạy cảm do source chưa phê duyệt.
- Kiểm tra quyền truy cập authoritative trước khi trả dữ liệu/ra quyết định nhạy cảm khi cần.
- Thiết kế SLA đồng bộ deletion/permission change và cơ chế invalidation.

## 21. Quan sát và SLO cho bulk indexing

### 21.1. Không chỉ đo số HTTP requests

| Metric | Ý nghĩa |
| --- | --- |
| `bulk_requests_total` | Số lần gửi batch |
| `bulk_operations_submitted_total` | Tổng operations |
| `bulk_operations_success_total` | Tổng items thành công |
| `bulk_operations_failed_total{class}` | Lỗi item theo class |
| `bulk_request_http_error_total{status}` | Lỗi request-level |
| `bulk_unknown_outcomes_total` | Không xác định kết quả |
| `bulk_retry_scheduled_total` | Số operations đưa vào retry |
| `bulk_retry_exhausted_total` | Hết ngân sách |
| `bulk_dlq_pending` | Backlog lỗi vĩnh viễn chưa sửa |
| `bulk_lag_seconds` | Độ trễ từ event nguồn đến index được xử lý |
| `bulk_visibility_lag_seconds` | Độ trễ đến khi search nhìn thấy (nếu đo được) |
| `bulk_inflight_requests` | Số requests đang xử lý |
| `bulk_batch_operations` | Kích cỡ batch theo count |
| `bulk_batch_bytes` | Kích cỡ batch theo bytes |
| `bulk_latency_seconds` | p50/p95/p99 tổng latency |
| `indexing_rejections_total` | 429/queue pressure |
| `search_index_doc_version_lag` | Projection chậm hơn source theo version |

Đừng đặt `_id`, `eventId`, `tenantId` trực tiếp vào metric label: cardinality tăng không giới hạn. Dùng low-cardinality labels như action, error class, index alias nhóm, schema version hoặc tenant tier.

### 21.2. SLO ví dụ

~~~text
SLO giả định của hệ quản lý sản phẩm:
  99% ProductUpdated events có projection searchable trong 30 giây.
  Không có event bị mất trách nhiệm xử lý sau checkpoint.
  Tất cả permanent failures vào DLQ có owner và dashboard.
  429 retry budget không vượt quá 6 attempts.
~~~

Đây là **ví dụ để thiết kế**, không phải cam kết mặc định của Elasticsearch/OpenSearch. Phải xét SLA nghiệp vụ, dữ liệu nhạy cảm, traffic, clusters và nguồn event.

### 21.3. Khi nào cần cảnh báo?

- `errors=true` tăng đột ngột.
- `mapper_parsing_exception` tập trung một schema version sau release.
- 429 tăng kéo dài và retries cũng tăng.
- Độ trễ consumer/backlog vượt retention của source event log.
- DLQ tăng nhưng không có người xử lý.
- Nhiều `version_conflict_engine_exception` bất thường sau migration.
- Bulk response count mismatches hoặc malformed body.
- Search visibility lag vượt SLO.
- Doc counts/index aliases bất thường sau cutover.

### 21.4. Kiểm soát tải dưới áp lực

Nếu ingestion đang gây chậm search:

1. Giảm số bulk requests in-flight.
2. Điều chỉnh ops/bytes một cách có đo.
3. Xác định shard nóng, merge pressure, disk/CPU/indexing buffer.
4. Kiểm tra ingest pipeline và mapping.
5. Tách backfill batch khỏi traffic realtime, dùng rate limit.
6. Thực hiện retry sau jitter, không gửi dồn ngay lập tức.
7. Xem xét capacity/index layout nếu workload thực vượt thiết kế.

## 22. Ma trận kiểm thử correctness và failure

### 22.1. Unit test thuần Java

| Kịch bản | Điều cần assert |
| --- | --- |
| Input 3 ops | NDJSON đúng số dòng theo action; newline cuối |
| Document có dấu quote/newline/tiếng Việt | JSON serialize đúng một dòng |
| HTTP 200 `errors=false` 3 items | 3 success, không retry |
| HTTP 200 `errors=true` 1 x 400, 1 x 429 | DLQ đúng item 400, retry đúng item 429 |
| Response có 2 items cho 3 inputs | Reject malformed response, không checkpoint success |
| Hai actions cùng `_id` | Dùng position/eventId để phân biệt |
| Delete 404 | Classification theo desired-state contract |
| Update 404 | Không tự coi như delete 404 |
| `create` 409 | Reconcile fingerprint/version |
| HTTP 413 | Split batch theo bytes, không retry payload y nguyên |
| HTTP timeout | Unknown outcome, không mark mọi item failed chắc chắn |
| Retry exhausted | Lưu durable DLQ, không drop event |
| DLQ replay same event ID | Có đường idempotency và source version |
| Trộn tenants | Không ghi nhầm index/ID |

### 22.2. Unit test phân loại trạng thái

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class BulkErrorClassifierTest {
    @Test
    void temporaryRejectionMustRetry() {
        assertEquals(
            Disposition.RETRYABLE,
            BulkErrorClassifier.classify(
                "index", 429, "es_rejected_execution_exception"));
    }

    @Test
    void mappingErrorMustNotRetrySamePayload() {
        assertEquals(
            Disposition.PERMANENT,
            BulkErrorClassifier.classify(
                "index", 400, "mapper_parsing_exception"));
    }

    @Test
    void conflictRequiresBusinessDecision() {
        assertEquals(
            Disposition.CONFLICT,
            BulkErrorClassifier.classify(
                "create", 409, "version_conflict_engine_exception"));
    }

    @Test
    void deleteMissingMayMeetDesiredState() {
        assertEquals(
            Disposition.SUCCESS,
            BulkErrorClassifier.classify(
                "delete", 404, "document_missing_exception"));
    }
}
~~~

Các tests trên kiểm **policy skeleton** ở mục 10, không chứng minh Elasticsearch/OpenSearch thật trả lỗi trong mọi điều kiện.

### 22.3. Integration test với search engine thật

Một environment cô lập nên kiểm:

1. Tạo index test, mapping `dynamic: strict`.
2. Bulk hai documents đúng, một document sai `priceMinor`.
3. Kiểm response `errors=true` và item mapping failure.
4. Bulk `create` cùng `_id` hai lần: quan sát conflict.
5. Bulk `update` không có document: quan sát 404 hoặc upsert semantics theo body.
6. Bulk `delete` hai lần: kiểm result/status từng item.
7. Gửi event v8 rồi v7 với external version guard: v7 bị chặn hoặc được xử lý stale theo policy.
8. Ghi rồi search trước/ sau refresh theo policy; phân biệt ACK và visibility.
9. Gửi document UTF-8 có newline trong field và parse NDJSON đúng.
10. Test alias write target và migration index mới.
11. Test auth có quyền index nhưng không được delete/ghi alias ngoài phạm vi.
12. Test producer/worker restart và replay sau offset chưa checkpoint.

**Không** chạy những test xóa index hay làm quá tải trên production. Dùng test index/tenant riêng; không dùng `DELETE /_all` hoặc thay index template chung để reset fixture.

### 22.4. Fault injection và cluster test

- Mất kết nối sau khi Bulk đã được gửi.
- HTTP 429 cho một phần item.
- Node/shard tạm unavailable.
- Index read-only do disk watermark/operational lock.
- Bật mapping mới khiến nhiều documents sai kiểu.
- Restart consumer trước/ sau durable retry handoff.
- Delay queue worker đóng rồi khởi động lại.
- Hai bulk in-flight với cùng document nhưng version khác.
- Event delete đến trước event update cũ.
- Alias switch diễn ra khi một retry đang pending.

Các tình huống trên cần kiểm tra **trạng thái cuối của nguồn và projection**, không chỉ assert exception được ném.

### 22.5. Test bộ nhớ và throughput

Với dataset đại diện:

~~~text
Document sizes:
  p50 = 2 KiB
  p95 = 20 KiB
  p99 = 250 KiB
  outlier = vài MiB (cần policy riêng)

Load:
  1000 operations/s
  5000 operations/s
  10000 operations/s

Measure:
  batch bytes and ops
  heap/GC
  in-flight requests
  p95/p99 bulk latency
  429/5xx item rate
  retry backlog
  source-to-search lag
~~~

Đây là dữ liệu minh họa để thiết kế benchmark. Không khẳng định cluster cụ thể chịu được 10.000 ops/s trước khi đo.

## 23. Case study: đồng bộ thiết bị từ MongoDB sang kho tìm kiếm

### 23.1. Bối cảnh

Hệ thống giám sát nhà máy:

| Thành phần | Vai trò |
| --- | --- |
| MongoDB | Hồ sơ thiết bị, quyền sở hữu, trạng thái phê duyệt |
| Cassandra | Telemetry time-series nhiều triệu events |
| Redis | Cache thiết bị và những cảnh báo ngắn hạn |
| Neo4j | Quan hệ device–site–technician |
| Elasticsearch/OpenSearch | Tìm kiếm thiết bị theo tên, tag, model, site và trạng thái |
| Java indexer | Đọc event/outbox, chuẩn hóa payload, gửi Bulk API, kiểm item |

API tìm kiếm:

~~~text
GET /tenants/me/devices/search?q=pump&status=ACTIVE
~~~

Một document search projection:

~~~json
{
  "tenantId": "factory-a",
  "deviceId": "pump-07",
  "name": "Bơm tuần hoàn số 07",
  "model": "PUMP-X2",
  "status": "ACTIVE",
  "siteId": "site-2",
  "tags": ["production", "cooling"],
  "sourceVersion": 42,
  "deleted": false
}
~~~

### 23.2. Bốn events trong cùng bulk

~~~text
e-201  pump-07 v42 index -> status 200
e-202  pump-11 v15 index -> status 400 mapper_parsing_exception
e-203  pump-09 v09 index -> status 429 rejected
e-204  pump-07 v41 index -> status 409 conflict external version
~~~

**Quy trình mong muốn:**

- `e-201`: mark applied.
- `e-202`: đưa quarantine/DLQ, lưu source reference, xem field sai.
- `e-203`: delayed retry với jitter, giới hạn attempts và in-flight.
- `e-204`: đối soát nguồn/`sourceVersion=42`; nếu đúng là stale event v41, mark superseded với audit, không cho v41 overwrite v42.

Đồng thời, nếu một update `status=DISABLED` đến sau nhưng sourceVersion thấp hơn, phải **không** được mở lại thiết bị chỉ vì search index đang chậm.

### 23.3. Khi search index mất toàn bộ và cần rebuild

Không chỉ replay một bulk cũ:

1. Tạo physical index mới đúng schema.
2. Lấy snapshot/backfill từ authoritative stores theo access pattern.
3. Ghi đúng deterministic document IDs và versions.
4. Theo dõi CDC/outbox events trong lúc backfill.
5. Đảm bảo delete events được xử lý (tombstone/version).
6. So sánh source counts và sample document fingerprints.
7. Cut over alias khi projection có độ mới đạt SLO.
8. Giữ rollback plan/index cũ theo retention.

Số documents thành công khi bulk chỉ đo **đầu ra những gì worker đã gửi**, không chứng minh worker đã đọc **đủ** nguồn.

### 23.4. Khi quyền truy cập thay đổi

Nếu thiết bị chuyển từ `PUBLIC` sang `RESTRICTED`:

~~~text
MongoDB authoritative permission changed.
Search index chưa cập nhật.
User gửi search request trong khoảng lag.
~~~

Không để index lag trở thành lỗ hổng lộ dữ liệu. Phải có tenant filter và kiểm tra quyền authoritative ở tầng trả kết quả theo mức nhạy cảm; deletion/permission change cần event ưu tiên/SLO và cơ chế fail closed thích hợp.

### 23.5. Chuẩn đánh giá thành công

Một kiến trúc đạt yêu cầu không chỉ có:

~~~text
bulk HTTP success rate = 99.9%
~~~

mà còn cần:

~~~text
per-item success rate
permanent error/DLQ rate
retry recovered rate
version conflict resolved rate
source-to-search lag
missing/stale document reconciliation rate
tenant/permission leakage checks
cost per million indexed operations
~~~

## 24. Bài tập thực hành và đáp án

### 24.1. Đọc response và quyết định hành động

Một bulk request gửi năm operations:

~~~text
0 index p-01 -> 201
1 index p-02 -> 400 mapper_parsing_exception
2 index p-03 -> 429 rejected
3 create p-04 -> 409 version_conflict_engine_exception
4 delete p-05 -> 404 not_found
~~~

**Câu hỏi:** Có bao nhiêu operation cần retry ngay? Operation nào cần tìm dữ liệu nguồn? Operation nào có thể được coi là đã đáp ứng desired state?

**Đáp án gợi ý:**

- Không retry **ngay tức khắc** một operation nào; `p-03` được đưa vào delayed retry với backoff.
- `p-02` cần sửa transform/mapping/payload, đưa vào DLQ.
- `p-04` cần đối soát `create` duplicate với event ID/fingerprint.
- `p-05` có thể đạt desired-state success **nếu** mục tiêu là “document không tồn tại”.
- `p-01` thành công và không phải gửi lại.

### 24.2. HTTP 200 nhưng `errors=true`

**Câu hỏi:** Vì sao không thể commit toàn bộ Kafka offsets khi chỉ xem HTTP 200?

**Đáp án:** HTTP status của bulk không nói mọi operations đã thành công; `errors=true` nghĩa có item lỗi. Commit vượt offset unresolved có thể làm mất event nếu không persist retry/DLQ. Cần phân loại từng item rồi xử lý checkpoint an toàn theo nguồn.

### 24.3. Một lần request bị timeout

**Câu hỏi:** Java có thể kết luận “0 documents được ghi” khi không nhận response không?

**Đáp án:** Không. Một số hoặc tất cả operations có thể đã được xử lý. Giữ stable event IDs, deterministic document IDs, version-aware writes và đường đối soát/unknown outcome.

### 24.4. Chọn `index` hay `create`

**Tình huống A:** Index hiện trạng mới nhất của product p-01. **Tình huống B:** Chỉ tạo một search document sự kiện `event-e-201` một lần.

**Đáp án:** A thường dùng `index` với `_id` product ổn định và version guard; B có thể dùng `create` với `_id=eventId`, xử lý 409 duplicate đúng fingerprint. Một `create` cho current-state product sẽ không tự áp các updates tiếp theo.

### 24.5. Vì sao `update` cộng 1 nguy hiểm?

~~~text
update script counter += 1
request timeout
retry same operation
~~~

**Đáp án:** Có thể tăng hai lần. Tách counter chính xác sang nguồn có event ID/dedup hoặc index full deterministic aggregate state theo version; đừng coi retry mạng là “không có tác động”.

### 24.6. Tại sao `refresh=true` thường không dành cho mọi batch?

**Đáp án:** Refresh thường xuyên tạo thêm chi phí segment/merge/search. Nếu cần kiểm tra search visibility ở một test nhỏ, có thể dùng `refresh=wait_for` hoặc chờ refresh phù hợp; không cấu hình cứ mỗi bulk phải refresh ngay nếu throughput cao.

### 24.7. Batch 500 items, lỗi 140 item

**Câu hỏi:** Tạo retry queue như thế nào?

**Đáp án:** Giữ 140 `OperationEnvelope` lỗi, phân loại 429/5xx và permanent/conflict; chỉ retry những cái retryable. Thành công 360 được mark success; không gửi lại cả 500. Bảo đảm mỗi retry không vượt attempts/age/deadline và source checkpoint chỉ tiến khi đã durable-handled unresolved items.

### 24.8. Một alias migration gặp late event

~~~text
products-v4 đang nhận ProductUpdated v12.
Một retry cũ ProductUpdated v10 xuất hiện.
~~~

**Đáp án:** Dùng source version/external version hoặc serialized per-key update để v10 bị stale/superseded; nếu chưa có guard, phải đối soát nguồn hiện tại, không gửi lại v10 với quyền ghi mặc định.

### 24.9. Vì sao phải giữ `items` đúng thứ tự?

**Đáp án:** Một batch có thể chứa hai events cùng `_id` và action khác. Kết quả item thứ i tương ứng action thứ i; map chỉ theo `_id` có thể làm mất event, phân loại sai success/failure hoặc checkpoint nhầm offset.

### 24.10. Trình bày thiết kế production

Vẽ sơ đồ từ **outbox/CDC** đến Bulk API, trong đó thể hiện:

1. Immutable operation envelopes (`eventId`, `documentId`, `version`).
2. Batch theo `maxOperations`, `maxBytes`, flush interval.
3. In-flight concurrency cap.
4. Per-item classifier/status/error.
5. Delayed retry queue và DLQ có checkpoint.
6. Source offset commit chỉ sau terminal hoặc durable handoff.
7. Version-aware writes và deletion handling.
8. Metrics source-to-search lag và bảng đối soát.

**Tiêu chí chấm:** chỉ có một vòng `try/catch` và một câu lệnh `client.bulk(...)` **chưa** được tính là pipeline bulk an toàn.

## 25. Checklist triển khai bulk indexing trong Java

1. **Xác định search index là nguồn hay projection**; nếu projection, nêu source of truth rõ.
2. **Dùng action phù hợp**: `index`, `create`, `update`, `delete` với idempotency contract riêng.
3. **NDJSON đúng định dạng**, mỗi object JSON trên một dòng, newline cuối bắt buộc.
4. **Không pretty-print payload NDJSON** và không mất newline khi gửi cURL/HTTP.
5. **Luôn kiểm tra HTTP status và parse response**; phân biệt whole-request failure.
6. **Luôn kiểm `errors` và `items` từng operation**, không coi HTTP 200 là thành công toàn bộ.
7. **Giữ tương quan input/result bằng vị trí và event ID**, không chỉ `_id`.
8. **Kiểm `items.size()` và action/id/index metadata**, fail closed khi sai.
9. **Không retry lại successful items** khi chỉ một phần batch lỗi.
10. **Phân loại 400, 404, 409, 429, 5xx theo action và business context**.
11. **Lỗi mapping/permanent vào DLQ**, không retry poison payload vô hạn.
12. **429/5xx có retry budget, backoff với jitter và concurrency cap**.
13. **Timeout hoặc mất response là unknown outcome**, không suy 0 documents được ghi.
14. **Dùng deterministic `_id` và source version**, không tạo ID mới mỗi retry nếu cùng entity.
15. **Không dùng ordinary index thay version guard** khi stale events có thể đến trễ.
16. **Không retry non-idempotent update script mù quáng**.
17. **Delete cần chống stale resurrection** bằng event ordering/version/tombstone.
18. **Batch theo số operations và số bytes thực**, có giới hạn memory.
19. **Có bounded backpressure** từ cluster tới consumer/source.
20. **Không để callback/listener block hoặc giữ queue chỉ trong RAM** mà tự nhận durable.
21. **Kafka/outbox checkpoint phải xét lỗ hổng từng item**, không ack vượt unresolved events.
22. **Bulk acknowledgement khác search visibility**; hiểu refresh policy.
23. **Không bật `refresh=true` thường xuyên nếu không đo hiệu năng**.
24. **Kiểm tra mapping/ingest pipeline trước backfill lớn**.
25. **Ghi error metadata và source pointer an toàn**, không log nguyên PII.
26. **Quản lý write alias, schema migration và replay late events** với version.
27. **Cấu hình TLS, index privileges, tenant scope**, không tin `_index` từ HTTP client.
28. **Có reconciliation từ nguồn**, không chỉ đếm successful Bulk API calls.
29. **Đo error rate, DLQ backlog, retry attempts, lag, bytes/ops, p95/p99 và 429**.
30. **Integration test với Elasticsearch/OpenSearch phiên bản thực tế**, có fault injection và test multi-tenant.

## Kết luận

**Bulk indexing** là kỹ thuật quan trọng để đồng bộ dữ liệu từ MongoDB, Redis, Cassandra hoặc Neo4j sang Elasticsearch/OpenSearch với throughput cao hơn nhờ gộp nhiều operations trong một request. Nhưng **mỗi document/action vẫn có trạng thái riêng**, không tồn tại một cam kết all-or-nothing cho toàn batch. Muốn pipeline đáng tin cậy, Java phải đọc **`errors` và từng phần tử `items`**, correlate với operation đầu vào, **chỉ retry subset phù hợp**, đưa lỗi permanent vào DLQ và giữ các kết quả chưa rõ để đối soát. Việc dùng `_id` ổn định phải đi cùng **source version, event ordering, idempotency và tombstone/deletion strategy** để chống event cũ ghi đè dữ liệu mới. Cuối cùng, cần giới hạn **batch bytes/operations, concurrency, retry budget**, hiểu sự khác biệt giữa **write ACK và refresh/search visibility**, đo source-to-search lag và kiểm thử fault injection. Một bulk request thành công chỉ là bước trung gian; mục tiêu đúng là **mọi sự kiện có outcome được quản lý và search projection hội tụ đúng với nguồn có thẩm quyền**.

## Tài liệu đối chiếu

- [Elasticsearch Bulk API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk): NDJSON, actions, per-item response, versioning và refresh.
- [Elasticsearch Java API Client — Bulk indexing](https://www.elastic.co/docs/reference/elasticsearch/clients/java/usage/indexing-bulk): `BulkRequest`, `BulkResponse`, `BulkIngester`, listener và context.
- [Elasticsearch refresh parameter](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/refresh-parameter): `false`, `true`, `wait_for` và search visibility.
- [OpenSearch Bulk API](https://docs.opensearch.org/latest/api-reference/document-apis/bulk/): request/response, action types, item errors và parallel workload.
- [Elasticsearch optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control): `_seq_no`, `_primary_term` và conditional operations.
- [Elasticsearch indexing speed guidance](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/indexing-speed): batching, refresh và indexing pressure.
