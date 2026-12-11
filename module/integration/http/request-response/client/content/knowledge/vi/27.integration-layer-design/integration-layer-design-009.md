# Tiêu chí chuyển sang xử lý nền khi lời gọi vượt thời gian chờ nghiệp vụ

## 1. Bối cảnh: HTTP client có thể chờ lâu hơn người dùng và nghiệp vụ cho phép

Bài thuộc chương **Thiết kế tầng tích hợp** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Module hướng tới thiết kế HTTP client tin cậy, từ URI, header, phương thức, response và xác thực đến timeout, retry, connection pooling, quan sát và kiểm thử các sự cố mạng.

Giả sử Order Service gọi Partner Fulfillment API để tạo một lô phiếu giao hàng. Trong điều kiện bình thường, Partner trả kết quả sau 700 ms. Nhưng vào cuối ngày, request có thể kéo dài 45–90 giây vì đối tác phải kiểm tra tồn kho, tính phí và tạo nhiều tài liệu. Giao diện bán hàng chỉ có thể cho nhân viên chờ khoảng 3 giây.

Có hai câu hỏi **khác nhau**:

1. **Bao lâu thì hệ thống còn nên giữ kết nối HTTP đang mở để đợi kết quả?** Đây là quyết định về trải nghiệm, thời gian chờ nghiệp vụ, SLO và tài nguyên.
2. **Nếu không thể đợi, làm thế nào để công việc vẫn được thực hiện, có thể tra cứu, thử lại và không tạo kết quả trùng?** Đây là quyết định kiến trúc về xử lý nền, durability và hợp đồng bất đồng bộ.

**Chuyển sang xử lý nền không đồng nghĩa “tăng timeout” hoặc “chạy một thread rồi trả 202”.** Cần xác định trạng thái công việc được ghi bền vững ở đâu, ai sở hữu kết quả, cách tránh thực thi lặp, khi nào kết thúc và làm thế nào phục hồi sau crash.

### Mục tiêu sau bài học

Bạn có thể:

- Phân biệt **business timeout**, HTTP client timeout, deadline tổng, reverse proxy timeout và thời gian xử lý thực của hệ thống ngoài.
- Xây một **latency budget** và dùng các phân vị p95/p99, tail latency, mức độ biến thiên, chi phí tài nguyên để quyết định đồng bộ hay xử lý nền.
- Nhận diện các loại thao tác dài: đọc dữ liệu lớn, upload/export, gửi lệnh tạo tài nguyên, fan-out, xử lý có bước thủ công hoặc chờ sự kiện.
- Thiết kế API nhận lệnh với `202 Accepted`, `Location`, `Retry-After`, status resource và kết quả cuối cùng.
- Ghi công việc bền vững bằng database/job table kết hợp queue/outbox khi cần; hiểu at-least-once, dedup và state transitions.
- Xử lý retry, circuit breaker, timeout, cancellation và **kết quả không xác định** mà không tạo duplicate side effects.
- Tích hợp Spring RestClient/WebClient với worker xử lý nền, polling hoặc callback.
- Bảo vệ tenant, credentials, idempotency key, dữ liệu công việc và observability.
- Kiểm thử việc accepted-but-not-durable, crash sau side effect, queue quá tải và client ngừng chờ.

**Phạm vi:** Java 17+, Spring Framework 6.x / Spring Boot 3.x; các mẫu thiết kế là kiến trúc minh họa, không phải một service hoàn chỉnh. Chi tiết thư viện queue, JDBC/JPA, OAuth, database isolation và HTTP API phải được triển khai theo contract của từng hệ thống.

## 2. Năm loại đồng hồ không được đánh đồng

Một lời gọi tích hợp có thể chịu nhiều giới hạn thời gian:

| Đồng hồ | Ví dụ | Ai quyết định? | Khi hết hạn |
|---|---|---|---|
| **Business/UX wait budget** | Giao diện chỉ chờ 3 giây | Product/SLO/luồng nghiệp vụ | Người dùng cần phản hồi “đang xử lý” hoặc lỗi rõ ràng |
| **End-to-end request deadline** | Ingress → dependencies → response tối đa 2,5 giây | API service/gateway | Dừng bắt đầu công việc mới nếu không thể kịp |
| **HTTP connect timeout** | 1 giây để kết nối Partner | HTTP client/transport | Lỗi kết nối, chưa chắc server nhận request |
| **Read/response timeout** | Không nhận response trong 2 giây | HTTP client/transport | Hủy/đóng exchange theo API; có thể đã có side effect |
| **Async job deadline** | Hoàn thành tối đa 10 phút | Product/operations/workflow | Job timeout/failed hoặc cần đối soát theo policy |

Ngoài ra còn có timeout của connection-pool acquisition, proxy/load balancer, DNS/TLS, message broker, database lock và callback delivery. Chúng không nhất thiết bắt đầu hoặc kết thúc cùng lúc.

**Một timeout không chứng minh tác vụ ở đối tác đã dừng.** Client có thể bỏ chờ, trong khi server đã nhận lệnh, đang chạy hoặc đã tạo thành công phiếu giao hàng. Đây là điểm then chốt khi quyết định chuyển sang nền.

### 2.1. Timeout tầng transport khác thời gian hoàn thành nghiệp vụ

```mermaid
sequenceDiagram
    participant UI as Browser
    participant API as Order API
    participant Partner as Fulfillment API
    UI->>API: POST /shipments
    API->>Partner: POST /batches
    Note over UI,API: UX budget 3 giây
    Note over API,Partner: HTTP read timeout 2 giây
    Partner->>Partner: Xử lý 40 giây
    API-->>UI: 504 hoặc timeout ở tầng ứng dụng
    Partner->>Partner: Batch có thể đã tạo thành công
    Note over API,Partner: Outcome không thể suy ra từ timeout
```

Nếu UI tự retry POST khi thấy 504, Partner có thể tạo batch thứ hai. Kể cả khi Order API chuyển sang worker nền, **vấn đề idempotency và reconciliation vẫn tồn tại** nếu Partner operation có side effect.

### 2.2. Deadline tổng khác tổng các timeout riêng

Một request có thể trải qua:

```text
queue wait        150 ms
pool acquisition   70 ms
DNS + connect     200 ms
TLS                80 ms
request write      30 ms
partner compute  1700 ms
body read         120 ms
business mapping   80 ms
response write     40 ms
-------------------------
total            2470 ms
```

Nếu API SLO là 2,5 giây, tổng 2.470 ms gần hết budget. Thêm retry với 2 giây timeout là không thực tế. **Phải truyền remaining deadline qua từng tầng** và dự trữ thời gian cho mapping, database commit và response.

Một phép tính thực dụng:

```text
remaining = request_deadline - now
partner_attempt_budget =
    min(configured_partner_timeout, remaining - reserve_for_response)
```

Dùng đồng hồ đơn điệu (ví dụ `System.nanoTime()` trong một process) để đo elapsed time. Deadline truyền qua nhiều services cần cơ chế tương thích clock skew và duration; không tin toàn bộ vào timestamp từ client không đáng tin.

### 2.3. Một request trả nhanh không nhất thiết là work hoàn tất

API có thể chấp nhận công việc trong 100 ms rồi xử lý trong nhiều phút. Điều đó cải thiện **latency của response xác nhận**, nhưng không tự làm giảm **thời gian hoàn thành nghiệp vụ**. Cần hai SLO riêng:

- **Acceptance SLO:** thời gian xác thực, validate và ghi công việc bền vững.
- **Completion SLO:** thời gian từ accepted đến succeeded/failed/expired.

Nếu hệ thống chỉ đo HTTP p99 trả 202, có thể “đẹp dashboard” trong khi queue ùn tắc và khách hàng chờ hàng giờ. Phải đo completion latency và tuổi backlog.

## 3. Các tiêu chí thực tế để chuyển sang xử lý nền

Không có một ngưỡng cố định “lâu hơn 5 giây thì bắt buộc async” đúng cho mọi nghiệp vụ. Quyết định phụ thuộc latency distribution, SLO, bản chất side effect, khả năng chờ của caller, SLA của upstream, độ bền và lượng công việc.

| Tiêu chí | Giữ đồng bộ khi… | Ưu tiên xử lý nền khi… |
|---|---|---|
| **Business wait budget** | p95/p99 có headroom dưới deadline | Tail latency thường vượt budget hoặc SLA của đối tác |
| **Độ biến thiên latency** | Phần lớn requests ổn định, bounded | Thời gian thay đổi mạnh, phụ thuộc batch/đối tác/human approval |
| **Kết quả có cần ngay?** | UI không thể tiếp tục nếu thiếu kết quả tức thời | UI có thể hiện trạng thái pending, thông báo sau |
| **Thời lượng tối đa có biết được?** | Có upper bound tương đối rõ | Không thể cam kết thời gian hoàn thành hữu hạn trong request |
| **Loại thao tác** | Query ngắn, thuần đọc, ít fan-out | Export lớn, import, gửi email, batch, tạo chứng từ, reconciliation |
| **Resource pressure** | Giữ connection/thread trong budget hợp lý | Nhiều requests dài giữ pool, memory, worker threads hoặc sockets |
| **Chịu lỗi và restart** | Caller có thể retry idempotently, không cần tồn tại qua restart | Công việc phải sống qua pod restart hoặc browser disconnect |
| **Thứ tự/side effects** | Một atomic call, outcome xác định | Nhiều bước, side effects, cần retry/compensation/status lookup |
| **Khả năng upstream** | Đồng bộ nhanh và ổn định | Upstream cung cấp job API/polling/webhook hoặc xử lý vốn đã nền |
| **Khả năng hệ thống** | Không có queue/persistence và nhu cầu ngắn | Có durable store, worker, capacity controls, monitoring |
| **Hợp đồng phía caller** | Client chỉ hiểu 200 với kết quả hoàn chỉnh | Client có thể xử lý 202, polling, callback, idempotency |
| **Độ nhạy cảm/ủy quyền** | Context dễ duy trì trong request | Có thiết kế lưu scope/credential an toàn qua thời gian |

### 3.1. Quy tắc ra quyết định

1. **Đo**, không chọn dựa trên một timeout ngẫu nhiên: p50/p95/p99, deadline miss, lỗi mạng, concurrent in-flight, queue time và downstream limits.
2. **Xác định ranh giới nghiệp vụ:** người dùng cần một kết quả đồng bộ hay chấp nhận nhận `jobId` và tra cứu sau?
3. **Xác định việc nào không thể undo hoặc retry tùy tiện:** thanh toán, tạo shipment, kích hoạt email, đặt chỗ.
4. **Kiểm tra downstream contract:** có operation ID, status lookup, idempotency key, webhook, export job hoặc snapshot không?
5. **Đảm bảo có persistence và ownership:** nếu đã trả accepted mà process chết, công việc có còn không?
6. **Có capacity và deadline:** job không được xếp hàng không giới hạn; giới hạn thời gian chờ và thời gian chạy.
7. **Quy định outcome không rõ:** HTTP timeout sau khi gửi lệnh phải tra trạng thái hoặc reconcile, không POST lại mù quáng.
8. **Đo completion latency và độ tin cậy**, không chỉ thời gian API trả 202.

Một phép thử đơn giản: **Nếu một pod restart ngay sau khi trả 202, người dùng có còn tra được job và hệ thống có cách thực hiện hoặc kết thúc công việc không?** Nếu câu trả lời là “không”, cơ chế nền chưa đủ bền vững.

### 3.2. Ví dụ số: chọn theo p99 thay vì trung bình

Giả sử Partner response time qua một tuần:

| Thước đo | Fulfillment create | Inventory lookup |
|---|---:|---:|
| Trung vị p50 | 850 ms | 60 ms |
| p95 | 4,8 s | 140 ms |
| p99 | 27 s | 350 ms |
| Timeout/tỷ lệ không rõ outcome | 2,5% | 0,02% |
| UX wait budget | 3 s | 800 ms |
| Caller có thể tiếp tục với pending? | Có | Không trong checkout validation |

Fulfillment create có tail latency vượt budget và tạo side effect; cần cân nhắc **command accepted + job durable + idempotency + status lookup**. Inventory lookup thường phù hợp đồng bộ, với timeout ngắn, cache/fallback theo nghiệp vụ và fail closed khi không thể xác minh tồn kho.

**Những con số này là ví dụ**, không phải ngưỡng chuẩn chung. Các quyết định phải dựa trên SLO/khả năng downstream thực tế.

## 4. Các lựa chọn kiến trúc: không chỉ sync hoặc “chạy thread”

Có ít nhất năm phương án:

| Mô hình | Ý tưởng | Khi dùng | Đánh đổi |
|---|---|---|---|
| **Đồng bộ toàn bộ** | Chờ Partner trả kết quả rồi trả 200/201 | Công việc ngắn, kết quả bắt buộc ngay | Bị ràng buộc bởi latency tail |
| **BFF đồng bộ có deadline** | Backend gọi Partner trong budget rồi trả lỗi/fallback được kiểm soát | Lookup, validation ngắn | Không giải quyết tác vụ dài |
| **Async job do ứng dụng sở hữu** | API ghi job bền vững, trả 202, worker xử lý | Export, import, tạo batch, workflow nhiều bước | Cần queue/persistence/status/recovery |
| **Async job do Partner sở hữu** | Backend gửi lệnh tạo job, nhận partnerJobId, rồi polling/webhook | Partner có async API thật | Cần mapping local↔remote job, reconciliations |
| **Event-driven workflow** | Ghi event/outbox, consumers thực hiện nhiều bước | Quy trình dài, nhiều services, cần decoupling | Eventual consistency, at-least-once, ordering và observability phức tạp |

**Reactive WebClient không tự biến một call 60 giây thành nghiệp vụ nền.** Nó giảm việc giữ blocking thread khi chờ I/O, nhưng nếu HTTP response của frontend vẫn đợi đủ 60 giây thì **business wait budget vẫn bị vượt**.

Tương tự, `CompletableFuture` hoặc `@Async` chỉ thay đổi execution thread. Nếu công việc và trạng thái chỉ tồn tại trong RAM, process crash có thể làm mất job sau khi đã trả accepted.

### 4.1. Luồng đồng bộ

```mermaid
sequenceDiagram
    participant UI as UI
    participant API as Order API
    participant P as Partner
    UI->>API: POST /batches
    API->>P: POST /batches
    P-->>API: 201 + batchId
    API-->>UI: 201 + batchId
```

Ưu điểm: đơn giản và consistency của một request dễ hiểu hơn. Điểm yếu: thời gian response phụ thuộc Partner và mọi hop trung gian.

### 4.2. Luồng nền có job bền vững

```mermaid
sequenceDiagram
    participant UI as Browser / caller
    participant API as Order API
    participant DB as Job store + outbox
    participant Q as Queue
    participant W as Worker
    participant P as Partner API
    UI->>API: POST /batch-jobs + Idempotency-Key
    API->>API: Authenticate, authorize, validate
    API->>DB: Transaction: INSERT job + outbox
    DB-->>API: COMMIT
    API-->>UI: 202 + Location: /batch-jobs/J1
    DB->>Q: Outbox dispatcher publishes J1
    Q->>W: Job J1 (at-least-once)
    W->>DB: Claim J1 với lease/fencing token
    W->>P: POST /batches + provider idempotency key
    P-->>W: 201 + partnerBatchId
    W->>DB: Persist terminal result + status
    W->>Q: Ack message
    UI->>API: GET /batch-jobs/J1
    API->>DB: Read status
    DB-->>API: SUCCEEDED + result reference
    API-->>UI: 200 + status
```

Chỉ nên trả 202 sau khi hành động **acceptance** được ghi bền vững theo hợp đồng. Nếu queue publisher tạm lỗi, outbox cho phép dispatcher tiếp tục gửi sau khi API response đã trả. Tính nhất quán cuối cùng phải được định nghĩa rõ; 202 **không hứa chắc thành công nghiệp vụ**.

### 4.3. Khi Partner đã có async API

Nếu Partner cung cấp:

```text
POST /exports -> 202 + remoteOperationId
GET /exports/{remoteOperationId} -> PENDING/SUCCEEDED/FAILED
GET /exports/{remoteOperationId}/file -> binary
```

Backend có thể lưu local job ánh xạ tới remoteOperationId rồi polling hoặc chờ webhook. Không cần tự xử lý file trong cùng frontend request. Nhưng:

- Phải lưu remote operation ID trước khi coi bước khởi tạo hoàn tất.
- Nếu POST tạo remote job timeout trước khi nhận response, outcome vẫn có thể là **UNKNOWN**.
- Dùng partner idempotency key và status lookup theo key nếu hỗ trợ.
- Nếu remote job hoàn tất nhưng callback mất, polling/reconciliation phải nhận diện.
- Không để API của Partner xác định toàn bộ authorization/ownership của local job.

## 5. Thiết kế hợp đồng HTTP bất đồng bộ

Một cách thường dùng là tạo resource đại diện operation.

### 5.1. Gửi lệnh và nhận 202 Accepted

```http
POST /api/v1/fulfillment-jobs HTTP/1.1
Host: order.example.com
Authorization: Bearer <access-token>
Idempotency-Key: 7cbac7d5-a0b1-4ba1-9553-688b4f364a10
Content-Type: application/json

{
  "orderIds": ["ord-100", "ord-101"],
  "shippingMethod": "STANDARD"
}
```

Nếu request hợp lệ và job được lưu bền vững:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/v1/fulfillment-jobs/job-918
Retry-After: 3
Cache-Control: no-store

{
  "id": "job-918",
  "status": "QUEUED",
  "acceptedAt": "2026-12-11T04:20:00Z",
  "statusUrl": "/api/v1/fulfillment-jobs/job-918"
}
```

`202 Accepted` cho biết **request đã được chấp nhận để xử lý nhưng processing chưa hoàn tất**. Không suy từ 202 rằng job sẽ chắc chắn thành công, rằng queue đã xử lý, hoặc rằng transaction ở Partner đã commit.

`Location` đưa đường dẫn resource để tra cứu trạng thái; `Retry-After` là gợi ý thời điểm polling tiếp theo (theo hợp đồng API), không phải một guarantee về completion ETA. `Cache-Control: no-store` phù hợp với status data nhạy cảm hoặc thường đổi; chọn cache policy cụ thể theo yêu cầu.

Nếu công việc đã hoàn tất ngay trong request và hợp đồng cho phép, API có thể trả `200 OK`/`201 Created` với kết quả thực; nhưng cần **quy tắc thống nhất** để clients không phải đoán từ 202 và 201 lẫn lộn. Một lựa chọn khác là luôn tạo job resource rồi trả 202/201 cho *job*; phân biệt resource job với resource nghiệp vụ.

### 5.2. Status resource là API chính thức, không phải “biến trạng thái trong RAM”

```http
GET /api/v1/fulfillment-jobs/job-918 HTTP/1.1
Host: order.example.com
Authorization: Bearer <access-token>
```

Response đang xử lý:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Retry-After: 5
Cache-Control: no-store

{
  "id": "job-918",
  "status": "RUNNING",
  "progress": {
    "done": 20,
    "total": 100
  },
  "updatedAt": "2026-12-11T04:21:10Z"
}
```

Response hoàn tất:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "job-918",
  "status": "SUCCEEDED",
  "result": {
    "batchId": "batch-333",
    "resourceUrl": "/api/v1/fulfillment-batches/batch-333"
  },
  "completedAt": "2026-12-11T04:22:45Z"
}
```

Response thất bại:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "job-918",
  "status": "FAILED",
  "error": {
    "code": "PARTNER_REJECTED",
    "message": "One or more orders are not eligible"
  }
}
```

**Chú ý:** Payload cuối là *job status resource*, không phải một problem document chuẩn RFC 9457, vì vậy ví dụ sử dụng `application/json`. Chỉ dùng `application/problem+json` cho body tuân cấu trúc Problem Details; nếu muốn trả lỗi HTTP của chính status endpoint, thiết kế response lỗi riêng với status và schema phù hợp.

### 5.3. Phân biệt HTTP status của status endpoint và business status của job

- `GET /jobs/J1 -> 200` nghĩa **request đọc job thành công**, không nghĩa job thành công.
- Body có `status: FAILED` nghĩa **job đã thất bại**.
- `GET -> 404` có thể là job không tồn tại hoặc caller không được phép biết có job đó (tùy security policy).
- `GET -> 403` nghĩa caller không có quyền đọc job theo contract.
- `GET -> 410` có thể báo job/result đã hết retention và bị xóa, nếu API định nghĩa.
- `GET -> 429/503` là lỗi gọi status API, không tự chứng minh job failed.

Một client không được đánh giá job thành công chỉ vì polling GET trả HTTP 200.

### 5.4. Phần lớn tiến trình không thể tính “phần trăm” chính xác

Nhiều job có công việc không tuyến tính: Partner có thể hoàn tất kiểm tra sau 1 giây rồi xử lý 50 giây; một số bước không biết tổng số. Không bịa `progress=95%` nếu chưa có thước đo tin cậy. Có thể chỉ công bố `QUEUED`, `RUNNING`, `WAITING_FOR_PARTNER`, `SUCCEEDED` hoặc `FAILED` cùng timestamps, bước hiện tại và estimated completion chỉ khi có dữ liệu.

### 5.5. Một state machine hữu ích

```mermaid
stateDiagram-v2
    [*] --> QUEUED: accepted + persisted
    QUEUED --> RUNNING: worker claims
    RUNNING --> WAITING_RETRY: retryable failure
    WAITING_RETRY --> QUEUED: backoff elapsed
    RUNNING --> SUCCEEDED: committed result
    RUNNING --> FAILED: permanent error
    RUNNING --> UNKNOWN: ambiguous partner outcome
    UNKNOWN --> RUNNING: reconciliation confirms safe retry
    UNKNOWN --> SUCCEEDED: result found
    UNKNOWN --> FAILED: definitive failure
    QUEUED --> CANCELLED: cancel before execution
    WAITING_RETRY --> CANCELLED: cancel before attempt
    RUNNING --> CANCEL_REQUESTED: caller asks cancellation
    CANCEL_REQUESTED --> CANCELLED: safe stop confirmed
    CANCEL_REQUESTED --> SUCCEEDED: side effect already committed
    QUEUED --> EXPIRED: queue deadline elapsed
    WAITING_RETRY --> EXPIRED: job deadline elapsed
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
```

Đây là **một thiết kế**, không phải chuẩn HTTP bắt buộc. Với mỗi cạnh chuyển trạng thái, phải xác định atomic update, quyền transition, idempotency và người/worker nào được phép thực hiện. Có thể thêm `WAITING_CALLBACK`, `COMPENSATING` hoặc `PARTIAL_SUCCESS` khi nghiệp vụ cần.

**Không biến mọi timeout thành FAILED.** Nếu POST có side effect có thể đã được Partner thực thi, trạng thái phù hợp có thể là `UNKNOWN` hoặc `WAITING_RECONCILIATION`. Trạng thái này cần cách đi tới kết thúc; không để job kẹt vô hạn mà không có alarm/recovery.

## 6. Idempotency: phần cốt lõi của nhận lệnh bất đồng bộ

Giả sử caller gửi `POST /fulfillment-jobs` và server tạo job J1, nhưng response 202 bị mất. Caller retry cùng request. Nếu không có idempotency, server có thể tạo J2 và cuối cùng Partner tạo hai batches.

### 6.1. Định nghĩa idempotency key theo phạm vi

```text
idempotency_identity =
    (tenant_id, authenticated_principal_or_client,
     operation_type, idempotency_key)
```

Không nhất thiết mọi hệ thống cần principal là một phần khóa; phải thiết kế để **key không bị dùng nhầm giữa tenant hoặc loại operation** và xác thực hợp lệ. Cần lưu `request_fingerprint` từ nội dung nghiệp vụ đã canonicalize để biết một key có bị tái sử dụng với payload khác.

Quy tắc:

1. **Key mới + payload hợp lệ:** tạo job một lần và lưu mapping.
2. **Cùng key + cùng payload trong retention window:** trả lại cùng jobId/kết quả acceptance theo contract.
3. **Cùng key + payload khác:** trả `409 Conflict` hoặc lỗi hợp đồng đã định nghĩa; **không đổi công việc cũ**.
4. **Key hết retention:** xác định rõ có thể coi là request mới không; đừng để caller tin key sẽ được giữ mãi.
5. **Cùng intent ở tầng Partner:** dùng một partner idempotency key ổn định, không tạo UUID mới cho mỗi retry attempt.

```mermaid
sequenceDiagram
    participant C as Caller
    participant A as Order API
    participant DB as Job database
    C->>A: POST + Idempotency-Key K
    A->>DB: INSERT (tenant, K, fingerprint, J1)
    DB-->>A: COMMIT
    Note over C,A: Response 202 bị mất
    C->>A: Retry POST + same K + same payload
    A->>DB: Lookup (tenant, K)
    DB-->>A: J1 đã tồn tại
    A-->>C: 202 + Location /jobs/J1
```

### 6.2. Đừng dựa vào SELECT-then-INSERT không khóa

Hai requests đồng thời có thể cùng quan sát “key chưa tồn tại” rồi đều tạo job. Bảo đảm bằng database **unique constraint** trên khóa idempotency phù hợp, giao dịch và xử lý unique conflict: đọc bản ghi chiến thắng rồi so sánh fingerprint.

```sql
CREATE TABLE integration_jobs (
    job_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    operation_type TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_fingerprint TEXT NOT NULL,
    state TEXT NOT NULL,
    payload_ciphertext BYTEA,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ,
    job_deadline_at TIMESTAMPTZ,
    lease_owner TEXT,
    lease_version BIGINT NOT NULL DEFAULT 0,
    lease_expires_at TIMESTAMPTZ,
    row_version BIGINT NOT NULL DEFAULT 0,
    result_reference TEXT,
    remote_operation_id TEXT,
    safe_error_code TEXT,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    UNIQUE (tenant_id, operation_type, idempotency_key)
);
```

`payload_ciphertext` chỉ minh họa trường lưu yêu cầu đã được bảo vệ. Với dữ liệu nhạy cảm, không đưa raw credentials/PII vào queue message; có thể lưu reference đến dữ liệu được mã hóa và phân quyền chặt. Nếu key được phân biệt theo caller, cần bổ sung scope đó vào unique constraint và query.

### 6.3. Idempotency của API nhận job khác với idempotency của Partner

Client gửi cùng key K khiến API trả lại J1, nhưng worker J1 vẫn có thể chạy lại hai lần do message redelivery hoặc crash. Cần **hai tầng**:

- **Ingress idempotency:** không tạo nhiều local jobs cho cùng intent.
- **External side-effect idempotency:** không tạo nhiều batches/payments/shipments ở Partner cho cùng local job.

Nếu Partner không hỗ trợ idempotency key, cần operation lookup/reconciliation hoặc một business reference duy nhất được Partner enforce. Không thể cam kết exactly-once side effect từ phía client chỉ bằng một database lock trong Order Service.

## 7. Ghi job bền vững trước khi trả accepted

### 7.1. Anti-pattern: fire-and-forget trong HTTP controller

```java
@PostMapping("/shipments")
ResponseEntity<Void> create(@RequestBody ShipmentInput input) {
    CompletableFuture.runAsync(() -> partnerClient.create(input));
    return ResponseEntity.accepted().build();
}
```

Vấn đề:

- Request đã trả 202 nhưng JVM có thể chết ngay sau đó; job mất.
- Không có job ID/status/retry/dedup.
- Thread pool có thể đầy hoặc rejected mà caller không biết.
- Security context, tenant và token của request có thể mất/sai khi chạy trên thread khác.
- Exception trong future có thể không được theo dõi.
- Caller không biết thất bại hay đã tạo side effect ở Partner.

`@Async`, `CompletableFuture` hoặc `subscribe()` thủ công không phải một durable job system. Chúng có thể được dùng **bên trong worker/job execution** khi có lifecycle và persistent state, nhưng không thay được job table/queue.

### 7.2. Hai chiến lược durability thông dụng

**A. Database table làm queue:** trong một transaction, ghi job `QUEUED`; workers dùng claim/lease để lấy job. Phù hợp khối lượng vừa, giao dịch chặt và vận hành đơn giản, nhưng cần tránh scan/lock contention và xây retries/dead-letter/metrics.

**B. Database + transactional outbox + message broker:** trong cùng transaction ghi job và outbox event; dispatcher phát event ra broker; workers xử lý. Phù hợp khi nhiều consumers cần event hoặc throughput cao, nhưng phải chấp nhận at-least-once delivery, idempotent consumers và monitor outbox lag.

**Không có transaction phân tán tự động giữa database và broker.** Nếu code làm `database INSERT` rồi `broker.publish` mà không outbox, broker có thể fail sau DB commit; job kẹt không ai xử lý. Nếu publish trước DB commit, worker có thể nhận message mà chưa tìm thấy job.

### 7.3. Transactional outbox minh họa

```sql
CREATE TABLE job_outbox (
    event_id UUID PRIMARY KEY,
    job_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    published_at TIMESTAMPTZ
);

BEGIN;

INSERT INTO integration_jobs (
    job_id, tenant_id, operation_type, idempotency_key,
    request_fingerprint, state, payload_ciphertext,
    created_at, updated_at
) VALUES (
    :jobId, :tenantId, :operationType, :idempotencyKey,
    :fingerprint, 'QUEUED', :encryptedPayload,
    NOW(), NOW()
);

INSERT INTO job_outbox (
    event_id, job_id, event_type, payload, created_at
) VALUES (
    :eventId, :jobId, 'JOB_QUEUED',
    jsonb_build_object('jobId', :jobId), NOW()
);

COMMIT;
```

Outbox dispatcher đọc các records chưa publish, gửi broker và đánh dấu published. Khi dispatcher crash giữa publish và update, message có thể phát **hai lần**. Worker phải idempotent, claim job có điều kiện và không lặp side effect ngoài. Broker message chỉ nên chứa `jobId`/tenant reference cần thiết; payload thật lấy từ store có bảo vệ.

### 7.4. Trả 202 chỉ sau commit

```text
Validate + authorize
    -> insert job and outbox trong một transaction
    -> commit success
    -> HTTP 202 Accepted

Nếu commit thất bại:
    -> 5xx/503 hoặc status lỗi phù hợp
    -> KHÔNG nói "accepted"
```

Nếu network response 202 bị mất sau commit, ingress idempotency cho phép caller retry để nhận lại cùng job. Đây là lý do nên coi acceptance là một operation **có trạng thái bền vững**, không phải side effect nằm ngoài transaction.


## 8. Worker nhận việc: lease, retry và chuyển trạng thái phải có điều kiện

Hàng đợi thường có ngữ nghĩa **at-least-once**: một message có thể được giao lại nếu consumer crash trước khi ack hoặc broker visibility timeout hết. Ngay cả khi broker quảng bá tính năng “exactly-once” trong phạm vi giao dịch nội bộ, HTTP POST tới Partner vẫn là side effect ngoài giao dịch đó.

Worker nên triển khai:

1. **Claim** job bằng trạng thái/lease có điều kiện thay vì đọc bản ghi rồi chạy mà không khóa.
2. **Re-check** job còn QUEUED/RETRYABLE, deadline chưa hết, không có cancel request.
3. **Chuyển sang RUNNING** và ghi attempt number, lease owner, fencing token, attempt deadline.
4. **Gọi Partner** với request ID/idempotency key ổn định đã lưu cho job.
5. **Phân loại response**: success, business rejection, retryable transport, ambiguous outcome.
6. **Persist kết quả** bằng compare-and-set theo job version/lease token.
7. **Ack message** sau khi trạng thái bền vững được cập nhật hoặc sau khi đã sắp lịch retry.
8. Nếu worker crash, lease hết hạn; một worker khác có thể claim lại và tiếp tục bằng **idempotency/reconciliation**, không đơn giản gửi lệnh mới không kiểm soát.

### 8.1. Vì sao cần lease và fencing token?

Giả sử worker W1 claim job J1, gọi Partner rất lâu rồi bị tạm dừng do stop-the-world pause hoặc network partition. Lease hết hạn, W2 claim lại và bắt đầu xử lý. W1 tỉnh dậy và cố ghi status SAU W2.

Nếu không có version/fencing check, W1 có thể ghi một kết quả cũ đè lên state mới.

```text
J1: state=RUNNING, leaseVersion=7, owner=W1
W1 bị treo > lease TTL
W2 claim: state=RUNNING, leaseVersion=8, owner=W2
W1 trở lại, UPDATE ... WHERE leaseVersion=7 -> 0 rows
W1 phải dừng; không overwrite kết quả của W2
```

Một update có điều kiện:

```sql
UPDATE integration_jobs
SET state = 'SUCCEEDED',
    result_reference = :resultRef,
    updated_at = NOW(),
    row_version = row_version + 1
WHERE job_id = :jobId
  AND state = 'RUNNING'
  AND lease_owner = :workerId
  AND lease_version = :expectedLeaseVersion;
```

Nếu update ảnh hưởng **0 rows**, worker đã mất quyền ghi hoặc job đổi trạng thái. Nó không được đánh dấu job complete bằng một lệnh khác thiếu điều kiện.

**Fencing ở local database không ngăn side effect đã chạy tại Partner.** Để tránh Partner thực thi hai lần, vẫn cần Partner idempotency key, unique business reference hoặc reconciliation.

### 8.2. Queue không thể vô hạn

Các giới hạn phải có:

- Tối đa bao nhiêu jobs **được accept mỗi phút** theo user/tenant/operation?
- Tối đa bao nhiêu jobs đang QUEUED và bao nhiêu GB payload trong storage?
- Tối đa bao nhiêu workers/concurrent Partner calls đang RUNNING?
- Tối đa bao nhiêu attempts, retry delay, tổng job age và deadline?
- Job nào được ưu tiên và có nguy cơ starve tenant khác?
- Khi quá tải, trả `429 Too Many Requests` hoặc `503 Service Unavailable` theo contract thay vì 202 nhưng không thể phục vụ?
- Dead-letter/failed jobs được giữ trong bao lâu, ai được phép replay?

Một hệ thống trả 202 cho mọi request trong lúc queue tăng vô hạn **không phải một dịch vụ async đáng tin cậy**. Admission control là một phần của hợp đồng.

### 8.3. Trường hợp không cần broker ngoài

Với throughput vừa phải và service có database mạnh, job table + worker polling với claim có điều kiện đôi khi đủ. Một mẫu PostgreSQL có thể dùng `FOR UPDATE SKIP LOCKED` trong transaction ngắn để chọn các jobs sẵn sàng, nhưng phải hiểu semantics DB và isolation level; không giữ transaction DB mở trong suốt HTTP call dài.

Sau khi claim, commit trạng thái RUNNING/lease, **rồi mới** gọi Partner ngoài transaction. Không giữ row lock trong vài phút chỉ để chờ remote HTTP response.

## 9. HTTP client trong worker vẫn cần timeout và deadline

Việc chuyển sang xử lý nền không làm HTTP client được phép chờ vô hạn. Worker vẫn chịu:

- Connect/TLS/read timeout cho từng attempt.
- Deadline tổng cho **một attempt**, deadline cho toàn job và budget cho retry.
- Per-upstream connection pool, acquire timeout và giới hạn concurrency.
- Rate limit và `Retry-After`.
- Circuit breaker/bulkhead khi đối tác mất ổn định.
- Cancellation và graceful shutdown.
- Đóng response body và release connection trên mọi nhánh.
- Authentication renewal đúng credential scope.

### 9.1. Cấu hình RestClient minh họa

Spring RestClient có thể sử dụng request factory phù hợp với transport. Với Spring Framework 6.x, một ví dụ dùng `JdkClientHttpRequestFactory` và JDK `HttpClient`:

```java
import java.net.http.HttpClient;
import java.time.Duration;

import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient jdkClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

JdkClientHttpRequestFactory requestFactory =
        new JdkClientHttpRequestFactory(jdkClient);
requestFactory.setReadTimeout(Duration.ofSeconds(5));

RestClient partnerClient = RestClient.builder()
        .baseUrl("https://partner.example.net")
        .requestFactory(requestFactory)
        .build();
```

Đây chỉ là **ví dụ timeout**, chưa bao gồm cấu hình TLS, certificate trust, pool tuning, mTLS, token provider, observability và scheduler. Cần xác nhận transport, phiên bản Spring và semantics read timeout trong dependency đang dùng.

**Đừng suy ra `setReadTimeout(5s)` giới hạn toàn bộ job ở 5 giây.** Read timeout có thể áp cho giai đoạn chờ/đọc theo request factory; tổng một chuỗi attempts, retries và xử lý body có thể kéo dài hơn. Dùng deadline tổng tường minh và cơ chế hủy tương ứng.

### 9.2. Phân loại lỗi remote command

| Kết quả gọi Partner | Trạng thái local phù hợp | Hành động |
|---|---|---|
| `201` + partnerBatchId và body hợp lệ | `SUCCEEDED` | Persist result và hoàn tất |
| `202` + remoteOperationId | `WAITING_FOR_PARTNER` | Persist remote ID, poll hoặc chờ callback |
| `400` validation error xác định | `FAILED` | Trả business error đã sanitize |
| `401` token hết hạn | Chưa kết luận job failed | Refresh đúng identity nếu flow hỗ trợ; replay chỉ theo idempotency policy |
| `403` thiếu quyền | `FAILED` hoặc cần can thiệp | Không thử token khác/người dùng khác để vượt quyền |
| `409` idempotent duplicate kèm result reference | Theo contract | Lookup result; có thể coi success nếu cùng intent |
| `429` rate limit | `WAITING_RETRY` | Backoff/Retry-After, deadline/budget |
| `503` từ Partner | `WAITING_RETRY` hoặc `UNKNOWN` | Kiểm tra khả năng side effect đã commit trước retry |
| Connect timeout trước khi gửi | Thường retryable có điều kiện | Không mặc định response mất sau khi gửi |
| Read timeout/reset sau khi gửi POST | `UNKNOWN` | Lookup/reconcile trước khi gửi lệnh tạo lần nữa |
| JSON response decode lỗi sau HTTP 2xx | `UNKNOWN`/contract error | Server có thể đã thực hiện side effect, cần status lookup |
| Caller cancel khi Partner đang xử lý | `CANCEL_REQUESTED` | Không coi local cancellation là Partner đã rollback |

Các mapping trên là **hướng dẫn lựa chọn**, không phải luật HTTP chung. Hợp đồng đối tác có thể định nghĩa `409` là lỗi nghiệp vụ thật, hoặc `503` chỉ phát trước khi xử lý; client phải dựa trên contract và telemetry thay vì đoán.

### 9.3. Không retry mù quáng một lệnh có side effect

```mermaid
sequenceDiagram
    participant W as Worker
    participant P as Partner
    participant DB as Job store
    W->>P: POST /batches + Idempotency-Key K
    P->>P: Commit batch-333
    Note over W,P: Response 201 bị mất
    W->>DB: Mark outcome UNKNOWN
    W->>P: GET /batches/by-request-key/K
    P-->>W: batch-333 đã tồn tại
    W->>DB: Mark SUCCEEDED + batch-333
```

Nếu Partner không có idempotency key hoặc status lookup, worker **không thể an toàn bảo đảm exactly-once** bằng timeout/retry đơn thuần. Cần quy trình đối soát thủ công, business reference duy nhất hoặc thay đổi hợp đồng tích hợp.

### 9.4. Backoff có giới hạn

Một chính sách minh họa:

```text
maxAttempts = 5
baseDelay = 1 second
maxDelay = 30 seconds
fullJitter = random(0, min(maxDelay, baseDelay * 2^attempt))
jobDeadline = acceptedAt + 10 minutes
```

Trước mỗi attempt:

- Nếu đến hạn job deadline: không bắt đầu call mới; chuyển trạng thái theo policy.
- Nếu lỗi permanent: không retry.
- Nếu circuit breaker open hoặc Partner 429: chờ có giới hạn/sắp lịch lại, không giữ thread ngủ.
- Nếu side-effect outcome ambiguous: reconcile trước retry.
- Nếu retry được phép: dùng **cùng** Partner idempotency key và payload/intent bất biến.

Jitter giảm retry đồng loạt nhưng không thay thế global retry budget. Nếu API, SDK, queue và gateway mỗi tầng retry 3 lần, lượng calls tới Partner có thể bị nhân lên rất lớn.

## 10. Spring Boot: API chấp nhận job và trả status

Đoạn sau minh họa hợp đồng phía controller. Các thành phần `JobService`, `AuthenticatedScope` và persistence do ứng dụng triển khai theo transaction/authorization đã mô tả. Không copy một controller rồi coi hệ thống đã có queue bền vững.

```java
package com.example.integration.jobs;

import java.net.URI;
import java.time.Instant;
import java.util.List;

import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

record FulfillmentRequest(
        List<String> orderIds,
        String shippingMethod
) {}

record AcceptedJob(
        String id,
        String status,
        Instant acceptedAt
) {}

record JobStatusView(
        String id,
        String status,
        Instant acceptedAt,
        Instant updatedAt,
        String resultReference,
        String safeErrorCode
) {}

record AuthenticatedScope(String principalId, String tenantId) {}

interface JobService {
    AcceptedJob accept(
            AuthenticatedScope scope,
            String idempotencyKey,
            FulfillmentRequest input);

    JobStatusView getVisibleJob(
            AuthenticatedScope scope, String jobId);

    // Đặt CANCEL_REQUESTED hoặc CANCELLED theo state machine.
    JobStatusView requestCancellation(
            AuthenticatedScope scope, String jobId);
}

interface CallerScopeProvider {
    // Phải tạo từ identity đã authenticate và quyền tenant đã xác minh.
    AuthenticatedScope currentVerifiedScope();
}

@RestController
@RequestMapping("/api/v1/fulfillment-jobs")
public class FulfillmentJobController {

    private final JobService jobs;
    private final CallerScopeProvider scopes;

    public FulfillmentJobController(
            JobService jobs, CallerScopeProvider scopes) {
        this.jobs = jobs;
        this.scopes = scopes;
    }

    @PostMapping
    public ResponseEntity<AcceptedJob> submit(
            @RequestHeader("Idempotency-Key") String key,
            @RequestBody FulfillmentRequest input) {

        AuthenticatedScope scope = scopes.currentVerifiedScope();
        AcceptedJob job = jobs.accept(scope, key, input);

        URI location = URI.create(
                "/api/v1/fulfillment-jobs/" + job.id());

        return ResponseEntity.accepted()
                .location(location)
                .header(HttpHeaders.RETRY_AFTER, "3")
                .contentType(MediaType.APPLICATION_JSON)
                .body(job);
    }

    @GetMapping("/{jobId}")
    public ResponseEntity<JobStatusView> get(
            @PathVariable String jobId) {

        AuthenticatedScope scope = scopes.currentVerifiedScope();
        JobStatusView job = jobs.getVisibleJob(scope, jobId);

        return ResponseEntity.ok()
                .cacheControl(org.springframework.http.CacheControl.noStore())
                .body(job);
    }

    @PostMapping("/{jobId}/cancellation")
    public ResponseEntity<JobStatusView> requestCancellation(
            @PathVariable String jobId) {

        AuthenticatedScope scope = scopes.currentVerifiedScope();
        JobStatusView result =
                jobs.requestCancellation(scope, jobId);

        return ResponseEntity.accepted().body(result);
    }
}
```

**Ranh giới của code minh họa:**

- `JobService.accept` phải validate request, chỉ lấy tenant từ authenticated scope, tạo idempotency fingerprint và **commit job + outbox trước khi trả về**.
- Bắt buộc có unique key/idempotency transaction; không có trong controller vì thuộc repository/service layer.
- DTO cần Bean Validation (ví dụ orderIds không rỗng, số lượng tối đa, ID format, shippingMethod trong allowlist), rate limit và request body size cap.
- `CallerScopeProvider` không được tạo danh tính từ headers `X-Tenant-ID` hoặc `X-User-ID` chưa được xác minh.
- `getVisibleJob` phải kiểm tra chủ sở hữu/principal/tenant; không chỉ dựa vào việc biết `jobId`.
- `Idempotency-Key` phải được giới hạn độ dài/ký tự và phạm vi retention; cùng key khác payload phải trả conflict.
- Error handling nên map validation → 400/422, unauthorized → 401, forbidden → 403, idempotency conflict → 409, capacity exceeded → 429/503, persistence failure → 5xx. Không tự trả 202 khi insert thất bại.
- API status response nên có `Cache-Control: no-store` và policy redaction. Có thể bổ sung cho POST response.
- Cancellation endpoint **chỉ là yêu cầu hủy**, không tự chứng minh remote side effect bị rollback.
- Với resource thật đã được tạo, `resultReference` nên trỏ tới API resource an toàn sau khi kiểm tra quyền. Không trả secret URL dài hạn hoặc raw Partner response.

### 10.1. Tách service layer khỏi transport

`JobService` nên chịu trách nhiệm:

- Xác định operation type và tenant scope.
- Tạo/tra idempotency mapping.
- Lưu immutable command đã validate.
- Thực hiện transaction job/outbox.
- Trả existing job cho replay cùng intent.
- Đọc status theo ownership.
- Chuyển trạng thái hủy theo state machine.

HTTP controller chỉ chuyển request/response. Worker khác thread/process sẽ lấy immutable command **từ job store** chứ không dựa vào `HttpServletRequest`, `SecurityContextHolder` của request đã kết thúc hoặc Reactor Context đã bị dispose.

### 10.2. Status polling bằng RestClient

Một Java client khác có thể gửi command và poll status:

```java
public record JobStateResponse(
        String id, String status, String resultReference) {}

JobStateResponse readJob(RestClient client, String jobId) {
    return client.get()
            .uri("/api/v1/fulfillment-jobs/{id}", jobId)
            .retrieve()
            .body(JobStateResponse.class);
}
```

Một vòng poll thực tế cần:

1. Biết URL của job từ `Location` sau khi POST accepted.
2. Giới hạn deadline tổng của caller; không block vô hạn.
3. Tôn trọng `Retry-After` nếu server phát và policy cho phép.
4. Áp backoff/jitter hoặc conditional GET/ETag nếu được hỗ trợ.
5. Kiểm tra cả HTTP status lẫn **business job state**.
6. Dừng khi SUCCEEDED/FAILED/CANCELLED/EXPIRED hoặc hết caller deadline.
7. Nếu poll bị 429/503, không tự kết luận job FAILED.
8. Không dùng lại token/cursor của tenant khác.

Một client library có thể cung cấp cả hai APIs: `submitJob()` trả operation handle ngay và `awaitResult(deadline)` tùy chọn cho caller chấp nhận chờ, thay vì ép mọi caller giữ HTTP request.

## 11. Worker gọi Partner: tách HTTP outcome với job outcome

Ví dụ pseudo-production skeleton xử lý một job đã claim. Các interfaces mô phỏng state persistence và lookup, còn code minh họa cách phân loại lỗi; nó **không** thay thế durable claiming, transaction hoặc reconciliation mà phần trước yêu cầu.

```java
import org.springframework.http.HttpStatusCode;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

record ClaimedJob(
        String id,
        String tenantId,
        String partnerIdempotencyKey,
        Object validatedCommand,
        long leaseVersion) {}

record PartnerResult(String batchId) {}

interface JobStateStore {
    void succeeded(ClaimedJob job, String batchId);
    void permanentlyFailed(ClaimedJob job, String reasonCode);
    void scheduleRetry(ClaimedJob job, String reasonCode);
    void needsReconciliation(ClaimedJob job, String reasonCode);
}

public final class FulfillmentWorker {

    private final RestClient partner;
    private final JobStateStore states;

    public FulfillmentWorker(
            RestClient partner, JobStateStore states) {
        this.partner = partner;
        this.states = states;
    }

    public void process(ClaimedJob job) {
        try {
            PartnerResult result = partner.post()
                    .uri("/api/v1/batches")
                    .header("Idempotency-Key",
                            job.partnerIdempotencyKey())
                    .body(job.validatedCommand())
                    .retrieve()
                    .body(PartnerResult.class);

            if (result == null || result.batchId() == null
                    || result.batchId().isBlank()) {
                states.needsReconciliation(
                        job, "INVALID_SUCCESS_RESPONSE");
                return;
            }

            states.succeeded(job, result.batchId());

        } catch (RestClientResponseException error) {
            HttpStatusCode status = error.getStatusCode();

            if (status.value() == 429) {
                states.scheduleRetry(job, "RATE_LIMITED");
            } else if (status.is4xxClientError()) {
                // 409/401/403 có thể cần logic riêng theo partner contract.
                states.permanentlyFailed(job, "PARTNER_4XX");
            } else {
                // 5xx sau side-effectful POST có thể ambiguous.
                states.needsReconciliation(
                        job, "REMOTE_OUTCOME_UNCERTAIN");
            }

        } catch (ResourceAccessException error) {
            // Transport timeout/reset có thể xảy ra sau khi POST đã được xử lý.
            states.needsReconciliation(
                    job, "TRANSPORT_OUTCOME_UNCERTAIN");
        }
    }
}
```

**Các việc bắt buộc trước khi triển khai production:**

- `JobStateStore` phải cập nhật bằng transaction, state/leaseVersion compare-and-set. Snippet không chứa implementation.
- `ClaimedJob` chỉ được tạo sau khi worker claim job còn deadline và quyền tương ứng; không tin một queue message chứa command tự nhận là hợp lệ.
- Tạo access token theo đúng service principal/tenant/registration tại thời điểm call. Không lưu raw refresh token hoặc token user cũ trong job payload.
- Cân nhắc trả HTTP 202 từ Partner: đoạn ví dụ chỉ hiểu body PartnerResult; nếu Partner trả remoteOperationId, phải chuyển state WAITING_FOR_PARTNER và poll/callback, không đánh dấu succeeded.
- HTTP 429 nên tôn trọng Retry-After, retry budget và deadline; 401/403/409 cần protocol-specific handling và security/credential policy.
- Phải phân loại HTTP 2xx khác nhau và validate response shape, result identity/audience theo domain; 2xx nhưng response sai có thể là ambiguous outcome.
- Timeout, server error và status 409 có thể có hoặc không có side effect, tùy Partner; dùng reconciliation/partner idempotency để quyết định.
- Đóng/release response body trên mọi nhánh, cấu hình connect/read/acquire timeout, TLS, redirects và logging redaction.
- Không swallow unexpected runtime exceptions rồi ack message; worker supervisor phải retry/park/dead-letter theo policy.
- Không đặt retry tự động ở Spring client + worker + gateway mà không có tổng budget.
- Không log exception chứa raw HTTP body hoặc Authorization; log reason code và correlation ID đã sanitize.

### 11.1. Đừng giữ transaction database qua HTTP call

Một worker transaction kiểu:

```text
BEGIN;
SELECT job FOR UPDATE;
POST remote Partner (có thể mất 60 giây);
UPDATE job;
COMMIT;
```

có thể giữ row lock, DB connection và transaction context suốt network wait. Nếu partner timeout hoặc pod chết, DB chịu tải và contention.

Thay vào đó:

```text
Transaction A: claim job + lease/fencing, COMMIT
HTTP call bên ngoài database transaction
Transaction B: CAS update job result hoặc UNKNOWN/RETRY, COMMIT
```

Đây là lý do cần external idempotency và stale-worker protection thay vì giả định một DB transaction có thể bao toàn bộ distributed operation.

## 12. Reactive WebClient giúp sử dụng thread hiệu quả nhưng không tạo durability

Một Java WebFlux gateway có thể:

```java
Mono<PartnerResult> callPartner(
        WebClient client, Object command, String idempotencyKey) {
    return client.post()
            .uri("/api/v1/batches")
            .header("Idempotency-Key", idempotencyKey)
            .bodyValue(command)
            .retrieve()
            .bodyToMono(PartnerResult.class);
}
```

`Mono` mô tả một pipeline bất đồng bộ về execution, nhưng một HTTP handler trả `Mono<PartnerResult>` vẫn giữ caller đang chờ result. Nếu Partner mất 90 giây, browser vẫn phải đợi 90 giây trừ khi tầng HTTP trả response trước.

Đừng “chữa” bằng:

```java
// KHÔNG coi đây là durable async job.
callPartner(webClient, command, key).subscribe();
return Mono.just(ResponseEntity.accepted().build());
```

Khi controller kết thúc, subscriber được tạo thủ công không có durable job ID, checkpoint, broker ownership hoặc crash recovery. Exceptions và cancellation có thể bị bỏ qua; kết quả không có nơi truy vấn. **Reactive không đồng nghĩa background business workflow.**

Trong thiết kế nền đúng, worker có thể dùng WebClient để thực hiện job. Nhưng job đã tồn tại trong store, worker chủ động subscribe/await với lifecycle managed, giới hạn concurrency và cập nhật state bền vững.

### 12.1. Thread pool và scheduler cũng cần capacity planning

Nếu một async worker dùng blocking RestClient, mỗi concurrent HTTP call thường chiếm tài nguyên thread và pool connection. Cấu hình bounded executor/connection pool và limit. Nếu dùng WebClient nonblocking, có thể tiết kiệm threads cho network waiting nhưng vẫn phải giới hạn in-flight operations và memory, response buffers, queue age và Partner rate limit.

Không tạo unlimited tasks bằng `CompletableFuture.supplyAsync` vào common pool hoặc `Schedulers.boundedElastic()` rồi bỏ qua queue size. “Không block event loop” là cần thiết, nhưng **không tự giải quyết admission control**.

## 13. Cancellation: yêu cầu hủy không đồng nghĩa đã rollback

Người dùng có thể ấn “Hủy” sau khi tạo job. Cần định nghĩa:

| Trạng thái lúc nhận cancel | Khả năng xử lý |
|---|---|
| `QUEUED`, chưa worker nào claim | Có thể chuyển `CANCELLED` ngay nếu CAS thành công |
| `WAITING_RETRY`, chưa gửi attempt mới | Có thể ngăn attempt tiếp theo |
| `RUNNING` trước khi gửi remote command | Có thể yêu cầu worker stop; cần race handling |
| `RUNNING` đã gửi POST | Đóng client connection **không** đảm bảo Partner dừng xử lý |
| `WAITING_FOR_PARTNER` | Cần remote cancellation API và confirmation, nếu có |
| `SUCCEEDED` | Không thể gọi “cancel” nếu side effect đã commit; có thể phải tạo **compensating operation** riêng |
| `UNKNOWN` | Không biết đã commit hay chưa; phải reconcile trước khi quyết định rollback |

Một API hủy có thể nhận request rồi trả 202/200 tùy contract, nhưng **chỉ trả trạng thái CANCELLED khi có cơ sở chắc chắn** rằng job không còn hoặc không bao giờ tạo side effect cần xử lý.

Nếu hủy sau khi Partner đã tạo shipment, cần nghiệp vụ reverse/cancel shipment với idempotent operation khác; đó là **compensation**, không phải “hủy HTTP request”.

### 13.1. Deadline job cũng không nhất thiết là rollback

Khi job quá deadline:

- Nếu chưa gửi operation và có thể ngăn: EXPIRED/FAILED theo policy.
- Nếu remote operation đang chạy: UNKNOWN/WAITING_RECONCILIATION hoặc timeout-pending, không tự tuyên bố không có side effect.
- Nếu business có SLA hard deadline: gọi remote cancel API nếu có, chờ confirmation, hoặc compensation.
- Nếu không thể xác nhận: nêu tình trạng rõ để operator/user biết đang đối soát, không báo “thất bại an toàn” sai sự thật.

## 14. Thông báo kết quả: polling, SSE, webhook và callback

Trả 202 đặt ra câu hỏi: **Ai nhận biết job đã hoàn tất?**

| Cơ chế | Ưu điểm | Giới hạn |
|---|---|---|
| **Polling status resource** | Đơn giản, dễ retry, hoạt động qua nhiều mạng | Tạo load khi quá thường xuyên |
| **SSE (Server-Sent Events)** | Frontend nhận updates một chiều theo stream | Mất kết nối cần reconnect/replay; vẫn nên có GET status authoritative |
| **WebSocket** | Hai chiều, updates nhanh | Hạ tầng/callback lifecycle phức tạp hơn |
| **Webhook từ service tới service** | Push completion cho external consumer | Xác minh chữ ký, replay, delivery retries, network/firewall |
| **Message/event bus nội bộ** | Tốt cho các services chung hạ tầng | Requires consumer idempotency/retention/ordering |
| **Email/push notification** | Phù hợp tác vụ do người dùng khởi động | Không thay được nguồn trạng thái authoritative |

### 14.1. Polling đúng cách

Một vòng polling có thể dùng `Retry-After` gợi ý nhịp, thêm jitter, ngừng khi caller rời trang hoặc deadline hết và giảm tần suất với jobs chạy lâu. Nhưng job vẫn tiếp tục theo chính sách ngay cả khi UI không còn kết nối.

- Không polling mỗi 50 ms cho job dài 10 phút.
- Không dùng một lần GET timeout để kết luận job FAILED.
- Dùng `ETag`/`If-None-Match` hoặc long-poll khi API hỗ trợ để tránh tải lại payload không đổi.
- Đừng để result URL đã ký và token trong browser local storage lâu hơn cần thiết.
- Nếu UI reload, có thể tìm lại job qua user/tenant và idempotency/history theo policy.

### 14.2. Webhook cần authentication và idempotency

Với webhook Partner báo remote job đã hoàn tất:

1. Xác minh chữ ký HMAC hoặc mTLS/identity mechanism theo contract.
2. Kiểm tra timestamp/nonce để chống replay nếu provider hỗ trợ.
3. Mapping event tới đúng local job, remote operation ID và tenant.
4. Validate event ID/version để không xử lý một event hai lần.
5. Commit state transition trước khi trả ACK.
6. Nếu callback thất lạc, periodic poll/reconciliation vẫn tìm thấy outcome.
7. Không coi webhook payload là đã xác thực chỉ vì nó có `jobId` hoặc đến từ một địa chỉ IP dự đoán.

**Status resource trong database vẫn là nguồn sự thật** của local workflow. SSE và notification chỉ là kênh cập nhật; chúng có thể mất event và cần read-after-reconnect.

## 15. Bảo mật và phân tách tenant khi job chạy lâu

Một HTTP request đồng bộ thường mang `SecurityContext` trong vòng đời ngắn. Job nền có thể chạy sau hàng phút hoặc sau process restart, nên không nên lưu nguyên Servlet request, ThreadLocal, Reactor Context hoặc access token user trong message rồi hy vọng chúng còn hợp lệ.

### 15.1. Lưu những gì trong job?

```text
job_id
tenant_id
initiating_principal_reference
operation_type
validated_command_reference
idempotency_key + request_fingerprint
state + timestamps + deadline
attempt_count + next_attempt_at
lease_owner + lease_version
partner_operation_id (nếu có)
result_reference / safe_error_code
credential_grant_reference (nếu thực sự cần)
audit correlation reference
```

Không đưa **raw bearer access token, refresh token, session cookie, client secret hoặc full PII payload** vào queue message, log, metrics labels hoặc unencrypted job table. Các tham chiếu cần kiểm soát quyền truy cập và dữ liệu nhạy cảm có thể cần encryption at rest/KMS.

### 15.2. User delegation hay service identity?

Có hai trường hợp khác nhau:

**A. Service integration identity:** Order Service được phép gọi Partner với service token. Tại acceptance, phải xác minh user có quyền tạo fulfillment trong tenant tương ứng. Worker sau đó dùng service principal đúng audience/scope, giới hạn theo tenant và operation đã được ủy quyền. Đừng dùng token service quyền rộng để xử lý yêu cầu từ user chưa được authorize.

**B. Delegated user identity:** Partner yêu cầu token đại diện user. Job kéo dài có thể vượt access token TTL hoặc user logout. Cần OAuth authorized client/refresh policy an toàn, token store phân vùng theo principal/tenant/session, xác định khi nào reauthorize hoặc dừng, không lưu token ngắn hạn thô trong queue.

Không được “mượn” token của một user/session khác nếu token cũ hết hạn. Nếu user bị thu hồi quyền trong lúc job chờ, chính sách phải ghi rõ **quyền được chốt tại acceptance hay phải kiểm tra lại tại execution**. Với thao tác nhạy cảm, re-check trước side effect thường cần thiết.

### 15.3. GET job status là một endpoint có quyền

Một `jobId` khó đoán chưa phải authorization. `GET /jobs/{jobId}` phải xác minh subject/service được phép đọc job và tenant của job; cancellation/retry cũng cần authorization riêng. Nếu response chứa kết quả nhạy cảm, áp row-level/tenant-level controls và cache policy.

Webhook URL/callback target do caller cung cấp có thể tạo SSRF và data exfiltration. Chỉ cho phép đích theo allowlist/registration và xác thực callback, hoặc sử dụng một notification system mà ứng dụng kiểm soát. Không tự gửi Partner credentials tới địa chỉ tùy ý qua redirect.

### 15.4. Retention và quyền xóa dữ liệu

Lưu job payload/result dài ngày có thể vi phạm retention/data minimization. Cần tách:

- Retention của idempotency key.
- Retention của job metadata/status.
- Retention của result file hoặc report.
- Retention của logs/audit/traces.
- Quy tắc xóa theo tenant/user và quyền truy cập.
- Khả năng điều tra unknown outcome sau khi business data đã được xóa.

Không xóa idempotency mapping quá sớm khi callers vẫn có thể retry cùng request: có nguy cơ nhận một operation mới sau khi result cũ đã được tạo.

## 16. Sizing queue và capacity: trả 202 không tạo ra tài nguyên

Giả sử hệ thống nhận trung bình **3 jobs/giây**, mỗi job dùng một execution slot trung bình **20 giây**. Theo quy tắc Little's Law với hệ thống ổn định:

```text
expected running concurrency ≈ arrival_rate * average_execution_time
                             = 3 jobs/s * 20 s
                             = 60 concurrent jobs
```

Nếu Partner chỉ cho phép 20 concurrent calls, throughput tối đa lý tưởng khoảng `20 / 20s = 1 job/giây` trong điều kiện giả định. Arrival 3 jobs/giây nhưng capacity 1 job/giây nghĩa backlog tăng trung bình **2 jobs/giây** khi tải giữ nguyên. Trả 202 nhanh không làm vấn đề biến mất.

**Đây là mô hình gần đúng**, không thay thế load tests. Cần xét phân phối latency, retries, rate limit, fairness, database write capacity, queue delivery và nhiều job types.

### 16.1. Admission control theo backlog và deadline

Một acceptance policy có thể:

- Hạn chế đồng thời jobs theo tenant.
- Giới hạn queue depth, tổng job bytes và tuổi job.
- Không nhận jobs mới nếu dự kiến không thể hoàn tất trước deadline do backlog.
- Trả `429` cho tenant vượt quota hoặc `503` nếu toàn hệ thống quá tải theo contract.
- Dùng `Retry-After` giúp caller biết thời gian nên thử lại acceptance.
- Đưa job priority/weight và fair scheduling theo tenant.
- Điều chỉnh worker concurrency theo Partner limits và measured queue wait.

**Đừng dùng một infinite queue như cơ chế backpressure.** Queue phải có giới hạn và trạng thái overload quan sát được.

### 16.2. Phân biệt latency của job

```text
total completion latency =
    acceptance latency
    + queued wait
    + retries/backoff delay
    + actual processing time
    + remote polling/callback wait
    + final persistence/notification delay
```

Nếu completion SLO bị vi phạm, phải biết phần nào đang tăng. Chỉ quan sát `partner_http_duration` không cho biết hàng đợi bị backlog hay callback đến muộn.

## 17. Observability và vận hành

| Metric/event | Ý nghĩa |
|---|---|
| `job_accept_duration_seconds` | Thời gian authenticate/validate/commit job |
| `job_accept_total` theo outcome | Accepted, rejected, idempotency hit, overload |
| `job_queue_depth` | Số jobs QUEUED/WAITING_RETRY |
| `job_queue_age_seconds` | Tuổi job lâu nhất/percentiles |
| `job_running_count` | Worker concurrency hiện tại |
| `job_completion_duration_seconds` | Accepted → terminal state |
| `job_attempt_duration_seconds` | Latency một outbound attempt |
| `job_retry_total` | Retry theo nguyên nhân |
| `job_unknown_outcome_total` | Side-effect result chưa xác nhận |
| `job_reconciliation_duration_seconds` | Thời gian từ UNKNOWN đến xác nhận |
| `job_lease_expired_total` | Số lần worker mất lease |
| `job_dead_letter_total` | Jobs chuyển dead-letter/needs intervention |
| `job_cancellation_requested_total` | Nhu cầu hủy và kết quả xác nhận |
| `outbox_unpublished_age_seconds` | Outbox dispatcher đang chậm |
| `partner_http_429_total` và `5xx_total` | Đối tác quá tải/không ổn định |
| `partner_pool_pending` | Đợi connection pool |
| `job_terminal_state_total` | SUCCEEDED, FAILED, CANCELLED, EXPIRED |

Log theo `jobId`, operation type, tenant reference đã được kiểm soát, stage, attempt number, lease generation, correlation/trace ID, result reference an toàn và error category. Không log raw payload, token, client secret, PII hoặc full Partner response.

Metric labels nên có **cardinality thấp** (service, operation type, state, coarse error category). Không dùng raw jobId, userId, request fingerprint, access token hay arbitrary URL làm metric tags.

### 17.1. Alert phải phản ánh kết quả nghiệp vụ

Những cảnh báo hữu ích:

- API tiếp tục trả 202 nhưng `outbox_unpublished_age` tăng.
- `job_queue_age` tiến gần deadline.
- p99 completion latency vượt SLO dù p99 acceptance vẫn thấp.
- Tỷ lệ `UNKNOWN` tăng và reconciliation lag kéo dài.
- Lease expirations tăng: worker bị crash, freeze hoặc Partner call quá dài.
- 429/503 từ Partner và retries tăng đồng thời.
- Dead-letter không được xử lý trong thời gian cam kết.
- Job SUCCEEDED nhưng không có result reference hợp lệ.
- Một tenant chiếm phần lớn worker slots và tenants khác bị starvation.

Không đánh giá thành công chỉ dựa trên HTTP 202 hoặc message ack.

## 18. Kiểm thử bất thường: không chỉ “worker chạy đúng ở happy path”

### 18.1. Test accepted-but-process-crashed

1. Gửi POST với idempotency key K.
2. Server commit job/outbox và trả 202 với J1.
3. Kill API process ngay sau response, trước khi publish queue.
4. Khởi động lại API/dispatcher.
5. Verify outbox còn event, worker xử lý J1.
6. Poll J1 ra SUCCEEDED/FAILED theo outcome thật.
7. Retry POST với K phải trả cùng J1, không tạo J2.

Nếu job mất sau bước 3, thiết kế acceptance chưa bền vững.

### 18.2. Test timeout sau side effect của Partner

1. Mock Partner nhận POST K, commit batch B1.
2. Fault injector cắt kết nối trước khi trả `201`.
3. Worker phải đánh dấu UNKNOWN hoặc lookup theo K.
4. Mock status lookup trả B1.
5. Job chuyển SUCCEEDED với B1.
6. Verify **chỉ một batch được tạo**, dù network response mất.

Nếu Partner không hỗ trợ lookup/idempotency, test phải xác nhận job đi vào NEEDS_INTERVENTION/UNKNOWN, không POST lại vô hạn. Không thể chứng minh exactly-once side effect bằng fake retry logic nếu contract Partner không hỗ trợ.

### 18.3. Test duplicate queue delivery

- Publish cùng jobId hai lần.
- Hai workers cùng cố claim.
- Chỉ một lease/version hợp lệ tại một thời điểm.
- Worker thua claim không gọi Partner.
- Nếu lease holder chết sau side effect, worker tiếp theo dùng idempotency/reconciliation.
- CAS update bởi leaseVersion cũ phải ảnh hưởng 0 rows.
- Final state không bị overwritten và không tạo duplicate result.

### 18.4. Test 202 response bị mất

- API commit J1.
- Drop HTTP response trước khi caller nhận Location.
- Caller retry cùng K và **cùng fingerprint**.
- API trả J1.
- Caller retry cùng K nhưng payload khác phải trả conflict.
- Two concurrent POST với cùng K chỉ tạo một job record nhờ unique constraint.

### 18.5. Test hủy job đang chạy

- Khi job còn QUEUED: cancel thành công, worker không gửi Partner POST.
- Khi job đã gửi Partner POST: cancel trả CANCEL_REQUESTED, không tuyên bố rollback.
- Partner trả success sau cancel: job có thể SUCCEEDED hoặc compensation theo chính sách.
- Cancellation khi worker đang retry/backoff: không bắt đầu attempt mới nếu state đã chuyển.
- Caller HTTP disconnect khi POST acceptance đang commit: idempotency vẫn cho phép caller tra lại job.

### 18.6. Ma trận integration tests

| Kịch bản | Kỳ vọng |
|---|---|
| Partner p99 vượt UX budget | API trả 202 sau durable acceptance, không giữ caller chờ Partner |
| Job store không ghi được | Không trả 202 sai sự thật |
| Queue broker outage sau commit | Outbox vẫn giữ event và publish lại khi hồi phục |
| Publisher crash sau publish trước mark | Duplicate message được worker xử lý idempotent |
| Worker crash trước remote call | Lease expire, worker mới claim và tiếp tục |
| Worker crash sau remote side effect | Reconcile bằng provider key, không tạo duplicate |
| Hai workers claim cùng job | CAS/lease/fencing ngăn xử lý đồng thời trái phép |
| Partner trả 429 | Schedule retry có giới hạn và Retry-After |
| Partner trả 503 sau POST | Xem xét ambiguous outcome trước khi retry |
| Partner trả 400 invalid payload | Permanent failure, không spam retry |
| Partner trả 401 token expired | Đúng refresh flow; không mượn token user khác |
| Partner trả 202 remote operation | Lưu remoteOperationId, poll/callback tới terminal |
| Response 200 nhưng JSON invalid | Không mặc định job succeeded; reconcile |
| GET job trả HTTP 200 body status RUNNING | UI không coi là hoàn tất |
| Caller retry POST cùng key/payload | Trả cùng job, không duplicate |
| Caller retry cùng key khác payload | 409 Conflict hoặc lỗi đã quy định |
| Payload chứa tenant khác | Reject theo authorization, không tạo job |
| GET job của tenant khác | 403/404 theo policy, không tiết lộ result |
| Browser đóng tab | Job vẫn tồn tại và xử lý theo policy |
| Caller cancel sau side effect | Không giả vờ đã rollback |
| Job quá deadline khi chưa bắt đầu | EXPIRED, không gọi Partner |
| Queue đầy | 429/503 admission rejection, không 202 vô hạn |
| Job result hết retention | API xử lý 404/410 theo contract, không trả dữ liệu cũ |
| Webhook bị replay hoặc giả mạo | Reject/dedup, không ghi đè terminal result |
| Retry budget vượt | Park/dead-letter/reconciliation, không lặp mãi |
| HTTP response body mở sau lỗi | Release connection, pool không cạn |
| Partner service bị circuit open | Retry/reschedule có backoff, không làm toàn bộ worker block |

### 18.7. Load test đo cả acceptance lẫn completion

Một load test có giá trị cần đo:

- p50/p95/p99 của acceptance response.
- End-to-end completion percentiles, kể cả jobs failed/expired và unknown.
- Queue depth, oldest job age và throughput thực.
- Số Partner calls per job, retry amplification.
- RAM, CPU, DB locks/connections, broker lag, HTTP client pool pending.
- Số lần backlog và capacity vượt giới hạn được hệ thống từ chối đúng.
- Fairness giữa tenants và công việc priority khác nhau.

**Một bảng acceptance p99 100 ms không nói được job hoàn thành kịp SLA.** Nếu job mãi nằm QUEUED, giao diện chỉ “nhanh hơn” ở việc thông báo đang xử lý.

## 19. Bài thực hành: Fulfillment batch vượt ngân sách 3 giây

**Bối cảnh:** Order Service phục vụ nhân viên tạo shipment cho 20–500 orders. Partner API có latency p50 1 giây, p95 8 giây, p99 40 giây; đôi khi HTTP read timeout xảy ra sau khi Partner đã ghi batch. UI có UX wait budget 3 giây. Hệ thống chạy ba pods, cần hoạt động khi một pod restart và chịu được đối tác 429/503.

Hãy thực hiện:

1. Lập latency budget (ingress, validation, DB commit, response) và chỉ ra vì sao không thể chờ đồng bộ Partner trong 3 giây ở p95/p99.
2. Viết API `POST /fulfillment-jobs` nhận idempotency key, kiểm tra JWT/user/tenant, validate order IDs và giới hạn request size.
3. Lưu job `QUEUED` + outbox event **trong cùng transaction**; chỉ trả `202 + Location` sau commit.
4. Viết `GET /fulfillment-jobs/{id}` cho polling, kiểm tra owner/tenant, phân biệt HTTP 200 với business status SUCCEEDED/FAILED.
5. Thiết kế job state machine có QUEUED, RUNNING, WAITING_RETRY, WAITING_FOR_PARTNER, UNKNOWN, SUCCEEDED, FAILED, CANCEL_REQUESTED/CANCELLED.
6. Thêm unique constraint idempotency; cùng key/same payload trả cùng job; khác payload báo conflict.
7. Worker claim bằng lease/version, gọi Partner theo đúng token scope, không giữ DB transaction mở qua remote HTTP.
8. Dùng Partner idempotency key ổn định và status lookup theo key; xử lý timeout sau remote commit bằng UNKNOWN → reconciliation.
9. Đặt connect/read/attempt timeout, job deadline, maxAttempts và exponential backoff với jitter; tuân Partner rate limit.
10. Giới hạn queue depth, worker concurrency và quota tenant; khi quá tải, từ chối acceptance đúng thay vì đẩy queue vô hạn.
11. Cung cấp `POST /jobs/{id}/cancellation` với semantics “request cancellation”, không tuyên bố rollback remote transaction.
12. Cho UI poll với backoff hoặc SSE, và cho user xem trạng thái sau khi reload trang.
13. Bảo vệ payload và credentials trong job store, log/metrics; không đưa refresh token vào queue.
14. Viết integration tests cho mất response 202, crash giữa DB/broker, duplicate message, timeout sau side effect, lease mất hạn, 429/503, cancellation và cross-tenant access.
15. Theo dõi completion SLO và queue age, không chỉ acceptance latency.

**Tiêu chí đạt:** UI có phản hồi trong budget nhờ durable acceptance; API không mất job khi pod restart; retry không tạo duplicate side effect khi Partner có idempotency contract; kết quả không rõ được reconcile; queue có giới hạn và status đáng tin; authorization của tenant/job và bảo mật credentials luôn được áp dụng.

## 20. Những sai lầm thường gặp

- **“Request chậm thì tăng read timeout lên vài phút.”** Có thể vượt UX/proxy budget và giữ tài nguyên lâu.
- **“Spring WebClient là reactive nên user không phải chờ.”** Reactive không đổi thời điểm HTTP response được trả.
- **“@Async và CompletableFuture là đủ để trả 202.”** Work trong RAM có thể mất khi pod crash.
- **“202 nghĩa Partner đã thành công.”** 202 chỉ biểu thị accepted để xử lý; terminal status nằm ở job.
- **“GET job trả HTTP 200 nghĩa job SUCCEEDED.”** HTTP success của status lookup khác business state.
- **“Có queue nên không cần giới hạn concurrency.”** Queue vô hạn chỉ dời điểm quá tải sang storage và backlog.
- **“Publish broker sau DB INSERT là atomic.”** Không có distributed transaction tự động; cần outbox hoặc cơ chế tương đương.
- **“Outbox bảo đảm publish exactly once.”** Dispatcher có thể phát lại; consumer cần idempotency.
- **“Idempotency ở POST nhận job đủ chống mọi duplicate.”** Worker redelivery và remote side effect cần idempotency/reconciliation riêng.
- **“SELECT kiểm tra key trước khi INSERT tránh tạo hai jobs.”** Race giữa requests; cần unique constraint và transaction.
- **“Timeout nghĩa Partner chưa xử lý.”** Server có thể đã commit trước khi response mất.
- **“HTTP 503 luôn có thể retry POST ngay.”** Side effect có thể đã xảy ra, tùy Partner contract.
- **“Mỗi retry tạo một Idempotency-Key mới.”** Làm mất khả năng dedup cho cùng intent.
- **“Worker giữ DB row lock suốt remote call.”** Dễ chiếm DB connection/locks khi Partner chậm.
- **“Lease chỉ cần expiresAt.”** Worker cũ có thể ghi đè; cần CAS/fencing/version.
- **“Cancel HTTP exchange là rollback business operation.”** Không bảo đảm remote side effect bị hủy.
- **“Job deadline tự chứng minh giao dịch chưa tạo.”** Deadline hết có thể đi kèm ambiguous remote outcome.
- **“Job lưu raw user access token đủ cho vài giờ.”** Token hết hạn, có thể bị revoke và rất nhạy cảm; cần credential lifecycle an toàn.
- **“Job ID bí mật nên ai có ID cũng được xem.”** Phải enforce tenant/principal authorization.
- **“Webhook đã gửi nên không cần status lookup.”** Webhook có thể thất lạc hoặc replay; cần reconciliation.
- **“p99 HTTP 202 thấp chứng minh nghiệp vụ nhanh.”** Completion latency và backlog mới phản ánh thời gian có kết quả.
- **“Client timeout sau POST thì retry từ UI ngay.”** Có thể tạo nhiều jobs/remote side effects; dùng idempotency và status lookup.
- **“Đóng tab/browser là job đã bị hủy.”** Job durable phải có lifecycle tách khỏi connection frontend.

## 21. Tổng kết và câu hỏi tự kiểm tra

**Ghi nhớ:** Chuyển từ lời gọi HTTP đồng bộ sang xử lý nền là quyết định dựa trên **business wait budget, tail latency, độ biến thiên thời gian xử lý, bản chất side effect và khả năng phục hồi**. Xử lý nền đúng nghĩa cần acceptance bền vững, job identity, idempotency, status resource, state machine, worker claim/lease, retries có giới hạn, deadline, quan sát completion và chính sách đối với outcome không xác định. Nó không thể được thay bằng việc tăng timeout hoặc gọi `subscribe()`/`@Async` rồi trả 202.

Một API nhanh trả 202 chỉ có giá trị nếu hệ thống có thể thực hiện/đối soát công việc sau đó, có thể giải thích với người dùng job đang ở đâu và không thực thi trùng side effect. Khi caller ngừng chờ, **business operation có thể vẫn đang chạy**; đây là lý do idempotency, cancellation semantics và reconciliation phải được thiết kế từ đầu.

**Tự kiểm tra:**

1. Vì sao HTTP read timeout 2 giây và UX wait budget 3 giây không chứng minh Partner đã dừng sau 3 giây?
2. Trường hợp nào giữ call đồng bộ là hợp lý dù có WebClient nonblocking?
3. Vì sao p95/p99 quan trọng hơn trung bình khi chọn kiến trúc sync/async?
4. `202 Accepted` khác `201 Created` như thế nào trong hợp đồng một job resource?
5. Tại sao `GET /jobs/J1` trả 200 vẫn có thể có body `status: FAILED`?
6. Nếu API trả 202 rồi pod crash trước khi job được persist, thiết kế sai ở đâu?
7. Transactional outbox xử lý gap DB ↔ broker thế nào, và vì sao worker vẫn phải idempotent?
8. Vì sao cần idempotency cả ở ingress POST và ở Partner side effect?
9. Một Partner POST timeout sau khi gửi body; khi nào được retry và khi nào phải reconcile?
10. Vì sao DB lease/row version không tự ngăn remote duplicate side effect?
11. Nếu user bấm cancel sau khi Partner đã commit shipment, server có được báo CANCELLED ngay không?
12. WebClient `Mono` và `@Async` khác durable background job ở chỗ nào?
13. Hệ thống nhận 3 jobs/giây, mỗi job trung bình 20 giây: cần khoảng bao nhiêu execution slots trong điều kiện ổn định? Khi chỉ có 20 slots, backlog thay đổi ra sao?
14. Vì sao không nên lưu raw OAuth token, session cookie và toàn bộ PII trong queue message?
15. Nên đo những gì ngoài HTTP acceptance p99 để biết công việc thực sự hoàn thành đúng SLA?
