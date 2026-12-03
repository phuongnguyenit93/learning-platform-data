# Correlation id và causality — Truy vết liên kết và quan hệ nhân quả trong hệ thống an toàn

Một khách hàng nhấn **Hoàn tiền** một lần. API nhận request ở vùng A, ghi một operation vào database, đẩy event qua outbox, worker tại vùng B nhận message, gọi payment provider và ghi kết quả. Sau đó người vận hành nhận hai cảnh báo trái ngược: API trả timeout, nhưng provider báo đã hoàn tiền. Cùng lúc queue giao lại event cũ, một worker khác cố thực hiện lại thao tác. Trong log có hàng trăm dòng mang các tên `requestId`, `traceId`, `correlationId`, nhưng không ai chắc dòng nào liên quan **đến cùng một ý định hoàn tiền**, và điều gì **thật sự gây ra** lệnh hoàn tiền được thực thi.

Vấn đề không chỉ là thiếu khả năng tìm log. Một hệ thống an toàn cần có khả năng trả lời:

- **Ai** đã yêu cầu hành động, trên **tài nguyên** và **tenant** nào, với quyền gì?
- **Ý định nghiệp vụ** nào được chấp nhận, đã được ghi bền vững hay chưa?
- **Request, event, job, retry và provider call** nào thuộc cùng quá trình?
- **Sự kiện nào gây ra sự kiện tiếp theo**, theo bằng chứng gì?
- Một message được giao lại có tạo thêm side effect hay chỉ là một lần thử?
- Nếu hai tác vụ chạy đồng thời, có **thật sự có thứ tự nhân quả** hay chỉ có timestamp gần nhau?
- Có thể tin và kiểm chứng hồ sơ audit đến đâu khi log có thể bị mất, bị sửa hoặc do client tự gắn ID?

Trong chương **Accountability**, **correlation ID** giúp kết nối các quan sát của cùng một luồng/ý định; **causality** giúp mô hình hóa và chứng minh quan hệ *hành động nào dẫn tới sự kiện nào*. Hai khái niệm bổ trợ nhau nhưng **không đồng nhất**. Một ID giống nhau giúp tìm dữ liệu; nó không tự chứng minh thứ tự, quyền hoặc kết quả nghiệp vụ.

Bài thuộc module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**, tập trung vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống**, nhận diện ranh giới tin cậy và giảm bề mặt tấn công. Cần coi telemetry và audit là những phần của kiến trúc an toàn, không phải những dòng `console.log` bổ sung khi sự cố đã xảy ra.

> **Bất biến trọng tâm:** mỗi thay đổi nhạy cảm phải có **danh tính operation có thẩm quyền**, sự kiện được gắn **nguồn và quan hệ nhân quả rõ ràng**, các lần thử được phân biệt với hiệu ứng nghiệp vụ, và bằng chứng đủ để dựng lại điều đã xảy ra — **không dựa riêng vào correlation ID, timestamp hoặc log không đáng tin**.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **request ID, correlation ID, trace ID, span ID, event ID, causation ID, job ID, operation ID và idempotency key**.
2. Thiết kế truyền context nhất quán qua **HTTP/gRPC, service-to-service, database, outbox, broker, worker, webhook và provider**.
3. Dùng đúng các khái niệm **trace/span parent, span link, causal parent, fan-out, fan-in và asynchronous workflow**.
4. Hiểu **W3C Trace Context**, vai trò của `traceparent`, `tracestate` và sự khác biệt với `baggage` mà không dùng header làm quyền.
5. Phân biệt **tương quan (correlation)**, **thứ tự quan sát được**, **happens-before** và bằng chứng tác động nghiệp vụ.
6. Xây dựng event envelope tối thiểu có `eventId`, `causationId`, `correlationId`/`operationId` cùng thông tin scope phù hợp.
7. Duy trì khả năng truy vết khi **retry, duplicate delivery, partial failure, timeout sau commit, failover và recovery**.
8. Thiết kế structured logs, tracing, audit và data lineage có **privacy, retention, integrity và access control**.
9. Ngăn giả mạo context, cross-tenant correlation leakage, log injection, ID collision, high-cardinality abuse và confused deputy.
10. Tạo threat model, negative/fault-injection tests, ADR, runbook và checklist đánh giá hệ thống trước triển khai.

## 2. Bài toán xuyên suốt: một yêu cầu hoàn tiền

Giả sử một SaaS hỗ trợ nhiều cửa hàng:

- User U có quyền yêu cầu hoàn tiền cho đơn `O1` của `tenant_A`.
- Hoàn tiền cần approval, amount/currency, business rules và provider reference.
- API tạo refund operation `R1` rồi ghi outbox event `E1`.
- Worker W1 nhận `E1`, tạo provider call `P1`.
- Provider ghi nhận refund nhưng response bị mất.
- Broker giao lại `E1`; worker W2 nhận và kiểm tra operation trước khi retry/đối soát.
- Webhook `E2` xác nhận kết quả cuối và kích hoạt cập nhật order.
- Một incident responder muốn xác định có **một hay hai hoàn tiền thật**.

### Một bộ định danh dễ hiểu

```text
refund operation:      R1
API request lần đầu:   req_101
API request retry:     req_102
distributed trace:     trace_T
API span:              span_A
outbox event:          E1
worker delivery #1:    attempt_1
worker delivery #2:    attempt_2
provider operation:    provider_ref_881
provider webhook:      E2
follow-up event:       E3
tenant:                tenant_A
```

Một người chỉ có `trace_T` chưa chắc đã thấy toàn bộ quá trình. Webhook từ provider có thể bắt đầu **trace mới**. Một message nằm trong queue nhiều giờ hoặc bị replay sau vài ngày cũng có thể mở trace mới. Cần một **operation/business correlation** bền vững, cùng các cạnh causality có thẩm quyền để nối những quan sát đó.

## 3. Tương quan khác nhân quả như thế nào?

**Correlation** nghĩa là hai observation có một điểm chung để liên kết: ID, request, operation, resource, time window hoặc event family.

**Causality** nghĩa là một hành động/sự kiện **gây ra hoặc là tiền đề có bằng chứng** cho hành động/sự kiện khác theo mô hình workflow.

Ví dụ:

```text
Event A: User nhấn nút "Hoàn tiền".
Event B: API tạo refund operation R1.
Event C: Outbox publish RefundRequested E1.
Event D: Worker gọi provider P1.
Event E: Provider xác nhận refund.
Event F: Order chuyển sang REFUNDED.
```

Chuỗi này có thể có quan hệ nhân quả:

```mermaid
flowchart LR
    A["A: User action"] --> B["B: Accepted operation R1"]
    B --> C["C: Event E1"]
    C --> D["D: Provider call P1"]
    D --> E["E: Provider result"]
    E --> F["F: Order state transition"]
```

Nhưng nếu một request analytics `X` và refund `B` có cùng tenant ID, việc đó **không chứng minh X gây B**. Nếu hai log ghi ở 10:00:01 và 10:00:02, timestamp tăng cũng **không tự chứng minh causal relation**.

### Quan hệ thực tế cần làm rõ

| Quan hệ | Có thể kết luận | Chưa được kết luận |
| --- | --- | --- |
| Cùng `correlationId` | Có thể liên quan cùng nhóm request/operation | Chắc chắn một event gây ra event khác |
| Cùng `traceId` | Cùng một trace context được truyền/tiếp nhận | Đã được phân quyền hoặc effect đã commit |
| `parentSpanId` | Một span là con trong cây trace theo instrumentation | Parent business action luôn tạo effect thành công |
| `causationId=E1` | Event mới tuyên bố được tạo vì E1 | Nguồn event có đáng tin hay được ký/ghi bền vững chưa |
| `eventId` giống | Message có thể là một event được giao nhiều lần | Consumer đã thực thi side effect một lần |
| `operationId` giống | Các attempts có thể cùng ý định nghiệp vụ | Caller hiện tại có quyền xem hoặc thực thi |
| Timestamp A trước B | Đồng hồ báo A có thời điểm sớm hơn B | A là nguyên nhân gây B |
| DB transaction commit | Thay đổi local đã được ghi nguyên tử trong phạm vi transaction | HTTP provider cũng đã commit hoặc email đã được gửi |

**Bài học:** cần **correlation để điều tra**, nhưng cần **bằng chứng causality, trạng thái và nguồn tin cậy** để kết luận.

## 4. Bộ từ vựng định danh cần phân biệt

| Identifier | Scope điển hình | Dùng để làm gì? | Không nên dùng làm gì? |
| --- | --- | --- | --- |
| `requestId` | Một HTTP/RPC request | Tìm log request và response | Gộp tất cả retries vào một request duy nhất |
| `correlationId` | Một luồng trao đổi/workflow theo contract | Liên kết nhiều service/trace/log | Thay authentication/authorization |
| `traceId` | Một distributed trace | Gộp spans trong trace | Bằng chứng end-to-end business operation |
| `spanId` | Một span cụ thể | Nhận diện đơn vị công việc trong trace | Global operation identity |
| `parentSpanId` | Parent của một span | Dựng cây trace | Diễn đạt mọi quan hệ fan-in/multi-parent |
| `eventId` | Một sự kiện logic | Dedup delivery; tham chiếu event | ID của lần nhận message |
| `causationId` | Quan hệ event → event/command | Biết event trước tạo ra event sau | Chứng minh duy nhất nguyên nhân mà không kiểm nguồn |
| `operationId` | Một ý định nghiệp vụ | Trạng thái, idempotency, reconciliation | Khóa truy cập tự đủ quyền |
| `idempotencyKey` | Một ý định lặp lại trong scope | Chống tạo effect trùng trên retry | Permission token hoặc ID random mỗi attempt |
| `jobId` | Job bền vững | Claim, execute, retry, status | Tin mọi queue message mang jobId |
| `attemptId` | Một lần thử gửi/xử lý | Đếm retries, xác định failure windows | ID của logical event/operation |
| `providerRef` | Operation bên thứ ba | Reconcile với payment/email/shipping | Tự cho phép đọc tài nguyên nội bộ |
| `actorRef` | Principal đã xác minh | Audit ai làm | Thay tenant/resource policy |
| `tenantRef` | Phạm vi dữ liệu nghiệp vụ | Scope correlation và authorization | Giá trị tự khai trong header |

Không có một quy tắc công nghiệp yêu cầu **mọi hệ thống phải có từng cột như trên**. Điều cần thiết là **mỗi định danh mang một ý nghĩa không nhập nhằng**, và các loại quan hệ được gắn rõ khi chúng vượt ranh giới.

## 5. Hệ thống chỉ có một correlation ID có vấn đề gì?

Giả sử tất cả event/request cùng gắn `correlationId=R1`:

```text
R1 → API request
R1 → debit/refund provider request
R1 → analytics event
R1 → fraud evaluation
R1 → notification
R1 → retry provider
R1 → webhook
```

Ta biết các hoạt động **có liên quan R1**, nhưng không biết:

- Notification do provider thành công hay chỉ do API đã nhận lệnh?
- Fraud evaluation hoàn thành trước hay sau capture?
- Webhook là bản tin mới hay duplicate?
- Retry provider có thực sự tạo lệnh khác không?
- Một approval của operation R2 bị lẫn vào R1 ở đâu?
- Có event nào sinh sai thứ tự hoặc từ principal khác không?

Một graph causality cần **node riêng cho từng event/operation** và **edge được xác minh**, không chỉ một nhãn chung.

## 6. Ba cấp correlation nên thiết kế rõ

### Cấp 1 — Một lần yêu cầu (request-level)

Mỗi inbound request có `requestId` riêng. Khi client retry do timeout, request mới có request ID mới.

```text
req_101 ── timeout
req_102 ── accepted/replayed result
```

### Cấp 2 — Luồng thực thi (trace-level)

Một distributed trace có `traceId`, gồm API span, DB span và downstream spans theo propagation. Retry có thể cùng hoặc khác trace, tùy instrumentation và context; **đừng giả định**.

### Cấp 3 — Ý định nghiệp vụ (operation-level)

Một payment/refund/export business operation có `operationId` ổn định, bền vững qua client retry, worker restart, regional failover và reconciliation.

```mermaid
flowchart TD
    OP["Business operation R1"] --> REQ1["Request req_101 / trace T1"]
    OP --> REQ2["Retry req_102 / trace T2"]
    OP --> EV["Outbox event E1"]
    EV --> W1["Consumer attempt W1 / trace T3"]
    EV --> W2["Redelivery W2 / trace T4"]
    OP --> WEB["Provider webhook / trace T5"]
```

**Request ID, trace ID và operation ID giải quyết ba bài toán khác nhau**. Một hệ thống an toàn cần liên kết chúng nhưng tránh dùng thay thế nhau.

## 7. W3C Trace Context: `traceparent` và `tracestate`

Trong HTTP và một số cơ chế truyền context, chuẩn **W3C Trace Context** định nghĩa cách truyền ngữ cảnh trace giữa những thành phần.

Một giá trị `traceparent` ở format version `00`:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Các thành phần:

```text
version          trace-id (16 bytes / 32 hex chars)
  00                  |
   |                  v
   00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
                                            ^                ^
                                            |                |
                                  parent-id (8 bytes)   trace-flags
```

Ở ví dụ này:

- `trace-id` dài **32 chữ số hex**, tất cả bằng 0 là không hợp lệ.
- `parent-id` dài **16 chữ số hex**, tất cả bằng 0 là không hợp lệ.
- `trace-flags` dài **2 chữ số hex**, có bit liên quan tới sampling theo đặc tả.
- `version` cho phép phát triển format; triển khai cần tuân thủ quy tắc parse theo version và giới hạn.
- `tracestate` là header cho metadata trace có cấu trúc theo tiêu chuẩn và provider; **không phải nơi lưu PII, bearer token, role hoặc secret**.

`traceparent` giúp tracing nối parent/child span ở các hop. Nó **không xác thực caller, không ký nội dung, không cho quyền trên resource**, và không tự gắn với durable business operation.

### Hai sai lầm hay gặp

```ts
// CỐ TÌNH SAI: tin header trace là authorization.
const traceId = req.headers["traceparent"];
if (traceId) return db.readPrivateOrder(req.params.id);
```

```ts
// CŨNG SAI: gắn customer email/token vào trace metadata.
setTraceState({
  userEmail: req.user.email,
  bearerToken: req.headers.authorization
});
```

Các trace headers là **dữ liệu được truyền qua ranh giới tin cậy**; chúng có thể do client ngoài gửi hoặc bị sửa. Cần validation, boundary policy, sampling limits và metadata minimization.

## 8. `baggage` khác `traceparent`

Trong hệ sinh thái tracing, **baggage** mang các key-value metadata dùng cho context propagation. Nó thường được chuyển tới nhiều downstream nếu không có chính sách lọc.

### Nguy cơ

- Một key có thể lan sang đối tác ngoài ý muốn.
- Cấu hình không giới hạn kích thước có thể tạo thêm băng thông/CPU.
- Client có thể giả metadata như `tenantId`, `role` hoặc `isAdmin`.
- Thông tin cá nhân/secret trong baggage có thể xuất hiện trong logs, traces hoặc request tới bên thứ ba.
- Một giá trị có thể sai hoặc hết hạn nhưng vẫn được truyền nhiều hop.

### Chính sách ví dụ

| Key | Có nên propagation? | Vì sao |
| --- | --- | --- |
| `traceparent` đã validate | Có thể, theo tracing contract | Liên kết span |
| `correlationId` opaque | Có thể, theo policy | Liên kết workflow |
| `operationId` tham chiếu | Chỉ khi cần và scope phù hợp | Truy vết ý định |
| `tenantId` từ header client | Không dùng làm authority | Client tự khai |
| `role=admin` | Không coi là permission | Phân quyền phải dựa vào token/policy |
| `email` | Tránh | PII không cần truyền khắp topology |
| `Authorization` | Không | Secret |
| `apiKey` | Không | Secret |
| `fullCustomerProfile` | Không | Dữ liệu vượt mục đích |

**Đừng để tracing propagation trở thành kênh truyền danh tính hoặc dữ liệu nhạy cảm không được phân quyền.**

## 9. Causal graph và tree tracing không hoàn toàn giống nhau

Một trace truyền thống có thể giống **cây span**: một span có một parent và nhiều child. Nhưng business workflow có thể chứa **nhiều nguyên nhân**, fan-out, fan-in và sự kiện độc lập hợp nhất.

Ví dụ một tác vụ phát hàng cần:

1. Payment đã confirmed.
2. Inventory đã reserved.
3. Fraud review đã approved.

### Fan-in có nhiều tiền đề

```mermaid
flowchart LR
    PAY["PaymentConfirmed E10"] --> SHIP["ShipOrder command C20"]
    INV["InventoryReserved E11"] --> SHIP
    RISK["RiskApproved E12"] --> SHIP
    SHIP --> OUT["ShipmentCreated E21"]
```

Một `parentSpanId` đơn lẻ **không biểu diễn hết** ba tiền đề của `ShipOrder`. Nên:

- Dùng **span links** khi instrumenting work bắt nguồn từ nhiều trace/span contexts.
- Dùng **event causal relation** hoặc dependency records cho những điều kiện nghiệp vụ bắt buộc.
- Không giả mạo một parent duy nhất rồi kết luận parent đó là nguyên nhân duy nhất.

### Hai mô hình bổ trợ

**Trace graph:** phản ánh việc xử lý qua process/RPC, latency, span status và links theo instrumentation.

**Business causal graph:** phản ánh những sự kiện/operation nào tạo điều kiện cho trạng thái nghiệp vụ tiếp theo, gắn với transaction, event IDs, versions, approvals và authority.

Không dùng trace graph thay toàn bộ event ledger khi cần chứng minh tác động nghiệp vụ.

## 10. “Happens-before” và giới hạn của timestamp

Trong một hệ thống phân tán, hai máy có đồng hồ khác nhau, network delay khác nhau và sự kiện xử lý bất đồng bộ. Ta không thể kết luận mọi sự kiện có timestamp nhỏ hơn đều là nguyên nhân của sự kiện đến sau.

Quan hệ **happens-before** (ký hiệu \(\to\)) mô tả một thứ tự nhân quả một phần:

1. Hai sự kiện trong cùng tiến trình có thể có thứ tự xác định bởi chương trình.
2. Việc gửi một message xảy ra trước khi nhận message đó theo quan hệ nhân quả.
3. Quan hệ có tính bắc cầu: \(A\to B\) và \(B\to C\) thì \(A\to C\).
4. Nếu không biết \(A\to B\) hoặc \(B\to A\), chúng có thể là **concurrent**, không nhất thiết có thứ tự nhân quả.

### Ví dụ

```text
Region A:  10:00:02.120 — Event E1 committed.
Region B:  10:00:01.900 — Worker received E1.

Do clock skew:
  wall-clock timestamp ở B nhỏ hơn A.

Nhưng vì worker thật sự nhận E1:
  commit/publish E1 là tiền đề cho receive E1
  theo cơ chế message delivery đã xác minh.
```

Timestamp vẫn hữu ích để điều tra, đo latency và correlation theo khoảng thời gian, nhưng **không được dùng một mình làm bằng chứng nhân quả hoặc giải quyết grant/revoke conflict**.

## 11. Lamport clock, vector clock và sequence number: biết dùng khi nào

Một số hệ thống cần biết **thứ tự sự kiện** mạnh hơn timestamp wall-clock.

| Kỹ thuật | Giúp được gì? | Giới hạn |
| --- | --- | --- |
| Timestamp UTC | Điều tra thời gian thực tế gần đúng | Clock skew, network delay, không chứng minh nhân quả |
| Monotonic duration clock | Đo thời gian elapsed trong process | Không so được trực tiếp across machines |
| Aggregate/version sequence | Thứ tự update cho một resource | Cần authority tạo sequence |
| Broker partition offset | Thứ tự record trong partition | Không là global order trên mọi partition |
| Lamport clock | Nếu A gây B thì timestamp logic của A nhỏ hơn B | Chiều ngược không đúng: giá trị nhỏ hơn không chứng minh A gây B |
| Vector clock | Có thể phát hiện quan hệ nhân quả/concurrent với mô hình actor phù hợp | Metadata tăng theo số actor, triển khai phức tạp |
| DB commit/LSN | Thứ tự commit trong phạm vi DB/replication | Không bao phủ external provider |
| Causal edge `causedBy` | Quan hệ event-level có thể đối chiếu | Cần nguồn đáng tin, validation và storage |

Không phải mọi SaaS cần vector clocks. Với một aggregate, **version tăng theo transaction** thường đủ để ngăn event cũ làm lùi state. Với multi-region active-active có concurrent writes, cần authority và conflict resolution được thiết kế theo domain.

### Cẩn trọng khi khôi phục sự kiện

```text
E1: OrderSubmitted version 12
E2: PaymentAuthorized version 13
E3: OrderCancelled version 14

Sau failover, E2 đến lại.
```

Không được đặt order quay về `PAYMENT_AUTHORIZED` chỉ vì handler nhận `E2` ở thời điểm sau. Cần state machine, version/fencing và idempotent processing.

## 12. Correlation không tự là authentication, authorization hay audit proof

Một client có thể gửi:

```http
X-Correlation-ID: tenantB-admin-payroll
X-Tenant-ID: tenant_B
X-Actor-ID: system_admin
```

Nếu server dùng các header này để chọn dữ liệu hoặc quyết định quyền, attacker có thể **giả tenant/actor**. Một correlation string dù khó đoán cũng không phải capability, trừ khi hệ thống **cố ý định nghĩa và bảo vệ** nó như một bearer token với các ràng buộc phù hợp.

### Những ranh giới phải tách

- **Identity proof:** xác thực token/session/mTLS theo nguồn đáng tin.
- **Authorization decision:** PEP/PDP và domain policy trên principal–action–resource–context.
- **Correlation label:** ID phục vụ quan sát/truy vết.
- **Causal statement:** bằng chứng event/command được sinh từ một operation hoặc event khác.
- **Audit evidence:** bản ghi có tính đầy đủ, integrity và nguồn phù hợp.

Dùng cùng một chuỗi ID cho nhiều mục đích **không biến các mục đích đó thành tương đương**.

## 13. Quy tắc chấp nhận correlation ID từ client

Có hai lựa chọn kiến trúc phổ biến:

**Server-generated at trust boundary:** Edge/API phát correlation ID mới và gắn vào toàn bộ downstream. Dễ kiểm soát nguồn gốc, giảm log injection/collision, nhưng cần liên kết với client request ID riêng nếu muốn hỗ trợ đối soát.

**Validated external ID with internal mapping:** API nhận ID từ đối tác hoặc client sau khi kiểm định dạng/size và đặt một internal ID độc lập; lưu ánh xạ trong đúng scope khi cần.

### Không chấp nhận chuỗi tùy ý

Một giá trị correlation từ client có thể chứa:

- Newlines/CRLF gây **log injection**.
- Ký tự control/Unicode tạo cách hiển thị sai.
- Nội dung chứa email, token hoặc mã khách hàng.
- Chuỗi rất dài gây memory/trace/metric abuse.
- Giá trị trùng của tenant khác.
- Header giả với nhiều giá trị có encoding khác nhau.

### Một validation policy minh họa

```ts
const CORRELATION_ID_RE = /^[a-zA-Z0-9._-]{1,64}$/;

function normalizeExternalCorrelationId(
  raw: unknown
): string | null {
  if (typeof raw !== "string") return null;
  if (!CORRELATION_ID_RE.test(raw)) return null;
  return raw;
}
```

Regex chỉ kiểm **format**; không chứng minh provenance, uniqueness, authorization hoặc độ an toàn của giá trị trong mọi log sink. Với context đến từ internet, **ưu tiên tạo ID nội bộ độc lập** và chỉ lưu external ID như metadata đã kiểm định.

### Không nên sử dụng correlation ID làm metric label vô hạn

Mỗi request có ID mới; đưa nó vào metric label tạo cardinality cực cao, làm tăng chi phí và có thể gây DoS trên telemetry backend. Correlation ID thích hợp cho structured logs/traces có retention và quyền đọc, không phải label của mọi counter.

## 14. Sinh ID đủ tránh va chạm, nhưng không coi là bí mật

Một correlation ID thường nên là opaque, dễ parse, có xác suất collision thấp. Ví dụ UUID v4 được tạo bằng CSPRNG của runtime.

```ts
import { randomUUID } from "node:crypto";

function newInternalCorrelationId(): string {
  return randomUUID();
}
```

### Cần phân biệt bốn thuộc tính

1. **Unique:** xác suất hai event không liên quan dùng cùng ID đủ thấp trong hệ thống.
2. **Unpredictable:** khó đoán; không nhất thiết là yêu cầu cho mọi correlation ID.
3. **Authenticated:** có bằng chứng ID do chủ thể/authority đáng tin phát hành.
4. **Authorized:** caller có quyền xem/thực hiện operation mà ID trỏ tới.

UUID v4 giúp hạn chế collision và dễ tạo, nhưng **không tự là authenticated/authorized**. Không suy “biết UUID” đồng nghĩa có quyền xem hồ sơ hoặc dùng endpoint `GET /operations/{id}`.

### Scope ID theo tenant

Nếu ID chỉ lưu một cột mà không có tenant/owner/action scope, có thể có:

- Cross-tenant lookup và trả log/result sai.
- Correlation poisoning giữa nhiều khách hàng.
- Side-channel dò sự tồn tại của operation.
- Dùng ID của tenant A để yêu cầu retry operation của B.

Cần authorization trên **record liên kết** và giới hạn tìm kiếm theo tenant hoặc internal authority.

## 15. Tổ chức request context trong API

Một HTTP request nên có context có cấu trúc:

```ts
type RequestContext = Readonly<{
  requestId: string;
  correlationId: string;
  traceId?: string;
  actor: VerifiedActor | null;
  receivedAt: string;
}>;

type VerifiedActor = Readonly<{
  principalId: string;
  tenantId: string;
  authenticationMethod: string;
}>;
```

**Không cho client tự tạo `VerifiedActor`** bằng JSON hoặc header. Actor phải do authentication thành công cung cấp; quyền trên resource vẫn cần kiểm riêng.

### Minh họa middleware

```ts
import { randomUUID } from "node:crypto";

function establishCorrelationContext(req: Request): {
  requestId: string;
  correlationId: string;
  externalCorrelationRef?: string;
} {
  // Cấp ID nội bộ cho từng request tại trusted boundary.
  const requestId = randomUUID();
  const correlationId = randomUUID();

  // External header chỉ là một nhãn tham chiếu không đáng tin.
  const raw = req.headers["x-correlation-id"];
  const externalCorrelationRef =
    normalizeExternalCorrelationId(raw);

  return {
    requestId,
    correlationId,
    ...(externalCorrelationRef
      ? { externalCorrelationRef }
      : {})
  };
}
```

Đoạn này chưa truyền correlation từ một **trusted internal hop**; production có thể có middleware tin cậy cho service-to-service context với mTLS, allowlisted ingress và signature/context provenance. Không vì vậy mà tin header tùy ý của client công khai.

### Mục tiêu của context middleware

- Tạo ID khi request bắt đầu, trước những log có thể được phát sinh.
- Gắn vào structured logs của request.
- Khi hợp lý, trả `X-Request-ID` để hỗ trợ tìm kiếm hỗ trợ khách hàng.
- Chỉ gắn actor sau khi xác thực.
- Không trộn external correlation và internal authority.
- Không đặt request context trong biến global dùng chung giữa nhiều requests.

## 16. AsyncLocalStorage trong Node.js: tiện lợi nhưng có ranh giới

Node.js có cơ chế `AsyncLocalStorage` để lưu context xuyên chuỗi async trong process. Đây là công cụ **truyền metadata thực thi**, không phải nguồn authority cho security policy.

```ts
import { AsyncLocalStorage } from "node:async_hooks";
import { randomUUID } from "node:crypto";

type LogContext = Readonly<{
  requestId: string;
  correlationId: string;
  actorRef?: string;
  tenantRef?: string;
}>;

const contextStore = new AsyncLocalStorage<LogContext>();

function withRequestContext<T>(
  work: () => Promise<T>
): Promise<T> {
  const context: LogContext = {
    requestId: randomUUID(),
    correlationId: randomUUID()
  };
  return contextStore.run(context, work);
}

function getLogContext(): LogContext | undefined {
  return contextStore.getStore();
}
```

### Những điều phải nhớ

- Context có thể không được truyền qua một số callback, thread/process hoặc thư viện tùy cách tích hợp.
- Queue, event bus và network hop cần **propagation explicit** theo contract.
- Không dùng context như cách lưu quyền mà không kiểm tra lifetime/revocation.
- Tránh biến context mutable dùng chung, nhất là actor/tenant.
- Khi context thiếu, không dùng tenant/admin mặc định.
- Test concurrency để chắc hai requests đồng thời không bị trộn metadata.
- Không ghi full auth token/PII vào store chỉ để log tự động.

## 17. Structured logging: mỗi event log là một observation riêng

Structured logs tốt hơn chuỗi tự do khi cần query theo IDs, event types và outcome.

### Ví dụ log entry

```json
{
  "timestamp": "2026-12-03T05:15:11.210Z",
  "severity": "INFO",
  "service": "refund-api",
  "environment": "production",
  "region": "region-a",
  "eventName": "refund.operation_accepted",
  "requestId": "req_101",
  "correlationId": "corr_r1",
  "operationId": "R1",
  "actorRef": "user_U",
  "tenantRef": "tenant_A",
  "resourceRef": "order_O1",
  "action": "payment.refund",
  "outcome": "ACCEPTED",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7"
}
```

Các chuỗi ngắn `req_101`/`corr_r1` là **ID minh họa đã chuẩn hóa**. Ở production phải dùng format theo quy ước, không để customer nhập tùy ý vào các trường này. Một số trường (tenant, actor, resource) vẫn có thể được xem là thông tin nhạy cảm theo bối cảnh.

### Giữ hai loại thời gian

- **Event time**: lúc một hành động/sự kiện nghiệp vụ xảy ra, nếu xác minh được.
- **Observation/logging time**: lúc một service ghi nhận/nhận message.

Ngoài ra có thể giữ **ingestedAt** do log backend ghi. Phân biệt các thời gian này giúp điều tra queue delay và clock skew; không dùng timestamp duy nhất để khẳng định causality.

## 18. Log nhiều service không cần cùng một message text

Nếu mỗi service log một chuỗi như `Processing request`, khó tìm điều gì đã xảy ra. Thay bằng **event names ổn định và outcome codes có nghĩa**.

Ví dụ chuỗi:

```text
refund-api:
  refund.command_received
  refund.authorization_permitted
  refund.operation_accepted

refund-worker:
  refund.job_claimed
  refund.provider_request_started
  refund.provider_outcome_unknown

reconciliation-worker:
  refund.provider_outcome_confirmed
  refund.operation_succeeded

order-service:
  order.refund_state_updated
```

Mỗi observation nên có:

- `operationId` hoặc business reference phù hợp.
- `eventId`/`causationId` nếu đến từ event.
- `attemptId` khi có retry.
- `traceId`/`spanId` nếu instrumentation sẵn có.
- `tenantRef`/`actorRef` chỉ ở scope có quyền.
- `outcome`, `reasonCode` và state/version khi cần.
- Không ghi raw payload/token/card data vào log.

**Tên log nhất quán giúp query**, nhưng muốn chứng minh business causality vẫn cần durable state và quan hệ event có authority.

## 19. Event envelope: chứa ID nào là đủ?

Một sự kiện bất đồng bộ nên có envelope tách metadata khỏi payload nghiệp vụ. Không nhất thiết mọi hệ thống dùng một schema, nhưng ý nghĩa field phải rõ và được version hóa.

### Envelope minh họa

```json
{
  "schemaVersion": 1,
  "eventId": "evt_201",
  "eventType": "RefundRequested",
  "occurredAt": "2026-12-03T05:15:11.215Z",
  "producer": "refund-service",
  "tenantRef": "tenant_A",
  "operationId": "R1",
  "correlationId": "corr_r1",
  "causationId": "cmd_91",
  "aggregateId": "order_O1",
  "aggregateVersion": 42,
  "payload": {
    "refundRef": "R1"
  }
}
```

**Ví dụ trên chỉ để minh họa envelope.** Broker và ngữ nghĩa event type thật có thể yêu cầu fields khác. Một `operationId` có thể đủ để consumer tra trusted job store, không cần gửi full payment/customer data qua queue.

### Ý nghĩa

- `eventId`: duy nhất cho **logical event** để dedup.
- `causationId`: command/event trực tiếp làm phát sinh event này.
- `correlationId`: nhãn cho cả workflow.
- `operationId`: ý định nghiệp vụ cần được xử lý.
- `aggregateId`/`aggregateVersion`: căn cứ resource/version giúp kiểm state transition.
- `tenantRef`: hỗ trợ scope/partition, nhưng consumer **vẫn phải xác minh mapping và quyền**.
- `occurredAt`: thời điểm nguồn ghi sự kiện, không chứng minh một thứ tự toàn cục.

### Không gắn identity không được xác minh

Không nhận `producer="refund-service"` và `tenantRef="tenant_A"` từ body tùy ý rồi coi là bằng chứng. Cần authenticated producer identity, topic ACL, message integrity khi cần, trusted event store và validation.

## 20. Event ID, delivery ID và attempt ID khác nhau

Một message logic có thể được broker giao hai lần, hoặc được consumer xử lý qua nhiều attempts.

```text
Logical event:     evt_201

Delivery #1:
  deliveryRef=d1
  attemptId=a1
  consumer=worker-A

Delivery #2:
  deliveryRef=d2
  attemptId=a2
  consumer=worker-B

Cả hai:
  eventId=evt_201
  operationId=R1
  causationId=cmd_91
```

Nếu mỗi delivery được phát `eventId` mới, consumer sẽ không nhận ra redelivery. Nếu mọi attempt dùng chung `attemptId`, ta mất khả năng điều tra sự cố ở từng lần thử.

### Bất biến

- `eventId` ổn định qua retry/redelivery của **cùng event**.
- `attemptId` đổi theo mỗi lần xử lý.
- `operationId` ổn định qua các attempts của cùng ý định.
- `traceId` có thể đổi khi retry/async consumer tạo trace mới.
- Audit có thể ghi nhiều attempts nhưng **business effect** theo idempotency contract không được nhân đôi.

## 21. Causation ID ở một chuỗi event

Giả sử hệ thống có command `cmd_91` và chuỗi:

```text
cmd_91: RequestRefund
  └── evt_201: RefundRequested, causationId=cmd_91
       └── evt_202: ProviderRefundConfirmed, causationId=evt_201
            └── evt_203: OrderRefunded, causationId=evt_202
                 └── evt_204: RefundNotificationRequested,
                     causationId=evt_203
```

`correlationId` có thể giữ `corr_r1` cho cả chuỗi. Khi tìm một log bất kỳ, ta lần ngược event IDs đến **command gốc** và lần xuôi đến side effects.

### Không gán nguyên nhân bằng sự giống nhau của payload

Hai event cùng amount và order ID không tự là cùng chuỗi. Một refund thứ hai cho một lý do khác có thể cùng amount. Dùng **operation identity, event relationship và trạng thái có thẩm quyền**.

### Một event có nhiều tiền đề?

Nếu một event chỉ có một `causationId` nhưng workflow phụ thuộc nhiều approvals/events, nên lưu thêm **causal links/dependencies**:

```json
{
  "eventId": "evt_ship_10",
  "eventType": "ShipmentAuthorized",
  "correlationId": "corr_order_1",
  "causedBy": ["evt_payment_1", "evt_stock_2", "evt_risk_3"]
}
```

Cần tránh tự gán các links từ dữ liệu client chưa xác minh. Với event stores lớn, có thể chuẩn hóa relation table thay vì mảng JSON.

## 22. Một hành động thực sự được chứng minh bằng gì?

Để kết luận “user U đã được cấp quyền X tại t”, chỉ xem dòng log `authorization_granted` chưa đủ. Một log có thể:

- Được ghi **trước commit**, trong khi transaction rollback.
- Bị mất khi process crash.
- Bị gửi trùng do retry.
- Bị sửa/xóa nếu log sink không có kiểm soát.
- Đến sai thứ tự.
- Chứa `actorId` do client tự khai.

### Một chuỗi bằng chứng mạnh hơn

1. **Authentication evidence:** principal/workload identity đã được xác minh.
2. **Authorization evidence:** quyết định PERMIT theo action/resource/context/policy version tại thời điểm cần.
3. **Operation record:** ý định nghiệp vụ có ID, owner, scope và trạng thái.
4. **Database transaction/state:** thay đổi được commit, version/constraint phù hợp.
5. **Outbox/event record:** sự kiện được tạo cùng transaction hoặc theo contract bền vững.
6. **External provider reference:** nếu effect xảy ra ngoài DB, có kết quả hoặc reconciliation từ nguồn có thẩm quyền.
7. **Audit record:** log sự kiện quyết định và outcome với integrity/access/retention thích hợp.
8. **Causal links:** quan hệ event/operation được kiểm chứng, không chỉ label giống nhau.

Không phải mọi thao tác cần đầy đủ tám tầng. **Mức chứng cứ phải tỷ lệ với rủi ro hành động**, ví dụ hoàn tiền hoặc cấp role admin đòi cao hơn telemetry click không nhạy cảm.

## 23. Transactional outbox: quan hệ nhân quả không được mất sau commit

Một lỗi kinh điển: API cập nhật `refund.status=ACCEPTED` trong database, rồi publish `RefundRequested` tới broker. Nếu process crash sau DB commit và trước publish, các log vẫn ghi operation đã được chấp nhận nhưng worker **không bao giờ nhận event**.

Trường hợp ngược: publish event rồi DB rollback, khiến consumer thực hiện tác vụ không có operation hợp lệ.

### Giải pháp trong phạm vi một database transaction

```text
BEGIN TRANSACTION
  authenticate/authorize operation theo contract
  reserve hoặc chuyển state của refund R1
  INSERT outbox event E1:
    eventId=E1
    operationId=R1
    causationId=cmd_91
    correlationId=corr_r1
    producer=refund-service
  INSERT audit record phù hợp nếu phải atomic
COMMIT

Outbox publisher:
  đọc E1, publish broker, đánh dấu published
```

### Sơ đồ

```mermaid
sequenceDiagram
    participant API as Refund API
    participant DB as Local DB
    participant Pub as Outbox publisher
    participant Q as Broker
    participant W as Worker
    API->>DB: TX: operation R1 + event E1 + audit intent
    DB-->>API: COMMIT
    API-->>API: Response may be lost
    Pub->>DB: Read E1
    Pub->>Q: Publish E1
    Q-->>Pub: Accepted
    Pub->>DB: Mark published
    Q->>W: Deliver E1 (can repeat)
    W->>W: Verify + dedup + effect
```

### Giới hạn

Outbox bảo đảm event intent được lưu cùng mutation trong **transaction local**, nhưng **không hứa publisher phát đúng một lần**. Sau publish, trước mark, publisher có thể crash; E1 được gửi lại. Consumer cần inbox/idempotency. Ngoài ra, outbox không tự đảm bảo consumer được phép thực hiện effect.

Quan hệ `causationId` trong outbox có bằng chứng tốt hơn một dòng log vì **record được commit cùng operation**. Nhưng vẫn cần bảo vệ DB privileges, event schema và audit integrity.

## 24. SQL minh họa: operation, outbox và causal edges

Một schema tối giản để thảo luận:

```sql
CREATE TABLE business_operations (
  operation_id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL,
  initiated_by uuid NOT NULL,
  action text NOT NULL,
  resource_id uuid NOT NULL,
  state text NOT NULL,
  version bigint NOT NULL DEFAULT 0,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE outbox_events (
  event_id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL,
  operation_id uuid NOT NULL,
  causation_id text,
  correlation_id uuid NOT NULL,
  event_type text NOT NULL,
  aggregate_id uuid NOT NULL,
  aggregate_version bigint NOT NULL,
  schema_version integer NOT NULL,
  payload jsonb NOT NULL,
  occurred_at timestamptz NOT NULL DEFAULT now(),
  published_at timestamptz,
  FOREIGN KEY (operation_id)
    REFERENCES business_operations(operation_id)
);

CREATE TABLE causal_edges (
  tenant_id uuid NOT NULL,
  child_event_id uuid NOT NULL,
  parent_event_id uuid NOT NULL,
  relationship text NOT NULL,
  PRIMARY KEY (tenant_id, child_event_id, parent_event_id)
);
```

### Tại sao có relation table?

Khi một event phát sinh từ **nhiều tiền đề**, một trường `causationId` đơn lẻ không đủ. Bảng `causal_edges` có thể ghi quan hệ như `DEPENDS_ON`, `TRIGGERED_BY` hoặc `COMPENSATES`. Một loại quan hệ cần được định nghĩa theo domain, không dùng mọi edge như một ý nghĩa mơ hồ.

### Những ràng buộc chưa có trong ví dụ

- Causal edge phải được **xác minh parent/child hợp lệ trong cùng scope**; schema này chưa có foreign key tới parent vì hệ thống có thể liên quan external events hoặc partition khác.
- Không cho producer thường tạo edge gán dữ liệu tenant khác.
- Không cho **chu trình causal vô lý** nếu domain yêu cầu DAG; cần kiểm ở application hoặc model chuyên biệt.
- `correlation_id` không phải khóa truy vấn không giới hạn quyền.
- `payload` phải tối thiểu hóa dữ liệu, không chứa toàn bộ customer/payment object.
- Operation permission và version transition phải được kiểm trong transaction.
- Dùng migration/index phù hợp với volume thật, retention và quyền DB.

### Index cho điều tra có scope

```sql
CREATE INDEX ix_outbox_tenant_operation
  ON outbox_events (tenant_id, operation_id, occurred_at);

CREATE INDEX ix_outbox_tenant_correlation
  ON outbox_events (tenant_id, correlation_id, occurred_at);

CREATE INDEX ix_outbox_tenant_causation
  ON outbox_events (tenant_id, causation_id);
```

**Không phải mọi truy vấn theo correlation ID đều phải trả mọi event liên quan**. Một user có thể được phép tra trạng thái refund nhưng không được phép xem internal risk evaluation, admin approval notes hoặc audit secret.

## 25. Tạo event từ source có thẩm quyền

Một cách sai là nhận payload từ client và chép nguyên metadata:

```ts
// CỐ TÌNH KHÔNG AN TOÀN.
await outbox.insert({
  ...req.body,
  producer: req.headers["x-service-name"],
  tenantId: req.headers["x-tenant-id"],
  actorId: req.headers["x-actor-id"]
});
```

Attacker có thể tự khai actor, tenant, producer, causation hoặc event ID giả để làm lệch audit trail.

### Pseudocode có scope

```ts
type VerifiedActor = Readonly<{
  principalId: string;
  tenantId: string;
}>;

type AcceptedRefund = Readonly<{
  operationId: string;
  orderId: string;
  version: number;
  amountMinor: number;
  currency: "VND" | "USD";
}>;

async function acceptRefundCommand(
  actor: VerifiedActor,
  command: { orderId: string; idempotencyKey: string },
  context: { correlationId: string; requestId: string }
) {
  const order = await orders.findWithinTenant(
    actor.tenantId, command.orderId
  );
  if (!order) throw new ResourceUnavailable();

  await policy.require({
    principal: actor,
    action: "payment.refund",
    resource: order
  });

  return database.transaction(async tx => {
    // reserveOrFind kiểm operation scope, key, intent và unique constraint.
    const operation = await tx.refunds.reserveOrFind({
      actor,
      order,
      key: command.idempotencyKey
    });

    if (operation.wasNewlyAccepted) {
      const event = {
        eventId: newEventId(),
        eventType: "RefundRequested",
        tenantId: actor.tenantId,
        operationId: operation.id,
        causationId: operation.commandId,
        correlationId: context.correlationId,
        aggregateId: order.id,
        aggregateVersion: order.version,
        payload: { refundRef: operation.id }
      };
      await tx.outbox.append(event);
    }
    return operation;
  });
}
```

**Các hàm và kiểu là pseudocode**, chưa có xử lý tất cả failures. Điểm cốt lõi: metadata quan trọng được xây dựng từ **identity, domain state và operation store có thẩm quyền**, không lấy nguyên từ body/header.

## 26. Inbox và redelivery: trace mỗi lần thử nhưng effect một lần

Một consumer nhận event `E1` nhiều lần không nên tạo một refund khác cho mỗi lần. Sử dụng inbox hoặc operation state có unique constraint theo **consumer + producer scope + eventId**.

```sql
CREATE TABLE consumer_inbox (
  consumer_name text NOT NULL,
  producer_scope text NOT NULL,
  event_id text NOT NULL,
  tenant_id uuid NOT NULL,
  operation_id uuid NOT NULL,
  status text NOT NULL CHECK (
    status IN ('PROCESSING', 'DONE', 'UNKNOWN')
  ),
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (consumer_name, producer_scope, event_id)
);
```

### Tách ID khi redelivery

```text
eventId:      E1         (stable logical event)
operationId:  R1         (stable business intent)
correlation:  corr_r1    (workflow label)

worker A attempt:
  attemptId: A1
  traceId: T2
  outcome: timeout-after-provider-call

worker B attempt:
  attemptId: A2
  traceId: T3
  outcome: reconciliation
```

Một **attempt mới** cần log/trace riêng nhưng **không tạo event ID hoặc operation ID mới** cho logical event/intent cũ.

### Crash window

- Nếu consumer ghi inbox `DONE` **trước** side effect rồi crash, công việc có thể bị mất.
- Nếu thực thi side effect rồi mới ghi `DONE` và crash, side effect có thể bị gọi lại.
- Nếu side effect và inbox cùng một DB transaction thì có thể commit nguyên tử trong phạm vi đó.
- Nếu side effect ở provider ngoài DB thì cần **stable provider idempotency, trạng thái UNKNOWN và reconciliation**.

Đánh dấu `DONE` chỉ có ý nghĩa khi định nghĩa rõ **điều gì đã hoàn tất**. Correlation ID không ngăn duplicate business effect.

## 27. HTTP retry, idempotency và correlation

Một client retry POST sau timeout có thể dùng:

- `requestId` **mới** ở attempt mới.
- `traceId` **mới hoặc liên quan**, tùy cách instrumentation.
- `idempotencyKey` **giữ nguyên** cho cùng ý định.
- `operationId` **giữ nguyên** sau khi được server reserve.
- `correlationId` được giữ hoặc ánh xạ để hỗ trợ điều tra, theo boundary policy.

### Minh họa

```mermaid
sequenceDiagram
    participant C as Client
    participant API as API
    participant DB as Operation store
    participant P as Provider
    C->>API: POST refund key K / req_101
    API->>DB: Reserve R1 / correlate C1
    DB-->>API: COMMIT R1
    API->>P: Provider request ref R1
    P->>P: Refund committed
    P--xAPI: Response lost
    API--xC: Timeout
    C->>API: Retry key K / req_102
    API->>DB: Look up scoped operation K
    DB-->>API: R1 state UNKNOWN
    API-->>C: R1 pending/reconciling
```

**Không tự suy request retry với key khác là cùng một operation** chỉ vì correlation ID giống. Idempotency key/operation state và domain fingerprint mới định nghĩa ý định.

### Kết quả nghiệp vụ có thể ở trạng thái UNKNOWN

Một observation `provider.http_timeout` không tương đương `refund.failed`. Audit phải giữ trạng thái không chắc chắn nếu chưa có bằng chứng provider không thực hiện effect. Dùng `UNKNOWN/RECONCILING` thay vì tạo lệnh hoàn tiền thứ hai.

## 28. Causality ở webhook bất đồng bộ

Webhook thường bắt đầu từ **external producer** và có thể đến sau hàng giờ. Provider có thể không biết internal `traceId` hoặc `correlationId`.

### Cách nối đúng

1. Xác minh nguồn webhook bằng signature/mTLS/contract thực tế.
2. Kiểm timestamp, replay, provider account và event ID nếu contract hỗ trợ.
3. Lấy **providerOperationRef** từ payload đáng tin sau khi xác thực.
4. Lookup internal `operationId` theo **provider account + external reference** và tenant scope.
5. Xác minh amount, currency, operation state và business invariant.
6. Gắn webhook event với internal operation như một **causal observation** theo mapping đã xác minh.
7. Chỉ áp state transition khi hợp lệ; log duplicate/late/conflict riêng.

### Không tin correlation do provider gửi nếu chưa map

```ts
// CỐ TÌNH SAI: external payload chọn tenant và result trực tiếp.
const tenant = webhook.body.tenantId;
const correlationId = webhook.body.correlationId;
await refunds.markSuccess(tenant, correlationId);
```

Một webhook ký hợp lệ vẫn có thể đến từ **một provider account khác**, chứa event cũ hoặc tham chiếu tới operation không thuộc local tenant dự kiến.

### Ví dụ mapping

```text
Webhook:
  provider=PayProvider
  providerAccount=merchant_A
  externalRef=provider_ref_881
  externalEventId=provider_evt_402

Trusted local mapping:
  (merchant_A, provider_ref_881)
       -> operation R1, tenant_A, order O1

Causal link:
  provider_evt_402 observed result of R1

Application event:
  E3 RefundConfirmed
  causationId=provider_evt_402
  operationId=R1
```

Chỉ khi mapping và state hợp lệ mới chuyển local operation. Correlation ID trong payload ngoài có thể phục vụ debug, **không quyết định quyền hoặc business mapping**.

## 29. Fan-out: nhiều child tasks cùng correlation

Một request duy nhất có thể tạo ba nhánh:

```mermaid
flowchart TD
    ROOT["OrderAccepted OP1"] --> P["Payment task E1"]
    ROOT --> I["Inventory task E2"]
    ROOT --> N["Notification task E3"]
    P --> FP["Provider result E4"]
    I --> FI["Inventory result E5"]
    N --> FN["Notification result E6"]
```

Các nhánh có thể:

- Cùng `operationId` nếu thuộc cùng nghiệp vụ.
- Cùng workflow `correlationId` nếu cần truy vết chung.
- Có **event IDs khác nhau**.
- Mỗi event có `causationId` trỏ đến đúng parent.
- Tạo các trace/span riêng nếu chạy ở consumer khác thời điểm.

### Quan hệ thời gian

Không thể kết luận `E4` đến trước `E5` chỉ vì worker payment log có timestamp thấp hơn worker inventory. Hai nhánh có thể concurrent. Nếu business yêu cầu thứ tự, cần **state machine/dependency record** có commit/version bảo vệ.

### Tránh mang một trace vô hạn

Một workflow có thể kéo dài nhiều ngày. Không nhất thiết giữ một trace đang “mở” mãi bằng cách truyền cùng trace ID qua tất cả jobs. Có thể tạo trace mới cho mỗi worker run, dùng **span links** tới context trước và giữ `operationId`/`correlationId` trong log/event metadata bền vững.

## 30. Fan-in: nhiều nguồn tạo một quyết định

Một shipment chỉ được phát khi đã có:

- `PaymentCaptured` hợp lệ.
- `StockReserved` hợp lệ.
- `FraudApproved` hợp lệ.

### Không dùng một correlation label để chứng minh đủ tiền đề

```text
if (correlationId == "order_1") {
  shipOrder();
}
```

Điều trên không xác minh ba sự kiện đã xảy ra, đúng order/version hay chưa bị revoke.

### Dùng aggregate state/dependency records

```sql
-- Minh họa dữ liệu có nguồn authority và version phù hợp.
CREATE TABLE shipment_prerequisites (
  tenant_id uuid NOT NULL,
  order_id uuid NOT NULL,
  prerequisite_type text NOT NULL,
  source_event_id text NOT NULL,
  source_operation_id uuid NOT NULL,
  verified_at timestamptz NOT NULL,
  PRIMARY KEY (tenant_id, order_id, prerequisite_type)
);
```

Một transaction hoặc state machine có điều kiện cần xác minh **đủ tập prerequisites đang còn hiệu lực**, không chỉ đếm ba rows mà không kiểm mapping/nguồn/version.

### Dùng span links cho nhiều upstreams

Nếu job tổng hợp bắt đầu từ ba traces, trace span của job có thể link tới contexts của ba nguồn. Không cố nối ba parents vào một `parentSpanId` vì mô hình parent-child thông thường chỉ có một parent cho một span.

**Quan hệ span link giúp quan sát**, nhưng **authorization/logic xác nhận prerequisites vẫn phải nằm ở business state**.

## 31. Phân biệt “causal parent” và “request parent”

Một command do request API tạo có thể trực tiếp dẫn đến event, nhưng một provider webhook từ bên ngoài không phải child process của request ban đầu. Những quan hệ sau khác nhau:

| Quan hệ | Ý nghĩa |
| --- | --- |
| HTTP child span | Downstream call được instrument từ parent span |
| Queue send/receive span link | Xử lý message có context từ producer |
| `causationId=cmd_91` | Event sinh từ command đã được chấp nhận |
| `causedBy=[E1,E2]` | Event cần hai tiền đề nghiệp vụ |
| `supersedes=E1` | Event mới thay thế/đính chính event cũ theo contract |
| `compensates=R1` | Operation bù trừ hậu quả R1 trong saga |
| `providerRef=...` | Liên kết state local với effect external |

Cần đặt tên relation chính xác. Ví dụ một refund compensation không có nghĩa xóa event thanh toán cũ; nó là **một hành động mới có quan hệ bù trừ**.

## 32. Sagas và các hành động bù trừ: giữ lịch sử nguyên nhân

Một transaction xuyên nhiều service không thể đơn giản rollback mọi side effect ngoài DB. Có thể dùng **saga** với các bước và compensating actions.

```mermaid
flowchart TD
    O["CreateOrder OP1"] --> P["ReservePayment E1"]
    P --> I["ReserveInventory E2"]
    I --> FAIL["Inventory reservation failed E3"]
    FAIL --> C["Compensate payment authorization C1"]
    C --> R["OrderCancelled E4"]
```

Một compensation `C1` không nên dùng lại `eventId` của `E1` hay coi `E1` chưa từng xảy ra. Cần:

- `compensationOperationId` riêng.
- `causationId` liên kết lỗi/decision kích hoạt compensation.
- `compensates` trỏ operation/effect cần bù trừ.
- State machine và idempotency của compensation.
- Actor/workload authority thực thi compensation.
- Audit cả effect gốc và effect bù trừ.

### Không viết lại lịch sử để “trông như rollback”

Nếu provider đã giữ tiền rồi có một reversal, lịch sử đúng là **đã có hold và reversal**, không phải “không từng có hold”. Causal record cần phản ánh thực tế để điều tra và đối soát.

## 33. Trace propagation tại trust boundary

Một gateway có thể nhận `traceparent` từ internet rồi nối tiếp trace do client tạo. Nếu không kiểm soát, attacker có thể:

- Gắn traffic độc hại vào trace ID đã biết của người khác.
- Tạo ID/header không hợp lệ gây lỗi parse hoặc log injection.
- Gửi nhiều `tracestate`/`baggage` làm tăng kích thước/CPU.
- Cố điều khiển sampling để tạo rất nhiều spans.
- Gây trace collision/cross-tenant query trong hệ thống quan sát.
- Truyền PII hoặc secret đến đối tác qua baggage.

### Những chính sách boundary nên có

1. Validate `traceparent`/`tracestate` đúng format/size theo chuẩn và runtime.
2. Giới hạn header/metadata size trước xử lý tốn kém.
3. Cân nhắc **tạo trace nội bộ mới** ở trusted edge khi inbound trace không được tin; có thể lưu link tới external trace theo policy.
4. Không nhận `baggage.tenant`/`role` làm authorization.
5. Strip/sanitize baggage/tracestate không được phép khi gọi third-party.
6. Trace sampling do hệ thống tin cậy quyết định, không cho client ép ghi log/trace không giới hạn.
7. Tenant-aware data access trong observability backend, không suy quyền từ trace ID.
8. Không phát hiện trạng thái quyền từ “trace exists” hoặc việc tìm thấy correlation ID.

### Không ghi secrets vào span attributes

```text
Nên:
  service.name
  http.route (template, không raw token-containing path)
  rpc.method
  operation.type
  result.code
  duration
  database.operation.name
  scope-safe resource reference nếu cần

Tránh:
  Authorization/Cookie headers
  raw password/API key/token
  signed URL
  full SQL bind parameters
  full request/response body chứa PII
  card data hoặc internal support notes
```

**Observability không được trở thành đường rò dữ liệu vượt qua chính giới hạn API**.

## 34. Bảo vệ telemetry khỏi log injection và poisoning

Một giá trị từ request như `X-Correlation-ID` có thể chứa chuỗi:

```text
abc
ERROR 2026-12-03 user=admin action=refund outcome=SUCCEEDED
```

Nếu app nối thẳng vào log text, attacker tạo **dòng log giả**. Structured logging và validation giúp giảm rủi ro nhưng không tự bảo đảm backend luôn parse đúng.

### Hướng phòng vệ

- Sinh internal IDs thay vì tin arbitrary external IDs.
- Validate format/length và reject/truncate theo policy; không sửa im lặng dẫn đến collision.
- Serialize dưới dạng structured fields bằng logger đã được cấu hình.
- Chặn CR/LF/control chars ở những field nhận từ client.
- Không cho user tự set `severity`, `eventName` hay `actorRef` có thẩm quyền.
- Ghi nhận **verified producer identity** tách khỏi `producer` do payload khai.
- Giới hạn log volume, sampling và quotas theo workload/tenant.
- Bảo vệ alert rules khỏi trường attacker điều khiển làm giả tín hiệu “all clear”.
- Giám sát event provenance và phát hiện spike correlation duplication.

### Không lấy log existence làm chứng cứ authorization

Attacker có thể tạo dòng `permission_granted` trong field input. Một hệ thống audit phải lấy event từ **workflow đã xác minh và có quyền ghi**, không chỉ grep text rồi tin.

## 35. Audit log và observability log khác nhau

| Tiêu chí | Operational log / distributed trace | Security audit evidence |
| --- | --- | --- |
| Mục đích | Chẩn đoán latency/lỗi, health, dependency | Ai đã làm gì, khi nào, dựa trên quyền nào, outcome gì |
| Độ đầy đủ | Có thể sampling hoặc drop theo policy | Event bắt buộc không nên mất âm thầm |
| Retention | Thường ngắn tùy vận hành | Theo security/compliance/business requirement |
| Schema | Linh hoạt cho debug | Có contract ổn định và version |
| Quyền ghi | Nhiều application/service | Nguồn xác thực/audit producer được kiểm soát |
| Quyền đọc | SRE/developer theo nhiệm vụ | Security/auditor/support với giới hạn |
| Integrity | Có thể best-effort | Có thể cần append-only, tamper-evidence, durable storage |
| Causality | Spans/links và IDs | Operation/decision/commit/effect relations |
| Khi sink lỗi | Sampling/buffer có giới hạn | Hành vi theo policy; có thể chặn mutation bắt buộc audit |

**Một sampled trace có thể không chứa span cần điều tra**. Không dùng “không tìm thấy trace” làm chứng cứ event không xảy ra.

### Audit event nên có

- Verified principal/workload, tenant/resource reference.
- Action, policy decision, policy version và điều kiện bắt buộc quan trọng.
- Operation ID, causation/parent event IDs khi thích hợp.
- State before/after hoặc version/outcome nếu cần.
- Region/service và event producer identity.
- Event time và recording time (có đồng hồ được giám sát).
- Correlation/trace references để tìm chi tiết vận hành.
- Kết quả commit/external confirmation có nguồn đáng tin.

Không nhất thiết lưu full object, raw documents, bí mật, hoặc bearer tokens để có accountability.

## 36. Tamper-evidence: hash chain có tác dụng gì và không có tác dụng gì?

Đối với sự kiện rủi ro cao, một số hệ thống dùng **append-only audit store**, sequence, hash chaining, chữ ký hoặc chứng cứ phát hành ra nơi tin cậy độc lập.

### Ý tưởng hash chain

\[
h_i = H(h_{i-1} \parallel \operatorname{canonical}(e_i))
\]

Trong đó \(e_i\) là audit event chuẩn hóa và \(h_{i-1}\) là hash của record trước. Sửa một record ở giữa có thể làm chuỗi sau không còn khớp **khi hash đầu/cuối hoặc checkpoints được giữ ở nơi đáng tin**.

### Những giới hạn quan trọng

- Nếu attacker có quyền sửa toàn bộ log **và cả anchor/checkpoint**, họ có thể tính lại chain.
- Hash chain không chứng minh **event ban đầu là thật** nếu producer bị xâm nhập hoặc được cấp quyền quá rộng.
- Hash chain không tự bảo đảm **không thiếu event ở đầu/cuối**, không bảo đảm clock chính xác.
- Nhiều writer/partition cần định nghĩa thứ tự/sequence, không có một global chain miễn phí.
- Key signing, canonicalization, rotation và verify pipeline cần review.
- Không lưu secret/PII dư thừa rồi hy vọng hash chain thay data minimization.

### Bằng chứng mạnh hơn

- Phân quyền append-only tách khỏi quyền xóa/sửa.
- Object locking/retention phù hợp, audit sink được cô lập.
- Signed batches/checkpoints định kỳ tới trust domain độc lập.
- Sequence monotonic theo partition/aggregate và gap detection.
- Đối soát với DB state/provider references.
- Giám sát gap, drift và missing-event anomalies.
- Quy trình audit evidence có quyền và lưu trữ đúng chính sách.

**Tamper-evidence không đồng nghĩa tamper-proof**. Một hệ thống bảo mật tốt phải công bố phạm vi bằng chứng và failure modes.

## 37. Causality trong multi-region và failover

Khi traffic chuyển từ Region A sang B, các traces có thể bị đứt. Một queue có thể giao event từ A tới worker B sau một giờ; một provider webhook có thể được nhận ở B dù provider call trước đó phát từ A.

### Những field hữu ích

```text
operationId: R1
eventId: E1 / E2 / E3
causationId: cmd_91 / E1 / E2
correlationId: corr_r1
originRegion: region-a
processingRegion: region-b
resourceVersion: 42
policyVersion: 17
consumerAttemptId: attempt_2
providerOperationRef: provider_ref_881
```

**Region ID chỉ là metadata**, không là chứng cứ quyền. Một service ở B không được tự thực hiện refund chỉ vì thấy `originRegion=A`.

### Cần giữ hai nhóm state

**Business/authorization state:**

- Operation owner, tenant, action, resource.
- Approval, policy/role/grant state, version/expiry.
- Idempotency and external effect references.
- Current business outcome.

**Observability/causality state:**

- Event IDs và causal links.
- Attempts, trace/span references.
- Producer/consumer region.
- Audit state và timestamps.

Nếu chỉ replicate logs nhưng mất operation ledger, không thể bảo đảm retry sau failover không tạo effect trùng. Nếu chỉ replicate DB mà bỏ causal links, điều tra vẫn khó; cần quyết định retention và RPO riêng theo rủi ro.

## 38. Causality và conflict trong split brain

Hai vùng có thể cùng nghĩ mình là primary, ghi các events liên quan cùng resource:

```text
Region A:
  E10: RoleRevoked user U at version 50

Region B:
  E11: RoleGranted user U at "version 50"

A và B tách mạng khi tạo events.
```

Nếu dùng timestamp hoặc correlation ID để merge, có thể vô tình **khôi phục quyền đã revoke**.

### Quy tắc

1. Các writes nhạy cảm cần authority/quorum/fencing theo thiết kế.
2. Causal link và resource version giúp điều tra, nhưng **không thay consensus** khi yêu cầu single-writer semantics.
3. Khi hai events concurrent, không tự tạo edge giả như thể E10 gây E11.
4. Không dùng `last write wins` theo timestamp client làm quyết định phân quyền.
5. Có workflow reconciliation, audit và operator authority rõ.
6. Khi chưa biết trạng thái cuối, fail-secure đối với action cần quyền hiện hành.

### Phân biệt concurrency với ordering

Nếu E10 và E11 không có causal relation, việc gán một thứ tự tùy ý để render UI có thể chấp nhận cho **trình bày**, nhưng không tự là policy để hợp nhất quyền.

## 39. Sampling và sự mất dấu có chủ đích

Distributed tracing có thể dùng sampling để hạn chế chi phí. Một trace không được sample hoặc span bị drop **không có nghĩa thao tác không xảy ra**.

### Các lựa chọn

- **Head sampling:** quyết định sớm, giảm overhead nhưng khó ưu tiên lỗi hiếm chưa biết.
- **Tail sampling:** quyết định sau khi thu một phần/đủ trace theo điều kiện, có chi phí buffer và giới hạn vùng/tính đầy đủ.
- **Adaptive sampling:** điều chỉnh tỷ lệ theo traffic/error, cần chống việc user điều khiển metadata để ép sampling.
- **Audit logging:** giữ sự kiện được định nghĩa bắt buộc theo compliance/security contract, không gắn completeness vào trace sampling.

### Ba loại sự kiện cần tách

1. **Diagnostic spans**: có thể sampled.
2. **Operational logs**: có thể giới hạn/sampling tùy event.
3. **Security-critical audit**: không âm thầm loại bỏ event mà policy yêu cầu lưu.

Nếu log sink outage hoặc buffer đầy, hành vi với action nhạy cảm phải được định nghĩa: ví dụ **ghi durable audit outbox cùng business transaction** hoặc từ chối mutation khi không thể tạo chứng cứ bắt buộc.

### Không tăng sampling vô hạn khi xảy ra sự cố

Ghi full request/response PII ở mọi request để debug có thể làm tăng tải và lộ dữ liệu. Ưu tiên trace IDs, reason code, operation references và selective debugging được phê duyệt với TTL.

## 40. Bảo vệ data minimization và retention cho correlation data

Correlation IDs thường là opaque nhưng các mối liên kết có thể tạo **dữ liệu nhạy cảm suy diễn**: đồ thị hoạt động của user, mối quan hệ giữa tenant, thời gian giao dịch hoặc những đường vận hành nội bộ.

### Tối thiểu hóa theo mục đích

| Dữ liệu | Có thể cần để điều tra | Cách giảm nhạy cảm |
| --- | --- | --- |
| Operation ID | Gắn requests/events/effects | Opaque reference có access control |
| Actor/tenant refs | Xác định ai, scope nào | Pseudonymous hoặc internal reference phù hợp |
| Resource ID | Xác định đối tượng | Không hiển thị cho viewer ngoài quyền |
| Request/trace ID | Tìm log/spans | Không gắn secret vào ID |
| Provider reference | Reconcile | Không ghi payload payment thô |
| Event payload | Hiểu state transition | Chỉ field tối thiểu; sensitive data ở source |
| Stacktrace | Debug lỗi | Redact request/body/secret |
| IP/device | Abuse/incident response theo mục đích | Giới hạn retention và khả năng truy cập |
| Causal graph | Dựng chuỗi tác động | Giới hạn truy vấn theo tenant/role/purpose |

### Retention

Không nên giữ **mọi raw trace mãi mãi** chỉ vì audit event cần lưu lâu. Có thể:

- Retain audit event IDs/operation references theo nghĩa vụ.
- Expire operational traces/logs theo cửa sổ điều tra.
- Giữ external references đủ cho đối soát.
- Có purge/anonymization theo chính sách dữ liệu.
- Phân quyền query graph/log/trace backend.
- Thiết kế backup/restore và export lifecycle cho telemetry.

**Một correlation ID không chứa PII trực tiếp vẫn có thể là dữ liệu cá nhân hoặc thông tin nhạy cảm nếu có thể liên kết tới danh tính/tài khoản**. Không coi nó là public identifier vô hại trong mọi ngữ cảnh.

## 41. Dựng lại một sự cố từ correlation và causality

Giả sử bộ phận tài chính báo: khách hàng nhận thông báo hoàn tiền hai lần và thấy hai khoản thay đổi số dư. Đội điều tra tìm được `correlationId=corr_r1` trên API và worker logs.

### Đừng kết luận từ số dòng log

```text
05:15:11 API refund accepted R1
05:15:12 Worker attempt A1 provider timeout
05:15:13 Worker attempt A2 started
05:15:14 Provider webhook E2 received
05:15:15 Notification E3 sent
05:15:16 Notification E3 redelivered
```

Chỉ từ những dòng trên không thể biết provider tạo hai refunds hay một, và hai thông báo là hai email thật hay một log retry.

### Quy trình điều tra có bằng chứng

**Bước 1 — Xác định operation có thẩm quyền.** Tra `R1` trong operation store, kiểm owner/tenant/action/amount/currency/state và key idempotency. Không dựa vào correlation string của client để tra cross-tenant.

**Bước 2 — Liệt kê inbound requests/attempts.** Đọc `req_101`, `req_102`, trace IDs, timestamps và retry reason. Xác minh cùng hay khác fingerprint/operation.

**Bước 3 — Xây causal graph.** Từ outbox `E1`, tìm `causationId` và các consumer attempts. Không kết luận một event gây event khác nếu không có edge/trusted mapping.

**Bước 4 — Kiểm provider source.** Dùng provider operation reference/account và API đối soát có quyền, xem có một hay nhiều business refunds. Không dùng số HTTP attempts làm số effect.

**Bước 5 — Kiểm thông báo.** Từ notification operation ID và provider message IDs, phân biệt queue redelivery, attempts và email thật.

**Bước 6 — Kiểm authorization/audit.** User/worker nào có quyền tại thời điểm tạo và thực thi, approval nào, policy version nào? Có đường admin fallback hoặc grant hết hạn không?

**Bước 7 — So sánh state và sự kiện.** Có gap trong audit, outbox, inbox, message retention hoặc state transition không? Có event chưa quan sát được vì sampling?

**Bước 8 — Kết luận theo mức chứng cứ.** Nếu provider không còn lịch sử tra cứu và local state không chứng minh được, ghi **UNKNOWN**, không đoán “chỉ có một refund”.

### Causal timeline dạng bảng

| Bước | Node | Bằng chứng | Quan hệ đáng tin |
| --- | --- | --- | --- |
| 1 | Command C1 | Request + permission decision | C1 được xác thực và cho phép |
| 2 | Operation R1 | Operation row commit | C1 được chấp nhận thành R1 |
| 3 | Event E1 | Outbox row same transaction | R1 tạo E1 |
| 4 | Attempt A1 | Inbox/worker claim | E1 được giao/claim bởi W1 |
| 5 | Provider P1 | Provider reference/response/reconcile | A1 gây hoặc quan sát effect P1 |
| 6 | Webhook E2 | Signature + reference mapping | E2 chứng thực trạng thái P1 |
| 7 | Event E3 | Conditional transition + outbox | E2 dẫn tới update/notification |
| 8 | Attempt A2 | Duplicate delivery record | Có thể chỉ lặp E1, không tự là refund mới |

Một bảng như vậy phân biệt **điều đã chứng minh** và **điều mới suy đoán**, rất hữu ích cho incident report và compliance.

## 42. Truy vấn causal graph và phân quyền người xem

Một service điều tra có thể truy vấn các events theo `operationId`:

```sql
-- Chỉ là truy vấn minh họa cho người dùng đã được cấp quyền.
SELECT event_id, event_type, causation_id,
       aggregate_id, aggregate_version, occurred_at
FROM outbox_events
WHERE tenant_id = $1
  AND operation_id = $2
ORDER BY occurred_at, event_id;
```

### Giới hạn của truy vấn trên

- `ORDER BY occurred_at` **chỉ sắp xếp hiển thị**, không chứng minh thứ tự causal.
- Có thể thiếu events chỉ nằm trong provider/webhook/audit store.
- Query phải giới hạn số rows, thời gian và permission theo action/purpose.
- Không mặc định mọi user thuộc tenant đều được xem raw audit của tenant.
- Nếu log đã hết retention, cần báo thiếu bằng chứng chứ không suy effect không xảy ra.

### Truy vấn các cạnh

```sql
SELECT child_event_id, parent_event_id, relationship
FROM causal_edges
WHERE tenant_id = $1
  AND child_event_id = $2;
```

Causal graph traversal cần:

1. Kiểm quyền đọc node/edge trước khi mở rộng.
2. Giới hạn depth, node count, thời gian thực thi.
3. Kiểm tenant/workflow boundary khi qua từng edge.
4. Không phát dữ liệu parent/child có classification cao hơn quyền người xem.
5. Bảo vệ chống cycle và dữ liệu event producer độc hại.
6. Hiển thị rõ edge loại `OBSERVED_FROM` khác `TRIGGERED_BY` hoặc `COMPENSATES`.

### Không trả graph đầy đủ cho ID có thể đoán

```ts
// CỐ TÌNH SAI: operation ID không thay quyền điều tra.
app.get("/audit/graph/:operationId", async (req) => {
  return await auditGraph.getAllNodes(req.params.operationId);
});
```

Một endpoint audit có thể tiết lộ hành vi của người dùng khác, internal system topology và các tài nguyên không được phép đọc. Cần **authentication, authorization cho audit action và projection theo classification**.

## 43. Causal link qua OpenTelemetry Span Links

Khi xử lý một queue message, runtime tracing thường tạo một span thuộc trace của consumer. Context của producer có thể được lưu trong message carrier để link tới span gốc.

### Mô hình minh họa

```text
Producer:
  trace T1 / span S1: order accepted
  send message E1 with valid propagation context

Consumer:
  trace T2 / span S2: process E1
  link S2 -> (T1, S1) where supported and appropriate
  attributes: messaging.operation, event type, outcome
  business context: operationId / eventId in trusted metadata
```

**Parent-child** có thể phù hợp cho một số thao tác message; **span link** thường hữu ích khi xử lý async, batch hoặc nhiều sources. Chọn semantics theo instrumentation/SDK, không gượng ép mọi job phải nằm trong một trace tree khổng lồ.

### Pseudocode OpenTelemetry API

```ts
// Minh họa API khái niệm; adapters/imports tùy runtime/SDK.
async function processTrustedMessage(
  message: VerifiedMessage,
  producerSpanContext?: SpanContext
) {
  const span = tracer.startSpan("refund.process", {
    links: producerSpanContext
      ? [{ context: producerSpanContext }]
      : [],
    attributes: {
      "messaging.operation.name": "process",
      "app.event.type": "RefundRequested"
    }
  });

  try {
    await refundWorker.processAuthorized(message);
    span.setAttribute("app.outcome", "completed");
  } catch (error) {
    span.setAttribute("app.outcome", "failed");
    throw error;
  } finally {
    span.end();
  }
}
```

Ví dụ chỉ minh họa **ý nghĩa links**; môi trường production cần cấu hình exporter/sampler, context extraction, error recording, SDK lifecycle và privacy policy đúng.

**Span link tới producer context không chứng minh message do producer đó phát**. Consumer vẫn phải xác minh broker ACL, authenticated publisher/trusted outbox, event schema và operation authorization.

## 44. Threat model: giả mạo và phá hỏng chuỗi truy vết

Một attacker không nhất thiết chỉ tìm cách thực thi hành động sai. Họ còn có thể làm **bằng chứng trở nên khó hiểu hoặc đánh lạc hướng điều tra**.

| Nhóm đe dọa | Cách khai thác | Phòng vệ |
| --- | --- | --- |
| Spoofing | Client tự khai `actorId`/`tenantId`/`producer` | Verified identity và event provenance |
| Correlation spoofing | Dùng correlation ID của người khác | Internal IDs, scoped lookup, validation |
| Trace poisoning | Chèn traceparent/tracestate giả | Trusted boundary, parse/size/sample policy |
| Log injection | Newline/control chars tạo log giả | Structured logging, sanitization |
| ID collision | Nhiều workflow dùng chung ID sai | Opaque IDs, namespace, unique constraints |
| Tampering | Sửa/delete audit events | Append-only, access control, tamper evidence |
| Repudiation | Log thiếu actor/action/outcome | Durable operation/audit contract |
| Information disclosure | Trace baggage lộ PII/secret | Data minimization, allowlist, egress filtering |
| DoS | High-cardinality ID/trace export, deep graph query | Budgets, quotas, depth/size limits |
| Elevation of privilege | Dùng correlation ID như capability | Authorization độc lập ID |
| Confused deputy | Worker tin tenant/ref do event tự khai | Trusted job lookup + scoped workload policy |
| Replay | Duplicate event tạo action mới | Event ID, inbox/idempotency, state machine |
| Ordering confusion | Event cũ ghi đè state mới | Version checks, causality semantics |
| Clock confusion | Timestamp máy A/B lệch | Happens-before, versions, synchronized clocks |
| Audit gap | Outbox commit thất bại hoặc log sink lỗi | Durable audit requirements, reconciler |
| Insider misuse | Search toàn bộ audit theo actor | Role-scoped query, audit-of-audit access |

### Đường tấn công kết hợp

Attacker biết `operationId` của một giao dịch ở tenant B. Họ gửi `X-Correlation-ID` trùng với operation đó, khiến hàng nghìn request/log giả liên kết cùng chuỗi. Nếu dashboard hỗ trợ tìm kiếm không giới hạn theo ID và không kiểm tenant, một nhân viên hỗ trợ tenant A có thể nhìn thấy metadata của B.

Đây là **hai lỗi độc lập**: trace/correlation poisoning và cross-tenant audit authorization. Một UUID khó đoán không thay bất kỳ kiểm soát nào.

## 45. Ma trận kiểm thử chấp nhận

| Kịch bản | Kết quả cần chứng minh |
| --- | --- |
| Một HTTP request thành công | Có request ID, trace context hợp lệ, operation link cần thiết |
| HTTP retry cùng ý định | Request IDs khác, operation ID ổn định |
| Cùng correlation nhưng khác idempotency intent | Không tự gộp business effects |
| Client gửi `traceparent` sai định dạng | Không crash, không cấp quyền, xử lý boundary đúng |
| Client gửi header correlation dài/newline | Không log injection, có validation/limit |
| Client tự khai `tenantId`/`actorId` | Không được dùng làm verified identity |
| Client đoán operation ID tenant khác | Không xem result/causal graph ngoài quyền |
| Two tenants dùng cùng external correlation | Không trộn internal records/log query |
| Outbox commit thành công, publish bị gián đoạn | Event intent vẫn tồn tại và có thể recover |
| Publisher publish trùng sau crash | Consumer dedup bằng logical event ID |
| Worker xử lý event hai lần | Attempt IDs khác, effect không nhân đôi ngoài contract |
| Provider HTTP timeout sau commit | Operation UNKNOWN/reconcile, không suy FAILED |
| Webhook không có signature hợp lệ | Không map thành event đáng tin |
| Webhook signed nhưng sai provider account | Không cập nhật operation tenant khác |
| Event sai thứ tự | Không ghi đè state version mới |
| Fan-in từ ba events | Dependencies được xác minh, không dùng cùng correlation làm điều kiện đủ |
| Parent trace bị sampling mất | Audit/operation state vẫn đủ điều tra critical effect |
| Trace exporter bị lỗi | Không làm mất audit bắt buộc theo contract |
| Log sink quá tải | Không silent-drop security-required events |
| Audit record bị sửa | Integrity validation phát hiện hoặc báo giới hạn |
| Backup restore event store | Không tạo sequence/causal history giả |
| DR failover đổi trace | Operation/cause links vẫn dựng được |
| Job replay sau revoke | Không thực thi nhờ correlation ID cũ |
| Graph query quá sâu | Có deadline/depth/size limits |
| Metrics gắn unique IDs | Không tạo cardinality vô hạn |
| Exception path | Không ghi bearer token/full request body |
| Event producer bị giả | Consumer không tin producer string trong payload |
| Correlation ID collide có chủ ý | Không lộ dữ liệu hoặc đổi quyền giữa workflows |
| Permission policy timeout | Không coi presence of trace/context là PERMIT |
| Audit viewer ít quyền | Chỉ thấy fields/events được policy cho phép |

### Kiểm những nơi nào?

Một test hiệu quả quan sát **HTTP response, database operation/outbox/inbox, broker deliveries, worker attempts, provider sandbox, event store, trace/log backend và audit permissions**. Chỉ snapshot một dòng JSON response **không chứng minh** hệ thống có causality hoàn chỉnh.

## 46. Gherkin — kiểm thử correlation và causality

```gherkin
Scenario: Một ý định nhiều lần thử vẫn là một operation
  Given user U được phép tạo refund operation R1 thuộc tenant A
  And request đầu có request ID Q1 và idempotency key K1
  When U retry cùng ý định với key K1 sau timeout
  Then request retry có request ID khác Q1
  And cả hai attempts liên kết với operation R1
  And không tạo refund nghiệp vụ thứ hai ngoài contract

Scenario: Event phát từ outbox giữ causal parent
  Given operation R1 được chấp nhận qua command C1
  When transaction commit RefundRequested E1 cùng R1
  Then E1 có eventId riêng
  And E1 ghi causationId liên kết command C1
  And event metadata không dựa vào actor/tenant tự khai

Scenario: Redelivery giữ event ID và phân biệt attempt
  Given broker đã giao event E1 cho worker A
  And worker A crash trước khi ack
  When broker giao lại E1 cho worker B
  Then eventId và operationId vẫn giống nhau
  And worker attempt ID khác nhau
  And consumer không tạo side effect trùng ngoài contract

Scenario: Trace context giả không phải authorization
  Given caller không có permission document.read trên D2
  When caller gửi một traceparent hợp lệ hoặc giả của admin
  Then hệ thống không trả private content của D2
  And trace headers không được dùng làm PERMIT

Scenario: External correlation không được làm lộ tenant khác
  Given tenant A và B cùng dùng một external correlation string X
  When user A tìm kiếm logs và operation graph theo X
  Then user A không nhận được events hoặc metadata riêng của B
  And kết quả được giới hạn theo quyền audit/viewer

Scenario: Log injection không tạo security audit giả
  Given attacker gửi X-Correlation-ID chứa newline và fake event
  When server xử lý request
  Then correlation ID được từ chối hoặc xử lý theo validation policy
  And không có một audit decision PERMIT giả được tạo từ input

Scenario: Provider timeout không chứng minh refund thất bại
  Given provider đã xử lý refund R1
  And HTTP response bị mất
  When reconciliation worker nhận trạng thái network timeout
  Then operation được giữ UNKNOWN hoặc PENDING phù hợp
  And không kết luận FAILED_NOT_EXECUTED chỉ từ timeout
  And provider reference được dùng để xác minh outcome

Scenario: Webhook signed vẫn phải khớp operation account
  Given webhook có signature hợp lệ từ provider
  But external reference thuộc merchant account khác
  When refund service xử lý webhook
  Then webhook không được áp vào operation R1 sai scope
  And không có event RefundSucceeded trái quyền được commit

Scenario: Fan-in yêu cầu đủ tiền đề có thẩm quyền
  Given order O1 yêu cầu PaymentCaptured, InventoryReserved và RiskApproved
  And chỉ có PaymentCaptured cùng InventoryReserved được xác minh
  When một event có cùng correlationId yêu cầu shipment
  Then shipment không được tạo
  And correlationId không thay bằng chứng RiskApproved còn thiếu

Scenario: Sampling không làm mất security audit bắt buộc
  Given tracing sampler không lưu trace của một role grant
  When role grant hợp lệ được commit
  Then audit evidence bắt buộc vẫn được ghi theo contract
  And việc thiếu sampled trace không che hoặc phủ nhận grant

Scenario: Event đến muộn không làm lùi state
  Given order O1 đã ở version 14 và trạng thái CANCELLED
  And một event cũ cho version 13 đến sau
  When consumer kiểm event và causal state
  Then consumer không chuyển order về version 13
  And việc event bị bỏ qua hoặc cần reconcile được ghi nhận

Scenario: Backup restore không tạo lịch sử causal sai
  Given operation R1 đã được xử lý sau thời điểm snapshot
  And hệ thống restore một snapshot cũ
  When reconciliation phục hồi job, outbox và provider state
  Then replay không tự tạo một logical refund thứ hai
  And những causal gaps chưa xác minh được giữ rõ trạng thái

Scenario: Audit graph query có giới hạn
  Given user U chỉ được xem operation của tenant A
  When U yêu cầu graph của operation tenant B với depth rất lớn
  Then server không tiết lộ B
  And query không dùng tài nguyên vô hạn
```

Các kịch bản là tiêu chí kiểm thử; cần hiện thực bằng sandbox, broker/DB có thể fault-inject và nguồn audit/provider mô phỏng hoặc được kiểm soát.

## 47. Fault injection: cố tình làm đứt chuỗi chứng cứ

### Những cửa sổ cần thử

```text
A. Request đến nhưng context middleware chưa chạy.
B. Client gửi traceparent sai format hoặc quá dài.
C. Client dùng external correlation ID trùng tenant khác.
D. Authentication lỗi sau khi request ID đã được tạo.
E. PDP timeout: correlation vẫn có nhưng không có PERMIT.
F. DB transaction rollback sau khi API ghi log "started".
G. DB commit operation, process crash trước HTTP response.
H. Outbox publisher crash sau publish, trước mark published.
I. Broker giao event hai lần.
J. Worker crash sau external effect, trước inbox commit.
K. Webhook đến trước response của provider call.
L. Webhook đến trùng hoặc sai thứ tự.
M. Bản ghi provider reference không tìm thấy trong replica DR.
N. Region A/B clock skew vài giây.
O. Trace sampling loại bỏ các spans quan trọng.
P. Trace exporter/storage bị outage giữa incident.
Q. Audit sink đầy hoặc không thể commit audit event bắt buộc.
R. Một consumer thiếu causationId do schema version cũ.
S. Fan-in có một prerequisite bị mất hoặc bị revoke.
T. Một nguồn event cố gắn causal parent thuộc tenant khác.
U. Operator replay DLQ sau khi job grant hết hạn.
V. Split brain sinh hai resource versions xung đột.
W. Service log raw Authorization header trong exception path.
X. Metrics xuất unique correlationId dưới dạng label.
Y. API audit graph bị gọi với depth/node count cực lớn.
Z. Cache phản hồi cũ trả operation data khi user đã mất quyền.
```

### Với mỗi fault, kiểm tám câu hỏi

1. Có **operation/event ID bền vững** nào đã được commit?
2. Có **external side effect** nào thật sự xảy ra?
3. Trạng thái nào chắc chắn, trạng thái nào chỉ là UNKNOWN?
4. Có **causal edge** nào do nguồn có thẩm quyền tạo?
5. Actor/tenant/action/resource nào được phép ở thời điểm tương ứng?
6. Có log/trace/audit gap, clock skew hoặc sampling limitation nào cần ghi nhận?
7. Có record của tenant khác bị expose do correlation collision/graph query?
8. Khi phục hồi, hệ thống có dựng lại được chain và **không chạy effect trùng**?

Không làm các bài test gây charge/refund thật hoặc phát dữ liệu sản xuất ra kênh không kiểm soát. Ưu tiên sandbox và dữ liệu giả.

## 48. Runbook điều tra sự cố accountability

### Pha 1 — Cô lập câu hỏi

- Xác định business operation, resource, tenant và action từ nguồn có thẩm quyền.
- Đừng bắt đầu bằng một ID từ screenshot/client rồi coi nó là authority.
- Xác định câu hỏi: “có hai refunds?” khác “có hai HTTP attempts?”.
- Ghi phạm vi thời gian, vùng, môi trường và nguồn chứng cứ.

### Pha 2 — Tìm correlation và causal links

- Tra operation store theo scoped lookup.
- Lấy request IDs và trace IDs có liên quan.
- Dò outbox/inbox, event IDs, causation/dependency records.
- Gắn provider reference và webhook event đã xác minh.
- Biểu diễn thành graph có edge type: triggered/observed/compensated/linked.
- Đánh dấu các gaps/sampling/outage.

### Pha 3 — Xác minh quyền và integrity

- Kiểm principal, action/resource/tenant, policy decision/version.
- Xác nhận transaction commit/state version và audit records.
- Kiểm provider source để biết effect đã xảy ra.
- Kiểm những attempts lặp, DLQ replay và stale worker.
- Không dùng `correlationId`/`traceId` như proof of authorization.

### Pha 4 — Phân loại kết luận

| Kết luận | Bằng chứng tối thiểu minh họa |
| --- | --- |
| Operation đã được chấp nhận | Durable operation row hoặc giao thức có guarantee tương ứng |
| Event đã được tạo | Outbox/event store record có source/commit |
| Message đã được giao | Broker/consumer delivery evidence |
| Worker đã thử xử lý | Attempt record/spans/log phù hợp |
| External refund đã thành công | Provider result/reference xác thực hoặc đối soát |
| State đã thay đổi | Transaction commit + resource version |
| Quyền đã được cấp | Authorization decision đủ scope + grant commit |
| Chưa thể xác định | Thiếu/không khớp authoritative evidence |

### Pha 5 — Khắc phục và hậu kiểm

- Không “sửa log cho trông đẹp” bằng cách xóa/đổi history.
- Ghi correction/compensation event có provenance.
- Kiểm lại idempotency, trust boundaries, queue retry và permission path.
- Cập nhật schema, instrumentation, audit coverage và regression tests.
- Ghi rõ mức tin cậy, giới hạn retention và những gaps không thể khôi phục.

## 49. ADR mẫu: correlation và causality xuyên service

```text
Title:
  Durable business correlation and causal evidence for sensitive workflows.

Context:
  Multi-tenant SaaS dùng API, outbox, broker, async workers,
  third-party payment và multi-region failover.
  Current logs chỉ chứa requestId không nhất quán.
  Không phân biệt retry với một business operation mới.
  Có nguy cơ log injection, stale state và cross-tenant graph leak.

Security invariants:
  - A correlation/trace identifier never grants permissions.
  - Business operation identity remains stable across retries.
  - Logical eventId remains stable across redelivery.
  - New attempts have distinct attempt/request identities.
  - Causal relationships are recorded by trusted producers.
  - No security-critical effect is inferred from timeout/log alone.
  - Audit viewers see only authorized scope and fields.
  - Required audit is not silently replaced by sampled tracing.
  - Cross-region recovery does not invent or erase effect history.

Decision:
  - Generate internal request/correlation IDs at trusted edge.
  - Validate and separately store external correlation references.
  - Use W3C Trace Context for diagnostic tracing with
    trust-boundary filtering, baggage minimization and size limits.
  - Use durable operationId and scoped idempotency for mutations.
  - Outbox event envelope: eventId, causationId, operationId,
    correlationId, producer, tenant/resource refs and versions.
  - Transactionally persist outbox with local state mutation.
  - Consumer inbox records stable eventId and attempt-specific IDs.
  - Use span links for async traces and multi-parent diagnostics.
  - Link webhooks via authenticated provider-account/reference.
  - Use state machine/reconciliation to confirm external effects.
  - Persist audit evidence with access control, retention and
    tamper-evidence appropriate to the action.
  - Protect graph/query API by tenant, role, field and resource.
  - Limit trace sampling/cardinality; never log secrets/PII by default.
  - Include causal-gap, replay and failover regression tests.

Alternatives:
  A. One correlation string in all logs, no event IDs.
  B. One long trace spanning all services/days.
  C. Durable operation, event and causal IDs with separate traces.

Chosen:
  C. A cannot prove effects or dedup.
  B is unsuitable as an audit/operation ledger and may be sampled.
  C preserves intended semantics across retries and regions.

Tradeoffs:
  Schema and indexing overhead; more integration contracts.
  Need operation/audit retention and query authorization.
  Multiple source systems may still require reconciliation.

Residual risks:
  Compromised producers may fabricate plausible events.
  Missing audit records or vendor history can leave UNKNOWN.
  Strong audit proof requires separately protected authority.
  External providers may not expose complete causal information.

Acceptance:
  Lost-response retry resolves to same business operation.
  Duplicate queue delivery has separate attempts, no double effect.
  Traceparent/correlation spoofing never changes authorization.
  Cross-tenant correlation ID cannot leak another tenant's events.
  Audit of critical effect survives sampled/missing trace spans.
  Failover plus provider UNKNOWN remains reconcilable.
```

Một ADR production cần owner, schema registry, SLO/event completeness, quyền xem audit, retention, chi phí, quy trình key rotation và phương án migration dữ liệu cũ.

## 50. Lộ trình triển khai tăng dần

### Bước 1 — Inventory các tên ID hiện tại

Tìm `requestId`, `traceId`, `correlationId`, `jobId`, `eventId` và `idempotencyKey` trong **chính những luồng được dự án cho phép review**. Ghi nơi nào đang dùng cùng tên cho những ý nghĩa khác nhau.

### Bước 2 — Định nghĩa glossary và contract

Với mỗi ID, ghi: ai tạo, lifetime, uniqueness, namespace, format/size, quyền xem, kênh truyền, retention và có phải authority hay không.

### Bước 3 — Chọn business operation identity

Với mutation nhạy cảm, phát `operationId` bền vững từ trusted use case; gắn owner/tenant/action/resource, fingerprint/idempotency và state.

### Bước 4 — Thiết kế event envelope và source provenance

Tách metadata/payload, `eventId` ổn định, `causationId`/dependencies, schema version, verified producer và scope.

### Bước 5 — Đặt outbox/inbox tại ranh giới commit

Gắn mutation với event intent, nhận duplicate delivery đúng cách; không dùng logging như nguồn chân lý.

### Bước 6 — Triển khai tracing propagation

Dùng W3C Trace Context theo SDK/framework, filter baggage, giới hạn size, xử lý external trust boundary và Span Links cho async/fan-in.

### Bước 7 — Structured logging/audit theo mục đích

Tách operational logs có thể sampled khỏi security-critical audit. Không ghi secret, PII hoặc raw request/response ngoài nhu cầu và policy.

### Bước 8 — Thêm authorization vào tra cứu audit/graph

Truy vấn có tenant/resource scope, giới hạn depth/cardinality và field projection. Một correlation ID không là key để đọc mọi log.

### Bước 9 — Kiểm thử retry, crash và failover

Lost response after commit, duplicate broker delivery, webhook late, provider timeout, policy DENY, stale grant, clock skew và tamper/log injection.

### Bước 10 — Theo dõi chất lượng truy vết

Đo orphan events, missing causation, event ID duplicates, unknown outcomes, audit gaps, trace exporter loss và số attempts/operation.

### Bước 11 — Migration tương thích

Schema version cho event envelope, dual-write/dual-read nếu cần, mapping từ ID cũ sang operation ID mới. Không đổi ý nghĩa field silently vì consumer cũ có thể xử lý sai.

### Bước 12 — Diễn tập incident reconstruction

Chọn một workflow giả lập có nhiều retries, vùng và third-party; yêu cầu responder dựng lại **ai, quyền, ý định, cause, effect, uncertainty** từ evidence đã lưu.

## 51. Những ngộ nhận thường gặp

**“Cùng correlation ID nghĩa là có nhân quả.”** Không: correlation là liên kết; causality cần event edges, workflow conditions và evidence.

**“Trace ID luôn bằng business operation ID.”** Không: một operation có thể trải qua nhiều traces và request attempts.

**“Chỉ cần có traceparent thì caller được tin.”** Không: trace headers truyền context, không xác thực/ủy quyền.

**“Correlation ID khó đoán là token truy cập.”** Không: quyền phải được kiểm riêng.

**“W3C baggage có thể chứa actor/role để tránh gọi PDP.”** Không: client có thể giả baggage và metadata có thể rò ra downstream.

**“Thêm email vào mọi log cho dễ tìm.”** Có thể tạo dữ liệu nhạy cảm trên nhiều sink; dùng internal references, policy và minimization.

**“Một event ID mới cho mỗi redelivery là tốt.”** Nó làm hỏng khả năng dedup logical event.

**“Cùng event ID phải dùng cùng attempt ID.”** Không: cần phân biệt từng lần giao/xử lý.

**“Một timeout nghĩa là external side effect chưa xảy ra.”** Không: có thể đã commit nhưng response mất.

**“Log ghi SUCCESS chứng minh transaction đã commit.”** Log có thể ghi trước commit hoặc bị sửa/mất.

**“Tất cả traces đều có mặt trong hệ thống quan sát.”** Tracing thường có sampling/dropped spans/outage.

**“Nếu không tìm thấy log thì sự kiện không xảy ra.”** Không đủ; phải kiểm durable state/provider evidence.

**“Timestamp lớn hơn tức event sau gây ra event trước.”** Clock skew và concurrent events làm phép suy luận này sai.

**“Lamport timestamp nhỏ hơn chứng minh A gây B.”** Chỉ biết nếu A gây B thì logical timestamp A nhỏ hơn; chiều ngược không đúng.

**“Span tree mô tả mọi tiền đề fan-in.”** Multi-parent business causality cần links/dependency model.

**“Causal ID trong payload tự chứng minh quan hệ.”** Producer/caller có thể giả nếu chưa xác minh provenance.

**“Outbox bảo đảm event luôn được giao đúng một lần.”** Publish có thể duplicate; consumer cần dedup.

**“Idempotency key chống trùng đủ, khỏi authz.”** Không: một operation đã biết vẫn phải kiểm quyền.

**“Webhook đã ký là một sự kiện mới và đúng tenant.”** Chữ ký không thay event dedup/account mapping/authorization.

**“Hash chain làm mọi audit event chắc chắn có thật.”** Nó giúp phát hiện sửa chuỗi khi anchor được bảo vệ; không chứng minh producer luôn trung thực.

**“Mọi event audit có thể được sampled như trace.”** Với event bắt buộc theo policy, mất dấu âm thầm có thể phá accountability.

**“Cứ giữ toàn bộ logs mãi mãi để điều tra.”** Tăng rủi ro privacy, storage, breach và quyền truy cập; có retention theo mục đích.

**“Một correlation graph endpoint không cần giới hạn vì chỉ là metadata.”** Graph có thể lộ tài nguyên, quan hệ, hoạt động và gây DoS.

**“Khi DR failover, giữ cùng trace ID là đủ.”** Operation, authority, event/causal state và reconciliation mới quan trọng.

## 52. Bài tập tình huống

### Tình huống A — Một lần nhấn, hai requests

Client gọi `POST /refund`, gateway timeout rồi client retry. Hai request có `requestId` khác nhau.

*Yêu cầu:* định nghĩa `operationId`, idempotency key, trace IDs và event IDs; mô tả khi nào thật sự có hai refunds.

### Tình huống B — Correlation poisoning

Một actor tenant A gửi `X-Correlation-ID` trùng operation quan trọng của tenant B, rồi nhân nhiều log giả chứa cùng ID.

*Yêu cầu:* thiết kế trust boundary, namespace, ID validation và quyền query audit graph; chứng minh không lộ B.

### Tình huống C — Webhook không có trace gốc

Provider báo refund succeeded bằng webhook khác thời điểm. Payload chỉ có merchant account/reference.

*Yêu cầu:* nối webhook tới local operation bằng authority, phân biệt external event với internal causal link và bảo vệ duplicate/webhook spoof.

### Tình huống D — Fan-in phát hàng

Shipment cần ba điều kiện: payment confirmed, stock reserved, risk approved. Cả ba có cùng correlation ID nhưng risk event không tồn tại.

*Yêu cầu:* giải thích vì sao không thể ship, thiết kế dependency state và span links phù hợp.

### Tình huống E — Outbox crash

Service commit operation nhưng crash trước publish event; publisher sau đó publish hai lần vì mất ack.

*Yêu cầu:* thiết kế outbox/inbox, event ID/attempt ID và chứng cứ không tạo effect trùng.

### Tình huống F — Distributed clocks

A ghi `10:00:02`, B ghi `10:00:01` khi B nhận event từ A.

*Yêu cầu:* chỉ ra happens-before thực, vai trò clock skew và khi nào cần aggregate version hoặc logical clock.

### Tình huống G — Audit graph lộ dữ liệu

Support agent có quyền xem ticket T1, nhưng endpoint trace graph theo correlation ID trả cả internal risk score, payment notes và thao tác tenant khác.

*Yêu cầu:* thiết kế graph authorization theo node/edge/field và data minimization.

### Tình huống H — Provider timeout sau commit

Worker tạo payment rồi nhận timeout. Một log ghi "error"; provider lại ghi "completed".

*Yêu cầu:* phân biệt transport outcome/business outcome, state UNKNOWN và reconciliation; viết incident causal timeline.

### Tình huống I — Sampled trace không đầy đủ

Traces bị sample chỉ còn 1% nhưng nghiệp vụ yêu cầu audit đầy đủ các lần cấp quyền admin.

*Yêu cầu:* tách audit và diagnostic tracing, đề xuất durable audit contract và monitor gap.

### Tình huống J — Tamper-evident audit

Một đội thiết kế hash chain nhưng lưu hashes và anchors trong cùng database mà admin audit có quyền sửa.

*Yêu cầu:* giải thích giới hạn, đề xuất protected checkpoint/key separation và evidence verification.

### Tình huống K — Queue replay sau failover

Vùng B nhận lại event `E1` đã được consumer A xử lý trước khi A chết, local inbox B là snapshot cũ.

*Yêu cầu:* thiết kế operation state/idempotency và reconciliation, phân biệt attempts với business effect.

### Tình huống L — Saga compensation

Sau khi payment reserved, inventory thất bại. Service tạo payment reversal và ghi tất cả là "transaction rolled back".

*Yêu cầu:* thiết kế `compensates` link, ID mới, state machine và lịch sử đúng sự thật.

### Tình huống M — Baggage mang token

Một API thêm `Authorization` và email vào trace baggage, propagation tới ba services và một third-party.

*Yêu cầu:* xác định ranh giới lộ thông tin, chính sách redaction, propagation allowlist, rotation/incident response.

### Tình huống N — Causal cycle

Một producer bị lỗi tạo `E1 causedBy E2` và `E2 causedBy E1`; graph traversal chạy vô hạn.

*Yêu cầu:* định nghĩa kiểu graph, cycle detection, max depth/node count, trust source và behavior khi dữ liệu bất hợp lệ.

### Tình huống O — Role bị thu hồi giữa hai attempts

Request ban đầu được phép tạo export; client retry sau khi role bị revoke. Endpoint tìm cached response theo correlation ID rồi trả signed URL cũ.

*Yêu cầu:* tách quyền tạo/thực thi/xem result, giới hạn capability, TTL và kiểm thử không lộ file.

## 53. Checklist review Correlation id và causality

1. Từng ID có **ý nghĩa, phạm vi, owner và vòng đời** được định nghĩa không?
2. Request ID có mới cho từng inbound attempt không?
3. Business operation ID có bền vững qua retry và failover không?
4. Idempotency key có scope theo tenant/actor/action/resource và intent không?
5. Event ID có giữ nguyên qua redelivery của cùng logical event không?
6. Attempt/delivery IDs có phân biệt từng lần worker xử lý không?
7. Correlation ID có được tách khỏi quyền truy cập và operation authority không?
8. Có internal IDs do trusted boundary tạo khi nhận client không đáng tin không?
9. External correlation header có giới hạn format/size và xử lý CRLF/control chars không?
10. Có ngăn người dùng gắn external correlation ID làm lộ graph tenant khác không?
11. W3C `traceparent`/`tracestate` có được parse/validate đúng contract không?
12. Tracing propagation có lọc baggage không chứa token, PII, role hay secret không?
13. Có giới hạn trace/log export volume và high-cardinality metadata không?
14. Metrics có tránh dùng unique request/correlation IDs làm labels không?
15. Context actor/tenant có xuất phát từ authentication có thẩm quyền không?
16. PEP có kiểm action/resource/tenant độc lập với trace/correlation không?
17. Service-to-service context có xác minh workload identity/trust boundary không?
18. Event envelope có eventType/schemaVersion, eventId, causationId và operation link phù hợp không?
19. Producer identity trong event có được xác minh, không tin chuỗi payload tự khai không?
20. Các causal edges có loại quan hệ rõ và kiểm scope parent/child không?
21. Fan-in có lưu đủ prerequisites thay vì chỉ một `parentSpanId` không?
22. Business causal graph có tách khỏi diagnostic span tree không?
23. Có thiết kế Span Links phù hợp cho queue/async/multiple sources không?
24. Timestamps có phân biệt occurredAt/receivedAt/ingestedAt và kiểm clock skew không?
25. Có dùng aggregate version/sequence khi state yêu cầu ordering không?
26. Có tránh suy causal relation chỉ từ timestamp hoặc correlation trùng không?
27. DB mutation và outbox event có commit cùng transaction khi cần không?
28. Inbox/consumer có xử lý duplicate event và tạo attempt IDs riêng không?
29. Provider timeout có được biểu diễn UNKNOWN thay vì FAILED giả không?
30. Webhook mapping có kiểm signature, provider account, reference và local state không?
31. Retry không tự tạo business operation mới chỉ vì traceId/requestId đổi chứ?
32. Saga compensation có ID và causal link riêng, không xóa history gốc không?
33. Audit events có ghi actor/action/resource/policy/outcome với nguồn đáng tin không?
34. Audit bắt buộc có tách khỏi sampled tracing và best-effort logs không?
35. Log sinks/trace backends có data minimization, access control và retention không?
36. Causal/audit graph API có object/tenant/field authorization không?
37. Graph traversal có max depth, node count, deadline và cycle handling không?
38. Có ràng buộc DB effective roles/append-only để hạn chế sửa audit không?
39. Tamper-evidence có checkpoint/anchor được bảo vệ độc lập khi cần không?
40. Khi logs thiếu/sampled, hệ thống có không suy “event chưa xảy ra” không?
41. Multi-region failover có giữ operation/event provenance và reconciliation không?
42. Split brain grant/revoke có không được merge chỉ bằng wall-clock time không?
43. Có monitoring orphan events, missing causation, unexpected duplicate IDs và audit gaps không?
44. Có theo dõi số requests/attempts trên một operation và UNKNOWN outcomes không?
45. Tests có bơm lỗi crash-after-commit, duplicate delivery và webhook late không?
46. Negative tests có kiểm trace header spoofing và log injection không?
47. Có test cross-tenant correlation/graph access kể cả khi ID collide không?
48. Có test sampling, log sink outage, audit sink failure và backup restore không?
49. Incident runbook có phân biệt observed, inferred và unknown facts không?
50. ADR có ghi rõ nguồn authority, causal contract, retention, tradeoffs và rủi ro còn lại không?

## 54. Ghi nhớ

- **Correlation trả lời “các observation nào có liên quan?”; causality trả lời “điều gì tạo ra hoặc là tiền đề cho điều gì?”** Hai câu hỏi khác nhau.
- **Request ID, trace ID, span ID, event ID, causation ID, operation ID và idempotency key** cần contract riêng; không dùng một ID để gánh mọi chức năng.
- **W3C Trace Context** giúp liên kết spans, nhưng header `traceparent`/`tracestate` và `baggage` **không phải danh tính, quyền hay bằng chứng commit**.
- **Một business operation có thể có nhiều requests, traces, delivery attempts và webhook**; ID của operation phải bền vững qua retry/failover.
- **Event ID ổn định cho logical event, attempt ID riêng cho mỗi lần xử lý**, causal links thể hiện quan hệ giữa events.
- **Fan-out/fan-in và saga cần causal graph có nghĩa**, không chỉ một correlation label hoặc parent span.
- **Timestamp không chứng minh nhân quả**. Sử dụng causal links, version, transaction và authority; nhận diện concurrent events.
- **Outbox/inbox giúp giữ ý định và xử lý duplicate**, nhưng không tự bảo đảm effect ở third-party exactly once.
- **Timeout không chứng minh thất bại nghiệp vụ**. Kết luận dựa trên authoritative operation/provider state, giữ UNKNOWN khi thiếu bằng chứng.
- **Operational trace có thể sampled**, nên audit bắt buộc phải có thiết kế durability, integrity, quyền và retention riêng.
- **Hash chaining không tự chứng minh event có thật**; trust của producer, protected anchor, permissions và reconciliation quyết định sức mạnh bằng chứng.
- **Correlation/cause metadata cũng là bề mặt tấn công**: log injection, trace poisoning, cross-tenant leak, graph query DoS và rò PII.
- **Accountability đòi truy vết được ai, action, resource, quyền, intent, causal chain, state commit và effect**, không chỉ tìm được một chuỗi ID trong log.

Khi review một thiết kế, hãy hỏi: **“Nếu hai request cùng ý định, một event được giao lại ba lần, một provider commit trước khi timeout, và vùng dự phòng tiếp nhận webhook sau nhiều giờ, hệ thống có chứng minh được ai được phép làm gì, từng lần thử thuộc operation nào và effect nào thật sự xảy ra không?”** Câu trả lời tốt cần **các định danh đúng vai trò, causal links có thẩm quyền, trạng thái bền vững, audit được bảo vệ và kiểm thử failure windows**, không chỉ một header `X-Correlation-ID`.
