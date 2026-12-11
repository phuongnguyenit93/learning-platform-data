# Phối hợp thao tác ghi cục bộ với HTTP khi không có giao dịch nguyên tử

Một ứng dụng đặt hàng phải thực hiện hai việc: **lưu đơn vào cơ sở dữ liệu của mình** và **gửi yêu cầu thu tiền qua HTTP** đến nhà cung cấp thanh toán. Nếu database commit thành công nhưng HTTP timeout, ứng dụng nên làm gì? Nếu HTTP đã thu tiền mà database rollback, làm thế nào để không thu lại tiền khi khách hàng bấm “Thử lại”? Những câu hỏi này không thể giải quyết chỉ bằng cách bọc cả hai thao tác trong `@Transactional`.

Bài thuộc chương **Thiết kế tầng tích hợp** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`. Phạm vi module là xây dựng HTTP client tin cậy cho ứng dụng tích hợp dịch vụ: quản lý URI, header, phương thức, phản hồi, xác thực, timeout, retry, connection pool, observability và kiểm thử các tình huống mạng bất thường. Ở đây chúng ta ghép các kỹ thuật đó thành một quy trình nhất quán **giữa giao dịch ghi cục bộ và một hệ thống HTTP không thuộc cùng transaction manager**.

Mục tiêu là thiết kế một workflow có thể chịu được process crash, database rollback, mất phản hồi, request bị lặp, worker chạy đồng thời và provider trả lời muộn; đồng thời phân biệt rõ **đã gửi**, **chưa biết kết quả**, **đã được xác nhận thành công** và **thất bại cuối cùng**.

> **Nguyên tắc trung tâm:** Khi không có giao dịch nguyên tử xuyên database và HTTP, không thể bảo đảm “commit cả hai hoặc rollback cả hai” bằng một lệnh `@Transactional`. Ta phải thiết kế **trạng thái, thông điệp bền vững, idempotency, retry có kiểm soát và đối soát (reconciliation)**.

Tất cả tên miền `*.example`, bảng, số tiền và chính sách trong bài là ví dụ. Các tác vụ có tiền, tồn kho hay quyền truy cập thực tế cần hợp đồng idempotency và cơ chế tra cứu trạng thái do nhà cung cấp xác nhận.

## 1. Vì sao ghi database và gọi HTTP là một dual-write không nguyên tử?

Một giao dịch database cục bộ kiểm soát những thao tác sử dụng **cùng transaction manager và tài nguyên có tham gia giao dịch**. HTTP request đến hệ thống bên ngoài không tự gia nhập giao dịch đó. Ngay cả khi code chạy trong một phương thức được đánh dấu `@Transactional`, việc provider nhận request, trừ tồn kho hay thu tiền vẫn có thể tồn tại sau khi local database rollback.

Ví dụ dễ gặp:

```java
@Transactional
public void createAndPay(CreateOrderCommand command) {
    Order order = orderRepository.save(
            new Order(command.orderId(), "CREATED"));

    paymentRestClient.post()
            .uri("/v1/charges")
            .body(new ChargeRequest(order.id(), command.amountMinor()))
            .retrieve()
            .toBodilessEntity();

    order.markPaid();
}
```

Đoạn này **không phải giao dịch nguyên tử giữa hai hệ thống**:

- Nếu HTTP đã thu tiền nhưng một câu SQL sau đó lỗi, local transaction có thể rollback trong khi khoản thu đã phát sinh.
- Nếu database giữ lock trong lúc chờ HTTP, các request khác dễ nghẽn, deadlock hoặc tăng pool pressure.
- Nếu HTTP client timeout, provider **có thể đã xử lý thành công** nhưng response không tới client.
- Nếu framework retry lại toàn bộ phương thức, provider có thể nhận thêm một request thu tiền.
- `toBodilessEntity()` có thể coi một số response 2xx là HTTP success, nhưng chưa chứng minh **thanh toán đã hoàn tất** nếu provider trả `202 Accepted` hoặc xử lý bất đồng bộ.

**Local ACID transaction không mở rộng qua TCP theo ý muốn của người gọi.** HTTP không có nghĩa vụ rollback tác động nghiệp vụ vì Java ném exception.

### Hai hướng thao tác đều tồn tại khoảng trống

```mermaid
flowchart TD
  A["Nhận lệnh từ caller"] --> B{"Thứ tự hai thao tác?"}
  B --> C["DB COMMIT rồi HTTP"]
  B --> D["HTTP rồi DB COMMIT"]
  C --> E["Crash sau commit trước khi gửi"]
  C --> F["HTTP xử lý xong nhưng mất response"]
  D --> G["HTTP đã tạo hiệu ứng nhưng DB rollback"]
  D --> H["DB commit sau khi HTTP trả lỗi không rõ"]
  E --> I["Không thể suy ra kết quả cuối chỉ từ một transaction"]
  F --> I
  G --> I
  H --> I
```

Vấn đề không chỉ là **thao tác nào trước**, mà là luôn có một khoảng thời gian không được bảo vệ nguyên tử giữa hai tài nguyên.

## 2. Failure matrix: những điểm đứt gãy phải kiểm thử

Giả sử một lệnh `PayOrder(ORD-42, 129000 VND)` muốn tạo đơn cục bộ và gửi thu tiền qua provider.

| Mốc thời gian | Local database | Provider HTTP | Điều client biết chắc | Rủi ro nếu retry mù |
| --- | --- | --- | --- | --- |
| Trước khi bắt đầu | Chưa có đơn | Chưa có khoản thu | Có thể từ chối ngay | Thấp |
| DB insert thành công nhưng chưa commit | Có thay đổi *chưa durable* | Chưa gọi | Transaction có thể rollback | Đơn không tồn tại sau rollback |
| DB commit xong, chưa gửi HTTP | Có đơn bền vững | Chưa nhận | Có việc cần làm nhưng dễ bị quên nếu chỉ gọi trong memory | Mất yêu cầu thu tiền |
| Gửi HTTP nhưng chưa biết provider nhận | Có đơn | Chưa rõ | **UNKNOWN** | Có thể gửi trùng |
| Provider commit khoản thu, response thất lạc | Có đơn | **Đã thu** | Client vẫn **UNKNOWN** | Thu tiền hai lần nếu không idempotent |
| Provider trả 200 xác nhận hoàn tất | Có đơn | Đã thu | Có bằng chứng thành công theo hợp đồng | Nếu local update fail, trạng thái vẫn lệch |
| Local update PAID sau HTTP nhưng commit fail | Đơn còn PENDING | Đã thu | Có bằng chứng từ response, nhưng chưa lưu được | Worker sau có thể thu lại nếu thiếu dedupe |
| Provider trả lỗi xác nhận dứt khoát không thu | Có đơn | Không thu theo contract | Có thể terminal FAILED | Không được suy từ mọi 5xx |
| Process chết sau nhận success trước khi lưu | Đơn PENDING | Có thể đã thu | Worker mới không biết nếu thiếu tra cứu | Duplicate side effect |

**Timeout, TCP reset, EOF giữa response và 502/504 từ proxy không chứng minh provider chưa xử lý.** Hệ thống trung gian có thể gửi lỗi sau khi origin đã thực hiện side effect. Trạng thái cần mô hình hóa là `UNKNOWN / NEEDS_RECONCILIATION`, không phải `FAILED_FINAL` chỉ vì xuất hiện `IOException`.

### Sequence diagram của phản hồi bị mất

```mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant DB as Local DB
    participant P as Payment Provider
    App->>DB: COMMIT order + outbound intent
    App->>P: POST /charges, Idempotency-Key=pay-ORD-42
    P->>P: Commit charge CH-9001
    P--xApp: Response 200 bị mất trên mạng
    Note over App: HTTP timeout, không biết đã thu hay chưa
    App->>DB: Persist UNKNOWN / retry schedule
    App->>P: GET operation by key / lookup charge
    P-->>App: CH-9001 SUCCEEDED
    App->>DB: COMMIT payment SUCCEEDED
    Note over App,DB: Không gửi một khoản thu mới
```

Nếu provider **không có** idempotency key hoặc API lookup đáng tin, retry tự động sau outcome UNKNOWN là rất rủi ro. Cần xử lý thủ công hoặc thiết kế quy trình nghiệp vụ khác, chứ không tự gắn một số lần retry cao.

## 3. Định nghĩa bất biến nghiệp vụ trước khi chọn pattern

Trước khi viết code, trả lời các câu hỏi:

1. **Local source of truth** là gì? Trạng thái nào phản ánh đơn đã được tạo, đã yêu cầu thanh toán, đã thanh toán thực sự?
2. **Provider source of truth** là gì? Có API tra cứu giao dịch bằng business ID/idempotency key/provider ID không?
3. **Tác động bên ngoài có idempotent không?** HTTP `POST` nói chung không idempotent chỉ vì nó được gọi từ một worker.
4. **Có cho phép eventual consistency?** Đơn PENDING 30 giây có chấp nhận được không? SLA tối đa là bao lâu?
5. **Có cho phép trả trạng thái pending cho caller?** `202 Accepted` của API ứng dụng có nghĩa đã ghi ý định bền vững, **không** là đã hoàn tất thanh toán.
6. **Điểm nào phải fail closed?** Tiền, cấp quyền, dữ liệu tenant và quyết toán thường không cho phép suy diễn.
7. **Thế nào là hoàn tất?** Thành công HTTP, tạo provider object, capture tiền, settlement, fulfillment có thể là các trạng thái khác nhau.

Các bất biến có thể kiểm tra được:

| Bất biến | Diễn giải |
| --- | --- |
| Một logical payment có một operation ID ổn định | Người dùng retry cùng lệnh không tạo operation mới |
| Local order commit cùng outbound intent | Không tồn tại đơn cần thu tiền nhưng không có công việc gửi |
| Một outbound intent không bị mất khi tiến trình crash | Có outbox durable và worker quét lại |
| Không tạo hai khoản thu cho cùng business operation | Provider idempotency/dedup hoặc reconciliation tương đương |
| Không đánh dấu PAID chỉ vì transport trả 2xx | Cần kết quả nghiệp vụ do provider xác nhận |
| Không đánh dấu FAILED_FINAL chỉ vì timeout | Unknown được giữ riêng |
| Một customer/tenant không đọc hoặc ghi operation của tenant khác | Kiểm tra account scope ở mọi boundary |
| Side effects được audit | Lưu attempt IDs, provider reference, status và timestamps an toàn |
| Mọi trạng thái chờ đều có lối thoát | Retry, reconciliation, terminal failure hoặc manual review |

**“Exactly once” từ góc nhìn người dùng không có nghĩa mạng truyền đúng một HTTP request.** Trong thực tế, hệ thống có thể gửi lại một request nhiều lần, nhưng phải bảo đảm **một tác động nghiệp vụ có hiệu lực** bằng idempotency, unique constraints và đối soát.

## 4. Lựa chọn kiến trúc: từ đồng bộ đơn giản đến Outbox và Saga

| Cách làm | Đảm bảo thực tế | Khi nào dùng | Rủi ro |
| --- | --- | --- | --- |
| DB commit, rồi gọi HTTP trực tiếp | Không có lưu bền ý định nếu crash ngay sau commit | Thao tác best-effort không cần bảo đảm gửi | Lost operation |
| Gọi HTTP rồi mới DB commit | Provider có thể tạo hiệu ứng dù DB rollback | Hầu như không nên cho nghiệp vụ có side effect quan trọng | Orphan remote side effect |
| `@Transactional` bao cả DB + HTTP | Vẫn chỉ DB atomic, giữ lock lâu hơn | Không phải giải pháp dual-write | False sense of atomicity |
| Event in memory / `@Async` sau commit | Tiến trình chết là mất event nếu không durable | Notification best effort | At-most-once-ish delivery |
| **Transactional Outbox** | Local data + ý định gửi cùng một DB transaction | Cần reliable outbound delivery, cho phép eventual consistency | At-least-once send; cần idempotency |
| Outbox + durable queue/CDC | Tách producer khỏi dispatcher, giảm polling | Throughput lớn, nhiều consumers | Cấu hình CDC/order/dedup phức tạp |
| **Saga** với bước tiến/compensation | Điều phối nhiều side effects qua nhiều services | Workflow nhiều bước, mỗi bước có action ngược nghiệp vụ | Compensation không phải rollback |
| **Inbox/idempotent receiver** | Dedup inbound webhooks/events | Provider có callback và giao ít nhất một lần | Duplicate/out-of-order |
| **Reconciliation** | Thu hẹp vùng UNKNOWN từ provider state | Provider phản hồi trễ/lost response | API lookup, rate limit và retention |

**Khuyến nghị cho ví dụ đơn hàng:** Dùng local DB transaction để ghi **Order + Outbox**, dispatcher gửi HTTP **sau commit**, sử dụng provider idempotency key theo một logical payment, lưu provider result trong transaction riêng, và có reconciliation worker cho trạng thái UNKNOWN.

```mermaid
flowchart LR
  API["Order API"] --> TX["Local transaction: Orders + Outbox"]
  TX --> DB[("Local DB")]
  DB --> W["Outbox dispatcher"]
  W -->|"POST with stable key"| P["Payment HTTP API"]
  P -->|"Success / pending / unknown"| W
  W --> DB
  R["Reconciliation job"] -->|"Lookup same operation"| P
  R --> DB
  P -->|"Webhook at-least-once"| IN["Inbox / callback handler"]
  IN --> DB
```

Ở đây **local transaction chỉ bao gồm những bảng cùng DB**, không bao giờ bao gồm HTTP request. Một thiết kế dùng hai database khác nhau cho Order và Outbox cũng **không có bảo đảm local atomicity** nếu chúng không cùng transaction manager/tài nguyên giao dịch.


## 5. Mô hình dữ liệu bền vững: Order, Payment Operation và Outbox

Một thiết kế đáng tin nên tách **đơn hàng** khỏi **một yêu cầu thanh toán logic** và khỏi **việc truyền yêu cầu đó**. Nếu chỉ có cột `orders.payment_status`, ứng dụng khó phân biệt “chưa tạo yêu cầu”, “đã gửi nhưng mất response” và “provider đã chấp nhận nhưng chưa xử lý xong”.

### Một schema minh họa theo PostgreSQL

```sql
CREATE TABLE orders (
    order_id          UUID PRIMARY KEY,
    tenant_id         VARCHAR(64) NOT NULL,
    client_command_id VARCHAR(128) NOT NULL,
    amount_minor      BIGINT NOT NULL CHECK (amount_minor > 0),
    currency          CHAR(3) NOT NULL,
    status            VARCHAR(32) NOT NULL,
    row_version       BIGINT NOT NULL DEFAULT 0,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, client_command_id)
);

CREATE TABLE payment_operations (
    operation_id       UUID PRIMARY KEY,
    tenant_id          VARCHAR(64) NOT NULL,
    order_id           UUID NOT NULL REFERENCES orders(order_id),
    provider_account   VARCHAR(128) NOT NULL,
    idempotency_key    VARCHAR(200) NOT NULL,
    request_hash       VARCHAR(64) NOT NULL,
    state              VARCHAR(32) NOT NULL,
    provider_charge_id VARCHAR(128),
    row_version        BIGINT NOT NULL DEFAULT 0,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, order_id),
    UNIQUE (provider_account, idempotency_key)
);

CREATE TABLE outbound_jobs (
    job_id             UUID PRIMARY KEY,
    operation_id       UUID NOT NULL REFERENCES payment_operations(operation_id),
    destination        VARCHAR(64) NOT NULL,
    event_type         VARCHAR(64) NOT NULL,
    payload_json       JSONB NOT NULL,
    status             VARCHAR(24) NOT NULL,
    attempts           INT NOT NULL DEFAULT 0,
    next_attempt_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_owner        VARCHAR(128),
    lease_token        UUID,
    leased_until       TIMESTAMPTZ,
    last_error_code    VARCHAR(64),
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (operation_id, event_type)
);

CREATE INDEX outbound_jobs_due_idx
    ON outbound_jobs (status, next_attempt_at, created_at);
```

Đây là **minh họa schema**, chưa phải DDL production hoàn chỉnh: thêm foreign keys theo tenant/ownership để không tham chiếu chéo tenant; constraints hoặc transition triggers cho state, retention/partitioning, mã hóa dữ liệu nhạy cảm, chính sách migration/index theo quy mô và least-privilege DB grants.

### Tách ba lớp trạng thái

| Entity | Trạng thái ví dụ | Câu hỏi được trả lời |
| --- | --- | --- |
| Order | `PAYMENT_PENDING`, `PAID`, `PAYMENT_DECLINED`, `CANCEL_PENDING` | Đơn hàng có thể được fulfillment chưa? |
| Payment Operation | `INTENT_RECORDED`, `IN_FLIGHT`, `UNKNOWN`, `ACCEPTED_PENDING`, `SUCCEEDED`, `DECLINED_FINAL`, `MANUAL_REVIEW` | Hiệu ứng thanh toán nghiệp vụ đã được xác nhận chưa? |
| Outbound Job | `READY`, `LEASED`, `WAITING_RECONCILIATION`, `DONE`, `DEAD_LETTER` | Worker phải gửi, chờ tra cứu hay dừng làm việc? |

**Không gộp `job.status=DONE` với `payment.state=SUCCEEDED` một cách vô điều kiện.** Chẳng hạn provider trả `202 Accepted`, ta có thể ngừng gửi request tạo khoản thu vì đã có provider operation ID, nhưng thanh toán vẫn `ACCEPTED_PENDING` cho đến khi callback/lookup xác nhận terminal outcome.

### Stable operation ID và dữ liệu gốc bất biến

- `client_command_id` giúp endpoint của ứng dụng tự dedupe nếu caller retry.
- `operation_id` là identity của **một yêu cầu thanh toán logic** trong hệ thống.
- `idempotency_key` được sinh/giữ ổn định cho provider account và operation, **không** sinh lại trong từng attempt.
- `request_hash` là fingerprint của **canonical payment parameters** (amount, currency, order ID, merchant), để phát hiện caller retry cùng key nhưng payload khác.
- `provider_charge_id` chỉ được điền khi thật sự có provider reference hợp lệ.
- `row_version` hỗ trợ optimistic locking hoặc fencing; không giả định PostgreSQL row lock bao trùm một HTTP request kéo dài.
- `payload_json` nên là bản dữ liệu tối thiểu cần gửi, có schema version; không lưu Bearer token hoặc thông tin thẻ thanh toán trong plain JSON.

Một client command mới sau khi đơn đang PENDING **không được tự biến thành một lần charge mới** chỉ vì worker chưa có provider ID. Quy tắc một logical operation cần được xác định ở API ingress.

## 6. Transactional Outbox: ghi dữ liệu và ý định gửi trong một COMMIT

Outbox hoạt động vì cả `orders`, `payment_operations` và `outbound_jobs` được ghi **trong cùng local transaction**. Nếu SQL commit thì **cả ba cùng tồn tại**; nếu rollback thì **không có ý định gửi nào được công bố**.

```mermaid
sequenceDiagram
    participant Client as Caller
    participant API as Order Service
    participant DB as Local DB
    participant Worker as Outbox Worker
    participant Provider as Payment API
    Client->>API: POST /orders, client-command-id
    API->>DB: BEGIN
    API->>DB: INSERT order(PAYMENT_PENDING)
    API->>DB: INSERT operation(INTENT_RECORDED)
    API->>DB: INSERT outbound job(READY)
    DB-->>API: COMMIT
    API-->>Client: 202 Accepted + local operation ID
    Worker->>DB: Claim ready job + commit lease
    Worker->>Provider: POST charge (stable idempotency key)
    Provider-->>Worker: Accepted / success / unknown
    Worker->>DB: Commit operation state and job state
```

Chú ý **HTTP chỉ xuất hiện sau COMMIT**. Worker không được lấy job chưa commit; phương thức API không gọi HTTP trong local transaction.

### Spring Boot / Spring Data: ghi atomically

Giả định có các repository adapters với method `insert` và unique constraints ở DB:

```java
import java.util.UUID;

record CreateOrderCommand(
        UUID orderId,
        String tenantId,
        String clientCommandId,
        long amountMinor,
        String currency,
        String providerAccount) {}

record AcceptedOrder(UUID orderId, UUID paymentOperationId,
                     String state) {}

interface OrderWriteRepository {
    void insertOrder(CreateOrderCommand command, String status);
}

interface PaymentOperationWriteRepository {
    void insertOperation(UUID operationId, CreateOrderCommand command,
                         String idempotencyKey, String requestHash);
}

interface OutboxWriteRepository {
    void insertJob(UUID jobId, UUID operationId,
                   String eventType, String payloadJson);
}
```

Service:

```java
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
final class CreateOrderService {
    private final OrderWriteRepository orders;
    private final PaymentOperationWriteRepository operations;
    private final OutboxWriteRepository outbox;

    CreateOrderService(OrderWriteRepository orders,
                       PaymentOperationWriteRepository operations,
                       OutboxWriteRepository outbox) {
        this.orders = orders;
        this.operations = operations;
        this.outbox = outbox;
    }

    @Transactional
    public AcceptedOrder create(CreateOrderCommand cmd) {
        validateAuthorizedTenantAndAmount(cmd);

        UUID operationId = UUID.randomUUID();
        UUID jobId = UUID.randomUUID();

        // Cùng logical operation phải tái sử dụng key khi retry.
        // Ở đây key được lưu ngay trong local transaction.
        String stableKey = "pay-" + operationId;
        String requestHash = fingerprintStablePaymentFields(cmd);
        String payload = serializeMinimalPaymentPayload(cmd, operationId);

        orders.insertOrder(cmd, "PAYMENT_PENDING");
        operations.insertOperation(
                operationId, cmd, stableKey, requestHash);
        outbox.insertJob(jobId, operationId, "PAYMENT_REQUESTED", payload);

        // Không gọi Payment API tại đây.
        return new AcceptedOrder(
                cmd.orderId(), operationId, "PAYMENT_PENDING");
    }

    private void validateAuthorizedTenantAndAmount(
            CreateOrderCommand cmd) {
        // Production: validate tenant from authenticated context,
        // amount/currency limits, provider account mapping, etc.
        if (cmd.amountMinor() <= 0 || cmd.tenantId() == null) {
            throw new IllegalArgumentException("Invalid order");
        }
    }

    private String fingerprintStablePaymentFields(
            CreateOrderCommand cmd) {
        // Production: SHA-256 của canonical immutable fields.
        // Không hash toString() tùy tiện; giữ stable serialization.
        return CanonicalPaymentHash.compute(cmd);
    }

    private String serializeMinimalPaymentPayload(
            CreateOrderCommand cmd, UUID operationId) {
        return PaymentPayloadJson.encode(cmd, operationId);
    }
}
```

`CanonicalPaymentHash.compute` và `PaymentPayloadJson.encode` là **abstractions phải triển khai**, được nêu để tách ý tưởng transaction khỏi thư viện serialization. Đây không phải đoạn mã standalone compile nguyên xi. Tầng persistence cũng cần xử lý `UniqueConstraintViolation` khi hai request cùng `clientCommandId`: **đọc và trả lại operation gốc nếu fingerprint khớp**, hoặc trả conflict nếu lệnh khác payload. Không chỉ catch lỗi unique rồi tạo một operation mới.

### HTTP response của API của chúng ta nên nói gì?

Sau khi commit outbox thành công, caller có thể nhận:

```http
HTTP/1.1 202 Accepted
Location: /v1/payment-operations/5f13c0f7-7aad-4f0a-a45c-4f8f11f06612
Content-Type: application/json
Cache-Control: no-store
```

```json
{
  "orderId": "c754b1f5-2f65-405c-848e-52db82343cc4",
  "paymentOperationId": "5f13c0f7-7aad-4f0a-a45c-4f8f11f06612",
  "state": "PAYMENT_PENDING",
  "completed": false
}
```

`202 Accepted` của **API ứng dụng** chỉ nói lệnh đã được **chấp nhận để xử lý**, không nói provider đã charge. Nếu application contract yêu cầu response đồng bộ xác nhận thanh toán, cần lựa chọn khác về UX/timeout/reconciliation và không được gọi outbox-queued là `PAID`.

### Không dùng in-memory publish làm bảo đảm gửi

Các cách sau **không thay thế outbox**:

```java
@Transactional
void saveThenAsyncNotify(...) {
    repository.save(...);
    applicationEventPublisher.publishEvent(new PaymentRequested(...));
}
```

Hoặc:

```java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void afterCommit(PaymentRequested event) {
    paymentApi.send(event);
}
```

`AFTER_COMMIT` ngăn listener chạy khi rollback **trong một số trường hợp**, nhưng nếu process crash giữa DB commit và event HTTP send, **không có hàng đợi bền vững** trừ khi listener chỉ đánh thức một outbox worker có dữ liệu đã commit. Thread pool/queue trong memory và callback sau commit không tự tạo durability.

## 7. Dispatcher: claim jobs, lease, fencing và transaction boundary

Một outbox dispatcher phải giải quyết đồng thời:

- Nhiều workers cùng chạy không lấy cùng job **như một lần claim**.
- Một worker có thể crash/treo sau khi claim.
- Gửi HTTP có thể mất nhiều giây; **không giữ DB transaction/row lock xuyên HTTP**.
- Một worker hết lease vẫn có thể trả HTTP response muộn và cố ghi đè trạng thái mới.
- Mạng/worker có thể gửi cùng request nhiều lần: provider **phải** xử lý idempotent.

### Claim bằng PostgreSQL `FOR UPDATE SKIP LOCKED`

Một giao dịch **ngắn** có thể lấy các jobs đến hạn:

```sql
BEGIN;

WITH picked AS (
    SELECT job_id
    FROM outbound_jobs
    WHERE status = 'READY'
      AND next_attempt_at <= now()
    ORDER BY next_attempt_at, created_at
    LIMIT 20
    FOR UPDATE SKIP LOCKED
)
UPDATE outbound_jobs AS j
SET status = 'LEASED',
    lease_owner = :worker_id,
    lease_token = gen_random_uuid(),
    leased_until = now() + interval '30 seconds',
    attempts = j.attempts + 1,
    updated_at = now()
FROM picked
WHERE j.job_id = picked.job_id
RETURNING j.job_id, j.operation_id, j.lease_token,
          j.attempts, j.leased_until;

COMMIT;
```

Đây là **PostgreSQL-specific SQL** và minh họa ý tưởng. Các database khác cần locking/claim strategy khác. Hàm `gen_random_uuid()` tạo **lease token riêng cho từng row** trên PostgreSQL hỗ trợ hàm này; nếu phiên bản DB không có, ứng dụng phải sinh token riêng cho từng claim theo phương án tương đương. Token được trả về cho đúng worker và không được dùng lại qua lease mới.

### Lease recovery

Một job ở `LEASED` khi worker chết không được mắc kẹt mãi:

```sql
-- Reaper chạy định kỳ, theo policy downtime an toàn.
UPDATE outbound_jobs
SET status = 'READY',
    lease_owner = NULL,
    lease_token = NULL,
    leased_until = NULL,
    next_attempt_at = now(),
    updated_at = now()
WHERE status = 'LEASED'
  AND leased_until < now();
```

**Quan trọng:** Hết lease không chứng minh HTTP call trước chưa được xử lý. Nó chỉ cho phép **một attempt tiếp theo**, dùng **cùng idempotency key và cùng immutable payload**. Với khoản thu tiền, policy có thể chuyển job sang `WAITING_RECONCILIATION` trước khi retry, tùy API provider và thời gian idempotency retention.

### Fencing token chặn kết quả cũ ghi đè trạng thái

Sau HTTP, worker chỉ có quyền cập nhật job nếu lease token còn đúng:

```sql
UPDATE outbound_jobs
SET status = :new_status,
    lease_owner = NULL,
    lease_token = NULL,
    leased_until = NULL,
    next_attempt_at = :next_attempt_at,
    last_error_code = :safe_error_code,
    updated_at = now()
WHERE job_id = :job_id
  AND status = 'LEASED'
  AND lease_token = :claimed_lease_token;
```

Nếu `UPDATE count = 0`, worker đã mất quyền ghi (lease bị thay thế, job được terminalize hoặc reaper đã reset); không được tiếp tục cập nhật `payment_operations` dựa trên kết quả HTTP của mình một cách mù quáng.

**Cần local transaction khi ghi kết quả:** kiểm tra lease/fencing, cập nhật payment operation và outbound job **trong cùng DB transaction** để hai bảng không bất đồng. Một câu SQL UPDATE có fencing không tự bảo vệ câu UPDATE payment operation riêng biệt ở transaction khác.

### Không cần và không nên hứa gửi đúng một lần

`FOR UPDATE SKIP LOCKED` chống **trùng claim trong cùng thời điểm**, không chống double-send khi worker A mất lease nhưng HTTP của A vẫn chạy, còn worker B đã claim lại và gửi retry. Đây là hiện tượng thường gặp trong at-least-once delivery. **Idempotency của provider là thành phần quyết định để ngăn duplicate business effects**, còn fencing bảo vệ local state khỏi stale workers.

### Ordering theo aggregate key

Nếu một order có nhiều events `PAYMENT_REQUESTED`, `PAYMENT_CANCELLED`, `REFUND_REQUESTED`, việc pick outbox tùy ý có thể đảo thứ tự. Xác định ordering theo `operation_id`/`aggregate_id` và local version; chỉ dispatch event kế tiếp khi các bước trước đã có trạng thái cuối phù hợp, hoặc dùng partitioning/serialization theo key. `created_at` không phải khóa ordering tuyệt đối nếu nhiều workers/timestamps đồng thời. Với CDC/queue, partition key và sequence version phải được giữ.


## 8. HTTP idempotency: giữ một logical operation qua nhiều attempts

Với một request tạo khoản thu:

```http
POST /v1/charges HTTP/1.1
Host: pay.partner.example
Authorization: Bearer <redacted>
Content-Type: application/json
Accept: application/json
Idempotency-Key: "pay-1f70a0c7-9a5e-4b6c-9019-9b10489a2f27"

{
  "merchantOrderId": "ORD-42",
  "amountMinor": 129000,
  "currency": "VND"
}
```

**Cú pháp Idempotency-Key là một phần hợp đồng HTTP API đang dùng.** Một số providers chấp nhận raw string không dấu nháy, một số theo mô hình Structured Fields string; ví dụ ở đây giả định provider chấp nhận chuỗi quoted như trên. Không tự chọn cú pháp hoặc phạm vi khóa khi chưa đọc tài liệu provider. Nếu provider không hỗ trợ header này, không tự suy rằng gửi một custom header là đủ để dedupe.

### Bốn yêu cầu để retry thực sự an toàn

1. **Stable key:** cùng logical payment dùng **đúng cùng idempotency key** qua retries, process restart và nhiều workers.
2. **Stable payload:** amount, currency, merchant ID, order ID và mọi field ảnh hưởng hiệu ứng phải không đổi; lưu fingerprint để phát hiện payload drift.
3. **Server-side dedup:** provider phải bảo đảm cạnh tranh đồng thời cùng key không tạo hai charges, và có quy tắc cho request đang in-flight.
4. **Retention/lookup:** biết khóa được lưu trong bao lâu, cách provider trả lại kết quả cũ và cách tra cứu khi response mất hoặc khóa hết hiệu lực.

Một idempotency key không phải phép màu. Nếu server quên key sau 24 giờ, retry cùng key vào ngày thứ ba **có thể là request mới**. Với các trạng thái còn UNKNOWN đến hạn retention, chuyển sang reconciliation hoặc manual review; **không** tiếp tục retry tạo hiệu ứng vô thời hạn.

### So sánh các ID thường thấy

| ID | Phạm vi | Dùng để |
| --- | --- | --- |
| `clientCommandId` | Caller ↔ API ứng dụng | Dedup request tạo đơn/cấp lệnh |
| `orderId` | Nghiệp vụ đơn hàng | Tham chiếu đối tượng domain |
| `paymentOperationId` | Local logical effect | Correlate outbox, retries, status |
| `Idempotency-Key` | Provider account + endpoint theo contract | Yêu cầu provider dedup tác động |
| `attemptId` | Một HTTP attempt | Trace/debug, **không** dùng làm idempotency key |
| `providerChargeId` | Provider | Reconciliation/refund/callback |
| `traceId` | Distributed tracing | Quan sát, không chứng minh hiệu ứng duy nhất |

Tuyệt đối không dùng `UUID.randomUUID()` trong HTTP interceptor để sinh idempotency key mới cho mỗi retry. Nếu worker mất response rồi thử lại với key mới, provider có thể tạo thêm khoản thu dù tất cả requests đều có một header tên `Idempotency-Key`.

### Mâu thuẫn fingerprint cùng key

Nếu caller retry cùng `clientCommandId` nhưng amount khác, trả một lỗi conflict có mã rõ ràng, không tự áp amount mới lên operation cũ. Phía provider, cùng key với payload khác có thể bị từ chối, hoặc behavior tùy contract.

```text
Logical key: pay-ORD-42
Attempt 1 payload: 129000 VND
Attempt 2 payload: 129000 VND       -> same operation; retry candidate
Attempt 3 payload: 159000 VND       -> conflict; NEVER treat as same effect
```

Fingerprint nên tính trên **canonical immutable business fields** (không phụ thuộc thứ tự trường JSON, whitespace hay clock hiện tại). Nếu provider dùng request bytes để so sánh, phải tuân thủ đúng contract của họ; một field `requestTimestamp=now()` được tạo mới ở mỗi attempt có thể làm payload “khác” dù số tiền giống nhau.

### HTTP method idempotency khác business dedup

Theo RFC 9110, `GET`, `PUT` và `DELETE` có semantics idempotent; `POST` không idempotent mặc định. Tuy nhiên, một endpoint POST có server-side idempotency policy cụ thể có thể tạo một logical effect duy nhất. Ngược lại, ngay cả với PUT idempotent, client vẫn cần xử lý outcome UNKNOWN, preconditions/ETag và provider-side side effects/contract.

Một số provider yêu cầu **unique idempotency key per endpoint**, hoặc không bảo đảm dedup giữa API versions, merchant accounts hay regions. Ghi rõ scope trong integration configuration; không assume dùng key một lần sẽ bảo vệ mọi nơi.

## 9. HTTP adapter: phân biệt xác nhận thành công với timeout và accepted-pending

HTTP client adapter nên nhận **immutable operation snapshot** từ outbox thay vì đọc order hiện tại rồi tự ghép payload khác. Nó không được tự retry bên trong ngoài policy được kiểm soát ở tầng worker; nếu adapter, gateway và load balancer đều retry, tổng attempts có thể tăng theo cấp số nhân.

### Một kiểu kết quả rõ nghĩa

```java
enum ProviderOutcomeKind {
    SUCCEEDED,           // Provider khẳng định effect hoàn tất.
    DECLINED_FINAL,      // Provider khẳng định không tạo effect theo contract.
    ACCEPTED_PENDING,    // Provider nhận việc; kết quả cuối chưa biết.
    UNKNOWN              // Không thể xác định effect đã xảy ra hay chưa.
}

record ProviderOutcome(
        ProviderOutcomeKind kind,
        String providerReference,
        String safeErrorCode,
        boolean retryable) {

    static ProviderOutcome success(String chargeId) {
        return new ProviderOutcome(
                ProviderOutcomeKind.SUCCEEDED, chargeId, null, false);
    }
    static ProviderOutcome unknown(String safeCode,
                                   boolean retryable) {
        return new ProviderOutcome(
                ProviderOutcomeKind.UNKNOWN, null, safeCode, retryable);
    }
}
```

**Không gộp `UNKNOWN` vào `DECLINED_FINAL`**. Một `UNKNOWN` có thể xảy ra khi TCP connection bị reset **sau** provider commit. `retryable=true` ở đây nghĩa “hệ thống có thể thử bước tiếp theo theo policy”, **không mặc định bước tiếp theo phải là POST lần nữa**: có thể là lookup/reconcile trước. Trường `providerReference` được diễn giải **theo `kind`**: với `SUCCEEDED` là charge ID, còn với `ACCEPTED_PENDING` có thể là asynchronous operation ID. Khi persist, phải lưu đúng field mang nghĩa tương ứng, không gắn operation ID vào cột `provider_charge_id` rồi coi là một khoản thu đã hoàn tất.

### Spring RestClient: kiểm tra status + response body theo contract

Ví dụ giả định provider API:
- `201 Created` với JSON `{"state":"SUCCEEDED","chargeId":"CH-9001"}` là khoản thu hoàn tất.
- `202 Accepted` với `{"state":"PENDING","operationId":"..."}` là bất đồng bộ.
- `422` với typed code `CARD_DECLINED` là **đã từ chối cuối** và không thu tiền theo provider contract.
- Timeout/connection reset hoặc `502/503/504` dẫn đến UNKNOWN cho đến khi tra cứu.
- `409` có thể là request cùng key đang xử lý hoặc payload conflict; cần dựa trên error code của provider, không tự phân loại chung.

```java
import java.io.IOException;
import java.util.UUID;
import org.springframework.http.MediaType;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;

record ChargeWireRequest(
        String merchantOrderId, long amountMinor, String currency) {}

record ChargeWireResponse(
        String state, String chargeId, String operationId) {}

record ChargeIntent(
        UUID operationId,
        String idempotencyKey,
        String merchantOrderId,
        long amountMinor,
        String currency) {}

final class PaymentHttpAdapter {
    private final RestClient rest;

    PaymentHttpAdapter(RestClient rest) {
        this.rest = rest;
    }

    ProviderOutcome submit(ChargeIntent intent) {
        try {
            return rest.post()
                    .uri("/v1/charges")
                    .contentType(MediaType.APPLICATION_JSON)
                    .accept(MediaType.APPLICATION_JSON)
                    .header("Idempotency-Key", intent.idempotencyKey())
                    .body(new ChargeWireRequest(
                            intent.merchantOrderId(),
                            intent.amountMinor(), intent.currency()))
                    .exchange((request, response) -> {
                        int code = response.getStatusCode().value();
                        if (code == 201 || code == 202) {
                            // Parse với bounded body và schema validation.
                            ChargeWireResponse wire =
                                    parseBoundedChargeResponse(response);
                            if (code == 201
                                    && "SUCCEEDED".equals(wire.state())
                                    && validChargeId(wire.chargeId())) {
                                return ProviderOutcome.success(
                                        wire.chargeId());
                            }
                            if (code == 202
                                    && "PENDING".equals(wire.state())
                                    && validProviderOperationId(
                                            wire.operationId())) {
                                return new ProviderOutcome(
                                        ProviderOutcomeKind.ACCEPTED_PENDING,
                                        wire.operationId(), null, false);
                            }
                            return ProviderOutcome.unknown(
                                    "UNEXPECTED_SUCCESS_BODY", false);
                        }
                        if (code == 422) {
                            String typedCode =
                                    parseBoundedSafeErrorCode(response);
                            if ("CARD_DECLINED".equals(typedCode)) {
                                return new ProviderOutcome(
                                        ProviderOutcomeKind.DECLINED_FINAL,
                                        null, "CARD_DECLINED", false);
                            }
                            return ProviderOutcome.unknown(
                                    "UNRECOGNIZED_422", false);
                        }
                        if (code == 429 || code == 502
                                || code == 503 || code == 504) {
                            // Không suy rằng charge chưa được thực hiện.
                            // Đọc Retry-After bằng policy của worker.
                            return ProviderOutcome.unknown(
                                    "REMOTE_TRANSIENT_" + code, true);
                        }
                        if (code == 409) {
                            return ProviderOutcome.unknown(
                                    "PROVIDER_CONFLICT_REQUIRES_LOOKUP",
                                    false);
                        }
                        return ProviderOutcome.unknown(
                                "UNEXPECTED_HTTP_" + code, false);
                    });
        } catch (ResourceAccessException network) {
            // Kết nối lỗi/timeout không chứng minh effect không xảy ra.
            return ProviderOutcome.unknown(
                    "NETWORK_OUTCOME_UNKNOWN", true);
        }
    }

    private ChargeWireResponse parseBoundedChargeResponse(
            org.springframework.http.client.ClientHttpResponse response)
            throws IOException {
        // Pseudocode adapter boundary: áp body cap, MIME check,
        // JSON parser hardening và typed schema validation.
        return BoundedPaymentJson.parseCharge(response, 64 * 1024);
    }

    private String parseBoundedSafeErrorCode(
            org.springframework.http.client.ClientHttpResponse response)
            throws IOException {
        return BoundedPaymentJson.parseSafeErrorCode(response, 16 * 1024);
    }

    private boolean validChargeId(String id) {
        return id != null && !id.isBlank();
    }

    private boolean validProviderOperationId(String id) {
        return id != null && !id.isBlank();
    }
}
```

`BoundedPaymentJson` là helper cần triển khai với parser/body constraints; đoạn mã cố ý **không coi là standalone compile-ready**. Trong một HTTP callback `RestClient.exchange(...)`, phải tiêu thụ/đóng response theo vòng đời framework và đọc tối đa giới hạn; tuyệt đối không đọc unbounded HTML error body. Một `IOException` từ parse body sau khi server trả 201 vẫn là **UNKNOWN về local interpretation**, không phải bằng chứng provider chưa thu; cần đưa vào reconciliation.

**Cảnh báo code:** `ResourceAccessException` là một nhóm transport-related exceptions, nhưng parse/HTTP callback có thể ném loại exception khác qua tầng adapter. Production cần catch/translate theo typed error hierarchy tại boundary; không catch-all `RuntimeException` rồi coi mọi lỗi, kể cả bug mapping hoặc lỗi ủy quyền, là retryable.

### JDK `HttpClient` khi không dùng Spring

JDK API cũng phải giữ operation identity:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

String payload = immutableCanonicalChargeJson;
String key = persistedOperation.idempotencyKey();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://pay.partner.example/v1/charges"))
        .timeout(Duration.ofSeconds(5))
        .header("Authorization", "Bearer " + secretToken)
        .header("Content-Type", "application/json")
        .header("Accept", "application/json")
        .header("Idempotency-Key", key)
        .POST(HttpRequest.BodyPublishers.ofString(payload))
        .build();

HttpResponse<java.io.InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

// Mở/đọc body có cap trong try-with-resources rồi phân nhánh
// 201/202/409/422/429/5xx theo provider contract.
// Không chỉ kiểm tra "2xx" rồi mark payment SUCCEEDED.
try (var body = response.body()) {
    // bounded parsing/status classification, không đọc unlimited.
}
```

**Không lưu token trong outbox JSON hoặc log request nguyên văn.** Credentials được lấy từ secret manager/runtime với đúng provider account và audience trước mỗi attempt, nhưng request body/idempotency key vẫn phải bất biến.

## 10. Retry policy: nên thử lại, tra cứu hay dừng?

Retry là một cơ chế **thử thực hiện bước tiếp theo** nhằm đạt kết quả cuối, chứ không phải phản xạ tự động trước mọi exception. Với write HTTP, retry phải được quyết định bởi ba yếu tố: **provider idempotency contract**, **biết/không biết side effect** và **deadline/attempt budget**.

| Quan sát | Nhận định an toàn | Bước kế tiếp |
| --- | --- | --- |
| Connect failure trước khi gửi bytes, có bằng chứng chắc | Provider có thể chưa nhận, nhưng proof transport phải rõ | Retry bounded nếu idempotency cho phép |
| Socket reset sau khi gửi request | `UNKNOWN` | Lookup/reconcile hoặc retry **cùng key** theo provider contract |
| HTTP `201` + validated `SUCCEEDED` | Confirmed success | Update local state atomically |
| HTTP `202` + provider operation ID | Accepted, đang xử lý | Đợi webhook/poll, không phát sinh charge mới |
| HTTP `422 CARD_DECLINED` terminal theo contract | Confirmed decline | FAILED_FINAL; không tự retry cùng thẻ |
| HTTP `429` | Backpressure; outcome có thể chưa biết | Respect Retry-After, budget, lookup nếu cần |
| HTTP `502/503/504` | Kết quả provider có thể mơ hồ | Unknown/reconcile; không mặc định declined |
| HTTP `409` | Tùy typed error: duplicate-in-flight hoặc payload conflict | Parse code, lookup/dừng; không retry mù |
| HTTP `401/403` | Credential/scope issue | Dừng gửi, làm rõ auth; không downgrade scope |
| HTTP `400` schema/version invalid | Client contract issue | Không retry; sửa request/adapter |
| Provider lookup `NOT_FOUND` | Chưa chắc chưa xử lý nếu eventual consistency | Chờ consistency window; chỉ tạo lại khi contract chứng minh an toàn |
| Idempotency key sắp/hết TTL, outcome UNKNOWN | Dedupe guarantee không còn chắc | Manual review/provider reconciliation, không POST bừa |

### Exponential backoff với jitter và retry budget

```text
attempt 1: now
attempt 2: after ~0.5–1.0 s
attempt 3: after ~1–2 s
attempt 4: after ~2–4 s
...
cap delay: 30 s
cap attempts: 5   (chỉ minh họa)
cap logical operation: 10 min
stop early if key retention/deadline/auth/security policy forbids retry
```

Đây không phải lịch chuẩn cho mọi provider. Delay nên có jitter để tránh nhiều workers retry đồng bộ; `Retry-After` từ 429/503 được diễn giải thành delay-seconds hoặc HTTP-date theo RFC 9110, không cho phép chờ vượt global deadline/lease budget. Với việc có chi phí hoặc tác động tài chính, có thể ưu tiên reconciliation **trước** repeated POST.

### Các tầng retry không nên nhân với nhau

Nếu payment worker retry 5 lần, HTTP adapter retry 3 lần, API gateway retry 2 lần, một logical operation có thể tạo **30 attempts**. Ngay cả khi server idempotent, traffic và tài nguyên vẫn bị khuếch đại. Chọn **một tầng chịu trách nhiệm retry business operation**, đồng thời thống nhất chính sách timeout, request body replayability và metrics.

### Đảm bảo lease dài hơn attempt không phải lúc nào cũng đủ

Nếu HTTP read có thể kéo dài 40 giây nhưng lease chỉ 30 giây, job bị claim lại khi request cũ vẫn chạy. Có thể:
- Đặt per-attempt deadline nhỏ hơn lease với biên an toàn.
- Heartbeat/renew lease bằng transaction độc lập trong khi request chạy.
- Giới hạn số workers và fencing stale completion.
- Luôn giữ **stable provider idempotency key** phòng trường hợp trùng gửi sau lease expiry.

**Không giữ transaction lock trong lúc HTTP call chỉ để tránh duplicate send.** Điều đó gây lock contention và vẫn không giải quyết process crash sau provider commit.


## 11. Hoàn tất một HTTP attempt mà không giữ transaction qua mạng

Chuỗi xử lý đúng ranh giới giao dịch là:

```text
TX A: Claim outbox job + lease/fencing token -> COMMIT
             |
             v
HTTP: POST immutable body, persisted idempotency key
             |
             v
TX B: Check fencing token + apply payment transition
      + update order + update job state -> COMMIT
             |
             v
If TX B fails: durable intent remains; next worker reconciles.
```

Giữa HTTP và TX B luôn tồn tại khoảng hở. Nếu provider thành công và TX B rollback, local DB còn PENDING. **Đây là failure phải thiết kế để phục hồi**, không phải lỗi có thể xóa bằng một transaction bao rộng hơn.

### Tách các cổng điều phối

```java
import java.time.Instant;
import java.util.List;
import java.util.UUID;

record ClaimedJob(
        UUID jobId,
        UUID leaseToken,
        UUID operationId,
        ChargeIntent intent,
        Instant leasedUntil) {}

interface OutboundJobClaimer {
    // Mỗi call dùng một LOCAL DB transaction ngắn.
    List<ClaimedJob> claimReady(int maximum);
}

interface PaymentCompletionRecorder {
    // Local transaction mới: check fencing token, update cả operation,
    // order và outbound job atomically.
    void apply(ClaimedJob job, ProviderOutcome outcome);
}

interface PaymentProviderPort {
    ProviderOutcome submit(ChargeIntent intent);
}
```

Worker:

```java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
final class PaymentOutboxDispatcher {
    private final OutboundJobClaimer claimer;
    private final PaymentProviderPort provider;
    private final PaymentCompletionRecorder recorder;

    PaymentOutboxDispatcher(OutboundJobClaimer claimer,
                            PaymentProviderPort provider,
                            PaymentCompletionRecorder recorder) {
        this.claimer = claimer;
        this.provider = provider;
        this.recorder = recorder;
    }

    @Scheduled(fixedDelayString = "2000")
    void poll() {
        // KHÔNG @Transactional trên phương thức bao gồm network.
        for (ClaimedJob job : claimer.claimReady(10)) {
            process(job);
        }
    }

    private void process(ClaimedJob job) {
        ProviderOutcome result = provider.submit(job.intent());
        recorder.apply(job, result);
    }
}
```

Các cổng `OutboundJobClaimer`/`PaymentCompletionRecorder` phải do bean/service độc lập hiện thực transaction boundaries. Snippet này trình bày sequencing; production phải thêm worker bulkhead, xử lý exception từng job, retry schedule, shutdown/cancel và lease recovery. **Không để exception của một job làm mọi job đã claim mất khả năng được phục hồi**; reaper là fallback bền vững.

### Recorder cập nhật cả ba bảng trong một local transaction

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
final class DatabasePaymentRecorder
        implements PaymentCompletionRecorder {
    private final OutboundJobDao jobs;
    private final PaymentOperationDao payments;
    private final OrderDao orders;

    DatabasePaymentRecorder(OutboundJobDao jobs,
                            PaymentOperationDao payments,
                            OrderDao orders) {
        this.jobs = jobs;
        this.payments = payments;
        this.orders = orders;
    }

    @Override
    @Transactional
    public void apply(ClaimedJob job, ProviderOutcome result) {
        // UPDATE ... WHERE job_id=? AND lease_token=?.
        // Câu lệnh lock/fence job trong transaction hiện tại.
        if (!jobs.confirmLeaseAndMarkProcessing(
                job.jobId(), job.leaseToken())) {
            throw new StaleLeaseException(job.jobId());
        }

        switch (result.kind()) {
            case SUCCEEDED -> {
                payments.markSucceeded(
                        job.operationId(), result.providerReference());
                orders.markPaidByOperation(job.operationId());
                jobs.markDone(job.jobId());
            }
            case DECLINED_FINAL -> {
                payments.markDeclined(job.operationId(),
                        result.safeErrorCode());
                orders.markPaymentDeclined(job.operationId());
                jobs.markDone(job.jobId());
            }
            case ACCEPTED_PENDING -> {
                payments.markAcceptedPending(
                        job.operationId(), result.providerReference());
                jobs.markWaitingReconciliation(job.jobId());
            }
            case UNKNOWN -> {
                payments.markUnknown(
                        job.operationId(), result.safeErrorCode());
                jobs.markWaitingReconciliation(job.jobId());
            }
        }
    }
}
```

Các DAO và `StaleLeaseException` là **abstractions cần hiện thực**; đây là skeleton kiến trúc, không phải chương trình standalone. `jobs.confirmLeaseAndMarkProcessing` phải thực sự khóa/update đúng row theo fencing token và kiểm tra affected rows. Các DAO payment/order cũng cần **monotonic, compare-and-set state transitions**: một attempt muộn `UNKNOWN` không được hạ `SUCCEEDED` đã được webhook xác nhận. Nếu một câu UPDATE trả count=0 do state đã thay đổi, recorder phải xử lý như conflict/reconciliation thay vì ghi đè.

### `@Transactional` self-invocation là bẫy phổ biến

Trong cấu hình Spring proxy-based transactions thông thường, gọi `this.someTransactionalMethod()` trong chính một object có thể **bỏ qua transactional proxy**. Đặt transaction entrypoints ở các service beans khác nhau hoặc dùng `TransactionTemplate`; kiểm tra rollback/commit thật bằng integration tests.

Không giữ DB row lock trong thời gian HTTP call chỉ để ngăn workers gửi trùng. Điều đó gây lock contention và vẫn không giải quyết crash sau remote commit.

## 12. UNKNOWN outcome và reconciliation: bằng chứng mới cho phép kết luận

Khi provider có side effects, mất response nghĩa là **client chưa biết**, không mặc định chưa có hiệu ứng. Reconciliation có thể sử dụng:

- Tra cứu bằng provider operation/charge ID khi đã nhận `202 Accepted`.
- Tra cứu bằng idempotency key hoặc merchant reference theo hợp đồng.
- Webhook đã xác minh chữ ký, được lưu bằng inbox.
- Provider settlement report hoặc export đối soát.
- Manual review khi không thể tra cứu, có mâu thuẫn hoặc đã hết retention.

**Không coi `404 Not Found` khi lookup ngay sau timeout là chắc chắn provider chưa thu.** Lookup có thể eventual consistent, request cũ còn in-flight hoặc endpoint tra cứu dùng index/region chưa cập nhật.

### State machine cho một payment operation

```mermaid
stateDiagram-v2
    [*] --> INTENT_RECORDED
    INTENT_RECORDED --> IN_FLIGHT: job claimed
    IN_FLIGHT --> SUCCEEDED: verified success
    IN_FLIGHT --> DECLINED_FINAL: verified terminal no-effect
    IN_FLIGHT --> ACCEPTED_PENDING: accepted async job
    IN_FLIGHT --> UNKNOWN: ambiguous transport/protocol
    UNKNOWN --> RECONCILING: provider lookup
    ACCEPTED_PENDING --> RECONCILING: poll / webhook
    RECONCILING --> SUCCEEDED: authoritative success
    RECONCILING --> DECLINED_FINAL: authoritative decline
    RECONCILING --> UNKNOWN: unresolved, backoff
    RECONCILING --> MANUAL_REVIEW: contradictory evidence / SLA
    UNKNOWN --> MANUAL_REVIEW: key retention expired
    SUCCEEDED --> [*]
    DECLINED_FINAL --> [*]
    MANUAL_REVIEW --> [*]
```

**Không có transition `UNKNOWN → DECLINED_FINAL` chỉ vì đủ năm lần timeout.** Hết retry budget chỉ dừng gửi tự động; hiệu ứng từ HTTP attempts trước vẫn có thể đã xảy ra.

### Reconciliation procedure bảo thủ

1. Đọc `operation_id`, `provider_account`, `idempotency_key`, `request_hash` và thời điểm attempt.
2. Xác minh tenant, provider account mapping, credential scope, lookup deadline/rate limit.
3. Tra cứu chính logical operation cũ, không tạo key mới.
4. Nếu provider xác nhận success và charge ID/amount/currency/merchant khớp, commit `SUCCEEDED` cùng order PAID.
5. Nếu xác nhận dứt khoát không có hiệu ứng/declined theo contract, commit `DECLINED_FINAL`.
6. Nếu còn pending, lookup chưa thấy trong consistency window hoặc timeout, giữ UNKNOWN/PENDING, lên lịch tra cứu lại với backoff.
7. Nếu provider thấy hai charges hoặc amount khác, chuyển MANUAL_REVIEW, cảnh báo và chặn fulfillment không được phép.
8. Khi lookup không khả dụng hoặc idempotency TTL hết, **không POST tiếp mù**, phải nhờ provider hoặc manual review.

### Callback có thể đến trước response HTTP

Provider có thể gửi webhook `SUCCEEDED` **trước** khi lời gọi POST trả `202` hoặc `502`. Recorder phải kiểm tra current state và **không ghi đè terminal success bằng pending/unknown**. Cần evidence-aware transition/optimistic locking, không dùng thứ tự arrival làm nguồn sự thật.

Reconciliation cũng tiêu thụ network connections: giới hạn concurrency, quota, jitter và retry riêng. Đừng để 10.000 UNKNOWN operations kích hoạt 10.000 GET lookup đồng thời rồi làm payment API quá tải.


## 13. Inbox và webhook: chống callback gửi lặp, đến muộn và đảo thứ tự

Nhiều payment providers gửi webhook theo cơ chế **at-least-once delivery**: một `charge.succeeded` có thể đến hai lần hoặc được gửi lại sau khi listener trả 500. Webhook cũng có thể tới **trước** response của POST, hoặc tới sau khi job đã chuyển UNKNOWN. Nếu callback handler gọi `orders.markPaid()` và gửi email/fulfillment trực tiếp trên mỗi delivery, cùng một nghiệp vụ có thể bị thực hiện nhiều lần.

### Tạo durable inbox với unique provider event ID

```sql
CREATE TABLE payment_inbox (
    provider_account  VARCHAR(128) NOT NULL,
    provider_event_id VARCHAR(200) NOT NULL,
    operation_id      UUID NOT NULL,
    event_type        VARCHAR(80) NOT NULL,
    received_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    processed_at      TIMESTAMPTZ,
    PRIMARY KEY (provider_account, provider_event_id)
);
```

Quy trình webhook đúng boundary:

1. Xác minh request đến đúng endpoint, TLS, signature/HMAC trên **raw body**, timestamp/replay window và provider account theo hợp đồng.
2. Giới hạn body bytes/JSON depth, không log signature, secret hoặc raw payment details.
3. Parse event ID, provider charge ID, operation ID, amount/currency, tenant/account; kiểm tra correlation.
4. Mở local database transaction.
5. `INSERT ... ON CONFLICT DO NOTHING` vào inbox (hoặc phương pháp tương đương). Nếu duplicate, áp dụng chính sách ack đã xử lý.
6. Nếu mới, lock/validate operation state và áp **monotonic transition**; không hạ SUCCEEDED về PENDING.
7. Đánh dấu inbox đã xử lý cùng transaction rồi COMMIT.
8. **Chỉ ack 2xx sau commit** để tránh mất event khi server crash.

```text
if !verifyProviderSignatureTimestampAndAudience(rawBody, headers):
    reject 401/400 according to callback contract
event = parseAndValidate(rawBody)

BEGIN TRANSACTION
    inserted = inbox.insertIfAbsent(providerAccount, eventId)
    if inserted:
        operation = operations.lockAndVerify(event.operationId)
        verifyChargeReferenceAmountCurrencyAndTenant(operation, event)
        applyAllowedTransition(operation, event)
        inbox.markProcessed(providerAccount, eventId)
    COMMIT
return 2xx acknowledgement
```

Nếu inbox insert rồi domain update thất bại, phải rollback **cùng transaction** hoặc giữ durable PROCESSING/FAILED state để xử lý lại; không ack khi chưa có bằng chứng xử lý bền vững.

### Hai tầng chống lặp khác nhau

| Tầng | Dedupe theo | Chặn gì |
| --- | --- | --- |
| Inbox delivery | `provider_account + provider_event_id` | Cùng một webhook event giao nhiều lần |
| Domain/payment operation | `payment_operation_id`, `provider_charge_id`, state version | Hai events khác IDs nhưng nói về cùng charge/effect |
| Outbox | `operation_id + event_type`, persisted idempotency key | Gửi lại command HTTP mà không tạo logical effect thứ hai |
| Caller ingress | `tenant + client_command_id` và payload hash | User/client retry tạo đơn |

Không có một khóa dedupe duy nhất tự giải quyết mọi tầng.

### Events đảo thứ tự

```text
Event sequence 10: charge.pending
Event sequence 11: charge.succeeded

Arrival order:
  event 11 arrives first
  event 10 arrives later
```

Không chuyển `SUCCEEDED → PENDING` chỉ vì event 10 đến sau. Nếu provider có sequence/version đáng tin, áp dụng version monotonic; nếu không, coi webhook là **trigger** cho lookup trạng thái authoritative trước khi quyết định. Một charge SUCCEEDED về sau có thể bị refund/chargeback — đó là **operation/event nghiệp vụ tiếp theo**, không phải “undo” SUCCEEDED thành UNKNOWN.

## 14. Saga và compensation: hoàn tác nghiệp vụ không phải rollback

Khi workflow gồm nhiều side effects — giữ hàng, thu tiền, đặt vận chuyển — outbox xử lý reliable delivery cho từng bước nhưng chưa định nghĩa **việc làm gì khi bước sau thất bại**. Saga là một state machine bền vững điều phối các bước và **compensating operations**.

```text
Step A: ReserveInventory(orderId, reservationKey)
Step B: ChargePayment(orderId, paymentKey)
Step C: CreateShipment(orderId, shipmentKey)

If B definitively declined:
    Compensate A -> ReleaseInventory(reservationId)
If C definitively failed after B succeeded:
    Decide among retry shipment, refund payment, or manual review
If any step outcome UNKNOWN:
    reconcile FIRST; do not compensate or repeat blindly
```

### Compensation không thể đảo ngược thời gian

- `ReleaseInventory` có thể thất bại, reservation đã hết hạn hoặc hàng đã được pick.
- `RefundPayment` là **giao dịch mới** với SLA, fees và outcome riêng; nó không biến khoản thu ban đầu thành “chưa từng tồn tại”.
- `CancelShipment` có thể không khả thi sau khi bàn giao đơn cho hãng vận chuyển.
- Compensation cũng cần **idempotency key riêng**, outbox, timeout, UNKNOWN handling, retries và reconciliation.
- Khi phát hiện mâu thuẫn, workflow cần `MANUAL_REVIEW` với audit/trace ID.

```mermaid
flowchart TD
    A["Order accepted"] --> B["Reserve inventory"]
    B -->|confirmed| C["Charge payment"]
    B -->|terminal failure| X["Order FAILED"]
    B -->|unknown| R["Reconcile reservation"]
    C -->|confirmed| D["Create shipment"]
    C -->|terminal decline| E["Release inventory"]
    C -->|unknown| P["Reconcile payment"]
    D -->|confirmed| F["Order FULFILLING"]
    D -->|terminal failure| G["Retry shipment or start refund saga"]
    D -->|unknown| H["Reconcile shipment"]
    E --> I{"Compensation confirmed?"}
    I -->|yes| X
    I -->|no| M["Manual review"]
    G --> M
```

Các bước Saga diễn ra **ngoài** một database transaction chung. **Chỉ bắt đầu compensation khi hiểu trạng thái bước trước.** Nếu payment result UNKNOWN mà lập tức refund hoặc gửi charge mới, có thể tạo sai lệch còn lớn hơn.

### Orchestration và choreography

- **Orchestration:** một durable coordinator ghi step states, commands, outbox, deadlines và compensations. Phù hợp workflow phức tạp cần quản trị rõ.
- **Choreography:** services phát sự kiện và tự quyết định bước tiếp theo. Giảm một số coupling nhưng dễ thiếu khả năng quan sát tổng thể, ordering và compensation nếu không có correlation ID/audit tốt.

Cả hai mô hình vẫn cần idempotency, inbox/outbox, saga state và reconciliation; **không lựa chọn nào tạo atomic transaction xuyên HTTP**.


## 15. Spring `WebClient`: reactive HTTP không tạo distributed transaction

Với `WebClient`, việc sử dụng `Mono` không đổi các bất biến dual-write. Một `TransactionalOperator` hoặc `@Transactional` cho các thao tác database **không thể** khiến provider HTTP cùng commit/rollback với DB. Cần giữ ranh giới:

```text
Publisher A: local DB transaction persists order+outbox
       -- COMMIT --
Publisher B: HTTP sends persisted intent
Publisher C: local DB transaction persists outcome/fencing
```

Đặc biệt không thực hiện:

```java
// Sai về tư duy: transaction local bị giữ trong khi gọi network,
// HTTP provider không tham gia transaction dù pipeline reactive.
transactionalOperator.transactional(
    orderRepository.save(order)
        .then(webClient.post()
            .uri("/charges")
            .retrieve()
            .bodyToMono(ChargeReply.class))
);
```

Đây là *pseudocode* để chỉ ra anti-pattern, không phải implement đúng production. Ranh giới reactive transaction phải bọc **các ghi DB cùng tài nguyên**; HTTP là bước độc lập, dựa trên outbox đã commit.

### Reactive adapter phân loại outcome thay vì chỉ trả body

Ví dụ Spring WebFlux 6.x với provider contract như mục 9:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientRequestException;
import reactor.core.publisher.Mono;

final class ReactivePaymentAdapter {
    private final WebClient client;

    ReactivePaymentAdapter(WebClient client) {
        this.client = client;
    }

    Mono<ProviderOutcome> submit(ChargeIntent intent) {
        return client.post()
                .uri("/v1/charges")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", intent.idempotencyKey())
                .bodyValue(new ChargeWireRequest(
                        intent.merchantOrderId(),
                        intent.amountMinor(), intent.currency()))
                .exchangeToMono(response -> {
                    int status = response.statusCode().value();

                    if (status == 201 || status == 202) {
                        return response.bodyToMono(ChargeWireResponse.class)
                                .map(wire -> {
                                    if (status == 201
                                            && "SUCCEEDED".equals(wire.state())
                                            && wire.chargeId() != null) {
                                        return ProviderOutcome.success(
                                                wire.chargeId());
                                    }
                                    if (status == 202
                                            && "PENDING".equals(wire.state())
                                            && wire.operationId() != null) {
                                        return new ProviderOutcome(
                                                ProviderOutcomeKind
                                                        .ACCEPTED_PENDING,
                                                wire.operationId(),
                                                null, false);
                                    }
                                    return ProviderOutcome.unknown(
                                            "UNEXPECTED_SUCCESS_BODY",
                                            false);
                                })
                                .switchIfEmpty(Mono.just(
                                        ProviderOutcome.unknown(
                                                "EMPTY_SUCCESS_BODY",
                                                false)));
                    }

                    if (status == 409) {
                        return Mono.just(ProviderOutcome.unknown(
                                "PROVIDER_CONFLICT_LOOKUP",
                                false));
                    }
                    if (status == 429 || status == 502
                            || status == 503 || status == 504) {
                        return Mono.just(ProviderOutcome.unknown(
                                "REMOTE_TRANSIENT_" + status,
                                true));
                    }
                    // Với 422/4xx khác, parse bounded provider error
                    // ở một adapter riêng nếu muốn khẳng định terminal.
                    return Mono.just(ProviderOutcome.unknown(
                            "UNCLASSIFIED_HTTP_" + status,
                            false));
                })
                .timeout(Duration.ofSeconds(5))
                .onErrorResume(TimeoutException.class,
                        ex -> Mono.just(ProviderOutcome.unknown(
                                "NETWORK_TIMEOUT_UNKNOWN", true)))
                .onErrorResume(WebClientRequestException.class,
                        ex -> Mono.just(ProviderOutcome.unknown(
                                "NETWORK_IO_UNKNOWN", true)));
    }
}
```

**Giới hạn minh họa quan trọng:**

- Đoạn mã chưa xử lý `422 CARD_DECLINED` thành final failure vì cần body lỗi và provider-specific code; **không** phân loại mọi 422 thành decline.
- `bodyToMono(ChargeWireResponse.class)` phụ thuộc codec. Configure `maxInMemorySize` và parser constraints phù hợp; với response lỗi cần một limit riêng, không đọc raw HTML/stack trace không giới hạn.
- Nếu response 201 đã tạo charge nhưng JSON malformed, `DecodingException` có thể propagate như unexpected error. **Boundary worker phải coi việc không parse được response xác nhận là UNKNOWN**, không “không charge”. Điều này khác với tự động retry 10 lần; nên ưu tiên reconciliation.
- `exchangeToMono` giúp phân nhánh status; unconsumed response body được framework release khi publisher kết thúc theo lifecycle, nhưng vẫn phải kiểm tra phiên bản Spring/Reactor Netty và cancellation resource behavior.
- `Mono.timeout` giới hạn thời gian publisher theo Reactor semantics, nhưng không tạo atomic DB/HTTP transaction, không chứng minh provider hủy effect sau cancel.
- `retryWhen` nếu thêm phải chỉ áp cho lỗi phù hợp và giữ **cùng idempotency key**. Không để codec bug/schema error trở thành retry storm.
- Một số adapter sẽ cần token exchange/cert per provider; không dùng `WebClient` có default Authorization chung cho mọi tenants/origins.

### Worker reactive phải tách ba publisher đúng transaction boundary

```java
// Pseudocode về orchestration, không phải code độc lập:
outboxClaimService.claimReady()          // DB transaction COMMIT trước.
    .flatMap(job ->
        paymentHttpAdapter.submit(job.intent())
            .flatMap(result ->
                paymentCompletionService
                    .recordOutcomeAtomically(job, result) // DB transaction riêng.
            )
    );
```

Nếu thao tác local database dùng R2DBC, có thể dùng `TransactionalOperator` **riêng** cho từng bước local commit. Nếu dùng JPA/JDBC blocking, tránh chạy các DAO blocking trên Netty event-loop; chuyển sang bounded worker scheduler hoặc thiết kế rõ thread boundary. Bất kể reactive hay blocking, outbox queue mới là durable transport giữa DB và HTTP.

## 16. Bảo mật, vận hành và quan sát các dual-write workflows

Một outbox chứa **ý định tạo tác động bên ngoài** nên được bảo vệ giống command queue quan trọng, không phải bảng log thông thường.

### Security boundaries

| Nguy cơ | Phòng vệ |
| --- | --- |
| Một tenant truy cập/chạy job của tenant khác | Row-level/tenant-bound query, account mapping và authorization trước ingress |
| Outbox JSON chứa access token/card PAN | Chỉ lưu immutable business payload tối thiểu; lấy secret qua secret manager lúc gửi |
| Worker gửi Bearer token sang URL tuỳ ý | Destination enum/approved host, TLS, no unsafe redirects, SSRF/DNS egress policy |
| Idempotency key/tokens bị log raw | Redaction, giới hạn metadata, không đưa raw ID/key vào metric labels |
| Webhook giả mạo khoản thu thành công | HMAC/signature verification, replay window, charge/amount/account correlation |
| Admin sửa thẳng DB status để “cho xong” | Restricted tooling, audit approval và state transition API |
| Outbox nội dung bị sửa sau commit | Immutable payload fingerprint, DB ACL, audit/forensic hash nếu phù hợp |
| Signed callback/user-supplied URL làm SSRF | Chỉ gọi provider lookup endpoint cố định; không follow callback payload URL mù |
| Provider account đổi sau lệnh đã tạo | Pin account/scope trong operation, require explicit migration |
| Retry expired idempotency key | Manual review/lookup, không sinh key mới không được phép |

Không coi việc lưu `request_hash` là bảo đảm an toàn mật mã nếu canonicalization hoặc access control yếu. Với dữ liệu tài chính, checksum fingerprint để so sánh operation parameters **khác** với chữ ký xác thực request/provider.

### Observability phải tách business state và delivery state

Một cách ghi audit:

```json
{
  "operationId": "3c68ce60-d004-44af-9aec-fad921ce3f18",
  "orderId": "ORD-42",
  "paymentState": "UNKNOWN",
  "outboundJobState": "WAITING_RECONCILIATION",
  "attempts": 2,
  "errorCode": "NETWORK_OUTCOME_UNKNOWN",
  "providerAccountAlias": "merchant-a",
  "lastAttemptAt": "2026-12-11T09:02:00Z",
  "nextReconcileAt": "2026-12-11T09:05:00Z",
  "correlationId": "req-123"
}
```

Trong thực tế, `operationId` có thể được lưu trong logs có kiểm soát, nhưng không đưa raw IDs/account IDs làm metric labels. Sử dụng provider alias, route template, error class, state name và bounded cardinality. Cần masking và retention policy cho DB audit/outbox payload.

| Metric/alert (tên minh họa) | Phát hiện |
| --- | --- |
| `outbox.ready_oldest_age_seconds` | Jobs không được dispatch |
| `outbox.leased_expired_count` | Workers chết hoặc lease quá ngắn |
| `outbox.attempts_per_operation` | Retry amplification |
| `payment.unknown_age_seconds` | Operations chưa được đối soát |
| `payment.reconciliation_success_rate` | Khả năng giải quyết UNKNOWN |
| `payment.duplicate_effect_alerts` | Provider báo hai charges cùng business ID |
| `payment.state_transition_rejected` | Stale webhook/worker ghi đè |
| `payment.provider_429_503_rate` | Rate limiting/outage |
| `outbox.dead_letter_count` | Operations cần can thiệp |
| `http.client.pool.pending_acquire` | Hết connection slots |
| `http.client.request_timeout` | HTTP attempts vượt budget |
| `inbox.duplicate_event_count` | Webhook gửi lặp |
| `saga.compensation_pending_age` | Compensation chưa giải quyết |

Phân biệt cảnh báo **hạ tầng** (outbox queue dài, pool cạn) với **nghiệp vụ** (operations UNKNOWN quá SLA, duplicate charges, refund pending). Chỉ theo dõi HTTP 2xx rate là không đủ để biết tiền đã được ghi nhận chính xác.

### Quota và backpressure

Một provider chậm làm outbox READY tăng. Thiết kế cần:
- Bounded poll batch, workers, provider-specific concurrency/bulkhead, rate limit.
- Database index cho `next_attempt_at` và lease cleanup; partition/archive jobs đã DONE.
- Bounded HTTP response/error bodies và codecs, connect/pool/read deadlines.
- Retry budget, jitter, circuit breaker cho outbound traffic; reconciliation có quota riêng.
- Graceful shutdown: ngừng claim job mới, hủy attempts khi policy cho phép, để lease phục hồi nếu worker bị kill.
- Quy trình dead-letter/manual review có operator triage, không chỉ “log và bỏ qua”.
- Release HTTP connections/streams và DB connections trong mọi nhánh lỗi.

**Không xóa outbox/job UNKNOWN sau một TTL ngắn chỉ để giảm dung lượng**. Retention cần đủ cho idempotency window, audit, provider settlement cycle và quy định liên quan; khi hết retention phải có bằng chứng trạng thái đã được xử lý hoặc chuyển vào hệ thống lưu trữ/kiểm toán phù hợp.


## 17. Kiểm thử fault injection: commit cục bộ, remote side effect và mất phản hồi

Một happy-path test chỉ xác nhận Order được lưu và Payment API trả 201 **không chứng minh** workflow đúng khi mạng chập chờn. Phải tạo các điểm lỗi ở **trước/giữa/sau hai transaction** và mô phỏng provider thực sự xử lý side effect nhưng client không nhận được response.

### 17.1. Test một local transaction: Order và Outbox cùng commit hoặc rollback

Dùng database integration test đúng loại DB production (ví dụ PostgreSQL qua Testcontainers). Hai assertion căn bản:

1. Khi `createOrderService.create(...)` thành công, **cả Order, Payment Operation và Outbound Job đều tồn tại**, với cùng operation ID và immutable payload fingerprint.
2. Khi outbox insert ném lỗi (ví dụ vi phạm constraint), **Order insert và Payment Operation insert cũng rollback**. Không có “đơn chờ thu tiền” nhưng outbox intent bị mất.

Pseudo-test:

```java
@Test
void outboxInsertFailureRollsBackOrderAndOperation() {
    repositoryFaults.failNextOutboxInsert();

    assertThrows(RuntimeException.class,
            () -> createOrderService.create(command));

    assertFalse(orderDao.exists(command.orderId()));
    assertFalse(operationDao.existsForOrder(command.orderId()));
    assertEquals(0, outboxDao.countForOrder(command.orderId()));
}
```

`repositoryFaults` và các DAOs là **test fixtures**, không phải types có sẵn từ Spring. Không test rollback bằng một `@Transactional` trên chính test nếu framework tự rollback sau assertion: cần kiểm tra trạng thái **sau service transaction boundary**, ví dụ test không transactional hoặc đọc từ transaction mới.

### 17.2. MockWebServer: provider đã commit, response bị ngắt

Một fake provider có **dedupe theo Idempotency-Key**. Mỗi lần nhận cùng key + payload, nó trả lại một charge ID duy nhất. Trên request đầu tiên, ta mô phỏng provider đã commit charge nhưng làm đứt đường phản hồi.

Ví dụ OkHttp MockWebServer 4.x và JUnit Jupiter:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.RecordedRequest;
import okhttp3.mockwebserver.SocketPolicy;
import okio.Buffer;

final class IdempotentChargeDispatcher extends Dispatcher {
    private final ConcurrentHashMap<String, String> chargeByKey =
            new ConcurrentHashMap<>();
    private final AtomicInteger effects = new AtomicInteger();
    private final AtomicInteger received = new AtomicInteger();

    int effectsCommitted() {
        return effects.get();
    }

    int requestsReceived() {
        return received.get();
    }

    @Override
    public MockResponse dispatch(RecordedRequest request) {
        String key = request.getHeader("Idempotency-Key");
        if (key == null || key.isBlank()) {
            return new MockResponse().setResponseCode(400);
        }

        // Demo dedupe theo key. Production còn phải so payload
        // fingerprint, merchant scope và xử lý in-flight concurrency.
        String chargeId = chargeByKey.computeIfAbsent(key, ignored -> {
            effects.incrementAndGet();
            return "CH-9001";
        });

        int attempt = received.incrementAndGet();
        String body = """
                {"state":"SUCCEEDED","chargeId":"%s"}
                """.formatted(chargeId);

        MockResponse response = new MockResponse()
                .setResponseCode(201)
                .addHeader("Content-Type", "application/json")
                .setBody(new Buffer().writeUtf8(body));

        if (attempt == 1) {
            // Sau khi side effect đã được ghi trong map,
            // phản hồi mạng bị ngắt trong lúc trả body.
            response.setSocketPolicy(
                    SocketPolicy.DISCONNECT_DURING_RESPONSE_BODY);
        }

        return response;
    }
}
```

Một bài kiểm thử tích hợp với cùng `HttpClient`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class PaymentIdempotencyWireTest {
    @Test
    void oneBusinessEffectEvenIfRequestIsRepeated()
            throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            var provider = new IdempotentChargeDispatcher();
            server.setDispatcher(provider);
            server.start();

            String stableKey = "pay-ORD-42-operation-1";
            String stableBody = """
                    {"merchantOrderId":"ORD-42",
                     "amountMinor":129000,"currency":"VND"}
                    """;

            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(2))
                    .build();

            HttpRequest request = HttpRequest.newBuilder(
                    server.url("/v1/charges").uri())
                    .header("Idempotency-Key", stableKey)
                    .header("Content-Type", "application/json")
                    .timeout(Duration.ofSeconds(3))
                    .POST(HttpRequest.BodyPublishers.ofString(stableBody))
                    .build();

            // Lần đầu có thể ném IOException hoặc trả body bị cắt,
            // tùy transport/framing. Không khẳng định HTTP success
            // cho đến khi parser/body validation hoàn tất.
            try {
                HttpResponse<String> first = client.send(
                        request, HttpResponse.BodyHandlers.ofString());
                // Kết quả lần đầu vẫn phải được adapter kiểm tra schema.
                // Không assert exact body ở fault boundary này.
            } catch (java.io.IOException expectedAmbiguity) {
                // Trong application: persist UNKNOWN, không DECLINED.
            }

            HttpResponse<String> retry = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

            assertEquals(201, retry.statusCode());
            assertTrue(retry.body().contains("CH-9001"));
            assertEquals(1, provider.effectsCommitted());
            assertTrue(provider.requestsReceived() >= 2);
        }
    }
}
```

**Giới hạn của bài test:** `DISCONNECT_DURING_RESPONSE_BODY` được dùng để tạo tình huống response không hoàn chỉnh. Không được giả định socket luôn đứt tại đúng byte offset hoặc JDK sẽ luôn ném một exception giống nhau trên mọi OS/transport; body có thể bị cắt và parser mới phát hiện. Một HTTP client cũng có thể thực hiện retry transport trong những điều kiện riêng. Assertion đáng tin nhất là **provider commit một logical effect**, và client không coi body hỏng là xác nhận đã thu tiền.

Trong test này, fake server cố tình chỉ dedupe theo key; production provider còn phải từ chối **same key + different payload**, bảo đảm atomic dedupe khi hai requests đồng thời, và duy trì kết quả đủ lâu. Thêm test cho payload fingerprint conflict và concurrency.

### 17.3. Test crash windows quanh hai transactions

| Điểm fault | Điều phải chứng minh |
| --- | --- |
| Lỗi trước local COMMIT | Không có Order, Operation hoặc Outbox nào công bố |
| Crash ngay sau COMMIT trước poll | Outbox READY vẫn tồn tại; worker khác lấy được |
| Crash sau claim trước HTTP | Lease hết hạn; job được phục hồi |
| Crash sau provider commit trước response | Local UNKNOWN; provider lookup hoặc retry cùng key không duplicate |
| Crash sau HTTP 201 trước TX B | Worker mới khôi phục và cập nhật thành công, không charge mới |
| TX B update Order fail | Operation và Job update cũng rollback, không lệch bảng |
| Lease hết hạn, worker A response về muộn | Fencing chặn worker A ghi đè trạng thái do worker B |
| Hai workers gửi cùng key do lease race | Provider chỉ tạo một effect; local state hội tụ |
| Outbox READY nhưng service restart nhiều lần | Không mất job, không tạo new operation ID |
| Retry same key nhưng amount khác | Conflict/quarantine, không gửi hai charge amounts |
| Provider idempotency retention hết khi UNKNOWN | Không POST tự động; chuyển manual review |
| Provider trả 202 kèm operation ID | PENDING/WAITING, không mark Paid |
| Provider 422 terminal decline có mã hợp lệ | DECLINED_FINAL, không gọi lại charge |
| Provider 409 key in-flight | Lookup/poll theo contract, không tạo key mới |
| Provider 503 sau khi đã commit charge | UNKNOWN, không suy ra chưa thu |
| Callback success đến trước HTTP 202 | Terminal SUCCEEDED không bị hạ thành PENDING |
| Callback success gửi hai lần cùng event ID | Inbox dedupe, fulfillment chỉ một lần |
| Events pending/success đến đảo thứ tự | Không rollback SUCCEEDED thành PENDING |
| Refund saga timeout | Refund UNKNOWN riêng; không gửi refund key mới mù |
| Outbox record thuộc tenant khác | Không gửi qua provider account sai |
| Worker bị cancel giữa body | Release stream, pool slot và lease recovery |
| Hết disk/quota hoặc DB unavailable | Không mất intent; cảnh báo outbox backlog |

### 17.4. Assert trạng thái nghiệp vụ, không chỉ HTTP status

Ví dụ một test cần assert đầy đủ:

```text
GIVEN order + outbound intent đã COMMIT
AND provider "charges once, then loses response"
WHEN dispatcher executes and sees UNKNOWN
THEN:
  payment state = UNKNOWN
  order status = PAYMENT_PENDING
  outbox status = WAITING_RECONCILIATION or safe retry state
  stable idempotency key unchanged
  provider effects count = 1
WHEN reconciliation confirms charge CH-9001
THEN:
  payment state = SUCCEEDED
  order status = PAID
  outbox terminalized
  provider effects count STILL = 1
  no duplicate fulfillment event
```

Test trên nên sử dụng một integration scenario có database thật và fake HTTP provider; mỗi bước kiểm tra kết quả **sau commit**, không chỉ nhìn object Java trước flush.

### 17.5. Kiểm thử observability và backpressure

Ngoài correctness, chứng minh:
- Tăng số jobs READY khi provider ngừng phản hồi không tạo vô hạn threads/HTTP connections.
- Reaper xử lý expired leases mà không lặp vô hạn khi deadline hết.
- Retry có jitter và giới hạn số attempts/time; `429 Retry-After` được xử lý đúng.
- Không in raw authorization, card details hoặc idempotency key vào error logs.
- Poller có thể xử lý một job thành công mới sau một job timeout (pool không bị kẹt).
- Các UNKNOWN operations quá SLA phát alert và đưa vào manual review.
- Worker shutdown không làm mất durable intent và không giữ DB transaction mở qua HTTP.

Một transaction-safe outbox chỉ bảo đảm **không mất ý định**; test end-to-end mới chứng minh business effect không bị lặp và trạng thái cuối được đối soát đúng.


## 18. Case study: cửa hàng tạo đơn, thu tiền và giữ hàng khi mạng bất thường

Giả sử ứng dụng bán vé có workflow:

1. Lưu đơn `ORDER-2026-0042` ở local PostgreSQL.
2. Gửi HTTP POST để charge 1.290.000 VND.
3. Giữ 2 ghế ở hệ thống kho chỗ ngồi.
4. Trả kết quả cho khách hàng và mở quyền tải vé.

Yêu cầu nghiệp vụ: **không thu tiền hai lần**, **không phát vé khi chưa có payment success**, **không giữ ghế vô hạn**, và có thể điều tra mọi giao dịch ở trạng thái UNKNOWN.

### Thiết kế dễ sai

```java
@Transactional
void purchaseTicket(TicketRequest r) {
    orders.save(r);
    paymentClient.charge(r);    // Remote side effect.
    seatsClient.reserve(r);     // Another remote side effect.
    orders.markCompleted(r);
}
```

Một tình huống thực tế:

```text
12:00:00 DB insert order (uncommitted)
12:00:01 Provider charge succeeds (CH-9001)
12:00:02 Seat reservation times out
12:00:03 @Transactional rolls back local order
12:00:10 Customer retries POST purchase
12:00:11 New request charges again (CH-9002)
```

Từ góc nhìn khách hàng: không thấy vé, nhưng bị thu hai lần. Một HTTP timeout không nói seat reservation đã thất bại; ghế cũng có thể đã bị giữ, tạo thêm bất nhất.

### Thiết kế bền vững bằng state machine

Chọn một `ticketPurchaseOperationId` ổn định theo client command và tenant. Một local transaction tạo Order, PaymentOperation và Outbox job `REQUEST_CHARGE`. Giao diện trả `202 Accepted` với operation ID, hoặc hiển thị PENDING nếu hệ thống có luồng chờ. Không phát vé khi payment chưa được xác nhận.

Sau đó:

```mermaid
sequenceDiagram
    participant C as Customer
    participant A as Ticket API
    participant DB as Local DB
    participant W as Worker
    participant P as Payment Provider
    participant S as Seat Service
    C->>A: POST /purchases, Client-Command-ID
    A->>DB: TX: Order PENDING + payment op + outbox
    DB-->>A: COMMIT
    A-->>C: 202 + operation ID
    W->>DB: Claim outbox lease
    W->>P: POST charge, stable Idempotency-Key
    P--xW: 201 response lost
    W->>DB: Record UNKNOWN / schedule reconciliation
    W->>P: Lookup by operation / idempotency key
    P-->>W: Charge CH-9001 SUCCEEDED
    W->>DB: TX: Payment SUCCEEDED, Order PAYMENT_CONFIRMED
    W->>S: Reserve seats, stable reservation key
    S-->>W: Reservation confirmed
    W->>DB: TX: Order TICKET_READY + outbox fulfillment event
    C->>A: GET /purchases/{operationId}
    A-->>C: TICKET_READY
```

Nếu Seat Service thất bại dứt khoát sau payment success, Saga quyết định retry seat với deadline hay khởi tạo **refund operation** riêng. Nếu seat reservation UNKNOWN, **tra cứu trước**; không tự hủy ghế hoặc refund ngay mà không biết ghế đã được giữ hay chưa.

### Mô tả kết quả ở API cho caller

```json
{
  "purchaseOperationId": "a0a93b83-6d16-4e35-8e9b-d17266431fe2",
  "orderId": "ORDER-2026-0042",
  "state": "PAYMENT_RECONCILIATION",
  "completed": false,
  "payment": {
    "outcome": "UNKNOWN",
    "providerChargeId": null
  },
  "seatReservation": {
    "state": "NOT_STARTED"
  },
  "messageCode": "PROCESSING_PENDING_CONFIRMATION"
}
```

Lưu ý: `UNKNOWN` không có nghĩa `payment.failed`. Giao diện không nên đặt nút “Thanh toán lại bằng giao dịch mới” khi operation hiện tại còn chưa rõ; nếu muốn cho phép thao tác này, cần policy điều phối có cơ chế chặn duplicate charge/kiểm tra trạng thái provider và hiển thị rõ rủi ro.

### Tính đúng đắn theo dòng thời gian

| Điểm lỗi | Cách workflow mới phản ứng |
| --- | --- |
| DB transaction đầu thất bại | Không có Order/Outbox; caller nhận failure, chưa HTTP charge |
| DB commit xong worker bị kill | Outbox READY tồn tại; worker khác gửi khi khởi động lại |
| Payment POST đã thu nhưng response mất | UNKNOWN, lookup/retry cùng stable key theo contract |
| Callback SUCCEEDED đến ngay sau timeout | Inbox cập nhật local, reconciliation thấy terminal state và dừng |
| Hai workers cùng POST do lease expiry | Provider dedupe cùng payment key, không có CH-9002 |
| Seat service trả 503 sau charge success | Retry bounded hoặc compensation flow, không xóa Payment success |
| Refund HTTP timeout | Refund UNKNOWN riêng, lookup, không gửi key mới |
| Caller gửi lại CreatePurchase cùng command ID | Trả về operation hiện có hoặc conflict payload, không tạo đơn mới |
| User mở trang trạng thái giữa processing | Trả PENDING/UNKNOWN trung thực, không tự tuyên bố FAILED |
| Provider account token hết hạn | Dừng dispatch, cảnh báo/quản lý credentials; không đổi merchant account |

### Câu hỏi tự kiểm tra

1. Vì sao `@Transactional` trên phương thức có HTTP POST không làm HTTP rollback khi SQL rollback?
2. Thứ tự “DB trước HTTP” có loại bỏ mọi failure window không?
3. Vì sao timeout sau khi gửi body không chứng minh provider chưa xử lý?
4. Trong Outbox, những rows nào phải được ghi chung một local transaction?
5. `@TransactionalEventListener(AFTER_COMMIT)` có thay durable outbox không? Tại sao?
6. HTTP POST có trở thành idempotent chỉ vì client gửi header `Idempotency-Key` bất kỳ không?
7. Stable idempotency key và attempt ID khác nhau ở đâu?
8. Vì sao cùng key nhưng amount khác phải được phát hiện?
9. `FOR UPDATE SKIP LOCKED` giúp gì, và không giúp gì?
10. Tại sao hết lease cần fencing khi response cũ tới muộn?
11. Cần làm gì nếu provider success nhưng transaction ghi PAID cục bộ thất bại?
12. Một response `202 Accepted` từ provider có được đánh dấu Payment SUCCEEDED không?
13. Khi provider lookup ngay sau timeout trả 404, vì sao không nên khẳng định chưa charge?
14. Hết retry budget có nghĩa Payment DECLINED_FINAL không?
15. Tại sao cần phân biệt state của outbound job và state nghiệp vụ của payment?
16. Callback có thể tới trước response POST không? Làm sao tránh hạ SUCCEEDED về PENDING?
17. Inbox dedupe theo event ID đã đủ chống hai charge khác nhau cùng order chưa?
18. Có được ack webhook trước local DB COMMIT không?
19. Tại sao refund không phải rollback nguyên tử của charge?
20. Khi seat reservation UNKNOWN, có nên phát lệnh reserve mới với key mới ngay không?
21. Vì sao Saga compensation cũng cần outbox/idempotency/reconciliation?
22. `Mono.timeout` của WebClient có chứng minh provider đã hủy charge sau timeout không?
23. Khi app dùng JPA/JDBC, tại sao không nên chạy DB blocking trên Netty event loop?
24. Nếu idempotency key retention đã hết và trạng thái vẫn UNKNOWN, nên làm gì?
25. Ba loại metric nào giúp phát hiện outbox bị nghẽn nhưng HTTP healthcheck vẫn xanh?
26. Một test response thất lạc phải assert điều gì bên phía provider fake?
27. Nếu caller retry cùng client command ID nhưng payload khác, xử lý ra sao?
28. Có được forward Bearer token khi provider HTTP 302 sang host không được duyệt không?
29. Khi một attempt 502 xảy ra sau server commit, retry tầng gateway + adapter + worker có gây gì?
30. Điều kiện nào để một order được publish là PAID/TICKET_READY?

**Gợi ý:** (1) DB manager không điều khiển remote provider. (2) Không, crash giữa commit và gửi. (3) Response có thể mất sau effect. (4) Domain/order + operation + outbound intent. (5) Không, memory event có thể mất sau commit. (6) Không, provider phải có dedupe contract. (7) Operation key giữ nguyên, attempt ID thay mỗi lần gửi. (8) Ngăn payload drift và duplicate amount. (9) Chặn claim đồng thời, không chặn double send sau lease expiry. (10) Worker cũ không còn quyền update local state. (11) Reconcile/retry cùng operation, không charge mới. (12) Không, vẫn pending. (13) Eventual consistency. (14) Không, vẫn UNKNOWN nếu chưa có bằng chứng. (15) Delivery khác business completion. (16) Có; CAS/monotonic state transitions. (17) Không, cần domain/provider reference unique. (18) Không. (19) Refund là effect mới. (20) Không, lookup hoặc dùng cùng key theo contract. (21) Compensation cũng có failure windows. (22) Không. (23) Blocking event loop làm nghẽn request/reactive threads. (24) Manual review/provider reconciliation, không auto POST. (25) Ready job age, UNKNOWN age, expired lease count. (26) Dedupe effects count=1 dù HTTP requests >=2. (27) Conflict, không tạo operation mới. (28) Không. (29) Retry amplification và remote load. (30) Có authoritative payment success và workflow fulfillment đã commit các bước cần thiết.

## 19. Checklist triển khai và tài liệu tham khảo

### Checklist kiến trúc và dữ liệu

- [ ] Định nghĩa rõ business operation ID, idempotency key scope và identity của caller/tenant/provider account.
- [ ] Không gọi HTTP side effect trong cùng DB transaction rồi kỳ vọng rollback được.
- [ ] Ghi Order/Operation/Outbox trong **một local DB COMMIT**; rollback một row phải rollback toàn bộ.
- [ ] Có unique constraints cho duplicate client commands, logical payments, outbox event và provider charge reference.
- [ ] Dùng immutable provider payload + fingerprint để ngăn retry cùng key khác amount/currency.
- [ ] Phân biệt state của đơn, payment và job; không lấy `DONE` của delivery làm `SUCCEEDED` nghiệp vụ.
- [ ] Phân biệt `SUCCEEDED`, `DECLINED_FINAL`, `ACCEPTED_PENDING` và `UNKNOWN`.
- [ ] Không suy UNKNOWN thành final failure chỉ vì timeout, 502, 503 hoặc retry budget hết.
- [ ] Không đánh dấu payment thành công chỉ vì HTTP 2xx, đặc biệt response 202.
- [ ] Worker claim bằng lease ngắn và DB transaction ngắn; không giữ row lock khi HTTP chạy.
- [ ] Có lease recovery, fencing token và state compare-and-set để chặn late/stale writes.
- [ ] Ghi job state và payment/order state **cùng transaction** khi xử lý một outcome.
- [ ] Đảm bảo HTTP replays cùng idempotency key và payload, đồng thời biết provider TTL/dedup semantics.
- [ ] Không giả định `FOR UPDATE SKIP LOCKED` hoặc broker partitioning tự loại bỏ duplicate HTTP sends.
- [ ] Với status UNKNOWN, tra cứu bằng provider reference/key, webhook hoặc settlement report; có manual review path.
- [ ] Không coi lookup 404 ngay sau POST timeout là proof chưa có hiệu ứng khi provider eventual consistent.
- [ ] Kiểm tra callback HMAC/timestamp/account/correlation trước khi ghi; inbox và domain update cùng transaction.
- [ ] Chặn callback duplicate và out-of-order; không hạ terminal success thành pending.
- [ ] Nếu có Saga, định nghĩa step order, timeouts, compensation operation ID và fail/manual-review paths.
- [ ] Refund/cancel/release inventory đều là side effects mới với idempotency và reconciliation riêng.

### Checklist HTTP, vận hành và kiểm thử

- [ ] Có provider-specific RestClient/WebClient/JDK HttpClient đã cấu hình HTTPS, trust, proxy, redirects, auth và approved host.
- [ ] Limit connect/pool/first-byte/read/absolute deadline, retry budget, HTTP error-body bytes và codec buffers.
- [ ] Không để HTTP adapter và gateway tự retry nhân với worker attempts mà không có một owner rõ.
- [ ] Respect `Retry-After` với 429/503, backoff+jitter và connection pool quotas.
- [ ] Cùng logical operation dùng một stable key kể cả khi app restart, lease expiry và network reset.
- [ ] Ghi provider reference, error code, attempt count, next reconcile time và audit mà không lưu secrets.
- [ ] Partition data/queue/credentials theo tenant/provider account; không gửi authorization qua redirect lạ.
- [ ] Có metrics oldest READY age, lease expiry, UNKNOWN age, reconciliation success, duplicate effects và DLQ.
- [ ] Có cleanup/retention cho DONE/DEAD_LETTER nhưng không xóa UNKNOWN chưa giải quyết.
- [ ] Test transaction rollback, crash sau commit, crash sau HTTP effect, lost response, timeout, 202 pending và 422 terminal.
- [ ] Test duplicate commands, same-key-different-payload, provider dedupe concurrent, lease stale fencing và callback out of order.
- [ ] Test reconciliation có NOT_FOUND trong consistency window, idempotency TTL expired và manual review.
- [ ] Test HTTP failure cleanup: close streams/connection, release buffers, restore worker capacity, không DB lock kéo dài.
- [ ] Với workflow tài chính/quyền truy cập, có audit/quy trình xử lý sự cố và khả năng đối soát thủ công trước launch.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — idempotent HTTP methods, POST, 2xx/4xx/5xx, 202 và Retry-After.
- [IETF HTTPAPI — Idempotency-Key Header draft](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/) — thiết kế header idempotency; kiểm tra trạng thái tài liệu và hợp đồng provider thực tế.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) — typed error responses, không biến transport error thành business outcome.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html) — local transactions, propagation, proxy behavior và transaction boundaries.
- [Spring Framework — RestClient](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — HTTP request/response handling và callback `exchange`.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — reactive HTTP, status mapping, cancellation và body handling.
- [Spring Framework — TransactionalOperator](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html) — programmatic/reactive local transaction boundary.
- [PostgreSQL — SELECT / SKIP LOCKED](https://www.postgresql.org/docs/current/sql-select.html) — row locking và `FOR UPDATE SKIP LOCKED`.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html) — transaction visibility/isolation và concurrency.
- [Microservices.io — Transactional Outbox Pattern](https://microservices.io/patterns/data/transactional-outbox.html) — durable local write + outbound event và at-least-once delivery.
- [Microservices.io — Idempotent Consumer Pattern](https://microservices.io/patterns/communication-style/idempotent-consumer.html) — duplicate message handling/inbox.
- [Microservices.io — Saga Pattern](https://microservices.io/patterns/data/saga.html) — choreography/orchestration và compensating transactions.
- [Oracle Java — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — JDK HTTP client connection reuse và request execution.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — timeout, pool limits và network lifecycle.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/#mockwebserver) — HTTP fault simulation và kiểm thử response bị mất.
- [OWASP — Server-Side Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) — outbound destination/redirect safeguards.
