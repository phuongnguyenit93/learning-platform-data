# Xử lý tác vụ dài bằng công việc nền và trạng thái rõ ràng

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Nhận biết khi nào một tác vụ Spring AI nên chạy nền thay vì giữ request HTTP mở.
- Thiết kế job record có ID, trạng thái, tiến độ, số lần thử và kết quả.
- Tổ chức luồng submit, queue, worker và status API trong Spring Boot.
- Phân biệt `@Async` trong một tiến trình với hàng đợi công việc bền vững.
- Xây dựng chuyển trạng thái hợp lệ, idempotency, retry có giới hạn và cơ chế phục hồi.
- Cung cấp tiến độ qua polling hoặc Server-Sent Events (SSE).
- Xử lý cancellation, timeout, lỗi provider và side effect trong quy trình AI.
- Bảo vệ dữ liệu, giới hạn tải và quan sát hoạt động của job trong môi trường thật.

## Vì sao tác vụ AI dài nên chạy nền?

Một lời gọi chat đơn giản có thể hoàn tất trong vài giây. Nhưng nhiều tác vụ AI kéo dài hơn đáng kể, ví dụ:

- Phân tích hàng trăm trang tài liệu rồi tạo báo cáo.
- Transcribe một bản ghi âm dài, chia chunk và ghép transcript.
- Xử lý nhiều ảnh hoặc nhiều tài liệu trong một yêu cầu.
- Chạy nhiều bước RAG, gọi model nhiều lần và kiểm tra kết quả.
- Tạo nội dung, xuất file và lưu kết quả vào hệ thống.
- Xử lý batch cho nhiều bản ghi hoặc nhiều khách hàng.

Nếu giữ một request HTTP mở trong toàn bộ thời gian này, người dùng có thể gặp timeout ở browser, gateway, load balancer hoặc server. Thread xử lý request cũng bị chiếm dụng lâu hơn. Khi nhiều người gửi tác vụ cùng lúc, ứng dụng dễ cạn thread, kết nối hoặc quota provider.

Với công việc nền, API tiếp nhận yêu cầu nhanh, tạo một job có định danh rồi trả về mã job. Worker xử lý độc lập và cập nhật trạng thái. Client có thể kiểm tra tiến độ, nhận thông báo khi hoàn tất và tải kết quả sau đó.

```mermaid
sequenceDiagram
    participant U as Client
    participant A as Spring Boot API
    participant D as Job Database
    participant Q as Queue
    participant W as Worker
    participant AI as Spring AI Provider
    U->>A: POST /api/ai/jobs
    A->>D: Tạo job QUEUED
    A->>Q: Phát job ID
    A-->>U: 202 Accepted + job ID
    Q->>W: Nhận job
    W->>D: Chuyển RUNNING
    W->>AI: Gọi ChatClient / model
    AI-->>W: Kết quả
    W->>D: Lưu kết quả, SUCCEEDED
    U->>A: GET /api/ai/jobs/{id}
    A->>D: Đọc trạng thái
    A-->>U: SUCCEEDED + result reference
```

## Khi nào nên dùng job nền?

Nên cân nhắc công việc nền khi có một hoặc nhiều dấu hiệu:

- Thời gian xử lý có thể vượt timeout HTTP thông thường.
- Công việc gồm nhiều bước hoặc xử lý nhiều tài liệu.
- Cần retry, tiếp tục sau khi server khởi động lại hoặc theo dõi tiến độ.
- Người dùng không cần giữ kết nối mở trong suốt quá trình.
- Kết quả cần được lưu và tải lại sau này.
- Cần giới hạn concurrency, quota hoặc phân phối tải giữa nhiều worker.
- Có thể cần hủy, tạm dừng hoặc kiểm tra trạng thái công việc.

Không cần tạo job cho mọi lần gọi model. Một câu hỏi ngắn, phản hồi nhanh và có thể trả trực tiếp thường phù hợp với request-response. Job nền thêm database, trạng thái, queue và quy trình vận hành; chỉ nên dùng khi lợi ích về độ bền, khả năng theo dõi hoặc quản lý tải xứng đáng với phần phức tạp đó.

## Mô hình job và trạng thái tường minh

Một job cần có ID ổn định và trạng thái rõ ràng. Ví dụ:

```java
public enum AiJobStatus {
    QUEUED,
    RUNNING,
    RETRY_WAIT,
    CANCEL_REQUESTED,
    SUCCEEDED,
    FAILED,
    CANCELLED
}
```

Ý nghĩa từng trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| `QUEUED` | Đã được tiếp nhận và đang chờ worker. |
| `RUNNING` | Một worker đã nhận và đang xử lý. |
| `RETRY_WAIT` | Lần thử hiện tại thất bại theo cách có thể retry; job chờ lần thử tiếp theo. |
| `CANCEL_REQUESTED` | Người dùng yêu cầu hủy; worker cần dừng tại điểm an toàn. |
| `SUCCEEDED` | Đã hoàn thành và kết quả được lưu thành công. |
| `FAILED` | Không thể hoàn tất sau khi áp dụng chính sách retry. |
| `CANCELLED` | Worker xác nhận đã dừng theo yêu cầu hủy. |

`CANCEL_REQUESTED` khác `CANCELLED`: gửi yêu cầu hủy không có nghĩa model/provider đã dừng ngay lập tức. Tương tự, `RETRY_WAIT` giúp phân biệt một lỗi tạm thời với thất bại cuối cùng.

### Quy tắc chuyển trạng thái

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING
    RUNNING --> SUCCEEDED
    RUNNING --> RETRY_WAIT
    RETRY_WAIT --> QUEUED
    RUNNING --> FAILED
    QUEUED --> CANCELLED
    RETRY_WAIT --> CANCELLED
    RUNNING --> CANCEL_REQUESTED
    CANCEL_REQUESTED --> CANCELLED
    CANCEL_REQUESTED --> SUCCEEDED: hoàn tất trước khi hủy có hiệu lực
```

Đây là một state machine mẫu. Hệ thống cần định nghĩa rõ trường hợp hủy đến đúng lúc job hoàn tất, worker chết giữa chừng hoặc retry được lên lịch. Không cho phép client tự gửi một trạng thái tùy ý để cập nhật job; backend là nơi quyết định chuyển trạng thái hợp lệ.

## Thiết kế bản ghi job

Một job record có thể lưu:

| Trường | Mục đích |
|---|---|
| `id` | ID duy nhất để tra cứu job. |
| `tenantId` / `ownerId` | Chủ sở hữu và ranh giới truy cập. |
| `idempotencyKey` | Chống tạo nhiều job cho cùng một yêu cầu gửi lại. |
| `status` | Trạng thái hiện tại. |
| `stage` | Bước đang thực hiện, ví dụ `EXTRACTING`, `RETRIEVING`, `GENERATING`. |
| `progress` | Tiến độ ước lượng, nếu có thể tính có ý nghĩa. |
| `attempt` | Số lần worker đã thử. |
| `createdAt`, `startedAt`, `finishedAt` | Mốc thời gian vòng đời. |
| `heartbeatAt` | Thời điểm worker gần nhất báo còn hoạt động. |
| `workerId` / `leaseUntil` | Worker đang giữ quyền xử lý và thời hạn lease. |
| `inputRef` | Tham chiếu đến input đã lưu an toàn. |
| `resultRef` | Tham chiếu đến kết quả đã lưu. |
| `errorCode` | Mã lỗi nội bộ có thể hiển thị an toàn. |
| `version` | Optimistic lock hoặc version để chống cập nhật đè nhau. |

Ví dụ entity rút gọn:

```java
@Entity
@Table(name = "ai_job")
public class AiJob {

    @Id
    private UUID id;

    private String tenantId;
    private String ownerId;
    private String idempotencyKey;

    @Enumerated(EnumType.STRING)
    private AiJobStatus status;

    private String stage;
    private Integer progress;
    private Integer attempt;
    private Instant createdAt;
    private Instant startedAt;
    private Instant heartbeatAt;
    private Instant finishedAt;
    private String inputRef;
    private String resultRef;
    private String errorCode;

    @Version
    private Long version;
}
```

Đây là skeleton minh họa; cần bổ sung constructor, accessor, mapping và index theo database đang dùng. Không nhất thiết lưu prompt hoặc nội dung audio/document thô trực tiếp trong bảng job. Với dữ liệu lớn, lưu ở object storage hoặc kho dữ liệu có kiểm soát và giữ `inputRef`/`resultRef`.

## Submit job và trả `202 Accepted`

API tạo job nên xác nhận đã tiếp nhận yêu cầu, không giả vờ rằng công việc đã hoàn thành. Một hợp đồng thường gặp:

```http
POST /api/ai/jobs
Idempotency-Key: 9b4c... 
Content-Type: application/json

{
  "documentId": "doc-123",
  "task": "summarize"
}
```

Response:

```http
HTTP/1.1 202 Accepted
Location: /api/ai/jobs/7d2f...
Retry-After: 3
Content-Type: application/json

{
  "jobId": "7d2f...",
  "status": "QUEUED",
  "statusUrl": "/api/ai/jobs/7d2f..."
}
```

`202 Accepted` có nghĩa hệ thống đã tiếp nhận yêu cầu để xử lý, không bảo đảm tác vụ sẽ thành công. Client dùng `statusUrl` để theo dõi. `Retry-After` có thể gợi ý khoảng thời gian trước lần polling tiếp theo; giá trị cần phù hợp với tải và SLA.

Ví dụ controller:

```java
@RestController
@RequestMapping("/api/ai/jobs")
public class AiJobController {

    private final AiJobSubmissionService submissionService;

    public AiJobController(AiJobSubmissionService submissionService) {
        this.submissionService = submissionService;
    }

    @PostMapping
    public ResponseEntity<JobAcceptedResponse> submit(
        @RequestHeader("Idempotency-Key") String idempotencyKey,
        @Valid @RequestBody CreateAiJobRequest request,
        Authentication authentication
    ) {
        JobAcceptedResponse accepted = submissionService.submit(
            authentication.getName(), idempotencyKey, request
        );

        URI statusUri = URI.create("/api/ai/jobs/" + accepted.jobId());
        return ResponseEntity.accepted()
            .location(statusUri)
            .body(accepted);
    }
}
```

`CreateAiJobRequest` và `JobAcceptedResponse` là DTO do ứng dụng định nghĩa. Trong ứng dụng multi-tenant, tenant phải lấy từ security context đã xác thực và được backend kiểm tra, không tin `tenantId` tùy ý trong body.

## Idempotency khi client gửi lại yêu cầu

Client có thể timeout sau khi server đã tạo job nhưng chưa nhận được response. Nếu client gửi lại request, ứng dụng có thể tạo job trùng nếu không có idempotency.

Một `Idempotency-Key` giúp nhận diện các lần gửi lại cùng một ý định. Có thể tạo unique constraint theo cặp `(tenant_id, idempotency_key)` hoặc phạm vi phù hợp với nghiệp vụ.

Quy tắc thường gặp:

- Nếu key chưa tồn tại, tạo job mới.
- Nếu key đã tồn tại với cùng payload/operation, trả lại job hiện có.
- Nếu key đã tồn tại nhưng payload khác, trả lỗi conflict.
- Giới hạn thời gian lưu key theo chính sách chống trùng lặp.

Không dùng idempotency key do client gửi mà không gắn với tenant/owner và operation. Nếu key có phạm vi toàn hệ thống, người dùng khác có thể vô tình hoặc cố ý va chạm key.

## Phát job vào queue một cách đáng tin cậy

Một lỗi phổ biến là ghi job vào database rồi gửi message vào broker trong hai thao tác riêng. Nếu database commit thành công nhưng publish message thất bại, job nằm ở `QUEUED` nhưng không worker nào nhận. Nếu publish thành công nhưng database rollback, worker nhận một ID không tồn tại.

Với hệ thống cần độ bền cao, có thể dùng Transactional Outbox:

1. Trong một transaction database, tạo job `QUEUED` và một outbox event.
2. Commit transaction.
3. Một relay đọc outbox và publish message đến broker.
4. Sau khi publish được xác nhận, relay đánh dấu event đã gửi.
5. Worker nhận message, đọc job và xử lý idempotently.

```mermaid
flowchart LR
    A[API] --> T[DB transaction]
    T --> J[ai_job: QUEUED]
    T --> O[outbox_event]
    O --> R[Outbox relay]
    R --> Q[Message broker]
    Q --> W[Worker]
    W --> J
```

Outbox thường cung cấp giao nhận ít nhất một lần (at-least-once), không phải exactly-once end-to-end. Worker phải chịu được message trùng. Dùng unique job ID, trạng thái và claim atomic để không xử lý song song cùng một job ngoài ý muốn.

## Chọn cách chạy worker

Có nhiều mức triển khai khác nhau:

| Cách | Đặc điểm | Phù hợp khi |
|---|---|---|
| `@Async` + `TaskExecutor` | Chạy nền trong cùng tiến trình Spring Boot. | Tác vụ tương đối ngắn, có thể chấp nhận mất/khôi phục đơn giản khi tiến trình dừng. |
| `@Scheduled` poll database | Worker định kỳ tìm job đang chờ. | Hệ thống nhỏ, muốn ít thành phần hạ tầng hơn và có thể kiểm soát polling. |
| Message broker | Worker độc lập nhận job từ queue. | Cần scale worker, buffer tải, retry và vận hành bền vững hơn. |
| Workflow engine | Quản lý state, timer, retry, step và recovery. | Quy trình dài, nhiều bước, cần audit và điều phối phức tạp. |

`@Async` không tự tạo durable queue. Nếu ứng dụng restart, task đang chạy có thể bị mất giữa chừng. Một `Executor` có queue trong bộ nhớ cũng không thay thế broker hoặc outbox. Chọn mức độ bền vững theo hậu quả nếu job bị mất và khả năng khởi chạy lại.

## Ví dụ worker với `@Async`

Với ứng dụng nhỏ, có thể bắt đầu bằng `TaskExecutor` có giới hạn:

```java
@Configuration
@EnableAsync
public class AiJobExecutorConfiguration {

    @Bean("aiJobExecutor")
    ThreadPoolTaskExecutor aiJobExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("ai-job-");
        executor.initialize();
        return executor;
    }
}
```

Các giá trị là ví dụ, cần điều chỉnh theo quota provider, memory, CPU và thời gian xử lý. Queue hữu hạn giúp ứng dụng từ chối hoặc trì hoãn tải khi đã đầy thay vì nhận vô hạn công việc.

Worker có thể được gọi sau khi job đã lưu:

```java
@Service
public class AiJobWorker {

    private final AiJobService jobService;
    private final AiProcessingService processingService;

    public AiJobWorker(
        AiJobService jobService,
        AiProcessingService processingService
    ) {
        this.jobService = jobService;
        this.processingService = processingService;
    }

    @Async("aiJobExecutor")
    public void execute(UUID jobId) {
        if (!jobService.tryStart(jobId)) {
            return;
        }

        try {
            jobService.updateProgress(jobId, "PREPARING", 10);
            JobInput input = jobService.loadInput(jobId);

            jobService.checkCancellation(jobId);
            jobService.updateProgress(jobId, "AI_PROCESSING", 40);
            JobResult result = processingService.process(input);

            jobService.checkCancellation(jobId);
            String resultRef = jobService.storeResult(jobId, result);
            jobService.markSucceeded(jobId, resultRef);
        } catch (JobCancellationRequestedException ex) {
            jobService.markCancelled(jobId);
        } catch (Exception ex) {
            jobService.failOrScheduleRetry(jobId, ex);
        }
    }
}
```

Đây là skeleton minh họa. Các thao tác `tryStart`, `updateProgress`, `markSucceeded` và `failOrScheduleRetry` cần được thực hiện bằng transaction ngắn, có kiểm tra trạng thái/version. Không giữ transaction database mở trong lúc gọi model hoặc tải file. Với broker, worker nhận job ID từ message và gọi cùng logic xử lý; acknowledgement chỉ thực hiện sau khi trạng thái đã được lưu an toàn.

Lưu ý `@Async` thường dựa trên proxy của Spring. Gọi một method `@Async` từ method khác trong cùng bean (self-invocation) có thể không đi qua proxy và không chạy bất đồng bộ như mong đợi. Đặt worker ở bean riêng hoặc dùng executor trực tiếp theo một abstraction rõ ràng.

## Claim job để tránh hai worker xử lý cùng lúc

Khi có nhiều worker hoặc message bị gửi trùng, cần một thao tác claim atomic. Có thể dùng optimistic locking, row lock hoặc câu lệnh cập nhật có điều kiện.

Ví dụ logic ở mức SQL:

```sql
UPDATE ai_job
SET status = 'RUNNING',
    worker_id = :workerId,
    started_at = COALESCE(started_at, CURRENT_TIMESTAMP),
    heartbeat_at = CURRENT_TIMESTAMP,
    attempt = attempt + 1,
    version = version + 1
WHERE id = :jobId
  AND status IN ('QUEUED', 'RETRY_WAIT');
```

Worker chỉ tiếp tục khi số hàng được cập nhật là 1. Nếu bằng 0, job đã được worker khác claim, đã bị hủy hoặc không còn ở trạng thái có thể chạy.

Trong hệ thống có lease, worker giữ job đến một thời điểm `leaseUntil` và gia hạn heartbeat khi còn làm việc. Nếu worker chết, lease hết hạn để recovery worker có thể claim lại. Khi lease hết hạn, cần cân nhắc worker cũ có thể vẫn đang chạy do network partition; version/fencing token giúp ngăn worker cũ ghi đè trạng thái mới.

## Cập nhật tiến độ theo giai đoạn

Không phải tác vụ nào cũng có thể đo phần trăm chính xác. Với quy trình AI, số token còn lại hoặc thời gian provider chưa chắc dự đoán được. Có thể hiển thị giai đoạn thay vì một con số giả chính xác:

| Stage | Nội dung hiển thị |
|---|---|
| `QUEUED` | Đang chờ xử lý. |
| `LOADING_INPUT` | Đang chuẩn bị tài liệu. |
| `EXTRACTING` | Đang trích xuất nội dung. |
| `RETRIEVING` | Đang tìm ngữ cảnh liên quan. |
| `GENERATING` | Đang tạo kết quả bằng AI. |
| `VALIDATING` | Đang kiểm tra kết quả. |
| `STORING_RESULT` | Đang lưu kết quả. |
| `COMPLETED` | Đã hoàn tất. |

Nếu hiển thị `progress` từ 0 đến 100, hãy coi đó là ước lượng. Tiến độ nên tăng theo các bước có trọng số hợp lý, không nhất thiết tuyến tính theo thời gian. Không lùi phần trăm một cách khó hiểu trừ khi UI thể hiện rõ job đã chuyển sang lần thử mới.

Một API nội bộ có thể cung cấp:

```java
public record JobStatusResponse(
    UUID jobId,
    AiJobStatus status,
    String stage,
    Integer progress,
    int attempt,
    Instant createdAt,
    Instant startedAt,
    Instant finishedAt,
    String errorCode,
    String resultUrl
) {}
```

Không đưa stack trace, exception message từ provider, prompt hoặc dữ liệu nhạy cảm vào status DTO. `resultUrl` chỉ được tạo sau khi kiểm tra quyền; có thể là URL tải ngắn hạn hoặc endpoint nội bộ.

## Status API và polling

Client có thể kiểm tra trạng thái bằng endpoint:

```java
@GetMapping("/{jobId}")
public JobStatusResponse getStatus(
    @PathVariable UUID jobId,
    Authentication authentication
) {
    return jobQueryService.getStatusForOwner(jobId, authentication.getName());
}
```

`getStatusForOwner(...)` phải kiểm tra quyền sở hữu/tenant trước khi trả dữ liệu. Không dựa vào việc UUID khó đoán để thay thế authorization.

Polling đơn giản và dễ triển khai. Client có thể bắt đầu polling sau vài giây, tăng khoảng thời gian nếu job chưa hoàn tất và dừng khi nhận trạng thái terminal (`SUCCEEDED`, `FAILED`, `CANCELLED`). Dùng `ETag` hoặc `Last-Modified` nếu muốn giảm response không đổi. Đừng polling quá dày vì status endpoint cũng tiêu tốn database và tài nguyên.

Khi job hoàn tất, client gọi endpoint result hoặc theo `resultUrl`. Nếu kết quả lớn, trả file qua object storage hoặc download endpoint có quyền truy cập thay vì nhúng toàn bộ nội dung vào status response.

## SSE để gửi tiến độ

Nếu muốn client nhận cập nhật mà không polling liên tục, có thể dùng SSE. Server phát event khi trạng thái thay đổi:

```java
@GetMapping(value = "/{jobId}/events", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
public Flux<ServerSentEvent<JobStatusResponse>> events(
    @PathVariable UUID jobId,
    Authentication authentication
) {
    jobQueryService.assertCanRead(jobId, authentication.getName());

    return jobEventPublisher.eventsFor(jobId)
        .map(status -> ServerSentEvent.builder(status)
            .event("job-status")
            .id(status.jobId() + ":" + status.status() + ":" + status.progress())
            .build());
}
```

`jobEventPublisher` là abstraction do ứng dụng định nghĩa. SSE cần một nguồn event phát trạng thái, chẳng hạn broker, Redis pub/sub hoặc polling nội bộ. Với nhiều instance API, không nên chỉ giữ event trong bộ nhớ của một instance nếu client có thể kết nối đến instance khác.

SSE là kênh thông báo, không phải nguồn dữ liệu chuẩn. Database job vẫn là nơi lưu trạng thái có thẩm quyền. Khi client reconnect, dùng event ID hoặc đọc status endpoint để đồng bộ trạng thái mới nhất. Đừng giả định mọi event đều được giao đúng một lần.

## Hủy một job

API hủy có thể ghi nhận yêu cầu:

```http
POST /api/ai/jobs/{jobId}/cancel
```

Backend kiểm tra quyền và trạng thái. Nếu job còn `QUEUED` hoặc `RETRY_WAIT`, có thể chuyển thẳng sang `CANCELLED` và ngăn worker claim. Nếu đang `RUNNING`, chuyển sang `CANCEL_REQUESTED` để worker kiểm tra ở các checkpoint.

Ví dụ logic:

```java
public void requestCancellation(UUID jobId, String ownerId) {
    AiJob job = repository.findByIdAndOwnerId(jobId, ownerId)
        .orElseThrow(JobNotFoundException::new);

    switch (job.getStatus()) {
        case QUEUED, RETRY_WAIT -> job.markCancelled();
        case RUNNING -> job.markCancelRequested();
        case CANCEL_REQUESTED, CANCELLED -> { /* idempotent */ }
        case SUCCEEDED, FAILED -> throw new JobAlreadyFinishedException();
    }
}
```

Worker nên kiểm tra yêu cầu hủy giữa các bước và trước khi lưu kết quả cuối. Không phải provider nào cũng hỗ trợ hủy request đang chạy. Nếu provider không hỗ trợ cancellation, ứng dụng có thể ngừng chờ và bỏ kết quả khi nó về, nhưng chi phí phía provider có thể vẫn phát sinh.

Không đánh dấu `CANCELLED` ngay khi nhận POST nếu worker vẫn đang chạy và có thể tạo side effect. Trạng thái chỉ nên terminal khi hệ thống xác nhận đã dừng hoặc đã xử lý xong phần công việc không thể hủy.

## Retry và chính sách lỗi

Không retry mọi lỗi. Phân loại lỗi trước:

| Nhóm lỗi | Hướng xử lý |
|---|---|
| Timeout hoặc lỗi mạng tạm thời | Có thể retry với backoff và giới hạn số lần. |
| Provider rate limit | Tôn trọng `Retry-After` nếu có; giới hạn retry và quota. |
| Provider 5xx tạm thời | Có thể retry hoặc failover theo chính sách. |
| API key sai / lỗi xác thực | Đánh dấu lỗi cấu hình; không retry vô hạn. |
| Input sai hoặc vượt giới hạn | `FAILED` với mã lỗi đầu vào; yêu cầu sửa request. |
| Structured output không hợp lệ | Có thể thử sửa định dạng một lần nếu được thiết kế; nếu không thì review/failed. |
| Content policy refusal | Không lặp lại cùng request để né chính sách. |
| Lỗi nghiệp vụ hoặc quyền truy cập | Dừng và trả trạng thái phù hợp. |

Backoff có thể tăng theo cấp số nhân và thêm jitter để tránh nhiều worker retry cùng lúc. Cần giới hạn `maxAttempts`, thời gian chờ tối đa và deadline tổng. Nếu hết số lần thử, chuyển `FAILED` với `errorCode` nội bộ.

Không giữ worker thread ngủ lâu bằng `Thread.sleep()` để chờ retry nếu có thể lên lịch `nextAttemptAt` trong database hoặc dùng cơ chế retry của broker. Điều đó giúp giải phóng worker cho job khác.

## Phục hồi sau khi ứng dụng hoặc worker dừng

Một job có thể ở `RUNNING` khi worker bị kill, máy chủ restart hoặc kết nối mạng mất. Cần cơ chế phát hiện job bị bỏ dở:

- Worker cập nhật `heartbeatAt` định kỳ hoặc gia hạn lease.
- Recovery job tìm các bản ghi `RUNNING` có lease hết hạn.
- Kiểm tra worker/attempt trước đó và xác định bước có thể chạy lại.
- Chuyển job về `QUEUED` hoặc `RETRY_WAIT` nếu an toàn.
- Đưa job sang `FAILED` nếu đã hết số lần thử hoặc trạng thái không thể phục hồi.

Không chỉ dựa vào `startedAt` để kết luận worker chết; một tác vụ AI dài có thể vẫn đang hoạt động. Heartbeat và lease cần có thời hạn phù hợp với timeout provider và chu kỳ cập nhật.

Với quy trình nhiều bước, lưu checkpoint sau mỗi bước đã hoàn tất. Ví dụ, nếu đã tải và trích xuất tài liệu, retry không nhất thiết phải tải và trích xuất lại. Checkpoint cần ghi phiên bản input, prompt, model và output tham chiếu để tránh dùng dữ liệu cũ hoặc trộn kết quả của các lần thử khác nhau.

## Không giữ transaction database trong lúc gọi AI

Gọi provider là thao tác mạng có độ trễ và có thể thất bại. Không nên mở transaction database rồi giữ nó trong suốt thời gian chờ model.

Một cách tổ chức tốt:

1. Transaction ngắn: claim job và chuyển `RUNNING`.
2. Ngoài transaction: tải input, gọi model và xử lý dữ liệu.
3. Transaction ngắn: lưu output reference, cập nhật stage/progress hoặc trạng thái terminal.

Nếu cần ghi nhận từng bước, mỗi lần cập nhật là một transaction ngắn. Không giữ row lock hoặc database connection trong khi chờ provider.

## Idempotency của worker và side effect

Broker thường có thể giao message nhiều lần. Worker có thể chạy lại sau khi crash, ngay cả khi provider đã xử lý request nhưng ứng dụng chưa kịp lưu kết quả. Vì vậy, không nên giả định mỗi job chỉ được thực thi đúng một lần.

Các biện pháp:

- Claim job bằng cập nhật trạng thái atomic.
- Dùng `jobId` và `attempt` để nhận diện lần xử lý.
- Ghi checkpoint trước/sau những bước quan trọng.
- Dùng idempotency key cho thao tác ghi hoặc gọi dịch vụ ngoài nếu hỗ trợ.
- Kiểm tra kết quả đã tồn tại trước khi tạo lại.
- Tách bước sinh nội dung khỏi side effect như gửi email, thanh toán hoặc cập nhật đơn hàng.

Nếu model đã tạo output nhưng worker crash trước khi lưu, có thể phải gọi model lại và tạo chi phí lần nữa. Nếu bước tiếp theo có side effect, cần lưu trạng thái và idempotency riêng để không thực hiện lặp ngoài ý muốn.

## Lưu kết quả lớn

Kết quả AI có thể là văn bản dài, JSON, PDF, audio hoặc hình ảnh. Không nên lưu payload lớn vào cột status hoặc trả trực tiếp trong mọi lần polling.

Một thiết kế thường gặp:

- Lưu nội dung nhỏ trong database nếu phù hợp.
- Lưu file lớn trong object storage.
- Lưu `resultRef`, MIME type, kích thước, checksum và thời điểm tạo trong job record.
- Tạo download endpoint kiểm tra quyền hoặc URL ký số có thời hạn.
- Đặt retention và cleanup cho cả input lẫn output.

Không trả đường dẫn filesystem nội bộ cho client. `resultRef` là ID hoặc object key nội bộ; server tạo URL tải sau khi kiểm tra quyền.

## Bảo mật và quyền riêng tư

Job nền thường tồn tại lâu hơn một request HTTP và có thể chứa dữ liệu nhạy cảm. Cần kiểm soát:

- **Authorization:** chỉ owner/tenant được xem, hủy hoặc tải kết quả job.
- **Input storage:** mã hóa dữ liệu, phân quyền bucket và giới hạn thời gian lưu.
- **Prompt/data minimization:** chỉ gửi phần dữ liệu cần thiết cho model.
- **Provider policy:** chỉ dùng provider đã được phép xử lý loại dữ liệu đó.
- **Secret management:** không lưu API key trong job input hoặc log.
- **Status/error DTO:** chỉ trả mã lỗi và thông tin an toàn, không trả stack trace hay exception gốc.
- **Retention:** định nghĩa thời hạn cho input, output, transcript, event và log.
- **Audit:** ghi nhận ai tạo, xem, hủy hoặc tải job mà không log nội dung nhạy cảm mặc định.

ID job khó đoán không thay thế kiểm tra quyền. Mọi endpoint `GET`, `cancel`, `events` và `result` đều cần xác minh owner/tenant ở server.

## Giới hạn tải và công bằng giữa các tenant

Job nền giúp hấp thụ burst, nhưng queue không phải tài nguyên vô hạn. Cần đặt:

- Số job đang chờ tối đa toàn hệ thống và theo tenant.
- Số worker và concurrency theo loại model/provider.
- Rate limit cho submit endpoint.
- Giới hạn input size, số tài liệu, số trang, duration audio và token đầu ra.
- Deadline và max attempts.
- Ưu tiên job nếu sản phẩm có nhiều cấp dịch vụ.
- Chính sách từ chối hoặc trả `429/503` khi hệ thống quá tải.

Không để một tenant gửi hàng nghìn job chiếm toàn bộ queue. Có thể dùng quota, weighted scheduling hoặc queue riêng cho workload khác nhau.

## Quan sát job trong production

Các metric hữu ích:

- Số job theo từng trạng thái.
- Queue depth và tuổi của job cũ nhất.
- Thời gian từ submit đến start.
- Thời gian xử lý theo stage và tổng thời gian.
- Tỷ lệ thành công, thất bại, retry và cancellation.
- Số job bị recovery do lease hết hạn.
- Số lần provider timeout/rate limit và fallback.
- Token usage, chi phí ước tính và kích thước kết quả.
- Số worker hoạt động và concurrency theo provider.

Gắn `jobId`, `tenantId` đã giả danh hóa, `attempt`, provider/model và trace ID vào log/trace. Không log prompt, transcript, file gốc hoặc toàn bộ response nếu không có mục đích và chính sách rõ ràng.

Đặt cảnh báo cho queue tăng liên tục, job `RUNNING` không heartbeat, tỷ lệ lỗi tăng, retry bất thường và thời gian chờ vượt SLA. Trạng thái job nên đủ để hỗ trợ vận hành mà không cần đọc dữ liệu nhạy cảm.

## Kiểm thử công việc nền

Unit test nên kiểm tra:

1. Submit tạo đúng job và outbox event.
2. Cùng idempotency key và cùng payload trả lại job cũ.
3. Cùng key nhưng payload khác trả conflict.
4. Hai worker cùng claim một job: chỉ một worker thành công.
5. Chuyển trạng thái chỉ theo các cạnh hợp lệ.
6. Progress và stage được cập nhật đúng.
7. Lỗi tạm thời lên lịch retry; lỗi không retry chuyển `FAILED`.
8. Cancel khi queued, running và terminal có hành vi đúng.
9. Job stale được recovery theo lease/heartbeat.
10. Worker chạy lại không lặp side effect.
11. User khác không thể đọc, hủy hoặc tải kết quả.
12. Cleanup input/result theo retention.

Integration test nên xác minh database, outbox/broker, worker và status API phối hợp đúng. Có thể dùng provider giả để mô phỏng timeout, rate limit, response chậm và output lỗi. Chỉ dùng provider thật trong profile riêng với quota giới hạn và dữ liệu được phép.

## Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Job ở `QUEUED` mãi | Message không được publish hoặc worker không nhận. | Kiểm tra outbox relay, broker, queue và worker health. |
| Job ở `RUNNING` mãi | Worker chết hoặc không cập nhật heartbeat. | Dùng lease và recovery worker. |
| Job bị chạy hai lần | Message giao lại hoặc claim không atomic. | Claim có điều kiện, idempotency và checkpoint. |
| Client tạo nhiều job khi retry POST | Thiếu idempotency key. | Unique key theo tenant/operation và trả job hiện có. |
| Hủy job nhưng provider vẫn chạy | Adapter/provider không hỗ trợ cancellation tức thời. | Dùng cooperative cancellation và bỏ kết quả khi về; ghi nhận chi phí có thể phát sinh. |
| Polling gây tải database | Client polling quá thường xuyên. | Tăng interval, dùng ETag hoặc SSE. |
| Kết quả lớn làm response chậm | Nhúng payload vào status API. | Lưu object storage và trả download reference. |
| Một tenant chiếm queue | Không có quota hoặc fairness. | Rate limit, per-tenant queue/concurrency và giới hạn submit. |

## Checklist thiết kế

- [ ] Tác vụ thực sự cần chạy nền và có tiêu chí hoàn tất rõ ràng.
- [ ] Job có ID, owner/tenant, trạng thái, stage và timestamp.
- [ ] State transition được kiểm soát ở backend.
- [ ] Submit dùng idempotency key.
- [ ] Job và event được lưu/phát đáng tin cậy theo mức độ bền vững cần thiết.
- [ ] Worker claim atomic và chịu được message trùng.
- [ ] Gọi AI ngoài transaction database.
- [ ] Có timeout, retry có giới hạn, backoff và checkpoint.
- [ ] Có heartbeat/lease và recovery cho worker chết.
- [ ] Có status API và polling/SSE phù hợp.
- [ ] Cancellation là cooperative và phản ánh đúng trạng thái.
- [ ] Kết quả lớn được lưu ngoài status response.
- [ ] Kiểm tra quyền trên status, event, cancel và result endpoint.
- [ ] Có quota, concurrency limit, retention và observability.

## Ghi nhớ

- Job nền giúp xử lý tác vụ AI dài mà không giữ request HTTP mở; API thường trả `202 Accepted` cùng job ID.
- Job cần trạng thái tường minh, stage, timestamp, attempt và tham chiếu input/result.
- `@Async` chỉ chạy trong tiến trình, không phải durable queue; workload cần độ bền cao nên dùng broker/outbox hoặc workflow engine phù hợp.
- Dùng idempotency, atomic claim, lease/heartbeat và checkpoint để chịu được message trùng và worker restart.
- Không giữ transaction database trong lúc gọi model; cập nhật trạng thái bằng các transaction ngắn.
- Polling hoặc SSE dùng để thông báo tiến độ; database vẫn là nguồn trạng thái chuẩn.
- Cancellation cần được xử lý hợp tác; không giả định provider dừng ngay khi client gửi yêu cầu hủy.
- Bảo vệ owner/tenant, dữ liệu input/result, provider policy, retention và giới hạn tải.
