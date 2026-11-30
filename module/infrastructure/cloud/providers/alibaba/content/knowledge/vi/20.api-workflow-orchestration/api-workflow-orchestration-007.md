# Event delivery, retry và xử lý đích nhận bị lỗi trên Alibaba Cloud

## 1. Bối cảnh: sự kiện đã được nhận nhưng quy trình chưa thành công

Một nền tảng học tập sử dụng **Spring Boot** trên **ECS, Container Service for Kubernetes (ACK)** hoặc **Serverless App Engine (SAE)**. Khi học viên nộp bài, ứng dụng ghi kết quả ở **ApsaraDB RDS**, phát sự kiện `AssignmentSubmitted` qua **EventBridge**, rồi định tuyến tới **Function Compute (FC)** để tạo thông báo, **Simple Message Queue (SMQ, trước đây MNS)** cho tác vụ bất đồng bộ hoặc một **HTTP API** của dịch vụ chấm điểm.

Vào giờ thi, hàng chục nghìn học viên cùng nộp bài. API đã ghi RDS, EventBridge chấp nhận sự kiện nhưng đích nhận bị `HTTP 503`, timeout hoặc function crash. EventBridge có thể retry; trong khi đó service chấm điểm **đã commit RDS rồi chết trước ACK**. Lúc này:

- Sự kiện có thể được **giao nhiều lần** dù chỉ có một lần nộp bài.
- Retry dồn vào đích đang quá tải làm outage kéo dài.
- Một payload sai schema có thể thất bại vô hạn về mặt logic, dù retry hàng trăm lần.
- Nếu **cho phép bỏ qua lỗi** mà không cấu hình DLQ, sự kiện có thể **bị loại sau khi hết retry**.
- Nếu **không cho phép bỏ qua lỗi**, EventStream có thể **dừng xử lý** khiến backlog tăng.
- EventBridge giao thành công vào một **hàng đợi**, nhưng consumer xử lý sai sau đó vẫn là lỗi nghiệp vụ.
- Không có trace, idempotency và runbook replay thì rất khó chứng minh không mất/trùng dữ liệu.

Bài nằm trong chương **API và điều phối ứng dụng** của module **CLOUD_PROVIDERS_ALIBABA**. Module hướng dẫn xây dựng và vận hành ứng dụng Alibaba Cloud từ tài khoản/RAM, VPC/ECS/OSS/RDS tới container, serverless, tích hợp sự kiện; bài này tập trung vào **event delivery, retry, recovery, bảo mật, giám sát và chi phí**.

### 1.1. Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt **publish accepted**, **event matched**, **delivered**, **consumer processed** và **business committed**.
2. Giải thích **at-least-once delivery** và tại sao **idempotent consumer** là yêu cầu thiết kế.
3. Chọn EventBridge **event bus/rule/target**, **EventStream**, **CloudFlow** hoặc **SMQ** theo nhu cầu.
4. Đọc chính xác **backoff/exponential decay retry**, **fault tolerance allowed/prohibited**, **DLQ**.
5. Phân loại lỗi transient/permanent/throttling/timeout/permission/poison event và đưa ra hành động phù hợp.
6. Thiết kế Spring Boot/FC handler báo lỗi đúng theo hợp đồng target.
7. Dùng **business event ID, DB unique constraints, transactional outbox**, DLQ/replay có kiểm soát.
8. Theo dõi EventBridge **Event Trace, matched/unmatched events, delivery successes/failures, downstream latency**.
9. Biết dùng **CloudFlow Retry/Catch** cho orchestration nhiều bước và compensation.
10. Chạy các bài thực hành positive/negative tests, fault injection, replay/rollback an toàn.

### 1.2. Phạm vi và điều kiện

- Tên topic/queue, ID, host, tài khoản trong bài là **dữ liệu giả**, không phải tài nguyên thực đã được tạo.
- Con số sản phẩm lấy theo tài liệu đến **29/11/2026**; cần xác minh theo **region, edition, event source/target type, API version và console hiện thời**.
- Retry **EventBridge event rule**, **EventStream**, **CloudFlow** và **SMQ consumer** không phải một policy duy nhất.
- Một số YAML dùng để mô tả *policy design*; phải nhận ra chúng **không phải API payload**.
- Không chạy fault injection trên production nếu chưa có ngân sách, tải trần, quyền và rollback được phê duyệt.

## 2. Năm mức “thành công” của một sự kiện

### 2.1. Source transaction khác broker ACK và business completion

~~~mermaid
sequenceDiagram
    participant U as Student
    participant API as Submission API
    participant DB as RDS
    participant EB as EventBridge
    participant FC as Function Compute
    participant OUT as Notification DB
    U->>API: POST /submissions
    API->>DB: Commit submission + outbox
    DB-->>API: Commit OK
    API-->>U: 202 Accepted with submissionId
    Note over API,EB: Outbox publisher sends committed event
    API->>EB: PutEvents AssignmentSubmitted
    EB-->>API: Publish accepted
    EB->>FC: Route & deliver event
    FC->>OUT: Idempotent write notification
    OUT-->>FC: DB commit
    FC-->>EB: Target success
~~~

| Mốc | Có nghĩa | Không chứng minh |
| --- | --- | --- |
| RDS commit | Submission và outbox bền vững trong transaction nguồn | EventBridge đã nhận |
| `PutEvents` accepted | EventBridge chấp nhận event trên bus | Rule đã match, target đã nhận |
| Rule matched | Event thỏa event pattern | Target hoạt động hoặc có quyền |
| Target delivered | EventBridge nhận tín hiệu thành công từ target | Queue consumer đã commit nghiệp vụ |
| Business committed | Hiệu ứng tại nguồn dữ liệu thẩm quyền được lưu | Các lần thử/trùng ở dịch vụ khác không tồn tại |

**Không dùng một metric “publish success” để kết luận toàn bộ hệ thống đã xử lý nghiệp vụ thành công.**

### 2.2. At-least-once và ambiguous outcome

EventBridge có thể đẩy sự kiện **ít nhất một lần**; duplicate xảy ra khi response/ACK mất:

- **True failure:** target chết trước commit, retry giúp xử lý lại.
- **False failure:** target đã commit nhưng response timeout; EventBridge retry tạo lần giao thứ hai.

Đích không thể biết chắc lần trước đã commit chỉ dựa vào số lần attempt. Phải lưu **processed event ID cùng transaction nghiệp vụ** hoặc dùng cơ chế tương đương.

### 2.3. Thứ tự đến không đồng nghĩa thứ tự phát

~~~text
E1: AssignmentSubmitted(submission=101, version=1)
E2: AssignmentCancelled(submission=101, version=2)

Retry of E1 can arrive after E2.
~~~

Nếu dùng `UPDATE submission SET status = ...` vô điều kiện, event cũ có thể ghi đè trạng thái mới. Sử dụng **aggregate version/optimistic locking**, conditional transition hoặc ordered partition/queue khi phù hợp. **Fault tolerance prohibited** chỉ giới hạn việc tiếp tục xử lý **của đúng EventStream task**, không bảo đảm ordering toàn hệ thống đa targets.

### 2.4. Các loại ID

| ID | Vai trò |
| --- | --- |
| `event.id` | Dò EventBridge envelope và trace |
| `data.eventId` | **Business event ID** ổn định qua publish/retry/replay |
| `data.submissionId` | Định danh aggregate |
| `data.version` | Version xử lý theo aggregate |
| `correlationId`/`traceId` | Ghép logs và request journeys |
| `consumerName` | Chia riêng dedup scope cho các consumer pipelines |

Nếu replay từ DLQ tạo một EventBridge envelope ID mới, **không thay đổi business eventId** để consumer vẫn phát hiện trùng. Khóa dedup thường là `(consumerName,eventId)`, không chỉ `event.id` nếu envelope thay đổi.

## 3. Chọn EventBridge event bus, EventStream, SMQ hoặc CloudFlow

### 3.1. Event Bus và Event Rules

**EventBridge event bus** nhận custom/cloud service events và định tuyến bằng **event rules** đến FC, HTTP(S) API, SMQ/MNS, RocketMQ, hoặc event bus khác. Phù hợp:

- Fan-out sự kiện `AssignmentSubmitted` sang chấm điểm, notification, analytics.
- Routing theo `source`, `type`, `subject`, hoặc nội dung `data`.
- Tách ứng dụng gửi khỏi ứng dụng nhận, cho phép triển khai độc lập.
- Event tracing và đo delivery success/fail theo rule.

Theo **Manage event rules** cập nhật 11/03/2026, một rule tối đa **5 targets** và targets nằm cùng region với rule. **Một sự kiện có thể giao thành công tới FC nhưng thất bại ở HTTP target khác**; cần giám sát per target.

### 3.2. EventStream (Message Integration)

**EventStream** là task chuyển dữ liệu giữa một nguồn và một đích, thường kéo/đẩy liên tục. Chính sách theo tài liệu:

- **Backoff retry** và **exponential decay retry**.
- **Fault tolerance allowed**: hết retry, gửi **DLQ nếu cấu hình** hoặc loại bỏ event rồi tiếp tục.
- **Fault tolerance prohibited**: hết retry, **dừng xử lý** và task có thể trở về trạng thái `Ready`.
- **Unrecoverable config error**: task có thể chuyển `Start Failed`/`Startup Failed`, không phải việc tăng retry sẽ chữa được.

**Trạng thái `Ready` ở đây là trạng thái EventStream task**, không phải HTTP 200 hay event bus đã dừng theo cùng cách.

### 3.3. SMQ/MNS queue

Khi EventBridge giao sự kiện vào **SMQ queue**, EventBridge có thể nhận thành công ngay khi queue chấp nhận message. Sau đó:

1. Consumer `ReceiveMessage`.
2. Worker xử lý business side effects.
3. Sau khi thành công, worker `DeleteMessage` đúng receipt handle.
4. Nếu chưa xóa trước **visibility timeout**, message có thể xuất hiện lại.
5. Khi vượt **max receive count**, có thể chuyển sang SMQ DLQ theo queue policy.

**SMQ consumer retry bằng visibility/redelivery khác EventBridge delivery retry tới queue.** Tài liệu SMQ ngày 20/06/2026 còn nêu retention ở DLQ **không reset từ đầu** khi message chuyển từ source queue; xem lifetime/retention trước khi dựa vào DLQ để giữ chứng cứ.

### 3.4. CloudFlow (Serverless Workflow)

CloudFlow phù hợp khi xử lý **nhiều bước có trạng thái, nhánh, timeout, retry/catch và compensation**:

~~~text
Validate Submission
  → Check Plagiarism
  → Grade
  → Persist Result
  → Notify Student
~~~

CloudFlow **Retry/Catch** điều khiển lỗi của Task/Parallel/Map states. Nếu business cần bù trừ (ví dụ thu hồi reservation sau khi bước sau thất bại), thiết kế **Saga/compensating actions** có ghi nhận transaction states. CloudFlow **không tự biến nhiều RDS/OSS/HTTP calls thành một distributed ACID transaction**.

### 3.5. Ma trận chọn dịch vụ

| Nhu cầu | Thành phần | Guardrail |
| --- | --- | --- |
| Một event fan-out nhiều recipients | EventBridge Bus/Rule | Event pattern, per-target retry, tracing |
| Chuyển liên tục source → target | EventStream | Retry/fault tolerance, DLQ, task status |
| Worker đọc có backlog và ACK riêng | SMQ/RocketMQ/Kafka | Visibility/offset, dedup, consumer capacity |
| Quy trình nhiều bước, bù trừ khi lỗi | CloudFlow | Retry/Catch, timeouts, business compensation |
| HTTP endpoint thực thi nghiệp vụ | API Gateway/SAE/FC + EventBridge target | AuthN, response contract, idempotency |
| Guarantee event phát sau RDS commit | Transactional outbox | Background publisher, durable state, unique ID |

**Không sản phẩm nào tự cho exactly-once end-to-end business effects** khi tác động lên nhiều hệ thống khác nhau.
## 4. Event envelope, event rule và những sự kiện không được giao

### 4.1. Thiết kế event theo phiên bản

Một custom event minh họa của nền tảng học:

~~~json
{
  "id": "6c88376b-6bc0-4bce-9e54-2f7a14d8e921",
  "source": "learning.submission-api",
  "type": "AssignmentSubmitted",
  "subject": "submission/sub-20261129-101",
  "time": "2026-11-29T05:20:00Z",
  "datacontenttype": "application/json",
  "data": {
    "eventId": "evt-sub-20261129-101",
    "tenantId": "school-demo",
    "submissionId": "sub-20261129-101",
    "assignmentId": "assn-204",
    "version": 1
  }
}
~~~

Đây là **CloudEvents-style educational envelope**. Trước khi gửi API, đối chiếu chính xác schema/field constraints của EventBridge event source và SDK mà bạn chọn. **Không đưa PII hoặc file PDF lớn** vào event; lưu file qua **OSS** với identity/quyền truy cập riêng, event chỉ chứa opaque reference.

### 4.2. Unmatched events không phải target delivery errors

Ví dụ filter của rule:

~~~json
{
  "source": ["learning.submission-api"],
  "type": ["AssignmentSubmitted"]
}
~~~

Nếu producer phát `type=AssignmentSubmit`, event vẫn có thể **được bus nhận** nhưng không match:

- **Không có target delivery attempt**.
- Retry của target không tự chạy.
- DLQ gắn với failed target không tự chứa event unmatched.
- Phải theo dõi **Matched events / Unmatched events** và kiểm tra event pattern.
- Contract testing phải kiểm tra event `source`, `type`, `subject` và version.

**Một rule “catch all” dùng để audit** có thể giúp phát hiện drift, nhưng phải xem privacy, duplicate delivery và billing trước khi bật.

### 4.3. Event transformation là một nguồn lỗi độc lập

EventBridge target có thể dùng parameter mapping/template để đổi body, header hoặc query. Ví dụ:

~~~text
Incoming data:
  data.eventId      = "evt-sub-101"
  data.submissionId = "sub-101"

Outgoing API contract:
  eventId           = "evt-sub-101"
  submissionId      = "sub-101"
~~~

Nếu template bỏ mất `eventId`, consumer không có dedup key. Nếu đổi `submissionId` thành string rỗng, API có thể trả `400` hoặc 200 nhưng xử lý sai. Phải:

1. Version hóa transform rule cùng schema.
2. Test fixture có fields missing/null, Unicode và dữ liệu tối đa cho phép.
3. Không đưa token/PII vào URL query vì thường bị log.
4. Đặt rule changes sau approval, trước production dùng staging.
5. Theo dõi **filter/transformation failures** riêng target delivery failures.

### 4.4. Quota EventBridge không phải target SLO

Theo trang **Limits** (10/03/2026), các giới hạn tham khảo:

| Resource | Giới hạn tài liệu | Hệ quả |
| --- | ---: | --- |
| Custom event buses/region | 50 | Tổ chức domain/tenant hợp lý |
| Rules/custom bus | 50 | Đừng tạo rule riêng mỗi học viên |
| Targets/rule | 5 | Fan-out có giới hạn |
| Custom bus throughput | 3.000 events/s | Kiểm tra burst/quota |
| Default bus throughput | 10.000 events/s | Không dùng làm nơi thay thế mọi custom bus |
| Event size | 256 KB | Payload lớn → OSS |
| Batch size (PutEvents) | 16 events | SDK batching trong quota |
| Total batch size | 1 MB | Body/protocol overhead cần tính |

Các mức **có thể thay đổi theo region/account/quota request**. Kiểm tra limits hiện tại, không dùng con số throughput để cam kết API p99 hoặc khả năng chịu lỗi downstream.

## 5. Phân loại lỗi đích nhận trước khi quyết định retry

### 5.1. Lỗi transient, permanent và ambiguous

| Lỗi | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **Transient network** | TCP reset, timeout ngắn, DNS jitter | Retry bounded với backoff |
| **Target throttling** | HTTP 429, FC concurrency exhausted | Backoff, giảm concurrency, tăng capacity nếu cần |
| **Server unavailable** | HTTP 502/503/504 | Retry, health check, circuit breaker |
| **Ambiguous timeout** | RDS commit xong nhưng HTTP response mất | **Idempotency** trước mọi retry |
| **Permanent malformed payload** | Invalid JSON, required field missing | Quarantine/repair, không retry mù |
| **AuthN/AuthZ** | HTTP 401/403, service role thiếu quyền | Sửa identity/permissions, kiểm toán |
| **Resource missing** | Queue/topic/function đã xóa | Khôi phục resource, cập nhật rule |
| **Business conflict** | Nộp bài đã hủy, version cũ | Conditional transition, no-op hoặc compensation |
| **Data layer transient** | RDS deadlock/lock wait | Retry transaction có giới hạn và jitter |
| **Poison event** | Event luôn gây exception | DLQ, classification, patch, replay |

Lưu ý: **429 là 4xx nhưng thường retryable sau backoff** ở client theo protocol; EventBridge có retry hay không phụ thuộc **target integration**. Không khẳng định mọi `4xx` đều bị bỏ và mọi `5xx` đều tự retry ở mọi connector.

### 5.2. HTTP status cần có ý nghĩa thật

Một Spring Boot handler trả:

~~~text
HTTP 200 OK
{"status":"queued"}
~~~

chỉ đồng nghĩa **accepted into durable next step** khi nó đã ghi message vào **queue/DB bền vững**. Nếu endpoint nhận rồi chỉ mở thread xử lý trong memory, crash sẽ mất việc trong khi EventBridge đã dừng delivery retry.

- Nếu xử lý đồng bộ thành công/commit, trả response success phù hợp.
- Nếu cần xử lý sau, **ghi hàng đợi bền vững** rồi mới ACK.
- Nếu commit thất bại, trả lỗi theo contract target để EventBridge nhận ra.
- Nếu nhận lỗi payload permanent, chọn policy quarantine hoặc HTTP outcome được tài liệu integration hỗ trợ — không nuốt lỗi chỉ để hết retry.
- Khi có timeout nhưng commit có thể đã xảy ra, rely on **event ID uniqueness**, không dựa vào retry count.

### 5.3. FC function phải throw để EventBridge nhận lỗi

Tài liệu **Route events to Function Compute** cập nhật 2026 ghi rằng để EventBridge retry khi FC target xử lý không thành công, **function phải throw exception**. Ví dụ pseudocode:

~~~text
try:
    validate(event)
    commit_idempotent_business_effect(event)
    return SUCCESS
catch TransientDatabaseError as e:
    record_metric("delivery_processing_failed")
    throw e
catch PermanentPayloadError as e:
    if durable_quarantine_succeeded:
        return ACCEPTED_QUARANTINED   # a deliberate business decision
    else:
        throw e
~~~

Nếu chỉ `return {"success":false}` mà FC runtime ghi nhận invocation success, EventBridge có thể không retry vì target đã ACK. Với **FC async invocation / API destination / custom HTTP gateway** phải kiểm tra hợp đồng response/error cụ thể; không giả định chúng hiểu exception giống nhau.

### 5.4. Thứ tự xử lý message lỗi

~~~mermaid
flowchart TD
    INPUT["Target receives event"] --> CHECK{"Schema / auth / version valid?"}
    CHECK -->|"No"| PERM["Quarantine / error classification"]
    CHECK -->|"Yes"| IDEM{"Already processed?"}
    IDEM -->|"Yes"| ACK["ACK success: no duplicate effect"]
    IDEM -->|"No"| TX["Begin atomic business transaction"]
    TX --> COMMIT{"DB commit successful?"}
    COMMIT -->|"Yes"| ACK
    COMMIT -->|"No transient"| RETRY["Throw / retryable failure"]
    COMMIT -->|"No permanent"| PERM
    PERM --> Q{"Quarantine durable?"}
    Q -->|"Yes"| ACK
    Q -->|"No"| RETRY
~~~

Không tự trả `200` với một sự kiện độc hại rồi bỏ đi nếu business yêu cầu lưu bằng chứng; phải có explicit **quarantine policy** và audit.

## 6. Retry: backoff, exponential decay và amplification

### 6.1. Retry policy chính thức cho EventStream/Message Integration

Theo tài liệu **EventBridge Retry policies and dead-letter queues** (11/03/2026) và **Message Integration** (25/08/2026):

| Policy | Retry tối đa | Khoảng cách | Tổng thời gian |
| --- | ---: | --- | --- |
| **Backoff Retry** | 3 | Ngẫu nhiên 10–20 giây mỗi lần | Vài chục giây, tùy thực thi |
| **Exponential Decay Retry** | 176 | Bắt đầu 1 giây, nhân đôi tới tối đa 512 giây | Tối đa 1 ngày |

**Backoff là mặc định trong tài liệu EventStream/Message Integration.** **CloudFlow** có Retry khác hoàn toàn: tự khai báo `MaxAttempts`, `IntervalSeconds`, `BackoffRate` theo state. **SMQ** dùng visibility timeout/receive retry. EventBridge **event rule target** cũng có Retry/Dead-letter options theo supported target; kiểm tra cấu hình hiện hành.

### 6.2. Exponential backoff có trần

~~~text
Attempt delay sequence (illustrative, EventStream Exponential Decay):
  1s, 2s, 4s, 8s, 16s, 32s, 64s, 128s, 256s, 512s, ...
  capped at 512s, overall retry window up to 24h.
~~~

Backoff giảm pressure cho hệ thống đang hồi phục. Nhưng khi 100.000 sự kiện cùng thất bại, **số attempts theo thời gian** vẫn rất lớn, đặc biệt nếu một loạt retries đồng bộ. Áp dụng thêm **concurrency caps, rate limiting, jitter và load shedding** ở những tầng kiểm soát được.

### 6.3. Retry amplification qua nhiều tầng

Giả sử:

- App producer retry publish 3 lần.
- EventBridge target có 3 retry **sau attempt đầu tiên**.
- Consumer gọi RDS/API có 3 attempts.

~~~text
Upper-bound illustration if retries are nested:
  3 publisher attempts × 4 target delivery attempts × 3 downstream tries
  = 36 downstream attempts
~~~

**36 là minh họa upper bound**, không phải bảo đảm Alibaba Cloud sẽ tạo 36 calls: thực tế tùy các tầng và conditions. Cần tính **retry budget end-to-end**, không mặc định tăng max attempts ở mọi chỗ là cải thiện reliability.

### 6.4. Java full jitter cho retry do ứng dụng sở hữu

~~~java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class RetryDelay {
    private RetryDelay() {}

    public static Duration fullJitter(int attempt) {
        int n = Math.max(0, Math.min(attempt, 10));
        long expMs = 250L * (1L << n);
        long capMs = Math.min(30_000L, expMs);
        return Duration.ofMillis(
            ThreadLocalRandom.current().nextLong(capMs + 1));
    }
}
~~~

Đoạn mã là **utility thuần Java 17** cho **application retry**, không phải cấu hình EventBridge retry policy. Đặt max attempts, deadline tổng và retryable exception types; cân nhắc `Retry-After` với HTTP 429/503 khi protocol/client hỗ trợ.

### 6.5. Event age là business SLO

Nếu thông báo nộp bài cần đến trong 30 giây, một chính sách retry kéo dài 1 ngày có thể giữ event để xử lý sau nhưng **không đáp ứng near-real-time SLO**. Tách:

- **Critical submission record:** lưu bền vững trong RDS và outbox.
- **Notification:** có thể retry/DLQ và trả thông báo chậm.
- **Grade finalized:** cần đúng dữ liệu/không lặp; xử lý versioning và alert.
- **Analytics telemetry:** có thể chấp nhận mất một số events theo policy, nhưng phải đo.

Không đánh giá mọi pipeline chỉ bằng số `delivered eventually`; cần **delivery age, business completion age, loss/duplicate indicators**.

## 7. Fault tolerance và DLQ: quyết định giữ hay bỏ event

### 7.1. Retry exhausted → hai con đường

~~~mermaid
flowchart TD
    E["Event delivery failed"] --> R["Apply configured Retry strategy"]
    R --> S{"Successful?"}
    S -->|"Yes"| OK["Mark delivery successful"]
    S -->|"No after exhausted"| F{"Fault tolerance policy"}
    F -->|"Allowed"| DL{"DLQ configured?"}
    DL -->|"Yes"| STORE["Send failed raw event to DLQ"]
    DL -->|"No"| LOSS["Event discarded"]
    F -->|"Prohibited"| BLOCK["Task blocks / state Ready"]
    BLOCK --> RESOLVE["Manual fix and resume task"]
    STORE --> REPLAY["Investigate, repair, controlled replay"]
~~~

Đây là cơ chế **EventStream/Message Integration** theo tài liệu. Khi dùng một **event rule target** hay **CloudFlow schedule**, các nhãn setting/trạng thái có thể khác; **không coi flowchart là generic engine state machine cho mọi sản phẩm**.

### 7.2. Fault tolerance allowed

- Ưu: event lỗi không chặn các events khác, throughput có thể tiếp tục.
- Hại: **không DLQ → mất cơ hội tự khôi phục** sau khi quá retry window.
- Khuyến nghị thực tiễn: với dữ liệu không được mất, **cấu hình DLQ trước khi chọn allowed** và có quy trình xử lý backlog.

**Allowed không có nghĩa “không mất dữ liệu”**. Phải xác minh DLQ tồn tại, IAM/service permission đúng, retention đủ dài, có alert và replay runbook.

### 7.3. Fault tolerance prohibited

- Event lỗi kéo dài làm **task block**, tránh bỏ qua những events quan trọng.
- Task có thể về `Ready` theo tài liệu EventStream, không còn xử lý tiếp.
- Cần owner được alert và khắc phục **root cause**, restart/resume theo docs.
- Đánh đổi: throughput giảm, backlog tăng, SLA phía sau có thể bị phá.

Chỉ chọn **Prohibited** khi thứ tự hoặc guarantee của đúng stream thực sự yêu cầu và business chấp nhận bị chặn; nó không thay thế durable audit và kiểm soát downstream.

### 7.4. Non-retryable configuration errors

Một lỗi như resource không tồn tại, wrong target configuration hoặc service-role invalid có thể là **non-retryable**; tài liệu EventStream mô tả trạng thái `Start Failed`/`Startup Failed` khi task không thể khởi chạy, **bất kể retry strategy**.

Quy trình:

1. Kiểm tra target endpoint/resource/ARN/region.
2. Kiểm tra RAM/service-linked role permissions.
3. Kiểm tra VPC route/DNS/SG nếu target API riêng.
4. Sửa configuration trong change window.
5. Re-run preflight/validation, resume theo đúng trạng thái.
6. Kiểm tra event backlog và delivery gap trước/sau phục hồi.

**Đừng chờ 176 retries sửa lỗi `AccessDenied` do RAM role chưa có quyền.**

### 7.5. DLQ không tự replay

DLQ là **nơi giữ failure evidence**, không tự:

- Phân loại lỗi permanent/transient.
- Thay schema payload sai.
- Bảo toàn thứ tự tổng thể khi replay.
- Bỏ duplicate business side effects.
- Bảo đảm retention không hết hạn.
- Gửi message lại nguồn sau khi target phục hồi.
- Chứng minh đã chấm điểm thành công.

Cần **DLQ consumer/replay worker** có scope quyền riêng, kiểm soát tốc độ, idempotency và audit.

### 7.6. DLQ targets được hỗ trợ

Tài liệu EventBridge **Retry policies and dead-letter queues** liệt kê đích DLQ như:

- **ApsaraMQ for RocketMQ**
- **Simple Message Queue (SMQ/MNS)**
- **ApsaraMQ for Kafka**
- **EventBridge event bus**

Khả năng từng loại phụ thuộc **EventStream/EventBridge integration và region**. Đừng coi một DLQ là “always available”: chính queue/topic hoặc permission target cũng có thể lỗi; phải có alert và thử delivery vào DLQ.

### 7.7. Một EventBridge DLQ và SMQ queue DLQ khác nhau

| DLQ ở đâu | Lỗi trước khi vào DLQ | Retry scope |
| --- | --- | --- |
| EventBridge target/stream DLQ | EventBridge không giao được sự kiện tới target | Delivery retry của EventBridge |
| SMQ queue DLQ | Worker nhận message nhưng không DeleteMessage/thất bại quá receive threshold | Queue visibility/redelivery |
| RocketMQ/Kafka consumer DLQ (nếu model hỗ trợ) | Consumer xử lý thất bại sau các lần delivery | Broker/consumer retry policy |
| Custom RDS quarantine table | Application phân loại payload/business permanent error | Application-owned logic |

**Không dùng cùng một dashboard DLQ size cho tất cả các tầng** rồi kết luận hệ thống không mất event. Cần biết sự kiện chết ở hop nào.

## 8. DLQ triage, quarantine và replay có kiểm soát

### 8.1. Phân biệt retry, quarantine và replay

**Retry** thử giao lại tự động khi lỗi tạm thời. **Quarantine** lưu riêng sự kiện cần điều tra, chưa an toàn để gửi lại. **Replay** chủ động giao lại sự kiện khi đã giải quyết nguyên nhân, có tốc độ giới hạn, idempotency và audit. **Có DLQ không có nghĩa event tự được replay.**

### 8.2. Metadata cần thu thập

~~~json
{
  "businessEventId": "evt-sub-101",
  "eventType": "AssignmentSubmitted",
  "schemaVersion": 1,
  "source": "learning.submission-api",
  "firstPublishedAt": "2026-11-29T05:20:00Z",
  "failedAt": "2026-11-29T05:21:08Z",
  "target": "grading-api",
  "failureCategory": "HTTP_503",
  "attemptCount": 4,
  "traceId": "trace-lab-101",
  "replayGeneration": 0,
  "payloadRef": "oss://lab-quarantine/evt-sub-101.json"
}
~~~

Đây là **schema kiểm toán do ứng dụng đề xuất**, không phải khẳng định EventBridge tự ghi mọi field trên vào DLQ. Tài liệu EventBridge mô tả việc lưu **raw failed event**; failureCategory/attemptCount có thể phải ghép từ **Event Trace/logs**. `oss://...` chỉ là ký hiệu tham khảo, không phải một object URL mở công khai.

### 8.3. Quy trình DLQ bảy bước

1. **Contain:** giảm traffic/lỗi, tạm dừng replay khi chưa rõ hậu quả.
2. **Classify:** network, throttling, invalid schema, IAM, missing resource hay business conflict.
3. **Preserve:** giữ original payload, trace, eventId, timestamps và checksum nếu cần.
4. **Repair:** khôi phục target, permissions, transform hoặc sửa schema với change review.
5. **Validate:** chạy canary replay với một vài events có dữ liệu giả hoặc được duyệt.
6. **Replay:** giới hạn rate/concurrency; giữ business eventId; theo dõi duplicates và p99.
7. **Reconcile:** so RDS authoritative records, remaining DLQ count, errors và business results.

**Không sửa raw payload mất dấu vết;** nếu cần sửa, tạo bản corrected có version mới và giữ hash/link original.

### 8.4. Replay giữ business ID, không nhất thiết giữ envelope ID

~~~text
Original:
  EventBridge envelope id = e-001
  data.eventId = evt-sub-101

Replayed:
  EventBridge envelope id = e-201
  data.eventId = evt-sub-101
  data.replayGeneration = 1

Consumer dedup key = (consumerName, data.eventId)
~~~

Nếu đổi business ID trong replay, handler sẽ tưởng là event mới và có thể chấm điểm/gửi email lần nữa.

### 8.5. Replay không chiếm toàn bộ năng lực target

Giả sử backlog DLQ là **120.000 events**, đích xử lý bền vững **200 events/s**, live traffic **150 events/s**:

~~~text
Total target safe throughput       = 200 events/s
Current live traffic               = 150 events/s
Theoretical leftover replay budget =  50 events/s
Minimum drain time                 = 120.000 / 50 = 2.400 s = 40 minutes
~~~

Chỉ là mô hình giả định. Để bảo vệ SLO, còn phải dự phòng burst, retry amplification, target p99, storage and quota. Nếu replay hơn 50/s, backlog mới có thể tăng thay vì giảm.

### 8.6. Trước khi xóa khỏi DLQ

- Đã xác minh target **business effect** trên RDS/authoritative store, không chỉ `PutEvents accepted`.
- Event ID gốc và corrected version được audit.
- Không còn side effects chưa xử lý (email/OSS/API ngoài).
- Có policy retention và approval.
- Không xóa ngay sau “replay sent” nếu consumer đích vẫn lỗi.

### 8.7. Poison event vs outage event

| Loại | Dấu hiệu | Xử lý |
| --- | --- | --- |
| Outage | Nhiều event types cùng bị 503/timeout | Sửa target, replay bounded |
| Poison | Một event ID/schema version luôn lỗi 400/parse | Quarantine, sửa contract |
| Permission | Một target lỗi 403, các target khác chạy | Sửa RAM/role, không retry mù |
| Business conflict | Version cũ hoặc duplicate transaction | Idempotent no-op/compensation |
| Expired event | Giao quá muộn so với nghiệp vụ | Manual disposition, giữ audit |

## 9. Idempotent consumer với RDS: chống xử lý trùng đúng tầng

### 9.1. Một event có thể được gửi lại sau khi commit

~~~mermaid
sequenceDiagram
    participant EB as EventBridge
    participant G as Grading Worker
    participant DB as RDS
    EB->>G: Deliver E1
    G->>DB: INSERT processed_event(E1) and grade
    DB-->>G: COMMIT
    Note over G,EB: Response lost: target timeout
    EB->>G: Retry E1
    G->>DB: INSERT processed_event(E1)
    DB-->>G: Duplicate key: already committed
    G-->>EB: ACK success without duplicate grade
~~~

### 9.2. SQL mẫu trên RDS MySQL

~~~sql
-- LAB only: database and table must be isolated from production.
CREATE TABLE processed_event (
    consumer_name VARCHAR(80) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB;

CREATE TABLE submission_grade (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    submission_id VARCHAR(100) NOT NULL,
    grade DECIMAL(6,2) NOT NULL,
    source_event_id VARCHAR(128) NOT NULL,
    UNIQUE KEY uk_submission_id (submission_id)
) ENGINE=InnoDB;
~~~

Phải ghi **processed_event và submission_grade trong cùng một transaction**. Nếu ghi dedup ledger trước rồi commit riêng, process crash trước ghi grade sẽ làm retry tưởng đã xử lý mà thực tế chưa có grade.

### 9.3. Spring Boot handler Java

Giả định Java 17, Spring Boot 3.x, Spring JDBC, `TransactionTemplate` và `JdbcTemplate` cùng transaction manager/DataSource:

~~~java
package com.example.learning.events;

import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class GradingEventHandler {
    private final JdbcTemplate jdbc;
    private final TransactionTemplate tx;

    public GradingEventHandler(JdbcTemplate jdbc, TransactionTemplate tx) {
        this.jdbc = jdbc;
        this.tx = tx;
    }

    public void handle(AssignmentSubmitted event) {
        validate(event);

        try {
            tx.executeWithoutResult(status -> {
                jdbc.update(
                    "INSERT INTO processed_event(consumer_name,event_id) " +
                    "VALUES (?,?)",
                    "grading-worker", event.eventId());

                // Dữ liệu bài tập: grade nhận từ event. Production phải
                // tính điểm, phân quyền và version validation độc lập.
                jdbc.update(
                    "INSERT INTO submission_grade(" +
                    "submission_id,grade,source_event_id) VALUES (?,?,?)",
                    event.submissionId(), event.grade(), event.eventId());
            });
        } catch (DuplicateKeyException duplicate) {
            Integer count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM processed_event " +
                "WHERE consumer_name=? AND event_id=?",
                Integer.class, "grading-worker", event.eventId());
            if (count != null && count == 1) {
                return; // Already processed, safe to ACK.
            }
            throw duplicate; // Other constraint failure, not duplicate event.
        }
    }

    private void validate(AssignmentSubmitted e) {
        if (e == null ||
            e.eventId() == null || e.eventId().isBlank() ||
            e.submissionId() == null || e.submissionId().isBlank() ||
            e.grade() == null) {
            throw new IllegalArgumentException("Invalid event schema");
        }
    }
}
~~~

~~~java
package com.example.learning.events;

import java.math.BigDecimal;

public record AssignmentSubmitted(
    String eventId,
    String submissionId,
    BigDecimal grade
) {}
~~~

**Giới hạn của ví dụ:** Quyền học viên/tenant và grade validity chưa được implement; chúng là bước bắt buộc trong production. Nếu grade bị unique constraint từ **một event khác**, ledger event mới rollback nên **không ACK nhầm là duplicate delivery**. Handler dựa trên RDS transactional uniqueness; cần kiểm thử race giữa hai worker và JDBC transaction semantics.

### 9.4. Business eventId khác aggregate version

~~~text
Delivery dedup key = (consumerName, eventId)
Business state key = (submissionId, aggregateVersion)
~~~

Hai event khác nhau (`Submitted(v1)` và `Cancelled(v2)`) phải giữ business ordering riêng. Có thể dùng optimistic locking:

~~~sql
-- SQL lab; bảng submission_state cần được tạo theo ứng dụng.
UPDATE submission_state
SET status='GRADED', version=version+1
WHERE submission_id=?
  AND version=?
  AND status='SUBMITTED';
~~~

Khi update 0 rows, đừng retry vô hạn: có thể version cũ, trạng thái đã chuyển hoặc dữ liệu thiếu. Phân loại business conflict.

### 9.5. Ngoài DB transaction, cần outbox/reconciliation

Ví dụ handler ghi RDS rồi gửi email:

~~~text
RDS grade committed
Email API accepted
Worker crashed before EventBridge ACK
Event redelivered
~~~

Transaction RDS không rollback được email đã gửi. Thiết kế **transactional outbox** cho `EmailRequested(eventId)`, sender riêng với idempotency key nếu provider hỗ trợ, hoặc reconciliation khi provider không có exactly-once contract. **Không tuyên bố "exactly-once email" chỉ nhờ Kafka producer idempotence hoặc RDS unique index.**

## 10. Transactional outbox: không làm mất event giữa RDS và EventBridge

### 10.1. Dual-write problem của producer

Nếu Spring Boot thực hiện hai bước độc lập:

~~~text
1. COMMIT submission vào RDS
2. Gọi EventBridge PutEvents
~~~

thì app có thể chết ngay sau bước 1. Submission đã lưu nhưng event không bao giờ được publish. Đảo thứ tự (publish trước RDS commit) cũng sai: consumer có thể xử lý event của transaction sau đó rollback.

**Transactional outbox** lưu submission và bản ghi sự kiện cần publish **trong cùng một RDS transaction**, sau đó worker riêng gửi EventBridge theo retry budget có giới hạn.

### 10.2. RDS MySQL outbox schema

~~~sql
-- LAB only.
CREATE TABLE submission (
    id VARCHAR(100) NOT NULL PRIMARY KEY,
    student_id VARCHAR(100) NOT NULL,
    status VARCHAR(30) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE event_outbox (
    event_id VARCHAR(128) NOT NULL PRIMARY KEY,
    aggregate_id VARCHAR(100) NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    payload_json JSON NOT NULL,
    state VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    attempt_count INT NOT NULL DEFAULT 0,
    next_attempt_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    published_at DATETIME(6) NULL,
    INDEX idx_outbox_pending (state, next_attempt_at, created_at)
) ENGINE=InnoDB;
~~~

### 10.3. Ghi transaction chung

~~~sql
START TRANSACTION;

INSERT INTO submission(id,student_id,status)
VALUES ('sub-101','student-demo','SUBMITTED');

INSERT INTO event_outbox(
    event_id, aggregate_id, event_type, payload_json, state)
VALUES (
    'evt-sub-101', 'sub-101', 'AssignmentSubmitted',
    JSON_OBJECT('eventId','evt-sub-101',
                'submissionId','sub-101','version',1),
    'PENDING'
);

COMMIT;
~~~

Sau COMMIT, dù app restart, worker có thể tìm lại hàng `PENDING`. **Không publish sự kiện bên ngoài transaction rồi cho rằng RDS + EventBridge là một distributed atomic commit**.

### 10.4. Outbox worker và retry

~~~mermaid
flowchart TD
    P["Outbox PENDING"] --> CLAIM["Claim row with lease/lock"]
    CLAIM --> SEND["PutEvents"]
    SEND --> OK{"Accepted?"}
    OK -->|"Yes"| DONE["Mark PUBLISHED, record event ID"]
    OK -->|"Temporary error"| RET["Attempt++, schedule next_attempt_at"]
    OK -->|"Permanent error"| FAIL["FAILED/quarantine with owner"]
    RET --> P
    SEND -. "Crash after accepted<br/>before PUBLISHED" .-> P
~~~

**Một event vẫn có thể được publish hai lần** khi EventBridge đã accept nhưng worker chết trước khi cập nhật `PUBLISHED`. Vì thế consumer idempotency là bắt buộc **ngay cả khi source đã dùng outbox**.

### 10.5. Multiple publishers phải claim an toàn

Khi chạy nhiều replicas trên ACK/SAE:

- Sử dụng `SELECT ... FOR UPDATE SKIP LOCKED` nếu RDS engine/version và isolation phù hợp, hoặc lease owner/expiry.
- Claim trong transaction ngắn, không giữ row lock trong toàn thời gian HTTP call dài.
- Giới hạn batch, worker concurrency và rate; không scan full table mỗi giây.
- Khi crash, lease hết hạn cho worker khác reclaim.
- Có maxAttempts/deadline và trạng thái `FAILED` để báo owner.
- Theo dõi `oldest_pending_age`, pending_count, publish error, successful publish rate.

Không tạo businessEventId mới cho cùng outbox row sau failure: điều đó phá dedup.

### 10.6. Xác minh PutEvents và partial failures

- Kiểm tra **HTTP status** và **response body/entries**, không chỉ network call completed.
- Với batch, chỉ đánh dấu `PUBLISHED` cho entries đã được accept.
- Lỗi `403 AccessDenied`/invalid bus phải sửa permission/resource; không retry vô hạn.
- Lỗi `5xx`/timeout có thể retry kèm backoff, nhưng outcome có thể ambiguous.
- Ưu tiên RAM role/temporary credentials cho cloud API, không hard-code AccessKey.
- Ghi error code/trace ID, không log secrets/PII.

Tài liệu EventBridge **Use SDK for Java to publish events** phân biệt 200 (accepted), lỗi 4xx cần sửa client/auth, 5xx có thể retry. **429 throttling** là trường hợp cần xem retry hint/rate limit; SDK và EventBridge API response schema phải được kiểm chứng theo phiên bản.

## 11. Spring Boot HTTP target: trả ACK đúng theo business contract

### 11.1. Controller mẫu

Giả định Java 17/Spring Boot 3.x, đã có `GradingEventHandler` ở mục 9. Đây là **handler logic**; production vẫn cần auth filter, TLS, tenant validation và body size limit.

~~~java
package com.example.learning.events;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/internal/events")
public class GradingEventController {
    private final GradingEventHandler handler;

    public GradingEventController(GradingEventHandler handler) {
        this.handler = handler;
    }

    @PostMapping("/assignment-submitted")
    public ResponseEntity<Void> receive(
            @RequestBody AssignmentSubmitted event) {
        handler.handle(event); // Commit before ACK.
        return ResponseEntity.noContent().build(); // HTTP 204
    }
}
~~~

Nếu RDS tạm lỗi, exception phải được map theo HTTP contract đã kiểm thử với target integration, chứ không `catch (...) { return ok(); }`. Một `204` chỉ hợp lệ sau khi business commit hoặc durable quarantine đã được xác nhận.

### 11.2. HTTP response classification

| Tình huống | HTTP/handler behavior đề xuất | Điều cần kiểm tra |
| --- | --- | --- |
| Commit thành công | 2xx | Idempotency record đã tồn tại |
| Event trùng đã commit | 2xx, no-op | Không tạo email/grade lần hai |
| RDS tạm unavailable | 503 hoặc throw | EventBridge target retry contract |
| Rate limit | 429/503 có backoff | Throttling semantics theo target |
| Payload sai schema | 400 hoặc durable quarantine | Không retry vô hạn |
| Wrong credentials | 401/403 | Repair IAM/Connection |
| Old aggregate version | Idempotent skip hoặc business conflict | Không ghi đè state mới |
| Unknown timeout | Fail, retry-safe dedup | Target có thể đã commit |

**Không khẳng định EventBridge tự retry tất cả mã 429 hoặc 5xx theo cùng cách trong mọi loại HTTP target.** Kiểm tra chính sách của exact API destination/HTTP gateway. Nếu target là **Function Compute**, tài liệu yêu cầu **throw exception** để EventBridge nhìn thấy failure.

### 11.3. API Destination: connection và private networking

Trang EventBridge **Route events to an API destination** cập nhật 20/06/2026 mô tả:

- Custom event bus + event source + event rule.
- Target API destination và **Connection**.
- Authentication types: **None**, **Basic**, **API Key**, **OAuth 2.0 Client Credentials**.
- Network type **Internet hoặc VPC**; với VPC cần VPC/vSwitch/SG thích hợp.
- Retry Policy, Fault Tolerance Policy và DLQ trong mục target config.
- Event ID khi publish và **Event Trace** để kiểm tra kết quả delivery.

Tài liệu FAQ về **HTTP endpoint target** cũ có lưu ý HTTP target cần public endpoint. **API Destination với Connection Network Type=VPC** lại là workflow đã được tài liệu hóa. Vì vậy phải phân biệt **các loại target**, không suy luận tất cả HTTP targets private hay public giống nhau.

### 11.4. Khi đích là API Gateway/SAE

- API Gateway quản lý authentication, throttling, request validation, observability theo feature.
- SAE/ACK/ECS ứng dụng phía sau phải tự thực thi business transaction, idempotency và response contract.
- Đừng lưu event trong một local in-memory queue rồi trả 200, vì rollout/restart có thể mất event.
- Có thể chuyển durable queue/SMQ trước API để điều tiết burst; khi đó giám sát **queue consumer** riêng.
- Chọn VPC/private route và TLS theo **API Destination** được hỗ trợ; nếu công khai HTTPS, dùng identity, network restriction và auth đúng policy.

### 11.5. Tránh SSRF và rò rỉ secrets

- Không lấy destination URL trực tiếp từ payload do user nhập.
- Dùng allowlist host/paths trong configuration có review.
- Không truyền raw Authorization header của client qua event envelope.
- Không để token/PII trong URL query vì có thể lọt access logs.
- Xác thực certificate CA/hostname, không tắt TLS verification.
- Dùng RAM role/service-linked role quyền tối thiểu khi EventBridge invoke target.
- Không log `Connection` secrets trong ticket hay SLS.

## 12. CloudFlow Retry/Catch: khi event khởi động một workflow nhiều bước

### 12.1. Khi nào cần orchestration thay vì chỉ fan-out?

Với `AssignmentSubmitted`:

~~~text
Validate Submission
   → Check Plagiarism
   → Grade
   → Persist Result
   → Notify Student

On failure:
   → Retry transient step
   → Catch permanent failures
   → Compensate reserved resources if needed
   → Record workflow state and alert
~~~

Nếu mỗi event độc lập nhận từ EventBridge rồi vào một consumer, event routing đủ. Nếu phải **chờ bước 1 xong mới chạy bước 2**, có branching, deadlines, task tokens, compensation, **CloudFlow** phù hợp hơn.

### 12.2. Retry và Catch ở cấp state

Theo CloudFlow **Error handling** cập nhật 11/03/2026:

- `Retry` được đánh giá **trước** `Catch`.
- Task, Parallel và Map states có thể dùng Retry/Catch theo supported state type.
- Mỗi Retry rule có `Errors`, `Description`, `MaxAttempts`, `IntervalSeconds` và optional `BackoffRate`, `MaxBackoffSeconds`.
- Nếu nhiều retry rules cùng match, áp dụng **rule match đầu tiên**.
- Sau khi hết retries, `Catch` chuyển tới `Next`; nếu nhiều catch rules cùng match, chỉ rule match đầu tiên.
- `FnF.ALL` là wildcard, đặt cuối các rules cụ thể.
- `OutputConstructor` có thể tạo output error context cho bước catch; nếu không có, catch state có thể không nhận dữ liệu lỗi cần thiết.

### 12.3. FDL/YAML ví dụ mô tả

~~~yaml
# CloudFlow-style educational FDL. Confirm exact resourceArn,
# API version/state names, and deployment syntax in current docs.
Type: StateMachine
Name: GradeSubmissionWorkflow
SpecVersion: v1
Description: Grade an assignment with explicit error handling
StartAt: RunGrading
States:
  - Type: Task
    Name: RunGrading
    ResourceArn: "acs:fc:<region>:<account-id>:functions/<function-name>"
    Retry:
      - Errors:
          - FC.ResourceThrottled
          - FnF.TaskTimeout
        Description: Retry transient grading errors
        MaxAttempts: 3
        IntervalSeconds: 2
        BackoffRate: 2
        MaxBackoffSeconds: 30
    Catch:
      - Errors:
          - FnF.ALL
        Description: Move to manual remediation state
        OutputConstructor:
          action: "MANUAL_REVIEW"
          workflow: "grading"
        Next: ReviewError
    Next: Completed
  - Type: Pass
    Name: ReviewError
    End: true
  - Type: Pass
    Name: Completed
    End: true
~~~

**Đây là một mẫu giảng dạy** để hiểu `Retry/Catch`, không phải bảo đảm copy/paste chạy trên mọi workflow generation, FC ARN format hay integration mode. Kiểm tra exact **FDL syntax, ResourceArn, FnF error names và deployment workflow**; triển khai thử trước.

### 12.4. Error categories ở CloudFlow

| Error type | Ý nghĩa | Chính sách |
| --- | --- | --- |
| `FnF.TaskTimeout` | Bước task timeout | Bounded retry, idempotency |
| `FnF.Timeout` | Workflow tổng timeout | Catch/alert theo cấu hình |
| `FC.ResourceThrottled` | FC concurrency/throttle | Backoff và scale capacity |
| BusinessValidationError | Dữ liệu không hợp lệ | Catch/quarantine, không retry mù |
| `FnF.ALL` | Catch-all các lỗi CloudFlow được hỗ trợ | Đặt cuối rule list |

Đừng chỉ retry `FnF.ALL` nhiều lần nếu payload lỗi permanent; dùng error taxonomy để lựa chọn retries đúng loại.

### 12.5. CloudFlow scheduling qua EventBridge cũng có retry riêng

Tài liệu **EventBridge event scheduling for CloudFlow** mô tả **EventBridge push tới CloudFlow** có retry/fault tolerance/DLQ trước khi workflow thực sự bắt đầu. **Sau khi CloudFlow execution bắt đầu**, `Task Retry/Catch` là tầng xử lý lỗi **bên trong workflow**.

~~~text
EventBridge scheduling push retry/DLQ
          |
          v
CloudFlow execution starts
          |
          v
Task A Retry/Catch → Task B Retry/Catch → Completed/Compensate
~~~

Hai tầng có thể tạo **nhiều workflow executions cho cùng business event** khi push outcome ambiguous. Cần `data.eventId` được dùng làm workflow/business idempotency key, không chỉ dựa vào run ID tự sinh.

### 12.6. CloudFlow compensation không phải rollback DB tự động

Ví dụ bước 1 đã giữ chỗ server chấm bài, bước 2 fail. Bước catch có thể gọi `ReleaseReservation`. Nhưng:

- Release có thể fail; nó cũng cần retry và idempotency.
- Workflow rollback không tự hoàn tác email đã gửi.
- Cần ghi trạng thái Saga và cảnh báo khi compensation cũng không thành công.
- Không cho phép Catch swallow business-critical error rồi báo `SUCCESS` nếu chưa giải quyết.
- Chọn timeout/deadline phù hợp RTO/RPO.

## 13. Monitoring: tìm sự kiện đang mắc ở hop nào

### 13.1. Event Trace theo event ID

Theo EventBridge **Route events to an API destination** cập nhật 20/06/2026:

1. Mở **EventBridge Console → Event Buses**.
2. Chọn đúng region và custom event bus.
3. Publish event test, lưu event ID (console có thể tự sao chép).
4. Vào **Event Tracking → Query By Event ID**.
5. Mở **Event Trace → Event Delivery**, kiểm tra từng target/rule.
6. Đọc delivery status, response/error details và timestamp.
7. Đối chiếu SLS/ARMS/FC logs và `data.eventId` tại target.

Event Trace trả lời **event đã đi tới đâu**, không tự chứng minh RDS/email effect đã bền vững. Nếu event không match rule, kiểm tra event pattern; nếu target ACK nhưng business không hoàn tất, điều tra **consumer queue/app logs**.

### 13.2. CloudMonitor metrics

Tài liệu EventBridge **View metric monitoring** cập nhật 17/07/2026 nêu:

- **Matched events** và **Unmatched events** theo rule.
- **Successful deliveries** và **Failed deliveries**.
- **Downstream response time** tính bằng milliseconds.
- **Inbound event count** theo bus.
- Lựa chọn time range và rule để phân tích.

Cần phân biệt:

| Metric | Chẩn đoán | Không đủ để kết luận |
| --- | --- | --- |
| Inbound event count | Publisher có đưa events vào bus không? | Rule match |
| Matched events | Pattern phù hợp không? | Target đã nhận |
| Unmatched events | Event type/schema drift | Delivery error |
| Successful deliveries | Target ACKs | Business fully processed |
| Failed deliveries | Target invocation errors | Đích nào và nguyên nhân nếu không có trace |
| Downstream response time | Latency tới target ACK | Queue consumption lag |
| Outbox pending age | Source chưa publish kịp | Broker target processing |
| DLQ backlog/oldest age | Sự kiện đã thất bại và cần xử lý | Tất cả business events đã được thu hồi |

Tài liệu **Cloud Monitor update** 16/09/2026 ghi từ **22/09/2026 (UTC+8)** EventBridge metrics có thêm dimension `region` (ví dụ `output_event_fail_origin`, `output_event_latency_origin`, `filter_event_success_origin`). Khi cấu hình metric query/alarm, phải dùng dimensions đúng, tránh nhầm dashboard rỗng là không có lỗi.

### 13.3. Quan sát theo business event lifecycle

Một event có thể đi:

~~~text
RDS outbox PENDING
   → EventBridge PutEvents accepted
   → Event matched rule
   → Target HTTP/FC invoked
   → Target business committed
   → Consumer acknowledgement
   → Completed / quarantined / DLQ
~~~

Ứng dụng nên có **structured logs**:

~~~json
{
  "timestamp": "2026-11-29T05:20:00Z",
  "service": "grading-worker",
  "environment": "staging",
  "businessEventId": "evt-sub-101",
  "eventbridgeEventId": "eb-event-id-redacted",
  "correlationId": "trace-lab-101",
  "target": "grading-api",
  "stage": "BUSINESS_COMMIT",
  "result": "SUCCESS",
  "attempt": 2,
  "latencyMs": 81
}
~~~

**Không log raw student answers/grade/PII, AccessKeys hoặc target bearer tokens**. Nếu event envelope chứa user identifiers, dùng pseudonymous references và kiểm soát retention/log access.

### 13.4. SLO, SLI và alert

Ví dụ **giả định** cho nền tảng học tập:

| SLO | Mục tiêu minh họa | Nguồn bằng chứng |
| --- | --- | --- |
| Publish accepted | ≥99,9%/15 phút | Outbox + PutEvents response |
| Critical event delivery | ≥99,9% trong 5 phút | EventBridge delivery metrics + event age |
| Grading business complete | p99 dưới 2 phút | RDS processing timestamps |
| Permanent event loss | 0 với submission/grade events | Reconciliation source→processed |
| Unprocessed DLQ age | Không quá 15 phút khi business-critical | DLQ oldest age + owner acknowledgment |
| Poison event isolation | Không chặn các event độc lập quá SLA | Task status, DLQ/error categories |
| Duplicate grade effect | 0 | RDS unique constraints + reconciliation |
| Sensitive payload logging | 0 | Log audits / SLS policy |

Số trên **không phải SLA Alibaba Cloud**, phải tùy đặc tính ứng dụng. Quan trọng nhất là kiểm tra **business correctness**: một event delivered mà làm sai điểm vẫn là failure.

### 13.5. Alert theo hai tầng

**Transport alerts:** EventBridge delivery failure rate, EventStream blocked state, FC errors/throttles, API Gateway 5xx, queue depth.

**Business alerts:** submission chưa có grade sau deadline, duplicate event rejection tăng, notifications outbox pending quá lâu, compensation failed.

Đừng chỉ đặt một alert ở CloudMonitor CPU. Nếu DLQ không có monitoring hoặc IAM send permission sai, event có thể bị loại mà không có người xử lý.

### 13.6. Tái dựng timeline một incident

~~~text
12:00:00 API RDS commit & outbox created
12:00:01 EventBridge accepted event
12:00:02 Rule matched, first delivery to FC failed (503)
12:00:14 Retry still failed, same event ID
12:00:50 Event routed to DLQ after retry policy exhausted
12:01:05 Incident alert triggered
12:08:00 FC restored
12:08:30 Canary replay succeeded
12:10:00 Controlled replay started at 50/s
12:14:00 Backlog cleared and RDS results reconciled
~~~

Đây là **giả lập thời gian**, không phải lịch retry chính xác trong sản phẩm. Tìm nguyên nhân bằng **timestamp và trace thật**, không suy luận retry count chỉ từ log lần đầu/lần cuối.

## 14. Incident runbook: xử lý đích nhận hỏng

### 14.1. Phân loại từ triệu chứng

~~~mermaid
flowchart TD
    START["Business event not completed"] --> PUB{"EventBridge publish accepted?"}
    PUB -->|"No"| OUT["Outbox/API auth, quota, network, PutEvents response"]
    PUB -->|"Yes"| MATCH{"Matched rule?"}
    MATCH -->|"No"| RULE["Pattern/type/source/transform mismatch"]
    MATCH -->|"Yes"| TARGET{"Target delivery succeeded?"}
    TARGET -->|"No"| RET["Trace response, target health, retry, IAM, DLQ"]
    TARGET -->|"Yes"| BUS{"Business commit done?"}
    BUS -->|"No"| CON["Queue consumer, FC handler, RDS, dedup, offsets"]
    BUS -->|"Yes"| OK["Mark completed, audit latency"]
    RET --> FIX["Repair target + bounded replay/reconcile"]
    CON --> FIX
    RULE --> FIX
    OUT --> FIX
~~~

### 14.2. Ma trận troubleshooting

| Triệu chứng | Tầng/khả năng | Hành động |
| --- | --- | --- |
| `PutEvents` 403 | RAM/STS, API identity | Kiểm tra role/actions và token |
| `PutEvents` 429 | Quota/throttling | Bounded backoff, rate limit, quota request |
| `PutEvents` HTTP 200 nhưng không thấy target | Pattern unmatched/target config | Event trace, matched/unmatched |
| Target Function Compute timeout | FC duration, RDS call, network | FC logs, duration/concurrency, throw exception |
| FC return `{"success":false}` nhưng không retry | Runtime xem invocation success | Throw exception/target contract |
| HTTP API 401/403 | Target auth/connection secret | Review Basic/OAuth/API Key config |
| HTTP API 400 | Payload mapping/schema | Quarantine/repair, không tăng retries |
| HTTP API 429/503 | Downstream overload | Backoff/jitter, concurrency limits |
| Network timed out | VPC endpoint, SG, DNS, Internet route | Network path, endpoint type, logs |
| EventStream task `Ready` | Fault tolerance prohibited, retry exhausted | Fix cause, resume theo docs |
| EventStream `Start Failed` | Invalid resource/config | Repair target setting; no blind retry |
| Event lost after retry | Allowed without DLQ | Incident data-gap assessment, add DLQ |
| DLQ empty dù delivery fail | DLQ disabled, different error layer | Inspect task policy, trace |
| DLQ backlog ↑ | Target vẫn hỏng hoặc replay stopped | Owner triage, restore/repair |
| Queue ACK nhưng business chưa xong | Consumer logic, premature Delete | Fix ACK after durable processing |
| Duplicate grade/email | Retry after commit before ACK | DB ledger, outbox, provider dedup |
| CloudFlow state Catch không chạy | Retry rule still active/Errors mismatch | Workflow execution logs, rule order |
| CloudFlow fails after compensation | Compensation itself failed | Saga runbook and manual repair |
| Target bill/traffic spike | Retry amplification/fan-out | Event count, replay cap, billing |

### 14.3. Mức ưu tiên ứng cứu

**P0**: Có nguy cơ mất dữ liệu nộp bài/chấm điểm, ghi trùng tiền/quyền, hoặc permanent events bị drop không có DLQ. Ưu tiên đóng writers/flow có rủi ro, bảo toàn logs và nguồn dữ liệu, báo chủ sở hữu nghiệp vụ.

**P1**: Đích down/lag tăng nhưng DLQ và outbox còn bền vững; có thể giảm traffic và khôi phục trong RTO.

**P2**: Chậm notification/analytics trong giới hạn chấp nhận, có recovery kế hoạch.

Không giảm severity chỉ vì EventBridge `Input Event Count` vẫn bình thường.

### 14.4. Cách xử lý ngắn hạn

- Throttle nguồn hoặc **tạm dừng job batch** không quan trọng.
- Kiểm tra target health và IAM/secret/connection.
- Bảo đảm DLQ đang hoạt động và có đủ retention/budget.
- Tránh đổi sang `fault tolerance allowed` mà không có DLQ nếu cần bảo toàn events.
- Nếu target rate-limited, giảm concurrency/replay tốc độ.
- Chạy canary event qua end-to-end pipeline, đối chiếu business state.
- Sau recovery, replay có giới hạn; không “drain all now” làm hỏng target lần nữa.

### 14.5. Đóng incident bằng reconciliation

Đối với mỗi `submissionId`:

~~~text
Source RDS authoritative submission exists?
Outbox event exists / published?
EventBridge trace and target delivery status?
Grading ledger processed_event exists?
Grade row matches expected state/version?
Notification outbox and final delivery status?
Any related event in DLQ/quarantine?
~~~

Một incident chỉ đóng khi **data correctness và backlog state** được chứng minh. Nếu upstream event không phát do outbox publisher lỗi, EventBridge DLQ không thể cứu event chưa từng được nhận.

## 15. Bảo mật, RAM và governance cho xử lý lỗi

### 15.1. Least privilege theo từng hop

~~~mermaid
flowchart LR
    API["Spring Boot source API"] --> OUT["RDS outbox"]
    PUBLISH["Outbox publisher<br/>RAM role: PutEvents scope"] --> EB[("EventBridge custom bus")]
    OUT --> PUBLISH
    EB --> RULE["Event rule / target"]
    RULE --> FC["FC / API target"]
    FC --> RDS[("RDS grading")]
    RULE --> DLQ[("SMQ DLQ")]
    OPS["Incident/replay operator<br/>special role"] --> DLQ
~~~

| Principal | Quyền tối thiểu | Không cấp mặc định |
| --- | --- | --- |
| Source publisher | PutEvents vào đúng custom bus | Full admin EventBridge |
| Rule/target service identity | Invoke đúng FC/API/queue | Truy cập mọi queues/targets |
| Grading worker | Read event, write đúng RDS schema | RDS admin/OSS all buckets |
| DLQ incident worker | Read one DLQ, replay to approved bus | Delete mọi queues/buses |
| Auditor | Read sanitized trace/metrics | Raw student payload và secret |
| CI/CD operator | Manage approved rules/versioned configs | Unscoped DeleteBus trên prod |

**RAM control plane** khác quyền dữ liệu bên trong RDS/SMQ. Service-linked roles và cross-service permissions phải được xác minh theo **region/target**; không copy một RAM JSON policy chung cho mọi dịch vụ.

### 15.2. VPC, TLS và API destination

- Nguồn ECS/ACK/SAE dùng EventBridge **VPC endpoint** khi khả dụng và đúng network path.
- EventBridge API Destination có Connection Network Type Internet/VPC theo tính năng; VPC cần vSwitch/SG/route.
- HTTP endpoints có thể phải public tùy loại target; không dùng public không auth cho business webhook.
- Dùng HTTPS/TLS, validate cert hostname và CA.
- Connection secrets (Basic/API Key/OAuth) lưu bằng cơ chế quản lý được hỗ trợ, không log vào SLS.
- Security Group giới hạn egress/ingress, tránh 0.0.0.0/0 ngoài nhu cầu đã được phê duyệt.
- Không tự xây URL target từ trường event do client kiểm soát, tránh SSRF/credential exfiltration.

### 15.3. Payload và PII

Với `AssignmentSubmitted`, chỉ cần ID, version và timestamp cho event routing; nội dung bài nộp nên ở OSS/RDS. Consumer phải xác minh:

- Tenant identity không chỉ dựa `tenantId` do publisher gửi.
- Event schema/version và loại dữ liệu.
- Quyền truy xuất OSS object hoặc RDS row.
- Data classification và retention.
- Không xuất raw PII vào DLQ có quyền đọc rộng hơn production database.
- Hạn chế replay operator có thể chỉnh sửa payload để giả mạo điểm.

### 15.4. Audit replay là hoạt động nhạy cảm

Replay một event `GradeComputed` có thể thay đổi kết quả, email hoặc trigger một workflow. Cần:

~~~yaml
# Audit checklist, không phải EventBridge API configuration.
replayApproval:
  ticket: "<approved-ticket>"
  owner: "grading-service-owner"
  scope:
    dlq: "learning-grading-dlq"
    eventTypes: ["AssignmentSubmitted"]
    maxEvents: 50
  policy:
    preserveBusinessEventId: true
    targetRatePerSecond: 10
    requireCanary: true
    requireReconciliation: true
  execution:
    requestedBy: "<actor>"
    approvedBy: "<reviewer>"
    startedAtUtc: "<observed>"
    finishedAtUtc: "<observed>"
~~~

Không cho phép một script replay không kiểm soát lấy mọi DLQ messages rồi đẩy toàn bộ vào production. Tách role producer và incident/replay operator, review lịch sử theo ActionTrail và các nguồn log hỗ trợ.

### 15.5. Backup, retention và DR

- RDS submission/outbox: backup/PITR/retention được kiểm chứng.
- DLQ/SMQ: visibility timeout, max receive count và retention không mặc định vô hạn.
- EventBridge event trace có retention/availability riêng, không dùng làm nguồn lưu trữ dữ liệu nghiệp vụ lâu dài.
- OSS quarantine artifacts: encryption, lifecycle và least privilege.
- Khi cross-region DR, xem data residency, EventBridge target same-region constraints, cross-region routing và fees.
- Restore drill phải kiểm tra **dedup ledger và outbox state**, nếu chỉ restore submission table có thể tạo publish/replay sai.

## 16. FinOps và capacity planning của event retry

### 16.1. Tính chi phí theo nơi phát sinh

| Thành phần | Thành phần phí cần đo |
| --- | --- |
| EventBridge custom bus | Published events, delivery targets/fan-out, metering tiers |
| EventStream | Per-event hoặc CU quota, idle resource fee, retry volume |
| EventHouse (nếu có) | Event data storage/analysis billing riêng |
| FC target | Invocations, duration, concurrency, logs |
| HTTP/API Gateway | Requests, egress, gateway plan |
| SMQ/MNS/RocketMQ/Kafka | Queue operations/storage/retention/replicas |
| RDS consumer | Transactions/IOPS/storage, connection pool |
| Private networking | PrivateLink/VPC cross-region/Internet transfer |
| SLS/CloudMonitor/ARMS | Ingestion/storage/metric/traces retention |
| Recovery/replay | Extra events, invokes, transfers, engineer time |

Theo **EventBridge Billing overview** (06/07/2026), custom bus/EventStream là các tài nguyên có phí, EventStream chọn pay-by-event hoặc pay-by-CU theo tính năng. **Không cộng/trộn `EventStream CU` với `SAE CU` hoặc `Tablestore read/write CU`; đó là các đơn vị khác.**

### 16.2. Retry làm tăng số operations

Giả sử **1 triệu events**/ngày, 1 target, **5%** delivery attempts lỗi transient và mỗi failed event cần trung bình **2 retries**:

~~~text
Base target deliveries          = 1,000,000
Failed first deliveries         =    50,000
Extra retries (illustrative)    =   100,000
Total attempted target invokes  = 1,100,000/day

Not all attempted invocations are necessarily equal
to billed events; use product-specific metering.
~~~

Nếu một event fan-out tới 3 targets, số attempted invocations có thể tăng hơn nữa. Tuy nhiên **không tính giá bằng cách nhân attempts với một unit cost duy nhất** nếu target/stream billing phân loại khác nhau.

### 16.3. EventStream pay-by-event và retries

Theo **Billing of event streams** (11/03/2026), event volume billing tính mỗi **64 KB** là một đơn vị; **retries được tính thêm theo event-volume rule**. Ví dụ 1 triệu events x 2 retries có thể tạo nhiều billable event units hơn baseline. Nhưng event bus target billing và EventStream CU-based billing có cơ chế khác — phải lấy giá của đúng product/region.

### 16.4. Sizing replay theo capacity target

Giả sử:

~~~text
Target sustainable throughput: 400 events/s
Live load at peak:             300 events/s
Headroom reserved for jitter:   50 events/s
Allowed replay budget:          50 events/s

DLQ backlog: 90,000 events
Theoretical replay duration: 90,000 / 50 = 1,800 sec = 30 minutes
~~~

Thực tế thêm retries, failures, multi-tenancy và rate limits. Nếu backlog 90k nhưng chỉ có 5 phút để phục hồi, cần **capacity scaling hoặc business SLA renegotiation**; không đơn giản tăng replay worker concurrency cho đến khi target nghẽn.

### 16.5. Cost guardrails

- Có budget alerts và owner cho custom bus, EventStream, FC, queues và logs.
- Hạn chế event body size, không nhét PDF/blob vào event.
- Dùng rule filter chính xác, tránh fan-out không có nhu cầu.
- Đặt max attempts/retry duration theo value của event.
- Đặt DLQ retention đủ cho recovery nhưng không giữ dữ liệu vô hạn.
- Reconcile duplicate business effects để tránh charge/rewards lặp.
- Xóa tài nguyên lab **sau khi được phê duyệt**, ghi kiểm tra bill.
- Theo dõi retry storm từ một integration sai như một **rủi ro chi phí và availability**.

## 17. Bài thực hành A: EventBridge → Function Compute, retry và Event Trace

### 17.1. Mục tiêu

Dựng một pipeline nhỏ với **custom event bus**, rule `AssignmentSubmitted` và **Function Compute target** ở môi trường lab. Bài chứng minh:

- Event được publish nhưng có thể **unmatched**.
- FC success và FC exception dẫn đến hai delivery outcomes khác nhau.
- EventBridge retry khi FC báo lỗi đúng.
- Event Trace/metrics giúp phân biệt rule/target failures.
- Một FC function trả `{"success": false}` nhưng không throw có thể bị xem là thành công.
- Idempotency giúp không tạo hai side effects khi target đã commit nhưng ACK thất bại.

### 17.2. Prerequisites và guardrails

| Hạng mục | Yêu cầu |
| --- | --- |
| Tài khoản | EventBridge và Function Compute đã kích hoạt |
| Quyền | RAM least privilege, service role cho target FC |
| Region | Cùng region được hỗ trợ |
| Bus | `learning-lab-bus`, custom |
| Source | `learning-lab-source`, custom application |
| Rule | `submission-to-fc-lab` |
| Target | FC function test, không có side effects thực |
| Observability | Event Tracking/Event Trace, FC logs, metric monitoring |
| Safety | Budget cap, max test events, no PII, no production |
| Recovery | DLQ test khi rule/target support, owner theo dõi |

### 17.3. Bước A1 — Tạo Function Compute target giả lập

Ví dụ pseudocode cho handler FC; **không phải source code chạy trực tiếp** vì Python/Node runtime/handler shape của FC khác nhau:

~~~text
on_event(event):
    validate event.type == "AssignmentSubmitted"
    event_id = event.data.eventId

    if event.data.simulate == "TRANSIENT_FAIL":
        raise TemporaryError("lab simulated FC exception")

    if event.data.simulate == "AMBIGUOUS_AFTER_COMMIT":
        persist_idempotent(event_id)
        raise TemporaryError("lab after-commit failure")

    persist_idempotent(event_id)
    return {"status":"ok"}
~~~

Để xem EventBridge retry, phải **throw exception** từ FC invocation path như tài liệu **Route events to Function Compute** hướng dẫn. Đừng tạo retry bằng cách gửi hàng trăm request vào FC production.

### 17.4. Bước A2 — Event bus/source/rule

1. Mở **EventBridge Console → Event Buses**, chọn region lab.
2. Tạo **Custom Event Bus** `learning-lab-bus`.
3. Tạo custom source `learning-lab-source`.
4. Tạo rule `submission-to-fc-lab` match event type/source.
5. Chọn **Function Compute** target cùng region, cấu hình service role đúng.
6. Chọn retry policy và DLQ/fault tolerance theo UI **được hỗ trợ**.
7. Không dùng target production hoặc notification thật.
8. Bật metrics/logs cho cả EventBridge và FC.

### 17.5. Bước A3 — Publish event giả

~~~json
{
  "source": "learning-lab-source",
  "type": "AssignmentSubmitted",
  "subject": "submission/lab-101",
  "data": {
    "eventId": "evt-lab-101",
    "submissionId": "lab-101",
    "simulate": "SUCCESS"
  }
}
~~~

Schema chính xác và required fields theo EventBridge console/API của bạn; ví dụ là **domain data fixture**. Publish qua console custom event bus theo tài liệu **Publish an event**, lưu ID được cung cấp.

### 17.6. Bước A4 — Positive test

- Với `simulate=SUCCESS`, FC xử lý và trả thành công.
- Truy vấn EventBridge **Event Tracking → Query By Event ID**.
- Xem Event Trace có rule matched và target delivery success.
- Xem FC log có eventId tương ứng (không in toàn payload).
- Xác nhận một record business giả hoặc một counter trong hệ thống lab.
- Ghi thời gian publish→delivery và latency.

### 17.7. Bước A5 — Transient failure và retry

Publish event thứ hai:

~~~json
{
  "source": "learning-lab-source",
  "type": "AssignmentSubmitted",
  "data": {
    "eventId": "evt-lab-102",
    "submissionId": "lab-102",
    "simulate": "TRANSIENT_FAIL"
  }
}
~~~

Quan sát:

1. FC throw exception, EventBridge đánh dấu delivery failure/retry theo policy.
2. Ghi timestamps của từng attempt/FC invocation.
3. Sau khi thay flag/fix handler ở lab, retry có thể thành công nếu còn trong retry window.
4. Nếu retries hết, kiểm tra DLQ nếu đã cấu hình và quyền target đúng.
5. Không tự khẳng định sẽ có đúng ba lần gọi nếu UI/backend có count semantics hoặc non-retryable errors khác; ghi **observed actual**.

### 17.8. Bước A6 — Unmatched và ambiguous outcomes

**Unmatched:** Publish event có `type=AssignmentSubmittedTypo`. Nó vẫn có thể được bus nhận nhưng **không có target delivery**; theo dõi Unmatched count, không tìm ở DLQ target.

**Ambiguous outcome:** FC commit event ID nhưng throw exception. Retry gọi lại; idempotent ledger phải trả no-op. Kiểm tra **grade/notification giả chỉ ghi một lần**.

### 17.9. Bảng kết quả A

| Test | Expected | Observed evidence |
| --- | --- | --- |
| A1 valid event | Publish accepted, rule matched | Event ID + Event Trace |
| A2 FC success | Successful delivery | FC logs, target metric |
| A3 FC exception | Delivery fail/retry | Retry trace |
| A4 Unmatched type | No target attempt | Unmatched metric |
| A5 Retry exhausted | DLQ or task policy outcome | DLQ record/task state |
| A6 After-commit failure | Duplicate delivery possible, business single effect | Dedup ledger |
| A7 Wrong target permission | Configuration/AuthZ failure | Error trace + RAM audit |
| A8 Cleanup | No remaining billable lab resources after approval | Resource/billing review |

**Không điền PASS khi chỉ mới soạn bài**, phải có evidence từ thực nghiệm.

## 18. Bài thực hành B: EventStream retry/fault tolerance/DLQ

### 18.1. Mục tiêu

Dùng một **EventStream lab** với source/target được hỗ trợ ở region để cố ý làm **đích nhận tạm thời không sẵn sàng**. Quan sát:

- Backoff Retry vs Exponential Decay.
- Fault tolerance Allowed/Prohibited.
- DLQ capture hoặc event discarded.
- Task transitions `Ready`/`Start Failed` khi tương ứng.
- Resource misconfiguration không được chữa bằng chờ retry.

### 18.2. Chọn nguồn và đích an toàn

Một thiết kế phù hợp cho lab:

~~~text
Source test queue/topic (SMQ / RocketMQ, when supported)
    → EventBridge EventStream
    → Target test service/queue
    → Optional DLQ in separate test queue
~~~

**Không khẳng định mọi tổ hợp source/target đều được hỗ trợ.** Chọn combo từ **EventStream console** và docs của region; tránh dùng cùng queue làm cả source, target và DLQ gây vòng lặp.

### 18.3. Bước B1 — Cấu hình

1. Kích hoạt EventBridge/SMQ/target services theo account test.
2. Tạo source queue/topic và target queue/service riêng.
3. Tạo một **DLQ test** có retention phù hợp, service permission để EventBridge đẩy dữ liệu.
4. Tạo EventStream, chọn source/target hợp lệ.
5. Chọn **Backoff Retry** (hoặc Exponential Decay) tại retry policy.
6. Chọn **Fault tolerance Allowed** và bật DLQ.
7. Set concurrency/flow controls nếu có trong console.
8. Ghi trạng thái task trước và sau start.

### 18.4. Bước B2 — Đích nhận lỗi transient

Dùng fault injection được phê duyệt trong target **test**, ví dụ HTTP test endpoint trả 503 hoặc target test bị tạm giới hạn (không tạo outage cho tài nguyên dùng chung). Gửi 3–5 events giả.

Ghi nhận:

- Attempt timestamps (đừng mặc định retries luôn đúng theo đồng hồ tuyệt đối).
- Data-plane error categories.
- DLQ messages sau khi retry exhausted.
- Subsequent event processing có tiếp tục khi **Allowed**.
- EventBridge metrics và log evidence.

### 18.5. Bước B3 — Fault tolerance Prohibited

Ở một **task lab riêng** hoặc sau khi đã dọn backlog:

1. Chọn **Prohibited**.
2. Gửi một event gây lỗi kéo dài.
3. Quan sát task dừng sau khi hết retry và có thể về trạng thái `Ready`.
4. Kiểm tra subsequent events không được xử lý tiếp theo policy.
5. Sửa target, resume task theo console docs.
6. Reconcile events before/after pause để không giả định mọi event đều đã được xử lý.

**Không chuyển policy liên tục trên task đang giữ production traffic**; thay đổi có thể ảnh hưởng thứ tự và availability.

### 18.6. Bước B4 — Configuration error

Trong lab, cấu hình một **target resource không tồn tại** hoặc identity thiếu quyền theo phương pháp được phép:

- Task có thể bị `Start Failed`/`Startup Failed` thay vì trải qua retry interval thông thường.
- Sửa resource/ARN/permissions.
- Restart/resume theo hướng dẫn, không thêm retry budget.
- Kiểm tra event gap/backlog và trace.

Nếu không thể mô phỏng an toàn, dùng **desk exercise** với logs giả và mô tả decision tree, không cố phá task dùng chung.

### 18.7. Bước B5 — Kiểm tra DLQ và replay

- Đảm bảo event đi tới DLQ khi fault tolerance allowed và retry exhausted.
- DLQ lưu **raw data** theo sản phẩm; enrich metadata từ tracing nếu cần.
- Khắc phục target trước.
- Replay **một event canary**, giữ `data.eventId`.
- Chỉ sau đó replay nhỏ theo rate cap.
- Kiểm tra queue/target output và idempotency.
- Xóa DLQ entries theo approved retention/reconciliation policy.

### 18.8. Bảng kết quả B

~~~yaml
# Worksheet, không phải EventStream API request.
labB:
  region: "<lab-region>"
  eventStreamId: "<redacted-id>"
  source: "<lab-source>"
  target: "<lab-target>"
  retryPolicy: "BACKOFF_RETRY"
  faultTolerance: "ALLOWED"
  dlq:
    configured: true
    testMessageCount: "<measured>"
    rawEventPreserved: "<pass/fail>"
  observations:
    retryAttempts: "<measured>"
    attemptIntervals: "<measured>"
    targetRepairSucceeded: "<pass/fail>"
    allowedModeDidNotBlockSubsequent: "<pass/fail>"
    prohibitedModeBlockedWhenExhausted: "<pass/fail>"
    nonRetryableConfigErrorDetected: "<pass/fail>"
  replay:
    businessEventIdPreserved: "<pass/fail>"
    targetEffectExactlyOnceAtBusinessLevel: "<pass/fail>"
  cleanupApproved: false
~~~

Bảng mô tả **expected evidence**. Chỉ sửa thành kết quả thật sau khi chạy test, tránh xem `dlq.configured:true` là chứng minh quyền DLQ đã hoạt động.

## 19. Bài thực hành C: Spring Boot RDS idempotency + CloudFlow Retry/Catch

### 19.1. Mục tiêu

Kết hợp một **consumer Spring Boot** và **workflow CloudFlow** với hai câu hỏi độc lập:

1. Nếu EventBridge giao `AssignmentSubmitted` nhiều lần, RDS chỉ ghi grade một lần?
2. Nếu một CloudFlow step gặp transient error, Retry/Catch chuyển trạng thái đúng mà không làm duplicate business effects?

### 19.2. Bước C1 — Chuẩn bị RDS test

Tạo hai bảng `processed_event` và `submission_grade` ở mục 9. Chỉ sử dụng submission/event IDs giả. Đặt unique constraints và backup/rollback trong environment lab.

### 19.3. Bước C2 — Positive test

Gọi handler với:

~~~json
{
  "eventId": "evt-lab-201",
  "submissionId": "sub-lab-201",
  "grade": 89.50
}
~~~

Kiểm chứng SQL:

~~~sql
-- Chỉ trên RDS test.
SELECT consumer_name, event_id, processed_at
FROM processed_event
WHERE event_id = 'evt-lab-201';

SELECT submission_id, grade, source_event_id
FROM submission_grade
WHERE submission_id = 'sub-lab-201';
~~~

Kỳ vọng **1 row** cho mỗi bảng, cùng businessEventId.

### 19.4. Bước C3 — Duplicate delivery

Gọi lại **cùng event** với cùng ID, không đổi payload:

- Handler phát hiện `processed_event` unique conflict.
- Không ghi grade lần thứ hai.
- Không ném exception để broker retry vô hạn khi event đã xử lý.
- `source_event_id` giữ nguyên và idempotent ledger count vẫn 1.

**Đừng gọi lần hai với grade khác nhưng cùng eventId** rồi coi là duplicate hợp lệ. Nếu payload khác, đó là dấu hiệu integrity violation, cần hash hoặc policy xác minh payload ID uniqueness.

### 19.5. Bước C4 — Concurrent duplicate test

Khởi chạy hai lab workers cùng xử lý eventId trong cùng thời điểm. Đảm bảo:

- Một transaction thắng, transaction kia thấy duplicate.
- Không có partial commit: `processed_event` tồn tại nhưng `submission_grade` thiếu.
- Handler catch duplicate chỉ ACK khi ledger tồn tại.
- Nếu một transaction deadlock/timeout, bounded retry không tạo duplicate grade.
- Kiểm tra HikariCP pool sizing và RDS indexes.

### 19.6. Bước C5 — CloudFlow Task Retry

Tạo một CloudFlow staging workflow có step gọi FC test, với `Retry` dành cho `FC.ResourceThrottled` hoặc `FnF.TaskTimeout` và `Catch` đưa tới `ReviewError`.

- Task thất bại lần đầu, sau đó thành công: Retry có số lần/interval được đo.
- Lỗi không nằm trong Retry match: Catch route tới ReviewError.
- Sau khi hết MaxAttempts, Catch được áp dụng.
- Catch state không báo nghiệp vụ thành công nếu chưa compensation.
- Với `OutputConstructor`, các fields được chuyển đúng sang next state.
- Giữ eventId ổn định qua workflow execution và DB handler.

### 19.7. Bước C6 — Error không nên retry

Mô phỏng một lỗi invalid assignment schema, không phải FC throttle. Thêm rule Catch cho business validation hoặc đưa vào quarantine. Mục tiêu: không lặp 100 lần một dữ liệu hỏng, vẫn có audit/owner.

### 19.8. Bước C7 — Kết quả tổng hợp

| Check | Expected |
| --- | --- |
| One event handled once | 1 processed_event row, 1 grade row |
| Same event delivered twice | 1 grade row, second attempt no-op |
| Two concurrent deliveries | 1 grade row, no partial commit |
| DB transient error | Retry bounded, event not silently lost |
| Old aggregate version | No stale overwrite |
| CloudFlow retryable error | Retry first, Catch after exhausted |
| CloudFlow nonretryable error | Catch/incident state |
| Completion metadata | End-to-end trace, event age measured |
| Security | No secrets or student PII in logs |
| Cleanup | Lab-only resources released with approval |

**Không thực thi bất cứ thao tác xóa dữ liệu production nào để chứng minh dedup.** Có thể dùng dữ liệu tổng hợp, DB test và event ID giả.

## 20. Những sai lầm thường gặp

**“EventBridge PutEvents success nghĩa là bài đã chấm xong.”** Sai. Nó mới xác nhận event accepted ở bus; còn rule match, target delivery và business commit.

**“Nếu event không tới target thì tăng retry của target.”** Chưa chắc. Có thể event **unmatched** vì `type`/`source` sai; khi đó không có delivery attempt để retry.

**“At-least-once nghĩa là chỉ giao một lần.”** Ngược lại, phải chuẩn bị cho ít nhất một lần và có thể nhiều lần.

**“Một event ID do EventBridge cấp là đủ dedup mọi lần replay.”** Không khi republish/replay tạo envelope mới; dùng business eventId ổn định.

**“EventBridge giao thành công tới SMQ tức worker đã xử lý.”** Không. SMQ còn visibility timeout, receive/delete, DLQ và consumer business code.

**“Retry luôn sửa được lỗi 400 Invalid JSON.”** Không. Poison payload thường phải quarantine/correct.

**“HTTP 429 là non-retryable vì thuộc nhóm 4xx.”** Sai về mặt design; 429 thường biểu thị throttling, nhưng response classification phụ thuộc connector.

**“HTTP 503 chắc chắn target chưa commit.”** Không. Có thể response thất lạc sau commit; idempotency vẫn cần.

**“Function Compute trả JSON success=false thì EventBridge tự retry.”** Không nếu function runtime vẫn báo invocation success; theo docs FC integration cần throw exception.

**“Retry 176 lần nghĩa là sẽ thử 176 lần trong mọi lỗi.”** Không, còn retry window/connector conditions và lỗi cấu hình không retry được.

**“Backoff càng dài luôn càng tốt.”** Không với SLA realtime; cần xét business event age.

**“Fault tolerance allowed mặc định bảo đảm không mất dữ liệu.”** Không nếu không cấu hình DLQ khi retries exhausted.

**“Fault tolerance prohibited giải quyết reliability mà không làm gián đoạn service.”** Không, task có thể block; backlog/SLA sẽ bị ảnh hưởng.

**“EventStream task Ready là HTTP target trả 200 Ready.”** Không, đây là **trạng thái task**.

**“EventStream và CloudFlow cùng dùng một Retry policy.”** Không. CloudFlow định nghĩa Retry/Catch ở các states, EventStream có backoff/decay/fault tolerance.

**“CloudFlow Catch thực thi trước Retry.”** Không, Retry được đánh giá trước.

**“FnF.ALL đặt trước rule cụ thể cho tiện.”** Không. Wildcard có thể làm rule đặc biệt không bao giờ match.

**“Đã có DLQ thì khỏi cần replay runbook.”** Không. DLQ là nơi giữ failed messages, không tự khôi phục.

**“Replay toàn bộ DLQ thật nhanh sẽ giảm outage.”** Không nếu live traffic + replay vượt capacity target.

**“Chuyển sang DLQ là mất hoàn toàn thứ tự không quan trọng.”** Với nhiều business workflows, replay event cũ sau event mới có thể làm sai state; cần versioning.

**“RDS processed_event được insert trước rồi commit, grade viết sau cũng đủ.”** Không. Hai thao tác phải atomic, nếu không crash giữa sẽ làm event bị skip.

**“Transactional outbox ngăn mọi duplicate event.”** Không. Publisher crash sau EventBridge accepted nhưng trước khi mark PUBLISHED vẫn có thể gửi lại.

**“Kafka idempotent producer tự bảo đảm không gửi email hai lần.”** Không. Exactly-once ở broker không bao trùm email/RDS external side effects.

**“HTTP 200 với một in-memory queue là bền vững.”** Không. App rollout có thể mất pending task.

**“CloudFlow tự rollback mọi RDS/OSS transaction ở state trước.”** Không. Cần compensating action và idempotent rollback logic.

**“EventBridge Event Trace thay luôn business reconciliation.”** Không. Nó phản ánh delivery, không bảo đảm nghiệp vụ đúng.

**“Queue DLQ retention tự reset khi chuyển từ source queue.”** Không mặc định trong SMQ; tài liệu nêu retention không reset.

**“Target auth 403 sửa bằng tăng retries.”** Không. Cần sửa RAM/Connection/role và review blast radius.

**“Có private VPC endpoint là không cần xác thực target.”** Không. VPC giảm exposure nhưng không thay identity/payload validation.

**“Các chi phí chỉ tính một lần cho original event.”** Không. Fan-out, retries, EventStream event billing và DLQ/FC/queue processing có thể tăng phí.

**“Thấy metric delivery fail bằng 0 là không có vấn đề.”** Chưa chắc. Có thể event unmatched, chưa publish, hoặc target ACK nhưng consumer vẫn lỗi.

**“Bài lab đã có YAML ghi true nghĩa là đã test pass.”** Không. Worksheet chỉ là mẫu, phải có timestamp, logs, trace và kết quả thực.

## 21. Checklist thiết kế và Go/No-Go production

### 21.1. Data và API contract

- [ ] Xác định event source of truth, business operation và expected SLO.
- [ ] Event `data.eventId` ổn định qua retry/replay, không phụ thuộc duy nhất envelope ID.
- [ ] Có schema/version, tenant isolation, validation và size limit.
- [ ] Không chứa PII/OSS blob lớn trong event body nếu không cần.
- [ ] Rule pattern được test positive/negative; unmatched có metric/owner.
- [ ] Event transformation không xóa idempotency/correlation fields.
- [ ] Mỗi API target có response contract cho success, validation error, timeout và throttling.
- [ ] Target chỉ ACK sau khi durable commit/quarantine được xác nhận.
- [ ] FC throw exception khi muốn EventBridge nhận failed invocation.
- [ ] Outbox/broker publisher kiểm tra đầy đủ response/partial batch failures.

### 21.2. Retry, fault tolerance và DLQ

- [ ] Phân biệt retry policy của event rule, EventStream, CloudFlow và queue consumer.
- [ ] Chọn backoff/decay phù hợp recovery window và business event age.
- [ ] Đặt max attempts, concurrency và deadline ở **tất cả** application-owned retries.
- [ ] Không retry mù các lỗi cấu hình/permission/permanent validation.
- [ ] Nếu EventStream fault tolerance allowed, cấu hình DLQ với IAM/retention/alert phù hợp.
- [ ] Nếu fault tolerance prohibited, có runbook resume khi task blocked.
- [ ] DLQ target không tạo vòng lặp và không chia sẻ queue không an toàn.
- [ ] DLQ retention, message count, oldest age và permission được kiểm thử.
- [ ] Replay có owner, rate cap, approval, audit, canary và reconciliation.
- [ ] Có path cho poison/permanent business events sang quarantine.
- [ ] Event IDs và aggregate versions đủ để chặn stale replay.
- [ ] Có dashboard theo dõi retry storm, poison count, DLQ và outbox pending age.

### 21.3. Consistency, bảo mật và vận hành

- [ ] RDS processed_event ledger có unique key/transaction cùng business write.
- [ ] Duplicate delivery không tạo duplicate grade, email hoặc external billing.
- [ ] Source submission và outbox được commit atomically.
- [ ] Multi-worker claim outbox không tranh chấp; có lease/recovery.
- [ ] Có state/version transition chống out-of-order events.
- [ ] Các external side effects có outbox/provider dedup hoặc reconciliation.
- [ ] CloudFlow Catch/Retry error matches được test; compensation failure có alert.
- [ ] RAM/service-linked roles, EventBridge/FC/API Destination permissions theo least privilege.
- [ ] Secrets qua trusted provider, TLS/VPC/private API paths theo product support.
- [ ] Logs/Trace/DLQ không lưu raw student answers, credential hoặc PII không cần.
- [ ] Monitor Input Event Count, Matched/Unmatched, Success/Failure, downstream latency.
- [ ] Event Trace/CloudMonitor dimensions đúng vùng và metric generation.
- [ ] Có backup/restore drill cho RDS/outbox, DLQ retention và disaster recovery.
- [ ] Có incident runbook theo publish→match→deliver→process→commit.
- [ ] Quota, event size, fan-out và chi phí retry/FC/queue/PrivateLink đã được tính.
- [ ] Lab/test resources được cleanup chỉ sau approval theo retention và audit.

### 21.4. Go/No-Go worksheet

~~~yaml
# Tài liệu xét duyệt production, KHÔNG phải API EventBridge.
goNoGo:
  module: "CLOUD_PROVIDERS_ALIBABA"
  topic: "Event delivery, retry và xử lý đích nhận bị lỗi"
  delivery:
    positiveEventTracePassed: "<evidence>"
    unmatchedEventTestPassed: "<evidence>"
    retryPolicyMeasured: "<evidence>"
    targetFailureDetected: "<evidence>"
  recovery:
    dlqCaptureVerified: "<evidence>"
    permanentErrorQuarantined: "<evidence>"
    replayCanarySuccessful: "<evidence>"
    maxReplayRateApproved: "<number>"
  correctness:
    duplicateBusinessEffectCount: "<measured>"
    eventOrderingGuardVerified: "<evidence>"
    rdsOutboxAtomicityVerified: "<evidence>"
    consumerLedgerAtomicityVerified: "<evidence>"
  operations:
    IAMLeastPrivilegeReviewed: false
    sensitiveDataRedacted: false
    alertRulesConfigured: false
    budgetReviewed: false
    restoreDrillRecorded: false
    ownerApproval: "<required>"
~~~

Những `false` ở phần operations là **giá trị chưa xác nhận theo mặc định**, không phải lỗi đã quan sát. Khi có evidence mới đánh dấu completed; không tự coi bài học là production certification.

## 22. Câu hỏi và bài toán tự đánh giá

1. Năm mức success từ source RDS tới business commit là gì?
2. Vì sao `PutEvents` HTTP 200 không đảm bảo FC xử lý thành công?
3. Khi event unmatched, retry của target có chạy không?
4. Vì sao người học phải lưu `businessEventId` ngoài `event.id`?
5. Timeout sau RDS commit làm at-least-once có rủi ro gì?
6. Phân biệt EventStream và event bus/rule về source/target handling.
7. Vì sao EventStream fault tolerance Allowed không DLQ có thể gây mất dữ liệu?
8. Fault tolerance Prohibited có đánh đổi availability gì?
9. Config error không retry được cần xử lý thế nào?
10. Backoff vs Exponential Decay của EventStream khác nhau thế nào?
11. Vì sao CloudFlow Retry/Catch không dùng số retries mặc định của EventStream?
12. Khi FC handler catch exception rồi return success=false, EventBridge có luôn retry không?
13. Vì sao một webhook HTTP 202 Accepted vẫn có thể làm mất công việc?
14. Thao tác nào cần nằm trong cùng transaction của RDS idempotent consumer?
15. Nếu unique constraint grade xung đột do **event khác**, có được ACK là duplicate không?
16. Khi outbox publisher chết sau publish success trước `PUBLISHED`, hệ quả gì?
17. Vì sao replay cần giữ business ID nhưng có thể đổi envelope ID?
18. Phải làm gì nếu DLQ gồm nhiều poison events khác nhau?
19. Tại sao drain DLQ với tốc độ cao có thể làm target down lần nữa?
20. CloudFlow đánh giá Retry hay Catch trước?
21. Nếu bắt cả `FnF.ALL` trước error cụ thể, rủi ro gì?
22. Vì sao cross-service workflow không có distributed ACID transaction tự động?
23. Chỉ số Matched/Unmatched và Delivery Failure trả lời hai câu hỏi khác nhau thế nào?
24. Làm sao biết một event ACK ở SMQ nhưng worker chưa xử lý?
25. DLQ retention và event trace có thay được RDS backup không?
26. Trong incident target 403, vì sao tăng retry là phản tác dụng?
27. Quyền RAM nào cần review với EventBridge → FC/SMQ/API destination?
28. Cần làm gì để đảm bảo replay không lộ PII hay secrets?
29. Cách ước tính retry amplification và chi phí trên nhiều targets?
30. Một case Go/No-Go đạt cần những evidence gì?

**Gợi ý ngắn:** (1) Source commit, publish accepted, matched, delivered, business committed. (2) Là ACK bus. (3) Không. (4) Republish đổi envelope. (5) Duplicate side effects. (6) Bus fan-out/rules, stream nguồn→đích task. (7) Retry hết là discard. (8) Chặn task/backlog. (9) Fix resource/permissions và resume. (10) 3 retries 10–20s vs 176 tối đa 24h/512s. (11) Scope state khác. (12) Không nếu FC invocation success. (13) In-memory job mất khi crash. (14) Ledger+business effect. (15) Không. (16) Republish duplicate. (17) Dedup theo business. (18) Quarantine/classify. (19) Capacity exceed. (20) Retry. (21) Catch/wildcard che rule. (22) Compensation/Saga cần thiết kế. (23) Filter vs target transport. (24) Queue consumer metrics/ledger. (25) Không. (26) Permanent auth issue. (27) Identity, target resource scope và service role. (28) Access control/strip payload/audit. (29) Count attempts × fan-out × event size/quota. (30) Trace, DLQ, SLO, dedup, security/cost/owner approval.

## 23. Tài liệu chính thức tham khảo

Những tài liệu sau được đối chiếu theo thông tin cập nhật năm **2026**. Trước khi triển khai thật, kiểm tra **region, availability, edition, source/target type, quotas, SDK version và billing console**.

### 23.1. EventBridge event bus và delivery

- [EventBridge: Manage event rules](https://www.alibabacloud.com/help/en/eventbridge/user-guide/manage-event-rules) — rule matching, target fan-out, region/target limits; cập nhật 11/03/2026.
- [EventBridge: Event targets overview](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-target-overview) — FC, SMQ, HTTP(S), RocketMQ, EventBridge targets.
- [EventBridge: Retry policies and dead-letter queues](https://www.alibabacloud.com/help/en/eventbridge/user-guide/retry-and-dead-letter) — Backoff/Exponential Decay, fault tolerance, DLQ; cập nhật 11/03/2026.
- [EventBridge: Retry and DLQ for Message Integration](https://www.alibabacloud.com/help/en/eventbridge/retry-policies-and-dead-letter-queues) — 3/176 retries, task blocking và DLQ; cập nhật 25/08/2026.
- [EventBridge: Route events to Function Compute](https://www.alibabacloud.com/help/en/eventbridge/user-guide/route-events-to-function-compute) — FC phải throw exception để trigger EventBridge retry.
- [EventBridge: Route events to an API destination](https://www.alibabacloud.com/help/en/eventbridge/user-guide/route-events-to-api-trigger) — Connection Basic/API Key/OAuth, Internet/VPC, event trace; cập nhật 20/06/2026.
- [EventBridge: Publish an event](https://www.alibabacloud.com/help/en/eventbridge/user-guide/publish-an-event) — custom bus console publish và event ID; cập nhật 11/03/2026.
- [EventBridge: View metric monitoring](https://www.alibabacloud.com/help/en/eventbridge/user-guide/view-metrics) — matched/unmatched, delivery successes/failures, latency; cập nhật 17/07/2026.
- [EventBridge: Limits](https://www.alibabacloud.com/help/en/eventbridge/product-overview/limits) — bus, rule/targets, event size, throughput.
- [EventBridge: FAQ](https://www.alibabacloud.com/help/en/eventbridge/support/basic-questions) — HTTP target vs API destination/network, routing faults.
- [EventBridge: Use Java SDK to publish events](https://www.alibabacloud.com/help/en/eventbridge/developer-reference/use-sdk-for-java-to-publish-events) — PutEvents response status/errors.
- [EventBridge: Create a custom event source](https://www.alibabacloud.com/help/en/eventbridge/getting-started/connect-a-custom-event-source-to-eventbridge) — source/bus/rule setup, lab.
- [EventBridge: EventBridge billing overview](https://www.alibabacloud.com/help/en/eventbridge/product-overview/billing-overview) — custom bus, EventStream, EventHouse, fees; cập nhật 06/07/2026.
- [EventBridge: Billing of event streams](https://www.alibabacloud.com/help/en/eventbridge/product-overview/billing-of-event-streams) — per-event vs CU and retries; cập nhật 11/03/2026.

### 23.2. CloudFlow và SMQ/MNS

- [CloudFlow: Error handling](https://www.alibabacloud.com/help/en/serverless-workflow/latest/error-handling) — Retry/Catch order, MaxAttempts, IntervalSeconds, BackoffRate, FnF.ALL; cập nhật 11/03/2026.
- [CloudFlow: EventBridge event scheduling](https://www.alibabacloud.com/help/en/serverless-workflow/latest/eventbridge-event-scheduling) — push retry/DLQ before workflow begins.
- [CloudFlow: Basic concepts](https://www.alibabacloud.com/help/en/serverless-workflow/latest/basic-concepts-new) — workflow states, integration modes và compensation concepts.
- [SMQ/MNS: Dead-letter queue](https://www.alibabacloud.com/help/en/mns/developer-reference/dead-letter-queue) — max receive count, retention không reset; cập nhật 20/06/2026.

### 23.3. CloudMonitor và application code

- [CloudMonitor: EventBridge metric updates](https://www.alibabacloud.com/help/en/cms/updates-to-cloud-monitor-metrics-for-eventbridge) — thêm region dimension từ 22/09/2026, impact cảnh báo.
- [Spring Boot: SQL databases](https://docs.spring.io/spring-boot/reference/data/sql.html) — DataSource, transaction/JDBC.
- [Spring Framework: Transaction management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html) — TransactionTemplate và atomic database operations.
- [Spring Cloud Function / Function Compute documentation](https://www.alibabacloud.com/help/en/functioncompute/) — FC runtime handler/errors, logs và concurrency theo phiên bản.

**Kết luận:** Trong hệ thống **API và điều phối ứng dụng** trên Alibaba Cloud, thiết kế event delivery đáng tin cậy phải tách rõ **publish, match, transport delivery và business commit**. Cấu hình **retry** phù hợp loại lỗi, **DLQ** để tránh mất sự kiện sau khi hết retry, **fault tolerance** theo yêu cầu về tiến trình/thứ tự, và **CloudFlow Retry/Catch** khi có orchestration nhiều bước. Ở cả source và target, **transactional outbox, business event ID ổn định, RDS idempotency và version-aware state transitions** giúp tránh mất hoặc xử lý trùng dữ liệu khi có timeout và replay. Cuối cùng, Event Trace, CloudMonitor, runbook recovery, RAM/VPC/TLS, kiểm soát chi phí và các bài thử lỗi có chủ đích là nền tảng để vận hành event-driven workflow trên Alibaba Cloud an toàn và ổn định.
