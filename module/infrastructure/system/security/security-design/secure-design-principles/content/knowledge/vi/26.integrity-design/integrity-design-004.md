# Idempotency trong thao tác thay đổi

Một khách hàng nhấn **Thanh toán** một lần. API nhận yêu cầu, gọi cổng thanh toán và chờ phản hồi. Nhà cung cấp đã ghi nhận giao dịch nhưng gói phản hồi bị mất trên đường mạng. Sau vài giây, client thấy timeout và gửi lại. API Gateway và SDK phía server cũng có cấu hình retry. Nếu mỗi lần thử được xem là **một lệnh thu tiền mới**, một ý định duy nhất có thể tạo ra nhiều lần thanh toán.

Sự cố tương tự xuất hiện khi hệ thống cấp quyền tài liệu hai lần, trừ tồn kho nhiều lần, tạo hai shipment, gửi hai email chứa link nhạy cảm, hoặc thực hiện lại một job từ dead-letter queue. Nguồn gốc không nhất thiết là attacker: **mạng, client, load balancer, queue và worker thường hoạt động theo cơ chế có thể gửi lại**. Tuy nhiên attacker có thể chủ động khai thác hành vi lặp để gây sai lệch trạng thái, chiếm tài nguyên hoặc vượt giới hạn.

Trong chương **Integrity design**, bài **“Idempotency trong thao tác thay đổi”** hướng dẫn thiết kế thao tác có side effect sao cho **lặp lại cùng một ý định nghiệp vụ không tạo thêm tác động ngoài hợp đồng**. Bài thuộc học phần *Secure Design Principles*: vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống**, đánh giá ranh giới tin cậy, giảm bề mặt tấn công và bảo vệ bất biến kiến trúc trước triển khai.

> **Nguyên tắc cốt lõi:** một request, attempt hoặc message được gửi lại **không tự là một ý định mới**, nhưng một idempotency key **không phải giấy phép truy cập**. Hệ thống phải xác định rõ operation nào đang được thực hiện, ai được phép thực hiện, effect nào đã xảy ra và dữ liệu nào có thể trả về.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **idempotent operation**, **retry**, **deduplication**, **atomicity**, **exactly-once business effect** và **delivery guarantee**.
2. Hiểu vì sao một response timeout hay HTTP `500` **không chứng minh** side effect trước đó chưa xảy ra.
3. Thiết kế **business operation ID**, **idempotency key**, **request fingerprint** và namespace quyền theo principal/tenant/action/resource.
4. Dùng transaction, unique constraint, conditional update và state machine để chống hai request đồng thời phá bất biến.
5. Quản lý các trạng thái **IN_PROGRESS, SUCCEEDED, FAILED, UNKNOWN** và đối soát hệ thống ngoài.
6. Phối hợp idempotency giữa HTTP API, database, outbox, queue, worker và webhook.
7. Phân biệt **lặp cùng ý định** với **hai ý định hợp lệ riêng biệt**.
8. Tránh idempotency cache làm lộ dữ liệu giữa tenant hoặc bypass authorization khi quyền thay đổi.
9. Xây dựng threat model, ma trận negative tests, fault injection và ADR cho thao tác nhạy cảm.
10. Xác định giới hạn của idempotency: không tự bảo đảm consistency, confidentiality hay exactly-once ở mọi hệ thống.

## 2. Định nghĩa idempotency theo tác dụng dự định

Một thao tác \(f\) có tính idempotent nếu, khi áp lại nhiều lần lên cùng trạng thái theo hợp đồng, **tác dụng dự định** tương đương áp một lần:

\[
f(f(x)) = f(x)
\]

Ví dụ `setStatus(order, "CANCELLED")` có thể idempotent nếu việc đặt cùng trạng thái nhiều lần không tạo hậu quả nghiệp vụ khác. Ngược lại, `balance = balance - 100` không idempotent theo bản chất phép trừ: mỗi lần gọi làm giảm thêm 100.

Trong hệ thống thực tế, cần xác định **điều gì được xem là tác dụng của cùng một operation**. Các lần retry có thể vẫn tạo thêm:

- Log/trace và metric cho từng attempt.
- Kiểm tra authorization.
- Request tới dependency nếu cần đối soát.
- Ghi trạng thái attempt hoặc cập nhật `lastSeenAt`.
- Traffic mạng và latency.

Những tác dụng vận hành này không nhất thiết phá idempotency về **kết quả nghiệp vụ**, nhưng phải được kiểm soát. Ví dụ một request bị gửi lại không được thu tiền hai lần, dù audit có thể ghi hai attempt riêng biệt.

### Idempotency không có nghĩa “chỉ chạy code một lần”

Hệ thống phân tán không dễ bảo đảm một handler chỉ được gọi đúng một lần. Queue thường giao lại message; client có thể retry khi mất response; process có thể crash sau khi commit nhưng trước khi ack.

Mục tiêu hữu ích hơn:

> **Có thể gọi lại, nhưng business effect không bị nhân đôi ngoài hợp đồng.**

Cần phân biệt **số lần gọi** và **số effect thành công**. Không dùng một log “handler started” để kết luận effect đã hoàn thành; cũng không dùng response timeout để kết luận effect chưa xảy ra.

## 3. Phân biệt năm khái niệm dễ nhầm

| Khái niệm | Câu hỏi giải quyết | Không tự bảo đảm |
| --- | --- | --- |
| **Idempotency** | Cùng ý định lặp lại có tạo effect nghiệp vụ thêm không? | Phân quyền, đúng số tiền, trạng thái hợp lệ |
| **Deduplication** | Thông điệp/yêu cầu này đã được thấy chưa? | Effect đã hoàn thành hay chưa |
| **Atomicity** | Các thay đổi trong transaction có cùng commit/rollback không? | Side effect bên ngoài transaction |
| **At-least-once delivery** | Message có thể được giao lại để tăng cơ hội xử lý? | Consumer chỉ thực thi một lần |
| **Exactly-once processing/effect** | Phạm vi nào bảo đảm một kết quả logic duy nhất? | Chính xác một side effect ở hệ thống ngoài nếu không có phối hợp tương ứng |

### Ví dụ: đánh dấu message là đã nhận

```ts
// SAI nếu processed được ghi trước khi effect xảy ra.
if (await inbox.hasSeen(event.id)) return;
await inbox.markSeen(event.id);
await shipOrder(event.orderId); // Crash ở trước dòng này => mất shipment.
```

Nếu đánh dấu sau khi giao hàng thì lại có khoảng crash ngược:

```ts
// CŨNG CHƯA ĐỦ: giao hàng thành công rồi crash trước markSeen.
if (await inbox.hasSeen(event.id)) return;
await shipOrder(event.orderId);
await inbox.markSeen(event.id);
```

Trong cả hai, có một khoảng thất bại. Cần **gắn trạng thái effect với transaction hoặc operation có idempotency tại hệ thống nhận tác động**, tùy loại effect.

## 4. Tại sao idempotency là một nguyên tắc Integrity design?

**Integrity** đòi hỏi dữ liệu và trạng thái hệ thống chỉ thay đổi theo những thao tác hợp lệ và bất biến được phê duyệt.

Một request lặp có thể dẫn đến:

- **Double charge:** một đơn hàng bị trừ tiền hai lần.
- **Double refund:** hoàn tiền nhiều hơn số được phép.
- **Overselling:** số lượng đặt giữ hàng vượt tồn kho.
- **Privilege duplication/escalation:** grant hoặc approval được tạo lại khác phạm vi.
- **Repeated irreversible action:** gửi nhiều lệnh xóa, phát hành nhiều token hoặc nhiều file export.
- **Workflow re-entry:** job đã hoàn thành nhưng replay kích hoạt lại bước cũ.
- **Resource exhaustion:** hàng nghìn attempts tạo quá nhiều jobs hoặc bản ghi.

Idempotency hỗ trợ **đúng số lần tác động nghiệp vụ**; kết hợp với:

- **Authorization:** ai được yêu cầu và xem kết quả?
- **Domain invariants:** effect đó có hợp lệ ở state hiện tại không?
- **Least privilege:** worker/provider credential có thể gây hậu quả tối đa đến đâu?
- **Fail securely:** khi không biết kết quả, có tránh tạo effect mới trái phép không?
- **Defense in depth:** DB constraints, provider idempotency, message dedup và audit cùng bảo vệ?
- **Minimized sharing:** idempotency store có giữ quá nhiều payload nhạy cảm không?

Idempotency **không thay thế các nguyên tắc đó**.

## 5. HTTP idempotent method và business idempotency

Trong HTTP, **GET, HEAD, PUT, DELETE** được định nghĩa có ngữ nghĩa idempotent; **GET và HEAD** còn được thiết kế là safe theo ngữ nghĩa client yêu cầu. **POST** và **PATCH** không mặc định idempotent nhưng có thể được triển khai với hợp đồng idempotency phù hợp.

| Method/action | Tác dụng dự định | Nguy cơ triển khai |
| --- | --- | --- |
| `GET /orders/O1` | Đọc order được phép | Nếu GET âm thầm tạo lệnh thu tiền, implementation không còn safe |
| `PUT /settings/S1` | Đặt representation theo contract | Có thể phát webhook/email nhiều lần nếu chưa chống lặp |
| `DELETE /shares/G1` | Gỡ grant G1 | Đã xóa rồi có thể trả 404; không nên xóa rộng hoặc thông báo vô hạn |
| `POST /payments` | Tạo payment operation | Dễ tạo payment trùng nếu retry với key mới |
| `PATCH /balances/B1` với `increment=10` | Tăng thêm 10 | Mỗi lần lặp tăng tiếp nếu không có idempotency |
| `POST /approvals` | Tạo approval | Có thể duyệt hai lần hoặc giữ approval cho version cũ |

**Không nên suy từ method ra sự an toàn tuyệt đối của implementation.** Một GET có thể ghi access log bình thường, nhưng không nên là cách kích hoạt mutation nghiệp vụ. Một DELETE có ý nghĩa idempotent trên resource state vẫn cần kiểm tra authorization, version và effect phụ trợ.

### Tính idempotent có thể nằm ở mức resource

Ví dụ `PUT /profiles/U1` đặt địa chỉ cố định. Dù request lặp, trạng thái địa chỉ cuối có thể không đổi thêm. Nhưng nếu mỗi lần PUT lại cấp một voucher, thì business side effect **không idempotent**. Cần mô tả phạm vi effect trong contract, không chỉ so sánh response cuối.

## 6. Mô hình xuyên suốt: một thanh toán, nhiều attempts

Giả sử:

- User A thuộc `tenant_A` và được phép thanh toán order `O1`.
- Order có amount 149.900 VND; amount/currency lấy từ nguồn có thẩm quyền.
- Payment service gọi một provider qua TLS.
- Gateway hoặc client có thể retry.
- Provider có thể tạo intent, charge hoặc refund theo hợp đồng riêng.
- Webhook xác nhận kết quả có thể đến lặp hoặc sai thứ tự.
- Hệ thống dùng nhiều instance/worker và database chung.

### Bảy bất biến

1. Một **payment operation** đã xác định không tạo nhiều lệnh thu tiền ngoài contract chỉ vì timeout.
2. Không có payment operation mới cho order của tenant khác nếu actor không có quyền.
3. Số tiền và tiền tệ không được thay âm thầm giữa các attempts của cùng operation.
4. Một idempotency key không được dùng để đổi action, tenant, resource, amount hoặc provider account.
5. Response lặp không tiết lộ dữ liệu cho actor hiện không có quyền xem operation.
6. Crash/retry/redelivery không tạo shipment, email hoặc grant trùng ngoài hợp đồng.
7. Timeout sau khi provider thực hiện không bị coi là “chắc chắn chưa làm gì”.

### Các danh tính khác nhau

```text
Business operation:
  op_842 = "Thanh toán đơn O1 một lần theo ý định đã xác nhận"

Client HTTP request:
  req_101

Attempt 1:
  req_101 / provider_call_1

Attempt 2:
  req_101 / provider_call_2, hoặc req_102 từ client retry

External provider reference:
  pi_abc

Webhook event:
  evt_payment_confirmed_901

Fulfillment job:
  ship_job_842
```

**Không dùng `req_101` thay cho business operation ID.** Một operation có thể có nhiều request IDs và attempts. Các references phải được liên kết có thẩm quyền để trace và reconcile.

## 7. Timeout không chứng minh effect chưa xảy ra

```mermaid
sequenceDiagram
    participant C as Client
    participant API as Payment API
    participant DB as Local DB
    participant P as Provider
    C->>API: POST pay O1 (key K)
    API->>DB: Reserve payment operation O
    DB-->>API: Commit
    API->>P: Create intent (provider key O)
    P->>P: Intent created / committed
    P--xAPI: Response lost
    API-->>C: Gateway 504 / timeout
    C->>API: Retry same operation K
    API->>DB: Find operation O
    DB-->>API: UNKNOWN or pending
    API->>P: Reconcile O / reuse provider key
    P-->>API: Existing provider intent
    API-->>C: Operation status; no second payment
```

Cùng một lỗi `504 Gateway Timeout` có thể xảy ra:

- Trước khi request rời client.
- Sau khi provider nhận request nhưng chưa commit.
- Sau khi provider commit nhưng trước khi trả response.
- Sau khi response đã được gửi nhưng mất ở network.
- Khi gateway đã timeout nhưng service/worker vẫn tiếp tục.

Không được mặc định **mọi timeout là lỗi an toàn để thử lại từ đầu**. Cần biết **đơn vị idempotency** và nguồn trạng thái có thẩm quyền.

### Tách transport outcome khỏi business outcome

```text
Transport:
  RESPONSE_RECEIVED | TIMEOUT | CONNECTION_RESET | TLS_ERROR

Business operation:
  RESERVED | IN_PROGRESS | UNKNOWN | SUCCEEDED | FAILED

Authorization:
  PERMIT | DENY | INDETERMINATE
```

Ba trục khác nhau; `TIMEOUT` không tự dẫn đến `FAILED`; `SUCCEEDED` ở provider không tự chứng minh caller có quyền xem kết quả; `PERMIT` không tự nói thao tác đã hoàn tất.

## 8. Tách “ý định nghiệp vụ” khỏi “lần thử truyền thông”

Một operation phải có vòng đời độc lập với process hoặc HTTP request đang chạy.

### Ví dụ hợp đồng

```text
Operation type: payment.create_for_order
Operation ID: op_842
Idempotency key: K
Scope: tenant_A / actor_A / payment.create / order_O1
Immutable intent:
  amountMinor=149900
  currency=VND
  providerAccount=merchant_A
Preconditions:
  actor được payment.create trên O1
  order chưa có payment trái trạng thái
Effects:
  reserve payment attempt
  request provider intent with stable reference
  eventually confirm paid / failed via verified result
Result:
  paymentOperationId, status, scoped result metadata
```

Nếu client gửi lại cùng key và cùng intent, backend tìm lại operation. **Nếu client thực sự muốn thanh toán đơn khác hoặc tạo một ý định mua hàng mới**, phải dùng operation mới với các điều kiện và authorization riêng.

### Tương đồng payload không đồng nghĩa cùng ý định

Hai lần gửi cùng số tiền cho hai món hàng giống nhau có thể là **hai giao dịch hợp lệ**. Vì vậy không nên dùng hash của amount làm idempotency key chung cho mọi giao dịch.

Ngược lại, cùng key nhưng đổi amount/recipient là **xung đột**, không phải “cập nhật ý định thanh toán đã chạy”.

## 9. Phạm vi của idempotency key

Một key có thể đến từ client, được phát hành bởi server, hoặc xuất phát từ business operation ID. Dù nguồn nào, server phải ràng buộc nó với phạm vi có thẩm quyền.

Ví dụ namespace:

```text
scope =
  tenantId
  + authenticated principal / operation owner
  + action
  + logical resource / business workflow

identity =
  scope + idempotencyKey + immutable request fingerprint
```

### Những thuộc tính cần cố định

| Thuộc tính | Nếu đổi giữa attempts thì sao? |
| --- | --- |
| Tenant | Có thể lộ/tác động chéo tenant; không chia sẻ kết quả |
| Principal / owner | Không trả dữ liệu operation của user khác |
| Action | `payment.refund` không được dùng key của `payment.capture` |
| Resource | Key trả tiền order O1 không tự áp cho O2 |
| Amount/currency | Chặn lặp key với số tiền khác |
| Provider account / destination | Tránh gửi giao dịch sang merchant khác |
| Policy-sensitive parameters | Approval, recipient hoặc phiên bản nghiệp vụ có thể cần cố định |
| Expiry / operation lifetime | Key có hiệu lực theo vòng đời đã định |

Không nhất thiết mọi database dùng tất cả các thuộc tính trong `UNIQUE`. Nhưng **hợp đồng logic phải bảo vệ chúng** và không được để key collision trả dữ liệu trái quyền.

### Một UUID mới cho mỗi retry là anti-pattern

```ts
// SAI: mỗi lần thử tạo key khác => provider xem là operation mới.
for (let attempt = 0; attempt < 3; attempt++) {
  await provider.createPayment({
    amountMinor: 149900,
    idempotencyKey: randomUUID()
  });
}
```

Key phải ổn định **cho cùng ý định**, không đổi theo network attempt.

## 10. Request fingerprint và canonicalization

**Request fingerprint** giúp phát hiện một key bị dùng lại với payload hoặc action khác.

Ví dụ:

```json
{
  "action": "payment.create_for_order",
  "orderId": "O1",
  "amountMinor": 149900,
  "currency": "VND",
  "merchantAccount": "merchant_A"
}
```

Server chuẩn hóa những thuộc tính **có ý nghĩa nghiệp vụ**, sau đó tính fingerprint. Lưu fingerprint cùng operation; request cùng key mà fingerprint khác phải bị từ chối hoặc trả conflict theo contract.

### Những lỗi thường gặp

- Hash raw JSON string khiến đổi thứ tự key/whitespace bị coi như ý định khác dù semantics giống.
- Bỏ `currency` hoặc `recipientId` khỏi fingerprint.
- Đưa trường `requestId`, trace ID hoặc timestamp của từng attempt vào fingerprint làm retry không match.
- Tin `amountMinor` client gửi, thay vì lấy amount từ order có thẩm quyền.
- Dùng cùng key across tenants và trả lại response của tenant khác.
- Để client tự truyền fingerprint `trusted=true` rồi backend không kiểm tra.

### TypeScript minh họa

```ts
import { createHash } from "node:crypto";

type PaymentIntentData = Readonly<{
  tenantId: string;
  orderId: string;
  action: "payment.create_for_order";
  amountMinor: number;
  currency: "VND" | "USD";
  merchantAccountRef: string;
}>;

function paymentFingerprint(intent: PaymentIntentData): string {
  // Các trường cố định, thứ tự cố định, nguồn đã được xác minh.
  const canonical = JSON.stringify([
    intent.action,
    intent.tenantId,
    intent.orderId,
    intent.amountMinor,
    intent.currency,
    intent.merchantAccountRef
  ]);
  return createHash("sha256").update(canonical, "utf8").digest("hex");
}
```

Ví dụ dùng mảng để tránh phụ thuộc thứ tự thuộc tính object. Code production cần xử lý validation, Unicode, số nguyên, kiểu dữ liệu, phiên bản canonicalization, các tham số có ý nghĩa khác và thay đổi schema. Hash dùng để **so sánh ý định**, không phải chữ ký xác minh caller hay cấp quyền.

## 11. Persistent operation record: lưu ở nguồn có thẩm quyền

Không dùng một `Map` trong memory của một API instance để chống duplicate trong hệ thống có nhiều replica hoặc có thể restart.

Một mẫu PostgreSQL:

```sql
CREATE TABLE payment_operations (
  operation_id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL,
  owner_actor_id uuid NOT NULL,
  order_id uuid NOT NULL,
  action text NOT NULL,
  idempotency_key text NOT NULL,
  request_fingerprint text NOT NULL,
  amount_minor bigint NOT NULL CHECK (amount_minor >= 0),
  currency text NOT NULL,
  provider_account_ref text NOT NULL,
  provider_operation_ref text,
  state text NOT NULL CHECK (
    state IN (
      'RESERVED', 'IN_PROGRESS', 'UNKNOWN',
      'PENDING', 'SUCCEEDED', 'FAILED'
    )
  ),
  version bigint NOT NULL DEFAULT 0,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, owner_actor_id, action, idempotency_key)
);
```

Đây là **schema minh họa**, chưa phải schema payment production. Một số sản phẩm muốn scope key theo tenant+action thay vì actor; điều quan trọng là **không vô tình trả operation của principal khác**, và thực hiện lại quyền ở các đường truy cập kết quả.

### Tại sao dùng unique constraint?

Nếu hai request song song cùng kiểm “key chưa có” rồi `INSERT`, cả hai có thể thấy trống. Một câu kiểm tra trước trong application **không đủ** ngăn race. Unique constraint và transaction là nguồn thực thi invariant.

### Không nên chỉ lưu kết quả HTTP

Một idempotency store có thể lưu HTTP status/response để trả lại, nhưng với giao dịch nhạy cảm phải giữ **business operation state** và external reference. Nếu chỉ lưu “đã trả 201” nhưng không biết provider charge ID nào, khó đối soát.

Ngoài ra, raw response có thể chứa PII, token hoặc signed URL đã hết hạn. Không lưu full payload không cần thiết hoặc trả raw response cũ khi caller không còn quyền.

## 12. Atomic reservation và xung đột cùng key

Một use case an toàn cần quyết định **ai sở hữu xử lý operation** khi có nhiều requests cùng lúc.

Mẫu logic:

```text
1. Authenticate principal.
2. Authorize action + resource + tenant trên trạng thái đáng tin.
3. Chuẩn hóa ý định và fingerprint.
4. Trong transaction, INSERT operation hoặc tìm bản đã tồn tại
   bằng unique key có scope.
5. Nếu bản tồn tại:
     kiểm scope và fingerprint
     nếu mismatch => CONFLICT
     nếu SUCCEEDED => kết quả trạng thái được phép xem
     nếu IN_PROGRESS/UNKNOWN => trạng thái chờ/đối soát
     không tạo operation mới.
6. Nếu vừa reserve thành công:
     tiếp tục workflow theo trạng thái/ownership.
7. Thực hiện side effect đúng một logical operation theo
   transactional/idempotent contract.
```

### PostgreSQL: reserve hoặc phát hiện existing

```sql
INSERT INTO payment_operations (
  operation_id,
  tenant_id, owner_actor_id, order_id, action,
  idempotency_key, request_fingerprint,
  amount_minor, currency, provider_account_ref, state
)
VALUES (
  $1, $2, $3, $4, 'payment.create_for_order',
  $5, $6, $7, $8, $9, 'RESERVED'
)
ON CONFLICT (
  tenant_id, owner_actor_id, action, idempotency_key
) DO NOTHING
RETURNING operation_id;
```

Nếu `RETURNING` có row thì **request đó** đã reserve mới. Nếu không, backend phải đọc existing theo **scope đáng tin**, kiểm fingerprint và trạng thái; không tự chèn key ngẫu nhiên khác rồi chạy tiếp.

**Lưu ý:** Transaction isolation, sự cạnh tranh khi đọc row chưa commit, quyền DB và retry transaction cần được xử lý theo driver/kiến trúc thực tế. Không giả định `ON CONFLICT DO NOTHING` tự xử lý mọi trạng thái chờ hoặc external effect.

## 13. Thiết kế state machine cho idempotent mutation

Một boolean `processed` không đủ để biểu diễn crash, lỗi tạm thời hoặc outcome chưa biết.

```mermaid
stateDiagram-v2
    [*] --> RESERVED: Authorized intent accepted
    RESERVED --> IN_PROGRESS: Claim for execution
    IN_PROGRESS --> SUCCEEDED: Effect confirmed
    IN_PROGRESS --> FAILED: Permanent failure confirmed
    IN_PROGRESS --> UNKNOWN: Timeout after request may have arrived
    UNKNOWN --> RECONCILING: Query authoritative source
    RECONCILING --> SUCCEEDED: Confirmed done
    RECONCILING --> FAILED: Confirmed not done
    RECONCILING --> PENDING: Still processing
    PENDING --> SUCCEEDED: Verified event/status
    PENDING --> FAILED: Verified failure
```

### Ý nghĩa từng trạng thái

| State | Điều có thể khẳng định | Retry đúng |
| --- | --- | --- |
| `RESERVED` | Ý định đã được ghi bền vững | Có thể claim nếu điều kiện còn hợp lệ |
| `IN_PROGRESS` | Một executor đang xử lý hoặc có thể đã thực hiện | Không tạo executor thứ hai không điều phối |
| `UNKNOWN` | Request ngoài có thể đã gây effect, chưa biết kết quả | Đối soát/cùng provider operation ID |
| `PENDING` | Đối tác xác nhận đang xử lý, chưa cuối | Chờ event/poll giới hạn theo contract |
| `SUCCEEDED` | Business effect đã được xác minh | Không thực hiện lại; trả trạng thái có phân quyền |
| `FAILED` | Có bằng chứng lỗi cuối theo contract | Không tự biến retry thành ý định mới |

**“FAILED” khác “HTTP call failed”.** Nếu cổng thanh toán timeout sau khi đã tạo giao dịch, local network attempt lỗi nhưng operation nên ở `UNKNOWN`/`PENDING` cho đến khi đối soát.

### Mọi transition cần kiểm soát đồng thời

Sử dụng version, state condition, lock hoặc claim có scope để tránh worker cũ ghi đè trạng thái mới. Không cho một event cũ chuyển `SUCCEEDED` quay lại `RESERVED`.

## 14. Claim theo trạng thái và version

Ví dụ một executor claim operation đã reserve:

```sql
UPDATE payment_operations
SET state = 'IN_PROGRESS',
    version = version + 1,
    updated_at = NOW()
WHERE operation_id = $1
  AND tenant_id = $2
  AND state = 'RESERVED'
  AND version = $3
RETURNING operation_id, version, request_fingerprint;
```

Nếu 0 row được cập nhật, worker phải **đọc lại trạng thái và xác định lý do**, không được bỏ điều kiện `state`/`version` để “chạy cho bằng được”.

### Claim không chứng minh quyền

Một worker có thể claim được row do đã có DB credential, nhưng vẫn phải xác minh:

- Job/operation được tạo bởi nguồn có thẩm quyền.
- Loại action và scope mà workload được phép xử lý.
- Resource và tenant khớp.
- Grant tại thời điểm thực thi hợp lệ theo mô hình đã định.
- Side effect không vượt phạm vi được giao.

**Idempotency ngăn lặp; authorization ngăn thực hiện sai chủ thể/tài nguyên.** Cần cả hai.

## 15. TypeScript pseudocode: handler idempotent

Đoạn mã dưới đây mô tả tổ chức responsibility, không phải implementation có thể triển khai nguyên trạng. Các thao tác reserve/claim/state được DB bảo đảm nguyên tử; provider có contract idempotency được xác minh riêng.

```ts
type VerifiedActor = Readonly<{
  userId: string;
  tenantId: string;
}>;

type PaymentCommand = Readonly<{
  orderId: string;
  idempotencyKey: string;
}>;

type OperationView = Readonly<{
  operationId: string;
  status: "PENDING" | "SUCCEEDED" | "FAILED" | "UNKNOWN";
}>;

async function requestOrderPayment(
  actor: VerifiedActor,
  command: PaymentCommand
): Promise<OperationView> {
  const order = await orders.findWithinTenant(
    actor.tenantId, command.orderId
  );
  if (!order) throw new ResourceUnavailable();

  const decision = await policy.evaluate({
    principal: actor,
    action: "payment.create_for_order",
    resource: order
  });
  if (decision !== "PERMIT") throw new AccessDenied();

  // Ý định lấy amount/currency/provider account từ state server.
  const intent = {
    tenantId: order.tenantId,
    orderId: order.id,
    action: "payment.create_for_order" as const,
    amountMinor: order.totalMinor,
    currency: order.currency,
    merchantAccountRef: order.providerAccountRef
  };
  const fingerprint = paymentFingerprint(intent);

  // DB unique constraint xử lý các requests cạnh tranh.
  const operation = await paymentOperations.reserveOrFind({
    actorId: actor.userId,
    key: command.idempotencyKey,
    fingerprint,
    intent
  });

  if (operation.fingerprint !== fingerprint) {
    throw new IdempotencyConflict();
  }
  if (!operation.belongsTo(actor.userId, actor.tenantId, order.id)) {
    throw new AccessDenied();
  }

  // Không gọi provider trực tiếp cho mọi retry HTTP.
  // Executor riêng dựa vào claim/lease + stable provider key.
  await scheduler.ensureScheduled(operation.id);

  return paymentOperations.readAuthorizedStatus(actor, operation.id);
}
```

### Các chỗ cần triển khai chặt ở production

- `VerifiedActor` phải được tạo từ authentication/membership đã xác minh; TypeScript type không làm input trở thành đáng tin.
- Nếu `order.totalMinor` thay đổi giữa requests cùng key, fingerprint có thể khác; cần contract xử lý order/version và bất biến giá.
- `reserveOrFind` phải giải quyết race bằng unique constraint/transaction, không phải in-memory map.
- `scheduler.ensureScheduled` có thể publish trùng. Hãy dùng outbox/job idempotency để không biến publish trùng thành nhiều provider effects.
- `readAuthorizedStatus` không trả response nhạy cảm chỉ vì caller biết idempotency key.
- Provider call cần một executor có trạng thái bền vững và xử lý `UNKNOWN`/reconcile, không chạy lại khi endpoint được retry.
- Không bảo đảm “chỉ một HTTP call provider” trong mọi crash scenario; bảo đảm cần được đặt ở **logical effect theo contract**.

## 16. Two concurrent requests: cùng key phải đi về một operation

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Operation Store
    participant W as Worker
    A->>DB: INSERT key K, fingerprint F
    B->>DB: INSERT key K, fingerprint F
    DB-->>A: Reserved operation O
    DB-->>B: Conflict, existing operation O
    A->>W: Schedule O
    B->>DB: Read authorized state O
    W->>DB: Atomic claim O
    DB-->>W: Claimed
    Note over A,B: Hai request không tạo hai logical operations
```

Trạng thái có thể thay đổi nhanh: lúc B đọc, O có thể đang reserved, running, completed hoặc unknown. API cần hợp đồng response cho từng trạng thái, không dựa vào giả định “B chắc chắn đến sau A hoàn tất”.

### Khi cùng key nhưng khác payload

```text
A: key K, order O1, amount 149900
B: key K, order O2, amount 149900

=> Conflict hoặc từ chối theo scope, không reuse O1 cho O2.
```

`orderId` và principal/tenant phải là một phần của quyết định, không chỉ so sánh amount.

## 17. Transactional mutation đơn giản: tạo grant

Không phải operation nào cũng cần provider hoặc queue. Ví dụ user yêu cầu cấp quyền đọc tài liệu cho recipient:

```text
shareDocument(actor, documentId, recipientId, permission):
  authenticate actor
  authorize document.share on document and tenant
  verify recipient and permitted grant scope
  run transaction:
    reserve scoped idempotency key
    create grant if absent
    append audit/outbox if contract requires
    mark operation SUCCEEDED
  return grant reference
```

### Unique constraint theo ý nghĩa của grant

```sql
CREATE TABLE document_share_grants (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL,
  document_id uuid NOT NULL,
  recipient_id uuid NOT NULL,
  permission text NOT NULL,
  granted_by uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, document_id, recipient_id, permission)
);
```

Constraint có thể ngăn **hai grant giống hệt về resource/recipient/permission**, nhưng cần xem nghiệp vụ cho phép:

- Hai grant khác nhau về thời hạn và nguồn authority?
- Grant bị revoke rồi tạo lại?
- Một recipient được cấp nhiều role khác nhau?
- Grant có version/policy khác?

Nếu unique constraint quá đơn giản sẽ chặn thao tác hợp lệ; nếu quá lỏng sẽ tạo duplicate. **Định nghĩa “cùng effect” là quyết định nghiệp vụ, không chỉ kỹ thuật SQL**.

### Không coi grant có sẵn là được phép tạo grant

Nếu actor A yêu cầu tạo grant G đã tồn tại do admin khác cấp, không trả nguyên thông tin nhạy cảm của grant mà không kiểm quyền. Idempotency có thể báo “trạng thái mục tiêu đã đạt” theo contract, nhưng không tự cấp quyền xem metadata người cấp hoặc recipient ngoài scope.

## 18. Atomic conditional update cho trạng thái

Một số mutation tự nhiên idempotent hơn khi được biểu diễn bằng **đặt trạng thái có điều kiện**.

Ví dụ hủy đơn:

```sql
UPDATE orders
SET state = 'CANCELLED',
    version = version + 1
WHERE id = $1
  AND tenant_id = $2
  AND state = 'CREATED'
  AND version = $3
RETURNING id, version;
```

Nếu request được gửi lại sau khi order đã chuyển `CANCELLED`, hệ thống có thể trả một trạng thái đã hoàn tất **nếu caller còn được phép xem** và có bằng chứng việc hủy trước thuộc cùng operation. Không mặc định mọi đơn `CANCELLED` đều là do request hiện tại đã thành công.

### Không bỏ kiểm tra version khi retry

Một anti-pattern:

```ts
try {
  await cancelWithVersion(orderId, version);
} catch (err) {
  await forceCancelWithoutVersion(orderId); // SAI
}
```

Request cũ có thể được retry sau khi order đã chuyển `SHIPPED`, bị legal hold hoặc đổi owner. Bỏ điều kiện version/state khiến idempotency “chống trùng” trở thành **bypass invariant**.

## 19. Tồn kho và reservation: không chỉ chống lặp, còn tránh overselling

Giả sử còn một sản phẩm. Hai request từ **hai ý định mua khác nhau** cùng đến:

```text
A: order OA, reserve SKU X, qty 1
B: order OB, reserve SKU X, qty 1
stock = 1
```

Idempotency key riêng cho OA và OB **không ngăn overselling** nếu cả hai đọc `stock=1` trước khi cùng giảm.

### Cần hai lớp

1. **Idempotency** để retry của OA không trừ stock lần thứ hai.
2. **Atomic inventory invariant** để OA và OB cạnh tranh, không vượt stock.

```sql
UPDATE inventory
SET available = available - $2
WHERE sku = $1
  AND available >= $2
RETURNING sku, available;
```

Để hoàn chỉnh, thao tác reservation cần gắn với order/operation ID trong **transaction phù hợp**, và unique reservation theo nghiệp vụ. Nếu chỉ giảm stock rồi crash trước khi lưu reservation, reconciliation sẽ khó. Một transaction local có thể ghi reservation + giảm stock đồng thời khi hai bảng ở cùng database.

### Reservation state

```text
REQUESTED -> RESERVED -> COMMITTED
                 |
                 -> RELEASED / EXPIRED

Retry reservation cùng operation:
  không trừ thêm.
Release cùng reservation:
  không cộng stock hai lần.
```

**Release cũng cần idempotency**: một worker timeout/replay có thể cộng lại tồn kho nhiều lần nếu chỉ thực hiện `available += qty` mà không kiểm trạng thái reservation.

## 20. Thanh toán: provider idempotency và kết quả UNKNOWN

Một payment provider có thể hỗ trợ `Idempotency-Key` hoặc merchant reference. Phải xác minh chính xác:

- Những operation nào được bảo vệ?
- Key có scope theo merchant account, endpoint, method hay khoảng thời gian nào?
- Provider lưu key bao lâu?
- Cùng key khác payload trả lỗi gì?
- Provider bảo đảm **không tạo effect thứ hai** hay chỉ cache response?
- Retry sau timeout có thể trả lại kết quả cũ không?
- Có API truy vấn theo provider operation ID/merchant reference?
- Một trạng thái `PENDING` có ý nghĩa gì với capture/refund?

**Không suy từ việc SDK có một header tên Idempotency-Key rằng provider bảo đảm exactly-once cho mọi thao tác.** Đây là một thuộc tính của contract cụ thể.

### Executor minh họa

```ts
async function executePayment(
  jobId: string,
  workload: VerifiedPaymentWorker
) {
  const job = await jobs.claimAuthorized(jobId, workload);
  if (!job) return;

  const op = await paymentOperations.loadTrusted(job.operationId);
  if (!op) throw new InvalidJob();
  await paymentPolicy.requireExecution(workload, op);

  if (op.state === "SUCCEEDED" || op.state === "FAILED") {
    return;
  }
  if (op.state === "UNKNOWN") {
    await reconcileWithProvider(op);
    return;
  }

  try {
    const result = await provider.createIntent({
      accountRef: op.providerAccountRef,
      amountMinor: op.amountMinor,
      currency: op.currency,
      merchantReference: op.operationId,
      idempotencyKey: op.operationId
    });

    await paymentOperations.observeAndTransition(op, result);
  } catch (err) {
    if (couldHaveReachedProvider(err)) {
      await paymentOperations.markUnknown(op.id);
    } else {
      await paymentOperations.recordTransientFailure(op.id, err);
    }
  }
}
```

Ví dụ là pseudocode. Crash có thể xảy ra **sau khi provider nhận lệnh nhưng trước khi `markUnknown`**; do đó cần trạng thái bền vững `IN_PROGRESS` từ trước, cùng reconciliation khi lease timeout. Phải ngăn executor cũ và mới đồng thời gửi **hai lệnh ngoài contract**, hoặc dùng provider-level idempotency ổn định nếu không thể loại trừ hai attempts.

### Không tạo lệnh mới khi chưa biết kết quả cũ

```text
Provider timeout:
  Không tự:
    paymentOperations.createNewKey()
    provider.createIntent(newKey)

  Thay bằng:
    queryProviderByStableReference()
    OR retry same operation/key theo contract
    OR mark UNKNOWN và chờ đối soát
```

Nếu provider không có idempotency hoặc lookup đáng tin, hệ thống phải **thừa nhận rủi ro chưa giải quyết**, giới hạn attempts và có quy trình manual review. Không hứa có đúng một charge bằng cách đặt một local boolean.

## 21. Hoàn tiền: idempotency và hạn mức tổng là hai bất biến riêng

Hoàn tiền là ví dụ tiêu biểu vì cùng payment có thể có **nhiều yêu cầu refund hợp lệ** (hoàn một phần) nhưng **một yêu cầu refund không được thực hiện hai lần** do retry.

Giả sử payment đã capture 1.000.000 VND. Người quản trị hoàn 200.000 VND cho một sự cố giao hàng, sau đó một nghiệp vụ khác có thể tiếp tục hoàn 100.000 VND. Nếu đặt unique constraint chỉ theo `paymentId`, hệ thống có thể ngăn nhầm refund hợp lệ thứ hai. Nếu không kiểm soát gì, hai refund đồng thời có thể vượt số tiền còn được hoàn.

### Hai lớp cần bảo vệ

**Idempotency theo refund operation:**

```text
Refund operation R1:
  paymentId=P1
  amountMinor=200000
  reason=DELIVERY_FAILURE
  approvedBy=approver_A
  key=refund_R1

Retry R1:
  không phát một refund mới.

Refund operation R2:
  paymentId=P1
  amountMinor=100000
  reason=PRICE_ADJUSTMENT
  key=refund_R2

R2 là một ý định khác và có thể được phép.
```

**Integrity của tổng số tiền:**

\[
\sum \text{successful refunds for P1}
\leq
\text{captured amount of P1}
\]

Bất biến này phải được thực thi bằng transaction/locking/conditional reservation, không chỉ kiểm tra `refundableAmount` ở frontend.

### SQL minh họa reservation

```sql
-- payment_refund_balance là state có thẩm quyền, có thể update nguyên tử.
UPDATE payment_refund_balance
SET reserved_minor = reserved_minor + $2,
    version = version + 1
WHERE payment_id = $1
  AND captured_minor - refunded_minor - reserved_minor >= $2
RETURNING payment_id, version;
```

Reservation phải được gắn với **refund operation R1** và rollback/reconcile qua transaction/workflow thích hợp. Không được giữ reserved vô hạn khi provider xác nhận thất bại, và không được thả reservation hai lần do retry.

### Phân quyền hoàn tiền vẫn độc lập

- Chỉ actor có `payment.refund` trên giao dịch đúng tenant được yêu cầu.
- Số tiền trong hạn mức của actor và approval (SoD) nếu cần.
- Grant/approval gắn với **amount, target, version**.
- Provider account và customer mapping lấy từ nguồn server.
- Khi policy không đánh giá được, không gửi refund.
- Retry không tự nâng scope hoặc dùng credential quản trị rộng để “khắc phục”.

## 22. Approval và phiên bản nội dung: tránh lặp thao tác sai state

Một workflow có `approveInvoice(invoiceId)` có thể là idempotent nếu lặp cùng approval hợp lệ không tạo thêm phê duyệt hoặc payment. Nhưng nếu amount thay đổi sau approval, lần retry không được sử dụng quyền cũ để thực thi amount mới.

### Anti-pattern

```ts
// SAI: một cờ approved thiếu version và mục đích.
if (invoice.approved) {
  await provider.transfer(invoice.currentAmountMinor);
}
```

Người tạo có thể sửa amount từ 100.000 lên 900.000 sau approval; worker đọc cờ `approved` rồi gửi tiền mới.

### Hợp đồng tốt hơn

```text
Approval A1:
  actor = approver_7
  action = invoice.approve
  invoiceId = I1
  invoiceVersion = 12
  approvedAmountMinor = 100000
  approvalPolicyVersion = P7
  expiresAt = ...
  status = APPROVED

Execution E1:
  chỉ thực hiện nếu invoice/version/amount vẫn khớp
  và approval còn hiệu lực theo policy.
```

### Conditional transition

```sql
UPDATE invoices
SET state = 'APPROVED',
    approved_version = version,
    approved_by = $4,
    version = version + 1
WHERE id = $1
  AND tenant_id = $2
  AND version = $3
  AND state = 'SUBMITTED'
  AND amount_minor = $5
RETURNING id, version, approved_version;
```

Một transaction chỉ lưu `approved_version` chưa đủ nếu worker không kiểm nội dung đã duyệt khi thực thi. Cần ràng buộc **dữ liệu được phê duyệt và dữ liệu được sử dụng**, kèm separation of duties và quyền ở đường worker.

Idempotency của approval nên dựa vào `approvalOperationId`, không dùng `approved=true` làm bằng chứng rằng mọi attempt sau đều hợp lệ.

## 23. File upload và object storage: hash nội dung không tự là key nghiệp vụ

Tải tệp lên có thể bị retry khi stream đứt hoặc client không nhận response. Hai câu hỏi khác nhau:

1. **Có thể tránh lưu hai bản copy cùng byte không?** — content deduplication.
2. **Có thể tránh tạo hai object nghiệp vụ hoặc hai ACL khi cùng một upload operation được retry không?** — business idempotency.

Hai file có hash giống nhau có thể là **hai object hợp lệ thuộc hai user/tenant khác nhau**. Ngược lại, hai attempts của cùng upload có thể có byte khác nhau do client lỗi; khi đó không được âm thầm gộp.

### Mẫu upload có operation ID

```text
POST /uploads
  -> authenticate + authorize create file in project P
  -> reserve uploadOperation U with owner/tenant/project
  -> issue scoped upload capability with short TTL

PUT /uploads/U/parts/{partNo}
  -> validate owner/scope, part number, checksum, size
  -> store part via idempotent put/overwrite contract

POST /uploads/U/complete
  -> atomically transition OPEN -> COMPLETING -> COMPLETE
  -> validate manifest/checksum/content checks
  -> create logical file record once
  -> publish file-created event once at business level
```

### Những điểm cần bảo vệ

- **Upload ID và part manifest** là trạng thái của một operation; không nhận upload ID của tenant khác.
- Object key phải do backend tạo và không cho caller ghi vào private object tùy ý.
- Checksum xác minh nội dung nhận được **không chứng minh authorization**.
- Hai request complete song song cần DB unique/conditional transition.
- Khi file scan thất bại, không tự chuyển `VERIFIED` để tránh kẹt.
- Nếu process crash sau lưu object nhưng trước commit file record, cần reconcile hoặc cleanup an toàn.
- File tạm, multipart orphan và signed URL phải có lifecycle/expiry.
- Retry tạo metadata hoặc notification không được phát sinh side effect ngoài hợp đồng.

### Không coi `PUT object` idempotent là toàn workflow idempotent

Object storage có thể ghi cùng bytes cho cùng key nhiều lần, nhưng versioning, event notifications, billing hay consumer có thể quan sát nhiều sự kiện. **Workflow phải định nghĩa effect nghiệp vụ** và xử lý notifications/replay riêng.

## 24. Email, webhook và notification: idempotency ở đâu?

Một event `OrderShipped` có thể tạo email “Đơn của bạn đã được gửi”. Queue redelivery sau crash có thể khiến cùng email được gửi lại.

Nếu email provider **không** cung cấp idempotency key hoặc lookup phù hợp, hệ thống không thể hứa **chính xác một email** chỉ bằng một hàng database. Vẫn có cửa sổ:

```text
Worker gửi email thành công
  ↓
Worker crash trước khi ghi delivery=SUCCEEDED
  ↓
Queue redelivers
  ↓
Worker không biết email trước đã đi chưa
```

### Có thể giảm rủi ro như thế nào?

- Mỗi ý định notification có `notificationOperationId` bền vững.
- Dùng provider message ID hoặc idempotency nếu có contract.
- Tránh gửi full nội dung/tài liệu trong email; dùng thông báo tối thiểu.
- Ghi trạng thái `UNKNOWN` và đối soát nếu provider hỗ trợ.
- Giới hạn retries, backoff, TTL và chống gửi vô hạn.
- Với email ít nhạy cảm, có thể chấp nhận occasional duplicate **được nêu rõ**.
- Với hành động nhạy cảm, như gửi mã truy cập hoặc link khôi phục, cần mô hình riêng cho token hiệu lực, TTL, single-use và chống lạm dụng.

**Đừng tuyên bố exactly-once notification** nếu không có bảo đảm thực sự ở nhà cung cấp hoặc không có tiêu chí nghiệp vụ cho phép trùng.

### Một event không nhất thiết tương ứng một email

Có thể người dùng đổi ngôn ngữ, chọn không nhận email hoặc notification policy thay đổi. Consumer phải kiểm tra **recipient và permission theo nguồn có thẩm quyền**, không tái gửi email chứa dữ liệu nhạy cảm chỉ vì có event cũ.

## 25. Transactional outbox: giữ ý định phát event cùng mutation

Một luồng DB + queue có hai lỗi kinh điển:

**Gửi event trước DB commit:**

```text
Publish OrderPaid
DB transaction rollback
Consumer đã bắt đầu giao hàng dù order chưa được ghi PAID
```

**DB commit rồi mới gửi event:**

```text
DB commit OrderPaid
Process crash trước publish
Không có event giao hàng; đơn mắc kẹt
```

**Transactional outbox** ghi business mutation và event intent **trong cùng transaction local**.

```sql
CREATE TABLE outbox_events (
  event_id uuid PRIMARY KEY,
  aggregate_type text NOT NULL,
  aggregate_id uuid NOT NULL,
  event_type text NOT NULL,
  payload jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  published_at timestamptz
);
```

```text
DB transaction:
  validate authorization + domain state
  update order / payment operation
  append outbox event with stable eventId
  append audit if required
  commit

Outbox publisher:
  publish event
  mark published or retry later
```

### Publisher vẫn có thể publish trùng

Nếu publisher gửi event thành công nhưng crash trước khi đánh dấu `published_at`, nó có thể publish lại. Vì vậy **consumer cần idempotency/inbox**. Outbox bảo vệ việc **không làm mất ý định publish sau DB commit** trong phạm vi transaction, không phải cam kết broker sẽ giao exactly once.

Payload nên mang **reference và field tối thiểu**, không tự đưa full payment/customer object vào queue.

## 26. Inbox và consumer: chống redelivery có trạng thái

Một consumer có thể dùng bảng inbox:

```sql
CREATE TABLE consumer_inbox (
  consumer_name text NOT NULL,
  producer_scope text NOT NULL,
  event_id text NOT NULL,
  status text NOT NULL CHECK (status IN ('PROCESSING', 'DONE')),
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (consumer_name, producer_scope, event_id)
);
```

Khi side effect là **cập nhật DB cùng database với inbox**, có thể kết hợp dedup và mutation trong một transaction: chỉ commit `DONE` khi mutation hoàn thành. Khi side effect nằm ở **hệ thống khác**, cần external idempotency hoặc trạng thái `UNKNOWN`/reconciliation để xử lý crash window.

### Consumer logic khái niệm

```text
receive event E
  -> verify producer/message integrity/trusted source
  -> validate event schema + tenant/resource mapping
  -> authorize worker to consume action
  -> claim E atomically under scoped inbox key
  -> if DONE, ack safely
  -> if PROCESSING elsewhere, follow lease/retry policy
  -> execute effect with stable operation reference
  -> record outcome and ack under defined contract
```

### Không phải mọi event cũ đều nên thực thi

Một webhook `PaymentSucceeded` cũ có thể hợp lệ và cần xử lý khi mới nhận, nhưng event `GrantUserRole` bị replay **sau khi quyền bị revoke** không nên tự cấp lại role. Consumer phải xét event type, state transition và chính sách quyền riêng, không chỉ `eventId`.

## 27. Delivery guarantees và giới hạn exactly-once

Các hệ thống hàng đợi có thể cung cấp các bảo đảm khác nhau trong **một phạm vi xác định** (producer → broker, broker → consumer, transactional read/write). Một guarantee nội bộ không tự bảo đảm **side effect ở payment provider, email provider hoặc filesystem** chỉ xảy ra một lần.

### Bảng ranh giới

| Bảo đảm được nhắc tới | Phạm vi cần xác minh | Không thể tự suy ra |
| --- | --- | --- |
| At-most-once delivery | Một message có thể bị mất nhưng không được giao lặp trong phạm vi | Business operation luôn hoàn thành |
| At-least-once delivery | Message có thể được gửi lại đến khi xử lý/ack | Handler chỉ chạy một lần |
| Broker exactly-once | Cơ chế dedup/transaction cụ thể trong broker/stream | DB hoặc third-party API cũng exactly-once |
| DB transaction atomicity | Các write trong cùng transaction | Email/HTTP side effect rollback được |
| HTTP Idempotency-Key | Provider/API contract, scope và retention | Mọi endpoint và mọi side effect có cùng bảo đảm |

### Khái niệm “effectively once”

Một workflow có thể tạo kết quả **tương đương một lần** thông qua:

- Stable operation ID.
- Durable state + unique constraints.
- Conditional transitions.
- Dedup trên input event.
- External idempotency contract.
- Reconciliation cho UNKNOWN.
- Audit và sửa sai có kiểm soát.

Đó là **một tính chất end-to-end cần chứng minh qua nhiều thành phần**, không có được chỉ bằng việc cấu hình `acks=all` hay `retries=3`.

## 28. Crash windows và hai hệ thống không cùng transaction

Một local database và external payment provider không chia sẻ transaction. Cần xác định từng thời điểm crash:

```mermaid
flowchart TD
    R[Authorized request] --> O[Reserve durable operation]
    O --> C[Claim executor]
    C --> P[Call external provider]
    P --> Q{Response observed?}
    Q -->|Success verified| S[Store SUCCEEDED]
    Q -->|Permanent failure verified| F[Store FAILED]
    Q -->|Timeout / unknown| U[Store UNKNOWN]
    U --> RE[Reconcile by stable reference]
    RE --> Q
    S --> EVT[Outbox downstream effect]
```

| Crash point | Đã xảy ra gì? | Hướng xử lý |
| --- | --- | --- |
| Trước reserve commit | Có thể chưa có operation | Retry có scope/authorization |
| Sau reserve, trước provider call | Có durable intent, chưa biết executor đã gọi chưa | Claim và xử lý theo state |
| Sau gửi request, trước nhận response | Provider có thể đã gây effect | UNKNOWN/reconcile; stable key |
| Sau provider response, trước local result commit | Provider có thể thành công nhưng DB chưa ghi | Lookup/reconcile hoặc retry cùng key |
| Sau local commit, trước HTTP response | Effect đã ghi, client không biết | Client retry cùng key và nhận trạng thái |
| Sau outbox publish, trước mark published | Event có thể phát lại | Consumer idempotency |
| Sau consumer external effect, trước ack | External effect có thể trùng khi redelivery | Idempotency tại đích/đối soát |

**Không có cách nào chỉ dựa vào response HTTP để suy ra chính xác side effect ở hệ thống khác đã hoàn thành hay chưa.** Mô hình trạng thái phải giữ sự không chắc chắn.

## 29. Leases, worker cạnh tranh và fencing

Một job có thể được claim bởi worker A. Worker A bị pause rất lâu, lease hết hạn, worker B nhận lại cùng job. Sau đó A tiếp tục xử lý.

Nếu cả hai cùng gọi provider hoặc cùng ghi database, có thể xuất hiện duplicate effect.

### Lease chưa đủ khi worker cũ sống lại

```text
t0: Worker A claim job J, lease=30s
t1: Worker A bị pause 40s
t2: Lease của A hết hạn; B claim job J
t3: B cập nhật trạng thái thành công
t4: A tỉnh lại, ghi kết quả cũ hoặc gọi provider
```

### Fencing token

Một **fencing token** tăng theo lần claim có thể được hệ thống nhận write kiểm tra để từ chối writer cũ:

```sql
UPDATE job_results
SET status = $3,
    result_ref = $4
WHERE job_id = $1
  AND current_fencing_token = $2;
```

Việc token có ý nghĩa chỉ khi **tài nguyên đích thực thi so sánh**. Nếu payment provider không biết fencing token, local DB fencing không tự ngăn A và B cùng gọi provider. Khi đó cần stable provider idempotency, điều phối call có trạng thái và reconciliation.

### Không dùng distributed lock như bằng chứng authorization

Một worker có lock vẫn cần quyền đúng job/resource/tenant. Một process độc hại giữ lock không phải principal được phép hoàn tiền hoặc xuất dữ liệu.

## 30. Retry policy: có giới hạn, jitter và theo ngữ nghĩa

Idempotency làm retry **có thể an toàn hơn**, nhưng không có nghĩa nên retry vô hạn.

### Một policy cần xác định

- Những lỗi transport/status nào là transient.
- Operation nào có idempotency/reconciliation đủ mạnh để retry.
- Tổng deadline và per-attempt timeout.
- Số attempts tối đa, backoff và jitter.
- Retry budget/quota theo dependency, action và tenant.
- Nơi chịu trách nhiệm retry: client, gateway, service, SDK hay worker.
- Hành vi với `429`/`Retry-After` và overload.
- Trạng thái khi hết ngân sách: PENDING/UNKNOWN/FAILED theo evidence.
- Cách ghi audit/metrics mà không lộ dữ liệu.

### Ví dụ exponential backoff

\[
B_k = \min(B_{\max}, B_0 \cdot 2^k), \qquad
D_k \sim \operatorname{Uniform}(0,B_k)
\]

Với \(B_0=100\) ms, \(B_{\max}=800\) ms:

| Lần retry k | Trần backoff | Full jitter |
| --- | --- | --- |
| 0 | 100 ms | 0–100 ms |
| 1 | 200 ms | 0–200 ms |
| 2 | 400 ms | 0–400 ms |
| 3 | 800 ms | 0–800 ms |

**Giới hạn số attempts và deadline quan trọng hơn cố chạy đủ mọi lần.** Nếu deadline hết, đừng gửi một request side effect mới chỉ để rồi không chờ được kết quả.

### Retry amplification

Giả sử Gateway, BFF, service và SDK mỗi lớp thử tối đa ba lần. Khi downstream luôn lỗi, số attempts ở hop sâu nhất có thể đạt **\(3^4=81\)** trong ví dụ đơn giản. Idempotency có thể ngăn trùng một business effect, nhưng **81 requests vẫn tạo tải lớn** và có thể gây DoS.

Cần phối hợp owner retry và retry budget, không bật retry trùng lặp ở mọi layer.

## 31. Authorization tại lần lặp: idempotency key không phải quyền

Một client có thể gửi lại key `K` sau khi:

- Role của user bị revoke.
- Resource chuyển tenant hoặc owner.
- Token hết hạn.
- Approval không còn hiệu lực.
- Dữ liệu đổi classification.
- Job hết TTL.

Hệ thống phải phân biệt:

**A. Có được tiếp tục một operation đã được cấp quyền và cam kết trước đó không?**

Điều này phụ thuộc hợp đồng: **recheck at execution** hoặc **durable scoped grant** có TTL/revoke và giới hạn rõ. Không thể mặc định rằng đã được phép ở `t0` thì worker luôn có quyền ở `t1`.

**B. Caller hiện tại có được xem trạng thái/kết quả của operation không?**

Một idempotency key đã biết **không chứng minh quyền đọc**. Endpoint tra status phải kiểm principal, tenant, action và projection. Nếu user không còn quyền xem thông tin nhạy cảm, không trả response cũ chứa dữ liệu chỉ vì key khớp.

### Ví dụ anti-pattern nghiêm trọng

```ts
// SAI: lookup cache theo key trước authn/authz rồi trả nguyên response.
const cached = await idempotencyStore.get(req.headers["idempotency-key"]);
if (cached) return res.json(cached.responseBody);

const actor = await authenticate(req);
await authorize(actor, req.body);
```

Một actor biết/đoán/trùng key có thể nhận kết quả của người khác.

### Hướng xử lý

```text
authenticate request
  -> parse key và action
  -> xác minh resource/tenant liên quan
  -> authorize quyền xem hoặc tạo operation
  -> lookup idempotency record trong đúng scope
  -> fingerprint + owner + action/resource verification
  -> trả projection được phép hoặc thực hiện workflow
```

Đối với operation đang chạy, chính sách quyền để **thực thi tiếp** và quyền để **xem kết quả** có thể khác nhau. Cần ghi rõ contract, không dùng một boolean `authorized` chung.

## 32. Cross-tenant key collisions và data isolation

Trong SaaS, hai tenant có thể cùng dùng key `payment-123` mà không liên quan nhau. Nếu idempotency store chỉ index theo key, tenant B có thể:

- Nhận lại kết quả operation của A.
- Nhận response chứa resource/amount của A.
- Ngăn operation của A chạy do collision.
- Dò sự tồn tại của giao dịch A qua status/latency.
- Gây cache poisoning nếu được viết cùng namespace.

### Bất biến

```text
(tenant_A, action, resource_O1, K)
  ≠
(tenant_B, action, resource_O2, K)
```

Dù cùng `K`, hai scope phải được tách. Với hệ thống user thuộc nhiều tenant, **active tenant** phải được kiểm tra membership ở server, không lấy nguyên header `X-Tenant-ID` làm quyền.

### Không dùng secret để che lỗi phân quyền

Idempotency key ngẫu nhiên khó đoán giúp giảm collision, nhưng **không phải bearer capability mặc định**. Dù UUID khó đoán, vẫn cần object-level authorization khi tạo, retry hoặc xem operation.

## 33. Lưu giữ idempotency record và replay sau khi hết hạn

Idempotency không thể được bảo đảm vô thời hạn chỉ bằng bảng cache TTL ngắn.

Ví dụ provider giữ key 24 giờ. Client hoặc worker replay cùng operation sau ba ngày:

- Local idempotency record đã bị xóa.
- Provider cũng hết retention key.
- Backend tưởng đây là giao dịch mới.
- Có thể xuất hiện thanh toán thứ hai.

### Các tầng lưu giữ

| Dữ liệu | Vai trò | Điều cần thiết kế |
| --- | --- | --- |
| Active operation state | Ngăn trùng khi xử lý | Durable, atomic, có owner/tenant |
| Idempotency key mapping | Nhận biết retry cùng intent | Scope, TTL theo retry window |
| Provider reference | Reconcile effect ngoài | Lưu theo nghĩa vụ giao dịch |
| Business invariant record | Không thanh toán trùng order trái nghiệp vụ | Có thể cần tồn tại lâu hơn key |
| Audit | Điều tra action/attempt | Trường tối thiểu, retention có căn cứ |
| Tombstone/finished marker | Nhận biết operation cũ không được chạy lại | Theo retention/replay threat model |

**Một TTL quá ngắn có thể phá idempotency**. **TTL vô hạn cho raw request/response** lại tăng rủi ro privacy và storage. Cần phân loại theo mục đích, giữ **reference/fingerprint/state tối thiểu** trong thời hạn đủ và dựa trên business invariant bền vững ở nơi cần.

### Tránh key reuse sau TTL

Một API có thể quyết định rằng key đã hết hạn thì caller phải tạo **ý định mới được xác nhận** và tiếp tục kiểm tra trạng thái business trước khi thực hiện. Đừng âm thầm xem key cũ là operation mới nếu replay có thể gây side effect nguy hiểm.

## 34. Idempotency response contract và HTTP status

Có nhiều thiết kế hợp lệ; chọn và ghi rõ **ngữ nghĩa**, không chỉ status code.

| Tình huống | Một hướng response | Điều kiện cần |
| --- | --- | --- |
| Request hợp lệ, operation mới đã hoàn tất | `201 Created` hoặc `200 OK` | Effect đã được xác minh theo contract |
| Accepted nhưng xử lý bất đồng bộ | `202 Accepted` + operation ID | Có state bền vững để truy vấn |
| Retry cùng key, effect đã thành công | `200` hoặc replay status ban đầu | Chỉ trả dữ liệu hiện tại actor có quyền xem |
| Retry cùng key, đang chạy | `202` / `409` / trạng thái pending theo contract | Không khởi tạo operation mới |
| Cùng key nhưng fingerprint khác | `409 Conflict` hoặc lỗi hợp đồng tương đương | Không reuse kết quả sai intent |
| Caller không được phép | `403` hoặc `404` để ẩn resource | Không tạo side effect và không lộ thông tin |
| Không xác định được provider outcome | `202`/trạng thái UNKNOWN hoặc lỗi phù hợp | Không báo “chắc chắn thất bại” |
| Kết quả cuối thất bại nghiệp vụ | Status theo domain | Có bằng chứng không còn effect đang pending |

**Không có quy định rằng mọi API idempotent phải trả cùng HTTP status và body từng byte trên mọi retry.** Một số contract replay response nguyên vẹn; số khác trả trạng thái operation hiện tại. Điểm bắt buộc là **side effect và quyền truy cập đúng**, không phụ thuộc client suy đoán từ một mã HTTP.

### Response cache có dữ liệu nhạy cảm

Không nên lưu raw `Authorization`, session cookie, signed URL dài hạn hoặc toàn bộ payment payload vào idempotency record chỉ để replay nhanh. Nếu response cũ chứa capability đã hết hạn hoặc được revoke, hãy trả **reference và projection hiện tại được phép**, thay vì phát lại quyền cũ.

## 35. Idempotency và thứ tự sự kiện

Một hệ thống event-driven có thể nhận:

```text
PaymentCreated
PaymentAuthorized
PaymentCaptured
PaymentAuthorized (duplicate đến muộn)
```

Nếu handler “event đến sau thắng” thì event cũ có thể đưa state từ `CAPTURED` lùi về `AUTHORIZED`.

### Bảo vệ state transition

- Định nghĩa **state machine** theo từng loại payment/refund/order.
- Map external event vào operation/resource được xác minh.
- Không dùng timestamp từ payload chưa tin để tự quyết định ưu tiên.
- Giữ provider reference, event ID, version hoặc sequence nếu contract cung cấp.
- Áp update có điều kiện và transaction.
- Nhận event trùng như **no-op về nghiệp vụ** khi đã đạt state tương ứng.
- Với event mâu thuẫn, đánh dấu cần reconcile thay vì ghi đè tùy ý.
- Chỉ phát downstream effect khi transition hợp lệ **thực sự xảy ra**.

### SQL conditional state change

```sql
UPDATE payment_operations
SET state = 'SUCCEEDED',
    version = version + 1,
    updated_at = NOW()
WHERE operation_id = $1
  AND tenant_id = $2
  AND state IN ('PENDING', 'UNKNOWN')
RETURNING operation_id, version;
```

Nếu không trả row, caller phải kiểm trạng thái và event contract; không tự force update bỏ điều kiện. Một event `SUCCEEDED` vẫn cần xác minh chữ ký/nguồn, merchant account, amount/currency và mapping đúng operation.

## 36. Webhook: chữ ký hợp lệ không thay dedup

Một payment provider gửi `payment.succeeded` qua webhook. Handler cần:

1. Giới hạn kích thước và parse body theo cơ chế signature.
2. Xác minh chữ ký/identity, timestamp/freshness khi có theo contract.
3. Dùng provider account + event ID chống replay/dedup.
4. Map provider operation ID đến local operation/tenant/order.
5. Xác minh amount, currency và state transition.
6. Ghi trạng thái bằng transaction/conditional update.
7. Phát outbox fulfillment nếu transition hợp lệ xảy ra lần đầu.
8. Ack/retry theo contract mà không nhân business effect.

### Anti-pattern

```ts
// SAI: webhook trùng có thể tạo shipment mới nhiều lần.
app.post("/webhook", async (req, res) => {
  if (req.body.status === "paid") {
    await shipments.create(req.body.orderId);
  }
  res.sendStatus(200);
});
```

Bên cạnh duplicate, đoạn trên thiếu chứng thực webhook và mapping resource. Một attacker có thể giả status/ID để tạo shipment trái phép.

### Bảo vệ hiệu lực của event

Chữ ký hợp lệ vẫn có thể xác thực **một event cũ được gửi lại**. Cần kết hợp signature với event ID/state machine/idempotency. Đừng coi "signed" đồng nghĩa "new" hoặc "authorized for any local order".

## 37. Data integrity khi input thay đổi giữa retries

Một request ban đầu gửi:

```json
{
  "orderId": "O1",
  "coupon": "PROMO10"
}
```

Giữa hai attempts, giá, thuế hoặc trạng thái coupon đã thay đổi. Nếu mỗi retry tính lại amount nhưng vẫn dùng cùng operation key, backend có thể gửi số tiền khác dưới một ý định.

### Hai mô hình hợp lệ

**Snapshot immutable intent:** Khi operation được chấp nhận, server ghi amount/currency/tax/version và dùng snapshot đó cho các attempts. Các chính sách nghiệp vụ quyết định snapshot còn hiệu lực đến khi nào.

**Revalidate-and-reject:** Nếu order/version thay đổi trước khi thực hiện, operation chuyển conflict/expired/failed phù hợp. Client phải xác nhận **ý định mới** với key mới.

Không nên ngầm thay amount trong một operation đã có provider reference, hoặc tự hạ/đổi giá trị để retry “chạy được”.

### Phân biệt metadata và intent

Một trace ID mới hoặc IP client khác ở retry có thể không thay bản chất ý định. Một recipient ID, account, amount, resource hoặc permission khác **thay đổi ý nghĩa effect**. Fingerprint cần căn cứ domain, không so sánh raw byte không phân loại.

## 38. Lỗi chính sách: fail securely, không “retry bằng quyền cao”

Một số lỗi không được biến thành action chỉ nhờ retry:

| Tình huống | Hành vi an toàn | Anti-pattern |
| --- | --- | --- |
| Authorization `DENY` | Không thực thi; audit | Retry bằng system admin |
| PDP `INDETERMINATE`/timeout | Không gây effect khi thiếu PERMIT | `catch { return true }` |
| Tenant không xác minh được | Không truy cập data/payment khác | Dùng `lastTenant` global |
| Token hết hạn | Refresh theo principal/audience/scope được phép | Fallback credential rộng |
| DB version conflict | Đánh giá lại state/intent | Bỏ version trong UPDATE |
| Unique key conflict khác fingerprint | Báo conflict | Tạo key ngẫu nhiên mới và chạy lại |
| Provider timeout sau gửi | UNKNOWN/reconcile | Coi chưa có effect và tạo charge mới |
| Job grant hết hạn | Recheck/stop theo contract | Dùng quyền worker để bỏ qua |
| TLS certificate lỗi | Sửa trust/config | Tắt certificate validation |
| External result sai format | Không suy success | Trả `SUCCEEDED` mặc định |

**Idempotency bảo vệ integrity nhưng có thể bị vô hiệu nếu handler sử dụng fail-open fallback.** Quyết định an toàn khi không chắc là **không thực hiện action mới trái quyền**, đồng thời giữ trạng thái để xử lý tiếp có kiểm soát.

## 39. Observability: audit operation và attempt tách biệt

Nếu mọi attempt đều dùng operation ID riêng, đội vận hành không thể dễ dàng chứng minh “một ý định đã tạo bao nhiêu effect”.

### Những trường cần theo dõi

| Trường | Mục đích |
| --- | --- |
| `operationId` | Danh tính business intent |
| `idempotencyKeyRef` | Liên kết retry, không cần log raw key nếu nhạy cảm |
| `tenantId`, `actorRef` | Scope/owner đã xác minh |
| `action`, `resourceRef` | Loại thao tác và đối tượng |
| `requestFingerprintRef` | Phát hiện payload mismatch |
| `attemptNo`, `requestId`, `traceId` | Thứ tự các lần thử |
| `stateBefore`, `stateAfter` | State transition bền vững |
| `providerAccountRef`, `externalAttemptRef` | Đối soát với đối tác |
| `retryReason`, `timeoutPhase` | Giải thích việc retry |
| `authzDecision` / policy version | Quyền lúc cần thiết |
| `jobId`/`eventId` | Theo dõi queue/worker |
| `duplicateSuppressed` | Đo số lần ngăn duplicate |
| `reconciliationStatus` | Tình trạng outcome UNKNOWN |
| `outcome` | Kết quả business và transport riêng biệt |

**Không ghi full card data, secret, raw token hoặc PII không cần**. Audit cũng phải có data minimization, retention và quyền xem theo nhiệm vụ.

### Metrics giúp thấy lỗi thiết kế

- Attempts per logical operation.
- Duplicates suppressed per action.
- Idempotency key conflict count.
- Operations stuck `IN_PROGRESS`/`UNKNOWN`.
- Reconciliation latency và tỷ lệ manual review.
- Failed authorization on retry/replay.
- Side effects per operation (nên phù hợp contract).
- Retry amplification per tenant/dependency.
- Stale worker claims/fencing rejections.

Metric riêng **không thể chứng minh không duplicate**; cần data constraints và negative tests.

## 40. Threat model: attacker có thể khai thác retry thế nào?

| Kịch bản | Tài sản bị đe dọa | Phòng vệ |
| --- | --- | --- |
| Gửi lại cùng `POST /payments` nhiều lần | Balance và integrity giao dịch | Scoped durable operation + provider idempotency |
| Cùng key nhưng đổi amount | Transaction integrity | Fingerprint + immutable intent |
| Đoán key của tenant khác | Confidentiality + authorization | Tenant/actor/action scope, check before result |
| Hai requests cùng key chạy song song | Duplicate grants/orders | Unique constraint + atomic reservation |
| Gateway và SDK cùng retry | Availability | Retry owner/budget/backoff/jitter |
| Worker replay DLQ sau revoke | Privilege/integrity | Scoped grant/recheck at execution |
| Provider timeout sau charge | Double charge | UNKNOWN + reconciliation |
| Webhook hợp lệ gửi lại | Duplicate fulfillment | Event dedup + guarded state transition |
| Event cũ đến sau event mới | Workflow integrity | State machine, versions, authoritative mapping |
| Worker cũ chạy sau lease expiry | Duplicate external effects | Fencing where enforced, provider idempotency |
| Client dùng key như authorization | Information disclosure | Object-level authorization on status/result |
| Trùng key sau cache TTL | Duplicate old effect | Durable business invariant + retention policy |
| Duplicated DELETE triggers email | Notification spam | Separate idempotent event/notification operation |
| Refund retries vượt hạn mức | Financial loss | Reservation + sum invariant + operation key |
| File complete replay | Duplicate object/ACL | Upload operation state + unique file creation |
| Idempotency record lưu full response | PII/token disclosure | Minimal stored result + per-request projection |

**Thực hiện threat model từ góc nhìn actor ít quyền:** họ có thể làm chậm request, gửi lặp, thay header/key, tranh chấp concurrent requests hoặc kích hoạt job replay như thế nào?

## 41. Ma trận kiểm thử chấp nhận

| Test | Bất biến cần xác minh |
| --- | --- |
| POST payment hợp lệ một lần | Một operation được reserve và xử lý đúng |
| Client retry cùng key/payload | Không tạo operation/effect thứ hai |
| Client retry cùng key khác payload | Conflict, không silently reuse |
| Tenant B dùng key giống tenant A | Không nhận dữ liệu hoặc ngăn effect của A |
| Actor khác biết key A | Không được xem result A nếu thiếu quyền |
| Policy DENY trước reserve | Không có payment/grant/job mới |
| Policy timeout | Không có side effect trái quyền |
| Request timeout sau provider commit | UNKNOWN/reconcile, không tạo charge mới |
| Crash sau local commit trước HTTP response | Retry tìm lại operation đã commit |
| Hai requests cùng key đồng thời | Một logical operation, không có duplicate |
| Hai key khác nhau cùng order | Áp business invariant để ngăn charge ngoài contract |
| Cùng key sau khi state SUCCEEDED | Trả status có phân quyền, không thực thi tiếp |
| Cùng key khi state IN_PROGRESS | Không tạo executor thứ hai không điều phối |
| Provider trả 429/503 | Bounded retry với jitter/deadline |
| Provider trả 403 | Không admin fallback |
| Unique constraint xung đột | Không force insert bằng key khác |
| Outbox publish event hai lần | Consumer không tạo downstream effect trùng |
| Worker crash sau external effect | Reconcile/stable provider key |
| Webhook event trùng | Không fulfill/notify hai lần ngoài contract |
| Webhook hợp lệ nhưng sai account/amount | Không map vào order khác |
| Event sai thứ tự | Không chuyển state sai |
| User role revoke trong lúc job chờ | Theo recheck/grant contract, không nâng quyền |
| Worker lease expired | Stale worker không overwrite DB/side effect ngoài control |
| Refund hai operations khác nhau hợp lệ | Cho phép nếu còn hạn mức và được phê duyệt |
| Refund R1 gửi lại | Không trừ thêm refundable balance |
| Inventory reserve retry | Không trừ tồn kho lần thứ hai |
| Inventory reserve hai orders cạnh tranh | Không oversell |
| Inventory release retry | Không cộng stock hai lần |
| Upload complete retry | Một logical file record và ACL |
| Cache idempotency record hết hạn | Không tạo effect nguy hiểm từ replay cũ |
| Error logging | Không lộ raw key, token, response nhạy cảm |
| Normal happy path | Hoàn thành đúng chức năng, không kẹt do dedup |

### Lưu ý khi xây test

**Chỉ assert `HTTP 200/409/500` là không đủ.** Cần kiểm:

- Số row operation và state.
- Số payment provider intents/captures/refunds trong sandbox.
- Số grant hoặc reservation tồn kho.
- Outbox/inbox và số event đã chuyển.
- Job/executor claim và lịch sử attempts.
- File/export object và ACL.
- Notification sandbox, webhook redelivery và audit.
- Phạm vi dữ liệu phản hồi theo tenant/actor.
- Những state cần reconciliation sau failure injection.

## 42. Gherkin: kiểm thử idempotent mutation

```gherkin
Scenario: Retry cùng ý định không nhân đôi thanh toán
  Given user A được phép thanh toán order O1 của tenant A
  And payment operation OP1 có key K1 và intent fingerprint F1
  When A gửi lại cùng payment request bằng key K1 nhiều lần
  Then hệ thống gắn mọi retry với OP1
  And không tạo thêm business payment ngoài hợp đồng

Scenario: Cùng key khác nội dung không được chấp nhận
  Given key K1 đã reserve cho order O1 với amount 149900
  When caller dùng K1 cho order O2 hoặc amount khác
  Then hệ thống phát hiện fingerprint/scope conflict
  And không tạo charge mới và không trả result của O1 sai quyền

Scenario: Timeout sau provider commit phải đối soát
  Given provider đã tạo payment intent cho OP1
  And response từ provider bị mất trên mạng
  When worker hoặc client retry OP1
  Then hệ thống không kết luận lần trước chưa thực thi
  And dùng stable reference hoặc provider idempotency để đối soát
  And không tạo một logical payment thứ hai ngoài hợp đồng

Scenario: Hai concurrent requests chỉ reserve một operation
  Given chưa có operation cho tenant A/action payment.create/key K1
  When hai request hợp lệ cùng key K1 chạy đồng thời
  Then unique constraint và transaction bảo đảm một reservation
  And request còn lại nhận trạng thái của operation hiện có

Scenario: Không lộ kết quả qua idempotency key
  Given operation OP1 thuộc tenant A và có kết quả nhạy cảm
  And caller B thuộc tenant B biết key K1
  When B yêu cầu retry hoặc tra cứu OP1
  Then B không nhận metadata/response của OP1 ngoài quyền
  And hệ thống không gây side effect lên OP1 bằng danh tính B

Scenario: Retry refund không hoàn hai lần
  Given refund operation R1 đã hoàn 200000 cho payment P1
  When R1 được gửi lại do timeout
  Then không tạo refund operation mới
  And tổng refunded của P1 không tăng thêm bởi retry R1

Scenario: Hai refund độc lập vẫn chịu tổng hạn mức
  Given payment P1 có refundable amount 100000
  When R1 và R2 cùng yêu cầu hoàn 80000 trong hai operations khác nhau
  Then hệ thống không reserve quá refundable amount
  And thao tác không đủ số dư bị từ chối hoặc chờ hợp lệ

Scenario: Replay event không tạo shipment mới
  Given event E đã gây fulfillment hợp lệ cho order O1
  When broker giao lại E
  Then consumer nhận ra event/operation đã được xử lý
  And không tạo fulfillment trùng ngoài hợp đồng

Scenario: Policy timeout không tự mở quyền
  Given PDP không thể xác minh permission role.grant
  When actor retry yêu cầu cấp role với cùng key
  Then không có role mới được cấp
  And service không dùng admin credential làm fallback

Scenario: Approval phiên bản cũ không dùng cho số tiền mới
  Given invoice I1 được approve với version 10 và amount 100000
  And I1 đã được sửa thành version 11 và amount 900000
  When worker retry thực thi approval phiên bản 10
  Then hệ thống không chuyển tiền cho amount 900000
  And báo conflict hoặc yêu cầu approve lại theo policy

Scenario: File upload complete không tạo bản ghi thứ hai
  Given upload U1 đã tạo logical file F1 thành công
  When client gửi lại complete U1 sau timeout
  Then hệ thống không tạo file/grant trùng trái hợp đồng
  And chỉ trả thông tin F1 nếu caller còn được phân quyền
```

## 43. Fault injection: thử đúng các cửa sổ thất bại

Một chương trình kiểm thử đáng tin nên **ép lỗi tại những điểm giữa hai hệ thống**, thay vì chỉ tạo HTTP `500` trước khi xử lý.

```text
A. Trước commit operation reservation.
B. Sau commit reservation, trước schedule worker.
C. Hai requests cùng key vào DB cùng lúc.
D. Sau claim, trước external provider call.
E. Provider đã commit rồi cắt response.
F. Worker nhận provider result rồi crash trước local state commit.
G. Gateway timeout nhưng downstream vẫn tiếp tục.
H. DB commit state thành công rồi mất HTTP response.
I. Outbox publish thành công rồi crash trước mark published.
J. Consumer gửi email thành công rồi crash trước ack.
K. Lease worker A hết hạn, worker B claim lại, A tiếp tục chạy.
L. Một approval bị revoke hoặc resource đổi version giữa check/use.
M. Idempotency TTL hết, message cũ được replay.
N. Hai tenant cùng dùng string idempotency key.
O. Token hết hạn giữa attempts.
P. Provider trả unknown/pending nhưng webhook thành công đến sau.
Q. Event có chữ ký hợp lệ đến trùng hoặc sai thứ tự.
R. Policy service timeout/INDETERMINATE.
S. Cache kết quả còn chứa signed URL/token đã hết hiệu lực.
```

### Với mỗi tình huống, trả lời

1. **Có bao nhiêu business operations** được tạo?
2. **Có bao nhiêu external side effects** được xác minh?
3. Operation ở trạng thái nào: IN_PROGRESS, UNKNOWN, SUCCEEDED...?
4. Ai có quyền retry/tra status/cancel/reconcile?
5. Có thể phát sinh side effect **ở tenant khác** không?
6. Có lời hứa nào trong response không được chứng minh không?
7. Có cơ chế hồi phục hoặc manual review không?
8. Có audit/trace để nối toàn bộ attempts về cùng operation không?

Khi thử thanh toán, hoàn tiền, xuất dữ liệu nhạy cảm, dùng **sandbox và fault injection được kiểm soát**, không cố tình gây side effect thật trên production.

## 44. ADR mẫu: idempotency cho thanh toán và fulfillment

```text
Title:
  Durable idempotency and reconciliation for payment mutations.

Context:
  Checkout API, gateway, SDK và workers đều có retry.
  Provider có thể commit trước khi HTTP response đến.
  Fulfillment consumer nhận duplicate events.

Security invariants:
  - Một business payment intent không bị charge trùng do retries.
  - Caller không truy cập result của tenant khác dù biết key.
  - Amount/currency/provider account không đổi trong operation.
  - Authorization phải hợp lệ ở bước tạo và thực thi theo contract.
  - Webhook/replay không nhân fulfillment.
  - UNKNOWN không được tự chuyển thành FAILED_NOT_EXECUTED.

Decision:
  - Dùng durable operationId có owner, tenant, action,
    resource và immutable request fingerprint.
  - Unique constraint reserve scoped idempotency key.
  - Conditional state transition/claim cho concurrent workers.
  - Tách request/attempt identity khỏi business operation.
  - Chỉ provider executor được gửi external calls với key ổn định.
  - Áp deadline, bounded retry/backoff/jitter và budget.
  - Xử lý provider timeout bằng UNKNOWN/reconciliation.
  - Ghi business commit + outbox trong transaction local.
  - Consumer dùng inbox/state transition để chống redelivery.
  - Tra status/result phải authorize caller mỗi lần.
  - Idempotency retention và provider key lifetime được document.
  - Audit attempts/operations riêng mà không lưu full PII/token.

Alternatives:
  A. Retry POST với UUID mới mỗi lần.
  B. Chỉ dùng in-memory cache key theo request.
  C. Durable operation + DB constraints + provider contract
     + outbox/inbox + reconciliation.

Chosen:
  C, vì A dễ double charge; B mất state khi restart và
  không có hiệu lực qua nhiều replicas.

Tradeoffs:
  Thêm operation store, migrations, workers, reconciliation,
  version/lease state và fault injection tests.
  Có thể tăng thời gian nhận kết quả cuối.
  Đổi lại giảm duplicate effects và làm rõ trạng thái UNKNOWN.

Residual risks:
  Nếu provider không có idempotency hoặc lookup đáng tin,
  một cửa sổ duplicate effect vẫn có thể tồn tại; cần
  giới hạn attempts, manual review và quy trình khắc phục.

Acceptance:
  Lost response after provider commit không double charge.
  Concurrent same-key requests chỉ reserve một operation.
  Same key/different intent bị conflict.
  Cross-tenant key reuse không lộ kết quả.
  Duplicate/out-of-order events không double fulfill.
  Permission revoke và policy failure không mở quyền.
```

ADR production cần có **owner của từng invariant, số liệu timeout thực nghiệm, provider contract hiện hành, TTL idempotency, quyền manual override và quy trình đối soát cụ thể**. Không nên sao chép giá trị kỹ thuật từ ví dụ mà bỏ qua kiểm chứng.

## 45. Lộ trình triển khai có kiểm soát

### Bước 1 — Liệt kê mutation và side effect

Lập inventory endpoint, RPC, queue/worker, event, webhook, storage và đối tác có thay đổi trạng thái. Đánh dấu những effect **không thể hoàn tác hoặc có chi phí cao**.

### Bước 2 — Định nghĩa identity của business operation

Một lần nhấn “thanh toán đơn” khác gì một lần thử gửi HTTP? Hai yêu cầu giống payload khi nào là cùng ý định và khi nào là hai ý định hợp lệ? Ghi rõ theo từng domain.

### Bước 3 — Viết security invariants

Ví dụ:

- Không thanh toán hai lần vì retry.
- Không hoàn vượt số đã thu.
- Không trừ tồn kho hai lần cho cùng reservation.
- Không cấp role sau khi approval bị revoke.
- Không lộ operation A qua key trùng của tenant B.

### Bước 4 — Thiết kế scope và fingerprint

Gắn tenant/owner/action/resource với key, cố định payload nghiệp vụ, xử lý mismatch và key TTL. Không dùng key như credential.

### Bước 5 — Triển khai durable operation store

Dùng unique constraint, transaction/conditional update và state machine. Không dựa vào in-memory mutex hoặc một Redis GET–SET không nguyên tử để bảo vệ nhiều replicas.

### Bước 6 — Đặt điểm sở hữu external effect

Tách nơi reserve operation khỏi nơi gọi provider. Dùng job có trạng thái bền vững, claim/version/fencing khi thích hợp và stable external operation reference.

### Bước 7 — Thiết kế retry và UNKNOWN

Phân loại transient/permanent/security errors. Có bounded attempts, deadline, jitter, retry budget, reconciliation và manual review.

### Bước 8 — Bảo vệ downstream events

Ghi outbox cùng transaction; áp inbox/dedup/conditional state ở consumer; không coi broker guarantee là bảo đảm provider external effect.

### Bước 9 — Thu hẹp quyền

Kiểm authorization tại tạo operation, execute job và đọc kết quả theo hợp đồng. Tách IAM/DB role của payment, notification, fulfillment và support.

### Bước 10 — Kiểm thử concurrency và crash

Ép duplicate requests, lost response after commit, worker replay, stale lease, key collision across tenant, policy failure và TTL replay.

### Bước 11 — Rollout/migration

Client cũ có thể chưa gửi key; cần chiến lược áp dụng key (server-side intent, operation creation hoặc API version) và tránh bật retry non-idempotent khi chưa có hợp đồng. Giám sát conflict/duplicate/UNKNOWN.

### Bước 12 — Vận hành và rà soát

Đo reconciliation backlog, TTL/replay window, attempts per operation, external effects per operation và bất biến kinh doanh. Mọi provider/API upgrade cần review lại idempotency contract.

## 46. Các ngộ nhận thường gặp

**“Idempotent nghĩa là handler chỉ chạy đúng một lần.”** Handler có thể chạy nhiều lần; quan trọng là business effect theo contract không nhân đôi.

**“Có idempotency key là đủ.”** Key còn cần scope, fingerprint, durable storage, concurrency control, expiry và authorization.

**“UUID khó đoán bảo đảm quyền.”** Không. Idempotency key không phải giấy phép xem hoặc thực hiện operation.

**“Cứ hash raw JSON là giải quyết mọi thứ.”** Phải chuẩn hóa semantic fields và lấy dữ liệu có thẩm quyền. Whitespace, thứ tự field và giá trị server-side có thể làm raw hash sai mục đích.

**“Cùng amount nghĩa là cùng giao dịch.”** Hai ý định mua hợp lệ có thể có cùng amount. Phải dùng business operation identity.

**“Retry nên tạo UUID mới để tránh key collision.”** Làm vậy biến retry thành operation mới, dễ nhân side effect.

**“HTTP 500/504 nghĩa là transaction đã rollback.”** Provider hoặc downstream có thể đã hoàn tất effect dù response thất bại.

**“Dùng DB transaction là rollback được email/HTTP.”** Không: transaction local không tự bao trùm external provider.

**“Outbox bảo đảm không bao giờ có duplicate event.”** Publisher có thể publish lại; consumer cần idempotency.

**“Broker exactly-once nghĩa là email/payment exactly-once.”** Guarantee chỉ áp trong phạm vi định nghĩa của broker, không tự chuyển ra hệ thống ngoài.

**“Dùng distributed lock thì luôn chỉ có một worker.”** Lease hết hạn/stale worker có thể tiếp tục; cần fencing nơi nhận effect hoặc provider idempotency.

**“Không có duplicate key thì không có overselling.”** Hai orders có keys khác nhau vẫn cạnh tranh cùng inventory; cần invariant nguyên tử.

**“Retry DELETE luôn an toàn ở mọi code.”** Primary resource state có thể idempotent nhưng notifications, file cleanup và policy còn phải kiểm soát.

**“Có cùng key thì trả lại response cũ cho bất kỳ caller.”** Có thể làm lộ kết quả tenant khác, token hoặc signed URL đã hết hạn.

**“Timeout của PDP thì retry bằng admin.”** Đây là fail-open/escalation; thiếu PERMIT thì không gây mutation nhạy cảm.

**“Mọi trạng thái FAILED đều có nghĩa chưa có effect.”** Phải phân biệt lỗi transport, trạng thái provider chưa rõ và thất bại nghiệp vụ được xác minh.

**“Key lưu 24 giờ thì chống được mọi replay về sau.”** Replay muộn có thể xảy ra; cần retention/business invariant/expiry tương xứng.

**“Dedup eventId là đủ để xử lý thứ tự.”** Event cũ hợp lệ vẫn có thể phá state nếu không có state machine và version.

**“Không có bất kỳ side effect phụ nào khi retry mới là idempotent.”** Log/metrics có thể xuất hiện nhiều lần; phải làm rõ **effect nghiệp vụ** và kiểm soát side effect khác.

**“Một response 200 chứng minh quyền hiện tại.”** Nếu result được cache từ operation cũ, vẫn phải kiểm quyền xem và trả projection hợp lệ.

## 47. Bài tập tình huống

### Tình huống A — Thanh toán sau mất response

Provider đã commit intent nhưng trả timeout. Client retry với key mới.

*Yêu cầu:* vẽ timeline và state machine, chọn stable operationId, chiến lược provider lookup/UNKNOWN, test không double charge.

### Tình huống B — Hai request trùng key chạy song song

API chạy 8 replicas. Hai requests cùng key/payload đồng thời `SELECT` thấy không tồn tại, rồi cùng tạo payment.

*Yêu cầu:* sửa bằng unique constraint/transaction, giải thích vì sao in-memory map và check-then-insert không đủ.

### Tình huống C — Key trùng giữa tenant

Tenant A và B cùng gửi `Idempotency-Key: checkout-1`, backend chỉ cache theo chuỗi key.

*Yêu cầu:* thiết kế namespace, fingerprint, authorization khi tra result và negative test chống cross-tenant leak.

### Tình huống D — Cùng key nhưng đổi amount

Một client gửi refund 200.000 VND với key R1, sau timeout gửi 300.000 VND với cùng key.

*Yêu cầu:* xác định logic conflict, giữ immutable intent, không tạo thêm refund và cách tạo refund mới hợp lệ.

### Tình huống E — Hai refunds khác nhau cạnh tranh

Payment còn được hoàn 100.000 VND; hai refund operations riêng cùng yêu cầu 80.000.

*Yêu cầu:* thiết kế atomic reservation và invariant tổng số tiền, test concurrent writes, xử lý reservation bị kẹt.

### Tình huống F — Outbox publisher crash

DB đã commit payment status + outbox; publisher gửi event rồi crash trước mark published. Consumer tạo shipment khi nhận.

*Yêu cầu:* thiết kế inbox, shipment operation ID và atomic state transition; chỉ ra rủi ro với external shipping API.

### Tình huống G — Email gửi rồi worker crash

Provider email gửi thành công, worker crash trước khi lưu kết quả. Queue phát lại.

*Yêu cầu:* nhận diện crash window, xem provider idempotency/reconciliation, cân nhắc chấp nhận duplicate hay dùng workflow hạn chế rủi ro.

### Tình huống H — Grant đã bị thu hồi

User tạo request cấp quyền đọc, grant sau đó bị revoke. Một job retry cũ sử dụng same key và re-apply grant.

*Yêu cầu:* thiết kế revoke state, permission at execution/durable grant model, ngăn replay tạo quyền lại ngoài contract.

### Tình huống I — Upload complete hai lần

Một upload multipart được complete nhưng client mất response. Lần thứ hai backend tạo file record mới và phát hai notification.

*Yêu cầu:* thiết kế upload operation state, manifest/checksum, private object key, unique file record và idempotent event.

### Tình huống J — Stale lease

Worker A bị pause, lease hết hạn và B claim. A tỉnh lại gửi lệnh provider.

*Yêu cầu:* chỉ ra giới hạn distributed lock, đề xuất fencing tại DB và provider idempotency/UNKNOWN handling.

### Tình huống K — Key đã hết TTL

Một event thanh toán ba ngày trước được replay sau khi local và provider idempotency cache hết hạn.

*Yêu cầu:* xây retention, tombstone/reference, business invariant và chính sách replay/manual review.

### Tình huống L — GET tạo side effect

Endpoint `GET /receipt` kiểm tra biên lai nhưng đồng thời capture payment; trình duyệt prefetch và gateway retry GET.

*Yêu cầu:* tách safe read khỏi mutation, thiết kế payment operation/authorization, test không capture bởi prefetch.

### Tình huống M — Approval theo phiên bản

Invoice approved ở version V, requester sửa amount trước khi worker thực thi. Worker chỉ kiểm `approved=true`.

*Yêu cầu:* ràng buộc approval với version/fingerprint, SoD, conditional update và idempotency lúc execution.

### Tình huống N — Một operation có nhiều side effects

`shareDocument` ghi grant, gửi email, tạo signed URL và cập nhật index. Handler timeout sau email.

*Yêu cầu:* phân loại primary/secondary effects, transactional outbox, email duplicate risk, signed URL TTL và dữ liệu tối thiểu.

## 48. Checklist review idempotency trước triển khai

1. **Business operation** đã được định nghĩa độc lập với HTTP request/message chưa?
2. Hệ thống phân biệt retry cùng ý định với hai ý định mới hợp lệ chưa?
3. Operation có ID bền vững, scope tenant/principal/action/resource rõ không?
4. Idempotency key có ổn định qua attempts và không bị tạo mới khi timeout không?
5. Cùng key nhưng khác intent fingerprint có bị từ chối thay vì chạy effect mới không?
6. Fingerprint lấy semantic fields từ nguồn có thẩm quyền, không tin amount/tenant tự khai không?
7. Có unique constraint hoặc cơ chế atomic reservation tại source of truth không?
8. Concurrent requests trên nhiều replicas có thể tạo hai operations không?
9. Operation state có phân biệt RESERVED, IN_PROGRESS, UNKNOWN, SUCCEEDED, FAILED không?
10. Transitions có version/conditional update/claim ownership không?
11. Worker stale lease có thể tiếp tục ghi hoặc gây effect ngoài contract không?
12. External effect có provider idempotency hoặc cách reconciliation đáng tin không?
13. Khi provider timeout, có tránh suy “chưa xảy ra” và tạo key mới không?
14. Có rõ bên nào sở hữu retries giữa client/gateway/service/SDK/worker không?
15. Có deadline, max attempts, jitter, backoff và retry budget không?
16. Lặp operation có thể tạo notification, audit hoặc event ngoài contract không?
17. DB mutation và outbox event có được commit trong transaction khi cần không?
18. Consumer có xử lý redelivery bằng inbox/state machine/unique constraint không?
19. Event trùng hoặc sai thứ tự có làm lùi trạng thái hay kích hoạt fulfillment hai lần không?
20. Webhook có kiểm signature/source, account, amount/currency và local mapping không?
21. Idempotency có bị dùng nhầm làm bằng chứng authorization không?
22. Tra status/result có kiểm caller hiện tại và scope tenant/object không?
23. Cache result có thể chứa token, PII hoặc signed URL hết hạn được replay không?
24. Quyền bị revoke giữa enqueue và execution có được xử lý theo contract không?
25. Policy timeout/INDETERMINATE có không kích hoạt mutation hoặc admin fallback không?
26. Có business invariant bổ sung cho hai operations khác nhau cùng tranh chấp resource không?
27. Refund có kiểm tổng refundable amount, không chỉ duplicate key không?
28. Inventory reserve/release có chống trừ/cộng nhiều lần và overselling không?
29. Approval có ràng buộc version/amount/recipient, không chỉ cờ mutable không?
30. File upload/complete và export có logical operation ID và private output lifecycle không?
31. Key retention/expiry có phù hợp replay window, provider TTL và nghĩa vụ giao dịch không?
32. Có định nghĩa hành vi khi key hết hạn hoặc collision với tenant khác không?
33. Audit/metrics có nối attempts với operation mà không ghi secret/raw response không?
34. Fault injection đã test **crash sau external commit, trước response/ack** chưa?
35. Negative tests có kiểm side effects thực tế ở DB, queue, storage, provider sandbox không?
36. ADR có ghi rõ **phạm vi chính xác của idempotency guarantee**, đánh đổi và rủi ro chưa giải quyết không?

## Ghi nhớ

- **Idempotency của mutation** là tính chất **lặp cùng một ý định không nhân đôi tác dụng nghiệp vụ ngoài hợp đồng**, không phải tuyên bố code sẽ chỉ chạy một lần.
- **Timeout không phải rollback.** Request có thể đã được thực thi ở server hoặc nhà cung cấp dù caller nhận lỗi.
- **Cần ID của business operation, không chỉ request ID.** Key phải ổn định, có namespace/scope, fingerprint và retention thích hợp.
- **Dùng nguồn trạng thái có thẩm quyền** với unique constraint, transaction, conditional update và state machine để xử lý concurrent retries.
- **External side effect cần idempotency của provider hoặc reconciliation.** Local DB không thể rollback một khoản tiền hoặc email đã gửi.
- **Outbox/inbox giúp phối hợp workflow nhưng không tự tạo exactly-once trên mọi hệ thống**; queue, worker và webhook có thể lặp hoặc sai thứ tự.
- **Idempotency không thay authorization.** Cần kiểm ai được tạo, thực thi và xem operation; cùng key không cho quyền truy cập chéo tenant.
- **Business invariants và idempotency bổ trợ nhau.** Chống retry một reservation không tự ngăn hai orders khác nhau oversell.
- **Fail securely:** nếu không đủ quyền, state/version đã đổi hoặc provider outcome chưa rõ, không bỏ điều kiện, không fallback admin và không giả định success/failure.
- **Chứng cứ phải đến từ kiểm thử side effect và failure injection**, không chỉ mã HTTP hoặc một dòng log “already processed”.

Khi review một thao tác thay đổi, hãy hỏi: **“Nếu request được gửi hai lần đồng thời, một lần nữa sau ba ngày, và thêm một lần bởi worker sau khi nhà cung cấp đã commit nhưng mất phản hồi, hệ thống có phân biệt được đâu là cùng ý định, ai còn được phép và effect nào đã thật sự xảy ra không?”** Một thiết kế integrity tốt phải trả lời bằng **operation contract, state machine, phạm vi quyền, ràng buộc dữ liệu, cơ chế đối soát và test âm tính**, chứ không chỉ bằng việc thêm header `Idempotency-Key`.
