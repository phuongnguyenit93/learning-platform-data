# Idempotency key khi nhiều yêu cầu trùng đến đồng thời

## 1. Vì sao idempotency phải được kiểm thử dưới tải đồng thời?

Một khách hàng bấm **Đặt hàng**. Request `POST /api/orders` mất phản hồi vì mạng chập chờn. Trình duyệt retry; mobile app cũng gửi lại; API gateway có thể đã gửi hai attempts tới hai instances khác nhau. Ba request mang cùng `Idempotency-Key` đến gần như đồng thời:

```text
Request A ────> Application node 1 ────> PostgreSQL
Request B ────> Application node 2 ────> PostgreSQL
Request C ────> Application node 1 ────> PostgreSQL

All:
  tenant = tenant-7
  operation = CREATE_ORDER
  Idempotency-Key = checkout-9f3b
  payload = {productId: ..., quantity: 2}
```

Nếu cả ba tạo một đơn hàng, user có thể bị thu tiền ba lần, tồn kho bị giữ ba lần và Kafka nhận ba sự kiện. Một endpoint `GET` trả 200 nhiều lần không đại diện cho rủi ro ấy.

**Idempotency ở API** là khả năng để nhiều lần gọi **cùng một thao tác logic** không tạo thêm side effects ngoài hợp đồng, và thường giúp các request retry nhận được kết quả nhất quán. **Idempotency key** là định danh do client hoặc hệ thống phát sinh để gắn các attempts cùng một logical operation. Một key **không** tự tạo tính idempotent: server phải xác định scope, kiểm tra payload, lưu trạng thái và áp dụng concurrency control một cách atomic.

Trong chương **Đồng thời và tài nguyên** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, ta học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc ngoài, thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để chạy ổn định trong CI. Bài này tập trung vào **nhiều yêu cầu trùng đến đồng thời**, không chỉ thử lại hai request tuần tự.

### Mục tiêu đạt được

Sau bài học, bạn cần có khả năng:

1. Nhận diện duplicate **sequential** và duplicate **concurrent**, và biết vì sao hai kiểu test có giá trị khác nhau.
2. Định nghĩa scope của key theo tenant/user, operation, payload và thời hạn hiệu lực.
3. Phân biệt replay cùng payload với tái sử dụng key cho payload khác.
4. Thiết kế atomic claim bằng PostgreSQL unique constraint và transaction, tránh `check-then-insert`.
5. Xác định kết quả cho request đầu tiên, request đang chạy song song và request đến sau khi hoàn tất.
6. Giải thích isolation level, row lock, unique index, transaction rollback, deadlock và timeout.
7. Xử lý crash, response lost và tình huống **outcome unknown** mà không tạo duplicate.
8. Mở rộng idempotency sang HTTP provider, outbox/inbox, Kafka consumer và nhiều application nodes.
9. Dùng JUnit concurrency barrier, Spring Boot HTTP server thật và PostgreSQL Testcontainers để chứng minh một business effect.
10. Thiết kế checklist/CI tests kiểm tra correctness thay vì chỉ đếm response `201`.

## 2. Đồng thời không giống retry tuần tự

### 2.1. Retry tuần tự

```text
T0  Client sends A, key=K
T1  Server commits order O1 and stores result
T2  Client sends B, key=K
T3  Server replays stored response for O1
```

Đường này tương đối dễ: B đọc thấy kết quả đã tồn tại. Nếu một implementation thiếu khóa atomic, test tuần tự vẫn có thể xanh.

### 2.2. Hai requests chạy đua

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S1 as App node 1
    participant S2 as App node 2
    participant D as PostgreSQL
    A->>S1: POST /orders, key K
    B->>S2: POST /orders, key K
    S1->>D: SELECT key K exists?
    D-->>S1: No
    S2->>D: SELECT key K exists?
    D-->>S2: No
    S1->>D: INSERT order O1
    S2->>D: INSERT order O2
    Note over D: Nếu không có constraint/atomic claim, cả hai có thể commit
```

Nếu test chỉ gửi A, đợi xong rồi mới gửi B thì **không bao giờ chứng minh** một `check-then-insert` được bảo vệ khỏi race.

### 2.3. Ba hiện tượng cần phân biệt

| Hiện tượng | Ví dụ | Yêu cầu |
|---|---|---|
| Duplicate delivery | Gateway/queue đưa cùng request/event hai lần | Chỉ một business effect |
| Retry after uncertain response | DB đã commit nhưng response tới client mất | Trả lại kết quả của thao tác cũ, không tạo mới |
| Two distinct operations | Khách thực sự đặt hai đơn khác nhau | Phải có **hai keys** hoặc identity nghiệp vụ riêng, không bị dedupe sai |

Idempotency không phải cơ chế chặn mọi request trông giống nhau. Cùng user đặt hai đơn có SKU/quantity giống nhau nhưng **hai lần bấm mua chủ ý** vẫn có thể là hai operations hợp lệ nếu keys khác nhau.

## 3. Hợp đồng HTTP: request nào được coi là trùng?

Giả sử endpoint:

```http
POST /api/orders HTTP/1.1
Authorization: Bearer <user-token>
Idempotency-Key: 4bd2e9b1-7a0c-4ba2-94e5-6dd5cf481b28
Content-Type: application/json

{"productId":"53d10be5-ef7c-4d62-96fb-87f775fc3881","quantity":2}
```

Một contract rõ thường có các quy tắc:

- Client dùng một key mới cho mỗi **logical order creation**.
- Retry sau timeout/network loss dùng **lại key cũ**, không sinh key mới.
- Server xác định tenant/customer từ identity đã xác thực.
- Key chỉ có giá trị trong scope của tenant + operation đã định nghĩa.
- Cùng scope/key và cùng payload logic → không tạo thêm business effect.
- Cùng scope/key nhưng payload khác → `409 Conflict` hoặc lỗi contract tương đương.
- Request thiếu/sai key → `400 Bad Request` nếu endpoint yêu cầu key.
- Key đang được xử lý → chờ có giới hạn, trả `409`/`425`/`202` hoặc response khác theo hợp đồng đã công bố.
- Request sau khi hoàn thành → có thể replay status/body gốc, ví dụ `201` và cùng `orderId`, hoặc trả một response tương đương theo API contract.

**Lưu ý:** không có một bộ status code duy nhất bắt buộc cho mọi idempotency implementation. `201` khi replay, `200` khi đọc lại, `409` khi in progress hoặc `202` cho async job đều có thể hợp lý nếu được định nghĩa và kiểm thử nhất quán.

### “Cùng kết quả” cần định nghĩa chính xác

Có ít nhất ba mức:

1. **Business-effect idempotency:** chỉ một order/charge.
2. **Result idempotency:** mọi attempts nhìn thấy cùng `orderId` và trạng thái nghiệp vụ.
3. **Response replay:** status code, body và các headers được phép replay giống response gốc theo chính sách.

Đừng assert toàn bộ headers phải byte-for-byte giống nhau: `Date`, `Request-Id` hay tracing headers có thể khác giữa attempts. Chỉ lưu và replay các response fields thuộc contract; tránh lưu `Set-Cookie` hoặc authorization headers không nên được tái sử dụng.

## 4. Scope của key và ranh giới bảo mật

Một key do client cung cấp **không phải credential** và không nên được dùng để xác định tenant. Scope cần được ràng buộc phía server.

Một khóa dữ liệu hợp lý:

```text
(tenant_id, operation_name, idempotency_key)
```

Ví dụ:

| Tenant | Operation | Key | Kết quả |
|---|---|---|---|
| A | CREATE_ORDER | K1 | Order OA |
| A | CREATE_ORDER | K1 | Duplicate của OA |
| A | CANCEL_ORDER | K1 | Action khác nếu contract cho phép key namespace theo operation |
| B | CREATE_ORDER | K1 | Key riêng của tenant B |
| A | CREATE_ORDER | K2 | Order mới |

### 4.1. Những lựa chọn scope cần thống nhất

- Tenant, account, authenticated user hay merchant?
- API path+method hay tên use case ổn định (ví dụ `CREATE_ORDER`)?
- Một key có thể được tái sử dụng cho khác API version không?
- Một user được quyền retry operation của user khác trong cùng tenant không?
- Key TTL kéo dài bao lâu và sau TTL có an toàn tạo mới không?
- Có cần business operation ID lâu dài hơn TTL không?

**Không lấy `X-Tenant-Id` tự khai từ internet** làm identity tin cậy. Controller có thể nhận header cho test profile, nhưng production phải lấy tenant từ authentication/authorization context và validate quyền truy cập. Nếu response idempotency của tenant A bị lộ cho tenant B, đó là lỗi phân quyền ngay cả khi database chỉ có một order.

### 4.2. Validate key đầu vào

Key nên có max length, tập ký tự/encoding và entropy theo contract. Giới hạn size tránh abuse; dùng prepared statements, không nối key vào SQL hay Redis commands; không đưa raw key vào log công khai nếu nó cho phép correlation nhạy cảm.

Một UUID ngẫu nhiên là lựa chọn phổ biến, nhưng không bắt buộc. Server phải làm việc đúng ngay cả khi hai clients sử dụng **cùng chuỗi key**, vì uniqueness không thể chỉ dựa vào giả định client sẽ không bao giờ tạo trùng.

## 5. Payload fingerprint: cùng key, khác yêu cầu phải bị phát hiện

Nếu A gửi `quantity=2` và B dùng cùng key nhưng `quantity=8`, server không được âm thầm trả kết quả của A như thể B đã được xử lý.

Một phương án là lưu `SHA-256` của **payload logic đã chuẩn hóa**:

```text
fingerprint = SHA-256(
  operation identifier
  + canonical business fields
  + agreed contract version
)
```

Scope tenant nằm trong unique key; có thể bổ sung tenant vào fingerprint nếu cần defense-in-depth. Không hash raw JSON rồi mặc định hai object đổi thứ tự properties là khác operations: 

```json
{"productId":"P1","quantity":2}
{"quantity":2,"productId":"P1"}
```

Hai JSON objects này có cùng ý nghĩa nếu schema coi thứ tự properties là không quan trọng.

### Hàm chuẩn hóa minh họa trong Java

```java
record CreateOrderRequest(UUID productId, int quantity) {}

static byte[] fingerprint(CreateOrderRequest body) {
    String canonical = "CREATE_ORDER:v1\n"
        + body.productId().toString().toLowerCase(Locale.ROOT)
        + "\n" + body.quantity();

    try {
        return MessageDigest.getInstance("SHA-256")
            .digest(canonical.getBytes(StandardCharsets.UTF_8));
    } catch (NoSuchAlgorithmException ex) {
        throw new IllegalStateException("SHA-256 unavailable", ex);
    }
}
```

Sử dụng canonical model sau validation. Nếu nghiệp vụ có tiền tệ, decimal, optional field, timezone, Unicode normalization hoặc danh sách có thứ tự, phải định nghĩa serialization rõ ràng. Không đưa những metadata ngẫu nhiên như request timestamp vào hash nếu chúng không thuộc logical operation. Khi so fingerprint bytes có thể dùng `MessageDigest.isEqual(...)`, nhưng fingerprint **không** phải secret; quan trọng nhất là canonicalization và kiểm tra quyền.

### Ràng buộc payload không thay thế authentication

Hai người khác nhau gửi cùng payload và cùng key không có nghĩa họ được quyền đọc chung response. Phải xác thực scope tenant/user **trước** khi tra idempotency result; object ownership và authorization vẫn được áp dụng.

## 6. State machine của một idempotency record

Một thiết kế phổ biến có trạng thái:

```mermaid
stateDiagram-v2
    [*] --> ABSENT
    ABSENT --> IN_PROGRESS: atomic claim
    IN_PROGRESS --> COMPLETED: business effect committed
    IN_PROGRESS --> RETRYABLE_FAILURE: no effect / safe retry
    IN_PROGRESS --> OUTCOME_UNKNOWN: external effect uncertain
    RETRYABLE_FAILURE --> IN_PROGRESS: permitted retry
    OUTCOME_UNKNOWN --> COMPLETED: reconcile found success
    OUTCOME_UNKNOWN --> RETRYABLE_FAILURE: reconcile proves no effect
    COMPLETED --> [*]: retention policy
```

Đây là **mô hình tổng quát**, không phải yêu cầu mỗi hệ thống phải lưu đầy đủ các trạng thái.

| State | Nội dung | Hành vi khi key trùng |
|---|---|---|
| ABSENT | Chưa có operation | Có thể claim |
| IN_PROGRESS | Một worker/transaction đang xử lý | Wait bounded hoặc báo đang xử lý |
| COMPLETED | Kết quả nghiệp vụ đã được ghi nhận bền vững | Replay response/kết quả |
| RETRYABLE_FAILURE | Thất bại an toàn, chắc chắn chưa có effect | Có thể retry cùng key |
| OUTCOME_UNKNOWN | Không biết external side effect đã xảy ra chưa | Reconcile trước khi phát lại |
| TERMINAL_FAILURE | Từ chối vĩnh viễn theo contract | Replay/mapping lỗi ổn định |

**Quan trọng:** nếu claim và mutation ở **cùng một DB transaction**, hàng `IN_PROGRESS` chưa commit sẽ không hiển thị cho transaction khác; đối thủ cạnh tranh có thể chờ unique-index conflict và chỉ thấy `COMPLETED` sau commit. Ngược lại, khi claim được commit trước để dùng worker async, `IN_PROGRESS` là state tồn tại bền vững và cần lease/timeout/recovery riêng. Đừng lẫn hai mô hình.

## 7. Anti-pattern: kiểm tra trước, ghi sau (check-then-act)

Code tưởng như hợp lý:

```java
if (!repository.existsByTenantAndKey(tenantId, key)) {
    Order order = repository.save(new Order(...));
    repository.saveIdempotencyResult(tenantId, key, order.id());
    return order;
}
return repository.findExistingResult(tenantId, key);
```

**Race:** hai transactions đọc `exists=false` trước khi bất kỳ transaction nào insert. Cả hai tạo order rồi mới tranh lưu result. Nếu order table không có uniqueness business, có thể đã xuất hiện hai orders. Dùng `synchronized` trong một Spring bean cũng không giải quyết khi service chạy nhiều JVM hoặc khi key được route tới nhiều nodes.

### Các phương án bảo vệ

1. **Database unique constraint** trên đúng scope + transaction atomic.
2. Insert-on-conflict/atomic upsert với semantics rõ, xử lý duplicate trong transaction.
3. PostgreSQL row lock/advisory lock có namespace đúng và lifecycle an toàn nếu thực sự cần.
4. Durable job/claim state cùng fencing token cho workflows dài/async.
5. Distributed lock khi thật sự phù hợp, nhưng không thay unique business constraint vì lock có thể expire hoặc bị mất trong partition.

**Khuyến nghị thiết kế:** chốt invariant ở hệ thống lưu trữ chịu trách nhiệm cuối cùng (ví dụ PostgreSQL unique constraint). Application-level check chỉ là tối ưu/báo lỗi sớm, không là rào chắn an toàn duy nhất.

## 8. PostgreSQL schema: unique scope, payload và response

Ví dụ này xử lý **CREATE_ORDER chỉ ghi PostgreSQL**, chưa gọi payment HTTP ngoài transaction.

```sql
CREATE TABLE idempotency_request (
    tenant_id UUID NOT NULL,
    operation VARCHAR(64) NOT NULL,
    idem_key VARCHAR(128) NOT NULL,
    payload_sha256 BYTEA NOT NULL,
    state VARCHAR(24) NOT NULL
        CHECK (state IN ('IN_PROGRESS', 'COMPLETED')),
    response_status INTEGER,
    response_json JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, operation, idem_key),
    CONSTRAINT idempotency_result_consistent CHECK (
        (state = 'IN_PROGRESS'
            AND response_status IS NULL AND response_json IS NULL)
        OR
        (state = 'COMPLETED'
            AND response_status IS NOT NULL AND response_json IS NOT NULL)
    )
);

CREATE TABLE orders (
    order_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    product_id UUID NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    idem_key VARCHAR(128) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (tenant_id, idem_key)
);

CREATE INDEX idx_idempotency_expires_at
    ON idempotency_request(expires_at);
```

Giả định: operation `CREATE_ORDER` có một order cho mỗi key, nên `UNIQUE (tenant_id, idem_key)` là guard bổ sung trong bảng orders. Nếu một tenant có nhiều operation dùng chung key, bảng business phải có thêm discriminator tương ứng hoặc áp dụng business uniqueness riêng.

### Các bất biến cần assert

- Tối đa một hàng idempotency với mỗi `(tenant, operation, key)`.
- Tối đa một order tương ứng trong scope nghiệp vụ.
- `COMPLETED` đi cùng response đã lưu, không có record hoàn thành rỗng kết quả.
- Nếu transaction rollback, cả order lẫn idempotency result phải rollback cùng.
- Hàng của tenant A không bị trả qua identity của tenant B.
- Bảng có index hỗ trợ lookup và retention cleanup không khóa bảng quá lâu.

### Vì sao lưu response JSONB?

Để server có thể trả **cùng order ID và kết quả** sau khi client mất response. Tùy API, có thể chỉ lưu resource ID và dựng response từ state hiện hành, nhưng khi đó không nhất thiết replay đúng snapshot cũ. Quyết định nên ghi trong contract và test cả hai kiểu.

## 9. Atomic claim với INSERT ... ON CONFLICT DO NOTHING

Trong PostgreSQL, một operation local-DB-only có thể đặt **claim, insert order, lưu response** trong **cùng transaction**:

```sql
BEGIN;

INSERT INTO idempotency_request (
    tenant_id, operation, idem_key,
    payload_sha256, state, expires_at
)
VALUES (
    :tenant, 'CREATE_ORDER', :key,
    :hash, 'IN_PROGRESS',
    CURRENT_TIMESTAMP + INTERVAL '24 hours'
)
ON CONFLICT (tenant_id, operation, idem_key) DO NOTHING;

-- Nếu INSERT thành công:
INSERT INTO orders (
    order_id, tenant_id, product_id, quantity, idem_key
)
VALUES (:orderId, :tenant, :productId, :quantity, :key);

UPDATE idempotency_request
SET state = 'COMPLETED',
    response_status = 201,
    response_json = jsonb_build_object(
        'orderId', CAST(:orderId AS TEXT), 'status', 'CREATED'
    ),
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = :tenant
  AND operation = 'CREATE_ORDER'
  AND idem_key = :key;

COMMIT;
```

Nếu `INSERT ... ON CONFLICT DO NOTHING` tạo **0 row**, giao dịch cần đọc hàng đã lưu, so fingerprint và trả kết quả đã tồn tại thay vì insert order mới. Đừng mặc định cứ `ON CONFLICT` là đã đảm bảo mọi business effect: bạn vẫn phải đặt **mutation cùng transaction**, kiểm tra row count và không chạy mutation cho nhánh duplicate.

### PostgreSQL giải quyết race như thế nào?

Hai transactions đồng thời insert cùng unique key:

1. Transaction A tạo key K và giữ transaction chưa commit.
2. Transaction B cố insert K. PostgreSQL unique-index conflict handling sẽ đồng bộ/wait khi conflict đang unresolved.
3. Nếu A commit, B không claim được (0 row); ở `READ COMMITTED`, một statement SELECT mới có thể đọc kết quả committed của A.
4. Nếu A rollback, B có thể trở thành request đầu tiên claim K, rồi xử lý.
5. Nếu B chờ quá lâu, client/API phải xử lý timeout/retry đúng contract; không bỏ uniqueness guard.

**Điều kiện:** code chạy dưới transaction isolation phù hợp, ở đây **READ COMMITTED**; với REPEATABLE READ/SERIALIZABLE, snapshot và serialization failures cần chiến lược retry transaction khác. Không giả định mỗi loại DB hoặc isolation level có semantics giống PostgreSQL.

### Không gọi external service trong transaction dài

Pattern trên hợp lý cho operation DB ngắn. Nếu trong khoảng `BEGIN...COMMIT` còn gọi Payment HTTP 30 giây, transaction giữ connection/locks lâu, giảm throughput và vẫn không atomically rollback được payment. Với external effects, dùng **durable claim state + outbox/worker/idempotency của provider** ở mục sau.

## 10. Ví dụ Spring Service: chỉ một request được insert order

Ví dụ dưới đây cho một use case **DB-local**, dùng `JdbcTemplate` và một `@Transactional` boundary qua Spring proxy. Các đoạn code cần imports và application wiring theo dự án.

```java
public record CreateOrderRequest(
    UUID productId,
    int quantity
) {}

public record IdempotentResult(
    int status,
    String responseJson,
    boolean replayed
) {}

record StoredIdempotency(
    byte[] fingerprint,
    String state,
    int status,
    String responseJson
) {}
```

Service:

```java
@Service
public class CreateOrderService {

    private static final String OPERATION = "CREATE_ORDER";
    private final JdbcTemplate jdbc;

    public CreateOrderService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(isolation = Isolation.READ_COMMITTED)
    public IdempotentResult create(
            UUID tenantId,
            String key,
            CreateOrderRequest request) {

        byte[] hash = RequestFingerprint.of(request);

        int claimed = jdbc.update(
            """
            INSERT INTO idempotency_request (
              tenant_id, operation, idem_key,
              payload_sha256, state, expires_at
            ) VALUES (?, ?, ?, ?, 'IN_PROGRESS',
                      CURRENT_TIMESTAMP + INTERVAL '24 hours')
            ON CONFLICT (tenant_id, operation, idem_key)
                DO NOTHING
            """,
            tenantId, OPERATION, key, hash
        );

        if (claimed == 0) {
            StoredIdempotency old = jdbc.queryForObject(
                """
                SELECT payload_sha256, state,
                       response_status, response_json::text
                FROM idempotency_request
                WHERE tenant_id = ? AND operation = ?
                  AND idem_key = ?
                """,
                (rs, row) -> new StoredIdempotency(
                    rs.getBytes("payload_sha256"),
                    rs.getString("state"),
                    rs.getInt("response_status"),
                    rs.getString("response_json")
                ),
                tenantId, OPERATION, key
            );

            if (!MessageDigest.isEqual(
                    old.fingerprint(), hash)) {
                throw new IdempotencyConflictException();
            }

            if (!"COMPLETED".equals(old.state())) {
                throw new OperationInProgressException();
            }

            return new IdempotentResult(
                old.status(), old.responseJson(), true
            );
        }

        UUID orderId = UUID.randomUUID();

        jdbc.update(
            """
            INSERT INTO orders (
                order_id, tenant_id, product_id,
                quantity, idem_key
            ) VALUES (?, ?, ?, ?, ?)
            """,
            orderId, tenantId,
            request.productId(), request.quantity(), key
        );

        jdbc.update(
            """
            UPDATE idempotency_request
               SET state = 'COMPLETED',
                   response_status = 201,
                   response_json = jsonb_build_object(
                       'orderId', ?::text,
                       'status', 'CREATED'
                   ),
                   updated_at = CURRENT_TIMESTAMP
             WHERE tenant_id = ? AND operation = ?
               AND idem_key = ?
            """,
            orderId.toString(),
            tenantId, OPERATION, key
        );

        String json = jdbc.queryForObject(
            """
            SELECT response_json::text
            FROM idempotency_request
            WHERE tenant_id = ? AND operation = ?
              AND idem_key = ?
            """,
            String.class,
            tenantId, OPERATION, key
        );

        return new IdempotentResult(201, json, false);
    }
}
```

Fingerprint helper:

```java
final class RequestFingerprint {

    private RequestFingerprint() {}

    static byte[] of(CreateOrderRequest request) {
        String canonical = "CREATE_ORDER:v1\n"
            + request.productId().toString()
            + "\n" + request.quantity();

        try {
            return MessageDigest.getInstance("SHA-256")
                .digest(canonical.getBytes(StandardCharsets.UTF_8));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
```

### Những giả định phải hiểu trước khi copy

- Dự án đã cung cấp `DataSource`, `JdbcTemplate`, `PlatformTransactionManager`, migrations và validation.
- `CreateOrderService.create` được gọi **qua Spring proxy** để `@Transactional` có hiệu lực; self-invocation không tự tạo transaction mới.
- Không có external HTTP/Kafka call trong transaction này.
- Code giả định `READ COMMITTED` và các schema/constraint ở mục 8.
- `IdempotencyConflictException`/`OperationInProgressException` là domain exceptions cần định nghĩa và mapping response.
- Key, tenant và request body được validate trước khi gọi service.
- `RequestFingerprint` chỉ gồm hai trường quan trọng của DTO hiện tại; mở rộng schema cần điều chỉnh canonicalization/version.
- Transaction commit xảy ra khi service proxy trả về thành công. HTTP controller chỉ trả 201 sau khi call hoàn tất; nếu commit fail thì exception phải được map đúng.
- `ON CONFLICT` có thể chờ transaction concurrent; cấu hình transaction/DB lock timeout hợp lý và mapping lỗi retryable nếu request phải fail nhanh.
- Không dùng test fake `DataSource` để suy ra PostgreSQL unique-index behavior.

### Tại sao không bắt DataIntegrityViolationException rồi SELECT ngay?

Một implementation khác dùng INSERT thường và bắt duplicate-key exception. Nhưng trên PostgreSQL, một SQL error có thể đưa transaction vào trạng thái failed/rollback-only; tiếp tục SELECT trong cùng transaction thường không an toàn nếu không dùng savepoint/transaction khác. `ON CONFLICT DO NOTHING` giúp đi qua expected duplicate path **không tạo SQL error**. Nếu dùng exception branch, thiết kế boundary riêng để rollback transaction trước rồi read lại bằng transaction mới.

## 11. HTTP controller: định nghĩa response replay minh bạch

Với controller, tenant phải lấy từ authenticated security context, ví dụ `AuthenticatedTenant.currentId()` (abstraction của ứng dụng):

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final CreateOrderService service;
    private final AuthenticatedTenant tenants;

    OrderController(
            CreateOrderService service,
            AuthenticatedTenant tenants) {
        this.service = service;
        this.tenants = tenants;
    }

    @PostMapping
    ResponseEntity<String> create(
            @RequestHeader("Idempotency-Key") String key,
            @Valid @RequestBody CreateOrderRequest request) {

        UUID tenantId = tenants.currentId();
        IdempotentResult result =
            service.create(tenantId, key, request);

        return ResponseEntity.status(result.status())
            .header(
                "Idempotency-Replayed",
                Boolean.toString(result.replayed())
            )
            .contentType(MediaType.APPLICATION_JSON)
            .body(result.responseJson());
    }
}
```

`AuthenticatedTenant` là interface/adapter minh họa, **không** là class có sẵn của Spring Security. Production phải lấy tenant từ principal/token đã được xác minh và thực hiện authorization, không tin header do client tự khai.

Ví dụ exception mapping:

```java
@RestControllerAdvice
class IdempotencyErrorAdvice {

    @ExceptionHandler(IdempotencyConflictException.class)
    ResponseEntity<Map<String, String>> conflict() {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(Map.of("code", "IDEMPOTENCY_KEY_REUSED"));
    }

    @ExceptionHandler(OperationInProgressException.class)
    ResponseEntity<Map<String, String>> inProgress() {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .header("Retry-After", "1")
            .body(Map.of("code", "REQUEST_IN_PROGRESS"));
    }
}
```

Các exception classes/imports chưa được liệt kê đầy đủ; đây là minh họa ranh giới application code, không phải một project build được độc lập. Với `INSERT ... ON CONFLICT` trong một transaction, duplicate thường bị block cho đến khi transaction đầu kết thúc, rồi replay `COMPLETED`; trạng thái `IN_PROGRESS` được lưu riêng chủ yếu có ý nghĩa cho mô hình claim-commit-before-work ở mục 13.

## 12. Isolation, locking và resource contention

### 12.1. Transaction isolation không thay unique constraint

`READ COMMITTED` cho phép hai transactions cùng đọc “chưa có key” trước khi insert. `SERIALIZABLE` có thể phát hiện một số anomalies và buộc retry, nhưng application vẫn cần xử lý serialization failures đúng; không nên bỏ unique business invariant vì dựa vào isolation level.

PostgreSQL unique constraint bảo vệ scope key ngay cả khi hai application nodes cùng insert; nó là một điểm đồng bộ chung giữa processes.

### 12.2. Row lock chỉ khóa row đã tồn tại

`SELECT ... FOR UPDATE` trên hàng key **chưa tồn tại** không tự tạo một mutex cho key ấy trong PostgreSQL theo cách nhiều người nghĩ. Hai requests vẫn có thể thấy zero rows. Cần claim row qua unique insert/upsert, advisory lock phù hợp hoặc cơ chế khóa khác có định danh ổn định.

### 12.3. Bounded blocking

Nếu request đầu giữ transaction quá lâu, những requests khác có thể chờ unique conflict, chiếm HTTP threads và DB connections. Hãy giới hạn:

- HTTP request timeout và servlet thread pool.
- Database statement/lock timeout hoặc cancellation.
- Số concurrent requests theo key/tenant.
- Maximum transaction duration.
- Retry policy trả trạng thái pending thay vì vô hạn chờ.
- Metrics pool occupancy và blocked statements.

**Không làm correctness phụ thuộc vào thời gian chờ.** Nếu request B timeout trước khi A commit, B cần được phép retry cùng key sau đó; không được chuyển sang key mới để “cho nhanh”.

### 12.4. Isolation khi test song song

Nếu test dùng chung key với test khác, chúng có thể tình cờ conflict, tạo false green hoặc false red. Dùng `UUID` riêng cho mỗi test, nhưng **các requests trong cùng test** phải cố tình chia sẻ **chính UUID ấy**.

## 13. Khi workflow dài: durable reservation + worker + outbox

Pattern một transaction bao trùm mọi business DB updates phù hợp operation ngắn. Với payment, shipping, Kafka và slow remote calls, cần phân tách:

```mermaid
flowchart TD
    A["POST /orders, key K"] --> B["Atomic INSERT claim\nK + fingerprint"]
    B --> C{"Claim winner?"}
    C -->|"No"| D{"Stored state?"}
    D -->|"COMPLETED"| R["Replay stored result"]
    D -->|"IN_PROGRESS"| P["Return pending / bounded wait"]
    D -->|"Different payload"| X["409 key conflict"]
    C -->|"Yes"| E["Persist job + outbox\ncommit local transaction"]
    E --> F["Worker processes command"]
    F --> G["Remote provider with\nidempotency key K"]
    G --> H["Store durable outcome"]
    H --> I["Mark COMPLETED\nrespond or status endpoint"]
```

### Hai transactions, hai trách nhiệm

**Claim transaction** lưu (`tenant, operation, key, fingerprint, job_id, state=IN_PROGRESS, lease/fencing token`) và command intent/outbox, rồi commit nhanh.

**Work transaction(s)** thực hiện business effects cục bộ và các bước ngoài theo design, lưu results, update `COMPLETED` khi đủ điều kiện. Remote POST không chạy bên trong transaction claim đang giữ DB lock.

Trong mô hình này, duplicate request có thể thấy `IN_PROGRESS` thật. Có thể trả `202 Accepted` với `operationId`/`Location` hoặc `409` với `Retry-After` theo contract. Khi đã `COMPLETED`, trả cùng business result.

### Không coi `IN_PROGRESS` vô thời hạn

Nếu worker chết sau claim, state có thể mắc kẹt. Cần:

- `claimed_at`, `lease_until`, `attempt` và worker ID.
- Heartbeat/lease renewal khi work dài.
- Recovery scanner hoặc queue re-delivery sau lease expiry.
- **Fencing token**/version để worker cũ không được finalize một claim đã được worker mới takeover.
- Reconciliation cho remote outcome unknown.
- Alert/terminal state nếu không thể tự giải quyết.

Đừng cho worker B takeover chỉ vì wall clock của node B nhanh hơn; dùng DB/server time và guarded update phù hợp.

## 14. Lease expiry và fencing: hai workers có thể cùng sống

Giả sử worker A claim operation K với version 3. Nó gọi provider rồi bị GC pause. Lease hết hạn, worker B takeover với version 4. Worker A tỉnh lại.

Nếu code chỉ kiểm tra `key=K`, A có thể ghi `COMPLETED` và ghi đè kết quả B dù không còn quyền.

### Guard state transition

Ví dụ:

```sql
UPDATE idempotency_job
SET state = 'COMPLETED',
    result_json = CAST(:result AS JSONB),
    completed_at = CURRENT_TIMESTAMP
WHERE tenant_id = :tenant
  AND operation = :operation
  AND idem_key = :key
  AND state = 'IN_PROGRESS'
  AND lease_version = :expectedLeaseVersion;
```

Chỉ thành công nếu row count = 1. Nếu 0, worker A phải ngừng/đối soát, không ghi đè. Với external provider không hỗ trợ fencing, có thể vẫn tồn tại hai remote attempts; **idempotency key tại provider** hoặc reconciliation là lớp bảo vệ bổ sung.

### Giới hạn distributed lock

Redis lock với TTL không tự bảo vệ nếu worker dừng lâu rồi tiếp tục sau lease. Cần fencing/unique business constraints. Lock có thể giảm concurrent work, nhưng **không thay thế** tính đúng của database và provider idempotency.

## 15. TTL, retention và tái sử dụng key

Một idempotency record không nhất thiết phải giữ mãi, nhưng xóa key quá sớm có thể cho một retry muộn tạo order mới.

| Thành phần thời gian | Câu hỏi |
|---|---|
| Client retry window | Client/gateway có thể retry đến bao lâu? |
| Queue redelivery window | Kafka/SQS/RabbitMQ có thể giao lại event muộn đến mức nào? |
| Business settlement window | Payment/booking có thể xác nhận muộn trong bao lâu? |
| Idempotency key TTL | Server giữ kết quả bao lâu? |
| Business unique ID retention | Order/transaction identity tồn tại bao lâu? |
| Audit/compliance policy | Dữ liệu cần giữ/xóa theo quy định nào? |

### Chính sách an toàn

- Document TTL và response khi key hết hạn.
- Không xóa một `IN_PROGRESS` hoặc `OUTCOME_UNKNOWN` chỉ vì thời gian trôi qua.
- Dọn `COMPLETED` theo batch, tránh gây lock và I/O spike.
- Khi TTL hết, business ID/unique constraint hoặc provider idempotency có thể vẫn cần ngăn effect trùng.
- Nếu key được phép tái sử dụng sau TTL, đó là **một operation mới** theo contract, nhưng API phải tránh biến retry muộn thành charge lần hai.
- Không dùng cache eviction làm điều kiện duy nhất để cho phép charge mới.

### Vấn đề cache-aside

Redis `SETNX` có thể atomic claim một key ở Redis, nhưng transaction PostgreSQL không đi cùng Redis atomicity. Nếu Redis crash/mất dữ liệu trong lúc DB đã commit, cache key biến mất và retry có thể tạo order thứ hai. Có thể dùng Redis làm optimization, song source of truth/idempotency business cần cơ chế bền vững hoặc reconciliation tương ứng.

## 16. Crash windows: claim, mutation và response

| Điểm crash | DB-local atomic transaction | Async external workflow |
|---|---|---|
| Trước claim | Không có effect | Không có job |
| Sau claim nhưng trước business work | Transaction rollback nên key không commit | Durable IN_PROGRESS, worker/recovery phải tiếp tục |
| Sau business mutation nhưng trước DB commit | Cùng transaction rollback cả key + order | Nếu external provider đã xử lý: outcome unknown |
| Sau DB commit, trước gửi HTTP response | Order + response durable; retry replay | Completed state đọc lại hoặc job còn chờ reconcile |
| Sau remote provider success, trước lưu kết quả | Không áp dụng nếu DB-only | Phải query provider/retry cùng key, tránh double charge |
| Sau outbox publish, trước đánh dấu published | Nếu có outbox, có thể publish lại | Consumer inbox/idempotency ngăn duplicate |
| Sau lease timeout, worker cũ trở lại | Không áp dụng nếu không có lease | Guard fenced update, tránh finalize stale work |
| Sau response 201 nhưng trước event delivery | Order đã tồn tại | Outbox relay tiếp tục, không tạo order mới |

**Bài học:** “transaction đã commit nhưng client timeout” là một trường hợp hoàn toàn hợp lệ và phải có test. Client không biết outcome không đồng nghĩa server chưa thực hiện.

### 16.1. Rollback không được lưu claim thành công một phần

Với một DB transaction:

```text
BEGIN
  INSERT idempotency_request (IN_PROGRESS)
  INSERT orders
  ERROR before UPDATE result
ROLLBACK

Expected:
  no idempotency_request
  no orders
```

Nếu claim ở transaction khác, trạng thái cần `RETRYABLE_FAILURE`/lease recovery thay vì để `IN_PROGRESS` mồ côi. Test phải nêu rõ model nào được dùng.

## 17. Một HTTP status 500 có nên được cache/replay?

Không có câu trả lời áp dụng cho mọi API.

- **Validation rejection** trước khi claim (ví dụ quantity âm) có thể trả `400` mà không lưu key; cần document.
- **Permanent business rejection** (ví dụ out-of-stock) có thể được lưu như terminal result nếu client retry phải thấy cùng kết quả, hoặc có thể được phép retry sau khi điều kiện đổi — tùy contract.
- **Transient 503** trước khi có side effect thường nên cho phép retry lại bằng cùng key.
- **Unknown outcome** sau khi gọi provider không được biến ngay thành “chắc chắn thất bại”; cần reconciliation.
- **Internal 500** xảy ra sau DB commit nhưng trước response phải phục hồi bằng stored success result, không trả 500 vĩnh viễn vì lần trước đã timeout.

Nếu chọn replay status lỗi, phải đảm bảo error result được lưu **trong transaction nhất quán với effect** và không khiến transient failure thành terminal một cách ngẫu nhiên.

### Response replay có thể chứa dữ liệu nhạy cảm

Không lưu plain card data, access token, session cookies, password hoặc raw PII không cần thiết. Khi lưu JSONB response, xác định encryption/access/retention; chỉ trả stored result nếu requester còn quyền xem. Một order đã bị hủy/thu hồi có thể cần response semantics khác với snapshot ban đầu — phải định nghĩa rõ.

## 18. Payment và external APIs: idempotency phải xuyên provider boundary

Nếu checkout gọi payment provider, chỉ unique order ở PostgreSQL chưa đủ: có thể tạo một order nhưng hai charges.

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Order Service
    participant D as PostgreSQL
    participant P as Payment Provider
    C->>O: POST order (key K)
    O->>D: Claim K + job/outbox
    D-->>O: Commit
    O->>P: Authorize (provider key K:authorize)
    P-->>O: Authorization accepted
    Note over O,P: Network response may be lost
    C->>O: Retry POST order (key K)
    O->>D: Read existing K
    D-->>O: IN_PROGRESS or outcome unknown
    O->>P: Query/retry same provider key
    P-->>O: Existing authorization reference
    O->>D: Record durable result
    O-->>C: Same order/authorization result
```

### Provider contract cần kiểm tra

- Provider có thật sự hỗ trợ `Idempotency-Key` hoặc operation reference không?
- Key có scope/TTL/collision behavior gì?
- Cùng key khác payload trả lỗi gì?
- Timeout sau khi provider commit có thể query theo key không?
- Provider trả 409 in-progress, 200 replay hay response khác?
- Có trường hợp provider tạo success nhưng callback đến muộn không?
- Có phân biệt authorize, capture, refund/void bằng key riêng không?

WireMock chỉ mô phỏng **những semantics ta đã cấu hình**. Một HTTP fake server không tự cấp idempotency cho app. Test phải duy trì request journal và fake provider state keyed by operation để chứng minh không charge/trừ tồn kho hai lần.

### Không giữ database lock qua HTTP request dài

Claim/job/outbox commit trước, worker gửi remote request, lưu result sau. DB unique constraint bảo vệ logical operation; provider idempotency bảo vệ remote effect. Nếu external service không có idempotency API, cần reconciliation và business-specific compensation; không tuyên bố exactly-once tuyệt đối.

## 19. Idempotency ở Kafka consumer: inbox và broker offset

Một API có thể đúng một order nhưng outbox relay phát `OrderCreated` hai lần (crash sau broker ACK trước khi mark published). Consumer cần idempotent riêng.

### Inbox pattern

```sql
CREATE TABLE consumed_event (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
```

Trong **một PostgreSQL transaction**:

```text
BEGIN
  INSERT INTO consumed_event(consumer_name, event_id)
    VALUES (:consumer, :eventId)
    ON CONFLICT DO NOTHING;
  IF inserted == 1:
      APPLY business projection/stock change;
      INSERT result outbox if needed;
COMMIT
Kafka acknowledgment / commit offset AFTER successful DB commit
```

Kafka offset commit **khác** business effect commit. Sau DB commit trước offset commit, record có thể replay; inbox ngăn double effect. Nếu commit offset trước DB commit, crash có thể làm mất xử lý. Không lấy `listener received 2 events` là failure nếu business effect vẫn đúng một lần theo at-least-once contract.

### Kafka key không đồng nghĩa Idempotency-Key

- Kafka record key quyết định routing/partitioning.
- Kafka offset xác định vị trí record trong partition.
- EventId là business event identity cho dedupe.
- HTTP Idempotency-Key định danh user operation.

Có thể liên kết qua `operationId`/`sagaId`/`eventId`, nhưng chúng có thể có scopes khác nhau. Đừng dùng offset làm sole dedup key: cùng event có thể được republish với offset mới.

## 20. JUnit integration test: dùng PostgreSQL thật và request đồng thời

Unit test gọi một mock repository không chứng minh unique index race. Với bài này, **PostgreSQL Testcontainers** là lựa chọn quan trọng. H2 hoặc map `ConcurrentHashMap` có locking/transaction semantics khác.

### 20.1. Khung Spring Boot và Testcontainers

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class ConcurrentIdempotencyIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("concurrency_it");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @LocalServerPort int port;
    @Autowired JdbcTemplate jdbc;

    // Tests shown below; Flyway/Liquibase must create tables first.
}
```

Ứng dụng thật cần controller/service/schema từ các mục trước, fixture user/tenant đã authenticated và một HTTP client. Test dùng `RANDOM_PORT` đi qua TCP, Servlet, transaction manager và PostgreSQL thật; không chỉ gọi Java method. **Khung này không là project tự build** nếu thiếu imports/configuration/security fixture/migrations.

### 20.2. Gửi 16 requests trùng trên một start barrier

Ví dụ với `java.net.http.HttpClient` và `ExecutorService`:

```java
@Test
void sameKeyInConcurrentRequests_createsOneOrder()
        throws Exception {

    String key = UUID.randomUUID().toString();
    UUID tenant = testAuthenticatedTenantId();
    String body = """
        {"productId":"53d10be5-ef7c-4d62-96fb-87f775fc3881",
         "quantity":2}
        """;

    int concurrency = 16;
    CountDownLatch ready = new CountDownLatch(concurrency);
    CountDownLatch start = new CountDownLatch(1);

    ExecutorService pool =
        Executors.newFixedThreadPool(concurrency);

    HttpClient http = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(5))
        .build();

    try {
        List<Future<HttpResponse<String>>> futures =
            new ArrayList<>();

        for (int i = 0; i < concurrency; i++) {
            futures.add(pool.submit(() -> {
                ready.countDown();
                if (!start.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("start barrier timeout");
                }

                HttpRequest request = HttpRequest.newBuilder(
                        URI.create(
                            "http://localhost:" + port + "/api/orders"
                        )
                    )
                    .header("Content-Type", "application/json")
                    .header("Idempotency-Key", key)
                    .header("Authorization", testAuthorizationHeader())
                    .POST(
                        HttpRequest.BodyPublishers.ofString(body)
                    )
                    .build();

                return http.send(
                    request,
                    HttpResponse.BodyHandlers.ofString()
                );
            }));
        }

        assertThat(ready.await(5, TimeUnit.SECONDS)).isTrue();
        start.countDown();

        List<HttpResponse<String>> replies = new ArrayList<>();
        for (Future<HttpResponse<String>> future : futures) {
            replies.add(future.get(20, TimeUnit.SECONDS));
        }

        assertThat(replies)
            .allSatisfy(reply ->
                assertThat(reply.statusCode()).isEqualTo(201)
            );

        assertThat(replies.stream()
            .map(HttpResponse::body)
            .distinct()
            .count()
        ).isEqualTo(1);

        Long orders = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM orders
            WHERE tenant_id = ? AND idem_key = ?
            """,
            Long.class, tenant, key
        );

        assertThat(orders).isEqualTo(1L);
    } finally {
        start.countDown();
        pool.shutdownNow();
    }
}
```

**Test fixture cần bổ sung:** `testAuthenticatedTenantId()` và `testAuthorizationHeader()` là helper của bộ test, phải trả identity hợp lệ trỏ đến cùng một tenant. Không giả mạo `X-Tenant` trong production. Phải có đủ connections/HTTP threads và timeout phù hợp. Kiểm tra số hàng với tenant+key **của chính test**; không đếm toàn bảng khi suite song song.

### 20.3. Kết luận đúng từ test này

- 16 requests được **phát gần đồng thời**; start barrier tạo áp lực tranh chấp.
- Tất cả nhận kết quả theo contract, cùng business result.
- PostgreSQL chỉ có một order tương ứng với key.

Nhưng scheduler có thể vẫn thực thi request đầu đủ nhanh trước khi 15 requests còn lại vào service. Bài kiểm thử này có giá trị, **chưa bảo đảm tái tạo race ở đúng statement**. Để chứng minh ranh giới atomic trước nguy cơ `check-then-insert`, cần một test có barrier/hook ở mục tiếp theo.

## 21. Deterministic race test: giữ transaction đầu ngay sau claim

Một concurrency test mạnh cần điều khiển **điểm gặp nhau**, không dựa vào `Thread.sleep(50)`.

### Kịch bản

```text
A enters CreateOrderService.
A INSERT key K succeeds but transaction is uncommitted.
A signals "claimed K" and waits on test-only latch.

B enters CreateOrderService with same K on another thread.
B attempts INSERT key K (unique index sees uncommitted conflict).
B must not create a second order.

Test releases A.
A inserts order + stored response, commits.
B's claim returns 0, reads existing result.

Assert:
  both calls resolve under bounded deadline,
  one order row and one completed key,
  same response payload,
  no deadlock/DB connection leakage.
```

### Test seam cần đặt ở đâu?

Có thể inject interface như `AfterIdempotencyClaimHook`, production implementation no-op, test implementation giữ `CountDownLatch` **sau INSERT claim, trước business mutation**. Đây là **test-only instrumentation**; nó không sửa uniqueness algorithm. Cần đảm bảo hook không chạy trong production profile và luôn được release trong `finally` để tránh treo CI.

Một pseudo-interface:

```java
interface AfterIdempotencyClaimHook {
    void afterClaim(String key);
}

@Component
@Profile("!idempotency-race-test")
class NoOpClaimHook implements AfterIdempotencyClaimHook {
    @Override
    public void afterClaim(String key) {}
}

// Test-profile bean signals claimedLatch, awaits releaseLatch.
```

Không cài hook bằng cách thả DB connection rồi tiếp tục work ở transaction khác, vì sẽ làm thay đổi boundary đang muốn kiểm chứng. Hook nằm **trong transaction đầu**; do đó test cần connection pool đủ cho cả A/B, nếu không B chỉ chờ lấy connection chứ chưa chạm unique index.

### Một assertion bị cấm suy diễn

Nếu A bị pause và B bị timeout trước khi A được release, không thể kết luận “B đã bị khóa đúng bởi unique constraint” chỉ từ timeout. Phải có instrumentation/DB trace xác nhận B thực sự tới bước claim, hoặc release A rồi kiểm tra B đi tới duplicate path/không tạo effect. Dùng bounded barriers và event probes có ý nghĩa.

## 22. Negative tests: cùng key khác payload, tenant, operation

### Bài A — Key trùng, payload khác

```text
Given: tenant A, key K, quantity=2 đã COMPLETED.
When:  tenant A gửi key K nhưng quantity=3.
Then:  409 IDEMPOTENCY_KEY_REUSED.
And:   Order cũ không đổi, không tạo order mới.
```

Chạy cả **tuần tự** lẫn **đồng thời**: A gửi quantity=2, B gửi quantity=3 với cùng K gần cùng lúc. Nếu A thắng thì B phải conflict; nếu B thắng thì A conflict. Test không nên mặc định request nào thắng nếu test không điều khiển claim order.

### Bài B — Tenant khác cùng key

```text
Given: authenticated tenant A và B, cùng chuỗi K.
When:  mỗi tenant gửi CREATE_ORDER với K.
Then:  scope của A/B tách biệt theo contract.
And:   tenant B không đọc được response/order của tenant A.
```

Đây là **authorization + idempotency isolation**, không phải chỉ database uniqueness test.

### Bài C — Cùng key cho operation khác

Nếu scope gồm operation, `CREATE_ORDER/K` và `CANCEL_ORDER/K` có thể là hai actions khác nhau. Nếu policy yêu cầu global key per tenant, phải trả conflict thay vì silently reuse; không tự suy từ URI.

### Bài D — Key thiếu hoặc rác

Kiểm tra 400, validation length, content type, header case theo HTTP semantics và không ghi DB. Không dùng user-provided key raw trong SQL string hay log nhạy cảm.

### Bài E — Retry sau lost response

```text
Given: first request commits order O1, response deliberately dropped.
When: client retries same key and payload.
Then: server returns O1, no O2.
And: no additional payment/outbox effect beyond policy.
```

Dùng network fault injection hoặc test seam **sau DB commit, trước response send**. Chỉ mock controller ném exception trước service chưa chứng minh trường hợp này.

## 23. Crash, rollback và partial external side effects

Một test reliability quan trọng cố tình gây failure ngay **sau khi claim key** nhưng **trước khi commit order**:

```text
A begins transaction.
A INSERT idempotency_request IN_PROGRESS.
A INSERT orders.
Test hook throws RuntimeException before stored response.
Transaction rolls back.

Expected:
  no order row,
  no idempotency row,
  retry with same key can become winner and succeed.
```

Nếu use case tạo **external payment authorization** trước khi lỗi, DB rollback không hủy payment. Test phải khẳng định remote outcome cần reconciliation, provider idempotency và Saga/compensating action tương ứng. Không gọi mô hình external side effect là “atomic DB idempotency” chỉ vì local transaction rollback sạch.

### Một kịch bản cạnh tranh nguy hiểm

- Worker A đã claim, gửi payment rồi bị pause.
- Lease hết, worker B takeover.
- B gửi payment lại.
- A trở lại và ghi response cũ.

Giải pháp cần **hai lớp**: provider idempotency để giảm duplicate charge và DB fencing/version để chặn stale worker finalize. Test chỉ kiểm tra số row ở Orders không phát hiện double charge nếu không quan sát provider ledger/journal.

## 24. Single-flight, cache và tài nguyên under load

**Single-flight** nghĩa là nhiều requests đang chờ cùng key chia sẻ một work execution, thường qua future/map trong một process. Nó giúp giảm tải nhưng không phải durable idempotency xuyên nhiều nodes.

| Cơ chế | Lợi ích | Giới hạn |
|---|---|---|
| Local `ConcurrentHashMap<Key, Future>` | Giảm duplicate work trong cùng JVM | Restart/multi-instance không chia sẻ |
| Redis `SET NX` | Coordination nhanh giữa nodes | Redis expiry/DB dual-write gap; cần fencing |
| PostgreSQL unique constraint | Bảo vệ atomic key claim bền vững | Blocking/connection occupancy cần quản lý |
| Durable job + queue | Chạy operation dài, không giữ HTTP/DB lock | Phức tạp lease/retry/state machine |
| Provider idempotency | Chống duplicate remote effect theo provider contract | Phụ thuộc scope/TTL/behavior của provider |
| Business unique constraint | Bảo vệ domain invariant lâu dài | Không tự replay HTTP response |

### Tránh biến duplicate storm thành connection pool exhaustion

Nếu 1.000 duplicates cùng K đều chờ DB transaction đầu, pool có thể hết connections và các operations khác bị chậm. Có thể tối ưu:

- Trả `202`/pending theo contract khi claim đã được commit.
- Local single-flight để gom requests trong một instance.
- Rate limit theo tenant/key, bounded queue.
- Short DB claim transaction và worker async với durable outbox.
- Timeouts/bulkheads, yêu cầu retry dùng cùng key.
- Metrics blocked duplicate count, pool wait và response latency.

**Ưu tiên correctness trước optimization.** Nếu có cả cache và DB, cache miss/race vẫn phải đi qua unique constraint như nguồn đúng cuối.

## 25. Nhiều nodes và nhiều vùng địa lý: giới hạn consistency

### Hai application nodes chung PostgreSQL writer

Unique index trên một PostgreSQL writer thường đủ tạo **linearization point** cho claim local transaction: chỉ một transaction claim thành công trong cơ sở dữ liệu ấy. Test không cần ép tất cả traffic đi cùng node, nhưng cần test routing sang hai nodes nếu deployment thực có scale.

### Multi-region active-active

Nếu mỗi region dùng local database riêng với asynchronous replication, cả hai regions có thể **đồng thời claim cùng key** trước khi nhìn thấy bản ghi của nhau. Idempotency theo từng DB không phải global idempotency.

Các lựa chọn thiết kế:

1. Route cùng key đến một ownership region/writer ổn định.
2. Dùng strongly consistent shared claim store nếu requirement đòi global uniqueness.
3. Chấp nhận eventual collision và có reconciliation/compensation rõ.
4. Dùng global business identity tại provider/ledger làm rào chắn cuối.
5. Document consistency boundary và failure behavior khi split brain.

**Không tuyên bố** một test single-node Testcontainers đã chứng minh global exactly-once giữa hai regions.

### Database failover

Ngay cả với một writer chính, failover replication lag có thể ảnh hưởng việc recovery thấy record claim đã commit hay chưa, phụ thuộc durability/RPO. Nếu yêu cầu rất cao, thêm test failover/replication consistency riêng; PostgreSQL container single instance không đủ bằng chứng.

## 26. Quan sát idempotency trong logs và metrics

Để debug một vụ duplicate, cần correlation qua các boundary:

| Signal | Dùng để xác minh |
|---|---|
| `tenantId` + operation + hashed key | Tách đúng scope mà không phơi raw key |
| `requestId` | Phân biệt HTTP attempts |
| `operationId` | Nhận diện logical operation |
| `payloadFingerprint` | Phát hiện key reuse mismatch |
| `claimOutcome` | WON, DUPLICATE, CONFLICT, IN_PROGRESS |
| `transactionOutcome` | COMMITTED, ROLLED_BACK, UNKNOWN |
| `orderId`/`paymentRef` | Gắn nghiệp vụ thực |
| `outboxEventId`/`Kafka eventId` | Theo dõi publish/replay |
| `leaseVersion` | Fencing stale workers |
| `replayedResponse` | Nhận biết cached/stored result |
| `dbLockWaitMs` | Phát hiện hotspot key |
| `duplicateSuppressedTotal` | Số attempts không tạo effect mới |

### Metrics gợi ý

- Idempotency claim success/duplicate/conflict counts.
- In-progress age và số stale claims.
- Wait time / DB lock contention / HTTP timeout count.
- Ratio of replayed responses vs newly executed requests.
- Duplicate business-effect incidents (phải về 0 theo invariant).
- Provider idempotency conflicts và unknown outcomes.
- Queue/backlog drain, outbox retry count.
- PostgreSQL connection pool occupancy và transaction duration.

Không ghi full payment body, access tokens hoặc `Idempotency-Key` thô vào log/public error nếu không có nhu cầu. Hash key để correlation; response result trong DB có thể chứa PII nên giới hạn quyền truy cập và retention.

## 27. Test isolation và CI: tránh false green/false red

Một test concurrency ổn định cần:

- Test data riêng: `tenantId`, `key`, `orderId`/`requestId` được tạo per scenario.
- Các concurrent attempts **dùng chung đúng key và payload** khi kiểm tra duplicate.
- PostgreSQL Testcontainers với migrations thực, unique constraints thật.
- Không dùng H2 để kết luận PostgreSQL conflict waiting.
- Connection pool và server threads đủ để các requests thực sự vào cùng ranh giới.
- Start barrier đồng thời, cộng thêm test hook nếu muốn ép race tại claim.
- Bounded futures/timeouts và `finally` release latches/shutdown executors.
- Không dọn orders/idempotency rows trong lúc requests còn đang chạy.
- Test auth fixture có cùng tenant cho duplicate case và tenant khác cho isolation case.
- Không dùng `@Transactional` trên JUnit để giả định rollback transaction do HTTP RANDOM_PORT xử lý.
- Query DB bằng connection độc lập sau HTTP response/service commit.
- Nếu có Kafka, chờ outbox/consumer terminal state trước cleanup.
- Dự kiến retries/deadlocks/serialization failures theo isolation contract.
- Không để `@DirtiesContext` hoặc test class khác làm thay đổi shared config bất ngờ.
- Kiểm tra JUnit XML có chạy `*IT`; build success nhưng test bị skip không phải PASS.

### Diagnostic khi một test fail

| Dấu hiệu | Giả thuyết | Probe |
|---|---|---|
| Hai orders cùng key | Unique constraint thiếu/sai scope; mutation trước claim | Schema, SQL order, rows per tenant/key |
| Một order nhưng hai charges | Provider idempotency thiếu | Provider request journal, authorization refs |
| Duplicate request trả 500 | Conflict SQL exception làm transaction abort | SQLSTATE, ON CONFLICT, TX boundaries |
| Request B treo lâu | A giữ transaction/unique index lock | Pg locks, pool wait, transaction duration |
| Different payload bị replay | Không so fingerprint hoặc canonicalization sai | Stored hash, operation fields |
| User B thấy result của user A | Scope tenant/authz sai | Principal, query WHERE tenant, API response |
| Sau crash key luôn IN_PROGRESS | Lease/recovery scanner thiếu | Claim age, fencing version |
| Retry tạo order khác sau TTL | Cleanup sớm, không có business guard | TTL, requestId/order uniqueness |
| Test race lúc pass lúc fail | Requests không thật sự overlap | Barrier/hook, DB query trace |
| H2 pass, PostgreSQL fail | Driver/isolation/SQL semantics khác | Real Testcontainers, migrations |
| Kafka event phát hai lần | Outbox relay at-least-once | EventId và consumer inbox dedup |
| HTTP 201 nhưng DB chưa có row | Response trước transaction commit/async contract sai | TX boundary, DB readback |

## 28. Bài thực hành: đặt hàng đồng thời cùng key

**Bối cảnh:** API `POST /api/orders` yêu cầu `Idempotency-Key`, authenticated tenant, sản phẩm và số lượng. PostgreSQL lưu `orders` và `idempotency_request`. Có thể phát `OrderCreated` qua transactional outbox. Payment provider là HTTP stub có idempotency theo `operationId`.

### Nhiệm vụ A — Retry sau hoàn tất

**Given:** tenant T, key K, payload P.

**When:** POST P/K một lần thành công; gửi lại P/K.

**Then:** cùng orderId/response theo contract; PostgreSQL chỉ một order, outbox event tạo một lần.

### Nhiệm vụ B — 16 requests đồng thời

**Given:** cùng T/K/P, start barrier và pool đủ capacity.

**When:** 16 HTTP requests qua `RANDOM_PORT` cùng bắt đầu.

**Then:** tất cả outcomes thuộc contract (replay hoặc pending rồi retry cùng key), cuối cùng chỉ một order. Nếu contract synchronous replay, assertions có thể yêu cầu tất cả status 201 và cùng body. Không giả định requests luôn hoàn tất theo thứ tự đã submit.

### Nhiệm vụ C — Ép race ở atomic claim

**Given:** request A đã INSERT claim nhưng chưa commit; hook giữ A.

**When:** B cố claim cùng K trên connection khác.

**Then:** B không tạo order khác; release A, cả hai giải quyết đúng; không deadlock và pool không bị cạn lâu hơn deadline.

### Nhiệm vụ D — Cùng key, payload khác

**Given:** K đang/đã claim với P1.

**When:** gửi K/P2 với quantity khác.

**Then:** 409 conflict theo contract, không được replay giả như P2 thành công và không tạo side effect mới.

### Nhiệm vụ E — Lost response và crash

**Given:** order O1 và stored response đã commit.

**When:** response tới client mất; client retry K/P.

**Then:** vẫn trả O1, không tạo O2. Tiếp tục thử lỗi trước DB commit; cả claim và order rollback, retry có thể thành winner hợp lệ.

### Nhiệm vụ F — External payment

**Given:** provider stub trả response timeout **sau khi đã tạo** authorization A1.

**When:** worker/caller retry cùng logical operation.

**Then:** provider chỉ một authorization; app reconcile theo cùng key, chỉ một order và không tạo double charge. DB uniqueness riêng chưa đủ; cần kiểm chứng provider ledger/journal.

### Nhiệm vụ G — TTL và stale claim

**Given:** key K COMPLETED và một key K2 IN_PROGRESS quá lease.

**When:** cleanup/recovery scanner chạy.

**Then:** K không bị xóa trước retention contract; K2 được xử lý bởi worker có fencing hợp lệ, worker cũ không finalize stale result; không tạo effect trùng.

### Phiếu bằng chứng

| Boundary | Expected | Probe |
|---|---|---|
| HTTP/API | Retry contract/status/body | Real HTTP responses, replay header |
| Authentication | Scope tenant/user đúng | Auth principal + cross-tenant test |
| Atomic claim | Một winner | PostgreSQL unique key + insert count |
| Local transaction | Order/result cùng commit hoặc rollback | JDBC readback |
| Concurrency | Requests thật sự overlap | Barrier + test-only claim hook |
| Result replay | Cùng orderId cho same key/payload | Stored response + HTTP body |
| Payload mismatch | 409, không effect | Fingerprint + DB unchanged |
| External provider | Không double charge | HTTP request journal, ledger/idempotency |
| Kafka/outbox | Event effect một lần | Outbox/eventId/inbox/offset theo scope |
| Crash/recovery | Không stuck hoặc tạo mới sai | DB job state, lease/fencing version |
| CI | Tests được chạy, resources sạch | JUnit XML, cleanup assertions |

**Tiêu chí đạt:** ít nhất một JUnit integration test đồng thời qua HTTP thật + PostgreSQL Testcontainers, một case cùng key khác payload, một rollback/retry hoặc lost-response case; nếu endpoint gọi provider/produces Kafka thì phải đo thêm side effects ngoài DB.

## 29. Checklist review trước khi merge

- [ ] Đã định nghĩa logical operation và scope key theo tenant/user + operation?
- [ ] Key được validate, không coi là credential, không lấy tenant từ header không tin cậy?
- [ ] Cùng key/payload có kết quả ổn định, không tạo side effect lần nữa?
- [ ] Cùng key/payload khác trả conflict theo contract?
- [ ] Client retry giữ nguyên key qua timeout/network loss?
- [ ] Test phân biệt retry tuần tự và request trùng đến thật sự đồng thời?
- [ ] Claim có unique constraint đúng trong PostgreSQL, không chỉ check-then-act?
- [ ] Nếu dùng row lock, đã hiểu row chưa tồn tại không được khóa?
- [ ] DB mutation và stored response nằm cùng transaction khi áp pattern DB-local?
- [ ] Đã hiểu `@Transactional` proxy, isolation và PostgreSQL `ON CONFLICT` semantics?
- [ ] Có bounded timeout/wait, không giữ DB lock qua remote call dài?
- [ ] Stored response chỉ gồm dữ liệu được phép replay và bảo vệ quyền truy cập?
- [ ] Fingerprint được canonical hóa nhất quán khi JSON field order khác?
- [ ] Async claim có lease, retry, fencing và reconciliation cho stale workers?
- [ ] Key TTL và cleanup không làm retry muộn tạo duplicate trái hợp đồng?
- [ ] External side effect có idempotency/reconciliation riêng với provider?
- [ ] Outbox/inbox và Kafka consumer tránh duplicate event/business effect?
- [ ] Mọi branch failure trả kết quả đúng: terminal, retryable hoặc outcome unknown?
- [ ] Test có start barrier và test seam để ép race tại claim khi cần?
- [ ] PostgreSQL Testcontainers thật, migrations và constraints đã được áp dụng?
- [ ] HTTP RANDOM_PORT test không dựa vào JUnit rollback để dọn server transactions?
- [ ] Test data, tenant, key, Kafka topic/group và provider state được cô lập?
- [ ] Không cleanup khi concurrent requests/consumer jobs còn chạy?
- [ ] Có kiểm tra số business effects, không chỉ HTTP statuses?
- [ ] Test không tạo deadlocks/resource leak hoặc retry storm trong CI?
- [ ] JUnit/Gradle/Maven thực sự chạy required integration tests, không skip ngầm?

## 30. Câu hỏi tự kiểm tra

**1. Tại sao test retry tuần tự không đủ chứng minh idempotency đồng thời?** Vì hai requests có thể đều vượt qua check-then-act trước khi bất kỳ request nào ghi key.

**2. Idempotency key có tự chống duplicate không?** Không. Cần scope, atomic claim, transaction và result storage.

**3. Vì sao nên có unique constraint trong DB?** Nó tạo ranh giới đồng bộ giữa các threads và nhiều nodes cùng sử dụng DB.

**4. `synchronized` trên service bean có đủ khi chạy 3 JVM không?** Không. Mutex đó chỉ áp dụng trong một process/instance.

**5. PostgreSQL `SELECT FOR UPDATE` trên key chưa tồn tại có khóa được key không?** Không theo cách thường giả định; cần insert unique claim hoặc cơ chế khóa riêng.

**6. Cùng key nhưng payload khác phải xử lý thế nào?** Trả conflict theo contract sau khi so fingerprint, không replay như một request tương đương.

**7. Vì sao hash raw JSON có thể gây false mismatch?** JSON properties có thể đổi thứ tự mà không đổi ý nghĩa dữ liệu.

**8. Client mất response sau DB commit thì retry có tạo order mới không?** Không. Server đọc lại stored result theo cùng key.

**9. Hai tenants dùng cùng chuỗi key có luôn conflict không?** Không nếu scope bao gồm tenant; authorization vẫn phải được thực thi.

**10. Vì sao `@Transactional` trên controller/test không tự bảo vệ provider HTTP?** Provider có transaction và resource riêng, không tham gia local DB transaction.

**11. Bắt duplicate SQL error trong cùng PostgreSQL transaction rồi SELECT lại có luôn an toàn không?** Không. Transaction có thể đã failed/rollback-only; dùng `ON CONFLICT` hoặc boundary mới.

**12. Tại sao cần giới hạn transaction duration khi nhiều duplicates?** Chúng có thể chờ unique-index lock và chiếm connections/threads.

**13. `IN_PROGRESS` có luôn nhìn thấy ở PostgreSQL khi claim và order cùng transaction không?** Không. Hàng chưa commit không hiển thị; duplicate có thể chờ commit rồi thấy COMPLETED.

**14. Vì sao async claim cần lease/fencing?** Worker chết/tạm dừng có thể khiến worker mới takeover; stale worker không được overwrite result.

**15. TTL key hết có nhất thiết an toàn cho phép replay tạo order mới không?** Không. Retry muộn có thể gây duplicate; cần retention/business uniqueness policy.

**16. Redis `SETNX` có thay PostgreSQL unique order guard không?** Không nếu Redis và PostgreSQL không atomically commit và có thể mất cache/lock.

**17. Một order nhưng hai payments có phải API idempotent đầy đủ không?** Không. Side effects ngoài DB cũng phải được bảo vệ.

**18. Kafka group offset có thể thay inbox eventId không?** Không. Event có thể replay/republish ở offset mới.

**19. 16 requests start cùng latch có chắc đụng nhau trong DB không?** Không tuyệt đối. Cần test-only barrier sau claim để tái tạo race deterministically.

**20. Câu hỏi cốt lõi của integration test idempotency là gì?** **Khi nhiều attempts cùng một operation đến đồng thời, hệ thống có xác định duy nhất một winner, bảo vệ mọi side effect và trả lại kết quả đúng sau lỗi/retry không?**

**Kết luận:** Idempotency key khi nhiều yêu cầu trùng đến đồng thời là **bài toán đồng bộ và transaction**, không phải chỉ cache kết quả theo chuỗi key. PostgreSQL unique constraint và atomic claim có thể bảo đảm một business effect local trong một transaction; payload fingerprint và scope tenant ngăn replay sai; bounded wait, lease/fencing và response retention giúp phục hồi khi request mất kết nối hoặc worker chết. Với payment, Kafka và các dependency khác, phải mở rộng bằng provider idempotency, outbox/inbox và reconciliation. Integration tests dùng HTTP thật, JUnit concurrency barriers, Spring TestContext và PostgreSQL Testcontainers cần kiểm chứng **cả trạng thái phản hồi và side effects sau commit**, để tự tin rằng hệ thống không tạo duplicate dù các requests đến cùng lúc trên nhiều application nodes.
