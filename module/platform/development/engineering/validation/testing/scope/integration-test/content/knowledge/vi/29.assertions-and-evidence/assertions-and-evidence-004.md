# Tránh assertion phụ thuộc quá chặt vào chi tiết triển khai

> **Chương:** Assertion và bằng chứng  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Phạm vi:** Học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **hợp đồng quan sát được** (observable contract), **bất biến nghiệp vụ** (invariant), **side effect cần kiểm chứng** và **chi tiết triển khai nội bộ**.
2. Nhận diện assertion dễ vỡ khi đổi refactor: đếm số lần gọi method nội bộ, kiểm tra nguyên chuỗi SQL/stack trace, thứ tự không được quy định, UUID/timestamp ngẫu nhiên hay snapshot của toàn bộ response.
3. Thiết kế **JUnit + Spring TestContext + MockMvc + PostgreSQL Testcontainers** kiểm tra HTTP contract, giao dịch thực và dữ liệu đã commit mà không phụ thuộc JPA/JDBC implementation được chọn.
4. Chọn assertion đủ mạnh để bắt lỗi thật: status và error code ổn định, dữ liệu bắt buộc, quan hệ giữa các thực thể, tính nhất quán giữa response và database, idempotency, rollback, tenant isolation và không có side effect ngoài dự kiến.
5. Kiểm thử phụ thuộc HTTP, Kafka/outbox, cache, thời gian, ordering và concurrency theo **semantics đã cam kết**, không buộc framework chạy đúng lịch nội bộ tưởng tượng.
6. Hiểu giới hạn: **assertion ít phụ thuộc triển khai không đồng nghĩa assertion lỏng**. Cần kiểm tra những thay đổi quan trọng với người dùng, giữ evidence và thông báo lỗi chẩn đoán được.
7. Xây ma trận bằng chứng, bài tập refactor, checklist và chiến lược CI giảm flaky tests nhưng vẫn phát hiện regression.

## 1. Vấn đề: code đúng hơn sau refactor nhưng test lại hỏng

Giả sử một ứng dụng Spring Boot xử lý đặt giữ hàng (reservation). Hợp đồng công khai:

~~~http
POST /v1/reservations
Authorization: Bearer <valid-token>
Idempotency-Key: d65a1931-9954-4807-a682-2c24d144a8ca
Content-Type: application/json

{"sku":"SKU-42","quantity":2}
~~~

Nếu còn hàng, server tạo reservation, trừ tồn kho, trả mã receipt:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "reservationId": "12345678-aaaa-4aaa-8aaa-000000000001",
  "sku": "SKU-42",
  "quantity": 2,
  "status": "RESERVED"
}
~~~

Team triển khai ban đầu dùng Spring Data JPA:

~~~java
stockRepository.findBySku(sku);
stockRepository.save(stock);
reservationRepository.save(reservation);
~~~

Một test có thể viết:

~~~java
verify(stockRepository, times(1)).findBySku("SKU-42");
verify(stockRepository, times(1)).save(any(Stock.class));
verify(reservationRepository, times(1)).save(any());
~~~

Sau đó team cải tiến concurrency bằng một câu **PostgreSQL UPDATE có điều kiện**, bỏ lookup/save cũ. API vẫn trả đúng receipt, tồn kho vẫn trừ chính xác một lần, database không còn lost-update bug, nhưng test trên **FAIL** vì số lần gọi repository đã thay đổi.

**Đây là một dấu hiệu coupling vào triển khai**: test coi một cách thực hiện cụ thể là yêu cầu nghiệp vụ mặc dù yêu cầu không quy định cách đó.

Một integration test hữu ích hơn sẽ kiểm chứng:

- Request được chấp nhận theo API contract, HTTP **201** và receipt có các field cần thiết.
- Database thật có **một reservation** cho requestId/tenant.
- Tồn kho của đúng tenant/SKU giảm từ 5 xuống **3**.
- Replay cùng idempotency key không tạo thêm reservation, không giảm stock lần nữa.
- Yêu cầu vượt stock nhận business error và transaction không để lại row mồ côi.

Các assertions này **tiếp tục đúng** khi team chuyển từ JPA sang JDBC, thay tên repository, đổi cấu trúc service, thêm caching hoặc tối ưu câu SQL, miễn là hành vi và bất biến đã cam kết không đổi.

### 1.1. Minh họa coupling và độ mạnh của bằng chứng

| Assertion | Nó thực sự kiểm tra | Dễ hỏng vì refactor? | Có chứng minh tính đúng nghiệp vụ? |
|---|---|---|---|
| **verify(repo).save()** | Một method của mock được gọi | Cao | Không chứng minh commit |
| **verifyNoMoreInteractions(repo)** | Mock không bị gọi thêm method nào | Rất cao | Thường không |
| **SQL đúng nguyên chuỗi** | Implementation dùng câu SQL cụ thể | Cao | Chưa chứng minh kết quả |
| **HTTP 201** | Contract status | Thấp | Chưa đủ nếu DB state sai |
| **HTTP field sku/quantity/status** | Contract response | Thấp khi field ổn định | Có, một phần |
| **Stock giảm 2 và reservation được ghi** | Persisted business effect | Thấp khi schema đổi, nếu test query được cập nhật | Có |
| **Conservation stock + reservation** | Bất biến hệ thống | Thấp theo implementation | Mạnh hơn check riêng từng count |
| **Replay giữ nguyên reservationId** | Idempotency contract | Thấp | Mạnh |
| **Không ghi row khi bị từ chối** | Transaction/rollback behavior | Thấp | Mạnh |

Khi bảng schema thay đổi, test SQL trực tiếp có thể cần cập nhật **adapter truy vấn bằng chứng**. Điều quan trọng là **ý nghĩa assertion** giữ nguyên; nó không hứa rằng test code sẽ bất biến tuyệt đối trước mọi migration.

### 1.2. Phân biệt test bảo vệ contract với test chi tiết nội bộ

Không phải mọi assertion về implementation đều vô ích. Nếu có requirement **không gọi payment provider lần thứ hai** khi retry, số lần gọi **remote charge** là business contract về side effect, đáng kiểm tra. Nhưng số lần một private helper được gọi thường không phải contract.

Quy tắc:

> Assert điều người dùng, hệ thống phụ thuộc hoặc người vận hành **có quyền dựa vào**, không assert cách một class hiện tại tình cờ đạt kết quả đó.

## 2. Ba tầng quan sát: response, persisted state và external effects

Một integration test thường cần bằng chứng ở nhiều tầng:

~~~mermaid
flowchart TD
    A[HTTP request có identity và requestId] --> B[Spring MVC + Security]
    B --> C[Service nghiệp vụ]
    C --> D[PostgreSQL transaction]
    C --> E[HTTP dependency / Kafka / object store]
    D --> F[Trạng thái đã commit]
    E --> G[Side effect được quan sát]
    B --> H[HTTP response]
    F --> I[Assertion theo business invariant]
    H --> I
    G --> I
~~~

### 2.1. Response evidence

Kiểm tra người gọi thấy gì:

- HTTP status, content type, headers bắt buộc.
- Field/type/giá trị semantic trong response.
- Error code ổn định và không lộ thông tin nhạy cảm.
- Idempotency hoặc pagination contract.
- Thứ tự **chỉ nếu** contract quy định.

Không kiểm tra thứ tự JSON properties, whitespace, stack trace hoặc auto-generated request ID cụ thể khi chúng không phải yêu cầu.

### 2.2. Persisted evidence

Kiểm tra authoritative store:

- Số reservation rows đúng scope tenant/requestId.
- Quantity của receipt và row khớp.
- Stock không âm và conservation đúng.
- Business rejection rollback đúng.
- Cùng idempotency key không tạo duplicate.
- Migrations/constraints đã thực sự chạy trên PostgreSQL.

Đọc kết quả **sau transaction đã commit**. Không chỉ gọi mock repository rồi coi đã có dữ liệu bền vững.

### 2.3. External-effect evidence

Nếu workflow có external effects:

- Một payment charge duy nhất theo paymentId/idempotency key.
- Một durable outbox intent theo eventId và payload semantic.
- Consumer nhận và áp dụng event đúng một lần về mặt side effect dù broker redelivery.
- S3 object bytes/checksum thực khớp metadata, không chỉ mock PutObject success.

**Cần hỏi đang chứng minh tầng nào.** Một MockMvc test + mock payment chỉ bảo vệ HTTP mapping, không chứng minh nhà cung cấp payment thực hiện charge một lần.

### 2.4. Không phải cứ kiểm tra nhiều field là tốt hơn

Assertion quá chặt thường kiểm tra các field không thuộc contract:

~~~java
assertEquals(
    "{\"reservationId\":\"123\","
    + "\"status\":\"RESERVED\",\"createdAt\":1700000000000}",
    response.getContentAsString()
);
~~~

Nó hỏng khi framework đổi thứ tự keys, timestamp được format ISO 8601 thay vì epoch dù contract cho phép, hoặc ID là UUID khác.

Thay bằng JSON field assertions (sau khi biết hợp đồng thực tế):

~~~java
mockMvc.perform(request)
    .andExpect(status().isCreated())
    .andExpect(content().contentTypeCompatibleWith(
        MediaType.APPLICATION_JSON
    ))
    .andExpect(jsonPath("$.status").value("RESERVED"))
    .andExpect(jsonPath("$.sku").value("SKU-42"))
    .andExpect(jsonPath("$.quantity").value(2))
    .andExpect(jsonPath("$.reservationId").isNotEmpty());
~~~

**Chỉ kiểm tra isNotEmpty cũng có thể quá yếu**: nếu hợp đồng yêu cầu UUID, hãy parse UUID và đối chiếu với row DB, thay vì chấp nhận bất kỳ chuỗi không rỗng nào.

## 3. Chọn assertion ở đúng ranh giới của hợp đồng

### 3.1. Contract assertion: yêu cầu bên ngoài

Một API hứa trả **201** cho reservation mới và **409** cho thiếu hàng. Status này đáng kiểm tra chính xác. Nếu nó thay đổi thành 200 hoặc 500 ngoài ý muốn, đó là regression, không phải refactor vô hại.

~~~java
assertEquals(201, response.getStatus());
assertEquals("RESERVED", json.path("status").asText());
~~~

Nhưng không cần biết ReservationController gọi private method nào để đạt kết quả đó.

### 3.2. Invariant assertion: quy luật phải luôn đúng

Với một tập requests chỉ có reserve, không có restock/cancel:

\[
\text{initialStock}=\text{availableAfter}
 +\sum_{\text{committedReservations}}\text{quantity}
\]

Các giả định của phương trình phải được ghi rõ. Nếu workflow có trả hàng, điều chỉnh thủ công hoặc nhập kho, phải đưa các biến đó vào conservation equation; không dùng công thức này ngoài phạm vi.

### 3.3. Relation assertion: mối quan hệ mạnh hơn literal

Không hardcode UUID do server sinh:

~~~java
UUID returnedId = UUID.fromString(
    json.readTree(responseBody)
        .path("reservationId").asText()
);

UUID persistedId = jdbc.queryForObject(
    """
    SELECT reservation_id FROM reservations
    WHERE tenant_id = ? AND request_id = ?
    """,
    UUID.class, tenant, requestId
);

assertEquals(persistedId, returnedId);
~~~

Assertion này bền trước thay đổi thuật toán tạo UUID nhưng vẫn mạnh: nó ngăn API trả receipt của reservation khác.

### 3.4. Absence assertion: không có tác động ngoài ý muốn

Với lỗi validation trước transaction:

~~~java
assertEquals(400, response.getStatus());
assertEquals(0, reservationCount(tenant, requestId));
assertEquals(5, remainingStock(tenant, sku));
~~~

Nhưng **absence là một khẳng định theo thời điểm**. Nếu worker bất đồng bộ vẫn đang chạy, “chưa thấy row sau 100 ms” không chứng minh sẽ không có row sau đó. Khi có async workflows, cần chờ terminal state/checkpoint hoặc kiểm soát hết writers liên quan.

### 3.5. Interaction assertion: chỉ khi tương tác là contract

Với retry thanh toán, business requirement có thể là **provider không bị charge trùng**. Kiểm tra số payment operations theo idempotency key tại fake server/provider sandbox là hợp lý. Nhưng **verify(paymentAdapter).createRequestDto()** không chứng minh side effect thực hay exactly-once behavior.

**Mức độ coupling nên có chủ đích**, không phải một quy tắc cấm tuyệt đối mọi interaction test.

## 4. Ma trận: assertion nào nên giữ nguyên khi refactor?

| Refactor | Assertion nên tiếp tục PASS | Assertion cần xem xét |
|---|---|---|
| Spring Data JPA → JdbcTemplate | HTTP contract, committed business state, idempotency | Mock repository calls, ORM-specific flush |
| Đổi tên method service | Response + persisted invariants | Verify private/helper method |
| Tối ưu SQL 2 statements → 1 guarded UPDATE | Stock/reservation correct | Exact SQL, statement count |
| Thêm caching read-only | Status, result values, authorization | Số repository finds |
| Thay UUID generator | Valid UUID + response–DB identity relation | Hardcoded UUID literal |
| Thay JSON serializer | Field/types hợp đồng, content type | Raw JSON ordering/whitespace |
| Tăng retry GET phụ thuộc | Một user operation/committed side effect | Exact outbound request count nếu không hứa |
| Đổi scheduler Kafka consumer | Eventually expected projection IDs, dedup | Sleep duration, partition assignment/order toàn cục |
| Sửa migration/schema | Business invariants và semantics | Direct SQL evidence query adapter |
| Tối ưu lock/transaction | No oversell, no duplicate, rollback | Lock acquisition ordering/timing |

**Mục đích** không phải làm test luôn xanh bất kể code thay đổi. Nếu refactor phá một contract — ví dụ idempotency bị mất — test **phải đỏ**, dù method calls không đổi.

## 5. Ví dụ xuyên suốt: thiết kế API và database đủ để kiểm thử

### 5.1. Quy tắc nghiệp vụ và các điểm quan sát

Hệ thống có:

- **POST /v1/reservations** nhận SKU, quantity và Idempotency-Key.
- Tenant đến từ **JWT principal đã xác thực**, không lấy từ JSON body.
- Một reservation mới thành công trả **201**; replay cùng key/payload trả **200** với cùng receipt.
- Nếu thiếu stock, trả **409** với stable code **STOCK_NOT_AVAILABLE**.
- Cùng key nhưng payload khác trả **409 IDEMPOTENCY_CONFLICT**.
- Validation sai trả **400**; thiếu quyền phải bị SecurityFilterChain từ chối.
- Sau request mới thành công, stock giảm một lần, một reservation được commit; khi thất bại, không có partial reservation.

Đây là **contract minh họa**; API thật có thể chọn status khác nếu có tài liệu thống nhất. Integration test bảo vệ lựa chọn đó, không khẳng định mọi hệ thống phải trả 409 khi hết stock.

### 5.2. Schema PostgreSQL

~~~sql
CREATE TABLE inventory_stock (
    tenant_id VARCHAR(80) NOT NULL,
    sku VARCHAR(100) NOT NULL,
    available INTEGER NOT NULL CHECK (available >= 0),
    version BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, sku)
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    request_id UUID NOT NULL,
    sku VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(30) NOT NULL DEFAULT 'RESERVED',
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    CONSTRAINT uq_tenant_request UNIQUE (tenant_id, request_id),
    CONSTRAINT fk_reservation_stock FOREIGN KEY (tenant_id, sku)
        REFERENCES inventory_stock(tenant_id, sku)
);
~~~

Đặt migration trong thư mục migration do build Spring Boot/Flyway/Liquibase của dự án quản lý. **Không dùng H2 tự thay PostgreSQL** rồi suy SQL locking/unique-conflict và transaction isolation đã được kiểm chứng.

Các ràng buộc này là **cơ chế bảo vệ đúng đắn** đáng kiểm tra trong integration suite:

- Một tenant không tạo hai reservations cho cùng requestId.
- Tồn kho không thể commit số âm.
- Một reservation phải thuộc SKU/tenant tồn tại.
- Quantity phải dương.

Nhưng riêng CHECK available >= 0 không chứng minh conservation. Code có thể làm giảm stock 2 lần trong khi chỉ tạo một reservation; số còn lại vẫn dương. Cần cross-check với rows đã commit.

### 5.3. DTO và domain exceptions

~~~java
import java.time.Instant;
import java.util.UUID;

record ReserveRequest(String sku, int quantity) {}

record ReservationReceipt(
    UUID reservationId,
    String sku,
    int quantity,
    String status,
    Instant createdAt
) {}

record ReserveResult(
    ReservationReceipt receipt,
    boolean newlyCreated
) {}

class InvalidReservationException extends RuntimeException {}
class StockUnavailableException extends RuntimeException {}
class IdempotencyConflictException extends RuntimeException {}
~~~

Các exceptions này có ý nghĩa domain để mapping công khai; không dùng thông điệp exception nội bộ làm stable error code.

### 5.4. Tách identity của request khỏi ID do server sinh

**requestId** (Idempotency-Key) là operation ID do caller gửi. **reservationId** là resource ID do server sinh. Hai ID có thể khác nhau:

~~~text
requestId=K → reservationId=R
first POST K → 201 receipt R
retry POST K → 200 same receipt R
POST K với payload khác → 409 conflict
~~~

Không assert R bằng UUID literal trong test; hãy assert UUID hợp lệ và **R được lưu trong DB đúng cho K**. Ngược lại, K do test tự tạo có thể assert **exact equality** vì đó là input ổn định của test.

## 6. Implementation tham chiếu: bảo vệ invariant nhưng không áp đặt chi tiết

Đoạn mã sau dùng Spring JDBC làm một implementation có thể kiểm thử. Nó **không phải điều mà test bắt buộc giữ nguyên sau refactor**.

### 6.1. Giao dịch ngắn với idempotency và guarded UPDATE

~~~java
import java.sql.Timestamp;
import java.time.Instant;
import java.util.List;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class ReservationService {
    private final JdbcTemplate jdbc;

    ReservationService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public ReserveResult reserve(
            String tenant, UUID requestId, ReserveRequest command) {
        if (tenant == null || tenant.isBlank()
                || requestId == null
                || command == null
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0) {
            throw new InvalidReservationException();
        }

        UUID reservationId = UUID.randomUUID();
        int inserted = jdbc.update(
            """
            INSERT INTO reservations (
                reservation_id, tenant_id, request_id,
                sku, quantity, status
            )
            VALUES (?, ?, ?, ?, ?, 'RESERVED')
            ON CONFLICT (tenant_id, request_id) DO NOTHING
            """,
            reservationId, tenant, requestId,
            command.sku(), command.quantity()
        );

        if (inserted == 0) {
            ReservationReceipt previous =
                loadReceipt(tenant, requestId);
            if (!previous.sku().equals(command.sku())
                    || previous.quantity() != command.quantity()) {
                throw new IdempotencyConflictException();
            }
            return new ReserveResult(previous, false);
        }

        int changed = jdbc.update(
            """
            UPDATE inventory_stock
            SET available = available - ?,
                version = version + 1
            WHERE tenant_id = ?
              AND sku = ?
              AND available >= ?
            """,
            command.quantity(), tenant, command.sku(),
            command.quantity()
        );
        if (changed != 1) {
            // Rollback INSERT reservation cùng transaction.
            throw new StockUnavailableException();
        }

        return new ReserveResult(
            loadReceipt(tenant, requestId), true
        );
    }

    private ReservationReceipt loadReceipt(
            String tenant, UUID requestId) {
        return jdbc.query(
            """
            SELECT reservation_id, sku, quantity,
                   status, created_at
            FROM reservations
            WHERE tenant_id = ? AND request_id = ?
            """,
            (rs, row) -> new ReservationReceipt(
                rs.getObject("reservation_id", UUID.class),
                rs.getString("sku"),
                rs.getInt("quantity"),
                rs.getString("status"),
                rs.getTimestamp("created_at").toInstant()
            ),
            tenant, requestId
        ).stream().findFirst().orElseThrow(
            () -> new IllegalStateException(
                "Committed reservation not found"
            )
        );
    }
}
~~~

**Vì sao INSERT trước rồi UPDATE?** Unique constraint ngăn hai transactions của cùng tenant/requestId trừ stock hai lần. Nếu UPDATE không đổi row vì thiếu stock, Spring rollback INSERT bởi RuntimeException. Test kiểm tra **kết quả đã commit và rollback**, không phụ thuộc service dùng hai statements này mãi mãi.

Giới hạn của implementation:

- Giả định PostgreSQL **READ COMMITTED** và unique constraint có semantics phù hợp. Với REPEATABLE READ/SERIALIZABLE, serialization conflict có thể cần xử lý retry đúng ranh giới transaction.
- Với payload thật có nhiều trường, idempotency fingerprint phải chứa mọi field ảnh hưởng nghiệp vụ, không chỉ SKU/quantity.
- Với outbox/payment, JDBC transaction này **không rollback side effect ngoài DB**; cần thiết kế riêng.
- Khi chuyển sang JPA/Hibernate, transaction management và flush timing thay đổi, nhưng contract commit/rollback không đổi.

### 6.2. Không để framework implementation quyết định test specification

Ví dụ test không nên yêu cầu tất cả điều sau:

~~~java
verify(transactionManager).getTransaction(any());
verify(stockRepository).saveAndFlush(any());
verify(entityManager).clear();
verify(sqlLogger).log(any());
~~~

Các method này là cách Spring/JPA hiện tại vận hành, không phải quy tắc người dùng cần. Thay vào đó assert:

~~~text
HTTP success receipt
  ↔ chính xác một reservation của tenant/requestId
  ↔ stock giảm đúng quantity
  ↔ không có duplicate khi replay
~~~

Chỉ khi có **một requirement về SQL count hoặc performance budget** được đo đạc và công bố, test mới nên kiểm tra SQL behavior ở suite riêng, thay vì cưỡng ép mọi integration test phải có đúng N statements.

## 7. API controller và error contract: đâu là trường đáng assert?

### 7.1. Controller có tenant được xác thực

~~~java
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/v1/reservations")
class ReservationController {
    private final ReservationService reservations;

    ReservationController(ReservationService reservations) {
        this.reservations = reservations;
    }

    @PostMapping
    @PreAuthorize("hasAuthority('SCOPE_reservations.write')")
    ResponseEntity<ReservationReceipt> reserve(
            @RequestHeader("Idempotency-Key") UUID requestId,
            @RequestBody ReserveRequest command,
            @AuthenticationPrincipal Jwt principal) {
        String tenant = principal.getClaimAsString("tenant_id");
        if (tenant == null || tenant.isBlank()) {
            throw new AccessDeniedException(
                "Verified tenant is required"
            );
        }
        ReserveResult result =
            reservations.reserve(tenant, requestId, command);
        return ResponseEntity
            .status(result.newlyCreated()
                ? HttpStatus.CREATED : HttpStatus.OK)
            .body(result.receipt());
    }
}
~~~

Hợp đồng quan sát được gồm HTTP status, response JSON, cùng reservationId ở replay và tenant isolation. Nó **không** gồm tên biến local, constructor injection, cách service phân lớp hay việc controller tạo bao nhiêu DTO trung gian.

### 7.2. Error handler dùng Problem Details

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ReservationErrorAdvice {

    @ExceptionHandler(InvalidReservationException.class)
    ResponseEntity<ProblemDetail> invalid(
            InvalidReservationException e) {
        return error(
            HttpStatus.BAD_REQUEST,
            "INVALID_RESERVATION",
            "Reservation request is invalid"
        );
    }

    @ExceptionHandler(StockUnavailableException.class)
    ResponseEntity<ProblemDetail> outOfStock(
            StockUnavailableException e) {
        return error(
            HttpStatus.CONFLICT,
            "STOCK_NOT_AVAILABLE",
            "Requested quantity is unavailable"
        );
    }

    @ExceptionHandler(IdempotencyConflictException.class)
    ResponseEntity<ProblemDetail> conflict(
            IdempotencyConflictException e) {
        return error(
            HttpStatus.CONFLICT,
            "IDEMPOTENCY_CONFLICT",
            "Request key was used for a different operation"
        );
    }

    private ResponseEntity<ProblemDetail> error(
            HttpStatus status,
            String stableCode,
            String safeDetail) {
        ProblemDetail body =
            ProblemDetail.forStatusAndDetail(
                status, safeDetail
            );
        body.setProperty("code", stableCode);
        return ResponseEntity
            .status(status)
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .body(body);
    }
}
~~~

**RFC 9457 Problem Details** có các trường chuẩn như type/title/status/detail/instance và cho phép extensions như **code**. Nếu API đã hứa code ổn định, assertion nên check chính xác **code**. Không cần check nguyên **title/detail** nếu chúng được phép bản địa hóa hay chỉnh câu chữ.

Ngược lại, nếu **detail** là một phần của contract được phía client parse (không khuyến khích), thay đổi nó là thay đổi contract và test cần phản ánh thực tế đó. Đừng bỏ assertion vì “ngại test đỏ”.

### 7.3. Spring Security: một lớp riêng của hợp đồng

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
class ReservationSecurity {
    @Bean
    SecurityFilterChain security(HttpSecurity http)
            throws Exception {
        http
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session ->
                session.sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS
                )
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/v1/reservations")
                    .authenticated()
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth ->
                oauth.jwt(Customizer.withDefaults())
            );
        return http.build();
    }
}
~~~

Cấu hình **csrf.disable()** chỉ là minh họa cho Bearer-token API không dùng session cookie để xác thực. Không sao chép vào ứng dụng browser-based dùng cookies mà không phân tích CSRF. Trong production cần validation JWT issuer/audience/signature và policy tenant. Test dùng **spring-security-test jwt()** bên dưới **không chứng minh cryptographic verification**; đó là ranh giới của một suite khác.

### 7.4. Chọn status code theo contract

| Trường hợp | Public status ví dụ | Code đáng assert | Side effect đáng assert |
|---|---:|---|---|
| Reservation mới | 201 | Không có business error | Một row; giảm stock đúng |
| Replay cùng key/payload | 200 | Không có business error | Row/stock không đổi |
| Quantity bằng 0 | 400 | INVALID_RESERVATION | Không row, không stock change |
| Stock không đủ | 409 | STOCK_NOT_AVAILABLE | Rollback INSERT |
| Key đã dùng payload khác | 409 | IDEMPOTENCY_CONFLICT | Không operation mới |
| Thiếu authentication | 401 | Security entry point tùy contract | Không side effect |
| Có principal nhưng thiếu scope | 403 | Access denied theo contract | Không side effect |
| DB unavailable | 5xx | Mã infrastructure riêng theo policy | Không tự chuyển thành thiếu stock |

Không gộp tất cả negative paths thành một assertion chỉ kiểm tra **is4xxClientError** nếu người gọi phải phân biệt 400/403/409. Ngược lại, assert response **đúng từng byte** bao gồm reason phrase hay server header tự sinh có thể không cần thiết.

## 8. Testcontainers và Spring TestContext: ground truth không phải mock

### 8.1. Tập hạ tầng tối thiểu

Để kiểm tra tính nguyên tử và race trên PostgreSQL:

- Spring Boot Web, JDBC, Spring Security Resource Server.
- JUnit Jupiter và **spring-boot-starter-test**.
- **spring-security-test**.
- **org.testcontainers:postgresql** và **org.testcontainers:junit-jupiter**.
- PostgreSQL JDBC driver.
- Migration bằng Flyway/Liquibase hoặc SQL init được cấu hình rõ cho test.

Không cần Kafka/MinIO nếu scenario không có messaging/storage side effect. Đừng dựng quá nhiều containers chỉ để tăng vẻ “integration”; chọn thành phần thật theo câu hỏi muốn chứng minh.

### 8.2. Một bộ test JWT principal có kiểm soát

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtException;

@TestConfiguration(proxyBeanMethods = false)
class StubJwtDecoderForMvcTest {
    @Bean
    @Primary
    JwtDecoder jwtDecoder() {
        // MockMvc security-test jwt() tạo principal trực tiếp;
        // đây không phải bài test cryptographic JWT decoding.
        return token -> {
            throw new JwtException(
                "Token decoding not under test"
            );
        };
    }
}
~~~

Bean này cho phép cấu hình OAuth2 Resource Server khởi tạo trong test khi không có issuer URI thật. Để test signed JWT, cần **JwtDecoder thật** và gửi Authorization header qua security filter chain; không sử dụng bean stub.

### 8.3. Class integration test

~~~java
import java.util.UUID;
import java.util.Set;
import java.util.List;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
@Import(StubJwtDecoderForMvcTest.class)
class ReservationEvidenceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void jdbcProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", postgres::getUsername
        );
        registry.add(
            "spring.datasource.password", postgres::getPassword
        );
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper json;

    private String tenant;
    private String sku;
    private UUID requestId;

    @BeforeEach
    void fixture() {
        tenant = "tenant-it-" + UUID.randomUUID();
        sku = "sku-it-" + UUID.randomUUID();
        requestId = UUID.randomUUID();

        jdbc.update(
            """
            INSERT INTO inventory_stock(
                tenant_id, sku, available, version
            ) VALUES (?, ?, 5, 0)
            """,
            tenant, sku
        );
    }

    @AfterEach
    void cleanupOwnedFixture() {
        jdbc.update(
            "DELETE FROM reservations WHERE tenant_id = ?",
            tenant
        );
        jdbc.update(
            "DELETE FROM inventory_stock WHERE tenant_id = ?",
            tenant
        );
    }

    MvcResult reserve(UUID key, String targetSku, int qty)
            throws Exception {
        return mvc.perform(post("/v1/reservations")
            .with(jwt()
                .jwt(jwt -> jwt.claim("tenant_id", tenant))
                .authorities(
                    new SimpleGrantedAuthority(
                        "SCOPE_reservations.write"
                    )
                ))
            .header("Idempotency-Key", key.toString())
            .contentType(MediaType.APPLICATION_JSON)
            .content(json.writeValueAsBytes(
                new ReserveRequest(targetSku, qty)
            ))
        ).andReturn();
    }

    int available() {
        return jdbc.queryForObject(
            """
            SELECT available FROM inventory_stock
            WHERE tenant_id = ? AND sku = ?
            """,
            Integer.class, tenant, sku
        );
    }

    int rowsFor(UUID key) {
        return jdbc.queryForObject(
            """
            SELECT count(*) FROM reservations
            WHERE tenant_id = ? AND request_id = ?
            """,
            Integer.class, tenant, key
        );
    }

    JsonNode body(MvcResult r) throws Exception {
        return json.readTree(
            r.getResponse().getContentAsString()
        );
    }

    // Thêm tests ở các mục 9–13 vào class này.
}
~~~

**Chú ý:** Ví dụ trong bài là các mảnh code cùng một project, không phải file Java độc lập cho mỗi block. Khi thực hành, gộp imports và methods đúng class/package, thêm Spring Boot application main và migration. **Không chạy Gradle trong bước viết kiến thức này**; code giúp thiết kế test, còn validation build và content QA là quy trình riêng.

### 8.4. Vì sao tránh @Transactional ở test method?

Trong một full integration test, service có transaction riêng. Nếu đánh dấu test method **@Transactional**, test-managed transaction có thể khiến fixtures chưa commit hoặc test tự rollback trạng thái mà mình tưởng đã bền vững. Nếu test gọi HTTP qua **RANDOM_PORT**, request chạy thread khác còn không cùng transaction của test.

Trong ví dụ này:

1. Seed DB bằng JdbcTemplate ngoài test transaction → commit.
2. Gọi MockMvc qua Spring service + transaction thực.
3. Sau response, query lại DB bằng JdbcTemplate.
4. Cleanup thuộc riêng test sau khi không còn worker có thể mutate.

**Đọc DB từ cùng một transaction chưa commit không chứng minh durability.** Nếu kịch bản gồm Kafka/HTTP async hoặc external storage, test-managed rollback cũng không rollback chúng.

### 8.5. TestContext cache và PostgreSQLContainer lifecycle

Spring TestContext có thể cache ApplicationContext giữa các classes; Testcontainers **@Container static** được quản lý theo vòng đời class. Nếu context được reuse sau khi container class trước dừng, DataSource có thể vẫn trỏ tới JDBC URL cũ. Cần điều phối container/context lifecycle, dùng @DynamicPropertySource đúng cách và evict context khi thật cần.

Không dùng **@DirtiesContext** để thay việc dọn tenant data; nó không dọn rows, Kafka messages hay object store. Không hardcode host port và không dùng production database làm test target.

## 9. JUnit: kiểm tra kết quả và quan hệ response ↔ database

Các test methods ở mục này được đặt trong class **ReservationEvidenceIT**, trước dấu ngoặc đóng class trong ví dụ mục 8.

### 9.1. Thành công: kiểm tra các field có nghĩa và dữ liệu đã commit

~~~java
@Test
void createReservationReturnsReceiptMatchingCommittedRow()
        throws Exception {
    MvcResult response = reserve(requestId, sku, 2);

    assertEquals(201, response.getResponse().getStatus());
    assertTrue(MediaType.APPLICATION_JSON.isCompatibleWith(
        MediaType.parseMediaType(
            response.getResponse().getContentType()
        )
    ));

    JsonNode payload = body(response);
    assertEquals("RESERVED",
        payload.path("status").asText());
    assertEquals(sku, payload.path("sku").asText());
    assertEquals(2, payload.path("quantity").asInt());

    // Server sinh ID; validate type + liên hệ với DB.
    UUID returnedId = UUID.fromString(
        payload.path("reservationId").asText()
    );

    UUID persistedId = jdbc.queryForObject(
        """
        SELECT reservation_id FROM reservations
        WHERE tenant_id = ? AND request_id = ?
        """,
        UUID.class, tenant, requestId
    );

    assertEquals(persistedId, returnedId);
    assertEquals(1, rowsFor(requestId));
    assertEquals(3, available());

    int persistedQuantity = jdbc.queryForObject(
        """
        SELECT quantity FROM reservations
        WHERE tenant_id = ? AND request_id = ?
        """,
        Integer.class, tenant, requestId
    );
    assertEquals(2, persistedQuantity);
}
~~~

**Độ mạnh:** Nếu controller trả receipt UUID của một row khác, test FAIL. Nếu service chỉ trả success nhưng transaction không ghi DB, test FAIL. Nếu team đổi tên repository/save method hoặc tách service thành hai beans mà vẫn giữ hợp đồng, test không bị ảnh hưởng.

**Không cần assert** response JSON có đúng năm properties theo thứ tự cố định, trừ khi API contract **cấm** thêm properties. Nếu API cần strict response schema, dùng OpenAPI/JSON Schema contract validation đúng version thay vì dựa vào thứ tự serializer.

### 9.2. Kiểm tra timestamps theo ngữ nghĩa, không phải chuỗi cố định

~~~java
@Test
void createdAtIsParseableAndConsistentWithDatabase()
        throws Exception {
    MvcResult response = reserve(requestId, sku, 1);
    assertEquals(201, response.getResponse().getStatus());

    java.time.Instant returned =
        java.time.Instant.parse(
            body(response).path("createdAt").asText()
        );
    java.time.Instant persisted = jdbc.queryForObject(
        """
        SELECT created_at FROM reservations
        WHERE tenant_id = ? AND request_id = ?
        """,
        (rs, i) ->
            rs.getTimestamp("created_at").toInstant(),
        tenant, requestId
    );

    assertNotNull(persisted);
    assertTrue(
        java.time.Duration.between(
            returned, persisted
        ).abs().compareTo(
            java.time.Duration.ofMillis(1)
        ) <= 0,
        "Receipt timestamp must represent committed row time"
    );
}
~~~

Đoạn này chấp nhận khác biệt độ chính xác biểu diễn tối đa 1 ms theo contract minh họa, nhưng vẫn đối chiếu **cùng một sự kiện**. Nếu API bắt buộc precision microseconds hoặc UTC ISO-8601 chính xác, test phải tuân theo contract đó.

Đừng dùng:

~~~java
assertEquals(
    "2026-12-12T04:00:00Z",
    body.path("createdAt").asText()
);
~~~

trong một test dùng clock/database time thật, vì giá trị đó không được cố định. Khi business rule là "hết hạn đúng 30 phút", có thể **inject Clock cố định** để test tính toán — đây là dependency injection kiểm soát input, không phải coupling vô nghĩa.

### 9.3. Đếm rows đúng scope và dùng conservation

~~~java
@Test
void successfulRequestPreservesInventoryConservation()
        throws Exception {
    assertEquals(201,
        reserve(requestId, sku, 2)
            .getResponse().getStatus());

    long reserved = jdbc.queryForObject(
        """
        SELECT COALESCE(SUM(quantity), 0)
        FROM reservations
        WHERE tenant_id = ? AND sku = ?
        """,
        Long.class, tenant, sku
    );

    assertEquals(2L, reserved);
    assertEquals(3, available());
    assertEquals(5L, available() + reserved);
}
~~~

**Không** dùng COUNT(*) toàn database: các test chạy song song có tenant/SKU riêng, có thể còn fixture do suite khác sở hữu. Chỉ đọc dữ liệu thuộc test. Khi có restock/cancel, phương trình phải xét thêm dòng ledger tương ứng; test không được loại bỏ những nghiệp vụ đó khỏi kế toán bằng cách chọn công thức sai.

### 9.4. Kiểm tra semantic representation thay vì exact serializer layout

Hai JSON sau tương đương nếu contract chỉ quy định field names/values:

~~~json
{
  "status": "RESERVED",
  "sku": "SKU-42",
  "quantity": 2
}
~~~

~~~json
{"quantity":2,"sku":"SKU-42","status":"RESERVED"}
~~~

Một test so string sẽ FAIL vô ích nếu serializer đổi property order. Test parse JSON/JsonPath vẫn PASS. Nhưng nếu contract quy định **quantity là số**, đừng biến nó thành string rồi vẫn chấp nhận:

~~~java
JsonNode quantity = payload.path("quantity");
assertTrue(quantity.isIntegralNumber());
assertEquals(2, quantity.intValue());
~~~

Tương tự, với amount bằng tiền, dùng **BigDecimal/currency precision** hoặc minor units theo contract; không dùng so sánh double tuyệt đối cho các phép tính nhạy cảm với làm tròn.

## 10. JUnit: lỗi nghiệp vụ và rollback không phụ thuộc câu SQL cụ thể

### 10.1. Thiếu stock phải rollback reservation INSERT

~~~java
@Test
void insufficientStockRejectsWithoutPartialCommit()
        throws Exception {
    MvcResult response = reserve(requestId, sku, 9);

    assertEquals(409, response.getResponse().getStatus());
    assertEquals(
        "STOCK_NOT_AVAILABLE",
        body(response).path("code").asText()
    );
    assertEquals(5, available());
    assertEquals(0, rowsFor(requestId));
}
~~~

Điều đáng assert là **không có tác động business đã commit**. Nếu team đổi từ INSERT trước UPDATE sang UPDATE trước INSERT nhưng giữ nguyên atomicity, test vẫn đúng. Nếu @Transactional bị bỏ sót và tạo orphan row, test sẽ FAIL.

### 10.2. Validation lỗi phải không tạo side effect

~~~java
@Test
void invalidQuantityIsRejectedBeforeWritingAnything()
        throws Exception {
    MvcResult response = reserve(requestId, sku, 0);

    assertEquals(400, response.getResponse().getStatus());
    assertEquals(
        "INVALID_RESERVATION",
        body(response).path("code").asText()
    );
    assertEquals(5, available());
    assertEquals(0, rowsFor(requestId));
}
~~~

Với endpoint có downstream HTTP, Kafka hoặc S3, thêm assertion **không có side effect ở đó**, nhưng chỉ khi test có thiết bị quan sát thật hoặc mock boundary có ý nghĩa. Đếm internal validator method calls không thay cho việc xác minh không ghi payment.

### 10.3. Không kiểm tra nguyên error detail khi chỉ code là contract

~~~java
JsonNode problem = body(response);
assertEquals(409, problem.path("status").asInt());
assertEquals(
    "STOCK_NOT_AVAILABLE", problem.path("code").asText()
);
assertFalse(problem.path("detail").asText()
    .contains("jdbc:postgresql"));
~~~

Đây là ví dụ API có thể thay đổi thông điệp để dịch sang tiếng Việt/tiếng Anh mà client vẫn dựa trên **code**. **Detail** phải không tiết lộ thông tin hạ tầng, nhưng test không cần pin từng dấu câu. Nếu nghiệp vụ yêu cầu thông điệp cố định (hiếm gặp), hãy đánh dấu rõ đây là một contract được quản lý/version.

### 10.4. Không nhầm database outage với thiếu hàng

Nếu PostgreSQL connection pool hết hoặc network bị ngắt, SQL không trả kết quả có nghĩa về stock. API không nên catch mọi DataAccessException rồi trả **STOCK_NOT_AVAILABLE**.

Một suite fault-injection riêng có thể:

1. Cố ý làm DataSource không cấp được connection trong test context độc lập.
2. Gửi reserve request.
3. Assert public lỗi hạ tầng **5xx theo contract**, không phải 409 business.
4. Xác minh không có partial commit hoặc giải quyết outcome nếu mất ACK commit.
5. Phục hồi dependency rồi query theo requestId.

Không khẳng định test ở mục 10.1 chứng minh toàn bộ error classification — nó chỉ kiểm tra một business case với PostgreSQL đang hoạt động.

## 11. JUnit: idempotency và relation bền trước internal optimization

### 11.1. Replay đúng key giữ nguyên receipt và state

~~~java
@Test
void replayReturnsSameReservationWithoutSecondWrite()
        throws Exception {
    MvcResult first = reserve(requestId, sku, 2);
    assertEquals(201, first.getResponse().getStatus());

    UUID originalId = UUID.fromString(
        body(first).path("reservationId").asText()
    );
    assertEquals(3, available());

    MvcResult second = reserve(requestId, sku, 2);

    assertEquals(200, second.getResponse().getStatus());
    UUID replayId = UUID.fromString(
        body(second).path("reservationId").asText()
    );

    assertEquals(originalId, replayId);
    assertEquals(3, available());
    assertEquals(1, rowsFor(requestId));
}
~~~

Test không assert **stockRepository.save() được gọi chính xác một lần**. Nó kiểm tra kết quả có ý nghĩa: stock chỉ trừ một lần, có một row và ID bất biến qua replay. Dù code triển khai replay bằng cache hay đọc DB, contract phải giữ nguyên.

### 11.2. Cùng key với payload khác phải bị từ chối

~~~java
@Test
void sameKeyDifferentQuantityCannotOverwriteOriginal()
        throws Exception {
    MvcResult first = reserve(requestId, sku, 2);
    UUID id = UUID.fromString(
        body(first).path("reservationId").asText()
    );

    MvcResult conflict = reserve(requestId, sku, 3);

    assertEquals(409, conflict.getResponse().getStatus());
    assertEquals(
        "IDEMPOTENCY_CONFLICT",
        body(conflict).path("code").asText()
    );
    assertEquals(1, rowsFor(requestId));
    assertEquals(3, available());

    UUID persistedId = jdbc.queryForObject(
        """
        SELECT reservation_id FROM reservations
        WHERE tenant_id = ? AND request_id = ?
        """,
        UUID.class, tenant, requestId
    );
    assertEquals(id, persistedId);
}
~~~

Nếu idempotency key chỉ được so với quantity mà không xét SKU, requestId có thể bị replay với SKU khác. Trong hệ thực, so sánh **canonical fingerprint** của tất cả field ảnh hưởng operation, ví dụ tenant/owner/SKU/quantity/currency/destination khi liên quan. Test phải mở rộng khi contract mở rộng.

### 11.3. Khi nào verify zero external calls là đúng?

Giả sử service chỉ gọi **PaymentChargeClient** khi reservation đã được phép thanh toán. Với request bị từ chối vì quantity âm, requirement là **không charge bất cứ khoản tiền nào**. Một interaction assertion ở **outbound payment boundary** có ý nghĩa:

~~~java
assertEquals(
    0,
    fakePaymentProvider.chargesFor(operationId).size()
);
~~~

Nhưng **verify(paymentFacade).buildPayload()** không chứng minh có hay không có charge. Kiểm tra **thực tế hoặc mô phỏng có state ở đúng ranh giới side effect**, không bắt triển khai nội bộ giữ nguyên.

### 11.4. Tránh kiểm tra ID theo thứ tự counter giả định

~~~java
// Dễ vỡ: UUID, sequence hay database ID allocation
// không phải thứ tự commit nếu contract không nói vậy.
assertEquals("RES-000001", firstId);
assertEquals("RES-000002", secondId);
~~~

Thay:

~~~java
assertNotEquals(firstId, secondId);
assertEquals(firstId, persistedIdFor(firstRequestId));
assertEquals(secondId, persistedIdFor(secondRequestId));
~~~

Với PostgreSQL sequences, một transaction rollback có thể vẫn tiêu thụ sequence values; không yêu cầu IDs liên tục khi business contract chỉ yêu cầu duy nhất. Nếu ID thật sự là mã hóa đơn theo quy định liên tục, đó là **yêu cầu nghiệp vụ riêng** cần thuật toán/kiểm thử tương ứng.

## 12. Authorization, tenant isolation và negative assertions

### 12.1. Anonymous request không được đi vào service

~~~java
@Test
void anonymousRequestIsUnauthorizedAndDoesNotMutateDb()
        throws Exception {
    MvcResult response = mvc.perform(
        post("/v1/reservations")
            .header("Idempotency-Key", requestId.toString())
            .contentType(MediaType.APPLICATION_JSON)
            .content(json.writeValueAsBytes(
                new ReserveRequest(sku, 2)
            ))
    ).andReturn();

    assertEquals(401, response.getResponse().getStatus());
    assertEquals(5, available());
    assertEquals(0, rowsFor(requestId));
}
~~~

Không cần assert **SecurityFilterChain chạy chính xác bốn filters**. Số filters thay đổi khi Spring Security nâng version. Business/security contract là **401 không có side effect**, còn test framework-level filter ordering nằm ở suite cấu hình bảo mật riêng nếu có requirement.

### 12.2. Có JWT principal nhưng thiếu scope

~~~java
@Test
void authenticatedUserWithoutWriteScopeIsForbidden()
        throws Exception {
    MvcResult response = mvc.perform(
        post("/v1/reservations")
            .with(jwt()
                .jwt(jwt -> jwt.claim("tenant_id", tenant))
                .authorities(
                    new SimpleGrantedAuthority(
                        "SCOPE_reservations.read"
                    )
                ))
            .header("Idempotency-Key", requestId.toString())
            .contentType(MediaType.APPLICATION_JSON)
            .content(json.writeValueAsBytes(
                new ReserveRequest(sku, 1)
            ))
    ).andReturn();

    assertEquals(403, response.getResponse().getStatus());
    assertEquals(5, available());
    assertEquals(0, rowsFor(requestId));
}
~~~

Test dùng JWT principal giả **không chứng minh JWT signature/issuer/audience**. Bằng chứng thu được là method authorization và side effects khi request có/không có scope tương ứng. Muốn kiểm tra signed JWT, gửi Bearer token đã ký vào filter chain với decoder/keys thật của test profile.

### 12.3. Cô lập hai tenant cùng SKU

~~~java
@Test
void sameSkuAcrossTenantsUsesDistinctInventory()
        throws Exception {
    String otherTenant = "tenant-it-" + UUID.randomUUID();
    UUID otherRequestId = UUID.randomUUID();

    jdbc.update(
        """
        INSERT INTO inventory_stock(tenant_id, sku, available)
        VALUES (?, ?, 9)
        """,
        otherTenant, sku
    );

    try {
        MvcResult first = reserve(requestId, sku, 2);
        assertEquals(201, first.getResponse().getStatus());

        MvcResult second = mvc.perform(
            post("/v1/reservations")
                .with(jwt()
                    .jwt(jwt -> jwt.claim(
                        "tenant_id", otherTenant
                    ))
                    .authorities(
                        new SimpleGrantedAuthority(
                            "SCOPE_reservations.write"
                        )
                    ))
                .header(
                    "Idempotency-Key",
                    otherRequestId.toString()
                )
                .contentType(MediaType.APPLICATION_JSON)
                .content(json.writeValueAsBytes(
                    new ReserveRequest(sku, 4)
                ))
        ).andReturn();

        assertEquals(201, second.getResponse().getStatus());
        assertEquals(3, available());
        int otherAvailable = jdbc.queryForObject(
            """
            SELECT available FROM inventory_stock
            WHERE tenant_id = ? AND sku = ?
            """,
            Integer.class, otherTenant, sku
        );
        assertEquals(5, otherAvailable);
        assertEquals(1, rowsFor(requestId));
    } finally {
        jdbc.update(
            "DELETE FROM reservations WHERE tenant_id = ?",
            otherTenant
        );
        jdbc.update(
            "DELETE FROM inventory_stock WHERE tenant_id = ?",
            otherTenant
        );
    }
}
~~~

**Không** coi tổng stock A+B bằng 8 là đủ: bug có thể trừ nhầm tenant A trong khi cộng lại tenant B. Test assert **từng tenant và từng SKU** theo chính scope. Nếu system thực dùng row-level security của PostgreSQL, cần thêm suite xác minh chính sách RLS dưới các roles/connection settings tương ứng.

### 12.4. Error response không tiết lộ hạ tầng

Nên kiểm tra **những điều không được công khai** khi handler trả lỗi 5xx:

~~~java
String publicBody = response.getContentAsString();
assertFalse(publicBody.contains("jdbc:postgresql"));
assertFalse(publicBody.contains("Bearer "));
assertFalse(publicBody.contains("stackTrace"));
assertFalse(publicBody.contains("10.0."));
~~~

Những marker đơn giản chỉ là phép kiểm tra bổ sung, không thay cho redaction policy, review nội dung Problem Details, kiểm thử logging và bảo mật. **Không** assert stack trace phải có một số dòng nhất định vì production không nên trả nó.

### 12.5. Khi authentication error code chưa được contract hóa

Một ứng dụng có thể để Spring Security AuthenticationEntryPoint trả 401 với body rỗng, một ứng dụng khác trả Problem Details. Nếu chưa có contract về body, chỉ assert **401 + không side effect**. Đừng pin JSON format tưởng tượng mà security filter chain chưa triển khai.

Nếu client cần stable error code ngay cả ở 401/403, hãy cấu hình AuthenticationEntryPoint/AccessDeniedHandler thích hợp rồi thêm contract test cụ thể.

## 13. Assertion về request và response phải đủ cụ thể nhưng không cứng nhắc

### 13.1. Kiểm tra type thay vì ép mọi thứ thành string

~~~java
JsonNode responseBody = body(response);
assertTrue(responseBody.path("quantity").isIntegralNumber());
assertEquals(2, responseBody.path("quantity").intValue());

assertTrue(responseBody.path("status").isTextual());
assertEquals(
    "RESERVED", responseBody.path("status").textValue()
);

UUID id = UUID.fromString(
    responseBody.path("reservationId").asText()
);
assertNotNull(id);
~~~

**Không** chỉ assert JSON body không rỗng hoặc status nằm trong 2xx; như vậy không bắt sai kiểu, sai số lượng hoặc receipt trả nhầm.

### 13.2. Optional và nullable fields

Giả sử receipt thêm field **note** không bắt buộc:

- Nếu contract cho phép **thiếu field hoặc null**, test không nên bắt cả hai forms phải giống nhau.
- Nếu contract phân biệt **field absent** và **field null**, test phải kiểm tra đúng.
- Nếu field là bắt buộc, dùng **hasNonNull** hoặc JsonPath.exists theo semantics.

~~~java
assertTrue(responseBody.hasNonNull("reservationId"));
assertEquals("RESERVED",
    responseBody.path("status").asText());
~~~

Đừng bỏ qua toàn bộ response schema chỉ vì một optional field có thể đổi. Sử dụng OpenAPI/JSON Schema compatibility test để xác minh tập required properties, enum values và types ở cấp API.

### 13.3. BigDecimal và đơn vị tiền

Một quote có giá **1.50 USD**. Có thể dùng:

~~~java
new java.math.BigDecimal("1.50")
~~~

Nếu contract tính tiền bằng minor units, response phải có **150 cents** như integer. Đừng assert giá bằng so sánh **double == 1.5** sau nhiều phép toán có làm tròn; đừng gắn exact scale nếu contract chỉ định value numeric tương đương. **Monetary semantics** là contract đáng bảo vệ, format chi tiết chỉ đáng pin khi client phụ thuộc vào nó.

### 13.4. Đừng dùng containsString làm assertion chính

~~~java
assertTrue(responseText.contains("RESERVED"));
~~~

Có thể PASS ngay cả khi response là:

~~~json
{"status":"NOT_RESERVED","message":"Cannot return RESERVED"}
~~~

Parse field và assert exact **status=RESERVED**. Kiểm tra substring chỉ thích hợp khi thực sự kiểm tra một mẫu text theo contract.

### 13.5. Không khóa chặt headers/framework version không có yêu cầu

Thông thường không cần pin **Server**, **Date**, auto-generated correlation header hoặc exact casing của HTTP header names. Nhưng cần assert **Cache-Control: no-store** nếu error/receipt nhạy cảm theo security contract; **Location** nếu POST creation hứa resource URL; **Content-Disposition** nếu download phải là attachment; **Retry-After** nếu throttling contract yêu cầu.

Sự khác biệt nằm ở **nghĩa và hậu quả với client**, không nằm ở việc header xuất hiện trong response hôm nay.

### 13.6. Match ở đúng cấp độ strictness

| Cấp độ | Ví dụ | Khi nào hợp lý |
|---|---|---|
| Chỉ status | 201 | Smoke test, chưa đủ cho nghiệp vụ |
| Field bắt buộc | status=RESERVED | Public JSON contract |
| Field type + valid format | UUID/Instant/integer | API schema |
| Quan hệ hai dữ kiện | response.reservationId = DB.reservationId | Integration consistency |
| Tập invariant | available + sum(reserved) = initial | Business safety |
| Full schema + constraints | OpenAPI/JSON Schema | Versioned API compatibility |
| Byte-for-byte | File digest, cryptographic signature | Chỉ khi bytes thực là contract |

Trong nhiều API JSON, **parse + type + field + relationship** là mức hợp lý. Nhưng với ảnh, file zip, CSV đã được ký hash, hoặc tài liệu pháp lý, **bytes/order có thể chính là hợp đồng**; lúc đó byte-exact assertion không phải coupling vô ích.

### 13.7. Đừng mặc định ignore mọi field không biết

Nếu client dùng **strict schema validation**, thêm field không thuộc schema có thể là backward-incompatible. Nếu contract cho phép forward-compatible additional properties, một test so toàn JSON sẽ gây false failure. Hãy quyết định dựa trên schema/API version và consumer expectations.

Với response liên quan bảo mật, việc vô tình thêm field **passwordHash**, **tenantSecret** hoặc **internalObjectKey** là regression đáng bắt. Có thể dùng **allowlist các public fields nhạy cảm** hoặc kiểm tra serialization của DTO public theo chính sách, không chỉ assert ba field bắt buộc rồi bỏ qua mọi dữ liệu rò rỉ.

## 14. Mock vs integration: khi nào verify interaction là đúng?

### 14.1. Unit test có thể cần mock để cô lập thuật toán

Trong một unit test của **DiscountCalculator**, mock RateProvider trả một con số cố định có thể giúp kiểm tra cách tính giảm giá. Nhưng một unit test của service gọi:

~~~java
verify(repository).save(any());
~~~

chỉ cho biết invocation xảy ra, **không** chứng minh transaction thực sự commit, database constraint được áp dụng, hoặc concurrent updates không làm oversell.

Mock có giá trị để kiểm soát đầu vào/điểm lỗi, nhưng kết luận test phải tương ứng với mức bằng chứng:

| Thiết bị test | Chứng minh được | Chưa chứng minh |
|---|---|---|
| Mockito mock repository | Service chọn đường code/call theo giả định | SQL, transaction, constraints, DB isolation |
| @WebMvcTest + mocked service | Route, binding, validation, response mapping | Business DB write thật |
| @SpringBootTest + PostgreSQL Testcontainers | Spring wiring, SQL, transaction, persisted state | HTTP external dependency nếu còn mock |
| RestClient + MockWebServer TCP | HTTP request/response qua socket, parsing, errors | Gateway production, mọi network partition |
| Kafka Testcontainers + consumer thật | Broker publish/consume, dedup/projection | Production throughput/failover ngoài test |
| Full e2e có provider sandbox | Một phần contract provider thực | Mọi region/capacity/failure mode |

### 14.2. Các assertion Mockito thường bị lạm dụng

~~~java
verifyNoMoreInteractions(
    inventoryRepository,
    reservationRepository,
    mapper,
    clock,
    metrics
);
~~~

Test này có thể đỏ chỉ vì team thêm metrics, audit hoặc query phục vụ tối ưu. Nếu có requirement “không bao giờ gọi PaymentCharge khi validation fail”, chỉ verify **PaymentCharge boundary** trong unit test hoặc kiểm tra state fake payment server, chứ không cấm các tương tác không liên quan.

### 14.3. Với external effects, interaction có thể là business contract

Một số quan sát thực sự quan trọng:

- **Số charge** với cùng payment operation ID: không bị double charge.
- **Số email phát cho user** trong một workflow nếu hợp đồng quy định một email duy nhất.
- **Không gửi webhook** khi transaction chưa commit.
- **Không ghi S3 object** nếu request không có quyền.

Đây là external-effect assertions, đáng giữ. Nhưng cách triển khai có thể thêm retry attempt, nên đôi khi không nên assert **HTTP POST count == 1**; đúng hơn là assert **một unique charge** tại provider, với stable idempotency key.

### 14.4. Tránh verify private helper/ORM lifecycle như specification

Không nên bắt:

~~~java
verify(entityManager).flush();
verify(entityManager).clear();
verify(hibernateSession).evict(any());
~~~

trong một API integration test chỉ cần bảo đảm state đã commit. **flush không đồng nghĩa commit**: test có thể thấy SQL được gửi tới database nhưng transaction sau đó rollback. Bằng chứng durable state cần được đọc sau boundary commit, không phải chỉ từ Mockito invocation.

### 14.5. Có một ngoại lệ: performance/nonfunctional requirements

Nếu requirement là **một request không được tạo N+1 database queries**, kiểm tra số queries có thể hữu ích ở performance/instrumentation suite. Nhưng đừng pin exact SQL statements (cột alias, whitespace, join order) trong mọi functional test. Thay bằng budget/upper bound có cơ sở:

~~~text
For 20 invoices:
  SQL statements must remain bounded
  compared with 1 invoice.
No N+1 linear explosion.
~~~

Test phải kiểm soát môi trường, fetch plan và fixture; những phép đo này là **nonfunctional contract**, không phải assertion về business amount.

## 15. Kiểm tra HTTP dependency: endpoint contract thay vì HTTP client implementation

### 15.1. Ví dụ Shipping Quote Service read-only

Reservation API có thể cần gọi một dịch vụ báo phí trước khi ghi đơn. Muốn test adapter, dùng server trả HTTP qua socket thật như **OkHttp MockWebServer**, không chỉ mock RestClient trả một DTO được chọn.

Contract:

~~~http
GET /internal/quotes?sku=SKU-42&quantity=2
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{"shippingCents":490}
~~~

Khi refactor từ RestClient sang WebClient hoặc HTTP client khác, business semantics phải giữ nguyên: GET đúng SKU/quantity, parse quote hợp lệ, xử lý error/status theo policy. Không cần assert tên HTTP client class hoặc số phương thức builder được gọi.

### 15.2. Adapter ranh giới HTTP

~~~java
import org.springframework.web.client.RestClient;

record ShippingQuote(long shippingCents) {}

class ShippingQuoteClient {
    private final RestClient http;

    ShippingQuoteClient(RestClient http) {
        this.http = http;
    }

    long quote(String sku, int quantity) {
        ShippingQuote response = http.get()
            .uri(b -> b.path("/internal/quotes")
                .queryParam("sku", sku)
                .queryParam("quantity", quantity)
                .build())
            .retrieve()
            .body(ShippingQuote.class);

        if (response == null
                || response.shippingCents() < 0) {
            throw new IllegalStateException(
                "Invalid quote response"
            );
        }
        return response.shippingCents();
    }
}
~~~

Đây là adapter read-only để chứng minh contract; trong production cần timeout hữu hạn, exception translation, retry budget và auth service-to-service phù hợp. Không lấy IllegalStateException của adapter này làm public error contract. Spring RestClient là API từ Spring Framework 6.1+; project cần dùng version Spring Boot tương thích.

### 15.3. Integration test parse query theo tham số thay vì nguyên URL

~~~java
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

import static org.junit.jupiter.api.Assertions.*;

class ShippingQuoteHttpContractIT {

    @Test
    void sendsCorrectSemanticsWithoutPinningQueryOrder()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(
                new MockResponse()
                    .setResponseCode(200)
                    .addHeader(
                        "Content-Type", "application/json"
                    )
                    .setBody("{\"shippingCents\":490}")
            );

            ShippingQuoteClient client =
                new ShippingQuoteClient(
                    RestClient.builder()
                        .baseUrl(server.url("/").toString())
                        .build()
                );

            assertEquals(490L,
                client.quote("SKU-42", 2));

            RecordedRequest outbound =
                server.takeRequest(3, TimeUnit.SECONDS);
            assertNotNull(outbound);
            assertEquals("GET", outbound.getMethod());
            assertEquals(
                "/internal/quotes",
                outbound.getRequestUrl()
                    .encodedPath()
            );
            assertEquals(
                "SKU-42",
                outbound.getRequestUrl()
                    .queryParameter("sku")
            );
            assertEquals(
                "2",
                outbound.getRequestUrl()
                    .queryParameter("quantity")
            );
        } finally {
            server.shutdown();
        }
    }
}
~~~

**Không** check raw URL bằng string:

~~~java
assertEquals(
    "/internal/quotes?sku=SKU-42&quantity=2",
    recordedRequest.getPath()
);
~~~

vì query parameters có thể đổi thứ tự mà vẫn cùng HTTP contract. **Chỉ khi signature/canonical URL ordering thực sự là contract**, exact bytes/order mới đáng pin.

### 15.4. HTTP 429/503 và lỗi network có yêu cầu riêng

Nếu Quote Service trả **429** hoặc **503**, Inventory API nên phân loại là dependency throttling/unavailable theo chính sách của nó. Test kiểm tra:

- Downstream stub trả HTTP status thật.
- Public API trả **stable dependency error code** theo contract.
- Database reservation/stock không bị mutate nếu call ở trước transaction.
- Không phản chiếu nguyên downstream auth token, host/IP, HTML debug body.

Nếu đường TCP bị cắt trước response, client có thể thấy **transport error** thay vì HTTP 503. Đừng viết test phụ thuộc chính xác class exception thấp nhất của một HTTP client sẽ bị thay; ở service boundary dùng typed error classification và trạng thái business đã commit.

### 15.5. Đừng assert số attempts khi retry không phải contract

Một implementation có thể thực hiện:

~~~text
Quote GET attempt 1 → 503
Backoff theo policy
Quote GET attempt 2 → 200
API trả quote thành công
~~~

Nếu API contract cho phép retry an toàn, test không nên mặc định bắt Quote client có **chính xác một HTTP request**. Có thể kiểm tra:

- Mọi attempt cùng SKU/quantity/auth scope được phép.
- Tối đa N attempts hoặc tổng deadline trong resilience suite.
- Không có POST mutation ngoài dự kiến.
- Cuối cùng quote/receipt đúng và DB state đúng.

Nếu requirement cấm retry vì rate limiting hay side effects, lúc đó assertion **số attempts = 1** là một contract được lý giải, không phải coupling tùy tiện.

## 16. Kafka và outbox: kiểm tra điều đã cam kết, không kiểm tra lịch scheduler

### 16.1. Transaction source và thời điểm bất đồng bộ

Giả sử ReservationService còn ghi một **ReservationCreated** outbox event trong cùng PostgreSQL transaction. Một publisher đọc outbox và gửi Kafka; consumer cập nhật projection vào database riêng:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Reservation API
    participant D as Source PostgreSQL
    participant K as Kafka
    participant P as Projection consumer
    participant R as Read-model DB
    C->>A: Reserve request K
    A->>D: INSERT reservation + outbox event E
    D-->>A: COMMIT
    A-->>C: 201 receipt R
    D->>K: Event E, có thể retry
    K->>P: E, có thể redelivery
    P->>R: Inbox dedup + projection
    Note over C,R: Read model cuối cùng bắt kịp source
~~~

Ngay sau 201, **source DB** có thể đã commit nhưng **Kafka consumer** chưa xử lý event. Không assert projection phải có row trong cùng millisecond với HTTP response, trừ khi contract thực sự hứa read-your-writes tức thì ở tầng đó.

### 16.2. Schema outbox và durable intent

~~~sql
CREATE TABLE reservation_outbox (
    event_id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    request_id UUID NOT NULL,
    reservation_id UUID NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    payload JSONB NOT NULL,
    state VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    created_at TIMESTAMPTZ NOT NULL
        DEFAULT clock_timestamp(),
    CONSTRAINT uq_outbox_intent UNIQUE (
        tenant_id, request_id, event_type
    ),
    CONSTRAINT fk_outbox_reservation
        FOREIGN KEY (reservation_id)
        REFERENCES reservations(reservation_id)
);
~~~

Đây là một **extension kiến trúc**, không phải bảng đã được tạo trong test ở mục 8. Để thực hành, migration và service phải được mở rộng: insert outbox row **sau khi guarded stock update thành công nhưng trước transaction commit**; khi không đủ stock, transaction rollback cả reservation và outbox. Tính đúng đắn đáng assert là một durable intent cho mỗi operation thành công, không phải một lời gọi **kafkaTemplate.send()** cụ thể.

### 16.3. Assert source DB ngay sau commit

~~~sql
SELECT event_id, reservation_id, request_id, event_type, payload
FROM reservation_outbox
WHERE tenant_id = :tenant
  AND request_id = :requestId;
~~~

Assertions:

- Có đúng một **ReservationCreated** intent cho request thành công.
- **reservation_id** trong event trùng row đã commit và HTTP receipt.
- Payload business fields đúng SKU/quantity/tenant theo contract sự kiện.
- Không có outbox event cho business rejection.
- Replay cùng idempotency key không tạo **eventId** mới cho cùng business intent.

Không assert cứng timestamp của outbox, event_id literal hay thứ tự JSON object properties bên trong JSONB nếu không có yêu cầu.

### 16.4. Consumer projection dùng eventual assertion

Một đoạn minh họa cho suite riêng có **Kafka Testcontainers + consumer thật + read-model DB thật**:

~~~java
// Variables/repos thuộc MessagingIntegrationIT:
// committedReceipts, projectionRepository, inboxRepository.

Set<UUID> expectedIds = committedReceipts.stream()
    .map(ReservationReceipt::reservationId)
    .collect(java.util.stream.Collectors.toSet());

org.awaitility.Awaitility.await()
    .atMost(java.time.Duration.ofSeconds(20))
    .pollInterval(java.time.Duration.ofMillis(100))
    .untilAsserted(() -> {
        Set<UUID> actualIds =
            projectionRepository.reservationIdsForTenant(tenant);
        assertEquals(expectedIds, actualIds);
        assertEquals(
            expectedIds.size(),
            inboxRepository.distinctAppliedEventCountForTenant(
                tenant
            )
        );
    });
~~~

**Không** lấy đoạn trên làm test chạy được nếu project chưa có các repositories, schema consumer hay KafkaContainer. Nó chỉ minh họa **cách chọn assertion** khi các thành phần thật đã được dựng.

Một polling loop có deadline là tốt hơn **Thread.sleep(500)** rồi assert count, nhưng vẫn cần **tiến độ consumer/offset/checkpoint** khi muốn chứng minh đã xử lý xong mọi event thuộc cửa sổ kiểm thử. Một lần projection đạt expected IDs không chứng minh sẽ không có delayed duplicate; bổ sung test replay cùng eventId.

### 16.5. At-least-once có thể có nhiều records nhưng một side effect

~~~text
Publisher gửi eventId E
Kafka append E
Publisher mất ACK
Publisher retry cùng eventId E
Kafka có thể có hai records mang E
Consumer nhận hai lần
Inbox unique (consumerName, eventId)
Projection chỉ apply business effect một lần
~~~

Nếu contract của hệ là **at-least-once delivery + idempotent consumer**, test không nên assert Kafka topic luôn có **đúng một record**. Bất biến đúng là **một unique business effect** trong projection/ledger cho eventId E.

Một test có thể cố ý gửi duplicate E rồi chờ consumer checkpoint, assert:

~~~text
events physically delivered >= 2
inbox unique applied events == 1
projection business side effects == 1
~~~

Chọn **exact physical delivery count** chỉ khi đó là phần của transport contract đã cấu hình rõ (ví dụ transaction/producer semantics cụ thể). Không tuyên bố exactly-once toàn tuyến chỉ vì một test integration PASS.

### 16.6. Thứ tự event: chỉ assert nơi có ordering guarantee

Kafka chỉ cam kết thứ tự **trong một partition** theo record order, không có total order mặc định giữa các partitions. Nếu hai reservations khác customer/aggregate keys ở hai partitions, test không nên assert **consumer A hoàn thành trước consumer B**. Nếu business yêu cầu ordered state changes cho cùng một aggregate, partition key/sequence/version là một phần contract cần kiểm tra.

Test nên assert:

- Mỗi event có aggregate ID và version/sequence hợp lệ nếu contract quy định.
- Consumer áp dụng version theo rule; stale version không ghi đè new version.
- Projection cuối có state đúng cho aggregate.
- Duplicate event không tạo duplicate side effects.

## 17. Thời gian, UUID, ngẫu nhiên và các giá trị không xác định

### 17.1. Clock injectable khi rule phụ thuộc thời gian

Nếu nghiệp vụ định nghĩa reservation hết hạn sau 30 phút, một implementation có thể dùng:

~~~java
class ReservationExpiry {
    private final java.time.Clock clock;

    ReservationExpiry(java.time.Clock clock) {
        this.clock = clock;
    }

    java.time.Instant expiresAt() {
        return clock.instant()
            .plus(java.time.Duration.ofMinutes(30));
    }
}
~~~

Test:

~~~java
Clock frozen = Clock.fixed(
    Instant.parse("2026-01-01T12:00:00Z"),
    ZoneOffset.UTC
);
ReservationExpiry expiry = new ReservationExpiry(frozen);

assertEquals(
    Instant.parse("2026-01-01T12:30:00Z"),
    expiry.expiresAt()
);
~~~

Trong unit/domain test, **inject Clock** giúp rule deterministically testable. Trong integration test dùng **DB clock_timestamp()**, không giả rằng database clock bằng Java Clock đã freeze, trừ khi thiết kế DB đã đồng bộ vào cùng time source. Khi chỉ yêu cầu timestamp gần thời gian tạo, kiểm tra một **khoảng hợp lý** hoặc đối chiếu với persisted timestamp.

### 17.2. UUID là identity, không phải giá trị ngẫu nhiên cần đoán

Không kiểm tra:

~~~java
assertEquals("00000000-0000-0000-0000-000000000001",
    receipt.reservationId().toString());
~~~

khi production service dùng UUID.randomUUID(). Thay bằng:

~~~java
assertNotNull(receipt.reservationId());
assertEquals(
    receipt.reservationId(),
    persistedReservationId
);
~~~

Nếu yêu cầu **UUID v7/ULID sortability**, việc kiểm tra version/format/order đặc trưng có thể là hợp đồng hợp lệ; nhưng phải ghi trong specification. **UUID parseable** chưa đủ để chứng minh UUID v7.

### 17.3. Randomized tests phải có seed tái hiện

Một test sinh hàng trăm requests ngẫu nhiên có thể phát hiện corner case, nhưng khi fail cần biết **random seed** và input đã dùng. Nếu mỗi lần chạy lại sinh seed mới rồi bug biến mất, report không giúp debug.

~~~java
long seed = 123456789L;
java.util.Random random = new java.util.Random(seed);
int qty = 1 + random.nextInt(4);
~~~

Seed là **test input cần giữ**, không phải chi tiết implementation. Với property-based tests, framework cần report minimal counterexample và seed. Không lấy random seed từ clock mà không log nó.

### 17.4. Deadline hữu hạn và tránh phép đo quá chặt

Nếu business contract là **API phải trả trong 2 giây**, có thể kiểm tra deadline trong môi trường phù hợp. Nhưng functional integration test thường không nên assert “PostgreSQL transaction dưới 37 ms” trên shared CI. Container cold start, JIT, CPU contention, GC và disk I/O làm timing dao động.

Hãy tách:

- **Functional correctness:** value/status/DB invariant, với timeout đủ để phát hiện hang.
- **Performance/SLO suite:** P95/P99, throughput, concurrency và resource budget trên môi trường đo đại diện.

Không sửa test timeout từ 100 ms lên 20 giây để giấu deadlock; khi timeout xảy ra, thu diagnostics về threads/connection pool/DB waits, rồi sửa nguyên nhân.

## 18. Thứ tự: không assert điều hệ thống chưa hứa

### 18.1. List không có ORDER BY không có thứ tự đáng cam kết

SQL:

~~~sql
SELECT reservation_id, status
FROM reservations
WHERE tenant_id = :tenant;
~~~

Không có **ORDER BY**, database không cam kết thứ tự row. Thay index, execution plan, PostgreSQL version hoặc parallel query có thể đổi order. Một test assert **phần tử đầu tiên** phải là reservation vừa tạo đầu tiên là coupling sai nếu API không quy định sort.

Nếu contract chỉ quy định **tập kết quả**, dùng comparison không phụ thuộc thứ tự nhưng **vẫn kiểm tra đủ phần tử**.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

assertThat(returnedIds)
    .containsExactlyInAnyOrderElementsOf(expectedIds);
~~~

Phép so sánh này không bỏ qua việc thiếu hoặc có thừa phần tử. Nếu business cho phép duplicates, hãy dùng **multiset/frequency comparison**, không ép thành Set vì Set có thể che duplicate bug.

### 18.2. Nếu API hứa sort, thứ tự là contract

Ví dụ:

~~~http
GET /v1/reservations?sort=createdAt,desc
~~~

Nếu contract yêu cầu giảm dần theo createdAt, test **phải** assert điều đó. Tuy nhiên khi hai rows cùng timestamp, chỉ sort theo createdAt có tie không xác định. Thiết kế nên bổ sung tie-breaker ổn định, ví dụ:

~~~sql
ORDER BY created_at DESC, reservation_id DESC
~~~

Với cursor pagination, test cần kiểm tra **không bỏ sót/không lặp** khi duyệt các pages theo stable sort key và cursor semantics, chứ không chỉ snapshot mười row đầu trong một lần chạy.

### 18.3. Phân biệt list order, database commit order và Kafka order

Những thứ không nhất thiết tương đương:

~~~text
Order client gửi request
Order server nhận request
Order SQL transaction commit
Order Kafka record được append
Order consumer hoàn tất side effect
Order API list trả kết quả
~~~

Nếu business contract không yêu cầu FIFO, integration test không nên đoán task A luôn thắng race. Nếu bắt buộc phải xử lý theo priority/sequence, hãy viết protocol và assert **sequence/version được cam kết**, không dùng wall-clock logs của nhiều hosts như bằng chứng total ordering.

### 18.4. Asserting collection contents không được trở thành quá yếu

Sai:

~~~java
assertTrue(actualIds.contains(expectedId));
~~~

Nếu response thừa 100 IDs thuộc tenant khác, test vẫn PASS. Tốt hơn:

~~~java
assertEquals(
    Set.copyOf(expectedIds),
    Set.copyOf(actualIds)
);
assertEquals(expectedIds.size(), actualIds.size());
~~~

Cách này kiểm tra set và số lượng để phát hiện duplicate nếu IDs phải duy nhất. Nếu duplicates được phép, dùng một multiset đúng semantics, không mặc định ép set.

## 19. Đồng thời: kiểm tra kết quả từng task và bất biến, không pin scheduler

### 19.1. Scenario tám requests tranh ba đơn vị hàng

~~~text
Inventory initial available = 3
Eight distinct request IDs
Every request quantity = 1

Expected:
  3 COMMITTED
  5 BUSINESS_REJECTED
  0 unexpected errors/timeouts
  final available = 0
  reservation count = 3
  sum(reservation quantity) = 3
  successfulRequestIds == persistedRequestIds
~~~

Một test chỉ assert **available=0** có thể PASS khi có bốn requests báo thành công nhưng chỉ trừ stock ba lần. Một test chỉ đếm 3 HTTP 201 có thể PASS khi database viết nhầm rows. Cần **per-task outcomes + final DB invariant + cross-check**.

### 19.2. JUnit test trực tiếp qua Spring-managed service

Ví dụ bổ sung vào **ReservationEvidenceIT** bằng cách inject **ReservationService** và import **java.util.concurrent**, **java.util.ArrayList**:

~~~java
@Autowired ReservationService service;

record TaskOutcome(
    UUID requestId,
    String kind,
    UUID reservationId,
    Throwable failure
) {}

@Test
void concurrentReservationsPreserveContractAndInvariant()
        throws Exception {
    jdbc.update(
        """
        UPDATE inventory_stock
        SET available = 3
        WHERE tenant_id = ? AND sku = ?
        """,
        tenant, sku
    );

    List<UUID> ids = java.util.stream.IntStream
        .range(0, 8)
        .mapToObj(i -> UUID.randomUUID())
        .toList();

    ExecutorService pool = Executors.newFixedThreadPool(8);
    CountDownLatch ready = new CountDownLatch(8);
    CountDownLatch start = new CountDownLatch(1);
    List<Future<TaskOutcome>> futures = new ArrayList<>();
    List<TaskOutcome> observed = new ArrayList<>();

    try {
        for (UUID id : ids) {
            futures.add(pool.submit(() -> {
                ready.countDown();
                try {
                    if (!start.await(5, TimeUnit.SECONDS)) {
                        return new TaskOutcome(
                            id, "TIMEOUT", null,
                            new TimeoutException("Start barrier")
                        );
                    }
                    ReserveResult result = service.reserve(
                        tenant, id, new ReserveRequest(sku, 1)
                    );
                    return new TaskOutcome(
                        id, "COMMITTED",
                        result.receipt().reservationId(), null
                    );
                } catch (StockUnavailableException rejected) {
                    return new TaskOutcome(
                        id, "BUSINESS_REJECTED", null, rejected
                    );
                } catch (Exception unexpected) {
                    return new TaskOutcome(
                        id, "UNEXPECTED", null, unexpected
                    );
                }
            }));
        }

        assertTrue(ready.await(5, TimeUnit.SECONDS));
        start.countDown();

        long deadline = System.nanoTime()
            + TimeUnit.SECONDS.toNanos(15);
        for (int i = 0; i < futures.size(); i++) {
            Future<TaskOutcome> future = futures.get(i);
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0 && !future.isDone()) {
                future.cancel(true);
                observed.add(new TaskOutcome(
                    ids.get(i), "TIMEOUT", null, null
                ));
                continue;
            }
            try {
                observed.add(future.get(
                    Math.max(0, remaining),
                    TimeUnit.NANOSECONDS
                ));
            } catch (TimeoutException timeout) {
                future.cancel(true);
                observed.add(new TaskOutcome(
                    ids.get(i), "TIMEOUT", null, timeout
                ));
            } catch (ExecutionException | CancellationException e) {
                observed.add(new TaskOutcome(
                    ids.get(i), "UNEXPECTED", null, e
                ));
            }
        }
    } finally {
        start.countDown();
        pool.shutdownNow();
        assertTrue(
            pool.awaitTermination(5, TimeUnit.SECONDS),
            "Workers must stop before final DB readback"
        );
    }

    assertEquals(8, observed.size());
    assertEquals(3, observed.stream().filter(x ->
        x.kind().equals("COMMITTED")
    ).count(), observed.toString());
    assertEquals(5, observed.stream().filter(x ->
        x.kind().equals("BUSINESS_REJECTED")
    ).count(), observed.toString());
    assertFalse(observed.stream().anyMatch(x ->
        x.kind().equals("UNEXPECTED")
            || x.kind().equals("TIMEOUT")
    ), observed.toString());

    Set<UUID> successfulIds = observed.stream()
        .filter(x -> x.kind().equals("COMMITTED"))
        .map(TaskOutcome::requestId)
        .collect(java.util.stream.Collectors.toSet());

    Set<UUID> persistedIds = jdbc.query(
        """
        SELECT request_id FROM reservations
        WHERE tenant_id = ? AND sku = ?
        """,
        (rs, i) -> rs.getObject(
            "request_id", UUID.class
        ),
        tenant, sku
    ).stream().collect(java.util.stream.Collectors.toSet());

    assertEquals(successfulIds, persistedIds);
    assertEquals(3, persistedIds.size());
    assertEquals(0, available());
}
~~~

**Điểm quan trọng:** Test không assert **ba requestIds nào thắng**, vì scheduler và PostgreSQL lock order không được công bố là FIFO. Nhưng test assert chính xác ba commits và năm business rejections. Đổi từ JDBC sang JPA có thể làm transaction implementation khác, trong khi business invariants giữ nguyên.

### 19.3. Các giới hạn của concurrency test này

- Nó gọi service qua Spring bean, không test HTTP ingress/socket hoặc JWT.
- Không chứng minh mọi interleaving; latch chỉ đồng bộ thời điểm bắt đầu gần nhau.
- Không chứng minh fairness, starvation freedom hoặc throughput SLO.
- Khi Future timeout, **cancel(true) không bảo đảm DB transaction đã rollback ngay**; test phải fail nếu worker không kết thúc và cần reconciliation theo requestId nếu timeout xảy ra sau commit.
- Không có business restock/cancel trong khoảng test; nếu có thì phương trình stock phải mở rộng.
- Không được gắn @Transactional vào JUnit method rồi nghĩ transaction đó bao trùm tất cả worker threads.

### 19.4. Một câu hỏi đối chiếu mạnh hơn count

Trong một test sâu hơn, kiểm tra cho từng outcome COMMITTED:

~~~text
RequestId của task == request_id của một row
ReservationId trả về == reservation_id của row
Quantity trả về == quantity của row
Tenant và SKU cũng khớp
~~~

Và với BUSINESS_REJECTED, không có row của requestId đó. Điều này phát hiện việc **một task nhận nhầm receipt của task khác**, ngay cả khi tổng count và stock đúng.

### 19.5. Khi thứ tự thực thi là chính contract

Nếu business yêu cầu một queue FIFO duy nhất, lúc đó phải assert ordering bằng **sequence number, commit log hoặc FIFO queue events**; không khẳng định total order dựa vào thứ tự submit Future hay timestamp của các threads. Đặt barrier đúng vị trí; barrier đặt sau một row lock có thể khiến test tự deadlock.

## 20. ORM, JDBC, migration: kiểm tra transaction và dữ liệu thay vì SQL text

### 20.1. Đổi persistence implementation nhưng bảo vệ cùng behavior

Một team có thể thay:

~~~text
@Transactional service
  → Spring Data JPA Repository
  → Hibernate
  → JDBC driver
  → PostgreSQL
~~~

bằng:

~~~text
@Transactional service
  → JdbcTemplate / NamedParameterJdbcTemplate
  → JDBC driver
  → PostgreSQL
~~~

Test vẫn phải bắt:

- Reservation mới được commit và đọc lại được.
- Transaction rollback khi không đủ stock.
- Unique constraint/idempotency ngăn duplicate.
- Concurrent requests không gây oversell.
- Tenant isolation không bị mất.

Nó không cần bắt cùng tên Entity class, Hibernate dialect, statement count hay số lần repository.save().

### 20.2. Lưu ý: Hibernate flush khác commit

Một test:

~~~java
entityManager.persist(reservation);
entityManager.flush();
assertNotNull(reservation.getId());
~~~

không chứng minh **transaction commit thành công và dữ liệu durable**. Flush gửi SQL trước commit; transaction vẫn có thể rollback. Nếu dùng Spring Data **@DataJpaTest**, mặc định test thường chạy trong test-managed transaction và rollback sau method. Slice test này phù hợp cho mapping/repository behavior, không tự thay thế full integration test xác minh commit sau HTTP request.

Để chứng minh commit, cần một boundary thực khiến transaction kết thúc và đọc kết quả **bên ngoài** transaction đó. Đừng chỉ gọi Hibernate statistics rồi xem đó là bằng chứng business state.

### 20.3. Đọc database thật cũng có thể quá chặt nếu test query lộ schema

Một direct SQL query có thể hỏng khi migration đổi bảng **reservations** thành **reservation_records** dù business behavior giữ nguyên. Có hai hướng:

1. Coi **physical schema** là một contract nếu data warehouse/ETL/other services đọc trực tiếp bảng; lúc đó migration có yêu cầu compatibility rõ.
2. Nếu schema chỉ là internal implementation, đặt logic lấy **bằng chứng nghiệp vụ** qua một test evidence adapter/repository đọc authoritative state; khi schema đổi chỉ cần cập nhật một nơi.

Ví dụ:

~~~java
record ReservationEvidence(
    UUID reservationId,
    UUID requestId,
    String sku,
    int quantity
) {}

interface ReservationEvidenceReader {
    List<ReservationEvidence> committedFor(
        String tenant, String sku
    );
}
~~~

Một implementation của reader có thể dùng JdbcTemplate/SQL, nhưng các assertions vẫn viết theo **ReservationEvidence**. **Không mock reader để nó tự trả đúng expected**, vì như vậy integration test không còn bằng chứng từ database thật.

### 20.4. Nếu có N+1 thì đo contract hiệu năng riêng

Ví dụ list 50 reservations và trả cả SKU metadata. Nếu ORM lazy loading làm phát 51 SQL queries, test chức năng vẫn có thể đúng nhưng performance kém. Thêm suite đo query count/latency/query-plan với fixture đại diện và threshold **có căn cứ**. Không ràng buộc một test idempotency phải có đúng một flush và hai SELECT chỉ vì hôm nay Hibernate làm như vậy.

### 20.5. Migration verification phải có mục tiêu riêng

Một migration có thể:

- Thêm unique index ngăn duplicate request ID.
- Thêm CHECK available >= 0.
- Đổi column type/numeric precision.
- Tạo trigger hoặc constraint deferred.

Nếu requirement là DB từ chối duplicate/negative stock, test **tương tác thật** bằng PostgreSQL, ví dụ thực hiện hai inserts cùng unique key trong transactions phù hợp và assert constraint violation; đó là contract dữ liệu, không phải implementation coupling. Nhưng không assert nguyên tên SQL file migration trong mọi HTTP test.

### 20.6. Constraint exception có thể thay theo driver/framework

Nếu mục tiêu test là **public API phải trả 409 IDEMPOTENCY_CONFLICT**, đừng assert implementation phải ném **ConstraintViolationException** của Hibernate. Spring/JPA/JDBC có thể translate exception khác nhau. Chỉ assert exception class cụ thể trong một **database adapter test** nơi việc phân loại lỗi là chức năng đang kiểm tra.

## 21. Snapshot/golden tests: pin đúng cái đã hứa, không phê duyệt nhiễu

### 21.1. Khi full-response snapshot dễ vỡ

Một snapshot JSON chứa:

~~~json
{
  "reservationId": "cba7a135-58b9-48e7-a3d0-405a5c19a10c",
  "sku": "SKU-42",
  "quantity": 2,
  "status": "RESERVED",
  "createdAt": "2026-12-12T02:00:01Z",
  "debugRequestCounter": 41
}
~~~

Nếu những field **reservationId, createdAt, debugRequestCounter** thay đổi qua mỗi lần chạy, snapshot raw sẽ fail liên tục mà không bắt được bug mới. Một cách xử lý sai là chạy **update snapshots** tự động trên CI và chấp nhận mọi thay đổi.

### 21.2. Tách giá trị dynamic khỏi cấu trúc contract

Quy trình:

1. Parse response JSON.
2. Assert **reservationId** parse được UUID và khớp DB row.
3. Assert **createdAt** parse được Instant và phù hợp với persisted timestamp.
4. Assert **sku, quantity, status** chính xác.
5. Nếu vẫn muốn snapshot, chụp **schema/contract fields ổn định**, không chứa random literals hoặc debug fields.
6. Kiểm tra không lộ internal fields nhạy cảm.

Một snapshot được chuẩn hóa có thể có dạng:

~~~json
{
  "reservationId": "<valid UUID checked separately>",
  "sku": "SKU-42",
  "quantity": 2,
  "status": "RESERVED",
  "createdAt": "<valid timestamp checked separately>"
}
~~~

Nhưng **không được normalize cả các field cần bắt regression**: nếu normalize quantity thành ANY, test không còn phát hiện quantity trả sai. Normalize phải có danh sách field và lý do cụ thể.

### 21.3. Những trường hợp full snapshot là hợp lý

- Email template/layout theo contract được duyệt.
- File CSV export có cột, thứ tự và escaping quy định.
- Canonical JSON/bytes dùng cho digital signature/hashing.
- Public OpenAPI schema diff có quản lý version.
- UI accessibility tree hoặc rendered artifact nếu đó là output thật cần so với baseline theo policy.

Một snapshot có giá trị khi người review hiểu thay đổi có nghĩa gì, không chỉ “đổi baseline để test xanh”.

### 21.4. Contract tests không phải luôn lenient

**Consumer-driven contract** có thể quy định:

- Required fields và types.
- Enum values hợp lệ.
- Backward-compatible optional fields.
- Error codes/headers ổn định.
- Compatibility của endpoint/version.

Nếu contract không cho phép additionalProperties, strict schema là phù hợp. Nhưng strictness phải đến từ contract, **không phải từ cách ObjectMapper hiện tình cờ sắp thứ tự properties**.

### 21.5. Snapshot exact bytes và semantics phải tách riêng

Một file PDF hoặc ảnh có thể được tạo theo nhiều encoder/metadata formats mà nội dung vẫn tương đương, nhưng file digital signature cần **byte-for-byte**. Chọn đúng khái niệm tương đương:

- **Semantic JSON:** parse và so giá trị/required fields.
- **Image visual equality:** kiểm tra nội dung hoặc diff có dung sai hợp lý, không chấp nhận mismatch vô điều kiện.
- **CSV standardized export:** byte-level hoặc parsed columns/order tùy contract.
- **Cryptographically signed payload:** canonical bytes phải exact.

Không có nguyên tắc “assert càng ít thì càng ổn định”. Chỉ có nguyên tắc **assert đúng tầng nghĩa**.

## 22. Evidence matrix: mỗi yêu cầu phải có một quan sát đủ mạnh

### 22.1. Biến acceptance criteria thành test evidence

Trước khi viết assertion, tạo bảng:

| Yêu cầu nghiệp vụ | Quan sát phù hợp | Không nên lấy làm bằng chứng duy nhất |
|---|---|---|
| Đặt 2 đơn vị khi stock đủ | HTTP 201, receipt qty=2, DB stock giảm 2 | verify(repository).save() |
| Không bán quá stock | Guarded transaction và tổng committed qty không vượt stock | available >= 0 sau một request |
| Không duplicate khi replay | Cùng receipt; một row; stock trừ một lần | Số method calls nội bộ |
| Lỗi không đủ hàng phải rollback | HTTP 409 + code; không row; stock không đổi | Exception class tên StockException |
| Tenant A không đọc/ghi B | API authorization + SQL rows theo tenant, no cross-side-effect | Total rows toàn DB |
| Quote 429 không làm ghi reservation | Outbound HTTP status thật, public error, DB unchanged | Mockito ném 429 synthetic |
| Charge không bị nhân đôi | Provider operations theo idempotency key, amount | Một call vào PaymentDtoMapper |
| Outbox commit cùng business | Source DB receipt ↔ event intent có eventId | verify(kafkaTemplate).send() |
| Kafka projection đúng | Unique event IDs và projection theo checkpoint | Thread.sleep(500) rồi count |
| File upload đúng | S3 GET bytes/hash + DB metadata | Mock PutObject success |
| Pagination có thứ tự ổn định | Sort key + tie breaker + no duplicates across pages | Thứ tự rows do SELECT tình cờ trả |
| Không leak private fields | Public schema/allowlist + negative security assertions | Raw JSON chỉ chứa chữ RESERVED |

Một test có thể cần **nhiều assertion bổ sung nhau**. Không nhất thiết một assertion tương đương một requirement; giá trị nằm ở tính độc lập và khả năng bắt regression có liên quan.

### 22.2. Thang đánh giá độ mạnh

| Mức bằng chứng | Ví dụ | Vấn đề |
|---|---|---|
| **E0 — Không có assertion** | Gọi endpoint và kết thúc test | Không biết đúng/sai |
| **E1 — Chỉ status** | HTTP 201 | Có thể trả success giả |
| **E2 — Status + response semantics** | 201, sku, qty, ID hợp lệ | Chưa biết DB commit |
| **E3 — Response + authoritative state** | Receipt khớp DB, stock đúng | Mạnh với sync DB workflow |
| **E4 — Cross-boundary/invariants** | DB + external effect/outbox/consumer + idempotency | Mạnh hơn, cần kiểm soát async |
| **E5 — Fault/race/temporal evidence** | Commit response lost, duplicate events, controlled interleavings | Bao phủ failure windows đặc biệt |

Các mức này là **khung học tập**, không phải chuẩn chứng nhận chính thức. Một bài toán read-only có thể không cần E4; một payment workflow có thể không đủ an toàn chỉ với E3. Hãy chọn mức theo hậu quả của lỗi.

### 22.3. Assertion có giá trị khi có khả năng phân biệt một bug

Hỏi cho từng assertion: **Nếu code bị lỗi X, test có đỏ không?**

Ví dụ:

- Nếu code luôn trả **status=RESERVED** nhưng không ghi row → assert status không bắt, DB readback bắt.
- Nếu code ghi row cho tenant khác → total count có thể không bắt, per-tenant requestId matching bắt.
- Nếu code trừ stock hai lần → row count có thể đúng, conservation bắt.
- Nếu code trả 409 cho DB outage → HTTP 4xx-only test có thể PASS, fault-injection classification test bắt.
- Nếu consumer apply duplicate event hai lần → Kafka send count có thể không nói gì, projection/ledger unique-effect assertion bắt.

Nếu một assertion luôn PASS cả khi behavior quan trọng đã bị phá, nó **quá yếu** dù không bị coupling vào implementation.

### 22.4. Lập báo cáo khi assertion thất bại

Một thông báo hữu ích:

~~~text
Scenario: reserve-2-from-stock-5
tenant: tenant-it-<test-id>
requestId: <uuid>
expected: HTTP 201 + one reservation + stock available=3
observed: HTTP 201 + zero reservation rows + stock=5
evidence boundary: Spring MockMvc and PostgreSQLContainer
failure: receipt returned without committed business state
~~~

Khi test fail, giữ correlation IDs của fixture, HTTP response status/code và DB readback. Không cần in toàn bộ stack trace của framework khi lỗi chỉ là một invariant rõ, nhưng khi có unexpected exception phải giữ **root cause** trong logs nội bộ/JUnit report an toàn.

### 22.5. Dùng assertAll khi muốn nhìn nhiều vi phạm cùng lúc

~~~java
org.junit.jupiter.api.Assertions.assertAll(
    "Reservation business evidence",
    () -> assertEquals(201,
        response.getResponse().getStatus()),
    () -> assertEquals(3, available()),
    () -> assertEquals(1, rowsFor(requestId))
);
~~~

**assertAll** thu thập nhiều assertion failures trong cùng nhóm thay vì dừng ở cái đầu tiên, hữu ích cho diagnostics. Chỉ áp dụng khi mọi phép đo đang đọc một trạng thái **ổn định sau commit**, không phải DB còn workers mutate trong lúc group được thực hiện.

### 22.6. Tránh một assertion tự khẳng định chính dữ liệu nó đã dựng

Sai:

~~~java
ReservationReceipt fake =
    new ReservationReceipt(
        testId, sku, 2, "RESERVED", fixedInstant
    );
when(repository.find(any())).thenReturn(fake);
assertEquals(fake, service.fetch(...));
~~~

Đây là unit test chứng minh code fetch sử dụng mock như dự kiến, không chứng minh DB/API đúng. Nếu dùng trong **integration suite**, chính test đã tạo ra “bằng chứng” từ mock của mình, dẫn tới false confidence.

## 23. Fixture và dữ liệu test quyết định tính đáng tin của assertion

### 23.1. Test cần biết chính xác trạng thái đầu vào

~~~text
tenant = unique test tenant
sku = unique test SKU
stock available = 5
requestId = unique UUID
other reservations for tenant+sku = 0
background restock/cancel jobs = disabled or controlled
~~~

Khi đó conservation ban đầu 5 mới có nghĩa. Nếu dùng database share với job nhập hàng đang chạy, **available + reserved = 5** có thể sai dù code reserve đúng. Hãy kiểm soát tất cả writers hoặc mở rộng equation theo ledger.

### 23.2. Không dùng sleep để tạo “trạng thái đủ lâu”

Sai:

~~~java
Thread.sleep(100);
assertEquals(3, projectionRowCount());
~~~

Với async consumer, hãy:

- Đợi projection đến đúng **tập IDs** bằng polling với deadline.
- Dùng consumer checkpoint/offset progress khi cần bảo đảm đã qua mốc event.
- Kiểm tra **duplicate replay** ở một test riêng.
- Đừng coi absence trước checkpoint là bằng chứng không có side effect.

Nếu background writer có thể commit sau khi test hoàn thành, cleanup fixture sẽ race với nó. Chờ terminal state trước khi cleanup.

### 23.3. Không bọc mọi integration test bằng rollback mặc định

**@Transactional** trên JUnit method có thể tự rollback các writes của test. Điều đó hữu ích cho repository slice tests nhưng không chứng minh behavior của API **sau commit** nếu mọi thứ ở cùng test transaction. Với HTTP server RANDOM_PORT, worker thread hoặc Kafka consumer, test thread transaction không được truyền sang đó.

Chiến lược phù hợp:

- Seed fixture đã commit.
- Gọi operation qua boundary thật.
- Đọc lại authoritative state sau completion.
- Cleanup đúng rows/objects/events thuộc test, không TRUNCATE toàn schema.

### 23.4. Điều gì xảy ra khi test có hai class chạy parallel?

Nếu cả hai dùng tenant=TEST/SKU=SKU-1, assertions có thể thấy rows lẫn nhau. Nếu một @AfterEach dùng TRUNCATE, nó có thể xóa fixture của test khác. Dùng:

- UUID namespace theo test run.
- SQL queries theo tenant/SKU/requestId.
- Keys/prefix riêng nếu có Redis/Kafka/S3.
- Port động, containers với lifecycle rõ.
- Không reset shared MockWebServer scenario khi một test khác đang sử dụng.

### 23.5. MockWebServer/Testcontainers và context cache

Spring TestContext có thể giữ bean được tạo khi PostgreSQLContainer/MockWebServer còn hoạt động; nếu class tiếp theo reuse context sau khi server đã dừng, test báo connection refused. Đó là **lifecycle mismatch**, không phải application bug về business behavior. Đồng bộ container lifecycle với context cache, dùng dynamic properties và reset only test-owned state.

### 23.6. Dùng test data builder nhưng đừng ẩn quan trọng

Builder:

~~~java
ReserveRequest request =
    new ReserveRequest(sku, 2);
~~~

Rõ ràng hơn một builder nhiều defaults bí mật khiến test quên rằng quantity thực ra là 1. Nếu dùng factory, cần đặt tên biểu diễn behavior:

~~~java
ReserveRequest reserveTwoUnits(String sku) {
    return new ReserveRequest(sku, 2);
}
~~~

Test cần dễ đọc những dữ kiện quyết định assertion, không phụ thuộc vào mười defaults ở file helper khác.

### 23.7. Gắn metadata để reproduce khi có randomness

Khi kiểm thử concurrency/property-based:

~~~text
randomSeed
iterationNumber
initialStock
requestIds / requestedQuantities (test-safe)
PostgreSQL image/version
isolation level
executor size
timeouts/deadlines
observed outcomes
~~~

Nếu một lần test fail mà không lưu input/scheduling clues, việc rerun có thể không tái hiện. Không biến các metadata này thành literal exact values mà mọi lần chạy đều phải giống; chúng phục vụ diagnostics.

## 24. Mutation testing và negative controls: assertion không được quá yếu

### 24.1. Câu hỏi thực dụng: nếu cố tình phá logic, test có đỏ?

Để đánh giá chất lượng test, thử thay một behavior quan trọng bằng mutation có kiểm soát trong môi trường dev/QA:

| Mutation hoặc bug giả định | Test nào phải phát hiện? | Vì sao assert lỏng có thể không bắt? |
|---|---|---|
| Luôn trả HTTP 201 dù transaction không commit | Response ↔ DB row matching | Status-only vẫn PASS |
| Trừ stock 2 lần cho một reservation | Conservation + persisted quantity | Count(rows)=1 vẫn PASS |
| Bỏ điều kiện available >= qty | Stock CHECK + no oversell concurrency | Một request bình thường vẫn PASS |
| Đổi tenant_id trong UPDATE | Tenant isolation + per-tenant readback | Tổng stock toàn hệ có thể không đổi |
| Bỏ UNIQUE tenant/requestId | Replay + concurrent same-key test | Single-request happy path vẫn PASS |
| Không rollback reservation khi thiếu stock | Negative DB row assertion | HTTP 409 vẫn đúng |
| Trả reservationId của request trước | Response–DB identity relation | UUID-is-not-empty vẫn PASS |
| Đổi quantity từ 2 thành 1 trong response | Exact quantity semantic assertion | JSON-not-empty vẫn PASS |
| Bỏ await consumer checkpoint | Eventually projection assertion | Test có thể PASS tình cờ trên laptop |
| Apply duplicate Kafka event hai lần | Consumer inbox/projection dedup test | Kafka-send-success vẫn PASS |
| Phản chiếu SQL/JWT trong error body | Public schema/redaction tests | HTTP 500-only vẫn PASS |

Không nhất thiết chạy một công cụ mutation testing trên **mọi integration test**. Nhiều mutation tools hoạt động tốt hơn với unit tests và có chi phí cao khi phải startup containers liên tục. Nhưng **tư duy mutation** rất hữu ích để phát hiện test vô nghĩa: hãy nêu một bug cụ thể mà từng assertion được kỳ vọng bắt được.

### 24.2. Một false green do chỉ kiểm tra số row

~~~text
Initial stock = 5
One request qty=2

Bug:
  INSERT one reservation qty=2
  UPDATE stock available = 1 (đáng ra là 3)

Weak test:
  assertEquals(1, reservationCount) → PASS

Strong test:
  assertEquals(3, available) → FAIL
  assertEquals(5, available + reservedQty) → FAIL
~~~

Một bug được bắt bởi nhiều independent invariants làm bằng chứng thuyết phục hơn, nhất là khi test helper/mapper có thể cũng chứa lỗi.

### 24.3. Một false green do kiểm tra kết quả chính mình đã mock

~~~text
Test mocks repository.save() để trả Reservation R.
Service gọi save rồi trả R.
Test assert service result == R.
~~~

Nếu repository thật bị sai transaction/SQL, test này không biết. Đúng tên của nó phải là **unit test orchestration**, không phải integration test database correctness. Đối với bài học này, assert sau khi truy vấn database thật.

### 24.4. Một false red do kiểm tra chi tiết bị thay thế hợp lệ

~~~text
Before refactor:
  1 repository.find()
  2 repository.save()
  output correct

After refactor:
  1 guarded SQL UPDATE
  1 INSERT
  output correct

Mockito verify find/save → FAIL
HTTP contract + committed state → PASS
~~~

Nếu **cách triển khai cũ** là nguyên nhân race, một test cứng vào nó thậm chí ngăn việc sửa lỗi. Đây là false red — test báo regression trong khi user-visible/committed behavior được cải thiện.

### 24.5. Tách “bắt được bug” khỏi “test có thể chạy lại”

Một test có thể rất mạnh nhưng flaky vì:

- Race được tạo bằng Thread.sleep chứ không bằng barrier/hook.
- Assert timestamps tuyệt đối trên clock khác nhau.
- Row order không có ORDER BY.
- TestContext reuse container đã stop.
- Kafka consumer chưa đạt checkpoint.
- Dữ liệu fixture dùng chung trong parallel CI.

Cần sửa **điều kiện quan sát và synchronization**; không loại bỏ assertion business quan trọng để test xanh.

### 24.6. Khi nên giữ implementation-specific test

Không phải lúc nào cũng loại bỏ test ở tầng implementation. Ví dụ:

- Một adapter phải gọi S3 **AbortMultipartUpload** để dọn incomplete parts, không thể thay bằng DeleteObject.
- Một database migration phải tạo **unique index** để bảo vệ idempotency dưới nhiều processes.
- Một cache implementation phải set TTL theo security contract.
- Một retry decorator phải giới hạn **max attempts** và backoff budget.

Ở các suite đó, implementation mechanic chính là **đối tượng test trực tiếp**, có giá trị. Nhưng không nên kéo cùng những assertions ấy vào tất cả HTTP business tests, khiến một refactor hợp lệ phải sửa hàng trăm test không liên quan.

## 25. CI và code review: giữ test ổn định mà không làm yếu yêu cầu

### 25.1. Chọn suite phù hợp

| Suite | Thành phần thật | Assert chủ yếu | Tránh |
|---|---|---|---|
| Unit/domain | JUnit + immutable input/test doubles | Business rule pure function | Claim DB commit |
| @WebMvcTest | Spring MVC slice + mocked boundary | Routing/validation/headers/errors | Claim full transaction tested |
| @DataJpaTest | ORM/repository + DB theo config | Mapping/constraints/queries/flush | Claim external HTTP/Kafka tested |
| Full DB integration | Spring TestContext + PostgreSQLContainer | HTTP + SQL commit/rollback + invariants | Verify private method counts |
| Outbound HTTP integration | RestClient/WebClient + MockWebServer | Request semantics + response/status handling | Pin query parameter order |
| Messaging integration | PostgreSQL + Kafka + consumer | Intent IDs + eventual projection + dedup | Assert consumer completed after sleep |
| Storage integration | DB + S3-compatible Testcontainers | Metadata + exact bytes/hash + cleanup | Mock PutObject ACK only |
| Resilience/chaos | Fault proxy, circuit/bulkhead, real dependencies | Failure outcomes/deadlines/idempotency | Arbitrary timing expectations |
| Performance | Controlled load/metrics environment | Latency/throughput/capacity budgets | Mix performance SLA vào unit tests |

### 25.2. Một thay đổi hợp lệ có thể đòi cập nhật test, nhưng đúng chỗ

Khi đổi physical schema, một **evidence reader** có thể cần cập nhật SQL query. Khi đổi public JSON field, API contract test cần cập nhật nếu thay đổi được phê duyệt. Nhưng refactor internal service/repository không nên buộc sửa acceptance criteria hay test input/output ở mọi nơi.

Quy trình review:

1. Xác định **contract nào thay đổi** hay chỉ implementation.
2. Nếu implementation-only, test business nào đỏ? Có phải false coupling?
3. Nếu contract đổi, có migration/versioning và thông báo consumer?
4. Kiểm tra đủ cả positive/negative/idempotency/tenant paths.
5. Chạy integration test với dependency thật trong phạm vi được định nghĩa.
6. Đọc diagnostics của failures, không tự update snapshot/đổi expected cho qua.
7. Ghi rõ test không chứng minh những boundary chưa được dựng.

### 25.3. Gradle và JUnit task phải thực sự chạy integration tests

Ví dụ cấu trúc:

~~~text
src/test/java/
  ReservationDomainTest.java
  ReservationControllerWebSliceTest.java

src/integrationTest/java/
  ReservationEvidenceIT.java
  ShippingQuoteHttpContractIT.java
  ReservationMessagingEvidenceIT.java

src/main/resources/db/migration/
  V1__inventory_and_reservations.sql
~~~

Nếu build đã cấu hình task **integrationTest**:

~~~bash
./gradlew test integrationTest
~~~

Nhưng task này **không có sẵn trong mọi Gradle project**. Cần cấu hình JVM Test Suite/source set/task, hoặc chạy integration tests qua test task theo dự án. Không xem **suite không chạy** là PASS. Không chạy Gradle theo quy trình worker STEP 4 của tài liệu này; lệnh chỉ là ví dụ để học viên vận hành về sau.

### 25.4. Docker, Spring context caching và parallel CI

- Runner cần container runtime tương thích với Testcontainers.
- Dùng mapped ports động; không hardcode PostgreSQL 5432 trên host.
- Pin image version đã xác minh tồn tại và tương thích.
- Không dùng production database/Kafka/S3 bucket.
- Cân đối container lifecycle với Spring TestContext cache.
- Cô lập tenant/fixture/namespace theo test.
- Không cleanup object/row do test khác sở hữu.
- Giới hạn số forks/parallel methods khi mỗi test tự tạo nhiều concurrent tasks.

Các lỗi môi trường này có thể gây false red; nhưng không giải quyết bằng cách thêm **Thread.sleep** bừa bãi hoặc disable assertions quan trọng.

### 25.5. Dùng lỗi rõ nghĩa thay vì so toàn bộ logs

Một HTTP test fail nên nói:

~~~text
expected status=201, actual status=409
expected persisted reservation requestId K, found none
expected available stock=3, actual=5
~~~

Không cần snapshot nguyên vài nghìn dòng startup logs, thứ tự Hibernate initialization hay trace IDs ngẫu nhiên. Nhưng cần giữ stack trace của unexpected exceptions ở kênh diagnostics an toàn.

### 25.6. Release gate theo risk

Với thay đổi liên quan **reservation/stock/idempotency**, release gate tối thiểu:

- Business happy path.
- Out of stock/invalid input rollback.
- Idempotent replay và conflict.
- Tenant authorization/isolation.
- Concurrent race/guarded stock update.
- Transaction/migration trên PostgreSQL thật.
- Outbox/consumer/payment/storage nếu feature có side effects tương ứng.
- Contract versioning cho API clients nếu response/status đổi.

Không bắt một feature thuần validation phải dựng Kafka nếu nó không hề liên quan; cũng không bỏ Kafka tests khi change ảnh hưởng publish dedup.

## 26. Bài tập thực hành

### Bài tập A — Chọn assertion trước và sau refactor

Ứng dụng ban đầu dùng:

~~~java
Stock stock = stockRepository.findBySku(sku);
stock.decrease(quantity);
stockRepository.save(stock);
reservationRepository.save(reservation);
~~~

Sau refactor dùng một guarded SQL UPDATE và INSERT transaction.

Hãy:

1. Liệt kê những Mockito assertions sẽ hỏng vì refactor nhưng không phản ánh regression.
2. Viết HTTP 201 + receipt assertions.
3. Viết PostgreSQL readback cho stock và reservation.
4. Assert replay cùng requestId không trừ lần nữa.
5. Assert thiếu stock rollback row.
6. Nêu một bug có thể làm HTTP 201 đúng nhưng DB state sai.

**Tiêu chí đạt:** Test vẫn bắt oversell/duplicate dù không bắt tên repository method.

### Bài tập B — UUID và timestamp động

Một test cũ assert:

~~~java
assertEquals(
    "00000000-0000-0000-0000-000000000001",
    receipt.getReservationId()
);
assertEquals(
    "2026-01-01T00:00:00Z",
    receipt.getCreatedAt()
);
~~~

Hãy đổi thành:

- Parse và validate UUID.
- Cross-check UUID với row DB cho requestId.
- Parse timestamp theo schema API.
- So với persisted time trong tolerance được contract cho phép.
- Nếu business rule quy định expiry=createdAt+30 phút, dùng Clock injected hoặc dữ liệu cố định để assert relation.

Không thay bằng assertion **notNull** duy nhất rồi coi đã đủ.

### Bài tập C — JSON khác thứ tự, contract không đổi

Hai responses:

~~~json
{"sku":"S","quantity":2,"status":"RESERVED"}
~~~

~~~json
{"status":"RESERVED","quantity":2,"sku":"S"}
~~~

Nếu public contract không hứa property ordering:

1. Viết JsonPath/ObjectMapper assertions để hai responses đều PASS.
2. Thay quantity thành string "2"; test phải FAIL nếu schema yêu cầu number.
3. Thay status thành NOT_RESERVED; test phải FAIL.
4. Thêm field passwordHash; security schema/allowlist test phải phát hiện.

**Tiêu chí đạt:** Không so raw JSON string, cũng không chỉ kiểm tra body có chứa chữ RESERVED.

### Bài tập D — Transaction rollback và lỗi 409 giả

Given stock=1, request quantity=3:

~~~text
INSERT reservation trước
UPDATE inventory_stock WHERE available >= 3 → 0 rows
throw business exception
~~~

Hãy kiểm tra:

- HTTP 409 code STOCK_NOT_AVAILABLE.
- Database stock vẫn 1.
- Không có reservation row của requestId.
- Không có outbox event nếu workflow có outbox.
- Nếu DataSource connection timeout, không được trả business 409 giả.

Giải thích vì sao **verify(repository.save())** không chứng minh INSERT đã rollback.

### Bài tập E — Idempotency và payment side effects

Client gửi cùng paymentId hai lần vì lần đầu bị read timeout sau provider commit.

Hãy:

1. Phân biệt client outcome TIMEOUT với remote committed outcome.
2. Giữ nguyên idempotency key trên retry.
3. Kiểm tra remote provider fake có đúng **một unique charge**.
4. Kiểm tra số tiền, currency, owner đúng.
5. Nêu vì sao một HTTP POST attempt count có thể nhiều hơn một nhưng không được có double charge.
6. Chọn một interaction assertion có ý nghĩa và một assertion vào internal DTO mapper nên bỏ.

**Tiêu chí đạt:** Không tuyên bố timeout nghĩa là payment chưa được thực hiện.

### Bài tập F — Kafka: một event intent, nhiều deliveries

Một outbox publisher gửi E, Kafka nhận nhưng ACK mất, publisher retry E, consumer có thể nhận E hai lần.

Hãy:

- Assert source DB có một outbox intent gắn đúng reservationId.
- Assert eventId E không đổi qua retries.
- Kiểm tra consumer inbox dedup theo eventId.
- Assert projection chỉ có một business effect.
- Dùng progress/offset checkpoint trước final assertion.
- Giải thích tại sao assert Kafka record count luôn đúng một là quá chặt dưới at-least-once semantics.

### Bài tập G — Thứ tự collection và pagination

Một API trả list reservations không quy định order. Test cũ assert:

~~~java
assertEquals(List.of(idA, idB, idC), actualIds);
~~~

Hãy:

1. Đổi sang so tập/multiset đủ phần tử.
2. Tạo một extra ID của tenant khác; test phải FAIL.
3. Thêm contract sort by createdAt desc, reservationId desc.
4. Viết test strict ordering khi contract sort mới áp dụng.
5. Thiết kế cursor pagination không bỏ sót hoặc lặp IDs.

**Tiêu chí đạt:** Không ép thứ tự khi không có contract; không bỏ qua duplicates nếu chúng là bug.

### Bài tập H — Concurrency với tám tasks tranh ba đơn vị hàng

Given stock=3, tám distinct requestIds, quantity=1:

~~~gherkin
When all tasks pass start barrier
Then 3 tasks are committed
And 5 tasks are business rejected
And zero tasks are unexpected failures or timeouts
And available stock is 0
And persisted request IDs equal successful request IDs
~~~

Hãy:

- Dùng CountDownLatch và ExecutorService với pool đủ threads.
- Gọi Future.get và giữ exception causes.
- Dùng global deadline.
- Shutdown/awaitTermination trước readback.
- Không assert task A hoặc B chắc chắn thắng.
- Không dùng Thread.sleep làm bằng chứng tasks đã chạy.

Nếu kết quả là 3 successes, 5 SQLException và stock=0, phải **FAIL**, không được tính SQLException thành stock rejection.

### Bài tập I — Kiểm thử HTTP dependency mà không khóa chặt query order

Shipping Quote GET nhận sku và quantity. Trong refactor, RestClient thay WebClient, query param order đổi.

Hãy:

1. Dựng MockWebServer và trả JSON shippingCents.
2. Kiểm tra method GET, path, sku và quantity như tham số đã parse.
3. Không so exact raw URI nếu order chưa được quy định.
4. Kiểm tra lỗi HTTP 429/503 theo typed boundary semantics.
5. Kiểm tra SQL reservation không được ghi khi Quote chưa thành công.
6. Nêu khi nào exact canonical URL bytes là contract thực (ví dụ chữ ký).

### Bài tập J — Snapshot test hỏng mỗi lần chạy

Snapshot receipt có reservationId ngẫu nhiên, createdAt, traceId, SKU, quantity, status.

Hãy:

- Chọn field cần exact equality.
- Chọn field cần type/format/relationship assertion.
- Chọn field có thể normalize khi làm snapshot.
- Giải thích vì sao không normalize quantity và status thành ANY.
- Thêm test không lộ internalObjectKey/passwordHash.
- Đề xuất quy trình review khi snapshot baseline thay đổi.

### Bài tập K — Mutation test của chính test suite

Cố ý giả lập những lỗi sau:

~~~text
Mutation 1: bỏ UPDATE stock
Mutation 2: tạo hai reservations cho cùng requestId
Mutation 3: trả UUID của reservation khác
Mutation 4: không rollback INSERT khi stock thiếu
Mutation 5: consumer apply event trùng hai lần
Mutation 6: đưa credential vào error body
~~~

Với từng mutation, chọn một assertion phải làm test FAIL. Nếu mutation vẫn PASS, bổ sung assertion theo **observable effect hoặc invariant**, không chỉ thêm verify method call.

### Bài tập L — Review một test “xanh nhưng vô nghĩa”

~~~java
@Test
void weakTest() {
    when(repository.save(any()))
        .thenAnswer(inv -> inv.getArgument(0));
    service.reserve(...);
    verify(repository).save(any());
}
~~~

Hãy trả lời:

- Đây là unit test hay integration test?
- Điều gì về SQL commit, transaction isolation, unique constraint và HTTP response chưa được chứng minh?
- Có ít nhất ba lỗi nghiệp vụ nào vẫn khiến nó PASS?
- Đề xuất một phiên bản JUnit + Spring TestContext + PostgreSQL Testcontainers với response/DB cross-check.
- Giải thích khi nào giữ lại Mockito test là hợp lý.

**Tiêu chí đạt:** Không đơn thuần xóa verify để test luôn xanh; thay bằng bằng chứng đủ mạnh ở ranh giới phù hợp.

## 27. Checklist: assertion mạnh về nghiệp vụ, ít lệ thuộc implementation

### 27.1. Xác định contract trước khi chọn matcher

- [ ] Đã viết rõ behavior mà client/consumer dựa vào: HTTP status, error code, fields, resource identity, authorization, idempotency.
- [ ] Phân biệt **business contract** với **method call count, class name, SQL alias, stack trace, serialization order** không được cam kết.
- [ ] Với mỗi assertion, biết một regression cụ thể mà nó phải bắt.
- [ ] Không thay một assertion chi tiết bằng **notNull/2xx-only** nếu điều đó làm mất bằng chứng cần thiết.
- [ ] Đã biết loại test đang viết là unit, web slice, DB integration, HTTP dependency, messaging hay e2e.
- [ ] Chỉ assert exact bytes/order khi chúng thực sự là contract (signature/file/canonical encoding/sort).
- [ ] Nếu contract đã đổi có chủ đích, cập nhật version/schema/test đúng quy trình, không âm thầm đổi expected.

### 27.2. HTTP/API response evidence

- [ ] Assert chính xác status nếu client behavior phụ thuộc nó.
- [ ] Assert stable machine-readable error code thay vì exact detail/stack trace khi detail có thể thay đổi.
- [ ] JSON property order/whitespace không bị cố định nếu contract không yêu cầu.
- [ ] Required fields được kiểm tra đủ kiểu và giá trị semantic.
- [ ] UUID được parse và đối chiếu resource thực, không hardcode server-generated literal.
- [ ] Timestamp được parse và đối chiếu persisted event/Clock theo contract, không hardcode wall time.
- [ ] Optional/null fields được kiểm tra đúng semantics, không tùy tiện yêu cầu tất cả luôn hiện diện.
- [ ] Không chấp nhận extra fields chứa secrets hoặc internal metadata trái public schema.
- [ ] Header quan trọng như Cache-Control/Location/Retry-After được kiểm tra nếu contract yêu cầu.
- [ ] Không assert framework-generated Server/Date header hoặc reason phrase khi chúng không có ý nghĩa với client.

### 27.3. PostgreSQL/transaction evidence

- [ ] PostgreSQLContainer thật và migration/schema thật được dùng khi kết luận về SQL transaction/concurrency.
- [ ] Seed fixture được commit trước khi gọi service/HTTP workers.
- [ ] Không dùng rollback của test-managed transaction để giả lập production durability.
- [ ] Assert state sau boundary commit: stock, rows, quantity, tenant, resource IDs.
- [ ] Receipt reservationId khớp row với cùng tenant/requestId.
- [ ] Out-of-stock rollback không để lại row mồ côi.
- [ ] Idempotent replay chỉ tạo một business operation và giữ receipt cũ.
- [ ] Database constraints/unique key được kiểm tra khi chúng là invariants.
- [ ] Conservation equation có ghi rõ giả định và các loại nghiệp vụ có thể thay đổi stock.
- [ ] Queries chỉ đọc đúng tenant/testRunId/SKU, không COUNT(*) cả schema.
- [ ] Nếu schema internal đổi, cập nhật evidence reader mà không hạ thấp assertion.
- [ ] Không coi Hibernate flush/SQL log là bằng chứng transaction đã commit.

### 27.4. External HTTP, Kafka và object storage

- [ ] HTTP dependency test kiểm tra method, path, query values, body/headers semantic, không pin thứ tự query nếu không có yêu cầu.
- [ ] Test 429/503/timeout phân loại theo ranh giới HTTP/transport, không giả tất cả là business rejection.
- [ ] Không bắt exact outbound attempts khi retry được phép; kiểm tra budget/max attempts trong resilience suite tương ứng.
- [ ] Nếu cần chống double charge, đối chiếu unique charges ở provider boundary, không chỉ verify mapper.
- [ ] Outbox eventId và reservationId được cross-check với business commit.
- [ ] Consumer projection được kiểm tra sau checkpoint/polling deadline, không chỉ sleep.
- [ ] Kafka at-least-once duplicates không bị coi là violation nếu unique business effect vẫn đúng contract.
- [ ] Nếu order trên Kafka được assert, đã chỉ rõ partition/aggregate/sequence guarantee.
- [ ] File upload phải so bytes/hash object thật và metadata nếu yêu cầu là storage correctness.
- [ ] Unknown outcome sau network timeout được phân biệt với business failure, dùng idempotency/status lookup khi cần.

### 27.5. Nondeterminism, concurrency và fixtures

- [ ] Không assert row/list order nếu DB/API không có ORDER BY hoặc sort contract.
- [ ] Với tập kết quả, kiểm tra đầy đủ phần tử, không chỉ contains một item.
- [ ] Nếu duplicates là bug, không dùng Set che duplicate count.
- [ ] Random seed/iteration/inputs được ghi để reproduce.
- [ ] Có Clock injectable hoặc time-window assertions theo contract, không dựa vào thời điểm hiện tại tuyệt đối.
- [ ] Future results/errors/timeouts/cancellations được thu thập đủ và phân loại đúng.
- [ ] Executor/barrier có deadline, workers đã dừng trước final DB assertion/cleanup.
- [ ] Không coi Future.cancel(true) là DB rollback.
- [ ] Concurrent test assert per-task outcomes và final invariants, không pin worker nào thắng.
- [ ] Fixture namespace và teardown tách khỏi tests chạy parallel.
- [ ] Không dùng Thread.sleep tùy ý để thay synchronization/progress signal.

### 27.6. CI, diagnostics và review

- [ ] Integration tests thực sự được chạy bởi Gradle/Maven task; NOT RUN không bị báo PASS.
- [ ] Container lifecycle đồng bộ với Spring TestContext cache và dynamic endpoints.
- [ ] Không dùng production credentials, DB/bucket/topics hoặc dữ liệu nhạy cảm cho test.
- [ ] Assert failures giữ requestId/test-safe diagnostic và root cause phù hợp, không lộ JWT/PII.
- [ ] Không tự update snapshots mỗi khi đỏ; phân tích thay đổi contract hay nhiễu dynamic data.
- [ ] Có ít nhất một negative/fault path bắt được business/data regression quan trọng.
- [ ] Có ý tưởng mutation cụ thể mà mỗi assertion cần phát hiện.
- [ ] Performance/SQL-count assertions được đặt ở suite nonfunctional khi có yêu cầu rõ, không áp đặt mọi business test.
- [ ] Báo cáo phân biệt thành phần thật đã chạy và các boundary chưa kiểm tra.
- [ ] Refactor implementation-only không bắt sửa acceptance criteria, nhưng sửa sai behavior phải làm test đỏ.

**Ghi nhớ:** Assertion tốt không phải assertion có nhiều dòng code nhất, cũng không phải assertion lỏng đến mức luôn PASS. Nó là **bằng chứng đủ mạnh tại đúng ranh giới hợp đồng**. Với một integration test của API Spring Boot, hãy kiểm tra **HTTP status và dữ liệu công khai**, **PostgreSQL transaction đã commit/rollback**, **bất biến nghiệp vụ**, **quan hệ requestId–reservationId**, và **side effects ở HTTP/Kafka/storage thật khi thuộc phạm vi**. Tránh buộc test vào **số lần gọi helper, thứ tự JSON/SQL không được quy định, UUID/timestamp ngẫu nhiên, snapshot chứa nhiễu và lịch scheduler không được cam kết**. Khi đổi implementation mà hành vi vẫn đúng, test nên tiếp tục PASS; khi behavior quan trọng bị phá, test phải FAIL và cho biết **bằng chứng nào sai**. Đó là cách viết bộ kiểm thử tích hợp ổn định, chẩn đoán được và đáng tin trong CI.
