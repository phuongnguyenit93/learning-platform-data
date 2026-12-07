# Thiết kế kết nối với cơ sở dữ liệu, tệp và dịch vụ ngoài

Trong **dataflow programming**, chương trình thường nhận dữ liệu từ nhiều nguồn, biến đổi qua các operator rồi ghi kết quả đến một hoặc nhiều đích. Nguồn có thể là database, file hoặc dịch vụ ngoài qua HTTP/gRPC/message API. Mỗi hệ thống có cách biểu diễn dữ liệu, giới hạn tải, cơ chế xác thực và semantics khi lỗi khác nhau. Vì vậy, thiết kế kết nối cần xác định rõ hợp đồng dữ liệu và hành vi tại từng ranh giới I/O.

Một pipeline đáng tin cậy không chỉ mở được kết nối. Nó cần trả lời: dữ liệu được đọc theo snapshot hay change stream; khi nào một bản ghi được xem là đã xử lý; output được commit ra sao; retry có thể tạo side effect trùng không; file đang ghi dở được nhận diện thế nào; và hệ thống phục hồi từ checkpoint nào sau sự cố.

Bài này trình bày cách tổ chức source, sink và adapter cho database, file và dịch vụ ngoài; cách chuẩn hóa schema, quản lý transaction, checkpoint, retry, timeout, idempotency, backpressure, bảo mật và quan sát vận hành. Ví dụ Java sử dụng interface adapter và CompletableFuture để ghép các nguồn dữ liệu bất đồng bộ.

## 1. Mô hình kết nối trong dataflow graph

Một pipeline thường có ba nhóm thành phần:

- **Source:** đọc hoặc nhận dữ liệu từ database, file, broker hay API.
- **Operator:** validate, chuẩn hóa, join, enrich, aggregate hoặc chuyển đổi dữ liệu.
- **Sink:** ghi kết quả đến database, file, API hoặc message broker.

```mermaid
flowchart LR
    DB["Database source"] --> S["Source adapter"]
    F["File source"] --> S
    API["External API"] --> S
    S --> C["Canonical data contract"]
    C --> V["Validate / normalize"]
    V --> T["Transform / enrich"]
    T --> O["Output contract"]
    O --> D["Database sink"]
    O --> X["File sink"]
    O --> R["External service sink"]
```

Adapter chuyển giao thức và cấu trúc riêng của hệ thống ngoài sang hợp đồng dữ liệu mà pipeline hiểu. Operator xử lý logic nghiệp vụ; sink chuyển output sang giao thức đích.

Tách adapter khỏi logic nghiệp vụ giúp:

- Thay database hoặc HTTP client mà ít ảnh hưởng operator.
- Kiểm thử operator bằng dữ liệu giả lập mà không cần hệ thống ngoài.
- Áp dụng timeout, retry, rate limit và metrics theo từng dependency.
- Quản lý credential và connection pool ở đúng ranh giới.
- Xác định rõ điểm commit, checkpoint và phục hồi.

## 2. Xác định hợp đồng dữ liệu trước khi kết nối

Một pipeline có thể nhận JSON từ API, row từ database và CSV từ file. Nếu mỗi nguồn giữ nguyên cách biểu diễn riêng, operator phía sau sẽ chứa nhiều nhánh xử lý theo nguồn, làm graph khó bảo trì.

Nên xác định một **canonical data contract** hoặc một tập schema nội bộ phù hợp:

```json
{
  "eventId": "evt-2048",
  "source": "orders-db",
  "entityId": "order-901",
  "version": 7,
  "eventTime": "2026-12-06T10:15:30Z",
  "operation": "UPDATE",
  "payload": {
    "customerId": "customer-42",
    "amountCents": 125000
  }
}
```

Các trường thường cần:

| Trường | Mục đích |
| --- | --- |
| eventId | Nhận diện một event để deduplicate |
| source | Truy nguồn phát hoặc connector |
| entityId | Nhận diện thực thể nghiệp vụ |
| version / sequence | Phát hiện event cũ, sai thứ tự hoặc update mới |
| eventTime | Thời điểm nghiệp vụ xảy ra |
| operation | INSERT, UPDATE, DELETE hoặc loại event tương đương |
| payload | Dữ liệu nghiệp vụ đã chuẩn hóa |
| schemaVersion | Phiên bản schema để xử lý evolution |

Không phải pipeline nào cũng cần tất cả trường. Hãy chọn trường theo semantics thực tế; không tự tạo eventId mới mỗi lần retry nếu cần deduplication giữa các lần giao lại.

### 2.1. Chuẩn hóa kiểu dữ liệu

Các nguồn có thể biểu diễn cùng một ý nghĩa theo cách khác nhau:

| Ý nghĩa | Database | JSON API | CSV |
| --- | --- | --- | --- |
| Thời gian | TIMESTAMP | ISO-8601 string | Text theo format đã định |
| Tiền | DECIMAL | Number hoặc string | Decimal text |
| ID | UUID/BIGINT | String | Text |
| Giá trị thiếu | NULL | null hoặc field vắng | Empty field |
| Xóa bản ghi | DELETE/CDC tombstone | DELETE event | Row marker hoặc file riêng |

Chuẩn hóa cần quy định:

- Timestamp dùng UTC hay timezone cụ thể.
- Tiền dùng decimal chính xác hoặc integer minor units, tránh floating-point.
- ID có phân biệt chữ hoa/thường không.
- null, field vắng và giá trị mặc định có semantics gì.
- Decimal scale, rounding và overflow.
- Encoding file, delimiter, escape và newline.

### 2.2. Schema validation và schema evolution

Khi schema nguồn thay đổi, pipeline phải quyết định cách xử lý:

- Thêm field optional có thể tương thích ngược.
- Đổi kiểu dữ liệu có thể phá consumer cũ.
- Xóa field có thể làm operator không còn đủ input.
- Thay semantics của field nguy hiểm hơn thay tên field.

Nên version schema, kiểm tra tương thích trong quá trình triển khai và có policy cho event không hợp lệ: reject, quarantine, dead-letter hoặc xử lý bằng default có chủ đích. Không nên âm thầm bỏ field lạ hoặc chuyển kiểu thất bại thành giá trị 0.

## 3. Thiết kế adapter và ranh giới trách nhiệm

Adapter nên làm các việc liên quan đến giao thức:

- Mở/đóng connection hoặc client.
- Đọc/ghi theo API của hệ thống ngoài.
- Chuyển đổi wire format sang canonical contract.
- Ánh xạ lỗi giao thức thành nhóm lỗi nội bộ.
- Truyền metadata như offset, version, ETag hoặc request ID.
- Thực hiện timeout, authentication và resource cleanup.

Operator nên tập trung vào logic nghiệp vụ:

- Kiểm tra điều kiện nghiệp vụ.
- Join/enrich/aggregate.
- Quyết định output cần phát.
- Tạo command hoặc event có schema rõ ràng.

Không nên để operator tự tạo connection cho từng event hoặc chứa trực tiếp SQL/HTTP retry policy ở nhiều vị trí. Connection pool và retry policy nên thuộc adapter/client hoặc một lớp điều phối dùng chung.

### 3.1. Interface source/sink

Một interface nội bộ có thể trừu tượng hóa source và sink:

```java
interface Source<T> extends AutoCloseable {
    T readNext() throws Exception;
    @Override
    void close() throws Exception;
}

interface Sink<T> extends AutoCloseable {
    void write(T value) throws Exception;
    void commit() throws Exception;
    @Override
    void close() throws Exception;
}
```

Đây chỉ là một abstraction đơn giản. Streaming source thực tế thường cần poll, subscription, offset/ack và cancellation; sink bất đồng bộ có thể trả CompletionStage hoặc publisher. Không nên ép mọi connector vào một interface đồng bộ nếu nó làm mất backpressure hoặc semantics native.

## 4. Kết nối với cơ sở dữ liệu

Database thường là nguồn có cấu trúc và có transaction. Pipeline có thể đọc snapshot ban đầu, đọc theo cursor, theo watermark hoặc nhận thay đổi qua Change Data Capture (CDC).

### 4.1. Đọc snapshot theo batch

Với bảng lớn, không nên tải toàn bộ bảng vào heap. Có thể đọc theo key range hoặc cursor:

```sql
SELECT order_id, customer_id, amount, updated_at
FROM orders
WHERE order_id > ?
ORDER BY order_id
FETCH FIRST 1000 ROWS ONLY;
```

Đây là keyset pagination theo order_id. Nó tránh một số vấn đề của offset pagination trên bảng lớn, nhưng chỉ đúng nếu key có thứ tự ổn định và query có index phù hợp.

Nếu đọc theo updated_at, nhiều row có thể có timestamp giống nhau. Cần thêm tie-breaker như primary key:

```sql
SELECT order_id, updated_at, amount
FROM orders
WHERE (updated_at, order_id) > (?, ?)
ORDER BY updated_at, order_id
FETCH FIRST 1000 ROWS ONLY;
```

Syntax tuple comparison và giới hạn số row phụ thuộc database. Nếu không hỗ trợ, có thể viết điều kiện tương đương với hai cột.

### 4.2. Snapshot nhất quán

Nếu pipeline đọc nhiều bảng có quan hệ, các query chạy ở những thời điểm khác nhau có thể nhìn thấy các phiên bản dữ liệu không đồng nhất. Cần xác định có yêu cầu snapshot nhất quán hay không:

- Một transaction với isolation phù hợp.
- Snapshot token hoặc consistent snapshot do database cung cấp.
- Export snapshot kết hợp CDC từ một vị trí log nhất quán.
- Chấp nhận eventual consistency và ghi rõ giới hạn.

Không phải mọi database đều giữ snapshot lâu mà không có chi phí. Transaction đọc dài có thể giữ MVCC version, làm tăng storage pressure hoặc ảnh hưởng vacuum/cleanup. Hãy chọn snapshot strategy phù hợp với kích thước dữ liệu và thời gian chạy.

### 4.3. Đọc thay đổi bằng CDC

CDC chuyển insert/update/delete từ transaction log hoặc cơ chế change tracking thành event:

```mermaid
flowchart LR
    DB["Database transaction log"] --> CDC["CDC connector"]
    CDC --> B["Change stream"]
    B --> P["Dataflow operators"]
    P --> V["Materialized view / sink"]
```

CDC hữu ích khi cần đồng bộ dữ liệu liên tục mà không polling toàn bộ bảng. Event cần mang đủ thông tin để áp dụng thay đổi: primary key, operation, version/position và old/new values nếu phép tính downstream cần thu hồi đóng góp cũ.

Một số connector chỉ phát field thay đổi; một số phát full row; delete có thể được biểu diễn bằng tombstone. Pipeline phải hiểu semantics của connector thay vì giả định mọi event đều là bản ghi đầy đủ.

### 4.4. Ghi database và transaction

Sink database nên ghi theo batch khi phù hợp để giảm round-trip. Cần xác định:

- Transaction bao phủ một row, một batch hay một logical event group?
- Khi một row lỗi, rollback toàn batch hay ghi phần hợp lệ?
- Có unique key hoặc upsert để xử lý retry không?
- Output và source offset/checkpoint được commit theo thứ tự nào?
- Deadlock/serialization failure có được retry toàn transaction không?

Ví dụ upsert khái niệm:

```sql
INSERT INTO customer_totals(customer_id, order_count, total_cents, version)
VALUES (?, ?, ?, ?)
ON CONFLICT (customer_id)
DO UPDATE SET
  order_count = EXCLUDED.order_count,
  total_cents = EXCLUDED.total_cents,
  version = EXCLUDED.version
WHERE customer_totals.version < EXCLUDED.version;
```

Đây là cú pháp kiểu PostgreSQL; database khác có thể dùng MERGE hoặc cú pháp khác. Điều kiện version giúp ngăn update cũ ghi đè phiên bản mới nếu version được quản lý đúng.

### 4.5. Connection pool và giới hạn concurrency

Không nên mở một database connection cho mỗi event. Dùng pool có giới hạn và quản lý lifecycle:

- Pool size phù hợp capacity database.
- Acquire timeout để không chờ vô hạn.
- Query timeout và transaction timeout.
- Giải phóng connection trong finally hoặc try-with-resources.
- Giới hạn số operator đồng thời truy cập cùng pool.

Tăng số worker không đồng nghĩa database có thể chịu nhiều connection hơn. Nếu pool có 20 connection, tạo 200 worker chỉ làm nhiều worker chờ lấy connection; queue và latency có thể tăng mà throughput không tăng.

## 5. Kết nối với file

File source/sink có thể là CSV, JSON Lines, Parquet, Avro, XML hoặc binary. File thường không cung cấp transaction như database; pipeline cần quy ước rõ khi file đang được ghi, bị lỗi giữa chừng hoặc được đọc lại.

### 5.1. Đọc file theo streaming

Với file lớn, đọc từng record hoặc theo chunk:

```text
Open file
  -> read bounded chunk
  -> decode
  -> validate
  -> emit records
  -> close file
```

Không nên đọc toàn bộ file vào memory nếu kích thước không được kiểm soát. Với CSV, cần parser hiểu quote, delimiter và newline trong quoted field; không nên dùng split(",") vì dấu phẩy có thể nằm trong quoted value.

### 5.2. Encoding và format

Một file contract nên quy định:

- Charset, thường là UTF-8.
- Header có hay không và tên cột.
- Delimiter, quote, escape.
- Newline convention.
- Null representation.
- Date/time format và timezone.
- Compression và checksum nếu cần.
- Schema version hoặc manifest.

Với JSON Lines, mỗi dòng là một JSON object độc lập; có thể đọc từng dòng và xử lý incremental. Tuy nhiên, một dòng bị ghi dở ở cuối file vẫn cần được phát hiện và xử lý theo policy.

### 5.3. Atomic file output

Nếu consumer đọc file trong lúc pipeline đang ghi, nó có thể nhìn thấy file chưa hoàn chỉnh. Một pattern thường dùng:

1. Ghi vào file tạm trong cùng filesystem.
2. Flush và đóng file.
3. Nếu cần độ bền cao, force dữ liệu xuống storage theo API nền tảng.
4. Rename file tạm thành tên final theo thao tác atomic mà filesystem hỗ trợ.
5. Chỉ công bố manifest/marker sau khi output đã sẵn sàng.

```mermaid
flowchart LR
    W["Write output.tmp"] --> F["Flush / close"]
    F --> R["Atomic rename"]
    R --> M["Publish manifest"]
    M --> C["Consumer reads final file"]
```

Atomic rename thường chỉ được bảo đảm trong cùng filesystem và phụ thuộc storage. Object storage như S3 thường không có rename nguyên tử như filesystem; pattern phù hợp là upload object theo key tạm/version, xác minh hoàn tất rồi publish manifest hoặc pointer đến object final.

### 5.4. Checkpoint khi đọc file

Checkpoint có thể là:

- File path + byte offset.
- Record number.
- Partition/file ID + row group.
- Manifest version + file sequence.

Byte offset chỉ an toàn nếu format cho phép resume ở ranh giới record và file không bị thay đổi. Với compressed file hoặc format columnar, offset thô có thể không tương ứng ranh giới record; cần checkpoint theo block/row group hoặc dùng manifest.

Nếu file được thay thế trong lúc job đang đọc, checkpoint path đơn thuần có thể trỏ sang nội dung mới. Có thể lưu file size, modification/version ID hoặc checksum để xác minh nguồn vẫn là cùng một object.

### 5.5. File đến nhiều lần và file trùng

Pipeline ingest file cần xác định identity:

- Object key/path.
- Version ID hoặc ETag/checksum.
- Manifest entry ID.
- Producer batch ID.

Chỉ dùng tên file có thể không đủ vì producer có thể ghi lại file cùng tên. Deduplication nên dựa trên identity ổn định và lưu trạng thái đã xử lý cùng output/checkpoint theo giao thức nhất quán.

## 6. Kết nối với dịch vụ ngoài

Dịch vụ ngoài thường được gọi qua HTTP/gRPC hoặc message protocol. Khác database, một request có thể thành công ở server nhưng client bị timeout trước khi nhận response. Khi retry, side effect có thể xảy ra lần thứ hai.

### 6.1. API client và adapter

Adapter nên quản lý:

- Base URL và endpoint version.
- Authentication token/API key.
- Connect timeout và request/read timeout.
- Serialization/deserialization.
- Status code mapping.
- Retry policy theo loại lỗi.
- Rate limit và concurrency limit.
- Correlation ID và idempotency key.

Không nên retry mọi lỗi:

| Nhóm lỗi | Hành vi thường phù hợp |
| --- | --- |
| DNS/connect timeout tạm thời | Có thể retry có giới hạn |
| HTTP 429 | Tôn trọng Retry-After, giảm tốc |
| HTTP 5xx | Có thể retry nếu operation an toàn hoặc idempotent |
| HTTP 400 validation | Không retry nguyên request |
| HTTP 401/403 | Refresh credential hoặc fail; không retry vô hạn |
| HTTP 404 | Phụ thuộc semantics endpoint; thường không retry ngay |
| HTTP 409 conflict | Đọc trạng thái/version rồi xử lý theo nghiệp vụ |

### 6.2. Timeout phải bao phủ toàn request

Một operation có thể gồm:

1. Chờ connection pool.
2. DNS/connect/TLS.
3. Gửi request.
4. Chờ response.
5. Parse body.

Timeout cần phân biệt các giai đoạn nếu client hỗ trợ. Một timeout chỉ áp dụng cho socket read có thể không giới hạn thời gian chờ connection pool hoặc queue trước request.

### 6.3. Retry với backoff và jitter

Một policy cơ bản:

\[
delay_n=\min(maxDelay,baseDelay\times2^n)+jitter
\]

Trong đó n là số lần retry đã thực hiện. Jitter giúp nhiều worker không retry đồng loạt sau một outage.

Retry cần:

- Giới hạn số lần và tổng thời gian retry.
- Tôn trọng Retry-After nếu có.
- Chỉ retry lỗi được phân loại là transient.
- Có retry budget để tránh retry storm.
- Dùng idempotency key khi request có side effect.
- Có dead-letter hoặc terminal failure path sau khi hết retry.

### 6.4. Idempotency key

Với API tạo payment/order/job, gửi cùng một logical request nhiều lần cần trả về cùng kết quả hoặc không tạo side effect trùng. Client có thể gửi idempotency key ổn định theo logical operation:

```http
Idempotency-Key: order-901-capture-v1
```

Key không nên được tạo mới cho mỗi lần retry. Server phải lưu key cùng kết quả và bảo đảm xử lý duplicate một cách atomic trong phạm vi semantics đã cam kết.

Idempotency không tự giải quyết mọi race. Nếu cùng key được gửi đồng thời từ hai process, server cần khóa/unique constraint hoặc transaction để chỉ một operation được thực thi.

### 6.5. Rate limit và concurrency limit

Rate limit kiểm soát số request trong một khoảng thời gian; concurrency limit kiểm soát số request đang in-flight. Dịch vụ có thể áp dụng cả hai.

Nếu API cho phép 100 request/giây nhưng mỗi request mất 2 giây, để đạt 100 request/giây có thể cần khoảng 200 request đồng thời theo định luật Little trong điều kiện ổn định. Tuy nhiên, không nên tự tăng concurrency nếu provider có giới hạn riêng hoặc latency đang tăng.

Khi nhận 429 hoặc queue wait tăng, pipeline cần giảm tốc thay vì chỉ thêm worker.

## 7. Ghép nhiều nguồn và xử lý bất đồng bộ

Một operator có thể cần dữ liệu từ database và API:

```mermaid
flowchart TD
    E["Order event"] --> D["Load customer from DB"]
    E --> A["Fetch risk score from API"]
    D --> J["Join by customerId"]
    A --> J
    J --> O["Enriched order"]
```

Hai nhánh có thể chạy song song nếu độc lập. Khi ghép kết quả, cần xác định:

- Chờ cả hai hay một nhánh là optional?
- Nếu một nhánh timeout, có dùng cache/fallback không?
- Dữ liệu từ hai nguồn có cùng snapshot/version không?
- Có thể trả partial result không?
- Timeout tổng của operator là bao nhiêu?
- Nếu caller cancel, các request con có được hủy không?

CompletableFuture giúp ghép công việc bất đồng bộ, nhưng không tự tạo transaction phân tán. Nếu database query thành công và API call thất bại, pipeline phải có policy cho partial completion, retry hoặc compensation.

## 8. Consistency giữa database, file và API

Một pipeline có thể đọc database, ghi file rồi gọi API. Ba hệ thống thường không cùng transaction. Không thể giả định một transaction ACID bao phủ cả ba chỉ vì chúng được gọi từ cùng một method.

### 8.1. Transaction boundary

Hãy xác định điểm commit ở từng hệ thống:

| Hệ thống | Ranh giới hoàn tất |
| --- | --- |
| Database | Transaction commit thành công |
| File | File hoàn tất, được publish/rename/manifest |
| HTTP API | Server xác nhận operation theo contract; có thể cần tra cứu trạng thái nếu timeout |
| Message broker | Output được commit và offset/ACK được xác nhận theo semantics |

### 8.2. Transactional outbox

Nếu một database update cần phát event để pipeline gọi API hoặc ghi file, có thể dùng transactional outbox:

1. Ghi business data và outbox row trong cùng database transaction.
2. Commit transaction.
3. Publisher đọc outbox và phát event.
4. Consumer xử lý event idempotently.
5. Đánh dấu outbox event đã publish theo giao thức phù hợp.

Outbox tránh khoảng trống giữa commit dữ liệu và publish event. Nó không bảo đảm message chỉ được gửi đúng một lần; publisher có thể gửi lặp, nên consumer vẫn cần deduplication/idempotency.

### 8.3. Saga và compensation

Nếu một workflow gồm nhiều side effect không thể đặt trong một transaction:

```mermaid
flowchart LR
    A["Reserve inventory"] --> B["Capture payment"]
    B --> C["Create shipment"]
    C --> D["Completed"]
    B -. "failure" .-> X["Release inventory"]
    C -. "failure" .-> Y["Refund / compensation"]
```

Saga mô hình hóa các bước đã commit riêng và hành động bù khi bước sau thất bại. Compensation không nhất thiết là rollback chính xác; ví dụ hoàn tiền là một nghiệp vụ mới, không xóa lịch sử capture.

Chỉ dùng saga khi nghiệp vụ chấp nhận consistency eventual và có định nghĩa rõ trạng thái trung gian, retry và compensation.

## 9. Checkpoint và exactly-once end-to-end

Checkpoint ghi nhận tiến độ đọc cùng state cần phục hồi. Nếu source offset được commit trước output, crash có thể làm mất output. Nếu output được ghi trước nhưng offset chưa commit, crash có thể khiến event được xử lý lại.

Một số cách phối hợp:

- Transaction bao gồm output và offset nếu broker/database hỗ trợ tích hợp phù hợp.
- Idempotent sink với key/version để ghi lặp an toàn.
- Outbox/inbox pattern để phối hợp message và database.
- Deduplication table ghi event ID cùng kết quả trong một transaction.

Không nên tuyên bố exactly-once chỉ vì broker hoặc framework có tính năng exactly-once ở một phạm vi. Cần nêu rõ boundary: source-to-state, state-to-sink hay end-to-end bao gồm cả side effect của API.

## 10. Bảo mật kết nối

Credential và dữ liệu đi qua connector cần được bảo vệ:

- Lưu secret trong secret manager hoặc cơ chế cấu hình an toàn, không hard-code trong source.
- Dùng TLS cho kết nối mạng và xác minh certificate.
- Áp dụng least privilege cho database account và API token.
- Tách credential theo môi trường và service.
- Rotate credential và có quy trình thu hồi.
- Không ghi password, token, full authorization header hoặc dữ liệu nhạy cảm vào log.
- Giới hạn network egress và endpoint được phép gọi.
- Validate input từ file/API như dữ liệu không tin cậy.
- Dùng encryption at rest cho file/state nếu yêu cầu bảo mật.

### 10.1. SQL injection

Không nối chuỗi input vào SQL:

```java
// Avoid: SQL injection risk
String sql = "SELECT * FROM orders WHERE customer_id = '"
        + customerId + "'";
```

Dùng parameterized query:

```java
String sql = "SELECT * FROM orders WHERE customer_id = ?";
PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, customerId);
```

Tên bảng/cột thường không thể bind như value parameter; nếu cần chọn động, dùng allowlist cố định thay vì lấy trực tiếp từ input.

### 10.2. File path traversal

Không ghép tên file do người dùng cung cấp vào thư mục gốc rồi mở trực tiếp. Chuẩn hóa path, kiểm tra nó vẫn nằm dưới root cho phép và áp dụng allowlist tên/extension nếu phù hợp. Cần xét symlink và race condition khi môi trường cho phép người khác thay đổi filesystem.

## 11. Quản lý lifecycle và tài nguyên

Connector thường sở hữu connection pool, HTTP client, file handle, thread pool hoặc subscription. Cần xác định owner và lifecycle:

- Tạo client/pool một lần theo lifecycle service, không tạo theo từng event.
- Đóng file handle sau khi hoàn tất hoặc cancel.
- Đóng HTTP/database client khi ứng dụng shutdown.
- Giới hạn số connection, request và file descriptor.
- Dùng timeout khi acquire resource.
- Trả resource trong finally/try-with-resources.
- Không đóng shared client từ một operator nếu operator khác còn dùng.

Với stream vô hạn, cần cancellation và graceful shutdown để ngừng nhận input, drain công việc đang chạy trong giới hạn thời gian, commit checkpoint rồi đóng connector.

## 12. Backpressure và bounded buffering tại ranh giới I/O

Nguồn có thể phát nhanh hơn sink ghi được. Nếu adapter đọc không giới hạn và đưa vào queue không giới hạn, heap sẽ tăng cho đến khi GC hoặc process gặp sự cố.

Nếu arrival rate \(\lambda\) lớn hơn service rate \(\mu\), backlog tăng:

\[
\frac{dQ}{dt}\approx\lambda-\mu
\]

Các biện pháp:

- Bounded queue và request/poll theo batch nhỏ.
- Giới hạn số request đồng thời đến API/database.
- Pause/resume source khi downstream đầy.
- Dùng broker hoặc durable spool cho backlog cần giữ lâu.
- Giảm batch size khi memory hoặc latency vượt ngưỡng.
- Reject hoặc dead-letter theo policy khi không thể nhận thêm.

Không phải connector nào cũng truyền backpressure xuyên mạng. Nếu API source không hỗ trợ pause, có thể cần rate limit ở client hoặc tiếp nhận vào durable queue có capacity rõ.

## 13. Quan sát kết nối và chất lượng dữ liệu

Metrics nên được gắn theo connector/dependency, không chỉ theo toàn pipeline:

| Metric | Ý nghĩa |
| --- | --- |
| connector_requests_total | Số request đọc/ghi |
| connector_errors_total | Lỗi theo loại connector |
| connector_latency | Độ trễ kết nối/request |
| connection_pool_active | Connection đang sử dụng |
| connection_pool_wait | Thời gian chờ connection |
| source_records_read | Số record đã đọc |
| sink_records_written | Số record đã ghi |
| source_lag | Độ trễ so với vị trí nguồn |
| checkpoint_age | Tuổi checkpoint gần nhất |
| retry_total | Số lần retry |
| dead_letter_total | Số record đưa vào dead-letter |
| schema_validation_failures | Record sai schema |
| duplicate_events_total | Event trùng bị loại |
| in_flight_requests | Request đang chờ/đang chạy |
| backpressure_duration | Thời gian bị điều tiết |

Log nên có correlation ID, event ID, connector name, operation và error category. Tránh ghi toàn bộ payload hoặc credential. Trace có thể liên kết source read, operator và sink write để tìm stage làm tăng latency.

### Đối soát dữ liệu

Với pipeline chuyển dữ liệu, nên theo dõi:

- Số record đọc và số record ghi.
- Số record bị reject/quarantine.
- Tổng amount/count theo partition hoặc time window.
- Source offset và sink commit version.
- Số file/object đã publish so với manifest.

Chênh lệch không nhất thiết luôn là lỗi nếu filter/drop được định nghĩa; nhưng mọi chênh lệch cần giải thích được bằng metric hoặc audit record.

## 14. Ví dụ Java: ghép database, file và API qua adapter

Ví dụ Java 17 dưới đây minh họa cấu trúc chương trình:

- Database adapter đọc một đơn hàng.
- File adapter ghi audit record.
- API adapter gửi dữ liệu enrich đến dịch vụ ngoài.
- CompletableFuture nối các stage I/O bất đồng bộ.
- Executor riêng giới hạn tài nguyên cho database, file và API.

Để ví dụ tự chứa và không phụ thuộc thư viện ngoài, các adapter dùng implementation giả lập. Trong ứng dụng thật, thay implementation bằng JDBC, NIO/file storage và HTTP client; giữ interface và orchestration ở mức phù hợp.

```java
import java.time.Instant;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class ExternalConnectionsPipelineDemo {
    record Order(
            String orderId,
            String customerId,
            long amountCents,
            Instant createdAt
    ) {}

    record Enrichment(String riskLabel, String region) {}

    record Output(
            String orderId,
            String customerId,
            long amountCents,
            String riskLabel,
            String region
    ) {}

    interface OrderRepository {
        Order findById(String orderId) throws Exception;
    }

    interface RiskService {
        Enrichment enrich(Order order) throws Exception;
    }

    interface AuditFile {
        void append(Output output) throws Exception;
    }

    static final class DemoOrderRepository implements OrderRepository {
        @Override
        public Order findById(String orderId) {
            return new Order(
                    orderId,
                    "customer-42",
                    125_000,
                    Instant.parse("2026-12-06T10:15:30Z"));
        }
    }

    static final class DemoRiskService implements RiskService {
        @Override
        public Enrichment enrich(Order order) throws InterruptedException {
            try {
                Thread.sleep(80); // Simulate remote I/O latency.
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw ex;
            }
            return new Enrichment("LOW", "APAC");
        }
    }

    static final class DemoAuditFile implements AuditFile {
        @Override
        public void append(Output output) {
            // Console output stands in for a file append in this demo.
            System.out.println("AUDIT " + output);
        }
    }

    private final OrderRepository repository;
    private final RiskService riskService;
    private final AuditFile auditFile;
    private final ExecutorService databaseExecutor;
    private final ExecutorService apiExecutor;
    private final ExecutorService fileExecutor;

    ExternalConnectionsPipelineDemo(
            OrderRepository repository,
            RiskService riskService,
            AuditFile auditFile,
            ExecutorService databaseExecutor,
            ExecutorService apiExecutor,
            ExecutorService fileExecutor) {
        this.repository = repository;
        this.riskService = riskService;
        this.auditFile = auditFile;
        this.databaseExecutor = databaseExecutor;
        this.apiExecutor = apiExecutor;
        this.fileExecutor = fileExecutor;
    }

    CompletableFuture<Output> process(String orderId) {
        CompletableFuture<Order> orderFuture =
                CompletableFuture.supplyAsync(() -> {
                    try {
                        return repository.findById(orderId);
                    } catch (Exception ex) {
                        throw new CompletionException(ex);
                    }
                }, databaseExecutor);

        return orderFuture.thenCompose(order -> {
            CompletableFuture<Enrichment> enrichmentFuture =
                    CompletableFuture.supplyAsync(() -> {
                        try {
                            return riskService.enrich(order);
                        } catch (Exception ex) {
                            throw new CompletionException(ex);
                        }
                    }, apiExecutor);

            return enrichmentFuture.thenApply(enrichment ->
                    new Output(
                            order.orderId(),
                            order.customerId(),
                            order.amountCents(),
                            enrichment.riskLabel(),
                            enrichment.region()));
        }).thenApplyAsync(output -> {
            try {
                auditFile.append(output);
                return output;
            } catch (Exception ex) {
                throw new CompletionException(ex);
            }
        }, fileExecutor);
    }

    public static void main(String[] args) {
        ExecutorService dbPool = Executors.newFixedThreadPool(2);
        ExecutorService apiPool = Executors.newFixedThreadPool(4);
        ExecutorService filePool = Executors.newFixedThreadPool(1);

        try {
            ExternalConnectionsPipelineDemo pipeline =
                    new ExternalConnectionsPipelineDemo(
                            new DemoOrderRepository(),
                            new DemoRiskService(),
                            new DemoAuditFile(),
                            dbPool,
                            apiPool,
                            filePool);

            Output result = pipeline.process("order-901").join();
            System.out.println("RESULT " + result);
        } finally {
            dbPool.shutdown();
            apiPool.shutdown();
            filePool.shutdown();
            try {
                dbPool.awaitTermination(5, TimeUnit.SECONDS);
                apiPool.awaitTermination(5, TimeUnit.SECONDS);
                filePool.awaitTermination(5, TimeUnit.SECONDS);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }
    }
}
```

Lưu thành `ExternalConnectionsPipelineDemo.java`, biên dịch và chạy trên JDK 17+:

```text
javac ExternalConnectionsPipelineDemo.java
java ExternalConnectionsPipelineDemo
```

Kết quả:

```text
AUDIT Output[orderId=order-901, customerId=customer-42, amountCents=125000, riskLabel=LOW, region=APAC]
RESULT Output[orderId=order-901, customerId=customer-42, amountCents=125000, riskLabel=LOW, region=APAC]
```

### Phân tích ví dụ

- OrderRepository, RiskService và AuditFile là port/interface mà pipeline sử dụng.
- Implementation demo mô phỏng DB, API và file; production thay bằng adapter thật.
- Mỗi loại I/O có executor riêng để cấu hình concurrency độc lập.
- thenCompose nối một tác vụ bất đồng bộ phụ thuộc kết quả đọc database.
- thenApplyAsync chuyển output sang executor dành cho file.
- Lỗi từ adapter được bọc trong CompletionException để truyền qua CompletableFuture.

Ví dụ chỉ minh họa cách ghép adapter và stage. Nó chưa triển khai transaction giữa database, file và API; chưa có timeout, retry, idempotency, bounded queue hoặc durable checkpoint. Trong production, cần bổ sung các semantics đó theo yêu cầu nghiệp vụ. Đặc biệt, nếu file append thành công nhưng caller timeout trước khi nhận kết quả, retry có thể ghi dòng trùng; audit sink cần event ID hoặc cơ chế deduplication.

## 15. Mẫu xử lý lỗi theo connector

Không nên dùng một retry policy giống nhau cho mọi connector:

| Connector | Lỗi thường gặp | Hành vi |
| --- | --- | --- |
| Database source | Connection reset, deadlock, snapshot expired | Retry transaction/read chunk phù hợp; kiểm tra snapshot và cursor |
| Database sink | Unique violation, serialization failure, timeout | Phân loại constraint vs transient; upsert/idempotency |
| File source | File thiếu, file đang ghi, parse error | Chờ manifest/ready marker; quarantine record lỗi |
| File sink | Disk full, permission, partial write | Không publish file tạm; cleanup/retry theo file identity |
| External API | 429, timeout, 5xx, 4xx | Backoff/jitter; tôn trọng Retry-After; không retry validation |
| Message broker | Rebalance, redelivery, commit failure | Khôi phục offset; xử lý duplicate; commit sau output |

### 15.1. Phân loại lỗi

Có thể chuẩn hóa thành:

- **Transient:** có khả năng tự hết, ví dụ network reset hoặc 503.
- **Permanent:** request/schema/permission sai, retry không giúp.
- **Conflict:** version hoặc trạng thái nghiệp vụ xung đột; cần đọc lại và quyết định.
- **Resource exhaustion:** pool cạn, disk full, rate limit; cần backpressure hoặc giảm tải.
- **Data quality:** record sai định dạng; quarantine để xử lý riêng.

Lỗi permanent không nên được retry vô hạn. Lỗi transient cũng cần retry budget để tránh tạo tải lớn hơn khi dependency đang suy giảm.

## 16. Kiểm thử adapter và pipeline

Kiểm thử nên chia theo lớp:

### Unit test operator

- Dùng input canonical contract.
- Kiểm tra transform, filter, join và aggregate.
- Không cần kết nối thật đến database/API.

### Contract test adapter

- Kiểm tra mapping schema và kiểu dữ liệu.
- Kiểm tra null/missing field.
- Kiểm tra status/error mapping.
- Kiểm tra pagination, cursor, version và idempotency header.

### Integration test

- Database transaction rollback/commit.
- File partial write và atomic publish.
- API timeout, 429, 5xx và duplicate request.
- Broker redelivery, checkpoint và consumer restart.

### Failure/recovery test

- Process crash giữa source read và sink commit.
- Process crash sau output commit nhưng trước offset commit.
- File được thay thế khi job đang đọc.
- API đã thực hiện side effect nhưng response bị mất.
- Credential hết hạn hoặc bị rotate.
- Queue đầy và downstream chậm.

Kiểm thử nên xác nhận cả dữ liệu đầu ra lẫn số lượng side effect, offset/checkpoint và trạng thái retry/dead-letter.

## 17. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Để operator tự mở connection mỗi event | Tốn tài nguyên và khó kiểm soát | Adapter quản lý pool/client theo lifecycle |
| Không có canonical contract | Logic nghiệp vụ phụ thuộc format từng nguồn | Chuẩn hóa schema và version |
| Đọc toàn bộ file/bảng vào memory | Heap tăng và dễ OOM | Streaming/chunk/keyset pagination |
| Dùng offset pagination trên bảng thay đổi liên tục | Bỏ sót hoặc đọc trùng row | Stable cursor, keyset hoặc snapshot |
| Commit offset trước output | Crash có thể làm mất dữ liệu | Phối hợp output commit và checkpoint |
| Retry API side effect không idempotent | Tạo order/payment/job trùng | Idempotency key và deduplication phía server |
| Ghi file final trực tiếp | Consumer có thể đọc file dở | Temp file, publish marker/manifest |
| Giả định rename object storage atomic | Consumer có thể thấy trạng thái không mong muốn | Versioned object và manifest/pointer |
| Retry mọi HTTP 4xx/5xx | Tăng tải và lặp lỗi permanent | Phân loại status và retry budget |
| Không giới hạn concurrency | Làm cạn connection pool hoặc quota API | Bulkhead, rate/concurrency limit |
| Ghi credential/payload vào log | Rò rỉ bí mật và dữ liệu | Secret management, redaction |
| Gọi nhiều hệ thống trong một transaction giả định | Không thể rollback đồng bộ | Outbox, saga và compensation |

## 18. Bài tập áp dụng

### Bài 1 — Chọn source strategy

Một bảng có 500 triệu đơn hàng cần bootstrap lần đầu, sau đó đồng bộ thay đổi liên tục. Nên kết hợp cách đọc nào?

**Gợi ý:** Consistent snapshot cho bootstrap kết hợp CDC bắt đầu từ vị trí log tương ứng để không bỏ sót thay đổi trong lúc snapshot.

### Bài 2 — Retry API

Client gửi yêu cầu tạo payment, server đã tạo payment nhưng response bị timeout. Có nên gửi lại request với idempotency key mới không?

**Gợi ý:** Không. Dùng lại idempotency key của logical operation và tra cứu/nhận lại kết quả cũ theo contract của server.

### Bài 3 — File chưa hoàn tất

Producer đang ghi CSV vào thư mục ingest; consumer thấy file xuất hiện nhưng file chưa ghi xong. Cần thiết kế gì?

**Gợi ý:** Ghi file tạm rồi publish bằng rename/ready marker/manifest sau khi đóng và xác minh file.

### Bài 4 — Checkpoint

Pipeline đã commit output vào database nhưng crash trước khi commit source offset. Khi restart, event được đọc lại. Cần gì để tránh duplicate?

**Gợi ý:** Sink idempotent theo event ID/version hoặc transaction phối hợp output và offset; chỉ dựa vào offset là chưa đủ.

### Bài 5 — Ghép DB và API

Database query thành công nhưng API enrichment timeout. Có nên rollback database read không?

**Gợi ý:** Read không nhất thiết cần rollback; cần policy retry/fallback/partial result và timeout tổng. Nếu database đã ghi side effect thì cần transaction/compensation rõ.

### Bài 6 — Bảo vệ downstream

API cho phép 50 request đồng thời và 200 request mỗi giây. Pipeline có 20 process. Cần giới hạn gì?

**Gợi ý:** Global concurrency budget không quá 50 và global rate limit không quá quota 200/s, có thể thêm local limit để bảo vệ từng process.

## 19. Checklist thiết kế kết nối ngoài

Trước khi triển khai, hãy xác định:

1. Source và sink là database, file, API hay broker?
2. Canonical data contract và schema version là gì?
3. Snapshot, cursor, offset hoặc change log được quản lý ra sao?
4. Connector có pagination/streaming và bounded buffering không?
5. Database transaction và isolation level nào phù hợp?
6. File được publish atomic hoặc qua manifest như thế nào?
7. API có timeout, retry budget, rate limit và idempotency key không?
8. Output commit và source checkpoint có được phối hợp không?
9. Duplicate, out-of-order và partial failure được xử lý ra sao?
10. Có cần outbox, inbox, CDC hoặc saga không?
11. Credential, TLS, least privilege và redaction được cấu hình thế nào?
12. Connection pool, executor và client lifecycle thuộc owner nào?
13. Backpressure/overflow policy là gì?
14. Metrics nào theo dõi lag, errors, retries và data reconciliation?
15. Có integration test cho crash giữa các ranh giới commit không?

## 20. Tổng kết

Thiết kế kết nối với database, file và dịch vụ ngoài bắt đầu từ việc xác định **data contract**, ranh giới trách nhiệm của source/operator/sink và semantics commit của từng hệ thống. Database cần snapshot, cursor, transaction và CDC; file cần schema, encoding, atomic publish và checkpoint theo format; API cần timeout, retry có phân loại, rate limit và idempotency.

Khi nhiều hệ thống cùng tham gia một workflow, không nên giả định có một transaction chung. Hãy phối hợp commit/checkpoint, dùng outbox/inbox hoặc saga khi phù hợp, giới hạn buffering và concurrency, đồng thời bảo vệ credential và dữ liệu. Adapter tốt che giấu chi tiết giao thức nhưng vẫn giữ nguyên những semantics quan trọng để pipeline có thể phục hồi và đối soát.

Một dataflow program đáng tin cậy không chỉ chuyển được dữ liệu giữa các hệ thống; nó phải xác định rõ dữ liệu nào đã đọc, dữ liệu nào đã commit, thao tác nào có thể retry, và cách chứng minh không bị mất hoặc nhân đôi kết quả sau sự cố.
