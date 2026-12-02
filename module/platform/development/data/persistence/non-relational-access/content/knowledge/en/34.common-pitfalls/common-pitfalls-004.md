# Thử lại mọi lỗi dù thao tác trước có thể đã hoàn tất

> **Chương: Lỗi thường gặp.** Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, Java truy cập MongoDB, Redis, Cassandra và Neo4j bằng nhiều driver, cơ chế timeout và chính sách nhất quán khác nhau. Một lỗi nguy hiểm là **cứ gặp exception hoặc timeout thì gửi lại thao tác ghi**, trong khi lần ghi trước có thể đã được server xử lý thành công. Bài này hướng dẫn nhận diện kết quả mơ hồ, phân loại thao tác, thiết kế idempotency và triển khai retry có kiểm soát để bảo toàn đúng đắn nghiệp vụ.

## 1. Tình huống: timeout không có nghĩa là chưa ghi

Một API xác nhận đơn hàng gọi MongoDB để chuyển trạng thái `PENDING → CONFIRMED`, đồng thời ghi lịch sử và phát sự kiện. Client Java gửi yêu cầu, chờ 2 giây rồi nhận `SocketTimeoutException`. Người viết code kết luận “database chưa xử lý”, lập tức chạy lại cùng thao tác.

Thực tế có thể xảy ra:

1. MongoDB nhận lệnh và hoàn thành cập nhật.
2. Phản hồi từ MongoDB bị mất, đến muộn hoặc connection bị đóng.
3. Driver báo timeout; Java không biết thao tác đã commit hay chưa.
4. Java gửi lệnh mới, có thể cộng số lần xử lý, tạo thêm hóa đơn, ghi thêm event hoặc tăng counter.

Nếu truy vấn chỉ là `set status = CONFIRMED`, chạy lại đôi khi nhìn như vô hại. Nhưng nếu đi kèm `$inc`, `INCR`, tạo UUID mới, thêm quan hệ graph, trừ số dư hay phát thông báo, tác động nghiệp vụ rất dễ lặp. Ngay cả thao tác gán cùng giá trị cũng có thể làm thay đổi `updatedAt`, TTL, write timestamp, version hoặc kích hoạt sự kiện khác.

```mermaid
sequenceDiagram
    participant C as Java client
    participant N as Network
    participant D as NoSQL server
    C->>N: Gửi lệnh ghi K
    N->>D: Chuyển K
    D->>D: Commit K thành công
    D--xN: ACK bị mất
    N--xC: Timeout
    Note over C: Không biết kết quả commit
    C->>N: Retry K như một lệnh mới
    N->>D: Chuyển K lần nữa
    D->>D: Có thể tạo tác động thứ hai
```

**Quy tắc nền tảng:** lỗi ở phía client mô tả điều client *quan sát được*, không luôn mô tả chính xác điều server *đã làm*. Vì vậy, phải phân biệt **“chưa thực hiện”**, **“đã hoàn tất”** và **“chưa xác định được kết quả”**.

### Hợp đồng nghiệp vụ ví dụ

Giả sử một yêu cầu `confirmOrder(tenant=T7, order=O42)` phải tạo **một** lần chuyển trạng thái, tăng phiên bản đơn hàng đúng một lần và phát một ý định `OrderConfirmed`. Khách hàng có thể gửi lại request do mất kết nối; hệ thống phải trả kết quả nhất quán cho cùng một ý định. Trên Redis cache, Cassandra read model và Neo4j graph, kết quả có thể đến muộn theo hợp đồng eventual consistency nhưng không được nhân đôi hiệu ứng.

## 2. Năm điểm có thể lỗi và ý nghĩa của chúng

```text
T0                 T1               T2                  T3              T4
Client chuẩn bị -> gửi qua mạng -> server thực hiện -> server commit -> client nhận ACK
    |                |                 |                    |              |
    |                |                 |                    |              +-- Có bằng chứng phản hồi
    |                |                 |                    +-- Commit có thể đã hoàn tất
    |                |                 +-- Có thể đang xử lý / đã từ chối
    |                +-- Không chắc gói đã đến
    +-- Lỗi trước khi gửi: có thể kết luận chưa gửi nếu có bằng chứng
```

| Thời điểm lỗi | Ví dụ | Điều có thể suy ra | Hành động phù hợp |
|---|---|---|---|
| Trước khi gửi, đã được xác nhận chắc chắn | Validate input thất bại ngay tại Java | Chưa có hiệu ứng ở database | Sửa input; nếu là lỗi nghiệp vụ thì không retry |
| Trong khi gửi hoặc chọn node | Connection reset, không rõ server đã nhận chưa | Có thể chưa gửi, cũng có thể đã gửi | Xem bảo đảm cụ thể của driver; mặc định coi ghi là mơ hồ |
| Server đang xử lý | Client vượt timeout, server vẫn chạy | Có thể thành công sau thời điểm client bỏ chờ | Tra cứu kết quả bằng định danh thao tác; retry chỉ nếu an toàn |
| Sau commit, trước ACK | ACK mất, quá hạn network | **Đã ghi nhưng client không biết** | Dedupe/idempotency; không tạo thao tác mới |
| Sau ACK nhưng trước khi trả HTTP | API crash sau khi database commit | Database thành công, người dùng tưởng thất bại | Client gửi lại cùng idempotency key; trả receipt đã lưu |

Không phải mọi exception được ném tại client đều được giải quyết chỉ bằng mã lỗi. Ví dụ, `ReadTimeout`, `WriteTimeout`, `SocketTimeout`, `TimeoutException` và `UnknownTransactionCommitResult` có ý nghĩa khác nhau theo driver và giai đoạn thực thi. Cần xem **loại thao tác, thời điểm, server acknowledgement, transaction/session và nhãn lỗi của driver**.

### Ba trạng thái cần có trong suy luận

- **FAILED chắc chắn:** hệ thống có bằng chứng rằng lệnh bị từ chối trước khi tạo hiệu ứng, chẳng hạn validation/permission error cụ thể. Không tự xem mọi `500` là FAILED.
- **COMMITTED chắc chắn:** có receipt bền vững, version hoặc bản ghi có định danh thao tác chứng minh hiệu ứng đã hoàn tất.
- **UNKNOWN:** không có bằng chứng đủ mạnh để kết luận. Cần tra cứu lại và dùng cùng định danh nếu có retry được bảo vệ.

Một lần đọc không tìm thấy kết quả **cũng chưa đủ** để kết luận chưa commit nếu phép đọc đi tới replica/cache chưa hội tụ hoặc nguồn vẫn còn xử lý yêu cầu.

## 3. Những câu lệnh retry mù thường gây hại

```java
// Sai: bắt mọi RuntimeException rồi chạy lại lệnh ghi.
for (int attempt = 0; attempt < 5; attempt++) {
    try {
        orderRepository.incrementProcessingCount(orderId);
        return;
    } catch (RuntimeException ignored) {
        // Có thể lần trước đã tăng bộ đếm rồi.
    }
}
throw new IllegalStateException("Failed");
```

Mẫu này mắc nhiều lỗi cùng lúc: không phân loại exception; không có idempotency key; không giới hạn tổng thời gian và tốc độ; không bảo vệ side effect; che nguyên nhân thực. Nếu server đã tăng counter nhưng mất ACK ở bốn lần đầu, tổng tăng có thể lớn hơn 1 dù API cuối cùng trả thành công hoặc báo lỗi.

Một biến thể khác trông có vẻ tốt hơn nhưng vẫn sai:

```java
// Vẫn có nguy cơ lặp vì mỗi lần thử tạo ID nghiệp vụ mới.
retryTemplate.execute(ctx ->
    paymentEvents.insert(new PaymentEvent(UUID.randomUUID(), orderId)));
```

Vì UUID thay đổi qua mỗi lần retry, hệ thống không nhận ra đó là cùng một ý định. Ngay cả khi thay UUID cố định, phải có **ràng buộc duy nhất** và logic xử lý duplicate; chỉ dùng khóa giống nhau mà database cho phép nhiều bản ghi vẫn có thể tạo lặp.

### Retry làm thay đổi gì?

| Thao tác | Nếu gửi lại sau timeout | Mức độ an toàn mặc định |
|---|---|---|
| Đọc theo ID, không có side effect | Có thể đọc lại; dữ liệu có thể đổi giữa hai lần | Thường an toàn về hiệu ứng ghi; vẫn cần deadline/rate limit |
| Gán cùng field với cùng giá trị | Giá trị cuối có thể giống nhau; trigger, timestamp và version có thể khác | Chỉ an toàn khi hợp đồng ghi và metadata xác nhận |
| Tạo mới với business ID duy nhất | Có thể bị duplicate-key; không biết lần trước đã tạo chưa | Cần so key + payload + receipt |
| `$inc` MongoDB hoặc `INCR` Redis | Tăng nhiều lần | Không an toàn nếu retry ứng dụng không được bảo vệ |
| Cassandra counter increment | Có thể tăng nhiều lần | Không an toàn với retry mù |
| `CREATE` node/relationship trong Neo4j | Có thể tạo bản sao | Cần constraint và thao tác idempotent |
| Gửi email/thanh toán/call external service | Side effect có thể lặp, khó bù | Cần quy tắc idempotency của đích và outbox/saga |
| Thay TTL/renew session | Có thể kéo dài hạn ngoài mong muốn | Phải định nghĩa lại mốc expire và version |

Đánh giá **toàn bộ hiệu ứng nghiệp vụ**, không chỉ câu SQL/CQL/Cypher/lệnh Redis cuối cùng. Một thao tác nhìn có vẻ idempotent ở database vẫn có thể làm consumer gửi thông báo hai lần khi event trùng.

## 4. Phân loại lỗi trước khi quyết định retry

Không có bảng mã lỗi chung áp dụng hoàn toàn chính xác cho mọi phiên bản MongoDB, Redis, Cassandra và Neo4j. Nhãn/exception từ driver là tín hiệu cần đọc cùng ngữ nghĩa thao tác.

| Nhóm | Ví dụ | Chiến lược |
|---|---|---|
| **Lỗi cố định của yêu cầu** | Input sai, BSON/JSON không hợp lệ, Cypher syntax error, CQL sai schema | Không retry nguyên request; sửa code/schema |
| **Lỗi xác thực/quyền** | Credentials sai, access denied, tenant bị chặn | Không retry dồn dập; xử lý cấu hình/quyền |
| **Xung đột nghiệp vụ** | Vi phạm unique constraint, CAS/LWT không được áp dụng | Đọc trạng thái và quyết định theo hợp đồng; duplicate có thể là receipt đã tồn tại |
| **Lỗi tài nguyên tạm thời** | Server overload, rate limit, replica chuyển vai trò, thiếu connection khả dụng ngắn hạn | Có thể retry thao tác an toàn, với budget và backoff |
| **Timeout/connection reset khi ghi** | Không nhận ACK hoặc mất kết nối sau gửi | Kết quả **mơ hồ**; phải có idempotency hoặc tra cứu đáng tin |
| **Lỗi commit transaction mơ hồ** | Transaction commit đã gửi nhưng client không biết kết quả | Theo cơ chế transaction của driver; tránh chạy lại toàn bộ side effect tùy tiện |
| **Hết deadline của người gọi** | HTTP client đã hủy, thời hạn request đã qua | Ngừng retry đồng bộ; dùng cơ chế theo dõi tiếp nếu đã ghi nhận bền vững |

**Không mặc định retry mọi HTTP 5xx**, vì `500` đôi khi được trả sau khi nguồn đã commit nhưng dịch vụ khác thất bại. `429` hoặc `503` có thể gợi ý overload; dù vậy, với thao tác ghi, chỉ retry nếu đã có cơ chế chống lặp. `Retry-After` là tín hiệu điều tiết khi giao thức có cung cấp, cần tính vào deadline của yêu cầu.

Một hệ thống tốt có **policy theo operation**: đọc cache, ghi trạng thái có điều kiện, counter increment, tạo thanh toán, cập nhật projection và khôi phục transaction có chính sách khác nhau. Việc chọn `maxAttempts=3` trên mọi repository là một dấu hiệu cần xem lại.

## 5. Idempotency key: cùng một ý định chỉ tạo hiệu ứng hợp lệ một lần

Một request có thể có nhiều HTTP attempts nhưng phải mang **cùng định danh nghiệp vụ**. Thường gọi là `Idempotency-Key` hoặc `operationId`.

```text
POST /orders/O42/confirm
Idempotency-Key: 8b7c1e4a-...

Body: { "tenantId": "T7" }

Lần 1: client timeout sau commit.
Lần 2: client gửi lại cùng key và payload.
Server: tìm receipt cũ, trả cùng kết quả đã ghi, không tạo hiệu ứng mới.
```

### 5.1. Cấu trúc bền vững đề xuất

Một command log/receipt có thể chứa:

| Field | Ý nghĩa |
|---|---|
| `tenantId` / `callerScope` | Tránh trùng khóa giữa tenant và rò rỉ kết quả |
| `idempotencyKey` | Định danh ổn định cho một ý định |
| `requestHash` | Kiểm tra cùng key nhưng payload đã đổi |
| `state` | `PENDING`, `COMMITTED`, `REJECTED` hoặc trạng thái nghiệp vụ xác định |
| `resourceId` / `resultVersion` | Tra cứu hiệu ứng đã commit |
| `responseCode` / `resultReference` | Trả lại kết quả hợp đồng cho retry |
| `createdAt` / `expiresAt` | Theo dõi retention và dọn metadata |
| `lastError` | Phục vụ vận hành; không chứa secret hay dữ liệu nhạy cảm |

Cần **unique constraint/index trên phạm vi khóa** (chẳng hạn `tenantId + idempotencyKey`) và thao tác claim/commit nguyên tử theo cơ chế database. Nếu chỉ `SELECT` xem có key, sau đó mới `INSERT` trong hai bước không bảo vệ concurrency, hai request đồng thời vẫn có thể cùng bắt đầu hiệu ứng.

Khi cùng key đến lại:

1. Payload hash **khác** → từ chối conflict, không tự coi là yêu cầu mới.
2. Receipt **COMMITTED** → trả kết quả đã lưu, không chạy effect lần nữa.
3. Receipt **REJECTED** → trả kết quả từ chối nhất quán, theo chính sách.
4. Receipt **PENDING** → báo đang xử lý hoặc đợi có giới hạn; cần cơ chế lease/fencing và phục hồi khi worker chết.
5. Chưa thấy receipt → chỉ được khởi tạo nếu hệ thống đảm bảo không có commit đang vô hình hoặc thao tác đã được chuẩn hóa thành idempotent ở phía server.

**TTL của idempotency key phải lớn hơn cửa sổ retry tối đa** và phù hợp thời gian tồn tại hiệu ứng nghiệp vụ. Xóa receipt quá sớm có thể cho phép một yêu cầu cũ được thực hiện lần thứ hai; cũng không nên giữ dữ liệu nhạy cảm vô hạn. Nếu key được tái sử dụng sau một thời hạn có chủ đích, hợp đồng API phải nói rõ.

### 5.2. Lưu receipt và hiệu ứng trong cùng một transaction khi có thể

Ví dụ khi MongoDB là nguồn có thẩm quyền của đơn hàng: thay đổi `orders`, ghi `command_receipts` và tạo `outbox` cần được commit trong **cùng transaction MongoDB hỗ trợ**. Nếu cập nhật đơn trước, rồi mới tạo receipt ở lời gọi sau, crash giữa hai bước lại tạo một dual-write có nguy cơ lặp.

```mermaid
flowchart LR
    C["Client + stable key"] --> A["Java command handler"]
    A --> Q{"Receipt đã có?"}
    Q -- "COMMITTED" --> R["Trả receipt cũ"]
    Q -- "Key khác payload" --> X["Conflict"]
    Q -- "Chưa có" --> T["Transaction tại nguồn"]
    T --> O["Cập nhật trạng thái"]
    T --> I["Receipt + outbox"]
    I --> Z["Commit/ACK"]
    Z --> S["Relay sự kiện"]
    S --> D["Projection/cache idempotent"]
```

Đối với thao tác đi qua hai kho có nguồn sự thật khác nhau, không thể tùy tiện đặt receipt ở kho thứ ba rồi giả định nguyên tử. Phải thiết kế ranh giới nghiệp vụ thích hợp: saga, compensation có audit, hoặc một nguồn ghi có thẩm quyền với outbox cho phần dẫn xuất.

## 6. MongoDB: retryable writes và giao dịch có trạng thái commit mơ hồ

MongoDB driver hỗ trợ **retryable writes** cho một nhóm thao tác đủ điều kiện khi topology/phiên bản và cấu hình phù hợp. Cơ chế này dựa vào thông tin session/transaction để nhận diện retry **cùng một thao tác driver**; nó không đồng nghĩa rằng mọi vòng lặp ở code ứng dụng đều an toàn.

Ví dụ không nên dùng khi nhận timeout của một lần cập nhật:

```java
// Rủi ro: đây là hai thao tác do ứng dụng tự tạo nếu retry.
collection.updateOne(
    Filters.eq("_id", orderId),
    Updates.inc("processingAttempts", 1)
);
// Khi không rõ kết quả, gọi updateOne lần nữa như lệnh mới
// có thể khiến processingAttempts tăng hai lần.
```

`retryWrites=true` có thể giảm lỗi tạm thời cho **lệnh đủ điều kiện được driver tự retry**, nhưng không bảo vệ vòng lặp nghiệp vụ tạo lại request mới, các side effect ngoài MongoDB hay thao tác không đủ điều kiện. Cần tham khảo các quy định của driver/server đúng phiên bản để biết một loại lệnh có được retry tự động không.

### 6.1. Dùng điều kiện trạng thái và version

Đối với một bước chuyển trạng thái xác định, cập nhật có điều kiện giúp tránh lặp:

```javascript
// Mongosh - ví dụ đối với đơn hàng đã tồn tại.
db.orders.updateOne(
  { tenantId: "T7", orderId: "O42", status: "PENDING", version: 7 },
  {
    $set: { status: "CONFIRMED" },
    $inc: { version: 1 }
  }
);
```

Lần đầu áp dụng thành công làm `status=CONFIRMED, version=8`; lần lặp không còn khớp filter `PENDING, version=7`. Tuy nhiên `matchedCount=0` có thể do người khác cập nhật, bản ghi không tồn tại, sai tenant hoặc lần trước đã hoàn tất. **Không tự kết luận “thành công” chỉ vì update lần hai không khớp.** Đọc trạng thái gốc, so version và idempotency key để phân biệt.

Nếu một command có tác động tới nhiều document, có thể cần transaction bao trùm command receipt/outbox. Với transaction MongoDB, hai nhãn lỗi quan trọng là:

- `TransientTransactionError`: theo cơ chế API/driver được hỗ trợ, thường có thể chạy lại **toàn transaction** sau khi xác định an toàn của callback và tác động ngoài.
- `UnknownTransactionCommitResult`: kết quả commit chưa rõ; xử lý theo quy trình retry **commit của cùng transaction/session**, thay vì tự động tạo một transaction nghiệp vụ mới với side effect mới.

Các API giao dịch tiện ích của driver có thể đã có logic retry tương ứng; tránh chồng thêm các tầng retry độc lập ở Spring, repository và HTTP. Callback transaction có thể được chạy lại, nên **không** gửi email, gọi Redis hay phát event ra bên ngoài ngay trong callback với giả định chỉ chạy đúng một lần.

### 6.2. Unique key là bằng chứng, không phải đủ toàn bộ hợp đồng

Nếu insert gặp `DuplicateKeyException`, có thể request trước đã tạo bản ghi thành công, nhưng cũng có thể **một request khác** đã sử dụng cùng ID hoặc payload không giống nhau. Phải kiểm tra record theo tenant/operation key và request hash, rồi trả receipt phù hợp hoặc lỗi conflict. Không bắt mọi duplicate-key rồi trả `200 OK`.

## 7. Redis: `INCR` sau timeout có thể tăng hai lần

Ví dụ một API đếm số lần xử lý:

```text
INCR orders:O42:confirm-count
# Redis thực sự trả 1 nhưng ACK bị mất.
INCR orders:O42:confirm-count
# Redis thực sự trả 2.
```

Redis xử lý lệnh nhanh và tuần tự trên engine, nhưng **thành công ở server không đảm bảo response đến client**. Cơ chế timeout/reconnect của Lettuce/Jedis không làm một lệnh nghiệp vụ `INCR` tự trở thành idempotent.

### 7.1. Gộp kiểm tra operation ID và hiệu ứng ở Redis

Nếu hiệu ứng nghiệp vụ **chỉ** cần thực thi trong Redis, có thể dùng Lua script để đọc kết quả cũ hoặc thực hiện thay đổi với cùng key. Ví dụ minh họa cho counter, giả định các key đều được cấu hình đúng kiểu dữ liệu:

```lua
-- KEYS[1]: {T7:O42}:idem:req-123
-- KEYS[2]: {T7:O42}:confirm-count
-- ARGV[1]: TTL receipt (giây, số nguyên dương)
-- Cả hai key dùng chung hash tag trên Redis Cluster.
local existing = redis.call("GET", KEYS[1])
if existing then
    return tonumber(existing)
end

local counter = redis.call("INCR", KEYS[2])
redis.call("SET", KEYS[1], tostring(counter), "EX", tonumber(ARGV[1]))
return counter
```

Script giúp các lệnh bên trong được thực thi không bị xen ngang bởi command Redis khác; lần thực thi lại có thể đọc receipt đã tạo. Nhưng cần **thẩm định input, key type và lỗi runtime trước khi thao tác ghi**: script Lua bị lỗi sau một lệnh đã thay đổi dữ liệu **không tự rollback các lệnh trước**, nên không được hiểu Lua là giao dịch rollback nhiều bước. Với quy trình nhạy cảm, ưu tiên một mô hình dữ liệu/primitive nguyên tử có thể chịu mọi lỗi mong đợi, hoặc tách receipt và hiệu ứng ở nguồn giao dịch hỗ trợ hơn.

Đối với cache, thường nên coi Redis là dữ liệu dẫn xuất và phát invalidation sau commit nguồn bằng outbox/CDC; việc retry delete key đôi khi idempotent nhưng phải xét **race với cache fill** và TTL. Nếu cache update có version, so version nguyên tử trước khi thay payload; event v7 đến muộn không được ghi đè giá trị v8.

### 7.2. `SET NX` riêng lẻ chưa giải quyết mọi việc

Một số người triển khai:

```text
SET idem:req123 PENDING NX EX 300
# Nếu thành công, thực hiện thao tác nghiệp vụ ở database khác.
```

Nếu tiến trình chết **sau khi claim PENDING nhưng trước khi thực hiện nghiệp vụ**, request có thể mắc kẹt; nếu key hết hạn nhưng thao tác ở kho khác đã commit, một request cũ lại có thể chạy lần hai. Claim ở Redis và ghi MongoDB vẫn là **hai thao tác độc lập**. Cần receipt/lease/fencing, đối soát và thiết kế lại ranh giới nếu muốn đảm bảo chính xác.

## 8. Cassandra: write timeout, counter và giới hạn của batch

Cassandra thường có nhiều replica và consistency level. Với write timeout, phía coordinator có thể chưa thu đủ acknowledgement theo CL được yêu cầu, nhưng **một hoặc nhiều replica có thể đã nhận ghi**. Một lần retry không điều kiện là rủi ro, nhất là counter update và tác động phụ.

| Thao tác Cassandra | Điểm cần xét trước retry |
|---|---|
| `INSERT` cùng partition/clustering key và cùng nội dung | Có thể đạt trạng thái cuối tương đương trong một số điều kiện, nhưng timestamp, TTL, collection update và dữ liệu đang thay đổi có thể làm khác |
| `UPDATE` cùng giá trị | Không mặc định an toàn nếu write timestamp, TTL hoặc side effect cần giữ nguyên |
| Counter `counter = counter + 1` | Không idempotent: retry có thể tăng nhiều lần |
| LWT `IF ...` | Dùng điều kiện để bảo vệ invariant nhưng timeout vẫn cần xác minh state; không biến toàn luồng thành exactly-once |
| `BATCH` | Không phải transaction phân tán ACID bao phủ Redis/MongoDB/Neo4j; logged/unlogged và nhiều partition có chi phí/bảo đảm khác nhau |
| Ghi event theo ID duy nhất | Định danh cố định giúp chống nhân bản hàng, nhưng phải kiểm tra nội dung, thứ tự và retention |

Trong DataStax/Apache Cassandra Java Driver, metadata **idempotence** của statement cho phép driver xác định có thể thử lại/speculative execution theo chính sách hay không. Ví dụ, với Java driver tương ứng:

```java
// Ví dụ khi semantics của query thực sự idempotent.
SimpleStatement statement = SimpleStatement.builder(
    "INSERT INTO events_by_id (tenant_id, event_id, payload) VALUES (?, ?, ?)"
).addPositionalValues(tenantId, eventId, payload)
 .setIdempotent(true)
 .build();
```

Chỉ đặt `setIdempotent(true)` nếu cùng statement được gửi lại **thực sự không tạo hiệu ứng nghiệp vụ mới** với cùng ID, timestamp/TTL và concurrency phù hợp. Với counter hoặc lệnh tạo ID mới theo mỗi lần gọi, cần đánh dấu không idempotent. Việc driver thực hiện speculative execution hoặc retry không bảo đảm dữ liệu hội tụ theo hợp đồng nếu thao tác được đánh dấu sai.

Khi một lệnh `IF NOT EXISTS`/LWT có kết quả `[applied]=false`, đọc bản ghi hiện tại và so payload/operation key để phân biệt “lần đầu đã tạo rồi” với xung đột thật. Đừng coi `[applied]=false` là thành công cho mọi trường hợp. Đối với TTL Cassandra, lặp ghi có thể làm thay đổi thời điểm hết hạn; phải kiểm thử trường hợp cần giữ `expiresAt` gốc.

## 9. Neo4j: retry của transaction callback có thể chạy lại code của bạn

Neo4j Java Driver hỗ trợ managed transactions; `executeWrite` có thể chạy lại transaction function khi gặp một số lỗi transient theo retry policy. **Code trong callback có thể được gọi nhiều lần**, vì vậy side effect bên ngoài database phải được loại khỏi callback.

```java
// Sai: việc gửi email có thể xảy ra nhiều lần khi callback bị retry.
session.executeWrite(tx -> {
    tx.run("""
        MATCH (o:Order {tenantId: $tenantId, orderId: $orderId})
        SET o.status = 'CONFIRMED'
        """, parameters);
    emailService.sendOrderConfirmed(orderId);
    return null;
});
```

Cách phù hợp hơn: trong transaction Neo4j thực hiện các thay đổi graph và ghi trạng thái/event bền vững theo mô hình được hỗ trợ; gửi thông báo qua worker/relay riêng với idempotency ở đích. Nếu Neo4j chỉ là projection, giữ nguồn sự thật và outbox ở nguồn, rồi consumer áp dụng thay đổi graph.

Một thao tác `CREATE (o:Order {...})` sau timeout có thể tạo node trùng. `MERGE` giúp tìm hoặc tạo theo mẫu, nhưng an toàn dưới concurrency còn phụ thuộc **constraint uniqueness** và cấu trúc pattern. Với Neo4j:

```cypher
CREATE CONSTRAINT order_identity IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
```

Đây là cú pháp tham khảo cho các phiên bản Neo4j hỗ trợ composite uniqueness constraint; cần kiểm tra version và edition thật. Truy vấn cập nhật nên dùng parameter, tenant key, version guard và transaction phù hợp. Với đường đọc có replica, nên cân nhắc causal bookmarks khi kiểm tra “đã ghi hay chưa” để tránh đọc một bản sao chậm rồi retry nhầm.

Đặc biệt: tránh gọi `executeWrite` từ một retry wrapper thứ hai thiếu ngân sách tổng. Một lần HTTP có thể thành hàng chục lần chạy transaction khi các tầng đều retry, làm P99 và tải cluster tăng mạnh.

## 10. Khi ghi vào nhiều kho: outbox và consumer idempotent

Giả sử MongoDB là nguồn sự thật; Redis cache, Cassandra lịch sử đọc và Neo4j graph là dữ liệu dẫn xuất. Code kiểu sau dễ tạo **partial success**:

```java
mongoOrders.confirm(orderId);      // Commit thành công
redisCache.invalidate(orderId);    // Timeout
cassandraHistory.append(event);    // Không được gọi
neo4jGraph.upsert(orderId);        // Không được gọi
```

Nếu HTTP retry toàn bộ method, `mongoOrders.confirm` có thể chạy lại, trong khi trạng thái từng đích khác nhau. Thay vì cố tạo một giao dịch giả giữa bốn kho, thiết kế:

1. **Commit thay đổi nguồn và event outbox trong cùng transaction** tại nguồn hỗ trợ, mang `eventId`, `tenantId`, `aggregateId`, `aggregateVersion` và phiên bản schema.
2. **Publisher** phát event từ outbox, có retry/backoff và checkpoint; nếu crash sau publish nhưng trước mark-sent, event có thể được phát lại.
3. **Consumer** ở Redis, Cassandra và Neo4j xử lý trùng, kiểm soát thứ tự theo aggregate/version, ghi nhận lỗi không thể phục hồi.
4. **Reconciliation** so nguồn với projection theo version và mốc thời gian; replay/backfill có kiểm soát khi lag quá SLO.

```mermaid
flowchart LR
    A["Java command + operation key"] --> B["Nguồn có transaction"]
    subgraph T["Atomic source transaction"]
      B --> O["Order state"]
      B --> X["Outbox event"]
    end
    X --> P["Publisher / CDC"]
    P --> E["Broker: at-least-once"]
    E --> R["Redis cache"]
    E --> C["Cassandra history"]
    E --> N["Neo4j projection"]
    R --> Q["Version / reconciliation"]
    C --> Q
    N --> Q
```

**At-least-once delivery** có nghĩa event có thể được giao nhiều lần; consumer phải đảm bảo một event trùng không tạo hiệu ứng nghiệp vụ trùng. “Exactly once” ở một đoạn broker hoặc API nhất định không có nghĩa **exactly-once cho mọi hệ thống ngoài phạm vi giao dịch**.

Nếu hai kho đều giữ dữ liệu authoritative và mỗi bên có tác động nghiệp vụ riêng, cần saga/trạng thái nhiều bước, bù trừ có audit và quy tắc xử lý sự cố. Compensation không tương đương rollback ACID: một email đã gửi không thể “thu hồi”, và một điều chỉnh tài chính cần nghiệp vụ đối ứng rõ ràng.

## 11. Chính sách retry an toàn phải có ngân sách tổng

Sau khi **chứng minh thao tác retry an toàn**, mới lựa chọn policy. Một policy cho ghi idempotent có thể gồm:

- **Deadline tổng** tính từ thời điểm request bắt đầu; mọi lần retry, backoff và driver timeout đều phải nằm trong ngân sách.
- **Max attempts** nhỏ và có căn cứ (ví dụ tối đa 3 lần); không retry vô hạn tại API đồng bộ.
- **Exponential backoff + jitter** để tránh nhiều client đồng loạt retry trong một nhịp.
- **Phân loại exception**: chỉ retry nhóm transient cho operation đã bảo vệ; validation/auth/permission/schema lỗi phải fail rõ ràng.
- **Per-attempt timeout** và connection pool budget; không để một lần thử treo lâu hơn deadline tổng.
- **Tôn trọng tín hiệu overload** như `Retry-After` khi có và giảm load/circuit breaker.
- **Bảo toàn operation ID, payload hash và context** qua mọi attempt; không đổi key mỗi lần retry.
- **Một tầng sở hữu retry** hoặc có cấu hình giới hạn toàn bộ tầng; không chồng driver + library + HTTP retry vô tội vạ.

Một nguyên tắc để ước lượng: nếu ba tầng độc lập đều cấu hình 3 attempts, số thao tác phía dưới **có thể lên đến 27** cho một request. Con số này là giới hạn minh họa khi mỗi tầng thử đủ số lần; hiệu ứng thực tế còn phụ thuộc driver, timeout và luồng lỗi. Tăng retry không kiểm soát có thể làm outage kéo dài vì overload và connection pool cạn.

### 11.1. Ví dụ Java: retry dùng cùng key, tra cứu receipt và deadline

Đây là **khung logic** tách khỏi driver; `IdempotentCommandPort` chỉ được triển khai nếu phía server thật sự bảo đảm command được dedupe bền vững theo `tenant + operationKey`. `findReceipt` phải dùng đường đọc đủ nhất quán cho hợp đồng, nhưng receipt chưa thấy vẫn có thể là thao tác đang commit.

```java
import java.time.Duration;
import java.util.Optional;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

record Command(String tenantId, String orderId, String operationKey) {}
record Receipt(String orderId, long version) {}

interface IdempotentCommandPort {
    Receipt confirm(Command command) throws TransientCommandException;
    Optional<Receipt> findReceipt(String tenantId, String operationKey);
}

class TransientCommandException extends RuntimeException {
    TransientCommandException(String message) { super(message); }
}

final class SafeRetryCoordinator {
    private final IdempotentCommandPort port;

    SafeRetryCoordinator(IdempotentCommandPort port) {
        this.port = port;
    }

    Receipt execute(Command command) throws InterruptedException {
        long deadlineNanos = System.nanoTime()
            + Duration.ofSeconds(3).toNanos();
        TransientCommandException last = null;

        for (int attempt = 1; attempt <= 3; attempt++) {
            try {
                // Server phải dedupe theo cùng operationKey.
                return port.confirm(command);
            } catch (TransientCommandException e) {
                last = e;
                Optional<Receipt> receipt = port.findReceipt(
                    command.tenantId(), command.operationKey());
                if (receipt.isPresent()) {
                    return receipt.get();
                }

                // Receipt chưa xuất hiện không có nghĩa lần trước chưa commit.
                // Retry tiếp chỉ hợp lệ vì port.confirm thực sự idempotent.
                long remaining = deadlineNanos - System.nanoTime();
                if (remaining <= 0 || attempt == 3) {
                    break;
                }
                long capMillis = Math.min(400L, 50L << (attempt - 1));
                long jitterMillis = ThreadLocalRandom.current()
                    .nextLong(capMillis + 1);
                long sleepNanos = Math.min(
                    remaining, TimeUnit.MILLISECONDS.toNanos(jitterMillis));
                TimeUnit.NANOSECONDS.sleep(sleepNanos);
            }
        }
        throw new IllegalStateException(
            "Outcome still unknown; query by operation key", last);
    }
}
```

Trong ứng dụng thật, `findReceipt` cũng có thể lỗi hoặc timeout; cần policy riêng và mapping exception rõ. Code trên giả định thao tác `confirm` không tiếp tục vượt deadline vì **mỗi lời gọi driver đã cấu hình timeout riêng**; nếu không, deadline ở vòng lặp không đủ để bảo đảm kết thúc trong 3 giây. `InterruptedException` phải được truyền hoặc phục hồi cờ interrupt theo cấu trúc thực tế.

Khi quá hạn, trả trạng thái **UNKNOWN/PENDING** cho luồng có API hỗ trợ tra cứu (chẳng hạn `operationId`) và để reconciliation/worker xử lý tiếp. Không được nói “đã thất bại và rollback” chỉ vì Java cạn số lần thử. Với các thao tác không idempotent, tuyệt đối không đưa vào `IdempotentCommandPort` để hợp thức hóa retry bằng tên interface.

### 11.2. Không retry khi caller đã hết hạn và không có nghĩa vụ nền

Nếu request HTTP đã hủy, vẫn có tình huống server đang hoàn tất thao tác. Cần phân biệt **ngừng chờ kết quả đồng bộ** và **bỏ ý định nghiệp vụ**. Một command đã ghi bền vững trong outbox vẫn phải được xử lý ở nền theo hợp đồng, còn API có thể kết thúc với receipt/operation status. Không nên tạo thêm nhiều request đồng bộ sau khi deadline đã hết.

## 12. Kiểm thử lỗi “đã commit nhưng mất ACK”

Các unit test thuần logic giúp xác minh dedupe, nhưng lỗi này phải được kiểm tra cả ở lớp tích hợp bằng database/driver thật, fault injection và một điểm hook đáng tin cậy quanh commit.

### 12.1. Mô phỏng đơn giản bằng JUnit 5

Ví dụ sau tạo **một** hiệu ứng trước khi giả lập mất ACK, rồi nhận lại cùng operation key:

```java
import org.junit.jupiter.api.Test;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import static org.junit.jupiter.api.Assertions.*;

class LostAckIdempotencyTest {
    record Receipt(String key, int sequence) {}

    static final class FakeServer {
        private final Map<String, Receipt> receipts = new ConcurrentHashMap<>();
        private final AtomicInteger effects = new AtomicInteger();
        private boolean dropFirstAck = true;

        Receipt submit(String tenant, String operationKey) {
            String scopedKey = tenant + ":" + operationKey;
            Receipt receipt = receipts.computeIfAbsent(scopedKey,
                key -> new Receipt(key, effects.incrementAndGet()));

            if (dropFirstAck) {
                dropFirstAck = false;
                throw new RuntimeException("ACK lost after commit");
            }
            return receipt;
        }

        int effectCount() {
            return effects.get();
        }
    }

    @Test
    void sameKeyAfterLostAckDoesNotDuplicateEffect() {
        FakeServer server = new FakeServer();

        assertThrows(RuntimeException.class,
            () -> server.submit("T7", "req-123"));
        assertEquals(1, server.effectCount()); // Server đã commit.

        Receipt second = server.submit("T7", "req-123");
        assertEquals(1, second.sequence());
        assertEquals(1, server.effectCount()); // Không tăng thêm.
    }
}
```

Mục đích test là làm rõ **lỗi ở client không chứng minh server chưa ghi**. `FakeServer` sử dụng map in-memory nên không thể chứng minh crash consistency, unique index, transaction hay retry thực của MongoDB/Redis/Cassandra/Neo4j. Trong production, receipt phải được lưu bền vững và claim nguyên tử, không dựa vào boolean ở JVM.

### 12.2. Ma trận integration/fault-injection cần có

| Vị trí lỗi chủ động | Kỳ vọng sau retry cùng key |
|---|---|
| Lỗi trước khi server nhận yêu cầu | Một lần xử lý khi kết nối hồi phục |
| Server commit, ACK bị cắt | Receipt thể hiện đã commit, effect vẫn chỉ một |
| Driver timeout trong transaction commit | Dùng quy trình xác minh/retry commit đúng driver, không chạy lại side effect |
| HTTP server crash sau DB commit | Client gọi lại cùng key nhận kết quả đã lưu |
| Hai HTTP request cùng key đồng thời | Không tạo hai bản ghi/hiệu ứng; xử lý trạng thái đang làm |
| Cùng key nhưng payload khác | Conflict, không ghép nhầm hai nghiệp vụ |
| Publisher outbox crash sau broker ACK | Event có thể lặp nhưng consumer idempotent |
| Consumer nhận event v9 rồi v8 | Không ghi lùi projection |
| Lệnh Redis `INCR` ACK mất | Dedupe bảo đảm counter chỉ tăng một lần nếu hợp đồng yêu cầu |
| Cassandra LWT timeout | Đọc lại trạng thái, không đánh đồng timeout với `[applied]=false` |
| Neo4j managed transaction callback chạy lại | Không phát email hoặc side effect ngoài transaction trùng |
| Retry vượt budget khi DB overloaded | Dừng đúng hạn, metric và kết quả UNKNOWN rõ |

Với Java, có thể dùng JUnit 5, Testcontainers và Toxiproxy để chèn latency/cắt kết nối. Để tái hiện chính xác **commit thành công nhưng ACK mất**, đôi khi cần hook tại server/proxy hoặc test double có kiểm soát: cắt connection “ngẫu nhiên” chưa chứng minh commit đã xảy ra. Test phải quan sát dữ liệu nguồn, receipt và side effect thực tế trước khi kết luận.

Đối với read model eventual, dùng polling có thời gian tối đa (ví dụ Awaitility) để chờ `aggregateVersion` mục tiêu; không `Thread.sleep` cố định rồi suy từ một lần đọc. Kết quả đọc từ replica/cache cần được ghi rõ, vì “chưa thấy” có thể chỉ là propagation lag.

## 13. Quan sát hệ thống và xử lý sự cố retry storm

Một hệ thống có retry sai thường có biểu hiện: P99 tăng, cùng một trace sinh nhiều database calls, duplicate event, số kết nối chờ lớn, CPU/IO database cao và error rate không giảm sau khi tăng maxAttempts.

| Chỉ số | Vì sao quan trọng | Gợi ý phân tích |
|---|---|---|
| Attempts per logical operation | Phát hiện một lệnh nghiệp vụ bị chạy quá nhiều | Phân phối theo operation và store |
| Retry reasons | Phân biệt timeout, rate limit, conflict, auth | Cảnh báo retry các lỗi không retryable |
| Ambiguous outcomes | Bao nhiêu lệnh ghi không xác định kết quả | Có receipt và workflow tra cứu không? |
| Idempotency hit/miss/conflict | Đo yêu cầu được dedupe, key tái sử dụng sai | Nếu conflict tăng, xem bug client |
| Duplicate side effects | Phát hiện counter/event/quan hệ bị lặp | Đối soát theo business ID |
| Retry budget exhausted | Thao tác nào dừng vì hết deadline | Có hành vi UNKNOWN và follow-up không? |
| Pool wait/active connections | Retry gây nghẽn pool | So tải với throughput thật |
| Outbox pending age / consumer lag | Đồng bộ nhiều kho bị chậm | So với SLO freshness |
| Circuit breaker/overload | Xem retry có khuếch đại sự cố | Giảm attempt, thêm backpressure |
| P95/P99 latency | Thấy tác động của từng tầng retry | Đo end-to-end và server separately |

Không đưa `idempotencyKey`, `tenantId`, `orderId`, raw command hoặc token làm **metric label**: cardinality sẽ cao và có thể lộ dữ liệu. Lưu correlation ID trong trace/log đã giới hạn quyền, ghi operation fingerprint, số attempts và kết quả cuối. Khi xử lý production, không phát lại các lệnh tăng counter/thanh toán chỉ để “xem còn lỗi không”.

### Runbook ngắn khi thấy yêu cầu bị xử lý hai lần

1. **Chặn nguồn nhân bản:** tạm tắt tầng retry gây lặp hoặc route ghi có vấn đề; tránh tiếp tục tác động không thể đảo ngược.
2. **Xác định operation:** đối chiếu tenant, business ID, idempotency key, trace, thời điểm các attempt và receipt/transaction ID.
3. **Kiểm chứng nguồn:** đọc trạng thái có đủ consistency, kiểm tra version, event/outbox và số hiệu ứng; phân biệt double execution với double delivery/logging.
4. **Xác định cửa sổ lỗi:** ACK mất sau commit, callback tự retry, consumer lặp hay client tạo key mới mỗi attempt?
5. **Sửa trạng thái có kiểm soát:** với dữ liệu dẫn xuất có thể rebuild, replay/cập nhật theo version; với thanh toán hay dữ liệu authoritative cần đối soát/audit và thao tác bù trừ theo nghiệp vụ.
6. **Khóa lỗi tái diễn:** sửa phạm vi idempotency và unique constraint, retry policy, timeout budget, fault-injection test và cảnh báo duplicate.
7. **Xác minh:** cùng key gửi nhiều lần vẫn chỉ một hiệu ứng; các lỗi thực sự transient hồi phục trong giới hạn; trạng thái UNKNOWN được báo đúng.

## 14. Bài thực hành: sửa một API xác nhận đơn hàng

**Đề bài:** API Java xử lý `POST /orders/{id}/confirm`. Lớp hiện tại gọi `mongoOrders.setConfirmed()`, `redisCounters.incr()` và `neo4jRelations.create()`. Nếu có bất kỳ `RuntimeException` nào, method chạy lại tối đa năm lần. Khi proxy cắt ACK của lệnh Redis, giá trị counter tăng hai lần; đôi khi Neo4j xuất hiện quan hệ trùng.

**Yêu cầu thiết kế lại:**

1. Vẽ timeline cho lỗi trước commit và lỗi **sau commit nhưng mất ACK** ở từng kho. Với mỗi điểm, nêu trạng thái nào có thể đã được ghi và điều gì còn chưa rõ.
2. Chọn MongoDB là nguồn trạng thái có thẩm quyền của đơn hàng (trong bài thực hành). Tạo unique receipt theo `tenantId + idempotencyKey`, lưu request hash, kết quả/phiên bản đơn hàng và event outbox **trong transaction nguồn**.
3. Đổi API để nhận một key ổn định từ client. Gọi lại cùng key phải trả receipt cũ; cùng key nhưng body khác phải báo conflict.
4. Thay cập nhật đồng bộ Redis/Neo4j bằng consumer của outbox. Redis cập nhật cache/counter với idempotency; Neo4j dùng uniqueness constraint và version guard. Nếu counter chỉ là projection, cân nhắc tính lại từ nguồn thay vì cộng mù từng lần.
5. Đặt retry budget cho từng loại thao tác. Không retry lỗi validation/auth; timeout ghi phải dùng receipt hoặc semantics idempotent; tránh retry nhiều tầng không giới hạn.
6. Viết integration test cho **mất ACK sau commit**, hai request cùng key đồng thời, callback Neo4j được chạy lại, consumer nhận event hai lần và event sai thứ tự. Dùng dữ liệu riêng theo tenant.
7. Đo attempts per operation, idempotency hits, duplicate side effects, latency P95/P99 và outbox lag trước/sau thay đổi.

### Tiêu chí nghiệm thu

- Với một command và một idempotency key, **một** phiên bản đơn được commit theo trạng thái nghiệp vụ và chỉ một ý định outbox tương ứng.
- Client timeout rồi retry cùng key **không** tạo thêm side effect; có đường tra cứu khi kết quả còn UNKNOWN.
- Redis/Neo4j/Cassandra (nếu là projection) hội tụ theo version trong SLO đã thỏa thuận; duplicate delivery không làm dữ liệu sai.
- Retry có deadline, backoff/jitter và chỉ áp dụng khi chứng minh an toàn; quá hạn phải báo trạng thái đúng thay vì khẳng định rollback.
- Có bằng chứng test, trace và số liệu đối soát; không còn bản ghi/quan hệ trùng ngoài phạm vi được cho phép.

### Biểu mẫu phân tích lỗi

```text
Operation / tenant (ẩn danh) / stable idempotency key:
Thao tác chính và side effect:
Nguồn sự thật / các projection:
Attempt 1: gửi lúc / lỗi lúc / server ACK đã thấy?:
Trạng thái COMMITTED / FAILED / UNKNOWN và bằng chứng:
Receipt / payload hash / version ở nguồn:
Số lần retry ở HTTP, framework và driver:
Kết quả Redis / Cassandra / Neo4j và event outbox:
Các thao tác được xác định idempotent:
Timeout budget / backoff / retryable error classes:
Kết quả fault injection và đối soát:
Biện pháp ngăn lặp và trường hợp cần can thiệp:
```

## 15. Ghi nhớ

Không có quy tắc “gặp lỗi là thử lại” an toàn cho mọi lệnh NoSQL. **Timeout chỉ chứng minh client chưa nhận được kết quả đúng hạn, không chứng minh server chưa commit.** Muốn retry một thao tác ghi, phải chứng minh rằng lần lặp cùng ý định sẽ không nhân đôi hiệu ứng, dù request trước hoàn tất nhưng mất ACK hoặc callback transaction chạy lại.

Trong ứng dụng Java, hãy xác định ranh giới nguồn sự thật, dùng operation/idempotency key bền vững, thiết kế cập nhật có điều kiện hoặc transaction/receipt phù hợp, phân loại lỗi theo driver, đặt deadline/backoff và kiểm thử lỗi tại các cửa sổ commit. Khi dữ liệu được đồng bộ sang Redis, Cassandra hoặc Neo4j, xử lý duplicate delivery qua outbox, version và reconciliation. Một cơ chế retry tốt phải **giúp hệ thống hồi phục sau lỗi tạm thời mà vẫn giữ nguyên tính đúng đắn nghiệp vụ**.
