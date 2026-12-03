# Chống replay command

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện **replay command**: cùng một ý định/lệnh được thực thi lại trái chính sách qua API, message broker, webhook, job worker hoặc kết nối đã được xác thực.
2. Phân biệt **authentication, integrity, freshness, authorization, idempotency, deduplication và exactly-once processing**; biết lớp nào giải quyết nguy cơ gì.
3. Thiết kế một **command envelope** có danh tính nguồn, scope, operation, idempotency key/command ID, hạn dùng và tham chiếu trạng thái nghiệp vụ.
4. Chọn biện pháp theo threat model: **nonce, timestamp/replay window, sequence number, state machine, unique constraint, conditional update, transactional inbox/outbox, fencing token** và verification chữ ký/MAC.
5. Xử lý request đồng thời, retry sau timeout, worker crash, webhook redelivery, broker rebalancing và external side effects **không gây thực thi trùng ngoài mong muốn**.
6. Cưỡng chế **AuthN/AuthZ tại nơi thực thi**, ràng buộc tenant, actor, tài nguyên và command payload; không cho idempotency key thay bằng chứng quyền.
7. Kiểm thử một command bị phát lại trước/sau thành công, trong lúc đang xử lý, sau khi hết hạn, từ principal khác và qua các kênh khác; ghi ADR và checklist trước triển khai.

## 1. Tình huống: một yêu cầu hợp lệ được thực hiện ba lần

Nền tảng SaaS quản lý thanh toán và tài liệu có API:

```http
POST /api/invoices/inv-901/refund HTTP/1.1
Host: billing.example.invalid
Authorization: Bearer <VALID_ACCESS_TOKEN>
Content-Type: application/json

{"amountMinor":500000,"currency":"VND","reason":"approved"}
```

User có quyền hoàn tiền và server thực hiện thao tác thành công. Nhưng response bị mất vì timeout. Client retry; trong lúc đó một reverse proxy retry vì thấy upstream connection bị ngắt, và worker xử lý sự kiện hoàn tiền lại sau khi broker redeliver.

Nếu mỗi lần nhận command đều gọi provider tạo refund mới, người mua có thể nhận **ba khoản hoàn tiền** trong khi business request chỉ muốn một.

Một kịch bản khác: đối thủ có quyền đọc một request đã ký hợp lệ nhưng không sửa được payload. Họ lưu bản request và **gửi lại chính request đó** nhiều lần. Chữ ký hoặc TLS vẫn có thể hợp lệ, bởi vấn đề không phải nội dung bị sửa mà là **một thông điệp cũ được chấp nhận như lệnh mới**.

Điểm thiết kế cần trả lời:

> **Một command là một ý định nghiệp vụ có danh tính và vòng đời. Khi cùng ý định đến nhiều lần, hệ thống phải nhận ra nó và chỉ tạo các side effects mà chính sách cho phép — kể cả khi có concurrency, retry, crash hoặc kênh giao tiếp thay đổi.**

Đây là nguyên tắc **integrity design**: bảo vệ tính đúng đắn của trạng thái và hậu quả nghiệp vụ, không chỉ bảo vệ byte trên đường truyền.

## 2. Replay là gì? Đừng nhầm với retry hợp lệ

**Replay** xảy ra khi một command, message hoặc bằng chứng ủy quyền cũ được gửi/thực hiện lại. Replay có thể đến từ:

- Đối thủ cố tình phát lại request đã thu thập được.
- SDK/mobile app retry sau timeout hoặc mạng chập chờn.
- Reverse proxy, gateway hoặc client library tự động retry.
- Message broker cung cấp **at-least-once delivery** và redeliver sau crash/rebalance.
- Webhook provider gửi lại notification vì chưa nhận ACK.
- User nhấn nút hai lần, hai tab cùng gửi command hoặc browser refresh.
- Scheduler chạy cùng job do leader failover.
- Event replay/backfill hoặc thao tác phục hồi từ snapshot cũ.
- TLS 1.3 **0-RTT early data** trong tình huống ứng dụng chấp nhận early data có nguy cơ replay.

**Retry không tự là hành vi xấu.** Hệ thống phân tán phải chịu được retry để đảm bảo khả năng phục hồi. Thiết kế tốt cho phép lặp **request của cùng một ý định** mà không nhân đôi side effect, đồng thời cho phép những **ý định mới hợp lệ** được thực hiện bình thường.

### 2.1. Ba câu hỏi khác nhau

| Câu hỏi | Kiểm soát thường dùng | Không tự giải quyết |
| --- | --- | --- |
| Ai gửi command, dữ liệu có bị sửa? | TLS/mTLS, token, chữ ký số, HMAC/MAC | Command đã được dùng trước chưa |
| Command này có còn mới/được phát hợp lệ? | Nonce, timestamp, sequence, expiry, replay cache | Business side effect đã commit chưa |
| Cùng business intent có bị thực thi hai lần không? | Idempotency ledger, state machine, transaction, provider idempotency | Caller có đúng quyền tài nguyên không |

**Không dùng HMAC như bằng chứng chống replay hoàn chỉnh:** một HMAC hợp lệ cũng hợp lệ khi bị gửi lại nguyên văn, trừ khi hệ thống kiểm nonce/timestamp/sequence hoặc trạng thái đã xử lý.

### 2.2. Retry và replay hợp lệ theo nghiệp vụ

Một command `SetDocumentStatus("reviewed")` có thể an toàn hơn khi chạy lại so với `ChargeCard(500000)`. Nhưng không được suy rằng mọi thao tác `PUT` là idempotent, mọi `POST` là không idempotent, hoặc ngược lại: **semantics của handler và side effects thực tế** mới quyết định.

```text
SetBalance(100)       chạy lặp có thể giữ giá trị 100
AddToBalance(100)     chạy lặp có thể cộng nhiều lần
SendWelcomeEmail     chạy lặp có thể gửi nhiều email
ApproveRefund(id)    phải kiểm trạng thái, quyền và side effect provider
IssueAccessGrant     chạy lặp có thể tạo nhiều grant với TTL khác nhau
```

Ngay cả thao tác đặt giá trị có vẻ idempotent cũng có thể phát lại **email, audit notification hoặc webhook** nếu handler không quản lý side effects đồng bộ.

## 3. Threat model của command replay

### 3.1. Tài sản cần bảo vệ

| Tài sản | Replay có thể gây gì? | Business invariant |
| --- | --- | --- |
| Thanh toán/hoàn tiền | Thu/hoàn tiền nhiều lần | Một approved refund intent → tối đa một provider refund |
| Hóa đơn | Tạo nhiều hóa đơn, xuất nhiều bản | Một transaction/event → một logical invoice |
| Tài khoản/quyền | Gia hạn quyền đã thu hồi, tạo grant trùng | Grant chỉ cấp nếu policy/state hiện hành hợp lệ |
| Ký tài liệu | Ký lại sau khi bị hủy hoặc thay version | Chỉ ký version/approval còn hiệu lực |
| Voucher/điểm thưởng | Cộng điểm hoặc redeem nhiều lần | Một entitlement được tiêu thụ tối đa một lần |
| Đặt hàng | Nhân đôi order khi user retry | Một checkout intent → một order |
| Notification | Gửi lặp hoặc spam | Số lần phát theo delivery policy |
| Job/export | Xuất dữ liệu lần nữa sau revoke | Job/permission/resource scope còn hiệu lực |
| Audit/change log | Trùng/thiếu sự kiện hoặc mất khả năng truy vết | Phân biệt attempt, decision và business outcome |

### 3.2. Khả năng đối thủ và giả định

Giả sử đối thủ có thể:

1. Gửi lại HTTP request hợp lệ hoặc một webhook đã từng được provider ký.
2. Đoán hoặc biết `orderId`, `eventId`, `jobId`.
3. Có token của chính mình nhưng không có quyền ở tenant khác.
4. Bị chiếm quyền một workload có thể publish lên một topic nội bộ.
5. Gửi hai request giống nhau đồng thời từ hai kết nối hoặc hai vùng.
6. Cố dùng **cùng idempotency key cho payload khác** để gây nhầm command.
7. Đợi dedup TTL hết rồi gửi lại command cũ.
8. Lợi dụng worker crash **sau side effect nhưng trước ACK**.
9. Lợi dụng role/ACL thay đổi giữa enqueue và execution.

Không giả định attacker cần phá TLS. Một request được bảo vệ bằng TLS và xác thực đúng vẫn có thể tạo **tác dụng sai** nếu server không bảo vệ replay và quyền.

### 3.3. Phân loại các lần phát lại

| Loại | Ví dụ | Câu hỏi thiết kế |
| --- | --- | --- |
| **Exact replay** | Cùng token, body, command ID | Đã thấy/commit command này chưa? |
| **Concurrent duplicate** | Hai request đến trước khi bản đầu commit | Dedup có atomic và unique không? |
| **Delayed replay** | Command cũ sau ngày/tuần | TTL, trạng thái, sequence, business invariant ra sao? |
| **Cross-tenant replay** | Event tenant A được đưa vào context tenant B | Identity/tenant/resource có được bind trong policy? |
| **Cross-operation replay** | Token cho `read` dùng làm `approve` | Audience/action/purpose có được ràng buộc? |
| **Cross-channel replay** | HTTP command được đưa lại qua queue/CLI | Dùng cùng owner policy và logical command ID không? |
| **External duplicate** | Provider đã charge nhưng DB chưa lưu response | Có idempotency ở provider và reconciliation? |
| **Stale authorization** | Command được duyệt trước khi ACL/revoke thay đổi | Cấp quyền ở thời điểm nào, revoke có tác dụng gì? |

## 4. Mô hình command: bản sao byte khác business intent

Một command nên có **identity mang nghĩa nghiệp vụ** thay vì chỉ là một HTTP request tạm thời:

```json
{
  "commandType": "refund.execute.v1",
  "commandId": "cmd-3b7f",
  "idempotencyKey": "idem-9a02",
  "resourceId": "refund-271",
  "amountMinor": 500000,
  "currency": "VND",
  "requestedAt": "2026-12-03T04:00:00Z",
  "expiresAt": "2026-12-03T04:10:00Z"
}
```

Trong hệ thống thật, các thuộc tính như **actor, tenant, workload identity, role và approval** phải lấy từ nguồn đã được xác minh — không chấp nhận chuỗi `tenantId: "tenant-A"` hoặc `role: "admin"` do caller tự ghi làm chứng cứ quyền.

### 4.1. Ba loại ID thường khác nhau

- **Request ID / correlation ID:** nối logs và traces, có thể thay đổi giữa mỗi retry. Không nhất thiết dùng để dedup.
- **Command ID / idempotency key:** định danh **một ý định**; retry cùng ý định cần tái dùng key theo hợp đồng.
- **Resource ID / business operation ID:** định danh đối tượng hoặc nghiệp vụ (`refundId`, `orderId`, `paymentAttemptId`); nên có invariant ở database/provider nếu nghiệp vụ yêu cầu tối đa một hiệu ứng.

Một UUID mới sinh **trong server cho từng retry** không giúp nhận ra hai request vốn là một ý định của client. Ngược lại, dùng cùng key cho hai ý định hợp lệ khác nhau có thể làm mất lệnh thứ hai.

### 4.2. Các trường nào cần bind vào command?

| Thuộc tính | Mục đích | Nguồn/điểm xác minh |
| --- | --- | --- |
| `commandId` / idempotency key | Nhận biết logical intent | Caller/issuer theo protocol; lưu trên server |
| `action` / command type | Không dùng key của action khác | Server route/command handler, validate enum |
| `principal/workload` | Không cross-caller replay | Verified AuthN context |
| `tenantId` / business scope | Không dùng key cho tenant khác | Verified membership/grant + resource owner |
| `resourceId` | Ngăn đánh tráo đối tượng | Server lookup + AuthZ |
| Payload digest | Không reuse key với payload khác | Canonicalization hoặc serialize có hợp đồng |
| Timestamp / expiry | Giới hạn tuổi command hoặc token | Trusted verifier/clock policy |
| Nonce/sequence | Phát hiện đã dùng hoặc thứ tự | Server-owned replay store/sequence policy |
| Policy/grant reference | Xác minh quyền ở thời điểm cần | Issuer và service owner |

**Idempotency key không phải bearer authorization token.** Nó giúp nhóm các request lặp lại, không chứng minh ai được phép thực hiện một operation.

### 4.3. Không nhận “đã xử lý rồi” do client tự khai

Các field `alreadyProcessed`, `approvedByAdmin`, `isDuplicate` hoặc `executorRole` trong JSON request/message chỉ là input. Trạng thái dedup, approval và execution outcome phải đến từ **server-side state đã được bảo vệ** hoặc bằng chứng có thể xác minh.

## 5. Idempotency, deduplication, replay protection và exactly-once

### 5.1. Idempotency ở tầng nghiệp vụ

Một operation **idempotent theo contract** khi lặp cùng một logical request có hậu quả được phép tương đương một lần thực thi (có thể trả lại kết quả trước đó). Không nhất thiết “chỉ chạy một dòng code đúng một lần”; có thể chạy nhiều attempt nhưng **không tạo side effect mới không được phép**.

### 5.2. Deduplication

Dedup dùng một identity như `commandId` để phát hiện message/request đã được xử lý. Nếu chỉ để key trong cache memory của một process, process khác hoặc restart có thể không thấy nó. Với side effect quan trọng, cần nơi lưu **dùng chung, bền vững và kiểm tra atomic**.

### 5.3. Freshness / anti-replay

Freshness có thể dùng timestamp, nonce hoặc sequence để ngăn sử dụng bằng chứng cũ trong thời gian/độ tuổi không được phép. Nhưng một request **mới nhận lần đầu** vẫn có thể tạo side effect trùng nếu client gửi một command ID mới cho business intent cũ.

### 5.4. Exactly-once thường là thuộc tính có phạm vi

“Exactly-once delivery” hoặc “exactly-once processing” từ broker/stream framework thường có **định nghĩa phạm vi cụ thể**, ví dụ các state updates và output records bên trong một engine/transaction boundary. Nó **không tự bảo đảm** một HTTP call đến payment provider hoặc một email ngoài hệ thống chỉ xảy ra một lần.

Hãy phân biệt:

- **At-most-once:** không cố giao lại, có thể mất lệnh.
- **At-least-once:** cố giao đến nơi, có thể giao trùng; consumer phải xử lý duplicate.
- **Effectively-once business outcome:** dù nhiều delivery/attempt, business state được thiết kế để không phát lại hiệu ứng trái phép.

**Không hứa exactly-once end-to-end khi có các hệ thống không chia sẻ cùng một transaction.** Thay vào đó thiết kế idempotency key xuyên suốt, persistent state, outbox/inbox, provider-side dedup và reconciliation.

### 5.5. Invariant kinh doanh quan trọng hơn cache key

Ví dụ một hóa đơn không được refund quá số tiền đã thanh toán. Một API sử dụng idempotency key đúng vẫn có thể cho refund thứ hai với key khác, khiến tổng tiền vượt hạn mức.

Cần đồng thời:

```text
same idempotency key + same canonical command
  → same logical result (không side effect mới)

different key + same invoice/refund eligibility
  → kiểm balance, approval, state và business invariants
```

## 6. Tấn công replay theo timeline

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as Idempotency Store/DB
    participant P as Provider

    C->>A: POST refund + idem-key K
    A->>D: Claim K với scope/payload
    D-->>A: NEW
    A->>P: Execute refund với provider key Kp
    P-->>A: Success
    A->>D: Commit business outcome + result
    A--xC: Response mất vì timeout
    C->>A: Retry cùng key K, cùng command
    A->>D: Lookup K + verify scope/payload
    D-->>A: COMPLETED + result
    A-->>C: Trả lại kết quả logic, không gọi refund mới
```

Đây là **luồng lý tưởng**, cần bổ sung trường hợp provider đã thành công nhưng **API/DB crash trước khi lưu kết quả**. Nếu không có provider-side idempotency hoặc query/reconciliation, không thể suy ra chắc chắn có an toàn để retry external call.

### 6.1. Hai request đồng thời

```text
Request A: SELECT idempotency_key K → chưa thấy
Request B: SELECT idempotency_key K → chưa thấy
Request A: charge()
Request B: charge()
```

Một cặp `SELECT then INSERT` không có constraint/transaction phù hợp có thể tạo race. Cần **unique index/atomic claim hoặc lock** trong nguồn dữ liệu chung, không chỉ cache check.

### 6.2. Worker crash sau side effect

```text
Consumer nhận event E → gọi provider thành công
             ↓
          Worker crash
             ↓
Broker chưa ACK nên redeliver E
             ↓
Consumer xử lý lại E
```

Không thể chữa lỗi này chỉ bằng cách ACK “sớm hơn”: ACK trước khi provider xử lý có thể **mất command** khi worker chết. Cần mô hình outcome state, provider idempotency và reconciliation.

### 6.3. Replay sau khi dữ liệu dedup đã hết hạn

Nếu chỉ lưu key trong 24 giờ nhưng quyền refund còn sống và business state không giới hạn, request phát lại ngày thứ hai có thể tạo refund mới. TTL dedup phải phù hợp **lifetime của khả năng replay và yêu cầu nghiệp vụ**, có invariant vĩnh viễn/long-lived khi cần.

## 7. Chọn cơ chế chống replay theo từng use case

| Use case | Biện pháp chính | Biện pháp bổ sung |
| --- | --- | --- |
| API tạo order | Idempotency key scope actor/tenant + unique record | Business order ID, outcome cache, TTL |
| Payment/refund | Local ledger + provider idempotency | Reconciliation, transaction/outbox, approval state |
| Webhook đã ký | HMAC/signature verification trên raw bytes + timestamp | Event ID dedup bền vững, state/invariants |
| Message broker consumer | Inbox unique message/event ID + transaction | Outbox, retry/DLQ, idempotent handler |
| Job worker nhiều instance | Unique job state/lease/fencing | Grant scope/expiry, conditional transitions |
| Command thay state | Optimistic locking/version | Operation permission, transition policy |
| Device/agent command có thứ tự | Monotonic sequence per device/principal | Signed context, epoch, expiry |
| Signed URL/capability | Scoped short TTL hoặc one-time token | Atomic consume, recipient/action, audit |
| Admin operation | Authorization/approval/state constraints | Command ID, nonce/TTL và audit |
| TLS 1.3 early data | Tắt hoặc từ chối 0-RTT cho mutation nhạy cảm | App idempotency/replay controls |

**Không có “one size fits all”.** Nonce duy nhất sẽ không giải quyết mọi side effect giữa nhiều service; idempotency key không thay được kiểm chữ ký webhook; unique DB row không thay đổi điều kiện quyền.

## 8. Thiết kế Idempotency Ledger trong database

Với một API có side effect quan trọng, ledger dùng để ghi **logical command đã được nhận, đang xử lý, hoàn tất hay chưa rõ kết quả**, kèm scope và identity của request.

### 8.1. Schema khái niệm PostgreSQL

```sql
CREATE TABLE command_idempotency (
    tenant_id          text NOT NULL,
    principal_id       text NOT NULL,
    operation          text NOT NULL,
    idempotency_key    text NOT NULL,
    payload_sha256     bytea NOT NULL,
    status             text NOT NULL CHECK (
      status IN ('PROCESSING', 'COMPLETED', 'FAILED_FINAL', 'NEEDS_RECONCILIATION')
    ),
    business_resource_id text,
    result_body        jsonb,
    created_at         timestamptz NOT NULL DEFAULT now(),
    updated_at         timestamptz NOT NULL DEFAULT now(),
    expires_at         timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, principal_id, operation, idempotency_key)
);

CREATE INDEX command_idempotency_expiry_idx
    ON command_idempotency (expires_at);
```

**Giải thích:**

- Primary key giúp ngăn hai record với cùng **tenant + principal + operation + idempotency key** được commit đồng thời.
- `payload_sha256` xác định key đang đại diện cho **cùng canonical command**, tránh dùng lại key với tham số khác; trường hash không được xem là bằng chứng AuthN.
- `status` phân biệt đang xử lý, hoàn tất, thất bại cuối cùng và side effect ngoài hệ thống **chưa rõ kết quả**.
- `business_resource_id` giúp liên hệ với order/refund/job thật, không dùng ledger thay invariant của domain.
- `result_body` chỉ giữ kết quả **an toàn để trả lại**, không lưu raw token/PII chỉ vì muốn replay response.
- `expires_at` biểu thị thời hạn xử lý dedup theo contract; **xóa record khi hết TTL** không được làm mất các business invariants cần giữ lâu hơn.

Khi dùng một external provider, việc một row có `status=PROCESSING` **không tự chứng minh side effect chưa xảy ra**. Crash có thể tới sau khi provider đã thành công.

### 8.2. Không dùng idempotency key có thể đoán làm authorization

Một key như `invoice-901` có thể hữu ích để định danh nghiệp vụ, nhưng nếu endpoint trả kết quả chỉ vì caller biết key thì tạo lỗi lộ thông tin. Mỗi lookup trên ledger vẫn cần xác thực principal và scope, kiểm quyền trả kết quả khi phù hợp.

Client có thể dùng **opaque random idempotency key** có entropy đủ cho việc tránh va chạm/guessing không mong muốn. Tuy nhiên, ngay cả key mạnh cũng không tự là bearer token hợp lệ; **AuthZ vẫn phải độc lập**.

### 8.3. Thao tác atomic claim

```sql
-- Trong một transaction ở primary database phù hợp:
INSERT INTO command_idempotency (
    tenant_id, principal_id, operation,
    idempotency_key, payload_sha256,
    status, expires_at
)
VALUES (
    :verified_tenant_id, :verified_principal_id, :operation,
    :idempotency_key, :payload_hash,
    'PROCESSING', :expires_at
)
ON CONFLICT DO NOTHING;

-- Nếu INSERT tạo row mới: caller này có thể tiếp tục
-- theo workflow đã định. Nếu conflict:
SELECT payload_sha256, status, result_body, business_resource_id
FROM command_idempotency
WHERE tenant_id = :verified_tenant_id
  AND principal_id = :verified_principal_id
  AND operation = :operation
  AND idempotency_key = :idempotency_key
FOR UPDATE;
```

Trong implementation thực, phải dựa vào **số row được insert**, row lock/transaction outcome, và quy tắc xử lý conflict; không chạy mọi statement ở trên mà mặc nhiên biết ai sở hữu key.

- Conflict + **hash khác**: từ chối, thường là HTTP `409 Conflict` hoặc một lỗi contract tương đương.
- Conflict + `COMPLETED`: trả kết quả logical đã lưu, với authorization hiện hành nếu cần.
- Conflict + `PROCESSING`: trả trạng thái “đang xử lý”, hoặc chờ có giới hạn; **không bắt đầu side effect thứ hai**.
- Conflict + `FAILED_FINAL`: trả lỗi cuối hoặc kết quả từ chối phù hợp; không biến cùng key thành lệnh mới tùy ý.
- Conflict + `NEEDS_RECONCILIATION`: kiểm tra provider/business state trước khi retry.

Nếu hai transaction cố chèn cùng unique key, DB sẽ xử lý tranh chấp theo semantics của nó, có thể có lock/wait. **Không dùng isolation level hoặc auto-commit mặc định như phép bảo đảm không xảy ra race**; phải kiểm đường duplicate trong integration test thật.

### 8.4. Với DB-only operation: commit effect và ledger cùng transaction

Ví dụ tạo đơn hàng mà **chỉ** ghi vào cùng primary DB:

```text
BEGIN TRANSACTION
  -> Require authenticated principal and current authorization
  -> Atomic claim idempotency key / lock existing ledger row
  -> If existing same command: return persisted result (sau policy)
  -> If new: validate business invariant và ghi Order
  -> Update ledger to COMPLETED with safe result
  -> COMMIT
END
```

Ở đây, khi transaction rollback thì cả order lẫn ledger completion rollback; khi commit thành công, cả hai tồn tại cùng nhau. Điều này tránh cửa sổ “đã tạo order nhưng quên lưu kết quả idempotency” **bên trong cùng transaction**.

Đừng gọi email/payment provider **giữa transaction DB** rồi cho rằng provider side effect rollback theo DB. Provider ở ngoài transaction boundary phải có cơ chế riêng.

### 8.5. Một ví dụ conditional domain invariant

```sql
-- Ví dụ tiêu thụ một voucher chỉ một lần, dù dùng key khác.
UPDATE vouchers
SET status = 'redeemed',
    redeemed_by = :verified_actor_id,
    redeemed_at = now(),
    version = version + 1
WHERE voucher_id = :voucher_id
  AND tenant_id = :verified_tenant_id
  AND status = 'available'
RETURNING voucher_id, version;
```

Chỉ một transaction có thể chuyển cùng voucher từ `available` sang `redeemed` khi dùng locking/isolation của DB theo semantics; request khác sẽ thấy **0 row updated** và bị xử lý là không còn được phép. Nhưng điều này **không chứng minh** caller có permission redeem hoặc voucher thuộc đối tượng được cấp — cần kiểm AuthZ riêng.

Nếu có điều kiện khác như tổng hạn mức, cùng nhiều rows hoặc bảng quan hệ, phải bảo vệ chúng bằng transaction, constraints hoặc cơ chế đồng bộ phù hợp. Một conditional update đơn lẻ không bao phủ invariant liên bảng.

## 9. Ví dụ TypeScript: API idempotency có trạng thái

Ví dụ dưới mô tả **contract** của service. Các lớp `commandLedger` và `orderRepository` là abstractions cần được hiện thực bằng transaction và unique constraints; đây không phải một SDK có thể copy chạy ngay.

```ts
type VerifiedPrincipal = Readonly<{
  actorId: string;
  tenantId: string;
}>;

type PlaceOrder = Readonly<{
  cartId: string;
  currency: "VND";
}>;

type PlaceOrderResult = Readonly<{
  orderId: string;
  status: "created";
}>;

type CommandClaim =
  | { kind: "CLAIMED"; claimId: string }
  | { kind: "COMPLETED"; result: PlaceOrderResult }
  | { kind: "PROCESSING" }
  | { kind: "CONFLICTING_PAYLOAD" }
  | { kind: "NEEDS_RECONCILIATION" };

async function placeOrderWithIdempotency(
  principal: VerifiedPrincipal,
  rawCartId: unknown,
  rawIdempotencyKey: unknown
): Promise<PlaceOrderResult | { status: "processing" }> {
  // 1. Validate input; principal chỉ đến từ AuthN middleware đáng tin.
  const cartId = cartIdSchema.parse(rawCartId);
  const key = idempotencyKeySchema.parse(rawIdempotencyKey);

  // 2. AuthZ là điều kiện độc lập với key/ledger.
  await cartPolicy.requireCanCheckout(principal, cartId);
  const command: PlaceOrder = {
    cartId,
    currency: "VND"
  };

  // 3. Hash của canonical command phải ổn định theo protocol.
  const payloadHash = hashCanonicalPlaceOrder(command);

  // 4. Claim phải atomic trên durable storage và được scope đúng.
  const claim: CommandClaim = await commandLedger.claim({
    tenantId: principal.tenantId,
    principalId: principal.actorId,
    operation: "order.place",
    idempotencyKey: key,
    payloadHash
  });

  switch (claim.kind) {
    case "CONFLICTING_PAYLOAD":
      throw new ConflictError("Key reused for different command");
    case "PROCESSING":
      return { status: "processing" };
    case "NEEDS_RECONCILIATION":
      throw new TemporarilyUnavailableError();
    case "COMPLETED":
      // Không trả dữ liệu nếu quyền xem kết quả đã bị thu hồi.
      await orderPolicy.requireCanView(
        principal, claim.result.orderId
      );
      return claim.result;
    case "CLAIMED":
      // Với operation DB-only, implementation phải ghi order + ledger
      // trong cùng transaction thay vì tách rời side effects.
      return await orderService.commitOrderAndResultAtomically({
        principal,
        command,
        claimId: claim.claimId
      });
  }
}
```

### 9.1. Những giới hạn phải giải quyết khi hiện thực

- `claim` và `commitOrderAndResultAtomically` **không được là hai thao tác rời** nếu không có recovery protocol. Nếu claim commit trước khi tạo order, worker chết có thể để row `PROCESSING` mồ côi; phải có lease/recovery và fencing.
- Nếu `claim` được thực hiện và hoàn tất trong **cùng transaction DB-only**, có thể bao toàn bộ create order/result trong một transaction và row lock; không cần giả định một worker “độc quyền” từ trước.
- `hashCanonicalPlaceOrder` phải áp dụng serialization/canonicalization có định nghĩa rõ. JSON order khác nhau, default values, Unicode normalization hoặc format số có thể gây hash khác dù cùng ý định; ngược lại, bỏ trường quan trọng làm hai lệnh khác bị gộp.
- Không gửi raw payload chứa PII vào logs/ledger. Digest thường đủ để **phát hiện key reuse khác payload**, nhưng không nên coi hash của dữ liệu miền nhỏ là một cơ chế ẩn danh.
- Key nên có giới hạn độ dài/định dạng để tránh abuse lưu trữ; quota/rate limits vẫn cần.
- **Tenant và principal ID phải đã được xác minh**, không lấy trực tiếp từ request body.

### 9.2. Idempotency response và HTTP behavior

Một contract có thể quy định:

| Tình huống | Response tham khảo | Side effect |
| --- | --- | --- |
| Request mới hợp lệ | `201 Created` hoặc `202 Accepted` | Tạo logical intent một lần |
| Cùng key, cùng payload, đã hoàn tất | Trả lại result/status trước | Không tạo side effect mới |
| Cùng key/payload, đang xử lý | `202`/`409` hoặc status URL theo contract | Không tạo side effect thứ hai |
| Cùng key, payload khác | `409 Conflict` | Không thực thi payload mới |
| Key hết TTL | Theo policy: reject cũ, tạo intent mới, hoặc kiểm domain state | Không vi phạm invariant dù ledger bị dọn |
| Principal không có quyền | `403` hoặc phản hồi phù hợp policy | Không trả result ngoài scope, không thực thi |
| Hệ thống không biết provider đã chạy chưa | Trạng thái chờ reconciliation | Không tự tạo external duplicate |

Không có một HTTP status code bắt buộc cho tất cả API idempotent; điều phải document là **lặp lại có gây side effect mới không và client nên làm gì**.

## 10. Outbox/Inbox: xử lý lặp trong kiến trúc bất đồng bộ

### 10.1. Transactional Outbox

Khi cập nhật nghiệp vụ và phát event, nếu DB commit nhưng broker publish thất bại sẽ mất event; nếu publish thành công nhưng DB rollback, consumer có thể nhận sự kiện cho trạng thái chưa tồn tại.

**Transactional Outbox** ghi **business state + outbox event** vào cùng transaction DB. Một dispatcher độc lập gửi event từ outbox, có thể gửi lặp; consumer phải dedup.

```mermaid
flowchart LR
    API["API + AuthZ"]
    DB[("Business DB")]
    OUT[("Outbox table<br/>same transaction")]
    DIS["Outbox dispatcher<br/>retry-able"]
    BROKER["Message broker<br/>at-least-once"]
    WORK["Consumer"]
    IN[("Inbox + business state<br/>transactional dedup")]

    API -->|"Commit domain state"| DB
    API -->|"Commit event cùng transaction"| OUT
    OUT -->|"Read pending"| DIS
    DIS -->|"Publish"| BROKER
    BROKER -->|"Redelivery possible"| WORK
    WORK -->|"Claim eventId + apply atomically"| IN
```

### 10.2. Transactional Inbox

Consumer có thể ghi `eventId` vào inbox, cập nhật business state và đánh dấu processed **trong cùng transaction** khi tất cả effects nằm trong DB tương ứng:

```sql
CREATE TABLE consumer_inbox (
    consumer_name text NOT NULL,
    event_id      text NOT NULL,
    processed_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

BEGIN;
INSERT INTO consumer_inbox (consumer_name, event_id)
VALUES (:consumer_name, :verified_event_id)
ON CONFLICT DO NOTHING;

-- Nếu đã có eventId: không thực hiện update domain nữa.
-- Nếu insert thành công: thực thi state transition trong cùng transaction.
UPDATE invoice_projection
SET status = 'paid'
WHERE tenant_id = :verified_tenant
  AND invoice_id = :verified_invoice
  AND status = 'pending';
COMMIT;
```

**Đây là pseudocode SQL**: câu `UPDATE` chỉ được chạy nếu transaction này **thực sự insert một inbox row mới**, điều không thể hiện bằng một SQL `IF` ở đoạn mã. Khi implementation kiểm result, phải bảo đảm duplicate không chạy update. Nếu transaction thất bại, inbox insert và domain update rollback cùng nhau.

### 10.3. Dedup theo consumer và event identity

Một event có thể được xử lý đúng một lần **cho từng consumer/use case**, không nhất thiết chỉ một lần cho cả broker. `consumer_name` là namespace của side effect. Không để consumer B bị bỏ xử lý vì consumer A đã ghi `eventId` trong cùng bảng mà không phân biệt consumer.

Event ID cần đến từ nguồn tin cậy hoặc được verify bằng producer identity + message schema. Nếu consumer bị phép nhận `eventId` tùy ý từ actor chưa tin cậy, attacker có thể gửi event ID trùng với event hợp lệ để gây **suppression**, tức khiến lệnh thật bị bỏ qua.

### 10.4. Dedup không thay authorization khi event tới sau

Một event từ queue đã được producer xác thực vẫn cần kiểm **resource/job/actor/grant** trước khi tạo side effect. Nếu user đã mất quyền trong lúc event chờ, hệ thống phải có quy tắc rõ: xử lý theo approval snapshot đã được cấp, hoặc re-evaluate; không dùng vị trí của queue như quyền vĩnh viễn.

### 10.5. Broker exactly-once có thể có giới hạn

Một broker có transactional producer/consumer hoặc dedup window hữu ích, nhưng nếu consumer gọi email/payment API bên ngoài, transaction broker không rollback yêu cầu provider. **Đừng gán nhãn exactly-once business outcome chỉ từ cờ cấu hình của broker**.

## 11. External side effects: refund/payment/email cần state machine

Không có atomic transaction chung giữa local DB và một payment provider thông thường. Nếu API gọi provider rồi timeout/crash, kết quả có thể là:

1. Provider **chưa nhận** request.
2. Provider đã nhận nhưng **chưa hoàn tất**.
3. Provider **đã hoàn tất**, nhưng response mất.
4. Provider trả lỗi chắc chắn, và **không thực thi**.

Ứng dụng không được mặc định mọi timeout có nghĩa provider chưa chạy.

### 11.1. Business state minh bạch

```text
REQUESTED
  ↓ (approval + authorization)
APPROVED
  ↓ (durable attempt + provider idempotency key)
PROCESSING
  ├──> SUCCEEDED
  ├──> FAILED_FINAL
  └──> NEEDS_RECONCILIATION
           ├──> SUCCEEDED
           └──> FAILED_FINAL / retriable theo policy
```

Một state `NEEDS_RECONCILIATION` tránh lỗi “timeout nghĩa là chưa charge nên thử với key mới”. Khi retry, cần dùng **cùng provider idempotency key** theo contract và xác minh provider hỗ trợ scope/TTL ra sao.

### 11.2. Luồng refund mẫu

```mermaid
sequenceDiagram
    participant API as Refund API
    participant DB as Local DB + Outbox
    participant W as Refund Worker
    participant P as Payment Provider

    API->>DB: Atomic: create approved refund intent + outbox
    DB-->>API: refundId + accepted status
    DB->>W: Outbox event (at-least-once)
    W->>DB: Claim refund attempt + durable provider key
    DB-->>W: May call provider
    W->>P: Refund with stable idempotency key
    P--xW: Timeout / response unknown
    W->>DB: Mark NEEDS_RECONCILIATION
    W->>P: Query/refetch outcome or retry SAME key if supported
    P-->>W: Existing refund result
    W->>DB: Idempotent final state update
```

### 11.3. Provider idempotency có giới hạn

Mỗi provider có định nghĩa riêng:

- Key namespace theo merchant/account, endpoint hoặc operation?
- Key có tác dụng bao lâu? Có cho reuse sau retention không?
- Payload khác nhưng key trùng có bị chặn hay tạo lỗi?
- Provider có API query bằng business reference/provider request ID?
- Khi timeout, có thể retry với **cùng key** an toàn không?
- Một refund đã success có thể bị gọi lại qua API khác không?
- Có sự kiện async/webhook cập nhật kết quả cuối không?

Đọc contract của provider thực dùng; **không tự suy** họ giữ key vĩnh viễn hoặc mọi API đều idempotent. Trong hệ thống quan trọng, local business invariant và reconciliation vẫn cần thiết.

### 11.4. Không gọi provider trong DB transaction dài

Giữ một transaction/row lock trong thời gian gọi mạng có thể gây lock contention, timeout và deadlock; cũng không làm provider tham gia rollback. Lựa chọn tốt hơn thường là:

1. Commit local intent + outbox + stable provider idempotency key.
2. Worker claim attempt bằng lease/fencing phù hợp.
3. Gọi provider ngoài transaction DB.
4. Persist outcome bằng state transition có điều kiện.
5. Nếu kết quả mơ hồ, reconcile; không tự “charge lần nữa” bằng key mới.

Với email, provider có thể **không hỗ trợ** idempotency end-to-end. Khi ấy cần chọn semantics: có thể gửi trùng hiếm gặp hay chấp nhận mất email, dựa trên nghiệp vụ; theo dõi provider message ID và suppress trong phạm vi khả thi. Không hứa “chính xác một email tới hộp thư” chỉ từ một inbox row.

### 11.5. Đối chiếu hai nguồn sự thật

Một provider webhook có thể đến trước kết quả synchronous API hoặc bị redeliver. Cần so sánh:

- Local refund intent và approval.
- Provider transaction/reference và trạng thái hiện hành.
- Amount/currency/account/resource thuộc đúng intent.
- Idempotency key hoặc stable business reference.
- Điều kiện chuyển state và version.
- Event signature, event ID và replay window.

Không tin webhook body chỉ có `"status":"success"` nếu thiếu xác thực nguồn và ràng buộc tới business resource.

## 12. Chữ ký, HMAC/MAC và chống phát lại webhook

Webhook là một trong những nguồn replay phổ biến nhất: provider thường **redeliver cùng event** khi chưa nhận response thành công. Một webhook hợp lệ có chữ ký không đồng nghĩa nó chưa từng được xử lý.

### 12.1. Các lớp bảo vệ cần thiết

1. **TLS và server identity** cho đường truyền: giúp bảo vệ request trên đoạn kênh.
2. **Message authentication:** xác minh signature/MAC theo tài liệu provider, dùng key/trust store được phê duyệt.
3. **Freshness:** kiểm timestamp/replay window/nonce nếu protocol hỗ trợ.
4. **Durable event dedup:** lưu event ID theo provider/account/consumer và xử lý atomic.
5. **Business AuthZ/invariant:** event có quyền cập nhật object này không, trạng thái có hợp lệ không?
6. **Audit/retention:** ghi kết quả tối thiểu, không in secret hoặc raw payload nhạy cảm.

### 12.2. HMAC đúng không đồng nghĩa chống replay

Giả sử provider gửi:

```text
timestamp: 1796270400
eventId: evt-501
body: {"refundId":"refund-271","status":"succeeded"}
signature: HMAC(secret, timestamp + "." + rawBody)
```

Nếu attacker phát lại nguyên thông điệp trong khoảng thời gian verifier còn chấp nhận, **HMAC vẫn đúng**. Cần kiểm replay window/nonce hoặc event ID đã xử lý.

Đây là **protocol ví dụ**, không phải wire format của một nhà cung cấp cụ thể. Trên thực tế, phải làm theo chính xác format và thuật toán của provider, không tùy ý nối chuỗi khác.

### 12.3. Ví dụ TypeScript kiểm HMAC trên raw bytes

```ts
import { createHmac, timingSafeEqual } from "node:crypto";

type VerifiedWebhook = Readonly<{
  eventId: string;
  providerAccountId: string;
  occurredAtMs: number;
  refundId: string;
  status: "succeeded" | "failed";
}>;

function verifyWebhookMac(
  rawBody: Buffer,
  rawTimestamp: string,
  receivedSignatureHex: string,
  secret: Buffer
): void {
  // Ví dụ giao thức giả định: HMAC-SHA256(timestamp + "." + raw body).
  if (!/^\d{10}$/.test(rawTimestamp)) {
    throw new UnauthorizedError();
  }
  if (!/^[a-f0-9]{64}$/i.test(receivedSignatureHex)) {
    throw new UnauthorizedError();
  }

  const signedBytes = Buffer.concat([
    Buffer.from(rawTimestamp + ".", "utf8"),
    rawBody
  ]);
  const expected = createHmac("sha256", secret)
    .update(signedBytes)
    .digest();
  const received = Buffer.from(receivedSignatureHex, "hex");

  // Kiểm độ dài trước, rồi so sánh constant-time.
  if (
    received.length !== expected.length ||
    !timingSafeEqual(received, expected)
  ) {
    throw new UnauthorizedError();
  }
}

function requireFreshWebhookTimestamp(
  rawTimestamp: string,
  nowMs: number
): void {
  const timestampMs = Number(rawTimestamp) * 1000;
  const allowedSkewMs = 5 * 60 * 1000; // Chỉ là giá trị minh họa.
  if (
    !Number.isSafeInteger(timestampMs) ||
    Math.abs(nowMs - timestampMs) > allowedSkewMs
  ) {
    throw new UnauthorizedError();
  }
}

async function receiveProviderWebhook(
  rawBody: Buffer,
  timestamp: string,
  signature: string
): Promise<void> {
  const signingSecret = await providerSecretStore.getCurrentWebhookKey();
  verifyWebhookMac(rawBody, timestamp, signature, signingSecret);
  requireFreshWebhookTimestamp(timestamp, Date.now());

  const event: VerifiedWebhook = webhookSchema.parse(
    JSON.parse(rawBody.toString("utf8"))
  );

  // processOnce dùng unique event ID + state transition trong transaction.
  // Phải ràng buộc provider account và refund ID với merchant/tenant thật.
  await webhookInbox.processOnce({
    providerAccountId: event.providerAccountId,
    eventId: event.eventId,
    event
  });
}
```

**Giới hạn rất quan trọng của ví dụ:**

- Regex trong chuỗi `/^\\d{10}$/` chỉ minh họa timestamp 10 chữ số. Code thực phải tuân thủ **header format** và epoch length của protocol/provider, với định dạng canonical chính xác.
- `timestamp` phải là field được **ràng buộc trong MAC**, không lấy timestamp bên ngoài chữ ký rồi dùng làm bằng chứng freshness.
- Đọc **raw body bytes** theo giới hạn kích thước; nếu JSON parser viết lại whitespace/order trước khi HMAC, chữ ký có thể sai hoặc xuất hiện ambiguity.
- `getCurrentWebhookKey()` chỉ thể hiện một key; rotation thực tế có thể cần nhiều key ID/previous key trong khoảng chồng lấp được phê duyệt, và trust phải bị thu hồi đúng hạn.
- `providerAccountId` nằm trong payload được MAC, nhưng vẫn phải kiểm nó thuộc **provider account đã được xác minh bằng key/issuer tương ứng**; không lấy từ body làm chỉ dẫn chọn arbitrary tenant secret.
- Không dùng raw `eventId` như phép chứng minh event chưa được xử lý nếu thiếu inbox + unique constraint.
- Trong Web/Express, cần cấu hình middleware nhận raw body ở route webhook trước mọi biến đổi và kiểm size limits.

### 12.4. Đừng tự thiết kế lại protocol của provider

Một provider có thể dùng chữ ký số bất đối xứng, nhiều version của header, canonical JSON riêng hoặc algorithm/key rotation khác HMAC. **Ưu tiên SDK chính thức hoặc thư viện uy tín**, kiểm đúng format, issuer, key ID, timestamp và event identity theo tài liệu của provider.

### 12.5. ACK webhook và kết quả xử lý

Sau khi verify, một receiver có thể **lưu event đã được xác minh vào inbox/queue bền vững rồi ACK nhanh** và xử lý downstream sau, hoặc xử lý đồng bộ nếu phù hợp. Quan trọng là:

- **ACK sau khi có nơi lưu bền vững**, nếu không muốn mất event sau crash.
- Event redelivery không tạo side effect lặp.
- Nếu event đã được xử lý, ACK theo contract mà không chạy nghiệp vụ lại.
- Nếu signature sai, từ chối mà không cập nhật state.
- Nếu nguồn xác minh được nhưng hệ thống lưu bền vững đang lỗi, tránh ACK “đã nhận” khi chưa thể bảo đảm xử lý về sau.

## 13. Timestamp, nonce và replay window

Một cơ chế freshness thường giới hạn tuổi thông điệp và yêu cầu nonce/ID duy nhất trong một window.

### 13.1. Timestamp-only chưa ngăn replay trong window

Nếu server chấp nhận timestamp ±5 phút và không ghi dấu command đã sử dụng, kẻ tấn công có **5 phút** để gửi cùng request nhiều lần. Timestamp giảm độ tuổi của replay; nó **không chứng minh uniqueness**.

### 13.2. Nonce phải có tính duy nhất trong đúng phạm vi

```text
replay_namespace =
  verified_issuer
  + verified_principal_or_device_id
  + intended_audience
  + operation_type

nonce_key =
  replay_namespace + nonce
```

Các field scope nên dựa trên context đã được xác minh. Nếu chỉ dùng một cache key `nonce` toàn hệ thống, caller A có thể cố tình dùng nonce dự đoán được của caller B để khiến command B bị từ chối (**nonce poisoning**).

Nếu nonce được dùng cho one-time command, cần **atomic consume** bằng unique constraint/`SET NX` theo cơ chế bền vững tương xứng rủi ro. Một Redis key với TTL có thể phù hợp cho một số protocol ngắn hạn, nhưng nếu mất cache/replica failover gây quên nonce, replay có thể được nhận lại.

### 13.3. Đồng hồ và drift

- Chọn replay window vừa đủ cho network delay, clock skew và retry hợp lệ.
- Đồng bộ time sources và theo dõi clock drift.
- Không dùng timestamp do client tự khai để cho phép “nới cửa sổ” vô hạn.
- Định nghĩa cách xử lý timestamps quá khứ, tương lai, số quá lớn/nhỏ, định dạng không hợp lệ và leap/epoch conversion.
- Khi clock không đáng tin, không fail-open để chấp nhận mọi thông điệp.

### 13.4. TTL phải gắn với cả lớp nghiệp vụ

Nonce cache chỉ tồn tại 5 phút không phù hợp nếu cùng một lệnh có thể được replay thành công sau một ngày và domain state chưa ngăn hành động. **Replay cache TTL, token expiry, broker retention và business command lifetime là những chính sách khác nhau** cần phối hợp.

### 13.5. Chữ ký bao phủ những gì?

Nếu dùng signed commands, thường cần bind đúng:

```text
protocol version
issuer / audience / key identifier
subject or workload identity
HTTP method / canonical route hoặc command type
tenant/resource/action
timestamp / expiry / nonce
payload digest hoặc raw canonical payload
```

Không ký mỗi `amount` rồi cho phép thay `currency`, `recipient`, `tenant` hoặc `path`; attacker có thể giữ chữ ký hợp lệ cho một ý định khác. Nhưng cũng không tự canonicalize HTTP/JSON theo quy tắc tùy tiện: phải có **canonicalization contract** rõ về encoding, duplicate fields, URL normalization và ordering.

## 14. Sequence number, version và chống out-of-order replay

Không phải command nào cũng có thể xử lý độc lập. Thiết bị IoT, configuration agents hoặc account lifecycle có thể yêu cầu **monotonic sequence** và chỉ cho phép áp dụng lệnh mới hơn.

### 14.1. Per-principal sequence

```text
device-17, epoch 4:
  seq=21 -> accepted
  seq=22 -> accepted
  seq=21 -> rejected as replay
  seq=23 -> accepted
```

Nếu command `seq=22` đến sau `seq=23`, có thể từ chối vì stale. Với giao tiếp **không bảo đảm thứ tự**, phải quyết định cho phép buffering/reorder window hoặc yêu cầu client gửi lại lệnh phù hợp; không áp dụng máy móc “số cao nhất thắng” cho mọi nghiệp vụ.

### 14.2. State trong database phải atomic

```sql
UPDATE device_command_state
SET last_sequence = :incoming_sequence,
    updated_at = now()
WHERE device_id = :verified_device_id
  AND epoch = :verified_epoch
  AND last_sequence < :incoming_sequence
RETURNING device_id, last_sequence;
```

Nếu trả **0 rows**, command có thể stale/replay hoặc epoch sai. Câu lệnh này ngăn update sequence cũ trong cùng row với atomic comparison, nhưng **không tự thực thi business effect atomically** nếu effect nằm nơi khác.

### 14.3. Epoch giúp xử lý reset/restart

Một device reset counter về 1 sau khi reinstall có thể va với trạng thái sequence trước. Dùng **epoch/incarnation ID** được issuer có thẩm quyền cấp, gắn vào signed command và replay state. Không cho client tự tăng epoch tùy ý để mở lại counter sau revoke.

### 14.4. Sequence không thay resource version

Sequence bảo vệ thứ tự command của một principal/device. **Optimistic version** bảo vệ trạng thái của một resource trước concurrent updates:

```sql
UPDATE documents
SET status = 'published',
    version = version + 1
WHERE document_id = :authorized_document_id
  AND tenant_id = :verified_tenant_id
  AND status = 'reviewed'
  AND version = :expected_version
RETURNING document_id, version;
```

Việc chỉ một transaction có thể đổi document từ `reviewed` sang `published` là một invariant hữu ích, nhưng không thay quyền `document.publish`, approval hoặc kiểm chữ ký command.

## 15. Command state machine và chuyển trạng thái một lần

Một cách chống replay hiệu quả là **không cho command được thực hiện lại khi trạng thái nghiệp vụ đã vượt qua điểm chuyển**.

```mermaid
flowchart TD
    NEW["NEW"]
    APPROVED["APPROVED"]
    EXEC["PROCESSING"]
    DONE["SUCCEEDED"]
    FAIL["FAILED_FINAL"]
    UNKNOWN["NEEDS_RECONCILIATION"]
    CANCEL["CANCELLED"]

    NEW -->|"AuthZ + approval"| APPROVED
    NEW -->|"Revoke"| CANCEL
    APPROVED -->|"Claim with idempotency"| EXEC
    APPROVED -->|"Cancel before execution"| CANCEL
    EXEC -->|"Confirmed effect"| DONE
    EXEC -->|"Definitive failure"| FAIL
    EXEC -->|"Unknown external outcome"| UNKNOWN
    UNKNOWN -->|"Reconcile success"| DONE
    UNKNOWN -->|"Reconcile final failure"| FAIL
```

### 15.1. Bất biến cần được bảo vệ

- `SUCCEEDED` không quay về `APPROVED` chỉ vì một replay message.
- `CANCELLED` không phát sinh effect mới nếu policy cấm sau cancel.
- `PROCESSING` chỉ có một **đơn vị thực thi được coi là owner** theo lease/fencing/transaction phù hợp.
- Từ `NEEDS_RECONCILIATION` không tạo external attempt mới không có bảo đảm idempotency.
- Một command không chuyển giữa **tenant/resource/action** sau khi đã được duyệt.
- Approver/creator/issuer constraints được kiểm ở nơi có thẩm quyền.

### 15.2. State transition cần atomic

Một flow:

```sql
UPDATE refund_requests
SET status = 'PROCESSING',
    version = version + 1
WHERE refund_id = :verified_refund_id
  AND tenant_id = :verified_tenant_id
  AND status = 'APPROVED'
  AND version = :expected_version
RETURNING refund_id, version;
```

Chỉ một transition nên thắng khi các worker tranh chấp cùng row; nhưng phải giữ policy/invariant về grant và owner. Nếu external call bắt đầu sau transition, cần recovery khi worker chết giữa chừng.

### 15.3. Một số operation có quyền thực hiện lại thực sự

Ví dụ `ResendNotification` là một **ý định mới**, có thể tạo side effect mới hợp lệ. Đừng dùng một ledger cũ để ngăn mọi resend mãi mãi. Nên có:

```text
send notification for eventId=evt-1  -> commandId=cmd-a
explicit authorized resend          -> commandId=cmd-b
```

Hai commands khác identity nhưng phải được cấp quyền/quota. **Dedup cùng ý định** không đồng nghĩa **cấm mọi hành động lặp có chủ đích**.

## 16. Leases, fencing tokens và worker cạnh tranh

Worker có thể bị pause bởi GC, network partition hoặc mất quyền lease nhưng vẫn tiếp tục chạy. Nếu worker mới nhận lease mà worker cũ tiếp tục ghi, hệ thống có hai executors.

### 16.1. Lease chưa đủ nếu worker cũ vẫn có thể ghi

```text
T0: Worker A claim job, lease valid
T1: Worker A pause 30 giây
T2: Lease của A hết hạn
T3: Worker B claim job, xử lý job
T4: Worker A resume và ghi output cũ
```

Kiểm “tôi nghĩ lease còn hiệu lực” ở worker A không đủ. **Fencing token** tăng đơn điệu có thể cho downstream storage/service từ chối stale writes.

### 16.2. Fencing token

```text
Claim A → fencingToken=41
Claim B → fencingToken=42

Storage/Resource server remembers highest accepted token:
  write(A, token=41) after accepting 42 → DENY
  write(B, token=42)                    → ALLOW if job/resource policy valid
```

Điều kiện quan trọng: **đích thực thi side effect phải kiểm fencing token** (hoặc một cơ chế tương đương). Tăng counter trong Job Service nhưng object store/provider không kiểm sẽ không ngăn stale worker phát hiệu ứng.

### 16.3. Gắn lease với command identity

Lease/fencing phải ràng buộc đúng `jobId, tenant, resource, operation, issuer`. Nếu token chỉ là số toàn cục nhưng consumer tự chọn resource, nó không bảo vệ được các object khác.

### 16.4. Provider không hỗ trợ fencing?

Với một external provider không hiểu fencing token, vẫn cần **stable provider idempotency key** hoặc side-effect proxy/service kiểm ownership và business state trước khi gọi; nếu provider không hỗ trợ idempotency, reconciliation và quy trình bù trừ có thể cần.

Không hứa chống mọi external duplicate tuyệt đối chỉ bằng distributed lock. Một worker đã gọi provider trước khi mất lease có thể được provider xử lý sau đó.

## 17. Chống replay giữa tenants, users, actions và channels

### 17.1. Idempotency namespace cần có identity đã xác minh

```text
tenant-A / user-17 / refund.execute / key-X
tenant-B / user-17 / refund.execute / key-X
tenant-A / user-18 / refund.execute / key-X
tenant-A / user-17 / document.export / key-X
```

Những tổ hợp trên có **scope khác nhau**. Nếu hệ thống dùng một global key và trả result mà không kiểm caller, một attacker biết key có thể lấy thông tin của user khác hoặc dùng key của mình **làm nghẽn** lệnh hợp lệ của người khác.

Ngược lại, có tình huống business intent do **nhiều actor được phép** retry cùng nhau (ví dụ approved payout job). Khi đó scope có thể dựa trên **business operation ID và authorization to access it**, không nhất thiết cố định actor khởi tạo; thiết kế phải rõ về quyền xem kết quả và cấp quyền thực thi.

### 17.2. Đừng tin tenant trong payload

```json
{
  "commandId": "cmd-001",
  "tenantId": "tenant-B",
  "actorRole": "admin",
  "action": "refund.execute"
}
```

Đây chỉ là nội dung được gửi, không phải bằng chứng. Principal/tenant cần được xác minh qua session/workload/issuer và lookup ở nơi sở hữu dữ liệu. Nếu một token hợp lệ cho tenant A được dùng với payload tenant B, kết quả phải **DENY**, không phải “same key, return cached result tenant B”.

### 17.3. Cross-channel bypass

Một REST endpoint có idempotency ledger nhưng queue handler gọi thẳng `paymentProvider.refund()` là đường bypass. Mỗi entry point thực thi **cùng logical command** cần dùng đúng domain invariant/ledger/provider idempotency ở layer phù hợp.

```text
REST → RefundCommandHandler → Ledger/State → Provider
GraphQL → RefundCommandHandler → Ledger/State → Provider
Queue → RefundCommandHandler → Ledger/State → Provider
CLI (authorized) → RefundCommandHandler → Ledger/State → Provider
```

Không nhất thiết gọi lại đúng middleware HTTP trong queue; nhưng worker phải có **workload AuthN, delegated grant và policy tương đương**, thay vì coi broker message là quyền.

### 17.4. Cached result có thể trở thành side channel

Một API trả lại `{"refundId":"r-271","status":"succeeded"}` khi key trùng mà **không xác thực lại người xem** sẽ làm lộ sự tồn tại và trạng thái giao dịch. Có thể lưu safe result/projection theo policy; cần kiểm quyền đọc kết quả khi trả lại.

### 17.5. AuthZ thay đổi sau khi tạo command

Một user được duyệt export lúc T0 nhưng mất quyền lúc T1; worker chạy lúc T2. Có hai kiểu nghiệp vụ:

- **Re-evaluate at execution:** quyền phải còn hiệu lực lúc worker thực hiện.
- **Approved immutable grant:** approval cấp một capability hẹp, tồn tại theo thời hạn và quy tắc revoke riêng.

Không có lựa chọn mặc định phù hợp mọi domain. Quan trọng là **ghi rõ semantics**, không để replay sự kiện cũ biến thành ủy quyền vô hạn.

## 18. Canonicalization và payload binding

Một idempotency key cần được liên kết với **đúng command payload**. Nếu cùng key mà payload đổi, hệ thống phải từ chối hoặc xử lý theo policy chứ không để một kết quả cũ được dùng cho một lệnh khác.

### 18.1. Hash raw JSON không luôn tương đương hash business command

Hai JSON sau có thể cùng nghĩa nghiệp vụ nhưng bytes khác nhau:

```json
{"currency":"VND","amountMinor":500000}
```

```json
{
  "amountMinor": 500000,
  "currency": "VND"
}
```

Nếu hash trực tiếp raw bytes, hai payload sẽ cho hash khác. Nếu normalize quá tay, một payload đổi recipient hoặc currency có thể bị xem là “cùng command”.

Lựa chọn:

- **Wire-level dedup:** key ràng buộc vào raw bytes theo protocol đã ký/định nghĩa. Hữu ích khi yêu cầu exact replay.
- **Business-command dedup:** parse/validate thành command canonical, chuẩn hóa có kiểm soát rồi hash những trường **ảnh hưởng đến semantics**.
- **Domain invariant:** dù hash/identity khác nhau, cùng một business operation không được vượt hạn mức hoặc tạo nhiều trạng thái trái chính sách.

### 18.2. Định nghĩa canonical command

```ts
type RefundCommandCanonicalV1 = Readonly<{
  version: 1;
  refundId: string;
  amountMinor: number;
  currency: "VND";
  destinationAccountId: string;
}>;

function toCanonicalRefundCommand(
  rawInput: unknown
): RefundCommandCanonicalV1 {
  const parsed = refundInputSchema.parse(rawInput);
  return {
    version: 1,
    refundId: parsed.refundId,
    amountMinor: parsed.amountMinor,
    currency: parsed.currency,
    destinationAccountId: parsed.destinationAccountId
  };
}

// Pseudocode: serializer phải được định nghĩa rõ theo version,
// gồm Unicode, số, enum, required/default fields, order và encoding.
const canonicalBytes = canonicalRefundSerializerV1(
  toCanonicalRefundCommand(rawBody)
);
const digest = sha256(canonicalBytes);
```

Những thuộc tính **từ context đã xác thực** như tenant, actor, operation cũng phải được ràng buộc qua ledger namespace/metadata, không chỉ raw JSON input. Không ký/so khớp mỗi amount khi currency/recipient có thể thay đổi.

### 18.3. Duplicate JSON keys và parser ambiguity

Một payload dạng `{"amountMinor":100,"amountMinor":500000}` có thể được các parser/hệ thống trung gian xử lý khác nhau. Với signed commands và message schemas, cần **parser policy** rõ: từ chối duplicate keys nếu có nguy cơ ambiguity, kiểm nội dung sau parse, tránh nơi ký và nơi thực thi hiểu payload khác nhau.

Tương tự, URL encoding, path normalization, case handling của headers, Unicode normalization hoặc number precision có thể ảnh hưởng chính xác đến những bytes được bảo vệ.

### 18.4. Không coi digest là bí mật

SHA-256 digest của một payload có miền giá trị nhỏ có thể bị đoán/tra cứu, và không tự ẩn danh dữ liệu. Chỉ lưu digest nếu đáp ứng mục đích so khớp; giới hạn access/retention phù hợp với dữ liệu mà nó mô tả.

Để xác thực dữ liệu **chống giả mạo**, một digest không có key/chữ ký không thay HMAC hoặc chữ ký số. Digest phục vụ **payload equality trong ledger** là thuộc tính khác với message authentication.

## 19. Distributed dedup, multi-region và consistency

Một unique index trong **một primary database** có thể xử lý concurrent duplicates tới cùng primary. Nhưng hệ thống multi-region active-active có thể có nhiều nơi chấp nhận command cùng lúc.

### 19.1. Race giữa hai vùng

```text
Region A                          Region B
  ├─ local cache miss: key K        ├─ local cache miss: key K
  ├─ local DB insert K success      ├─ local DB insert K success
  ├─ call provider                  ├─ call provider
  └─ async replication  ----------> conflict detected too late
```

Nếu cả hai vùng đều có quyền side effect và conflict được phát hiện **sau khi gọi provider**, một eventual-consistency store không đủ để bảo đảm at-most-one external effect.

### 19.2. Những hướng thiết kế có thể chọn

| Mô hình | Lợi ích | Đánh đổi/điều cần kiểm chứng |
| --- | --- | --- |
| **Single writer per business key** | Quyết định dedup tập trung | Routing, failover, region availability |
| **Strongly consistent/global unique store** | Có thể atomic claim trên các vùng nếu nền tảng bảo đảm | Latency, capacity, failure semantics, cost |
| **Partition by tenant/resource** | Tạo owner rõ cho mỗi key | Rebalancing và duplicate trong lúc chuyển ownership |
| **Stable provider idempotency key** | Provider ngăn duplicate ngoài hệ thống nếu có hỗ trợ | TTL/scope khác provider, phụ thuộc bên thứ ba |
| **Domain unique invariant** | Ngăn trạng thái trùng ở nơi lưu dữ liệu | Không tự hoàn tác external side effect |
| **Reconciliation/compensation** | Xử lý mâu thuẫn sau crash/partition | Không phải bảo đảm không có duplicate ban đầu |

Đừng suy từ “database distributed” rằng transaction/unique key được tuyến tính hóa toàn cầu. Phải xác minh **consistency/uniqueness semantics thật của sản phẩm và cấu hình**.

### 19.3. Failover và split-brain

Khi một primary bị partition, leader cũ có thể tiếp tục nhận request trong lúc leader mới đã được bầu. **Fencing/lease ownership ở nơi chấp nhận writes và provider dispatch** phải giải quyết split-brain.

Nếu hệ thống không thể xác định duy nhất quyền xử lý một command nhạy cảm, lựa chọn an toàn có thể là **tạm dừng side effect** để chờ khôi phục hoặc reconciliation, thay vì chấp nhận đồng thời cả hai leader.

### 19.4. Sequence gaps do out-of-order delivery

Một consumer thấy `seq=102` trước `seq=101`. Nếu operation phải đúng thứ tự:

- Có thể buffer `102` và đợi `101` trong một window.
- Có thể reject và yêu cầu nguồn resubmit đúng thứ tự.
- Có thể dùng version/state machine và bỏ lệnh cũ khi semantics cho phép.

Không tự coi mọi event cũ là độc hại: event store backfill hoặc audit replay có thể là use case hợp lệ, nhưng **không được phát side effect tài chính lần nữa** nếu đó chỉ là tái dựng projection.

### 19.5. Replay để rebuild read model khác replay để chạy command

Event sourcing/replay log là kỹ thuật khôi phục projection. Khi replay events để rebuild:

```text
Allowed:  rebuild projection "invoice paid" từ event lịch sử
Not allowed by default:  gọi payment provider charge lần nữa
```

Tách **pure projection handlers** khỏi **effectful command handlers** và khai báo replay mode rõ, không để một listener đa nhiệm tự động gửi email/charge trong mọi lần rebuild.

## 20. Retry policy và lỗi: không biến mất trạng thái bất định

### 20.1. Phân loại lỗi theo ý nghĩa

| Lỗi | Điều biết được | Hướng xử lý |
| --- | --- | --- |
| Validation/AuthZ DENY trước effect | Không được làm | Từ chối, không retry bằng quyền cao |
| DB unique-key conflict | Có command cùng scope/key | So payload, trạng thái ledger; không effect trùng |
| Local DB transaction rollback | Chưa commit DB effect trong transaction | Retry cùng key theo policy |
| Timeout trước khi biết request tới provider? | Không chắc external effect đã xảy ra | Reconcile/retry cùng provider key nếu contract cho phép |
| Provider definitive rejected | Không có effect theo contract của provider | Lưu FAILED_FINAL/response an toàn |
| Worker crash sau provider call | Không chắc local completion | Recover từ provider state + idempotency key |
| Broker redelivery | Có thể đã xử lý message | Inbox/domain state check |
| PDP/issuer unavailable | Không thể chứng minh quyền mới | Không fail-open, xử lý theo policy |
| Lease hết hạn | Worker không còn sở hữu job | Fencing/conditional side effect; không tự tiếp tục |
| Dedup retention hết | Ledger có thể đã bị dọn | Domain invariant và policy chống delayed replay |

### 20.2. Không trả ALLOW khi hệ thống kiểm replay lỗi

Một anti-pattern:

```ts
// KHÔNG AN TOÀN cho command có side effect quan trọng.
try {
  await idempotencyStore.reserve(commandId);
} catch {
  // Cache outage, cứ thực thi để không bị gián đoạn.
}
await paymentProvider.charge(amount);
```

Nếu idempotency store bị lỗi, không biết key đã được dùng chưa; charge tiếp có thể nhân đôi tiền. Tùy hệ thống, có thể trả retryable error, ghi intent bền vững theo đường dự phòng được duyệt, hoặc đưa trạng thái reconciliation; **không được coi thiếu bằng chứng là “đây chắc chắn là command mới”**.

### 20.3. Response replay không nhất thiết copy response cũ nguyên văn

Trả nguyên response bytes cũ có thể đưa signed URL hết hạn, token cũ, hoặc dữ liệu mà caller hiện tại đã mất quyền xem. Nên lưu **business result an toàn** (ví dụ `orderId/status`), tái tạo response theo policy hiện tại hoặc có TTL hợp lý.

Nếu contract cam kết exact response replay, cần đánh giá quyền dữ liệu, secret lifetime, HTTP headers và PII retention tương ứng. Không dùng “idempotency” làm lý do ghi raw access token vào database.

### 20.4. Client retry có kỷ luật

Một client nên:

1. Sinh idempotency key **một lần cho một user intent**.
2. Giữ key qua retries của cùng intent.
3. Giới hạn số retry, backoff và jitter khi nhận lỗi tạm thời.
4. Không tự tạo key mới ngay sau timeout để “thử lại”.
5. Xử lý `processing / unknown outcome` bằng status endpoint hoặc polling có giới hạn.
6. Khi muốn cố ý thực hiện **ý định thứ hai**, tạo command ID khác và nhận authorization/quota tương ứng.

### 20.5. Không retry mọi HTTP method một cách vô điều kiện

Một reverse proxy tự retry `POST` sau khi upstream đã thực hiện side effect có thể gây duplicate. Với các operation không idempotent, proxy/client cần hiểu chính sách retry; **server phải chịu được retry trong thực tế** và không dựa duy nhất vào việc tắt retry ở client.

## 21. Integrity và authorization tại thời điểm thi hành

Command replay defense là một phần **integrity**, nhưng quyền quyết định không thể bị bỏ qua.

### 21.1. Đừng lấy idempotency key thay permission

```text
Same key + same payload + existing result
  DOES NOT imply current caller may view result.

Valid signature + fresh nonce
  DOES NOT imply actor may approve refund.
```

Resource server phải kiểm issuer, identity, audience, action, tenant, resource, approval/SoD và state theo policy. Cùng một signed command được gửi lại từ **recipient không có quyền** không thể thành công chỉ vì chữ ký của lệnh ban đầu hợp lệ, trừ khi protocol thực sự định nghĩa một bearer/delegated capability có scope/expiry rõ.

### 21.2. Function-level authorization đi trước effect

Một user `viewer` gọi endpoint `POST /admin/export-all` với idempotency key mới: ledger không nên “cấp” quyền vì key chưa tồn tại. Server phải từ chối theo **function permission** và không enqueue/export.

### 21.3. Kiểm business invariant ở nơi có thẩm quyền

Ví dụ approval refund yêu cầu:

```text
authenticated actor
AND permission refund.approve
AND actor khác creator nếu SoD cấm self-approval
AND refund thuộc đúng tenant/resource
AND amount nằm trong limit và ngân sách còn đủ
AND request.status == PENDING
AND approval/version còn hiệu lực
AND command identity chưa được commit trái hợp đồng
```

Một unique command ID không ngăn actor tạo nhiều ID để vượt hạn mức nếu domain không kiểm tổng tiền/approval.

### 21.4. Signed command và delegated rights

Một command có chữ ký từ issuer đáng tin chỉ chứng minh issuer đã phát thông điệp theo key/trust policy. Resource server vẫn phải kiểm:

- `issuer` có thẩm quyền phát lệnh loại này?
- `audience` đúng resource server và environment?
- `subject/actor/workload` có đúng principal/holder?
- `action/resource/tenant` được bind trong chữ ký, không bị thay sau ký?
- `expiresAt`/nonce/sequence còn hợp lệ?
- Quyền còn hiệu lực hay có chính sách approval snapshot/revocation?

Không để cùng signed command hợp lệ ở **staging** tự động có quyền ở **production** vì hai môi trường chia sẻ một CA/signing key.

### 21.5. Audit attempt khác audit outcome

Một command có thể xuất hiện 12 attempts nhưng chỉ một business effect:

```text
commandId=cmd-3b7f
attempts_received=12
authz_decisions=12
business_transitions=1
provider_refunds=1 (được xác minh)
final_outcome=SUCCEEDED
```

Ghi attempt metadata/correlation mà không nhân bản raw tokens hoặc payload nhạy cảm. Trong audit, `REQUEST_ACCEPTED`, `POLICY_ALLOWED`, `PROVIDER_CALLED` và `EFFECT_CONFIRMED` là các sự kiện khác nhau.

## 22. Data protection và secret lifecycle trong chống replay

Một giải pháp chống replay có thể tạo thêm dữ liệu nhạy cảm: raw request bodies trong ledger, full message trong DLQ, provider token trong logs, signing keys trong worker. Điều đó không được chấp nhận chỉ vì “để phục vụ debug”.

### 22.1. Lưu dữ liệu tối thiểu

| Dữ liệu | Có thể lưu | Nên tránh |
| --- | --- | --- |
| Idempotency key | Bản đã chuẩn hóa/giới hạn và scope theo principal/tenant | Coi key là secret/role không cần AuthZ |
| Request identity | Action, resource ID, payload digest | Raw PII, password hoặc private key |
| Ledger result | Order/refund ID, safe status | Access token, signed URL dài hạn |
| Webhook event | Verified event ID, provider account, outcome | Full raw webhook body lâu dài nếu không cần |
| Job execution | Lease, fencing, status, error category | Credential provider trong message |
| Audit | Actor, executor, decision, outcome | Authorization header, session cookie, raw HMAC secret |
| Retry/DLQ | Event ID và metadata cần điều tra | Full entity hoặc token được log vô hạn |

### 22.2. Hash không tự làm thông tin vô hại

Một SHA-256 của email hay ID miền nhỏ có thể dễ đối chiếu. Với payload digest, nên giới hạn ai được đọc và dùng mục đích **so khớp duplicate**, không coi nó là dữ liệu hoàn toàn không nhạy cảm.

### 22.3. Retention khác nhau theo store

- Nonce store có thể cần giữ trong replay window và thời gian trễ hợp lệ.
- Idempotency ledger cần giữ trong client retry/attack window theo contract.
- Domain state như refund đã thực hiện có thể cần retention dài theo nghiệp vụ/quy định.
- Inbox event IDs cần tồn tại tương xứng với khả năng broker replay/redelivery.
- Provider reconciliation references cần đủ lâu để đối soát những trường hợp không rõ kết quả.
- Logs/DLQ cần policy khác, không mặc định sao chép toàn bộ ledger.

Không thể chọn một TTL cố định áp dụng cho mọi loại. **Hết TTL ở cache không được tạo quyền nhân đôi side effect.**

### 22.4. Secret rotation và signed-command verification

Nếu ký lệnh bằng HMAC hoặc private key:

- Key rotation có thể cần chấp nhận key version cũ **trong một overlap window được duyệt**, không vô hạn.
- Replay cache/nonce state phải phù hợp các key versions và issuers được chấp nhận.
- Nếu signing key bị lộ, cần **revoke/retire** và giảm phạm vi lệnh cũ, không chỉ thêm key mới.
- Chữ ký mới không làm command cũ tự hết hạn nếu verifier còn chấp nhận issuer/key/TTL.
- Private keys/secret không đưa vào event, log hay image layer.

### 22.5. Database backup/restore và replay state

Khôi phục DB từ snapshot có thể đưa ledger/quyền về trạng thái cũ, trong khi provider đã xử lý các lệnh sau snapshot. Khi restore cần:

1. Xác định mốc khôi phục và những command outcomes có thể thiếu.
2. Reconcile với provider/source of truth trước khi mở lại retries.
3. Áp dụng deletion/revocation/approval changes phù hợp.
4. Tránh replay outbox events để **gọi lại effect** đã xảy ra.
5. Kiểm message IDs/sequence/epochs khi consumer khởi chạy lại.

Không giả định một backup đầy đủ sẽ khôi phục cả trạng thái của **external provider**.

## 23. Ma trận kiểm thử chống replay command

Một bài kiểm thử chỉ gửi hai request liên tiếp rồi quan sát một response `200` **chưa đủ**. Cần kiểm **tác dụng thật ở business state, provider, queue, inbox/outbox và audit**, đặc biệt trước/sau thời điểm commit.

### 23.1. Negative tests theo đường tấn công

| STT | Trường hợp | Hành vi cần chứng minh |
| --- | --- | --- |
| 1 | Cùng key + cùng payload gọi hai lần liên tiếp | Một logical business effect, kết quả lặp nhất quán |
| 2 | Hai request **đồng thời** cùng key/payload | Atomic claim chỉ cho một execution; request còn lại thấy PROCESSING/result |
| 3 | Cùng key nhưng payload khác amount | Conflict; không cập nhật nghiệp vụ từ payload thứ hai |
| 4 | Cùng key nhưng khác currency/recipient | Conflict; không diễn giải thành cùng intent |
| 5 | Cùng key từ principal khác | Không lộ result/không chiếm key trái scope |
| 6 | Cùng key ở tenant khác | Không cross-tenant suppression hoặc disclosure |
| 7 | Cùng key cho action khác | Scope operation tách biệt, AuthZ vẫn áp dụng |
| 8 | User không có function permission | Không enqueue hoặc gọi provider dù key chưa từng dùng |
| 9 | Caller có action permission nhưng sai resource | DENY theo owner/resource policy |
| 10 | Replay sau khi role/approval bị thu hồi | Theo revocation semantics; không tự ALLOW từ key đã thấy |
| 11 | Signature HMAC bị sửa body | MAC verify thất bại; không ghi outcome |
| 12 | Signature hợp lệ nhưng timestamp ngoài window | Từ chối theo freshness policy |
| 13 | Chữ ký hợp lệ, cùng event ID redeliver trong window | Inbox/domain state không tạo effect thứ hai |
| 14 | Timestamp tương lai quá ngưỡng | Từ chối, không nới cửa sổ vô hạn |
| 15 | Nonce được gửi trùng khi request đầu đang xử lý | Atomic consume không cho hai executions |
| 16 | Nonce của caller A trùng với caller B | Không gây nonce poisoning nếu namespace độc lập |
| 17 | Command sai audience/environment | Không dùng signed command staging ở production |
| 18 | Device sequence cũ | Bị từ chối hoặc xử lý stale theo contract |
| 19 | Hai worker tranh chấp lease/job | Fencing/conditional transition từ chối stale write |
| 20 | Worker crash sau DB commit nhưng trước ACK | Broker redelivery không nhân đôi domain state |
| 21 | Worker crash sau provider success trước DB completion | Reconcile/đồng provider key; không gọi effect mới bằng key khác |
| 22 | Provider timeout với outcome không rõ | Trạng thái UNKNOWN, không suy thành failure chắc chắn |
| 23 | Outbox dispatcher publish hai lần | Consumer inbox dedup cùng event ID |
| 24 | Event replay/backfill cho projection | Không gọi payment/email API ngoài replay contract |
| 25 | Dọn ledger sau TTL rồi phát lại command | Domain invariant ngăn effect trái chính sách |
| 26 | Multi-region simultaneous claim | Một nơi có thẩm quyền hoặc provider dedup; không có double effect |
| 27 | Broker DLQ requeue event cũ | Kiểm idempotency/authorization trước execution |
| 28 | Signed command dùng key đã bị retire/revoke | Từ chối theo trust policy/expiry thực |
| 29 | Hệ thống dedup store unavailable | Không fail-open để charge/approve |
| 30 | Restore snapshot ledger cũ + replay outbox | Reconciliation ngăn tạo external effect trùng |
| 31 | Duplicate JSON keys / canonicalization mismatch | Parse/validate hoặc conflict có kiểm soát |
| 32 | 0-RTT early data replay mutation tài chính | Từ chối early data hoặc app-level replay guard |
| 33 | Duplicate response khi quyền xem resource đã bị revoke | Không trả PII/capability từ cached result ngoài scope |
| 34 | Key dài/tần suất cao gây DoS trên ledger | Size/quota/rate limits, không tiêu thụ vô hạn |
| 35 | Replay sang endpoint GraphQL/CLI nội bộ | Cùng domain invariant dù entry point khác |
| 36 | Caller tự khai `alreadyProcessed=false` hoặc `isAdmin=true` | Không ảnh hưởng quyết định ledger/AuthZ |

### 23.2. Positive tests không được bỏ quên

1. Request mới được xác thực, có quyền và business state hợp lệ → effect được tạo đúng một lần.
2. Retry cùng key/payload sau timeout → nhận kết quả hoặc trạng thái job đã có, không bị lỗi dữ liệu.
3. Hai intent khác nhau với **hai key khác** và đủ quyền → cả hai được xử lý khi business invariant cho phép.
4. Một explicit `resend-notification` có approval/quota → tạo **intent mới** thay vì bị dedup sai.
5. Webhook provider hợp lệ, chưa xử lý, timestamp trong window → cập nhật state và ACK theo contract.
6. Worker restart/rebalance → tiếp tục/recover job chưa hoàn tất mà không lặp external side effect trái chính sách.
7. Sequence number mới/epoch đúng → command áp dụng theo thứ tự/contract.
8. Provider trả definitive failure → lưu FAILED_FINAL, retry cùng key không tạo charge/refund mới.
9. Reconciliation tìm thấy provider success → đánh dấu success mà không issue lệnh mới.
10. Broker replay để rebuild projection → read model được tái dựng mà không tái phát email/refund.

### 23.3. Ví dụ integration test concurrency

```ts
describe("refund command idempotency", () => {
  it("executes only one logical refund under concurrent replay", async () => {
    const principal = await fixtureAuthorizedRefundActor("tenant-A");
    const idemKey = "idem-refund-test-901";
    const cmd = {
      refundId: "refund-test-901",
      amountMinor: 500000,
      currency: "VND"
    };

    // Test server thật với DB unique constraint / transactional handler.
    const [a, b] = await Promise.all([
      apiClient.as(principal).post("/refunds/execute", cmd, idemKey),
      apiClient.as(principal).post("/refunds/execute", cmd, idemKey)
    ]);

    expect([a.status, b.status].every(
      (status) => [200, 202, 409].includes(status)
    )).toBe(true);

    const state = await refundStore.findById(cmd.refundId);
    expect(state.logicalExecutionCount).toBe(1);
    expect(await fakeProvider.refundCountFor(cmd.refundId)).toBe(1);
  });

  it("rejects same key used with a different amount", async () => {
    const principal = await fixtureAuthorizedRefundActor("tenant-A");
    const idemKey = "idem-refund-test-902";

    await apiClient.as(principal).post("/refunds/execute", {
      refundId: "refund-test-902",
      amountMinor: 10000,
      currency: "VND"
    }, idemKey);

    const replay = await apiClient.as(principal)
      .post("/refunds/execute", {
        refundId: "refund-test-902",
        amountMinor: 20000,
        currency: "VND"
      }, idemKey);

    expect(replay.status).toBe(409);
    expect(await fakeProvider.refundCountFor("refund-test-902")).toBe(1);
  });
});
```

Đây là **pseudocode cho test runner/fixtures**. Status `409` có thể là kết quả hợp lệ cho request đang xử lý theo API contract, nhưng **không được** là một `409` trả sau khi side effect trùng đã xảy ra. Kiểm tra **provider calls, DB transitions và outbox events**, không chỉ status.

### 23.4. Fault injection ở các mốc quan trọng

Các điểm nên inject crash/timeout trong sandbox có quyền:

```text
T1: trước atomic claim
T2: sau claim, trước domain DB write
T3: sau domain DB write, trước COMMIT
T4: sau COMMIT, trước HTTP response
T5: sau commit outbox, trước publish
T6: sau broker publish, trước mark-dispatched
T7: sau consumer business commit, trước broker ACK
T8: sau provider xử lý, trước worker nhận response
T9: sau provider response, trước persist outcome
T10: sau revoke/grant expiry nhưng trước job execution
T11: ngay khi lease A hết hạn và worker B nhận lease
T12: trong lúc hai regions cùng claim một key
```

**Từng điểm là một failure mode khác nhau.** Một test với timeout ở T4 không chứng minh hệ thống xử lý được T8, nơi provider có thể đã thực hiện giao dịch nhưng outcome chưa được ghi.

### 23.5. Test với enforcement thực, không chỉ mock

- Dùng unique constraint/transaction trên DB test thật, không thay bằng Map trong process.
- Chạy **hai hoặc nhiều instances** cùng thực hiện command; tránh test chỉ trong một process.
- Thử database failover, process restart, broker redelivery và DLQ requeue có kiểm soát.
- Dùng provider sandbox/fake có **idempotency semantics và timeout modes** phản ánh hợp đồng thực tế.
- Kiểm actual permissions của worker và resource server, không chỉ mock `canExecute()`.
- Kiểm replay cache persistence/failover và tenant namespaces.
- Dùng synthetic data; không tạo refund/charge thật hay tác động khách hàng production ngoài quy trình được cho phép.

## 24. Monitoring, metrics và ứng phó sự cố replay

### 24.1. Sự kiện nên theo dõi

| Tín hiệu | Mục đích |
| --- | --- |
| Repeated command ID within window | Hiểu tỷ lệ retry hoặc replay có chủ đích |
| Key reuse with payload mismatch | Phát hiện client bug hoặc abuse |
| Large number of expired/stale nonces | Phát hiện clock issues, replay attempts |
| Concurrent claims for one business operation | Đánh giá race, double-click, duplicate delivery |
| Ledger PROCESSING quá lâu | Phát hiện worker crash/stuck jobs |
| NEEDS_RECONCILIATION tăng | Provider timeout/unknown outcome |
| Outbox publish retry / inbox duplicate count | Theo dõi at-least-once delivery |
| Provider duplicate or conflicting business references | Cảnh báo mất invariant bên ngoài |
| Stale fencing token rejected | Phát hiện worker cũ còn ghi |
| Replay after authorization revoke | Tìm stale grants hoặc đường bypass |
| Cross-tenant/cross-operation key conflicts | Phát hiện namespace/policy lỗi |
| Replay cache eviction/TTL drift | Giảm nguy cơ command cũ được nhận lại |

**Không ghi payload thô trong metrics labels** và tránh dùng raw idempotency keys/PII làm nhãn có cardinality rất cao. Những key/ID cần điều tra có thể được ghi ở audit được phân quyền, với retention có hạn.

### 24.2. Audit nên phân biệt attempt và effect

```json
{
  "event": "refund.command_attempt",
  "commandId": "cmd-3b7f",
  "actorId": "verified-user-17",
  "executorId": "refund-worker-prod",
  "tenantId": "tenant-A",
  "resourceId": "refund-271",
  "operation": "refund.execute",
  "dedupDecision": "DUPLICATE_COMPLETED",
  "authzDecision": "ALLOW",
  "businessOutcome": "SUCCEEDED_ALREADY",
  "providerReference": "provider-ref-safe-91"
}
```

Các định danh vẫn có thể là metadata nhạy cảm; chỉ log trường cần thiết. Không log raw payment credentials, private keys, access tokens, provider request payload chứa PII hoặc signed URL.

### 24.3. Khi nghi ngờ đã thực thi trùng

1. **Cô lập đường nhận lệnh:** giới hạn API/queue consumer/provider credentials theo quy trình, không xóa chứng cứ.
2. **Truy logical intent:** command IDs, idempotency key scope, actor, tenant, resource, provider reference.
3. **Đối chiếu outcomes:** local ledger, domain state, outbox/inbox và source of truth ở provider.
4. **Xác định timeline:** retry, T8/T9 timeout, worker restarts, broker redelivery, policy/role changes.
5. **Ngăn side effect tiếp theo:** dừng các command chưa rõ outcome và chuyển reconciliation khi phù hợp.
6. **Hoàn tác/bù trừ theo nghiệp vụ:** với payment, dùng quy trình hoàn tiền/đảo bút toán được phê duyệt, không tự tạo các lệnh “đảo” thiếu kiểm soát.
7. **Sửa invariant và test:** thêm constraints/ledger/provider idempotency/negative tests tại điểm bypass.
8. **Review quyền và bảo vệ secrets:** nếu replay có yếu tố kẻ tấn công, xem token/signing key/grant bị lộ, revoke/rotate và điều tra bản sao.

Một sự cố replay có thể là **bug vận hành hoặc tấn công có chủ đích**. Audit cần đủ chứng cứ để phân biệt mà không phát tán thêm dữ liệu nhạy cảm.

## 25. Migration từ handler “mỗi request một effect”

Ứng dụng cũ có thể gọi provider trực tiếp từ controller và chỉ ghi result sau đó:

```text
POST /refund
  -> paymentProvider.refund()
  -> saveRefundResult()
  -> HTTP 200
```

Nếu timeout/crash giữa hai bước, retry dễ gây trùng. Thay đổi cần có lộ trình, không nên đặt một cache memory dedup lên đầu controller rồi kết luận đã an toàn.

### 25.1. Giai đoạn chuyển đổi

**Bước 1 — Command inventory.** Liệt kê operations có side effect: payment/refund, order, publish, share, role assignment, export, email, job. Ghi entry point REST/GraphQL/queue/CLI, retry semantics, provider và owner.

**Bước 2 — Business invariants.** Với từng operation xác định điều gì không được lặp, điều gì có thể cố ý lặp, trạng thái nào là final và cần approval/AuthZ gì.

**Bước 3 — Identity contract.** Định nghĩa command ID, idempotency key scope, resource/business operation ID, canonical payload, issuer/audience/tenant và TTL.

**Bước 4 — Database enforcement.** Tạo unique constraints, conditional transitions, command ledger và indexes; kiểm transaction/isolation dưới concurrent load.

**Bước 5 — Tách side effects.** Ghi intent và outbox cùng transaction; dispatcher/worker dùng inbox/lease/fencing khi cần, provider key ổn định và reconciliation.

**Bước 6 — Chuẩn hóa API.** Client giữ key qua retries; response contract cho processing/completed/conflict/unknown outcome; không cấp key mới tùy ý sau timeout.

**Bước 7 — Bảo vệ ingress.** Webhook verify raw bytes/signature/timestamp, ID dedup; queue producer/consumer identity và grant ở consumer.

**Bước 8 — Chuyển từng consumer.** Đảm bảo legacy route/GraphQL/CLI cũng đi qua domain handler có replay controls; không giữ direct provider call bypass.

**Bước 9 — Negative/chaos tests.** Inject crash trước/sau commit/provider call, concurrent requests, redelivery, wrong tenant/payload, revoke/expiry và multi-region nếu có.

**Bước 10 — Bảo vệ lịch sử.** Backfill ledger từ domain/provider state khi khả thi; không mặc định command cũ chưa có key là lệnh mới.

**Bước 11 — Rollout và rollback an toàn.** Theo dõi duplicate/conflict metrics và business outcomes, giữ khả năng reconcile; không rollback sang đường gây external duplicate trái policy.

**Bước 12 — Vận hành.** Có owner cho TTL, reprocessing, DLQ, manual repair, incident response và provider contract changes.

### 25.2. Không dùng hai handler độc lập

Nếu `/v1/refund` dùng direct provider call còn `/v2/refund` dùng ledger, attacker hoặc client lỗi sẽ chọn đường `v1`. Trong migration, các versions cần cùng **domain invariant/provider idempotency strategy**, hoặc vô hiệu hóa operation cũ theo kế hoạch đã kiểm.

### 25.3. Backfill có thể nguy hiểm

Nếu quá trình migration quyết định mọi refund cũ không có `commandId` là “chưa xử lý”, việc chạy lại toàn bộ có thể tạo refund mới. Cần mapping từ **business operation identity sang provider references/outcomes**, và đánh dấu tình huống chưa rõ để reconciliation.

### 25.4. Policy và schema version

Một command `refund.execute.v1` có thể có semantics khác `v2`. Version phải được xét trong canonical payload và permission/policy; không tự giải mã v1 như v2 nếu bỏ qua field mới quan trọng như `destinationAccountId`.

Nếu có lúc nhiều versions hợp lệ, phải chứng minh **cùng intent không được thực thi hai lần xuyên versions** khi hai command cùng trỏ một business operation.

## 26. Bài thực hành: refund bị thực hiện hai lần

### 26.1. Hệ thống ban đầu

```text
Client → Billing API → PostgreSQL → Queue → Refund Worker → Provider
                     |              |
                     |              └─ DLQ + retry
                     └─ Auditing

Điều kiện hiện tại:
  1. Client sinh random idempotency key mới mỗi lần retry.
  2. Billing API SELECT cache xem key đã tồn tại rồi gọi refund.
  3. Cache đặt trong bộ nhớ của từng pod, không có DB unique constraint.
  4. API ghi refund result sau khi gọi provider.
  5. Provider request không dùng stable idempotency key.
  6. Broker có at-least-once delivery; consumer ACK sau khi gọi provider.
  7. DLQ lưu toàn bộ raw payment payload và Authorization header.
  8. Webhook receiver chỉ verify HMAC, không kiểm timestamp/event ID.
  9. Worker A hết lease nhưng vẫn ghi object sau Worker B.
 10. Job event mang tenantId/role do producer tự khai.
 11. Policy cache ALLOW sống một ngày sau khi approval bị revoke.
 12. Multi-region active-active dùng hai local Redis caches.
 13. TTL idempotency của provider không được kiểm chứng.
 14. Khi dedup store timeout, hệ thống thực thi refund để giữ uptime.
 15. Rebuild projection từ event store cũng gửi email/refund side effect.
 16. Backup restore có thể làm mất ledger events sau snapshot.
```

### 26.2. Nhiệm vụ

1. Vẽ một **trust-boundary/data-flow diagram** và chỉ rõ các nơi replay có thể xảy ra: client, proxy, queue, webhook, region, restore.
2. Liệt kê ít nhất **10 failure modes** và đánh giá tác động tới integrity/authorization/confidentiality.
3. Xác định business invariant: refund theo `refundId`/approval có thể được thực hiện bao nhiêu lần, tổng amount được giới hạn ra sao?
4. Định nghĩa **command identity contract**: key scope, actor/tenant, operation, resource, payload digest, TTL và authorized result access.
5. Viết bảng `command_idempotency` cùng unique constraint; mô tả xử lý concurrency, completed và conflicting payload.
6. Thiết kế transactional outbox/inbox và cơ chế provider idempotency + reconciliation khi outcome không rõ.
7. Thiết kế webhook verification: raw body, key rotation, signature, timestamp, event ID dedup và business state.
8. Chọn lease/fencing policy và giải thích tại sao chỉ lease timeout không chặn stale worker.
9. Chọn multi-region strategy có thể đáp ứng at-most-one external effect theo contract, nêu tradeoff latency/availability.
10. Sửa AuthZ: actor, tenant, resource, function permission, approval/SoD và job grant tại lúc xử lý.
11. Đặt retention cho ledger/nonce/inbox/DLQ/audit và giải thích replay sau TTL.
12. Viết ít nhất **12 negative tests, 5 positive tests**, ba fault-injection checkpoints và một test không tạo side effect khi DENY.
13. Lập migration plan không tạo duplicate khi chuyển v1→v2 hoặc backfill.
14. Ghi ADR với phương án không chọn và rủi ro còn lại.

### 26.3. Gợi ý lời giải

**Invariants:** mỗi approved `refundId` có tối đa một logical provider refund; tổng các khoản hoàn không vượt phần đã thanh toán; refund chỉ dành cho đúng merchant/tenant/currency/recipient. Một `idempotencyKey` chỉ có ý nghĩa sau khi scope theo principal/operation/resource và bind payload.

**Flow:** Billing API kiểm user/function/tenant/approval; tạo refund intent + outbox trong transaction. Worker có job grant, claim bằng lease/fencing, dùng **provider key được gắn bền vững với refund intent**; sau outcome lưu state có điều kiện. Khi timeout, chuyển reconciliation chứ không dùng key mới. Provider webhook xác thực rồi dedup và map đúng refund ID.

**Mở rộng:** Một unique constraint ở primary DB có thể chặn concurrent claims cùng region; với multi-region active-active phải có single-writer/strong consistency hoặc provider-side idempotency bảo vệ external effect. Worker không nhận role từ message, không có DB/secret admin credential và không tự sửa policy.

**Bằng chứng kiểm thử:** Hai request đồng thời chỉ có một provider refund; conflict amount bị chặn; worker crash T8/T9 không tạo effect mới; event duplicate và webhook duplicate không tạo state transition trùng; grant sai tenant/expired bị từ chối; replay sau TTL vẫn không vượt business invariant; restore/backfill không gọi provider mới.

**Rủi ro còn lại:** Provider có thể có giới hạn idempotency/lookup hoặc sự cố ngoài kiểm soát; khi không rõ outcome, phải chọn không thực hiện thêm effect cho tới khi đối soát, chấp nhận chậm xử lý. Legitimate principal vẫn có thể tạo **intent mới** và làm việc trong quyền được cấp; cần quota, approval và anomaly detection.

## 27. Architecture Decision Record (ADR) mẫu

```text
ADR-113: Chống replay command cho luồng refund và export

Bối cảnh:
- REST, GraphQL, queue, webhooks và workers có thể nhận duplicate
  requests/events do network retries, broker at-least-once và RCE.
- Refund/payment và export có external side effects không rollback
  cùng transaction với local database.
- API đang dùng in-memory cache dedup, không đủ trước concurrent
  multi-instance, restart, failover và delayed replay.
- Chữ ký/MAC và TLS chỉ xác thực và bảo vệ nội dung/kênh, không tự
  chứng minh command chưa được xử lý hoặc caller còn quyền.

Quyết định:
- Mỗi business operation có stable logical command/business ID,
  idempotency key scope theo identity/tenant/operation và payload
  digest theo canonical schema version đã xác minh.
- AuthN/AuthZ kiểm actor, issuer/audience, function permission,
  tenant/resource, approval/SoD và trạng thái tại nơi thực thi.
- Command ledger dùng durable storage và DB unique constraint/
  transactional enforcement, không dùng local process cache làm
  nguồn sự thật cho side effects quan trọng.
- Cùng key/payload: trả result/status phù hợp, không tạo effect mới;
  cùng key/payload khác: conflict; key ở scope khác phải kiểm quyền.
- Domain constraints/conditional transitions bảo vệ business
  invariant ngay cả khi caller tạo key mới hoặc dedup TTL hết hạn.
- DB-only effects và ledger completion ghi cùng transaction khi có
  thể; không gọi external provider bên trong DB transaction dài.
- Business state + outbox được commit atomically; inbox consumer
  dedup event IDs và domain updates trong transaction phù hợp.
- External provider được gọi với stable provider idempotency key/
  business reference nếu hợp đồng hỗ trợ; ambiguous timeout
  chuyển NEEDS_RECONCILIATION, không phát lệnh mới bằng key khác.
- Webhook dùng verify signature/MAC trên raw body đúng protocol,
  kiểm freshness/nonce nếu hỗ trợ, event ID dedup và business state.
- Workers dùng job grant, lease/fencing khi cần; stale worker
  không được ghi dữ liệu trái ownership/policy.
- Multi-region chỉ cho một logical owner hoặc global atomic claim
  theo đảm bảo nền tảng; nếu không xác minh được quyền owner,
  ưu tiên an toàn trước external effect.
- Replay/backfill để rebuild projection không kích hoạt side effects.
- Retention cho nonce, ledger, inbox và reconciliation phải khớp
  replay/retry windows và business invariants; cleanup có owner.
- Dedup/Policy Service unavailable không fail-open; có audit
  attempts, decisions, execution và provider outcome tối thiểu.

Phương án không chọn:
- Chỉ kiểm chữ ký webhook hoặc chỉ bật TLS.
- Chỉ dùng timestamp 5 phút, không kiểm nonce/event ID đã xử lý.
- SELECT rồi INSERT qua hai statements không có unique constraint.
- Dùng in-memory Map hoặc Redis cache không xét persistence/failover
  để bảo đảm money movement.
- Chỉ tin exactly-once flag của broker cho provider call.
- ACK message trước execution như cách chống duplicate, chấp nhận
  mất command sau crash.
- Retry payment bằng idempotency key mới sau timeout mơ hồ.
- Giữ shared admin credential và tin role/tenant trong message.

Đánh đổi:
- Thêm ledger, state machine, indexes, outbox/inbox, quota và audit.
- Có lock/consistency/latency cost và nhu cầu retention storage.
- Provider reconciliation có thể làm hoàn tiền chậm khi outcome
  không chắc chắn hoặc provider API không cung cấp lookup.
- Global atomic claim/primary routing có thể giảm availability
  trong network partitions; cần failover theo policy.
- Client phải giữ idempotency key qua retries và hiểu status
  processing/conflict/unknown outcome.

Kiểm thử chấp nhận:
- Concurrent duplicate requests chỉ tạo một logical business effect.
- Reuse key với payload khác bị từ chối; các scope tenant/actor/action
  không lộ dữ liệu hoặc chiếm key của nhau.
- Function/resource authorization DENY trước mọi side effect.
- Crash trước/sau DB COMMIT, broker ACK và provider call không tạo
  external duplicate trái policy sau retry/reconciliation.
- Webhook có MAC sai, timestamp stale, event duplicate bị chặn.
- Worker stale fencing token không ghi được sau lease takeover.
- Replay sau TTL, cross-region race và restore/backfill không vượt
  domain invariant; không gọi provider khi chỉ rebuild projection.
- Dedup store/Policy Service outage không làm hệ thống fail-open.
- Legitimate retries trả logical result và legitimate new intents
  vẫn hoạt động theo quota/approval.
- Audit nối được command ID, actor, executor, decision/outcome
  không log raw secret, token, PII hoặc signed URL.

Rủi ro còn lại:
- Provider/idempotency semantics có thể có TTL/identity giới hạn;
  cần hợp đồng, giám sát và reconciliation định kỳ.
- Không phải external side effect nào cũng rollback/undo được.
- Worker đang giữ grant hợp lệ vẫn có thể lạm dụng trong scope đó;
  cần least privilege, time limits, quotas và giám sát.
- Issuer, DB primary, provider, Job Service và control plane là
  các điểm thẩm quyền chung cần bảo vệ và ứng cứu độc lập.
```

## 28. Checklist thiết kế chống replay command

### 28.1. Threat model và business invariants

- [ ] Đã liệt kê commands có side effects quan trọng, không chỉ HTTP routes.
- [ ] Đã kiểm REST, GraphQL, gRPC, WebSocket, queue, webhook, CLI, scheduled jobs và external provider calls.
- [ ] Với mỗi command, đã định nghĩa **một logical intent** là gì và khi nào intent mới hợp lệ.
- [ ] Có invariant rõ: một refund/order/grant/voucher được xử lý bao nhiêu lần, trong giới hạn nào?
- [ ] Đã phân biệt repeat request, legitimate retry, malicious replay và authorized new command.
- [ ] Đã đánh giá attacker dùng request đã ký hợp lệ, key collision, concurrency, cross-tenant và delayed replay.
- [ ] Đã xác định broker/provider/replay log semantics; không dựa vào chữ “exactly-once” không có phạm vi.

### 28.2. Identity, scope và canonical payload

- [ ] Command ID/idempotency key được sinh và tái sử dụng theo đúng contract của một intent.
- [ ] Key có format/size limits, scope theo principal/workload, tenant, operation hoặc business ID có chủ đích.
- [ ] Ledger scope không cho caller khác đọc result hoặc chiếm namespace của nhau.
- [ ] Same key + different canonical payload bị chặn, không lặng lẽ chạy payload mới.
- [ ] Canonical schema định nghĩa version, trường quan trọng, encoding, order, number/Unicode normalization và duplicate field policy.
- [ ] Không dùng hash không khóa như bằng chứng AuthN hoặc coi digest là dữ liệu tự động ẩn danh.
- [ ] Principal/tenant/action/resource lấy từ verified context, không tin client tự khai.
- [ ] Signed command/webhook bind issuer, audience, action, resource, payload, timestamp/nonce theo protocol.
- [ ] Key rotation, trust anchors và quyền issuer có owner, TTL và revocation policy.

### 28.3. Dedup và transactional integrity

- [ ] Có durable idempotency ledger hoặc domain mechanism tương đương; không dựa duy nhất vào cache per-process.
- [ ] Database unique constraints/atomic claim/row locks được test dưới concurrent load.
- [ ] Duplicate state phân biệt PROCESSING, COMPLETED, FAILED_FINAL và NEEDS_RECONCILIATION khi phù hợp.
- [ ] Không có race `SELECT rồi side effect` trước khi unique claim được cưỡng chế.
- [ ] Business state transition dùng conditional update/version/transaction khi cần.
- [ ] Ledger completion và DB-only effect commit cùng transaction khi có thể.
- [ ] Outbox state + event commit atomically; dispatcher được phép retry và consumer dedup.
- [ ] Inbox dedup scope theo consumer/event, trong transaction với domain update khi phù hợp.
- [ ] Outbox/inbox không đưa raw credential, full PII hoặc signed URLs vào logs/DLQ ngoài policy.
- [ ] Ledger TTL khác domain invariant; sau cleanup không có đường phát lại gây tác động trái chính sách.

### 28.4. External effects và workers

- [ ] External provider hỗ trợ idempotency/lookup tới đâu đã được **xác minh theo contract thực**.
- [ ] Provider idempotency key là ổn định theo business intent và được giữ qua retries/crashes.
- [ ] Timeout/unknown response không tự hiểu là failure; có reconciliation và manual resolution được kiểm soát.
- [ ] Không giữ DB transaction lock trong suốt network call tới provider chỉ để “đảm bảo atomicity”.
- [ ] Job worker xác thực workload identity và grant theo job/action/tenant/resource/expiry.
- [ ] Lease/job ownership có recovery; fencing được kiểm ở nơi thực thi effect khi cần.
- [ ] Stale worker không thể ghi output/state sau khi một owner mới được công nhận.
- [ ] Broker retry, redelivery, DLQ requeue và message replay không nhân đôi external effect.
- [ ] Webhook raw body/MAC/chữ ký/timestamp/event ID được verify đúng protocol trước state mutation.
- [ ] Mọi command replay để rebuild projection không gọi provider hoặc phát lại notification trái thiết kế.

### 28.5. Multi-region, failure và authorization

- [ ] Với active-active/multi-region, atomic claim/unique owner semantics đã được kiểm trong partition/failover.
- [ ] Không coi eventually consistent local caches là global uniqueness guarantee.
- [ ] Sequence/epoch policy xác định stale, out-of-order và reset/reinstall rõ ràng.
- [ ] Function-level và resource-level AuthZ được thực thi trước side effects, kể cả duplicate result access.
- [ ] Approval, separation of duties và revocation semantics được kiểm ở thời điểm hợp lệ.
- [ ] Token sai issuer/audience/subject/TTL bị từ chối dù idempotency key trùng.
- [ ] Dedup/Policy Service outage không tạo đường fail-open.
- [ ] Client/proxy retry policy giữ cùng key cho cùng intent, dùng backoff và xử lý unknown outcome rõ.
- [ ] Restore backup và replay events có reconciliation với provider/outbox/inbox trước khi chạy side effects.
- [ ] Metrics/audit ghi attempts, dedup decisions, business outcomes và provider refs mà không log secrets.

### 28.6. Kiểm thử và vận hành

- [ ] Có negative tests same key/same payload concurrent, same key/different payload, cross-principal/tenant/action.
- [ ] Có positive tests retry hợp lệ và intent thứ hai được phép.
- [ ] Có tests replay sau expiry/TTL và sau revoke/grant expiry.
- [ ] Có tests HMAC/signature sai, nonce trùng, timestamp stale/future, sequence cũ và wrong audience.
- [ ] Có tests broker redelivery, outbox republish, worker crash/restart và external unknown outcome.
- [ ] Có fault-injection trước/sau DB commit, broker ACK và provider response.
- [ ] Có multi-instance/multi-region consistency tests nếu topology sử dụng, không chỉ unit test một Map.
- [ ] Có test không tạo side effect khi authorization DENY hoặc dedup store unavailable.
- [ ] Có test legacy route/GraphQL/queue/CLI không bypass domain enforcement.
- [ ] Có alert cho PROCESSING stuck, reconciliation backlog, provider mismatch và unusual replay rates.
- [ ] Có runbook ứng cứu duplicate effect và quy trình bù trừ được phê duyệt.
- [ ] ADR ghi rõ tradeoffs, owner, định nghĩa exactly-once theo phạm vi, retention và rủi ro còn lại.

## 29. Câu hỏi tự đánh giá

1. Replay command khác retry hợp lệ như thế nào?
2. Vì sao một request có TLS, JWT hoặc HMAC đúng vẫn có thể bị replay?
3. Function-level authorization có ngăn một command đã được phép bị lặp lại không? Cần thêm gì?
4. Nonce và timestamp ngăn những loại replay nào, và chưa giải quyết việc gì?
5. Vì sao timestamp trong cửa sổ 5 phút **không** chứng minh thông điệp chỉ được xử lý một lần?
6. Idempotency key nên được tạo khi nào và giữ ra sao qua retry?
7. Request ID, command ID và business resource ID khác nhau ở điểm nào?
8. Nếu cùng key nhưng khác amount/currency/recipient, server nên làm gì?
9. Vì sao tenant/principal/action phải được ràng buộc vào ledger namespace?
10. Một caller biết idempotency key của người khác có được xem kết quả hoàn tiền của người đó không?
11. Một key độc nhất có đủ để ngăn hai refund intent khác nhau vượt tổng hạn mức không?
12. At-most-once, at-least-once và effectively-once business outcome khác nhau thế nào?
13. Tại sao một cấu hình exactly-once trong broker không bảo đảm payment provider chỉ được gọi một lần?
14. Vì sao check `SELECT key exists` trước khi effect không đủ khi hai request tới đồng thời?
15. Unique constraint/transaction bảo vệ được điều gì, và không bảo vệ external provider effect nào?
16. Vì sao ledger status nên phân biệt PROCESSING, COMPLETED và NEEDS_RECONCILIATION?
17. Trong DB-only operation, ghi business state và ledger completion cùng transaction có lợi ích gì?
18. Outbox khác inbox ở mục đích nào? Vì sao dispatcher vẫn có thể publish trùng?
19. Nếu worker đã gọi provider thành công rồi crash trước ACK, chuyện gì xảy ra khi message được giao lại?
20. Vì sao retry provider bằng **key mới** sau timeout có thể nguy hiểm?
21. Nếu provider không hỗ trợ idempotency hoặc lookup, bạn có thể hứa “exactly one refund” không?
22. HMAC hợp lệ nhưng event ID đã xử lý có nên gây state transition mới không?
23. Vì sao phải xác minh webhook trên **raw bytes** theo protocol chính xác?
24. Một webhook timestamp không được bind trong chữ ký có còn đáng tin để chống replay không?
25. Nonce poisoning là gì, và scope nonce theo issuer/subject/audience giúp gì?
26. Clock drift tác động đến replay window ra sao? Fail-open khi đồng hồ lỗi có hợp lý không?
27. Hash hai payload JSON khác thứ tự key có thể gây vấn đề gì cho business idempotency?
28. Vì sao duplicate JSON fields hoặc canonicalization khác nhau giữa verifier/executor nguy hiểm?
29. Per-device sequence number giải quyết điều gì? Khi device reset, epoch có ích như thế nào?
30. Version của một document có thay authorization/approval cho việc publish không?
31. Lease hết hạn có tự chặn worker cũ đang pause rồi resume không? Fencing phải được kiểm ở đâu?
32. Nếu object store/provider không hiểu fencing token, có những cách nào khác để giảm duplicate effect?
33. Tại sao hai Redis caches active-active ở hai vùng chưa bảo đảm global unique claim?
34. Khi split-brain, vì sao dừng tạm side effect có thể an toàn hơn chấp nhận cả hai writers?
35. Replay event để rebuild projection có nên gọi lại provider để gửi thanh toán không?
36. Vì sao một command hoàn thành trước khi bị revoke không có nghĩa mọi result cached được phép trả vô hạn?
37. TTL của nonce, ledger, inbox, provider key và business state có cần giống nhau không?
38. Backup restore có thể khiến một command đã chạy “biến mất” khỏi local ledger như thế nào?
39. Test concurrency phải quan sát **business/provider side effects** gì ngoài HTTP status?
40. Hãy nêu bốn điểm crash/fault injection cần có để chứng minh an toàn trước replay.
41. Khi idempotency store lỗi, tại sao không được mặc định command là “mới”?
42. Nếu một user muốn thực sự gửi lại email lần thứ hai, nên mô hình hóa đó là retry hay intent mới?
43. Khi phát hiện duplicate refund, cần đối chiếu những nguồn sự thật nào?
44. Thiết kế một ADR về chống replay nên ghi những giả định provider, consistency, authorization và residual risks nào?

**Ghi nhớ:** **Chống replay command** là bảo vệ **ý định và tính đúng đắn của side effect** trước việc thông điệp bị gửi lại, đến muộn hoặc xử lý đồng thời. TLS/HMAC/chữ ký giúp xác thực và bảo vệ nội dung nhưng không tự ngăn một request hợp lệ được phát lại; nonce/timestamp/sequence giúp xác định freshness, còn **ledger bền vững, unique constraints, transaction, business state machine, outbox/inbox, provider idempotency, reconciliation và fencing** kiểm soát hậu quả. Hãy luôn kết hợp **AuthN/AuthZ theo tenant/action/resource, fail securely, least privilege, data minimization và negative tests với concurrency/crash**, để một command chỉ gây đúng hiệu ứng nghiệp vụ mà chính sách cho phép — ngay cả khi có retry, redelivery hoặc attacker cố tình replay.
