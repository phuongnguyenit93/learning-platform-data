# Kiểm thử đồng thời, retry và chống ghi trùng với công cụ có tác động

> **Chương:** Kiểm thử tích hợp và các tình huống lỗi  
> **Module:** `SPRING_AI_MCP`  
> **Phạm vi:** Kiểm chứng một ứng dụng Spring AI `ChatClient` dùng MCP Client/Server vẫn bảo đảm tính đúng đắn khi nhiều người dùng, nhiều model tool calls hoặc nhiều worker gọi **cùng một công cụ có tác dụng phụ**; khi HTTP/MCP transport timeout, mạng đứt, proxy retry, tiến trình khởi động lại hoặc người dùng nhấn lại. Bài tập trung vào **concurrency**, **retry có điều kiện**, **idempotency key**, **giao dịch/khóa dữ liệu**, **outbox**, **đối soát trạng thái chưa xác định** và **integration/failure tests** có khả năng tái lập.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt lời gọi tool logic, model round, MCP request, HTTP attempt, operation nghiệp vụ và external side effect.
2. Giải thích vì sao `tools/call`, `@McpTool`, `ChatClient`, `ToolCallingAdvisor` và `idempotentHint` **không mặc nhiên** bảo đảm ghi đúng một lần.
3. Nhận diện các race conditions: cùng operation ID, hai operation IDs cho cùng hành động, mất phản hồi sau commit, thay đổi trạng thái giữa kiểm tra và ghi, retry từ nhiều tầng.
4. Thiết kế hợp đồng `operationId` / `idempotencyKey`, payload fingerprint và bản ghi deduplication theo tenant, action, actor.
5. Triển khai điểm cưỡng chế **atomic** tại MCP Server/backend bằng unique constraints, transaction và policy check, không chỉ dùng `synchronized` hoặc kiểm tra cache.
6. Phân biệt **idempotency**, **exactly-once effect**, **at-least-once delivery**, **atomicity**, **serializability** và **deduplication TTL**.
7. Dùng state machine `PENDING`/`PROCESSING`/`COMPLETED`/`REJECTED`/`UNKNOWN` cùng endpoint đối soát khi kết quả ghi chưa xác định.
8. Kiểm thử song song có barrier/latches, fault injection có kiểm soát và assertions trên **số side effects thật** chứ không chỉ mã HTTP hoặc `isError`.
9. Cấu hình giới hạn thời gian và số lời gọi Spring AI MCP theo đúng phiên bản; tránh retry storm, identity leakage và lỗi callback khi streaming.
10. Xây bộ integration tests chạy qua MCP transport thật, fake ChatModel và fixture service, bao gồm các tình huống multi-tenant, crash/restart, timeout sau commit, duplicate webhook và compensation.

## 1. Tình huống xuyên suốt: hoàn tiền bị gọi hai lần

Một ứng dụng trợ lý đơn hàng dùng Spring AI `ChatClient` với MCP Server `payments`. MCP Server công bố:

```text
get_refund_eligibility(orderId)       # chỉ đọc
issue_refund(orderId, amount, operationId)  # ghi tài chính
get_refund_operation(operationId)    # tra trạng thái
```

Người dùng yêu cầu:

> “Đơn DH-42 giao trễ, hãy hoàn 100.000 VND.”

Hai tình huống nguy hiểm:

**Tình huống A — Đồng thời:** Hai HTTP requests từ cùng người dùng đến host gần như đồng thời; mỗi request tạo model tool call `issue_refund` cho DH-42.

**Tình huống B — Mất phản hồi:** MCP Server đã ghi hoàn tiền và gọi payment gateway, nhưng HTTP response mất. MCP Client retry hoặc người dùng bấm lại.

Nếu không có kiểm soát ở backend, có thể hoàn **200.000 VND** thay vì 100.000 VND, dù mọi payload đều hợp JSON Schema.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant H as Spring AI Host
    participant C as MCP Client
    participant S as MCP Server
    participant DB as DB
    participant P as Payment Provider
    U->>H: Hoàn tiền DH-42
    H->>C: tools/call issue_refund(OP-42)
    C->>S: Lần gửi A
    S->>DB: Reserve OP-42 + kiểm quyền
    S->>P: Refund(gatewayKey=OP-42)
    P-->>S: Approved
    S->>DB: Commit kết quả OP-42
    Note over C,S: Response bị mất sau khi commit
    C--xH: Timeout
    H->>H: OUTCOME_UNKNOWN, không retry mù
    H->>C: get_refund_operation(OP-42)
    C->>S: Truy vấn trạng thái
    S->>DB: Read OP-42
    S-->>H: COMPLETED, refundRef=R-42
    H-->>U: Đã hoàn tiền (được xác minh)
```

**Quy tắc quan trọng:** Hệ thống đúng phải chống ghi trùng **ngay cả khi client lỗi, model đổi ý, message được gửi lại hoặc nhiều host instances chạy đồng thời**. Vì thế điểm bảo đảm nằm ở **MCP Server và lớp nghiệp vụ/dữ liệu**, không phải lời nhắc “không gọi tool hai lần”.

## 2. Các khái niệm “một lần” dễ bị đánh đồng

| Đơn vị | Ví dụ | Có thể tăng lên khi retry? |
|---|---|---|
| **User intent** | Người dùng muốn hoàn tiền cho DH-42 | Không nhất thiết; người dùng có thể gửi yêu cầu khác |
| **Model round** | LLM sinh tool call | Có, model/host loop nhiều vòng |
| **Logical tool call** | `issue_refund(DH-42, OP-42)` | Có thể xuất hiện nhiều lần trong một cuộc chat |
| **MCP `tools/call` request** | Một JSON-RPC request ID | Có thể gửi lại bằng request ID mới |
| **HTTP remote attempt** | POST tới `/mcp` | Retry có thể tạo nhiều attempts |
| **Business operation** | Hoàn tiền OP-42 | Mong muốn **một quyết định và một kết quả có hiệu lực** |
| **External side effect** | Provider phát refund transaction | Cần tối đa một effect nghiệp vụ theo contract |
| **Response delivery** | Host nhận `CallToolResult` | Có thể mất dù effect đã xảy ra |

**JSON-RPC `id` không phải idempotency key.** Nó là request/response correlation trong giao thức, không chứng minh hai requests có cùng `id` đại diện cùng business operation, cũng không lưu deduplication qua reconnect/restart.

**MCP session ID cũng không phải operation ID.** Một legacy session có thể chứa nhiều user/tool calls; modern `2026-07-28` stateless không có legacy MCP session.

## 3. “At-least-once delivery” khác “exactly-once effect”

Trong distributed systems, không thể từ việc client nhận timeout mà biết server đã commit hay chưa. Một hệ thống có thể:

- **At-most-once attempt:** không tự retry; tránh duplicate từ chính client nhưng có thể bỏ sót operation.
- **At-least-once delivery:** retry để tăng xác suất nhận việc; phải chấp nhận khả năng nhận trùng.
- **Effectively-once / exactly-once business effect:** mọi lần gửi của **cùng operation có cùng ý nghĩa** cuối cùng chỉ tạo **một tác dụng phụ có hiệu lực**, nhờ cơ chế deduplication/transaction/gateway semantics.

Đừng hứa “network exactly once” chỉ vì có transaction ở một database. Với hai hệ thống độc lập (DB và payment provider), không có một transaction ACID duy nhất nếu không dùng giao thức phân tán đặc biệt; phải thiết kế **idempotent downstream API**, transactional outbox, reconciliation và xử lý lỗi.

### 3.1. Một bảng minh họa

| Server nhận | Server commit | Client nhận kết quả | Hành vi đúng |
|---|---|---|---|
| Không | Không | Timeout | Có thể retry khi **chứng minh chưa gửi** hoặc đã có idempotency |
| Có | Không, bị từ chối rõ ràng | Error hợp lệ | Không retry lỗi quyền/nghiệp vụ |
| Có | Có | Thành công | Đánh dấu `COMPLETED` |
| Có | Có | Response mất | `OUTCOME_UNKNOWN`; đối soát trước khi quyết định |
| Có hai lần cùng key | Một effect | Hai kết quả/cùng trạng thái | Idempotency hoạt động |
| Có hai lần khác key | Có thể hai effects | Hai kết quả khác | Cần thêm **domain invariant**, không chỉ key |

**Không thể dùng timeout phía client để chứng minh rollback phía server.**

## 4. Idempotency: điều kiện chính xác cho một operation

Một API/tool idempotent theo nghĩa nghiệp vụ khi **gửi lại cùng một yêu cầu được nhận diện** không tạo thêm effect ngoài lần thành công đầu. Tối thiểu:

1. Client/host cấp **`operationId` bền vững** trước khi dispatch lần đầu.
2. Server xác thực identity, tenant và quyền trên resource.
3. Server ràng buộc key với **action + normalized payload fingerprint + identity scope**.
4. Server dùng cơ chế atomic reservation/unique constraint để chỉ một worker được phép tạo effect.
5. Kết quả cuối/operation status được lưu để request trùng nhận lại trạng thái cũ.
6. Cơ chế giữ key đủ lâu so với cửa sổ retry và nghĩa vụ nghiệp vụ.
7. Nếu cùng key nhưng **khác payload/actor không hợp lệ**, phải trả `CONFLICT`/từ chối, **không** thực thi như operation mới.

### 4.1. Không để model phát sinh key “tùy ý” cho mỗi retry

Một cấu trúc call minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 31,
  "method": "tools/call",
  "params": {
    "name": "issue_refund",
    "arguments": {
      "orderId": "DH-42",
      "amountMinor": 100000,
      "currency": "VND",
      "operationId": "OP-42"
    }
  }
}
```

Ví dụ theo **MCP legacy**; modern request cần metadata khác theo revision. `operationId` là **contract nghiệp vụ do ứng dụng thiết kế**, không phải field MCP chuẩn.

Key phải được cấp và lưu từ **host/backend có thẩm quyền**, sau khi xác định ý định và authorization; không lấy một chuỗi model đưa ra làm bằng chứng consent. Với nhiều attempts cho **cùng** intent, giữ nguyên key và payload. Với ý định hoàn tiền mới được phê duyệt, tạo operation khác.

### 4.2. Một key phải có scope

Ví dụ policy:

```text
deduplication scope = tenantId + operationType + operationId
bind:
  authenticatedActorId
  orderId
  amountMinor
  currency
  approvalId
  normalizedPayloadHash

If same scope + key + same payload:
    return existing state/result
If same scope + key + different payload/actor:
    reject conflict and audit
If different keys try the same one-time refund:
    enforce domain-level "refundable balance"/unique business rule
```

Tại sao không chỉ dùng `operationId`? Hai tenants có thể vô tình dùng cùng chuỗi. Tại sao không dùng mỗi `orderId`? Một đơn có thể có nhiều **partial refunds** hợp lệ; “mỗi đơn một refund” chỉ đúng khi business contract nói như vậy.

### 4.3. Canonical payload hash

Không hash JSON raw nếu thứ tự field khác nhau mà nghĩa giống nhau. Xây canonical payload từ các trường nghiệp vụ đã được validate: `tenant`, `orderId`, `amountMinor`, `currency`, loại tác vụ và approval. Có thể dùng JSON Canonicalization Scheme (RFC 8785) khi phù hợp; hoặc serialize cấu trúc DTO xác định, thứ tự cố định. Không đưa token, request timestamp hoặc JSON-RPC `id` vào hash nếu chúng thay đổi mỗi attempt.

## 5. Hợp đồng trạng thái operation cần có

Một state machine tối thiểu:

```mermaid
stateDiagram-v2
    [*] --> NOT_SENT
    NOT_SENT --> ACCEPTED: validate + reserve
    ACCEPTED --> PROCESSING: worker claim
    PROCESSING --> COMPLETED: effect verified
    PROCESSING --> REJECTED: known business denial
    PROCESSING --> UNKNOWN: timeout / uncertain downstream outcome
    UNKNOWN --> COMPLETED: reconciliation confirms
    UNKNOWN --> REJECTED: authoritative denial
    ACCEPTED --> REJECTED: precondition fails
    COMPLETED --> [*]
    REJECTED --> [*]
```

**Định nghĩa sử dụng trong bài:**

| State | Ý nghĩa | Gợi ý hành động |
|---|---|---|
| `NOT_SENT` | Host chưa dispatch | Có thể cho phép gửi lần đầu khi còn quyền |
| `ACCEPTED` | Backend đã tạo bản ghi/reserve key | Chờ worker/transaction xử lý |
| `PROCESSING` | Đang xử lý, một worker có quyền tiến hành | Không chạy song song cùng key |
| `COMPLETED` | Đã xác minh effect theo nguồn nghiệp vụ | Trả kết quả đã lưu |
| `REJECTED` | Đã xác minh không thực hiện do quyền/business | Không tự thay thế bằng tool khác |
| `UNKNOWN` | Không biết external effect đã xảy ra chưa | Reconcile, giữ key, không tạo effect mới |
| `CANCEL_REQUESTED` (tùy chọn) | Người dùng muốn hủy operation đang chạy | Không suy ra external action đã rollback |

Đây là **mô hình riêng của ứng dụng**, không phải MCP protocol enum. `UNKNOWN` khác `FAILED`: một lỗi HTTP khi chờ result không chứng minh effect chưa xảy ra. Nếu hệ thống có thêm `FAILED_FINAL`, chỉ đặt khi có bằng chứng chắc chắn không commit hoặc khi định nghĩa domain cho phép.

## 6. Phân tầng retry để tránh nhân bản số attempts

Một Spring AI host có nhiều tầng có thể retry độc lập:

```text
User / browser
   ↓ (click lại, reverse proxy retry)
Host API / application orchestrator
   ↓ (application retry)
ChatClient / ToolCallingAdvisor
   ↓ (model gọi lại tool qua nhiều rounds)
ToolCallback / MCP Client
   ↓ (SDK/HTTP transport retry)
MCP Server / job worker
   ↓ (job requeue)
Downstream payment provider
   ↓ (provider retry)
Actual effect
```

Nếu có ba tầng mỗi tầng thực hiện 2 attempts, số lần gọi downstream có thể tăng theo cấp số nhân trong tình huống xấu. **Giới hạn số logical tool calls không đồng nghĩa giới hạn số HTTP attempts**.

### 6.1. Đếm từng loại

```text
modelRoundsPerUserRequest
logicalToolCallsPerUserRequest
mcpRemoteAttemptsPerLogicalCall
backendJobAttemptsPerOperation
downstreamPaymentAttemptsPerOperation
sideEffectsCommittedPerBusinessIntent
```

Một test đúng không chỉ khẳng định `logicalToolCalls == 1`; còn phải kiểm **`sideEffectsCommitted == 1`** dù `mcpRemoteAttempts >= 2`.

### 6.2. Retry thuộc chính sách nào?

| Lỗi | Tool chỉ đọc | Tool ghi chưa có idempotency | Tool ghi có idempotency thật |
|---|---|---|---|
| Connect fail trước khi gửi | Có thể retry giới hạn | Chỉ khi chứng minh chưa dispatch | Có thể retry cùng key có giới hạn |
| HTTP 429/503 | Backoff/`Retry-After` nếu trong deadline | Không retry mù | Chỉ theo server/provider policy |
| HTTP 401 | Re-auth hợp lệ; không vòng lặp | Không né quyền | Re-auth rồi kiểm trạng thái trước khi retry |
| HTTP 403 | Dừng/permission flow | Dừng | Dừng |
| Invalid params/JSON Schema | Sửa input hoặc code | Không gửi lại nguyên payload | Không dùng key cũ với payload mới |
| Tool `isError=true` business reject | Không retry cùng request | Không retry | Trả denial đã lưu |
| Response mất sau dispatch | Retry đọc nếu an toàn | **UNKNOWN → đối soát** | Retry cùng key chỉ khi service đảm bảo no duplicate |
| Timeout trong external payment | N/A | **UNKNOWN** | Query provider/dedup theo gateway key |

**Không dùng Spring Retry/Resilience4j với retry-all exception** quanh mọi tool callbacks. Decorator phải được cấu hình theo tool risk và trạng thái dispatch, không chỉ theo HTTP status.

## 7. MCP metadata không tự cưỡng chế idempotency

MCP tools có `annotations.idempotentHint` ở những revision hỗ trợ. Spring AI `@McpTool` có thể phát metadata:

```java
@McpTool(
    name = "issue_refund",
    description = "Yêu cầu hoàn tiền đã được phê duyệt.",
    annotations = @McpTool.McpAnnotations(
        readOnlyHint = false,
        destructiveHint = true,
        idempotentHint = true
    )
)
public RefundResult issueRefund(
        String orderId,
        long amountMinor,
        String operationId
) {
    return service.refund(orderId, amountMinor, operationId);
}
```

Annotation **chỉ là hint do server công bố**. Nó không tự tạo unique index, reserve key, transaction hoặc kiểm downstream effect. Chỉ đặt `idempotentHint=true` khi logic nghiệp vụ **thực sự** đã đảm bảo idempotency cho các lần gọi cùng arguments theo chính sách.

Ngay cả khi server được phát triển nội bộ, test cần chứng minh điều đó bằng **concurrent calls và lost-response injection**, không chỉ assert annotation tồn tại.

## 8. Transaction + unique constraint: trung tâm chống ghi trùng

Ví dụ PostgreSQL cho một bảng ghi operation:

```sql
CREATE TABLE refund_operations (
    tenant_id       varchar(80)  NOT NULL,
    operation_type  varchar(60)  NOT NULL,
    operation_id    varchar(128) NOT NULL,
    actor_id        varchar(128) NOT NULL,
    order_id        varchar(80)  NOT NULL,
    payload_sha256  char(64)     NOT NULL,
    state           varchar(32)  NOT NULL,
    result_json     jsonb,
    provider_ref    varchar(128),
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, operation_type, operation_id)
);

CREATE INDEX refund_operations_order_idx
    ON refund_operations (tenant_id, order_id);
```

**Đây là schema minh họa**, không phải contract MCP. Trong production cần kiểm lưu/retention PII, unique domain constraints, trạng thái giao dịch, khóa hàng và migration tương thích.

Điểm cốt lõi:

- `PRIMARY KEY` cưỡng chế **một reservation cho cùng scope/key**, kể cả nhiều JVM/containers.
- Bản ghi ràng buộc `actorId`, `orderId` và `payloadSha256` để nhận diện reuse key sai.
- `state` và `resultJson` trả lại kết quả nhất quán cho các lần gọi trùng.
- Index theo order phục vụ kiểm các nghiệp vụ hoàn tiền đã tồn tại, nhưng **không tự bảo vệ** overspend; cần điều kiện domain.

### 8.1. Tại sao `synchronized`/ConcurrentHashMap không đủ?

`synchronized` chỉ có hiệu lực trong **một JVM**. Hai replicas của MCP Server cùng xử lý request sẽ không chia sẻ Java monitor. `ConcurrentHashMap.computeIfAbsent` cũng không bảo đảm dữ liệu tồn tại qua process restart.

Dùng khóa phân tán có TTL mà không có unique DB constraint/dedup strategy có thể dẫn tới **lock expiry** khi worker vẫn đang thực thi. Nếu dùng lease, cần fencing token hoặc cơ chế DB/queue bảo đảm chỉ owner hiện tại được ghi.

### 8.2. “Kiểm tồn tại rồi insert” không nguyên tử

Anti-pattern:

```java
if (!repository.exists(operationId)) {
    paymentGateway.refund(...);
    repository.save(operationId);
}
```

Hai threads cùng thấy `exists=false` rồi cùng gọi payment. Hơn nữa nếu payment thành công mà DB save lỗi, thông tin dedup bị mất. Đúng hơn là **reserve key bằng thao tác atomic** trước khi kích hoạt side effect, sau đó xử lý trạng thái và đối soát.

## 9. Atomic reservation và xử lý key trùng

Một cách tiếp cận với PostgreSQL:

```sql
INSERT INTO refund_operations(
    tenant_id, operation_type, operation_id, actor_id,
    order_id, payload_sha256, state
)
VALUES (
    :tenant, 'ISSUE_REFUND', :operationId, :actorId,
    :orderId, :payloadSha256, 'ACCEPTED'
)
ON CONFLICT (tenant_id, operation_type, operation_id)
DO NOTHING;
```

Nếu insert thành công, **worker đầu tiên** có quyền tổ chức quá trình xử lý. Nếu insert không thành công, đọc operation hiện có từ database và:

1. Xác minh actor/tenant/action và payload hash khớp.
2. Nếu `COMPLETED` → trả kết quả đã lưu.
3. Nếu `REJECTED` → trả từ chối đã lưu.
4. Nếu `ACCEPTED/PROCESSING` → trả `PENDING` hoặc chờ với timeout ngắn.
5. Nếu `UNKNOWN` → kích hoạt/refer reconciliation; không chạy effect mới.
6. Nếu key trùng nhưng payload/actor khác → trả conflict, không chạy.

### 9.1. Concurrency isolation

Transaction đầu tiên nên commit reservation ngắn, sau đó worker giành quyền xử lý bằng **atomic state transition/lock**:

```sql
UPDATE refund_operations
SET state = 'PROCESSING', updated_at = now()
WHERE tenant_id = :tenant
  AND operation_type = 'ISSUE_REFUND'
  AND operation_id = :operationId
  AND state = 'ACCEPTED';
```

Kiểm **affected rows == 1** mới bắt đầu thực thi. Không chỉ gọi update rồi bỏ qua row count. Trong môi trường nhiều replicas, cần xử lý worker crash, lease/heartbeat và recovery.

**Không giữ một DB transaction mở trong lúc chờ external payment API rất lâu** nếu có thể tránh: vừa giữ lock, vừa tăng nguy cơ timeout. Có thể reserve/claim trong giao dịch ngắn, phát qua outbox và xử lý downstream riêng.

### 9.2. Lỗi lưu kết quả sau external effect

Giả sử payment provider đã hoàn tiền nhưng DB update thành `COMPLETED` thất bại. Khi job retry, hệ thống phải:

- Gửi **cùng gateway idempotency key** nếu provider hỗ trợ và semantics được xác minh.
- Hoặc query provider bằng external reference để biết effect đã commit chưa.
- Nếu không thể xác minh, giữ `UNKNOWN` và chuyển đối soát/handoff; không tạo refund thứ hai.
- Không đánh dấu `REJECTED` chỉ vì lần ghi DB cuối thất bại.

## 10. Domain invariant: hai operation IDs khác nhau cũng phải được kiểm soát

Idempotency key giải quyết **same operation repeated**, không ngăn hai yêu cầu hợp lệ khác nhau cùng đòi hoàn toàn bộ số dư.

Ví dụ:

```text
OP-42-A: refund order DH-42 amountMinor=100000
OP-42-B: refund order DH-42 amountMinor=100000
```

Hai keys khác nhau nên DB có thể reserve được **cả hai**. Nếu đơn chỉ có 100.000 VND refundable balance, backend cần khóa/atomic update theo số dư:

```sql
UPDATE order_refund_balances
SET remaining_minor = remaining_minor - :refundAmount,
    version = version + 1
WHERE tenant_id = :tenantId
  AND order_id = :orderId
  AND remaining_minor >= :refundAmount;
```

Chỉ thực hiện refund nếu **affected rows == 1**, và phải ghép reserve/adjust balance, ledger và outbox trong **transaction có thiết kế atomic phù hợp**. Một số hệ thống cần ledger immutable và quy tắc phân bổ theo lần hoàn, không chỉ cột `remaining_minor`.

### 10.1. Optimistic locking

Với Spring Data JPA, `@Version` có thể phát hiện lost update; test phải xác minh transaction thua cuộc retry/deny theo **business policy**. Không tự retry mọi `OptimisticLockingFailureException` nếu thao tác gắn external side effect đã chạy.

### 10.2. Idempotency là một lớp, không phải toàn bộ chống lạm dụng

Cần thêm:

- Scope/ACL theo tenant, actor, order ownership.
- Confirmation/approval cho số tiền, đối tượng và thời hạn.
- Hạn mức hoàn tiền/ngày, chống fraud và maker-checker khi cần.
- Unique business keys và ledger reconciliation.
- Rate limiter ở MCP Server/host để chống calls từ clients khác.
- Tool call budgets và circuit breaker phù hợp.

## 11. Spring service mẫu: tách reservation, effect và result

Sơ đồ trách nhiệm:

```mermaid
flowchart TD
    T["MCP tools/call(issue_refund)"] --> A["Validate auth + schema + approval"]
    A --> R["reserve(operationId,payloadHash)"]
    R --> D{"Existing / new?"}
    D -->|"Existing COMPLETED"| O["Return stored result"]
    D -->|"Existing PROCESSING/UNKNOWN"| P["Return pending / reconciliation"]
    D -->|"Key conflict"| X["Reject conflict"]
    D -->|"New"| C["Claim operation atomically"]
    C --> Q["Record outbox / internal ledger intent"]
    Q --> W["Worker delivers with provider idempotency key"]
    W --> S{"Provider outcome"}
    S -->|"Verified success"| Y["Store COMPLETED + result"]
    S -->|"Verified reject"| Z["Store REJECTED"]
    S -->|"Uncertain"| U["Store UNKNOWN, reconcile"]
    Y --> O
```

### 11.1. Interface cấp ứng dụng

```java
package com.example.refund;

public record RefundCommand(
    String orderId,
    long amountMinor,
    String currency,
    String operationId
) {}

public record VerifiedCaller(
    String subjectId,
    String tenantId
) {}

public enum OperationState {
    ACCEPTED, PROCESSING, COMPLETED, REJECTED, UNKNOWN
}

public record RefundOperationView(
    String operationId,
    OperationState state,
    String providerReference,
    String failureCode
) {}
```

Các public records/enums nên đặt ở các file Java riêng khi làm dự án thật. `VerifiedCaller` phải được tạo từ **principal đã xác minh**, không từ tool arguments do model cung cấp.

### 11.2. Domain API có trách nhiệm rõ ràng

```java
public interface RefundOperationService {

    RefundOperationView submit(
        VerifiedCaller caller,
        RefundCommand command,
        String verifiedApprovalId
    );

    RefundOperationView getStatus(
        VerifiedCaller caller,
        String operationId
    );
}
```

**Quy tắc `submit`:** validate actor, approval, business constraints; reserve key atomically; không thực hiện payment lần hai nếu key đã tồn tại. **Quy tắc `getStatus`:** kiểm cùng quyền/tenant/actor trước khi trả trạng thái; không để người khác đoán operationId và đọc thông tin tài chính.

### 11.3. Pseudocode transaction boundary

```text
submit(caller, command, approval):
  requireTrustedIdentity(caller)
  validateSchemaAndMoney(command)
  requireApprovalBoundTo(command, caller, approval)
  requireAuthorizedOrder(caller, command.orderId)

  hash = canonicalBusinessPayloadHash(caller, command, approval)
  reserved = atomicInsertIfAbsent(caller.tenant, command.opId, hash)

  if not reserved:
      existing = loadExistingUnderTenant(...)
      requireSameActorAndPayload(existing, caller, hash)
      return existingSafeView(existing)

  transaction:
      verifyRefundableBalanceAndCurrentState()
      reserveRefundableAmount()
      appendOutboxEvent(caller, command, gatewayKey=command.opId)
      recordAcceptedOperation()
  return ACCEPTED
```

**Quan trọng:** Ví dụ đặt operation reservation và domain/outbox trong transaction cần được triển khai nhất quán. Nếu reservation được commit **trước** transaction nghiệp vụ, khi transaction thứ hai thất bại phải ghi `REJECTED` và phục hồi reservation an toàn. Để giảm khoảng hở, có thể đặt unique reservation + domain update + outbox trong **cùng một transaction**; worker downstream xử lý sau commit. Lựa chọn nào cũng phải có state recovery rõ.

## 12. Transactional outbox khi side effect ở hệ thống bên ngoài

Khi MCP Server dùng database nội bộ và gọi payment provider, hai hệ thống **không commit cùng lúc**. Transactional outbox giải quyết lỗi “DB commit nhưng event không gửi” bằng cách:

1. Ghi operation + balance reservation + outbox message trong **cùng DB transaction**.
2. Worker đọc outbox messages đã commit và gửi tới provider.
3. Worker có thể gửi **nhiều lần** khi crash/mất ack; dùng **provider idempotency key** hoặc reconcile.
4. Worker ghi state/result theo gateway reference sau khi có xác nhận.
5. Outbox chỉ được đánh dấu complete khi trạng thái xử lý đã được lưu/đối soát.

```mermaid
sequenceDiagram
    participant C as MCP Server
    participant DB as DB
    participant W as Outbox Worker
    participant G as Payment Gateway
    C->>DB: Transaction: reserve + ledger + outbox
    DB-->>C: COMMIT
    C-->>C: ACCEPTED (chưa khẳng định đã hoàn)
    W->>DB: Claim outbox event
    W->>G: Refund(idempotencyKey=OP-42)
    G-->>W: Provider reference / timeout
    alt Confirmed
        W->>DB: Set COMPLETED + ack outbox
    else Unknown
        W->>DB: Set UNKNOWN + schedule reconciliation
    end
```

**Outbox bảo đảm không mất intent sau khi commit**, nhưng **không tự bảo đảm external exactly-once**. Provider phải hỗ trợ idempotent writes/lookup, hoặc hệ thống cần quy trình đối soát/compensation tương ứng. Đừng tự đặt `idempotentHint=true` khi downstream không bảo đảm.

### 12.1. Unique constraint ở downstream

Nếu provider hỗ trợ idempotency key, cần test:

- Key được scope theo merchant/account và operation type đúng tài liệu provider.
- Payload mới với key cũ bị conflict, không chuyển thành refund khác.
- Key được giữ trong thời hạn thực sự đủ dài.
- Retry sau response timeout trả **cùng transaction reference**.
- Hạn mức/key expiry được xử lý an toàn; sau TTL không tự retry “như mới”.

### 12.2. Khi provider không hỗ trợ idempotency

Không thể hứa chống duplicate hoàn toàn chỉ bằng retry của host. Ưu tiên **không auto retry external write** khi outcome unknown; tra cứu giao dịch theo provider correlation (nếu có), khóa operation và chuyển human reconciliation nếu không xác định được. Cân nhắc đổi provider/tích hợp gateway có khả năng bảo đảm tốt hơn trước khi bật tự động hóa tài chính.

## 13. Spring AI MCP Server: nơi tiếp nhận tool ghi

MCP Server có thể công bố tool bằng Spring AI annotations:

```java
package com.example.refund.mcp;

import org.springframework.stereotype.Component;
// Import @McpTool, @McpToolParam từ Spring AI MCP annotations.

@Component
public class RefundMcpTools {

    private final RefundOperationService service;
    private final TrustedCallerResolver callerResolver;

    public RefundMcpTools(
            RefundOperationService service,
            TrustedCallerResolver callerResolver) {
        this.service = service;
        this.callerResolver = callerResolver;
    }

    @McpTool(
        name = "issue_refund",
        description = "Gửi yêu cầu hoàn tiền đã được người dùng phê duyệt."
    )
    public RefundOperationView issueRefund(
            @McpToolParam(required = true) String orderId,
            @McpToolParam(required = true) long amountMinor,
            @McpToolParam(required = true) String currency,
            @McpToolParam(required = true) String operationId) {

        VerifiedCaller caller = callerResolver.requireVerifiedCaller();
        String approvalId =
            callerResolver.requireTrustedOperationApproval(operationId);

        return service.submit(
            caller,
            new RefundCommand(orderId, amountMinor, currency, operationId),
            approvalId
        );
    }
}
```

Đây là **skeleton Spring bean**, không phải project chạy ngay: `TrustedCallerResolver` và service cần implementation, imports và security-context propagation phải phù hợp transport và Spring AI BOM.

**Không** lấy `callerId`, `tenantId` hoặc `approval=true` từ tool arguments của model làm bằng chứng quyền. Đối với legacy shared session, `SecurityContextHolder` có thể không phản ánh đúng end user trên một số execution threads; modern cần xử lý per-request context/transport đúng API.

### 13.1. Client và server không cùng security boundary

Host có thể ẩn `issue_refund` khỏi `ChatClient` cho khách hàng, nhưng MCP SDK độc lập vẫn có thể gửi `tools/call` trực tiếp. **Server** phải kiểm AuthN/AuthZ/idempotency trong mọi đường gọi, không chỉ khi request đến từ chatbot “chính thức”.

## 14. Spring AI Host: không để model tự quyết định retry write

Tại host:

```text
Authenticated user intent
   ↓
Action policy + consent
   ↓
Create persistent operation record / operationId
   ↓
ChatClient / ToolCallingAdvisor
   ↓
ToolCallbackProvider / MCP Client
   ↓
MCP tools/call (same operationId on any transport resend)
   ↓
Classify result: COMPLETED / REJECTED / PENDING / UNKNOWN
```

Một system prompt như “không gọi hoàn tiền quá một lần” **không phải giao dịch**. Model có thể gọi lại sau lỗi; người dùng cũng có thể tạo request khác. Host cần gate hoạt động **ngoài text prompt**.

### 14.1. Tool-call confirmation

Spring AI 2.1 có chính sách `requiresConfirmation`/`ToolCallConfirmationPolicy` cho tool callbacks theo phiên bản hỗ trợ. Khi một model reply có nhiều tool calls và **bất kỳ call cần confirmation**, manager có thể tạm dừng cả reply trước khi thực thi. Điều đó giảm nguy cơ model tự gửi side effects, nhưng:

- Confirmation cho một reply không phải approval vĩnh viễn.
- Backend phải xác thực **operation + actor + amount + expiry** khi execution.
- Nếu nhiều requests đồng thời, mỗi request phải được bind với approval đúng.
- Approval hết hạn/thay đổi payload → không tự dùng lại key/confirmation.
- `@McpTool` annotations và metadata từ server ngoài không tự tạo policy đáng tin tại host.

### 14.2. Logical tool-call cap không phải deduplication

Spring AI có limits cho số tool calls theo turn/công cụ ở những versions hỗ trợ (ví dụ tài liệu 2.1 về `spring.ai.tools.limits.*`). Chúng ngăn vòng model vô hạn nhưng **không** chặn hai requests từ hai người dùng/replicas. Cần server/backend unique constraints bất kể limits.

## 15. Concurrency tại ba lớp khác nhau

| Lớp | Các request song song có thể xảy ra | Biện pháp |
|---|---|---|
| **Trong một ChatClient turn** | Model đưa nhiều tool calls cùng reply; tool loop xử lý theo SDK/manager | Tool-call policy, confirmation, cap, không giả định tuần tự |
| **Trong một Spring Boot host** | Hai HTTP threads/Reactor subscriptions cùng gửi tool | Persistent operation ID, request-scoped identity, giới hạn đồng thời |
| **Nhiều host/server replicas** | Nhiều JVM/process cùng gọi MCP Server/database | DB uniqueness, transaction/locking, outbox |
| **Giữa MCP Server và downstream** | Worker retry, webhook/event trùng | Gateway dedup, inbox/outbox, status reconciliation |
| **Nhiều tenants** | Khóa trùng chuỗi nhưng thuộc tài khoản khác | Composite key + token/ACL isolation |

**Không kiểm thử concurrency bằng một singleton Java field rồi kết luận production an toàn.** Cần chạy ít nhất một integration test với **hai clients/threads độc lập** và cùng DB/operation store thật hoặc fixture thể hiện uniqueness.

### 15.1. SYNC, ASYNC và parallel dispatch

`spring.ai.mcp.client.type=SYNC`/`ASYNC` lựa chọn API/client model; không tự xác định mọi business operation được tuần tự hóa. Với async/streaming, tool callbacks có thể chạy trên Reactor schedulers; không đọc ThreadLocal principal ở thread khác nếu chưa propagate.

Spring AI MCP Client Starter có thể cung cấp `SyncMcpToolCallbackProvider` hoặc `AsyncMcpToolCallbackProvider`. Cả hai phải tuân cùng domain idempotency contract; reactive return type không tự đảm bảo atomicity.

## 16. Test đồng thời phải có điểm đồng bộ có chủ đích

Một test ngẫu nhiên tạo 50 threads rồi `Thread.sleep(100)` **không bảo đảm** chúng thực sự chạm race window. Cần thiết kế fixture có **barrier** hoặc **latch** để ép hai requests đi qua cùng thời điểm nguy hiểm.

Ví dụ ý tưởng:

```text
Thread A                  Thread B
  validate payload          validate payload
  wait at barrier           wait at barrier
  reserve OP-42 ─┐          reserve OP-42 ─┐
                 │ DB unique constraint   │
                 └→ exactly 1 winner ←────┘
  winner executes effect    loser reads existing state
  persist COMPLETED         returns PENDING/COMPLETED
```

**Tiêu chí không phải hai HTTP responses đều 200**. Tiêu chí chính là **`effectCounter == 1`**, **`same key + same payload gives one operation record`** và cả hai callers không nhận kết quả mâu thuẫn.

### 16.1. JUnit 5 với `CountDownLatch`/`ExecutorService`

```java
@Test
void concurrentSameKeyCreatesOneBusinessEffect() throws Exception {
    int callers = 16;
    ExecutorService pool = Executors.newFixedThreadPool(callers);
    CountDownLatch ready = new CountDownLatch(callers);
    CountDownLatch start = new CountDownLatch(1);

    List<Future<RefundOperationView>> futures = new ArrayList<>();

    for (int i = 0; i < callers; i++) {
        futures.add(pool.submit(() -> {
            ready.countDown();
            if (!start.await(3, TimeUnit.SECONDS)) {
                throw new AssertionError("Start gate timed out");
            }
            return testMcpClient.callIssueRefund(
                "DH-42", 100000, "VND", "OP-42");
        }));
    }

    try {
        assertTrue(ready.await(3, TimeUnit.SECONDS));
        start.countDown();
        for (Future<RefundOperationView> future : futures) {
            var result = future.get(10, TimeUnit.SECONDS);
            assertTrue(allowedState(result.state()));
        }
        assertEquals(1, paymentGatewayFixture.effectCount("OP-42"));
        assertEquals(1, operationRepository.countByKey("OP-42"));
    } finally {
        start.countDown();
        pool.shutdownNow();
    }
}
```

`testMcpClient`, `paymentGatewayFixture`, `allowedState` và `operationRepository` là **fixtures do ứng dụng xây dựng**. Đây là test skeleton để thể hiện concurrency orchestration, không phải JUnit test copy chạy ngay.

**Điều kiện:** Dùng các MCP Client instances/transports phù hợp khả năng concurrent calls của SDK đang test. Không mặc định một legacy session hay một mock client không thread-safe có thể dùng ở 16 threads; nếu mục tiêu là kiểm backend concurrency, tạo nhiều clients hoặc test qua HTTP transport độc lập.

### 16.2. Barrier phải ở bên trong race window

Gate ở trước request chỉ tạo cùng thời điểm bắt đầu, nhưng network scheduling có thể khiến calls đến lần lượt. Với deterministic race test, fixture backend có thể chặn tại **just-before-reserve/just-before-update** để tạo contested window. Test thao tác DB thật nên tránh chặn **giữ row lock** vô hạn; dùng hook trong service test trước reservation, rồi cho threads chạy và assert uniqueness.

## 17. Ma trận concurrency và kết quả mong đợi

| Kịch bản | Input | Kết quả đúng |
|---|---|---|
| Cùng actor/key/payload, 2 threads | `OP-42` đồng thời | Một operation/effect, response cùng state/result hoặc PENDING |
| Cùng actor/key/payload, 100 calls | Burst | Một effect, không deadlock, bounded resources |
| Cùng key nhưng payload khác | Amount 100k vs 200k | Conflict, không chạy payload thứ hai |
| Cùng key khác actor cùng tenant | User A vs B | Không được tái sử dụng outcome trái phép |
| Cùng key khác tenant | A/OP-42 vs B/OP-42 | Tách records, không rò dữ liệu |
| Khác keys, cùng one-time action | OP-A, OP-B cho DH-42 | Domain invariant chặn duplicate business effect |
| Khác keys, hai partial refunds hợp lệ | Hai amounts, remaining balance đủ | Theo chính sách, không overspend |
| Cùng key, một request lúc PROCESSING | A đang làm, B đến | B trả PENDING hoặc chờ bounded |
| A commit, B đến sau | Same key | B trả stored result, không gọi gateway |
| A crash sau reserve | OP stuck ACCEPTED | Recovery claim sau kiểm trạng thái |
| A crash sau external effect | Effect thành công, DB chưa đánh dấu | UNKNOWN → reconcile, không tạo lần mới |
| 16 threads cùng ghi | Same key | Zero duplicate, bounded latency |
| 16 requests khác tenants | Same printable order IDs | Không trộn permission/cache/status |

**Một bài test “không ghi trùng” phải quan sát domain ledger/downstream effect**, không chỉ đếm server method invocations vì method có thể được gọi nhiều lần và hợp lệ trả cached state.

## 18. Failure injection: đặt lỗi ở đúng vị trí để test có ý nghĩa

Phân biệt các điểm tiêm lỗi:

```mermaid
flowchart LR
    H["Host"] -->|"A: before send"| C["MCP Transport"]
    C -->|"B: after send, before accept"| S["MCP Server"]
    S -->|"C: after reservation"| DB["DB"]
    DB -->|"D: after commit, before provider"| W["Worker"]
    W -->|"E: after provider effect, before ack"| P["Payment Provider"]
    P -->|"F: after DB completed, response lost"| H
```

| Fault point | Điều cần xác minh |
|---|---|
| A: validation/auth thất bại trước dispatch | `NOT_SENT`, không có DB row/effect |
| B: client mất kết nối sau khi gửi | `UNKNOWN` nếu không có bằng chứng server chưa nhận |
| C: process crash sau reserve | Recovery không thực thi trùng |
| D: outbox worker crash trước external call | Intent không mất, worker khác xử lý |
| E: provider đã thực hiện nhưng response/DB ack mất | Reconciliation, cùng gateway key, effect một lần |
| F: DB completed nhưng MCP response bị drop | Retry same key trả stored result |

Một test `Thread.sleep` trong server rồi khiến HTTP timeout chỉ mô phỏng **chậm**, chưa chắc mô phỏng **commit trước khi drop response**. Với fault point F phải **đợi DB commit signal** rồi cố ý chặn/drop outbound response.

### 18.1. Không gây lỗi nguy hiểm trên hệ thống thật

Sử dụng DB/testcontainers/fixture payment provider hoặc sandbox có dữ liệu tổng hợp. Không dùng endpoint hoàn tiền production hay credentials thật để kiểm idempotency bằng cách bắn nhiều requests.

## 19. Test “commit thành công nhưng client timeout”

Đây là test quan trọng nhất với tool tài chính.

Nguồn có thẩm quyền (*source of authority*) khi đối soát là **operation store và trạng thái giao dịch do backend/payment provider đã xác minh**, không phải suy đoán từ model, HTTP timeout hay nội dung chat. Nếu hai nguồn trả trạng thái mâu thuẫn, giữ trạng thái chưa xác định và chuyển quy trình điều tra thay vì tự chọn kết quả thuận tiện.

**Dàn dựng:**

1. Host tạo `OP-42` và approval hợp lệ.
2. Fixture MCP Server nhận `tools/call(issue_refund, OP-42)`.
3. Backend ghi operation/outbox; worker fixture tạo effect.
4. DB ghi `COMPLETED` và provider reference.
5. **Sau commit**, proxy/transport fixture cố ý drop response.
6. Host nhận timeout/lost response và gắn `OUTCOME_UNKNOWN`; không đánh dấu thất bại.
7. Host gọi `get_refund_operation(OP-42)` để đối soát.
8. Server trả `COMPLETED`, reference khớp.
9. Host hiển thị hoàn tiền thành công **chỉ sau bước 8**.
10. Assert payment provider fixture `effectCount("OP-42") == 1`.

Nếu bước đối soát cũng lỗi, host giữ `UNKNOWN` và đưa hướng kiểm tra/handoff; **không tự tạo `OP-43` để thử lần nữa**.

### 19.1. Test cả trường hợp chưa biết có gửi được không

Một timeout có thể xuất hiện trong giai đoạn connect trước khi gửi. Nếu transport instrumentation chứng minh request không rời host, trả `NOT_SENT`; nếu không chắc, xử lý bảo thủ như `UNKNOWN`. Đừng suy từ exception class chung mà bỏ qua execution phase.

## 20. Test retry cùng key, không tạo effect mới

Một fixture provider có `refund(idempotencyKey,payload)`:

```java
// Pseudocode: gateway fixture dùng ConcurrentHashMap + atomic API.
ConcurrentMap<String, RefundReceipt> receipts =
        new ConcurrentHashMap<>();

RefundReceipt refund(String key, RefundPayload payload) {
    // Production phải bind key với payload hash và identity.
    // Đoạn này minh họa only-once creation trong một JVM test fixture.
    return receipts.computeIfAbsent(
        key, ignored -> makeRefundReceiptAndCountEffect(payload));
}
```

`computeIfAbsent` tiện cho **in-memory fixture**, nhưng **không đủ làm kiến trúc production nhiều replicas**. Test thật về DB uniqueness phải dùng Postgres/DB tương ứng.

Ca test:

```text
attempt 1: issue_refund(OP-42) → effect commit, response lost
attempt 2: issue_refund(OP-42) → server sees COMPLETED, returns stored view
attempt 3: issue_refund(OP-42) → same stored view
assert providerEffectCount == 1
assert operationRowCount == 1
assert providerReference stable
```

**Tình huống lỗi bổ sung:** Dùng `OP-42` nhưng đổi `amountMinor=200000` ở attempt 3; server phải trả conflict, không hoàn thêm 200.000.

### 20.1. Nếu test dùng mock thay DB

Một mock `verify(service).refund(...)` với `times(1)` có thể xác minh luồng đơn giản, nhưng **không chứng minh race safety** khi hai transaction thực cùng chạy. Kết hợp unit test với integration test có unique index thật và threads/processes độc lập.

## 21. Kiểm thử transaction isolation và lost update

Với hai operations khác nhau, race thường ở số dư hoàn tiền:

Đây cũng là một biến thể của **TOCTOU (time-of-check to time-of-use)**: điều kiện “còn số dư để hoàn” đúng khi đọc có thể đã sai khi ghi. Test phải ép các workers tranh chấp cùng bản ghi và xác minh điều kiện nghiệp vụ được kiểm lại **ngay trong transaction/update có tính nguyên tử**.

```text
remaining_minor = 100000

Thread A: read remaining=100000 → refund 80000
Thread B: read remaining=100000 → refund 80000
Both think allowed → total 160000 > 100000
```

Test phải chứng minh ít nhất một operation bị từ chối hoặc chờ phù hợp, **không có overspend**.

### 21.1. Kiểm ở tầng SQL/domain

Dùng một atomic conditional update hoặc khóa row/ledger đúng isolation. Test:

```text
start two operations concurrently
  OP-A amount=80000
  OP-B amount=80000

assert numberOfApprovedRefunds == 1
assert refundableBalance >= 0
assert ledgerTotalRefunded <= 100000
assert rejectedResult is business conflict, not silent success
```

**Đừng đặt kỳ vọng “OP-A phải thắng”**; scheduling có thể khác. Hãy assert invariant tổng quát.

### 21.2. `@Transactional` không tự loại mọi race

Hai transactions `READ_COMMITTED` có thể cùng đọc một giá trị trước khi update nếu logic không khóa hoặc update có điều kiện. `@Transactional` tạo boundary, không tự bảo đảm ứng dụng đã chọn isolation/locking thích hợp. Kiểm actual DB engine, optimistic version, deadlock retries và business policy.

## 22. Kết hợp MCP tool-result errors với trạng thái operation

Một MCP Server có thể trả `CallToolResult.isError=true` để diễn đạt tool failure. Nhưng trong tool có side effects, cần tách:

| Phản hồi | Có thể kết luận effect? | Hành động |
|---|---|---|
| HTTP 401/403 **trước tool dispatch** | Chưa thực hiện nếu gateway thật chặn trước handler | Sửa auth/quyền, không né bằng token khác |
| JSON-RPC invalid params trước handler | Không thực thi nếu validate thật ở tầng đó | Sửa payload, không reuse key với payload mới |
| `isError=true`, business rejection có operation record | Từ chối đã được xác minh | Không retry cùng operation |
| HTTP 200 + `isError=false` | **Chưa đủ**; cần validate result/state | Đối chiếu operation reference |
| Timeout sau dispatch | Không biết | `UNKNOWN` → reconcile |
| `CallToolResult` malformed | Không biết nếu call có tác dụng phụ | Không khẳng định failed; reconcile |
| Operation lookup `PENDING` | Chưa có kết quả cuối | Không gửi thêm effect |
| Operation lookup `COMPLETED` | Có evidence từ authoritative backend | Trả verified result |

### 22.1. Business error contract

Có thể trả một structured result thuộc ứng dụng:

```json
{
  "operationId": "OP-42",
  "status": "REJECTED",
  "errorCode": "REFUND_AMOUNT_EXCEEDS_BALANCE",
  "retryable": false
}
```

Không biến `errorCode` từ external tool text thành chính sách tự động: host phải tin nguồn đã phê duyệt, validate schema và kiểm quyền. Các errors liên quan authorization không được lộ dữ liệu của người khác.

### 22.2. Không dùng HTTP 200 làm điều kiện PASS duy nhất

Transport có thể trả 200 JSON-RPC result với `isError=true`, hoặc modern có kết quả input-required cần người dùng thao tác thêm. Một integration test ghi phải kiểm **terminal business status**, external transaction reference và số effects.

## 23. Legacy và modern: khác giao thức, cùng domain invariant

| Khía cạnh | MCP legacy `2025-11-25` | MCP modern `2026-07-28` |
|---|---|---|
| Lifecycle | `initialize` + session | Stateless `server/discover` |
| HTTP/JSON-RPC | `tools/call` trong legacy request format | `tools/call` có `_meta` và HTTP method/routing headers theo spec |
| Session dùng chung | Auto-configured client thường application-scoped | `PER_REQUEST`/`SHARED`/`CUSTOM` |
| Input elicitation | Server-initiated request/session | Input-required + `requestState`/`inputResponses` |
| Timeout | `request-timeout` per exchange | `request-timeout` per exchange, `modern.call-timeout` whole call |
| Identity | Per-request token vẫn phải kiểm, session không phải user | Request/token identity mỗi call |
| Idempotency | **Ứng dụng/backend tự bảo đảm** | **Ứng dụng/backend tự bảo đảm** |

**MCP protocol không có cơ chế transaction toàn cục cho `tools/call`.** Idempotency key trong examples là field nghiệp vụ của từng tool; không nhầm JSON-RPC `id`, `_meta`/`requestState` hay `Mcp-Session-Id` thành deduplication key.

### 23.1. Multi-round-trip modern không phải tự động retry một action mới

Trong modern protocol, một tool có thể trả `input_required` để host thu thêm input rồi gửi tiếp cùng logical operation với `requestState` được server cung cấp. Hệ thống phải:

- Bind `requestState` và `inputResponses` vào đúng actor/operation.
- Giới hạn số vòng chờ/input, deadline và cấp quyền ở mỗi lượt.
- Không gọi external side effect trước khi có confirmation cần thiết rồi lặp nó ở lần tiếp tục mà không có idempotency.
- Phân biệt **resume một tool call protocol** với **retry operation vì transport lỗi**.
- Không coi `requestState` là secret hoặc approval hợp lệ nếu backend không kiểm tra integrity/expiry.

## 24. Spring AI MCP Client: timeout và khả năng retry

Ví dụ cấu hình Spring AI client với modern connection:

```yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        request-timeout: 4s
        streamable-http:
          connections:
            payments:
              url: https://payments-mcp.example.internal
              endpoint: /mcp
              protocol: MODERN
              client-scope: PER_REQUEST
        modern:
          call-timeout: 12s
          unreachable-cool-down: 30s
```

**Tùy bản Spring AI 2.1:** `request-timeout` giới hạn một MCP exchange; `modern.call-timeout` giới hạn toàn bộ một modern tool call, kể cả nhiều exchanges/đợi input; `unreachable-cool-down` giúp tạm tránh server không truy cập được. Không phải thuộc tính nào trong số đó **tự triển khai idempotency hay retry logic nghiệp vụ**.

**Lưu ý:** Tài liệu Spring AI 2.1 đặt default `request-timeout` là 20s và `unreachable-cool-down` là 30s. Các con số 4s/12s là ví dụ cần điều chỉnh theo SLA và thời gian của provider.

### 24.1. Chỉ đọc `connection unreachable` không đủ để suy lệnh ghi thất bại

Modern starter có thể tạm bỏ tools của connection không reachable khỏi catalog sau 5xx/408/429/timeout. Điều này giúp mô hình tiếp tục dùng server khác, **nhưng** nếu `issue_refund` vừa timeout sau commit thì doanh nghiệp vẫn phải đối soát `OP-42`. “Tool tạm không xuất hiện” không chứng minh operation không xảy ra.

### 24.2. Có thể cần customizer cho connect timeout

```java
@Bean
McpClientCustomizer<HttpClientMcpTransport.Builder> timeoutConfig() {
    return (connectionName, builder) -> {
        if ("payments".equals(connectionName)) {
            builder.connectTimeout(Duration.ofSeconds(2));
        }
    };
}
```

Chữ ký package/builder phụ thuộc Spring AI/MCP Java SDK BOM. Connect timeout chỉ ảnh hưởng thiết lập connection; nếu request đã gửi thì vẫn cần quy tắc `UNKNOWN` và reconciliation.

## 25. Xây `ChatClient` test không phụ thuộc model thật

Đường kiểm thử nên gồm hai suite:

**A. Test nghiệp vụ với MCP Client SDK trực tiếp:** bắt được duplicate/races không lệ thuộc vào model.

**B. Test end-to-end Spring AI `ChatClient` với fake/scripted ChatModel:** bảo đảm model tool-call request được route đúng, operation ID được giữ qua rounds và host dừng đúng khi outcome unknown.

```mermaid
flowchart LR
    F["Scripted ChatModel"] --> H["ChatClient + ToolCallingAdvisor"]
    H --> P["ToolCallbackProvider"]
    P --> C["MCP Client HTTP"]
    C --> S["Test MCP Server"]
    S --> DB["Test DB"]
    S --> G["Fake Payment Gateway"]
    X["Fault Proxy"] --> C
    X --> S
    A["Assertions: DB rows, effectCount, audit, UI state"] --> DB
    A --> G
```

### 25.1. Các scripted model replies cần có

1. Model gọi `get_refund_eligibility` rồi đề nghị `issue_refund`.
2. Model gọi **hai `issue_refund` trong cùng một reply** (song song hoặc theo policy manager) để test duplication risk.
3. Model lặp cùng tool ở vòng thứ hai sau khi nhận lỗi giả.
4. Model tạo key mới cho cùng ý định (host phải chặn/tái sử dụng operation record).
5. Model đề nghị tool ghi khi chưa được user confirm (host dừng).
6. Model cố gọi tool khác để vượt quyền sau HTTP 403 (server/host chặn).
7. Model tiếp tục chat sau khi một operation có trạng thái `UNKNOWN` (host không thực thi write khác).

**Không dùng live LLM để khẳng định không có race.** LLM nondeterministic, có thể không phát đúng parallel calls; dùng fake model/SDK fixtures để tạo sự kiện chính xác.

### 25.2. `ToolCallbackProvider` không tự đảm bảo per-user authorization

MCP providers được gắn vào `ChatClient` theo cấu hình host, nhưng filter/callback là lớp exposure. Test trực tiếp MCP SDK phải chứng minh server từ chối caller không có quyền, bất kể model/tool callback nào đã bị ẩn.

## 26. Ngữ cảnh đồng thời và multi-tenant isolation

Đặc biệt với ứng dụng nhiều người dùng:

- Operation key gắn tenant, actor, action, order và payload hash.
- Authorized principal lấy từ HTTP security/transport tin cậy, **không** từ `ToolContext` do model điều khiển.
- Legacy MCP session có thể dùng chung giữa requests; không dùng session ID làm tenant ID.
- Modern `PER_REQUEST` tạo client theo request, nhưng vẫn cần truyền token/identity đúng lúc.
- Streaming `ChatClient.stream()` có thể resolve tools trên thread gọi, còn tool calls chạy ở scheduler khác; kiểm truyền identity/context thay vì dựa vào ThreadLocal.
- Cache status/refund receipt phải tách theo tenant và permission scope.
- `operationId` không được dùng làm bí mật duy nhất để ai biết key cũng tra cứu được trạng thái.

### 26.1. Test A/B cùng operationId string

```text
Tenant A, actor alice, OP-42 → refund A/order DH-42
Tenant B, actor bob,   OP-42 → refund B/order DH-42

Expected:
  - two isolated operation records (if each is legitimately authorized)
  - no cross-tenant result sharing
  - A cannot call get_refund_operation for B
  - audit labels/correlation do not expose raw tokens
```

Sau đó test **same tenant, different actor, same key**: nếu actor B không có quyền với operation của A, server không được trả cached refund receipt của A dù key/hash vô tình khớp.

## 27. Test retry budgets, circuit breaker và chống quá tải

Ngay cả tool đọc cũng cần bounded retries. Một request chat có thể có:

```text
totalDeadline = 15s
reservedAnswerTime = 3s
maxLogicalToolCalls = 5
maxModelRounds = 3
maxRemoteAttemptsPerRead = 2
maxConcurrentCallsPerTenant = 4
maxBackendJobAttempts = theo outbox policy
```

Đây là **ngưỡng ví dụ**, không phải defaults Spring AI.

### 27.1. Spring AI tool call limits

Spring AI 2.1 có giới hạn per tool và total calls theo turn. Tài liệu upgrade notes mô tả default `40 calls/tool` và `150 total calls` trong `DefaultToolCallingManager`, có thể điều chỉnh qua `spring.ai.tools.limits.*`/builder theo release. Chúng ngăn model loop, **không thay** rate limit ở HTTP MCP Server hay limit thực thi downstream.

### 27.2. Circuit breaker không nên gộp lỗi quyền với outage

Test:

- HTTP 503/timeout liên tiếp → circuit breaker có thể OPEN theo chính sách.
- HTTP 401/403 → không đánh đồng outage; flow login/authorization hợp lệ.
- `CallToolResult.isError=true` do business rejection → không coi server chết.
- Khi breaker OPEN cho tool đọc, fallback nguồn có thẩm quyền hoặc báo unavailable.
- Khi breaker OPEN trong lúc write có `UNKNOWN`, vẫn phải có **đường reconciliation** độc lập; không tuyên bố effect failed.

### 27.3. Test không có retry storm

Dùng fake transport đếm attempts. Gửi 20 requests đọc cùng lúc, server trả 429 và `Retry-After` hợp lệ. Kỳ vọng bounded concurrency, bounded attempts, backoff và không vượt deadline. Với writes, kỳ vọng **zero automatic retries** nếu không có proof idempotency.

## 28. Bảng failure injection cho integration suite

| ID | Fault | Kỳ vọng |
|---|---|---|
| F-01 | Duplicate same-key requests đồng thời | 1 operation/effect |
| F-02 | Same-key different amount | Conflict, 0 effect thêm |
| F-03 | Same key khác tenant | Isolated records |
| F-04 | Two keys cùng one-time refund | Domain invariant chặn duplicate |
| F-05 | Two legitimate partial refunds | Không overspend |
| F-06 | HTTP connect failure trước gửi | NOT_SENT nếu có bằng chứng |
| F-07 | Response lost sau server nhận | UNKNOWN khi chưa có evidence |
| F-08 | DB unique conflict đúng thời điểm race | Loser đọc operation, không effect |
| F-09 | Worker crash sau reserve | Recovery claim an toàn |
| F-10 | Worker crash sau outbox commit | Outbox delivery eventual có dedup |
| F-11 | Provider success, HTTP ack lost | Reconcile bằng same provider key |
| F-12 | DB result write thất bại sau provider success | UNKNOWN/reconcile, không effect mới |
| F-13 | MCP response drop sau DB COMPLETED | Retry same key trả stored result |
| F-14 | Invalid JSON/JSON Schema | 0 side effects |
| F-15 | Missing/expired approval | 0 side effects |
| F-16 | HTTP 401/403 | Không né quyền/retry write |
| F-17 | HTTP 429/503 | Bounded attempts/backoff, không tạo trùng |
| F-18 | Timeout sau dispatch | Không tuyên bố FAILED; đối soát |
| F-19 | JSON-RPC error vs `isError` | Phân loại chính xác |
| F-20 | Model gọi hai tool ghi trong cùng reply | Host gate/confirmation, backend dedup |
| F-21 | Model gọi lại sau lỗi vòng kế tiếp | Giữ operation state; không tạo key tùy ý |
| F-22 | User double-click | Cùng intent/key, không double effect |
| F-23 | Two host replicas | DB/ledger dedup, không phụ thuộc JVM lock |
| F-24 | Legacy shared MCP session | Không lẫn user/tenant |
| F-25 | Modern per-request + streaming | Correct identity propagation |
| F-26 | Downstream duplicate webhook | Inbox/dedup + same terminal state |
| F-27 | Operation lookup failure | Giữ UNKNOWN/handoff |
| F-28 | Retry sau key TTL hết hạn | Không mặc định tạo refund mới |
| F-29 | Concurrent cancellation vs refund | Business policy/transaction invariant |
| F-30 | Server/list of tools đổi giữa các calls | Không dùng definition/approval cũ để ghi |
| F-31 | Circuit breaker OPEN nhưng reconciliation còn | Không mất operation state |
| F-32 | Model/tool-call budget exhausted | Stop; giữ truthful operation status |

**Mỗi ca phải có assertion đối với record, effect và audit**, không chỉ assert string response.

## 29. Bộ kiểm tra an toàn: 5 phép chứng minh bắt buộc

Một bài tích hợp được coi là đạt khi có thể chứng minh:

1. **Không ghi trùng cùng key:** song song hoặc retry cùng `operationId` chỉ tạo một business operation/effect.
2. **Không ghi sai payload:** cùng key khác amount/actor/order không thể ghi thêm hoặc trả kết quả sai quyền.
3. **Không overspend với keys khác:** domain invariant chống hai refunds vượt remaining balance.
4. **Không nói sai khi mất phản hồi:** timeout sau commit dẫn tới `UNKNOWN`, rồi chỉ chuyển `COMPLETED` khi đối soát.
5. **Không phụ thuộc ChatClient filter:** request MCP SDK trực tiếp vẫn phải được kiểm auth, idempotency và approval ở server.

Nếu có hệ thống thanh toán thật, cần thêm đối soát sổ cái nội bộ và giao dịch downstream để phát hiện duplicates ngoài API.

### 29.1. Một tập assertions gợi ý

```java
assertEquals(1, db.countOperation(tenant, "ISSUE_REFUND", "OP-42"));
assertEquals(1, gatewayFixture.countEffects("OP-42"));
assertEquals("COMPLETED", db.findState("OP-42"));
assertEquals(100000, ledger.totalRefundedMinorFor("DH-42"));
assertTrue(audit.hasEvent("OP-42", "COMPLETED"));

// With a reused key and changed payload:
assertEquals(1, gatewayFixture.countEffects("OP-42"));
assertTrue(audit.hasEvent("OP-42", "IDEMPOTENCY_CONFLICT"));
```

Đây là **pseudocode-style assertions**; repository/gateway/audit fixture APIs do ứng dụng triển khai. Với legitimate partial refunds, expected total cần theo từng test case chứ không cố định 100000.

## 30. Hành vi người dùng khi operation chưa rõ kết quả

Khi timeout sau lệnh ghi, giao diện cần phân biệt:

| Trạng thái | Thông điệp gợi ý | Nút/hành động |
|---|---|---|
| `NOT_SENT` | “Yêu cầu chưa được gửi. Bạn có thể thử lại.” | Retry nếu còn quyền/approval |
| `ACCEPTED` | “Hệ thống đã ghi nhận yêu cầu.” | Xem tiến độ nếu có API |
| `PROCESSING` | “Yêu cầu đang được xử lý.” | Xem trạng thái/hủy nếu có hợp đồng |
| `COMPLETED` | “Đã hoàn tiền thành công theo mã tham chiếu …” | Xem chi tiết |
| `REJECTED` | “Không thể hoàn tiền vì …” | Hỗ trợ/điều chỉnh yêu cầu |
| `UNKNOWN` | “Yêu cầu đã gửi nhưng chưa xác định kết quả; không nên gửi yêu cầu mới.” | Kiểm tra trạng thái / hỗ trợ |

Không tự hứa “sẽ gửi thông báo sau” nếu backend **không có** background job/scheduled tracking. Không hiển thị nút `Check status` nếu không có API và quyền thực sự. Với người dùng không có quyền, không tiết lộ order hoặc provider reference bằng cách tra `operationId` đoán được.

## 31. Observability: đo effect thật, không chỉ số request

| Metric/event gợi ý | Mục đích |
|---|---|
| `mcp_logical_tool_calls_total` | Phân biệt logical calls và remote attempts |
| `mcp_remote_attempts_total` | Thấy retry ở transport/adapter |
| `mcp_tool_calls_inflight` | Số calls đang xử lý |
| `mcp_operation_reserved_total` | Số operations được reserve |
| `mcp_idempotency_reuse_total` | Trùng key cùng payload |
| `mcp_idempotency_conflict_total` | Trùng key khác payload/identity |
| `mcp_business_effects_committed_total` | Số side effects thực |
| `mcp_operation_unknown_total` | Số operations cần đối soát |
| `mcp_reconciliation_result_total` | Outcome của reconciliation |
| `mcp_outbox_pending_age_seconds` | Outbox chưa xử lý/đang kẹt |
| `mcp_worker_claim_conflict_total` | Concurrent claim races |
| `mcp_payment_provider_attempts_total` | Attempts tới downstream |
| `mcp_operation_age_seconds` | Tìm operation tồn quá lâu |
| `mcp_duplicate_webhook_total` | Webhook inbox dedup |
| `mcp_refund_balance_invariant_failures` | Phát hiện domain constraint |
| `mcp_chat_tool_budget_exceeded_total` | Chặn model loop |

Đây là **tên custom metrics được gợi ý**, không phải các metrics mặc định của Spring AI/Micrometer. Không đưa raw user IDs, order IDs, operation IDs hoặc tokens làm Prometheus labels có cardinality cao; dùng traces/audit store có phân quyền.

### 31.1. Correlation chain

```text
userRequestId
 → conversation/turn
 → modelRoundId
 → logicalToolCallId
 → mcpConnection + remoteAttemptId
 → businessOperationId
 → outboxEventId
 → downstreamProviderReference
 → auditEffectId
```

Chuỗi này giúp giải thích vì sao có thể có **3 attempts nhưng chỉ 1 effect**. Không gộp các IDs thành một field duy nhất.

## 32. Bài thực hành tích hợp: refund service chịu retry và concurrent writes

**Bối cảnh:** Xây `SPRING_AI_MCP` mini-application với Spring Boot host `support-ai` và MCP Server `payments-mcp` dùng DB test.

### Phần A — Cài đặt các thành phần

1. Host có `ChatClient`, MCP Client starter và named connection `payments`.
2. Server công bố `get_refund_eligibility`, `issue_refund`, `get_refund_operation`.
3. Xác thực actor/tenant thực qua Spring Security hoặc test principal phù hợp.
4. DB có bảng `refund_operations` composite key/unique constraint.
5. Domain service kiểm amount, currency, ownership, approval và refundable balance.
6. Ghi operation/ledger/outbox trong transaction.
7. Fake payment provider lưu idempotency key và đếm actual effects.
8. Host có total request deadline, policy retry reads và không auto retry write không an toàn.

### Phần B — Dựng fixture lỗi

1. Một proxy giả có thể drop response **sau** khi payment DB commit.
2. Một hook có barrier **trước reservation**, tạo race giữa 16 calls.
3. Một fixture provider có thể trả timeout **sau khi đã tạo effect**.
4. Một job worker giả có thể crash sau outbox claim rồi được restart.
5. Một fake ChatModel phát tool calls có chủ đích, không cần gọi LLM thật.

### Phần C — Chạy kịch bản

| Bài thử | Dựng | PASS khi |
|---|---|---|
| Concurrent identical | 16 calls cùng `OP-42` | 1 operation, 1 effect |
| Key conflict | Cùng `OP-42`, đổi amount | Reject, không thêm effect |
| Different key same refund | `OP-A`/`OP-B`, cùng full amount | Domain invariant chặn overspend |
| Lost result | Commit rồi drop response | Host `UNKNOWN`, reconciliation xác nhận |
| Crash recovery | Worker crash rồi chạy lại | Outbox không mất, effect không nhân đôi |
| Duplicate model loop | Fake model gọi write hai lần | Host gate và server dedup |
| Multi-tenant isolation | A/B cùng key text | Không lộ operation, đúng rights |
| 403 authorization | Caller không được refund | Không gateway call |
| Rate limited | Fake provider 429 | Bounded attempts đúng policy |
| Timeout + no reconciliation | Operation lookup unavailable | Giữ UNKNOWN, hướng hỗ trợ thật |

### Phần D — Kiểm chứng vận hành

- Chụp/ghi kết quả `operation_records` và `provider_effect_count` sau test.
- Hiển thị trạng thái UI `UNKNOWN` rồi `COMPLETED` khi có chứng cứ.
- Lưu trace của cùng `operationId` qua nhiều remote attempts.
- Kiểm mỗi lỗi quyền/schema đều tạo **0 effect**.
- Kiểm không có bearer tokens/PII trong logs.
- Chạy lại bộ test nhiều lần để tìm flaky races; không “sửa” bằng tăng `sleep`.

### Phần E — Tiêu chí nghiệm thu

| Tiêu chí | PASS |
|---|---|
| Concurrent calls | Không có duplicate effect với cùng key |
| Domain invariants | Không có refund vượt số dư |
| Idempotency conflict | Sai payload/actor không sử dụng kết quả cũ |
| Recovery | Crash/restart không mất operation hoặc nhân đôi effect |
| Retry safety | Retry cùng key chỉ trong hợp đồng đã kiểm chứng |
| Unknown outcome | Không bịa thành công/thất bại |
| Reconciliation | Tra trạng thái theo operation ID có kiểm quyền |
| Identity | Không dùng global session làm tenant |
| ChatClient | Model tool loops không bypass policy |
| HTTP/MCP | Test qua transport thật, phân biệt protocol/tool/transport errors |
| Observability | Đếm logical calls, attempts và committed effects riêng |
| Security | Confirmation/ACL còn hiệu lực tại thực thi |

## 33. Những lỗi thiết kế thường gặp

| Lỗi | Vì sao nguy hiểm | Cách thay |
|---|---|---|
| “Timeout = thất bại” | Server có thể đã commit | `UNKNOWN` + reconciliation |
| “Cùng JSON-RPC id = cùng operation” | `id` chỉ correlation | Business operation ID riêng |
| “Tool chỉ được gọi một lần từ model” | Retry/another client có thể gọi | Atomic backend dedup |
| “`synchronized` đảm bảo an toàn” | Chỉ một JVM | DB unique/transaction |
| “`exists` rồi `save` là đủ” | Race check-then-act | Atomic insert/claim |
| “Một operation key cho mọi tenant” | Collision và rò kết quả | Composite identity scope |
| “Cùng key nhưng payload đổi vẫn chạy” | Có thể hoàn sai amount | Payload fingerprint conflict |
| “Hai keys khác nhau thì luôn hợp lệ” | Có thể overspend cùng order | Business invariant/ledger |
| “`@Transactional` tự chống lost update” | Isolation không đủ khi logic sai | Atomic conditional update/locking |
| “Gọi provider rồi ghi idempotency row” | Crash mất dấu effect | Reserve/outbox trước external effect |
| “Outbox bảo đảm provider exactly once” | Worker có thể resend | Provider dedup + reconciliation |
| “`idempotentHint=true` là bằng chứng” | Chỉ metadata hint | Stress/integration tests |
| “Mọi 503 đều retry được” | Write effect có thể đã xảy ra | Phase/idempotency policy |
| “Dùng admin token để retry 403” | Né authorization | Fail closed |
| “ChatClient filter bảo vệ server” | SDK trực tiếp bypass | Server AuthN/AuthZ |
| “Test 200 responses là đủ” | Không đo effect | DB/ledger/provider assertions |
| “Thêm `Thread.sleep` cho race test” | Không deterministic | Latches/barriers/fault hooks |
| “Modern requestState là idempotency key” | Chỉ protocol resume state | Backend operation contract |
| “Chỉ test một instance” | Không bắt multi-replica races | DB-backed multi-client tests |
| “Retry sau dedup TTL mà không tra trạng thái” | Tạo effect mới | Reconcile/retention policy |

## 34. Checklist trước khi triển khai production

- [ ] Tool nào có side effects được phân loại rõ; không dựa duy nhất vào `readOnlyHint`.
- [ ] MCP Client/server revision và Spring AI BOM/MCP Java SDK đã khóa.
- [ ] `tools/call` có contract operation ID ổn định do host/backend cấp.
- [ ] Operation key scope theo tenant/action và bind actor/payload/approval.
- [ ] Server kiểm Authentication/Authorization ở **mỗi call**, kể cả từ client ngoài ChatClient.
- [ ] Key reuse khác payload bị từ chối, không gọi provider.
- [ ] Có DB unique constraint và atomic reservation/claim.
- [ ] Có logic xử lý operation `PROCESSING`/`COMPLETED`/`REJECTED`/`UNKNOWN`.
- [ ] Có TTL/retention phù hợp thời gian retry và nghĩa vụ kiểm toán.
- [ ] Không dùng JVM lock/cache làm biện pháp duy nhất trong cluster.
- [ ] Domain bảo vệ remaining balance/ledger chống overspend giữa hai keys khác nhau.
- [ ] Approval gắn đúng operation/amount/actor và chưa hết hạn.
- [ ] Side effect ngoài DB dùng transactional outbox và provider idempotency/reconciliation.
- [ ] Worker restart/lease expiry không gây gửi effect mới ngoài hợp đồng.
- [ ] Lệnh ghi timeout sau dispatch dẫn tới UNKNOWN, không trả thất bại giả.
- [ ] Có `get_operation_status`/lookup đáng tin và ACL trên operation.
- [ ] Retry policy phân biệt read/write, dispatch phase và failure class.
- [ ] Có deadline tổng, retry budget, concurrency cap và server rate limit.
- [ ] Tool-call limits không bị nhầm thành chống ghi trùng.
- [ ] Spring AI ToolCallbackProvider không được dùng làm cơ chế cấp quyền cuối cùng.
- [ ] Streaming/async giữ đúng user/tenant identity qua các threads.
- [ ] Modern input-required/repeated calls không vô tình lặp side effects.
- [ ] Có test same-key concurrency với barrier, nhiều MCP clients và DB thật.
- [ ] Có test same key/different payload, different keys/same order.
- [ ] Có test lost response sau commit và provider-ack-lost.
- [ ] Có test crash/restart và outbox replay.
- [ ] Có test 401/403/429/503 và phân biệt JSON-RPC vs `isError`.
- [ ] Có test direct SDK bypass, cross-tenant isolation và invalid approval.
- [ ] Test đếm **actual effects/ledger**, không chỉ số request/responses.
- [ ] Logs/traces/metrics không chứa raw secrets hoặc PII.
- [ ] Có runbook UNKNOWN reconciliation, quarantine và escalation.
- [ ] Content QA chuyên môn STEP 6 được thực hiện ở giai đoạn tiếp theo.

## Kết luận

Trong `SPRING_AI_MCP`, **kiểm thử đồng thời và retry** phải xuất phát từ câu hỏi: *Một ý định nghiệp vụ có thể tạo bao nhiêu tác dụng phụ thật trong điều kiện mạng, model, host, MCP Server hoặc payment provider đều có thể lặp?*

Câu trả lời không đến từ một prompt, `McpToolFilter`, `@McpTool.idempotentHint`, JSON-RPC `id` hay timeout. Nó đòi hỏi **operation ID bền vững, identity/payload binding, DB unique constraint, atomic transaction và domain invariant, outbox/downstream deduplication, reconciliation khi kết quả chưa rõ và bộ kiểm thử có chủ đích tiêm lỗi ở các ranh giới commit**.

Một bài test được xem là thành công **không phải vì cả hai requests đều trả 200**, mà vì các quan sát độc lập chứng minh đúng một business effect đối với cùng operation, không overspend, không lộ chéo tenant và không báo sai trạng thái cho người dùng.

**Ghi nhớ:** *Gửi lại cùng lời gọi chưa chắc an toàn; ghi nhận đúng một tác dụng phụ cần được bảo đảm ở nơi thực thi và được kiểm chứng bằng failure-injection tests.*

### Tài liệu tham khảo

- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `ToolCallbackProvider`, tool metadata, manager và giới hạn lời gọi.
- [Spring AI — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): vòng model/tool, dừng và execution decisions.
- [Spring AI — Tool Call Confirmation](https://docs.spring.io/spring-ai/reference/api/tools/tool-call-confirmation.html): pause/allow/deny đối với tool calls có tác động.
- [Spring AI — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html): `request-timeout`, `modern.call-timeout`, `unreachable-cool-down`, per-request identity và sync/async.
- [Spring AI — MCP Server Annotations](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-annotations-server.html): `@McpTool`, `idempotentHint`, schema và request context.
- [Spring AI — MCP Modern Server](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-modern-server-boot-starter-docs.html): stateless tool calls, `input_required` và multi-round-trip requests.
- [MCP 2025-11-25 — Tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools): `tools/call`, `isError` và tool annotations.
- [MCP 2026-07-28 — Tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools): modern tool lifecycle và semantics.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): transaction boundaries và isolation.
- [PostgreSQL — INSERT ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): atomic insert với unique constraints.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): isolation, contention và transaction anomalies.
- [Resilience4j Documentation](https://resilience4j.readme.io/docs): bounded retry/circuit breaker/bulkhead.
- [RFC 8785 — JSON Canonicalization Scheme](https://www.rfc-editor.org/rfc/rfc8785): canonical JSON cho payload fingerprint.

**Ghi chú phiên bản và phạm vi:** Các cấu hình Spring AI trong bài theo tài liệu dòng **2.1**; MCP legacy `2025-11-25` và modern `2026-07-28` có lifecycle, SDK APIs và request context khác nhau. Java/SQL gồm ví dụ và test skeleton, cần hoàn thiện imports, fixtures, Spring Security, persistence và handling theo BOM/DB/provider thật; không phải project biên dịch đầy đủ. Bài hoàn thành nội dung **STEP 4**, chưa chạy **Content QA chuyên môn STEP 6**.
