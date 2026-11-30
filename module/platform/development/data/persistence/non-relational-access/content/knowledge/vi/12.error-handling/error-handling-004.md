# Timeout sau khi gửi lệnh và nguy cơ ghi trùng khi thử lại

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — ứng dụng Java truy cập các kho NoSQL document, key-value, wide-column và graph qua MongoDB, Redis, Cassandra, Neo4j; thiết kế đọc/ghi, chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi.  
> **Chương:** Xử lý lỗi. Trọng tâm là **timeout xảy ra sau khi client đã gửi thao tác ghi**, cách nhận diện **kết quả chưa xác định**, và thiết kế retry không gây ghi trùng hoặc thực thi tác dụng phụ hai lần.

Khi Java gửi `INCRBY balance 100` đến Redis, server có thể đã tăng số dư rồi mới mất kết nối trước khi trả phản hồi. Java nhận timeout, nhưng **không thể kết luận lệnh thất bại**. Nếu Java gửi lại cùng lệnh mà không có cơ chế chống trùng, số dư có thể tăng hai lần. Tương tự, một lệnh `$inc` MongoDB, một counter update Cassandra, hay lệnh tạo node/quan hệ Neo4j có thể gây sai số hoặc dữ liệu trùng khi retry thiếu kiểm soát.

Câu hỏi quan trọng **không phải** “thử lại bao nhiêu lần?”, mà là: **“Nếu lệnh đầu tiên đã commit, việc gửi lại có an toàn không và làm sao xác minh kết quả?”**

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt timeout **trước khi gửi**, **sau khi gửi nhưng chưa biết commit**, và lỗi đã được store xác nhận rõ ràng.
2. Giải thích vì sao timeout, socket reset hoặc lỗi mất ACK **không chứng minh transaction đã rollback**.
3. Phân loại thao tác idempotent và không idempotent; biết điểm khác giữa retry của driver và retry ở tầng API, message consumer.
4. Thiết kế `operationId`/`idempotencyKey` ổn định, kiểm tra payload fingerprint, kho lưu kết quả, unique constraint và thời hạn chống trùng.
5. Chọn cơ chế phù hợp của MongoDB, Redis, Cassandra và Neo4j để không tạo thêm bản ghi hoặc áp dụng tăng/giảm lần hai.
6. Đặt retry budget, backoff, jitter, giới hạn tải và trạng thái `UNKNOWN/PENDING` khi chưa thể xác định kết quả.
7. Kiểm thử mất response **sau commit**, hai request đồng thời, failover, phát lại message và xung đột dùng lại idempotency key.

## 2. Timeout chỉ nói rằng client đã hết thời gian đợi

Một lệnh ghi có thể đi qua nhiều mốc:

```mermaid
sequenceDiagram
    participant A as Java client
    participant N as Network
    participant D as NoSQL server
    A->>N: Gửi WRITE, operationId=R42
    N->>D: Chuyển request
    D->>D: Validate, apply và commit theo policy
    D--xN: Response bị mất
    Note over A: Hết hạn chờ -> timeout
    Note over D: Dữ liệu có thể đã thay đổi
    A->>D: Đối soát operationId, không ghi tăng lần nữa ngay
    D-->>A: Applied / Not applied / Chưa xác định
```

Nếu client nhận lỗi **trước khi có bất kỳ attempt gửi nào**, nó có thể biết request chưa đến server. Nhưng trong nhiều thư viện bất đồng bộ/driver, một exception tổng quát không cho biết chắc chắn byte nào đã được gửi. Do đó ứng dụng không được suy ra “chưa gửi” chỉ từ thông báo `timeout`.

### 2.1. Các kết quả có thể xảy ra

| Thời điểm lỗi | Điều có thể xảy ra ở store | Phản ứng của Java |
| --- | --- | --- |
| Validation từ chối trước khi gọi driver | Chưa thực hiện thao tác ghi này | Trả lỗi đầu vào; không retry |
| Không thể chọn host hoặc kết nối trước khi gửi | Có thể chưa gửi lệnh, nhưng phải dựa vào bằng chứng cụ thể của driver | Thử lại nếu lỗi tạm thời và thao tác an toàn |
| Lệnh đã gửi, chưa nhận phản hồi | Có thể chưa chạy, đang chạy, đã commit hoặc đã abort | **UNKNOWN**; retry chỉ khi có idempotency/reconciliation |
| Store trả lỗi xác thực hoặc thiếu quyền | Lệnh bị từ chối theo loại lỗi cụ thể | Sửa credential/role; không retry vô hạn |
| Store trả xung đột version/unique key | Điều kiện nghiệp vụ không khớp hoặc ID đã có | Đọc/đối chiếu ID + payload; không tự giả định đã thành công |
| Store báo thành công theo ACK policy | Đã đạt điều kiện ACK của cấu hình | Ghi nhận kết quả, nhưng phân biệt ACK với độ bền qua failover |
| Client timeout ngay khi commit đang diễn ra | Outcome chưa biết; có thể commit sau lần đọc đối soát đầu | Trả trạng thái theo dõi; không kết luận “không tìm thấy = chưa ghi” |

**Điểm then chốt:** Một truy vấn tra cứu không tìm thấy bản ghi **không phải bằng chứng tuyệt đối** rằng attempt trước chưa hoặc sẽ không commit. Lệnh có thể còn đang chạy, dữ liệu replica chưa kịp cập nhật, hoặc truy vấn đọc sai consistency/routing. Nếu chưa có bằng chứng vững, giữ trạng thái chưa xác định.

### 2.2. Timeout ở ba lớp khác nhau

- **HTTP deadline:** Reverse proxy hoặc client HTTP ngừng đợi, nhưng Java API và database có thể tiếp tục xử lý.
- **Java driver timeout:** Client chờ kết nối, chọn node, nhận response hoặc fetch trang quá lâu; semantics hủy tác vụ phụ thuộc từng driver.
- **Server-side request/transaction timeout:** Engine quyết định chấm dứt công việc theo chính sách; phải xem response/transaction outcome cụ thể, không suy luận từ HTTP status.

Nếu HTTP client retry POST, API server retry driver, còn message consumer cũng tự retry, một thao tác nghiệp vụ có thể được **thực thi qua nhiều tầng**. Cần dùng một định danh xuyên suốt, không tạo ID mới ở mỗi tầng.

## 3. Phân biệt retry an toàn và ghi trùng

**Idempotent** là thuộc tính của *hiệu ứng quan sát được*: thực hiện cùng thao tác logic nhiều lần cho cùng một kết quả nghiệp vụ như thực hiện một lần, theo phạm vi đã định nghĩa.

| Thao tác | Gửi lại có an toàn tự nhiên? | Lý do/điều kiện |
| --- | --- | --- |
| `SET key "ACTIVE"` trên Redis | Thường cùng giá trị cuối, **nhưng** side effect về TTL/event/timestamp có thể khác | Phải xét policy expiration và lần ghi khác xen giữa |
| MongoDB `$set status="PAID"` | Cùng field value nhưng có thể ghi đè thay đổi mới | Cần điều kiện version và trạng thái cho cập nhật đồng thời |
| MongoDB `$inc balance by 100` | **Không**, nếu hai application attempts là hai lệnh logic độc lập | Hai lần sẽ cộng 200 nếu không dedupe |
| Redis `INCRBY balance 100` | **Không** | Tăng thêm lần hai |
| Cassandra `UPDATE col = constant` | Có thể hội tụ cùng giá trị nhưng timestamp/TTL/ghi đồng thời ảnh hưởng | Cần đánh giá idempotence theo statement và semantics thực tế |
| Cassandra `UPDATE counter = counter + 1` | **Không** | Counter update có thể cộng lặp |
| Neo4j `SET n.status = 'PAID'` | Giá trị cuối có thể giống, nhưng cần bảo vệ state transition | Không thay cho version/authorization |
| Neo4j `CREATE (o:Order ...)` | **Không** nếu không có ràng buộc/identity | Có thể tạo hai node trùng nghiệp vụ |
| API tạo đơn với `orderId` và unique constraint | Có thể **thiết kế** idempotent | ID ổn định, payload khớp, response được tái sử dụng |

**Cập nhật cùng giá trị không đủ để gọi toàn bộ API idempotent.** API còn có thể tăng version, cập nhật `updatedAt`, tạo audit log, gửi email, ghi outbox hoặc thực hiện thanh toán. Tất cả những hiệu ứng đó phải nằm trong thiết kế chống trùng.

### 3.1. Ba tầng retry

1. **Driver retry:** Một số driver và topology có cơ chế retryable command/transaction với định danh request/transaction của giao thức. Nó **không tự bao trùm mọi câu lệnh, thao tác nghiệp vụ hay lần POST mới**.
2. **Application retry:** Java service gọi lại repository method sau exception. Nếu mỗi lần sinh một `orderId` mới hoặc thực hiện `$inc` mới, có thể tạo hiệu ứng trùng dù driver riêng lẻ hoạt động đúng.
3. **Consumer/API retry:** HTTP gateway, user bấm gửi lần nữa, job queue phát lại event hoặc worker crash sau khi xử lý nhưng trước khi ACK. Cần chống trùng ở **biên nghiệp vụ**, không chỉ trong một kết nối.

Không bật ba cơ chế retry độc lập mà không có giới hạn tổng và idempotency chung.

## 4. Hợp đồng idempotency của một lệnh nghiệp vụ

Ví dụ API:

```http
POST /v1/orders
Idempotency-Key: 18f51b7c-7a08-45f2-8844-b783efb227a2
Content-Type: application/json

{
  "cartId": "cart-42",
  "amountMinor": 1999,
  "currency": "USD"
}
```

Backend dùng cùng key cho tất cả attempts của **một yêu cầu logic**, nhưng key mới cho một yêu cầu thực sự khác.

### 4.1. Những thành phần tối thiểu

| Trường/hợp đồng | Vai trò |
| --- | --- |
| `tenantId` / principal | Phạm vi bảo mật; không cho tenant khác tra kết quả |
| `operationId` hoặc `Idempotency-Key` | Định danh ổn định của **một** ý định nghiệp vụ |
| `payloadFingerprint` | Phát hiện cùng key nhưng payload khác |
| `state` | `IN_PROGRESS`, `SUCCEEDED`, `FAILED_FINAL` hoặc `UNKNOWN` tùy thiết kế |
| `resourceId` | ID đơn hàng/event/transfer được xác định trước hoặc lưu cùng operation |
| `result` | Kết quả đủ để trả lại cho retry mà không thực thi lại tác dụng phụ |
| `createdAt/expiresAt` | Thời hạn giữ dedupe phù hợp cửa sổ retry/replay và retention |
| `version` | Hỗ trợ compare-and-set/state transition khi nhiều worker tranh nhau |

**Ràng buộc duy nhất:** Ví dụ unique trên `(tenantId, operationId)` hoặc một ID duy nhất được namespace theo tenant. Nếu request cùng key có fingerprint khác, trả **409 Conflict** hoặc lỗi hợp đồng tương đương; không chọn ngẫu nhiên một payload rồi coi là thành công.

### 4.2. Máy trạng thái idempotency

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> IN_PROGRESS: Claim key duy nhất
    IN_PROGRESS --> SUCCEEDED: Commit nghiệp vụ
    IN_PROGRESS --> FAILED_FINAL: Lỗi nghiệp vụ đã xác nhận
    IN_PROGRESS --> UNKNOWN: Hết thời gian/chưa rõ commit
    UNKNOWN --> SUCCEEDED: Đối soát cho thấy đã commit
    UNKNOWN --> IN_PROGRESS: Chứng minh có thể tiếp tục an toàn
    UNKNOWN --> MANUAL_REVIEW: Không xác minh được
    SUCCEEDED --> SUCCEEDED: Retry cùng key -> trả kết quả cũ
    FAILED_FINAL --> FAILED_FINAL: Retry cùng key -> trả lỗi cũ
```

Đây là mô hình khái niệm. Với thao tác đã có transaction hỗ trợ, bước claim và ghi kết quả nên nằm **trong cùng ranh giới nguyên tử** với thay đổi nghiệp vụ. Nếu marker dedupe được ghi ở Redis nhưng đơn hàng nằm ở MongoDB, mất một trong hai store có thể làm lệch trạng thái: phải dùng outbox/saga hoặc cách chọn một nguồn sự thật thích hợp.

### 4.3. Vòng đời key và giới hạn retention

Một idempotency key hết hạn trước khi message cũ được phát lại **mở cửa cho duplicate**. Cần tính:

```text
dedupeRetention >= max(
    HTTP client retry window,
    queue redelivery/replay window,
    offline retry window,
    reconciliation window
)
```

Đây là yêu cầu thiết kế, không phải công thức bảo đảm tuyệt đối nếu dữ liệu marker bị mất hoặc clock/retention sai. Một số lệnh giá trị cao cần giữ **operation ledger** lâu dài, không chỉ cache TTL 24 giờ. Không tạo idempotency key chứa mật khẩu/PII; key phải có entropy đủ, được giới hạn kích thước và scoped theo tenant.

## 5. MongoDB: retryable write khác retry nghiệp vụ

### 5.1. `retryWrites` hỗ trợ nhưng không thay thế khóa nghiệp vụ

MongoDB có **retryable writes** cho những thao tác ghi được hỗ trợ, khi kết nối tới deployment và phiên bản phù hợp. Driver có thể thử lại thao tác theo định danh session/transaction trong giao thức khi gặp một số lỗi tạm thời. Cần hiểu:

- Không phải mọi lệnh/command đều thuộc danh sách retryable; transaction nhiều document có cơ chế retry riêng.
- Driver retry **cùng một thao tác giao thức** khác với việc API nhận một POST mới rồi tạo `insertOne` hoặc `$inc` mới.
- Nếu callback của `withTransaction` được chạy lại, external side effect bên trong callback cũng có nguy cơ chạy lại.
- Việc bảo toàn nghiệp vụ cần **unique ID, điều kiện cập nhật, document theo operation và kiểm tra outcome**.

### 5.2. Tạo đơn bằng ID ổn định và đọc đối soát

Ví dụ MongoDB Java Sync Driver. Giả sử `orders` là `MongoCollection<Document>` đã cấu hình với write concern đáp ứng nghiệp vụ, và `operationId` đã được xác thực:

```java
import com.mongodb.MongoException;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import org.bson.Document;

String operationId = request.operationId();  // Không đổi giữa các lần retry.
String fingerprint = request.payloadFingerprint(); // Hash canonical payload.
long amountMinor = request.amountMinor();

Document order = new Document("_id", operationId)
    .append("tenantId", tenantId)
    .append("payloadFingerprint", fingerprint)
    .append("amountMinor", amountMinor)
    .append("state", "CREATED");

try {
    orders.insertOne(order);
    return new OrderResult(operationId, "CREATED");
} catch (MongoException writeFailure) {
    // Cùng ID có thể đã được commit hoặc có request khác giành trước.
    // Truy vấn đối soát nên đọc từ nguồn và read concern phù hợp.
    Document existing = orders.find(
        Filters.and(
            Filters.eq("_id", operationId),
            Filters.eq("tenantId", tenantId)
        )
    ).first();

    if (existing != null) {
        String actual = existing.getString("payloadFingerprint");
        if (!fingerprint.equals(actual)) {
            throw new IllegalStateException(
                "Idempotency key reused with different payload"
            );
        }
        // Nếu API cần cùng response, lưu và đọc result đã commit.
        return new OrderResult(operationId, existing.getString("state"));
    }
    // Không tìm thấy không chứng minh lệnh đầu chưa/sẽ không commit.
    throw new UncertainWriteException(operationId, writeFailure);
}
```

`OrderResult`, `UncertainWriteException` và `request` là các kiểu/đối tượng ở tầng ứng dụng minh họa, không phải class sẵn có của driver. Cần xử lý riêng nếu truy vấn đối soát cũng lỗi, hoặc nếu chính sách phân quyền không cho biết record thuộc tenant khác. Kết quả `CREATED` ở đây là trạng thái ghi nhận trong document, **không** là cam kết thanh toán đã hoàn tất.

Trường `_id` là unique trong collection; với đa tenant, ID phải được namespace thích hợp hoặc dùng compound unique key theo schema. Giữ `operationId` cố định giúp lần gửi lại `insertOne` không tạo thêm document thứ hai. Nếu dữ liệu cần thể hiện một giao dịch chuyển tiền, **chỉ tạo được một document** chưa tự bảo đảm cập nhật số dư ở collection khác là nguyên tử; cần transaction và idempotency trong cùng phạm vi.

### 5.3. Ví dụ không an toàn: `$inc` sau timeout

```java
// Không có điều kiện idempotency:
accounts.updateOne(
    Filters.eq("_id", accountId),
    new Document("$inc", new Document("balanceMinor", 500))
);

// Nếu response timeout rồi ứng dụng chạy lại chính updateOne này,
// đây có thể là một thao tác ghi logic mới => balance tăng hai lần.
```

Muốn tăng tiền an toàn, tạo record chuyển tiền có `operationId` unique và cập nhật số dư trong **cùng MongoDB transaction** nếu mọi tài nguyên nằm trong deployment hỗ trợ. Nếu duplicate key được phát hiện, đối soát fingerprint/result thay vì tăng lại.

## 6. Redis: thao tác tăng và marker chống trùng trong một script

Lệnh `INCR`/`INCRBY` rất hữu ích nhưng **không idempotent**. Ví dụ:

```redis
INCRBY stock:sku-42:reserved 1
# Nếu lệnh đã chạy mà ACK mất, thử lại có thể làm reserved tăng 2.
```

### 6.1. Lua với một key dữ liệu và một key kết quả

Ví dụ giữ một đơn vị hàng bằng Redis Hash `stock:{sku-42}` và marker `op:{sku-42}:req-104`. Hai key có cùng hash tag `{sku-42}` để hoạt động trong một hash slot nếu triển khai Redis Cluster. Marker lưu số lượng đã xử lý để phát hiện retry cùng ID nhưng payload khác.

```java
import io.lettuce.core.ScriptOutputType;

String script = """
    local stockKey = KEYS[1]
    local opKey = KEYS[2]
    local qtyText = ARGV[1]
    local ttlSeconds = 604800

    if not qtyText:match('^[1-9]%d*$') then
        return -2
    end
    local qty = tonumber(qtyText)
    local maxSafe = 9007199254740991
    if qty == nil or qty > maxSafe then
        return -2
    end

    local recorded = redis.call('GET', opKey)
    if recorded then
        if recorded == qtyText then return 2 end
        return -3
    end

    local availableText = redis.call('HGET', stockKey, 'available')
    if availableText == false then return -4 end
    if availableText ~= '0'
       and not availableText:match('^[1-9]%d*$') then
        return -4
    end
    local available = tonumber(availableText)
    if available == nil or available > maxSafe then return -4 end
    if available < qty then return 0 end

    -- Đã kiểm tra miền số trước khi thay đổi state.
    redis.call('HINCRBY', stockKey, 'available', '-' .. qtyText)
    redis.call('SET', opKey, qtyText, 'EX', ttlSeconds)
    return 1
    """;

String[] keys = {
    "stock:{sku-42}",
    "op:{sku-42}:" + operationId
};
Long outcome = connection.sync().eval(
    script, ScriptOutputType.INTEGER, keys, String.valueOf(quantity)
);
// 1=đã áp dụng, 2=retry cùng nội dung, 0=không đủ hàng;
// -2=qty sai, -3=trùng ID với nội dung khác, -4=stock không hợp lệ.
```

`connection` là Lettuce connection đã được quản lý. Ví dụ dùng Lua number với miền tối đa `2^53 - 1` để tránh mất độ chính xác số nguyên trong các phép so sánh; `quantity` là số nguyên dương đã kiểm tra trước. **Không dùng trực tiếp script này làm toàn bộ nền tảng kế toán.** Có hai giới hạn quan trọng:

1. **Không có rollback khi script runtime error sau một lệnh ghi.** Redis thực thi script mà không xen ngang lệnh khác, nhưng việc `HINCRBY` đã chạy rồi `SET` marker thất bại vì OOM/permission hay vấn đề khác có thể để lại trạng thái chưa ghi marker. Cần preflight và fault testing; với bất biến tài chính nghiêm ngặt nên chọn store có transaction phù hợp.
2. **Marker có TTL và Redis replication có thể bất đồng bộ.** Sau khi marker hết hạn hoặc failover mất marker nhưng hiệu ứng stock còn, một retry trễ có thể áp dụng lần nữa. TTL phải phù hợp cửa sổ retry; nếu cần lưu hiệu ứng vĩnh viễn, giữ operation ledger bền hơn thay vì cache marker ngắn hạn.

Thao tác logic còn có thể liên quan cập nhật Redis và MongoDB. Một Lua script trên Redis **không** tạo transaction nguyên tử xuyên hai store.

### 6.2. `MULTI/EXEC` và `WATCH` có thay idempotency không?

`WATCH` giúp phát hiện key thay đổi trước `EXEC`, nhưng nếu `EXEC` đã chạy mà phản hồi bị mất, client vẫn có **unknown outcome**. `MULTI/EXEC` thực thi lệnh đã queue theo tuần tự không bị xen giữa; nó không tạo dedup tự động và không rollback mọi lệnh khi lỗi runtime. Vì vậy cần marker hoặc state machine nghiệp vụ, không chỉ đặt lệnh trong transaction Redis.

## 7. Cassandra: retry counter và LWT `IF NOT EXISTS`

Cassandra phân biệt statement idempotent và non-idempotent; Java driver có cơ chế retry policy, speculative execution và đánh dấu idempotence, tùy loại câu lệnh và cấu hình. **Không đánh dấu một statement là idempotent chỉ để nó được retry nhanh hơn**.

### 7.1. Câu lệnh dễ gây ghi trùng

```sql
UPDATE counters_by_account
SET event_count = event_count + 1
WHERE account_id = 'acc-42';
```

Đây là counter update: nếu response bị mất rồi cùng request được chạy lại, giá trị có thể tăng hai lần. Thậm chí với statement gán giá trị cố định, write timestamp, TTL, thứ tự cạnh tranh và side effect vẫn cần xét trước khi gán nhãn idempotent.

### 7.2. Ghi event có operation ID bằng LWT

Một thiết kế minh họa chọn bảng **event/operation là nguồn sự thật**, dùng khóa request ổn định:

```sql
CREATE TABLE transfer_requests (
    request_id uuid PRIMARY KEY,
    account_id text,
    amount_minor bigint,
    payload_hash text
);
```

Java Driver 4:

```java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

PreparedStatement insert = session.prepare(
    "INSERT INTO transfer_requests " +
    "(request_id, account_id, amount_minor, payload_hash) " +
    "VALUES (?, ?, ?, ?) IF NOT EXISTS"
);

Row row = session.execute(
    insert.bind(requestId, accountId, amountMinor, payloadHash)
).one();

boolean applied = row != null && row.getBoolean("[applied]");
if (applied) {
    // Ghi nhận operation mới tại ranh giới LWT của partition.
} else {
    // Operation ID đã tồn tại: đọc đối soát accountId,
    // amountMinor, payloadHash trước khi trả kết quả cũ.
}
```

`session` là `CqlSession` đã khởi tạo, `requestId` là UUID ổn định và các tham số đã được validate. LWT có chi phí đồng thuận và cần cấu hình consistency/serial consistency phù hợp topology. Chỉ có một event record nhờ `IF NOT EXISTS` **không có nghĩa** tổng số dư ở partition khác đã cập nhật cùng transaction.

Nếu phải tạo event và cập nhật account balance ở các partition khác nhau, Cassandra không cung cấp transaction ACID đa partition tổng quát như một RDBMS. Cân nhắc mô hình event ledger và materialized projection có consumer idempotent, hoặc đặt bất biến cần commit cùng nhau tại store hỗ trợ transaction tương ứng. Nếu chỉ dựa vào LWT claim key rồi chạy counter update riêng, một crash giữa hai bước có thể tạo operation “đã claim” nhưng chưa áp dụng.

### 7.3. LWT timeout cũng có thể chưa xác định outcome

Nếu coordinator timeout trong khi `IF NOT EXISTS` được đề xuất/chấp thuận, client không biết chắc transaction đã hoàn thành. Retry bằng **cùng** `requestId` có thể trả `[applied]=false` vì request trước đã ghi; lúc đó đọc row và xác minh fingerprint. Nếu đọc không thấy hoặc quorum không sẵn sàng, giữ trạng thái UNKNOWN, không tạo event ID mới.

Tránh mặc định `LOCAL_QUORUM` có nghĩa dữ liệu đã fsync ở mọi replica, hoặc `QUORUM` giúp ngăn duplicate khi **ứng dụng tạo request_id mới trên mỗi attempt**.

## 8. Neo4j: transaction retry và duplicate node/relationship

Neo4j Java Driver hỗ trợ managed transaction với `executeRead`/`executeWrite`. Driver có thể chạy lại callback đối với một số lỗi transient. Một callback ghi graph phải **không tạo tác dụng phụ ở bên ngoài** như gửi email hoặc charge payment.

### 8.1. `CREATE` với operation ID unique trong cùng transaction

Thiết lập schema trước bằng migration phù hợp:

```cypher
CREATE CONSTRAINT applied_operation_id IF NOT EXISTS
FOR (op:AppliedOperation)
REQUIRE op.id IS UNIQUE;
```

Giả sử một account node tồn tại và có property `balanceMinor` kiểu integer. Trong một transaction, tạo operation unique và cập nhật account:

```java
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;

String cypher = """
    MATCH (a:Account {id: $accountId})
    CREATE (op:AppliedOperation {
        id: $operationId,
        accountId: $accountId,
        deltaMinor: $deltaMinor
    })
    SET a.balanceMinor = a.balanceMinor + $deltaMinor
    RETURN a.balanceMinor AS balanceMinor
    """;

try (Session neoSession = neo4jDriver.session(
        SessionConfig.forDatabase("commerce"))) {

    long newBalance = neoSession.executeWrite(tx ->
        tx.run(cypher, Map.of(
            "accountId", accountId,
            "operationId", operationId,
            "deltaMinor", deltaMinor
        )).single().get("balanceMinor").asLong()
    );
}
```

Nếu request trùng ID được gửi lại sau khi lần đầu commit, unique constraint khiến lần `CREATE` tiếp theo không tạo operation mới và giao dịch bị từ chối; do đó **không được cộng thêm** trong transaction thành công thứ hai. Ứng dụng phải bắt lỗi constraint thích hợp, đọc `AppliedOperation` cùng ID và so sánh `accountId`/`deltaMinor`/fingerprint rồi trả kết quả cũ hoặc xung đột. Nếu query đối soát không đọc được, outcome vẫn chưa rõ.

**Lưu ý:** Unique ID chỉ chống lặp theo operation, không tự bảo đảm bất biến `balanceMinor >= 0`, không ngăn mọi loại cập nhật đồng thời sai và không bảo đảm số nguyên không overflow. Các bất biến đó cần điều kiện/locking/state transition riêng và test concurrency. Không thay ví dụ bằng `MERGE (op)` rồi **luôn** thực hiện `SET a.balanceMinor = a.balanceMinor + delta`, vì retry sẽ cộng lần nữa.

### 8.2. Graph transaction không bảo vệ side effect ngoài graph

Tạo node `Order` và relationship `PLACED` trong cùng database transaction là một phạm vi có atomicity, nhưng một message broker, Redis cache hoặc MongoDB collection nằm ngoài phạm vi. Nếu yêu cầu gửi event, dùng outbox/worker hoặc orchestration có idempotency thay vì gọi publish ngay trong managed callback.

## 9. Một API dùng nhiều NoSQL: nguồn sự thật và state machine

Một đơn hàng có thể gồm:

- MongoDB lưu đơn hàng và payment state.
- Redis cache inventory summary.
- Cassandra lưu event lịch sử.
- Neo4j chứa graph liên hệ khách hàng–đơn hàng.

Không có một khóa `Idempotency-Key` “ma thuật” tự khiến bốn store commit nguyên tử. Cần chọn **một nguồn sự thật cho quyết định nghiệp vụ**, và xây dựng luồng xử lý có trạng thái rõ:

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant A as Java API
    participant M as MongoDB (source of truth)
    participant W as Outbox Worker
    participant R as Redis/Cassandra/Neo4j
    C->>A: POST order, key=R42
    A->>M: Transaction: order + operation R42 + outbox
    M--xA: Commit response bị mất
    A->>M: Tra operation R42
    M-->>A: SUCCEEDED (cùng fingerprint)
    A-->>C: Kết quả của operation R42
    W->>M: Đọc outbox đã commit
    W->>R: Gửi cập nhật với eventId ổn định
    R-->>W: ACK / timeout
    W->>R: Retry (consumer dedupe eventId)
```

Đây là minh họa một kết quả **có thể** đối soát. Nếu MongoDB chưa trả lời, Java không được bịa một `SUCCEEDED`; hãy trả `PENDING/UNKNOWN` và endpoint kiểm tra.

### 9.1. Outbox không đồng nghĩa exactly-once transport

Worker có thể publish thành công rồi crash trước khi đánh dấu outbox đã gửi. Sau restart, event được publish lần nữa. Consumer cần lưu `eventId` và xử lý idempotent trong phạm vi store đích. Khi store đích thiếu transaction giữa dedupe và business effect, phải giải quyết khoảng trống bằng mô hình state hoặc reconciliation; **không tuyên bố exactly-once end-to-end chỉ vì dùng outbox**.

### 9.2. Side effect bên ngoài cần một định danh riêng

Gateway thanh toán có thể hỗ trợ idempotency key; nếu có, hãy truyền **paymentOperationId ổn định** khi retry yêu cầu thanh toán. Nếu gateway không hỗ trợ, cần quy trình tra trạng thái giao dịch/đối soát với nhà cung cấp. Không charge lần hai chỉ vì HTTP 504; không gửi email mỗi lần callback transaction bị retry.

### 9.3. Khi “at least once” là lựa chọn hợp lý

Một hệ thống có thể chấp nhận **phát lại ít nhất một lần + dedup** thay vì yêu cầu giao hàng exactly once trên mạng. Điều kiện là side effect phải có identity và có thể đối soát. Với cache Redis, nhiều lần invalidate cùng key có thể chấp nhận; với thanh toán, cập nhật số dư và chuyển hàng, phải bảo vệ mạnh hơn.

## 10. Chính sách retry có giới hạn

Retry không phải phản xạ dành cho mọi lỗi. Hãy lập bảng theo **nguyên nhân** và **tính idempotent** của thao tác:

| Nhóm lỗi | Retry ngay? | Hành động |
| --- | --- | --- |
| Thiếu cấu hình, sai credential, không có quyền | Không | Sửa cấu hình và quyền truy cập |
| Validation/domain rejection | Không | Trả lỗi có cấu trúc, giữ nguyên state |
| Duplicate key với cùng fingerprint | Không cần ghi lại | Trả kết quả đã lưu |
| Duplicate key với payload khác | Không | 409 Conflict/điều tra sử dụng sai ID |
| Version conflict/conditional update thất bại | Không retry mù | Đọc trạng thái mới, quyết định nghiệp vụ |
| Network reset/timeout sau gửi | Chỉ retry khi hiệu ứng được bảo vệ | Dùng cùng operationId, đối soát hoặc trả UNKNOWN |
| Cluster failover/not leader/temporary unavailable | Có thể, nếu operation idempotent | Bounded exponential backoff + jitter, theo deadline |
| Rate limit/overload | Có thể chờ theo retry-after | Tôn trọng ngân sách, tránh retry storm |
| Dữ liệu lỗi hoặc query/schema không hợp lệ | Không | Sửa code/schema, không lặp lại |

### 10.1. Tính tổng ngân sách thời gian

Giả sử API có deadline 1.500 ms (con số **minh họa**, không phải mặc định sản phẩm):

```text
Tổng deadline:          1500 ms
Attempt 1:              400 ms
Backoff + jitter:       ~100 ms
Attempt 2:              400 ms
Đối soát kết quả:       <= 300 ms
Dự phòng network/CPU:   còn lại trong deadline
```

Phải tính time chờ pool, chọn server, kết nối, TLS, các lần retry của driver và HTTP gateway. Tránh cấu hình 3 layers mỗi layer retry 3 lần thành 27 lần thực thi, nhất là khi cụm đang quá tải. Chỉ áp retry khi operation idempotent theo thiết kế; những con số timeout thực tế phải theo SLO và tải.

### 10.2. Pseudocode: retry dưới deadline và cùng ID

```java
record Command(
    String operationId,
    String payloadFingerprint,
    long amountMinor
) {}

Result executeSafely(Command command, Deadline deadline) {
    for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
        try {
            return repository.applyIfAbsent(command);
        } catch (PermanentFailure permanent) {
            throw permanent;
        } catch (OutcomeUncertain uncertain) {
            var confirmed = repository.findOperation(
                command.operationId()
            );
            if (confirmed.isPresent()) {
                return validateAndReuse(
                    confirmed.get(), command.payloadFingerprint()
                );
            }
            if (!deadline.hasTimeForAnotherAttempt()) {
                return Result.pending(command.operationId());
            }
            // Chỉ retry nếu applyIfAbsent có dedupe nguyên tử.
            backoffWithJitter(attempt, deadline);
        }
    }
    return Result.pending(command.operationId());
}
```

`Deadline`, `Result`, `repository`, exception và helper là **giao diện giả lập của ứng dụng**, không phải Java/driver API có sẵn. Từ “`findOperation` không thấy” không tự khẳng định request chưa commit: vòng retry **chỉ** an toàn vì `applyIfAbsent` phải có dedupe nguyên tử, cùng identity và payload check. Nếu chưa có điều kiện đó, trả UNKNOWN và đối soát bất đồng bộ thay vì thực hiện lại.

## 11. Phân loại HTTP response và trải nghiệm người dùng

| Trạng thái nghiệp vụ | Hành vi API gợi ý | Ý nghĩa |
| --- | --- | --- |
| Đã xác minh commit | `200/201` với resource ID và kết quả ổn định | Không chạy lại nếu retry cùng key |
| Request mới được nhận để xử lý | `202 Accepted` + operation status URL | Chưa cam kết nghiệp vụ đã hoàn tất |
| Đã xác minh từ chối vì dữ liệu sai | `400/422` tùy API | Không retry cùng payload chưa sửa |
| Dùng lại key với payload khác | `409 Conflict` | Client phải sửa cách quản lý key |
| Điều kiện version không khớp | `409/412` theo ETag/precondition | Đọc state mới hoặc giải quyết xung đột |
| Kết quả commit chưa rõ | `202/PENDING` nếu có state tracking; hoặc `503` với operation ID nếu không thể xác nhận | Không được trình bày như “chắc chắn chưa tạo đơn” |
| Store thiếu quorum/đang unavailable | `503` hoặc lỗi hợp đồng phù hợp | Giữ operation ID để không nhân đôi khi retry |

HTTP status chỉ là **hợp đồng giao diện**; bản thân `503`/`504` không chứng minh không có side effect. `202` cũng không được giả vờ là một queue bền nếu server chưa ghi nhận request theo chính sách đã hứa.

Frontend nên hiển thị “Đang xác minh” và cho tra cứu `GET /operations/{operationId}`. Nút “Thử lại” phải dùng **cùng key** cho cùng ý định, không sinh ID mới mỗi lần bấm.

## 12. Quan sát hệ thống: thấy được retries và duplicates

Để phát hiện sớm lỗi ghi trùng, tối thiểu nên đo:

- `operation_name`, `store`, phân loại lỗi, retry attempt count, timeout count, retry exhausted, outcome unknown count.
- `idempotency_hit`, `idempotency_conflict`, số operation còn `IN_PROGRESS` quá lâu, tỷ lệ reconciliation success.
- Command/transaction latency p50/p95/p99; tổng thời gian user request; connection pool wait; server selection/failover.
- Replication lag, write concern/consistency errors, commit errors và dấu hiệu mất quorum khi truy cập.
- Queue redelivery, outbox lag, event duplicate suppressed và số consumer side effect đã commit.
- Tỷ lệ unique constraint violation phân loại duplicate hợp lệ và payload conflict.

**Không dùng raw operationId, userId hay Redis key làm metric label cardinality cao.** Với trace/log điều tra, có thể lưu operationId theo chính sách bảo mật và ẩn payload/PII/credential. Log cần có mốc “attempt sent”, “response lost”, “reconciliation result” khi driver cung cấp bằng chứng, nhưng không tuyên bố đã commit chỉ vì log phía client ghi “sent”.

## 13. Kiểm thử bằng fault injection

Một test chỉ chạy đường thành công không thể chứng minh retry an toàn. Cần mô phỏng **mất ACK sau khi server đã commit**:

| Kịch bản | Cách tạo | Tiêu chí chấp nhận |
| --- | --- | --- |
| Timeout trước khi gửi | Chặn network ngay từ lúc connect | Không báo commit; retry đúng khi an toàn |
| Mất response sau commit | Proxy/driver test harness chặn phản hồi sau khi DB đã ghi | Chỉ có một hiệu ứng nghiệp vụ sau reconciliation/retry |
| Hai request cùng idempotency key | Chạy đồng thời bằng barrier | Tối đa một tác dụng; cả hai nhận cùng kết quả hoặc pending |
| Cùng key, payload khác | Gửi request thứ hai thay amount | 409 Conflict; không ghi đè record đầu |
| Key hết hạn sớm | Thử lại sau TTL của marker | Phát hiện nguy cơ duplicate; điều chỉnh retention/ledger |
| MongoDB driver và API cùng retry | Cấu hình retryable write + gửi lại POST | Unique identity ngăn tạo hai đơn |
| MongoDB `$inc` không dedupe | Chặn ACK rồi chạy lại | Test **chứng minh lỗi**: số dư tăng hai lần |
| Redis Lua marker + stock | Mất ACK sau script; retry cùng id | Không giữ hàng lần hai khi marker tồn tại |
| Redis script lỗi sau ghi | Cố ý gây lỗi ở lệnh thứ hai | Phát hiện **không có rollback**; cần xử lý thiết kế |
| Cassandra counter timeout | Ghi counter rồi mất phản hồi | Không auto-retry non-idempotent counter |
| Cassandra LWT replay | Lặp `INSERT ... IF NOT EXISTS` cùng UUID | Một event duy nhất; repeat nhận applied=false rồi đối soát |
| Neo4j managed retry | Mô phỏng transient exception/callback retry | Unique operation không tạo tác dụng cộng lần hai |
| Crash sau event publish | Worker crash trước khi ACK outbox | Consumer dedupe, không gọi payment/email hai lần |
| Failover/replica lag | Ghi rồi đổi primary/route đọc | Không coi một lần read missing là bằng chứng chưa commit |
| Nhiều lớp retry | HTTP + application + driver + consumer | Không gây retry storm; tổng attempts bị giới hạn |
| Kiểm tra trạng thái | GET operation khi store còn unavailable | API trả UNKNOWN/PENDING đúng, không xác nhận sai |

Thử nghiệm phá hủy/fault injection chỉ thực hiện trong môi trường được phép, có dữ liệu kiểm thử và khả năng phục hồi. Không chủ động làm mất gói tin hoặc ngắt primary production để học cơ chế retry.

### 13.1. Một kịch bản kiểm tra có thể lặp

```text
Given:
  balanceMinor = 1000
  operationId = "R42"
  deltaMinor = 200
When:
  attempt #1 commit thành công tại nguồn sự thật
  response bị chặn, Java nhận timeout
  attempt #2 dùng lại operationId "R42"
Then:
  balanceMinor = 1200 (không phải 1400)
  có đúng 1 operation ledger row cho R42
  payloadFingerprint của R42 khớp
  operation status được trả hoặc đối soát thành SUCCEEDED
  outbox/event đã phát có eventId ổn định, consumer xử lý 1 lần
```

Lặp lại với hai workers đồng thời, và khi primary thay đổi giữa các attempts. Ghi lại số lần driver thực sự gửi lệnh, số lần store commit và số side effect ngoài store; đếm HTTP response không đủ chứng minh invariant.

## 14. Bài tập thực hành

**Bối cảnh:** Một hệ thống Java quản lý chuyển điểm thưởng cho tài khoản người dùng. Source of truth phải cộng đúng `500` điểm **một lần** cho cùng thao tác. MongoDB chứa hồ sơ và operation ledger, Redis cache điểm, Cassandra lưu event, Neo4j lưu graph liên hệ. API gateway timeout 800 ms, nhưng DB có thể tiếp tục xử lý.

### Bài tập 1 — Phân tích tình huống

Người dùng bấm “Cộng 500 điểm”, Java gọi `$inc` và nhận timeout. Client bấm lại, API sinh một ID mới rồi gọi `$inc` lần nữa.

- Chỉ ra **những điểm tạo duplicate** ở client, API, driver, message consumer.
- Vì sao HTTP 504 không chứng minh lần đầu chưa commit?
- Đề xuất thay đổi hợp đồng API và bảng trạng thái operation.
- Nếu đọc lại balance thấy 1.500, có đủ để biết request nào đã ghi không? Giải thích.

### Bài tập 2 — Thiết kế nguồn sự thật và cache

Chọn một nguồn sự thật cho số điểm và xây quy trình:

1. Stable `operationId` và fingerprint theo user, delta, loại giao dịch.
2. Unique constraint/conditional insert kết hợp cập nhật số điểm trong cùng transaction boundary được store hỗ trợ.
3. Outbox event có `eventId` ổn định; cache Redis invalidate/update idempotent.
4. Consumer Cassandra/Neo4j có dedupe record trước tác dụng phụ, theo cơ chế có bảo đảm thực tế.
5. Trả kết quả cũ khi retry cùng key/payload, 409 nếu payload khác, PENDING khi chưa rõ.
6. Giới hạn retry theo deadline và không đổi durability/consistency khi quá tải.

### Bài tập 3 — Tạo test failure injection

Xây bộ test tối thiểu gồm mất response sau commit, hai request đồng thời cùng ID, payload conflict, crash sau publish và key hết hạn. Kỳ vọng:

```text
appliedBusinessEffects(operationId) == 1
recordedFingerprint(operationId) == originalFingerprint
noCrossTenantAccess == true
retryAttempts <= configuredBudget
noUnboundedPendingOperations == true
```

Giải thích công cụ/proxy test nào có thể chặn response **sau commit**, và phân biệt số liệu kiểm chứng từ nguồn sự thật với log phía client.

### Bài tập 4 — Phản biện thiết kế

Một đồng nghiệp đề xuất: “Cứ thêm ba lần retry với exponential backoff vào mọi thao tác MongoDB/Redis/Cassandra/Neo4j, vì dữ liệu NoSQL thường eventual consistency.”

Hãy chỉ ra vì sao đề xuất này sai đối với `INCRBY`, `$inc`, counter Cassandra, `CREATE` Neo4j, callback có external payment và thao tác có TTL. Sau đó nêu điều kiện cụ thể mà retry *được phép* dùng cho từng trường hợp.

## 15. Checklist trước khi triển khai

- [ ] Có định nghĩa rõ outcome **SUCCEEDED/FAILED_FINAL/UNKNOWN**, không xem timeout sau gửi là chắc chắn abort.
- [ ] Mỗi ý định nghiệp vụ có operation ID ổn định xuyên HTTP, Java, driver và consumer.
- [ ] Idempotency key được scope theo tenant/principal và kiểm tra payload fingerprint.
- [ ] Định danh/unique constraint hoặc CAS bảo vệ business effect **trong cùng transaction boundary** nơi có thể.
- [ ] Không retry mù `$inc`, `INCRBY`, Cassandra counter update hoặc Cypher `CREATE`.
- [ ] Hiểu phạm vi thực tế của retryable writes MongoDB, Lua Redis, Cassandra LWT và Neo4j managed transactions.
- [ ] Khi đối soát không thấy dữ liệu, chưa kết luận lệnh đầu không thể commit; xử lý in-flight/replica lag.
- [ ] Thời hạn dedupe marker/ledger lớn hơn cửa sổ retry/replay; đã thử trường hợp marker mất hoặc expire.
- [ ] Driver, application và gateway dùng chung ngân sách deadline/retry; có exponential backoff + jitter và giới hạn tải.
- [ ] Callback có thể retry không tạo side effect ngoài store; outbox/consumer dedupe hoặc gateway idempotency được thiết kế.
- [ ] Không hạ write concern/consistency chỉ để retry nhanh hơn khi cụm mất quorum.
- [ ] Có API/trạng thái PENDING để người dùng kiểm tra thay vì bấm tạo yêu cầu mới.
- [ ] Metrics có timeout, idempotency hit/conflict, unknown outcome, replay, reconciliation và p95/p99.
- [ ] Test mất ACK sau commit, concurrency, failover, duplicate ID, payload conflict và retry storm.
- [ ] Dữ liệu nhạy cảm/credential không bị ghi vào log, operation ID hoặc metric labels.

**Tiêu chí hoàn thành:** Khi một lệnh ghi NoSQL bị timeout **sau khi gửi**, ứng dụng Java phải có cách nói rõ **chưa biết đã commit hay chưa**, dùng **cùng định danh nghiệp vụ** khi thử lại, bảo đảm retry không làm lặp tác dụng phụ, và có **đối soát hoặc trạng thái chờ** nếu không thể xác minh. Chính cơ chế idempotency và ranh giới nguyên tử — không phải số lần retry — mới bảo vệ tính đúng đắn của MongoDB, Redis, Cassandra và Neo4j trong điều kiện lỗi mạng và failover.

