# Handling Long-Running Tasks with Background Jobs and Clear State

## Lesson Objectives

After this lesson, you will be able to:

- Recognize when a Spring AI task should run in the background rather than holding an HTTP request open.
- Design a job record with ID, status, progress, attempt count, and result references.
- Organize the submit, queue, worker, and status API flow in Spring Boot.
- Distinguish in-process `@Async` from a durable job queue.
- Implement valid state transitions, idempotency, bounded retries, and recovery mechanisms.
- Deliver progress updates via polling or Server-Sent Events (SSE).
- Handle cancellation, timeouts, provider errors, and side effects in an AI workflow.
- Protect data, enforce load limits, and observe job behavior in production.

## Why Should Long AI Tasks Run in the Background?

A simple chat call may finish in a few seconds. However, many AI tasks take significantly longer, such as:

- Analyzing hundreds of document pages and generating a report.
- Transcribing a long audio recording, chunking it, and merging transcripts.
- Processing multiple images or documents in a single request.
- Running multi-step RAG, invoking the model multiple times, and validating results.
- Generating content, exporting files, and saving results into downstream systems.
- Running batch processing across many records or customers.

Holding an HTTP request open for that entire duration exposes users to browser, gateway, load-balancer, or server timeouts. Request threads stay occupied longer as well. When many users submit work simultaneously, the application can quickly exhaust threads, connections, or provider quotas.

With background jobs, the API accepts the request quickly, creates an identifiable job, and returns the job ID. A worker processes the task independently and updates status. Clients can check progress, receive notifications upon completion, and download the result afterward.

```mermaid
sequenceDiagram
    participant U as Client
    participant A as Spring Boot API
    participant D as Job Database
    participant Q as Queue
    participant W as Worker
    participant AI as Spring AI Provider
    U->>A: POST /api/ai/jobs
    A->>D: Create QUEUED job
    A->>Q: Publish job ID
    A-->>U: 202 Accepted + job ID
    Q->>W: Receive job
    W->>D: Transition to RUNNING
    W->>AI: Call ChatClient / model
    AI-->>W: Result
    W->>D: Save result, SUCCEEDED
    U->>A: GET /api/ai/jobs/{id}
    A->>D: Read status
    A-->>U: SUCCEEDED + result reference
```

## When Should You Use a Background Job?

Consider a background job when one or more of these signs apply:

- Processing time may exceed normal HTTP timeouts.
- The task involves multiple steps or processes multiple documents.
- You need retries, resumption after server restarts, or progress tracking.
- The user does not need to hold a connection open throughout execution.
- Results must be stored and retrieved later.
- You need to bound concurrency, enforce quotas, or distribute load across workers.
- You may need to cancel, pause, or inspect job status.

Not every model call needs a job. A short question that responds quickly and can be returned directly usually fits request-response. Background jobs add a database, state machine, queue, and operational overhead; use them when the gains in durability, observability, or load management justify that complexity.

## Explicit Job Model and States

A job needs a stable ID and unambiguous states. For example:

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

Meaning of each status:

| Status | Meaning |
|---|---|
| `QUEUED` | Accepted and waiting for a worker. |
| `RUNNING` | Claimed by a worker and actively processing. |
| `RETRY_WAIT` | Current attempt failed in a retryable way; waiting for the next attempt. |
| `CANCEL_REQUESTED` | User requested cancellation; worker should stop at a safe checkpoint. |
| `SUCCEEDED` | Completed and result saved successfully. |
| `FAILED` | Could not complete after applying the retry policy. |
| `CANCELLED` | Worker confirmed stopping in response to cancellation. |

`CANCEL_REQUESTED` differs from `CANCELLED`: requesting cancellation does not mean the model/provider stopped immediately. Likewise, `RETRY_WAIT` separates a transient failure from a terminal failure.

### State Transition Rules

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
    CANCEL_REQUESTED --> SUCCEEDED: completed before cancellation took effect
```

This is a sample state machine. Your system must clearly define what happens if cancellation arrives right as a job completes, a worker dies mid-execution, or a retry is scheduled. Never let clients send an arbitrary status string to update a job; the backend alone governs valid state transitions.

## Designing the Job Record

A job record may store:

| Field | Purpose |
|---|---|
| `id` | Unique identifier for looking up the job. |
| `tenantId` / `ownerId` | Owner and access boundary. |
| `idempotencyKey` | Prevents creating duplicate jobs for retried submissions. |
| `status` | Current status. |
| `stage` | Current processing stage, e.g., `EXTRACTING`, `RETRIEVING`, `GENERATING`. |
| `progress` | Estimated progress percentage, if meaningfully computable. |
| `attempt` | Number of worker attempts so far. |
| `createdAt`, `startedAt`, `finishedAt` | Lifecycle timestamps. |
| `heartbeatAt` | Last timestamp when the worker reported it is alive. |
| `workerId` / `leaseUntil` | Worker holding the processing lock and lease expiration time. |
| `inputRef` | Reference to securely stored input. |
| `resultRef` | Reference to stored output. |
| `errorCode` | Internal error code safe for display. |
| `version` | Optimistic lock/version to prevent overwriting concurrent updates. |

Simplified entity example:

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

This is an illustrative skeleton; add constructors, accessors, mappings, and indexes suited to your database. You do not need to store raw prompts or audio/document payloads directly in the job table. For large payloads, store them in object storage or a controlled repository and keep `inputRef`/`resultRef`.

## Submitting Jobs and Returning `202 Accepted`

The job-creation API should acknowledge receipt of the request without pretending the work is already finished. A common contract:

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

`202 Accepted` means the system has accepted the request for processing; it does not guarantee the task will succeed. Clients follow `statusUrl` to track progress. `Retry-After` can suggest an interval before the next poll; choose a value aligned with load and SLA.

Example controller:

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

`CreateAiJobRequest` and `JobAcceptedResponse` are application-defined DTOs. In multi-tenant applications, derive the tenant from the authenticated security context and verify it on the backend rather than trusting an arbitrary `tenantId` in the request body.

## Idempotency When Clients Resend Requests

A client may time out after the server created the job but before receiving the response. If the client retries the request, the application could create duplicate jobs without idempotency.

An `Idempotency-Key` identifies retries of the same intent. You can enforce a unique constraint on `(tenant_id, idempotency_key)` or a scope matching your business rules.

Common rules:

- If the key does not exist yet, create a new job.
- If the key exists with the same payload/operation, return the existing job.
- If the key exists with a different payload, return a conflict error.
- Bound key retention according to your deduplication policy.

Never accept a client-supplied idempotency key without scoping it to the tenant/owner and operation. If keys are global across the system, other users could accidentally or intentionally collide on keys.

## Publishing Jobs to a Queue Reliably

A common bug is writing the job to the database and publishing a message to the broker in two separate operations. If the database commits but publishing fails, the job sits in `QUEUED` with no worker picking it up. If publishing succeeds but the database rolls back, the worker receives a nonexistent ID.

For high durability, use the Transactional Outbox pattern:

1. Within a single database transaction, insert the `QUEUED` job and an outbox event.
2. Commit the transaction.
3. A relay reads the outbox and publishes the message to the broker.
4. Once publishing is confirmed, the relay marks the event as sent.
5. The worker receives the message, loads the job, and processes it idempotently.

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

An outbox typically provides at-least-once delivery, not end-to-end exactly-once. Workers must tolerate duplicate messages. Use a unique job ID, explicit state checks, and atomic claiming to prevent unintended parallel execution of the same job.

## Choosing How to Run Workers

Several implementation levels exist:

| Approach | Characteristics | Suitable When |
|---|---|---|
| `@Async` + `TaskExecutor` | Runs in the background inside the same Spring Boot process. | Tasks are relatively short and simple loss/recovery on process stop is acceptable. |
| `@Scheduled` database polling | Workers periodically query for pending jobs. | Small systems wanting minimal infrastructure and controllable polling. |
| Message broker | Independent workers consume jobs from a queue. | You need worker scaling, load buffering, retries, and durable operations. |
| Workflow engine | Manages state, timers, retries, steps, and recovery. | Long, multi-step processes needing auditing and complex orchestration. |

`@Async` does not create a durable queue on its own. If the application restarts, in-flight tasks may be lost mid-way. An in-memory `Executor` queue does not replace a broker or outbox either. Choose durability based on the impact of losing a job and recovery requirements.

## Example Worker with `@Async`

For smaller applications, you can start with a bounded `TaskExecutor`:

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

These numbers are examples; tune them for provider quotas, memory, CPU, and processing times. A bounded queue lets the application reject or defer excess load when full instead of accepting unbounded work.

The worker can be invoked after the job is saved:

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

This is an illustrative skeleton. Operations like `tryStart`, `updateProgress`, `markSucceeded`, and `failOrScheduleRetry` should run in short transactions with status/version checks. Do not keep a database transaction open while calling the model or loading files. With a broker, the worker receives the job ID from the message and calls the same processing logic; acknowledge the message only after state has been safely persisted.

Note that `@Async` typically relies on Spring proxies. Calling an `@Async` method from another method on the same bean (self-invocation) bypasses the proxy and will not execute asynchronously. Place the worker in a separate bean or invoke the executor directly behind a clear abstraction.

## Claiming Jobs to Prevent Concurrent Duplicate Processing

When multiple workers exist or messages are redelivered, you need an atomic claim operation. Use optimistic locking, row locks, or a conditional update statement.

Example SQL-level logic:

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

The worker proceeds only when the updated row count is 1. If it is 0, another worker already claimed the job, it was cancelled, or it is no longer runnable.

In lease-based systems, a worker holds the job until `leaseUntil` and renews its heartbeat while working. If the worker dies, the lease expires so a recovery worker can reclaim it. When a lease expires, remember the old worker might still be running due to a network partition; versions or fencing tokens prevent the stale worker from overwriting newer state.

## Updating Progress by Stage

Not every task can report an accurate percentage. In AI pipelines, remaining tokens or provider latency may be unpredictable. You can display named stages instead of fake precision:

| Stage | Display Meaning |
|---|---|
| `QUEUED` | Waiting for processing. |
| `LOADING_INPUT` | Preparing documents. |
| `EXTRACTING` | Extracting content. |
| `RETRIEVING` | Finding relevant context. |
| `GENERATING` | Generating results with AI. |
| `VALIDATING` | Validating output. |
| `STORING_RESULT` | Saving results. |
| `COMPLETED` | Completed. |

If you display `progress` from 0 to 100, treat it as an estimate. Progress should advance across weighted steps rather than assuming linear time. Avoid confusingly moving percentages backward unless the UI clearly shows the job entered a new attempt.

An internal API might expose:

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

Do not put stack traces, provider exception messages, prompts, or sensitive data in the status DTO. Generate `resultUrl` only after checking permissions; it may be a short-lived signed download URL or a protected internal endpoint.

## Status API and Polling

Clients can query status via an endpoint:

```java
@GetMapping("/{jobId}")
public JobStatusResponse getStatus(
    @PathVariable UUID jobId,
    Authentication authentication
) {
    return jobQueryService.getStatusForOwner(jobId, authentication.getName());
}
```

`getStatusForOwner(...)` must verify ownership/tenant access before returning data. Never rely on hard-to-guess UUIDs as a substitute for authorization.

Polling is simple and easy to implement. Clients can start polling after a few seconds, back off intervals while the job is unfinished, and stop on terminal states (`SUCCEEDED`, `FAILED`, `CANCELLED`). Use `ETag` or `Last-Modified` to cut down unchanged responses. Avoid aggressive polling because the status endpoint still consumes database and server resources.

Once the job finishes, the client calls the result endpoint or follows `resultUrl`. For large outputs, serve files from object storage or an authorized download endpoint instead of embedding the entire payload in the status response.

## SSE for Progress Updates

If clients need updates without continuous polling, use SSE. The server pushes events as status changes:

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

`jobEventPublisher` is an application-defined abstraction. SSE requires a source of status change events, such as a broker, Redis pub/sub, or internal polling. Across multiple API instances, do not keep events only in one instance's memory if clients may connect to another instance.

SSE is a notification channel, not the source of truth. The job database remains the authoritative state store. On reconnect, use event IDs or query the status endpoint to synchronize the latest state. Never assume every event is delivered exactly once.

## Cancelling a Job

A cancellation endpoint can record the request:

```http
POST /api/ai/jobs/{jobId}/cancel
```

The backend checks permissions and current state. If the job is still `QUEUED` or `RETRY_WAIT`, it can transition directly to `CANCELLED` and prevent workers from claiming it. If it is `RUNNING`, transition to `CANCEL_REQUESTED` so the worker checks at checkpoints.

Example logic:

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

Workers should check for cancellation between steps and before persisting final results. Not every provider supports cancelling an in-flight request. If the provider does not support cancellation, the application can stop waiting and discard the result when it arrives, though provider charges may still apply.

Do not mark a job `CANCELLED` immediately upon receiving `POST` while a worker is still running and might execute side effects. Transition to the terminal state only once the system confirms the worker has stopped or finished non-cancellable work.

## Retries and Error Policies

Do not retry every error. Classify errors first:

| Error Category | Handling Approach |
|---|---|
| Timeout or transient network error | May retry with backoff and a cap on attempts. |
| Provider rate limit | Honor `Retry-After` if present; bound retries and quotas. |
| Transient provider 5xx | May retry or fail over according to policy. |
| Invalid API key / auth failure | Flag as configuration error; do not retry endlessly. |
| Invalid or oversized input | Mark `FAILED` with an input error code; require fixing the request. |
| Invalid structured output | May attempt a single repair retry if designed for it; otherwise review/fail. |
| Content policy refusal | Do not repeat the same request to evade policy. |
| Business or permission error | Stop and return the appropriate status. |

Backoff can grow exponentially with jitter so multiple workers do not retry simultaneously. Cap `maxAttempts`, maximum wait time, and overall deadline. Once attempts are exhausted, transition to `FAILED` with an internal `errorCode`.

Do not block a worker thread with `Thread.sleep()` waiting for a retry when you can schedule `nextAttemptAt` in the database or use broker retry delays. That frees the worker for other jobs.

## Recovering After Application or Worker Shutdown

A job can be left `RUNNING` when a worker is killed, a server restarts, or the network drops. You need a mechanism to detect abandoned jobs:

- Workers periodically update `heartbeatAt` or renew their lease.
- A recovery job finds `RUNNING` records with expired leases.
- Inspect the prior worker/attempt and determine which steps can safely rerun.
- Return the job to `QUEUED` or `RETRY_WAIT` if safe.
- Move the job to `FAILED` if attempts are exhausted or state cannot be recovered.

Do not rely solely on `startedAt` to assume a worker died; a long AI task may still be active. Heartbeats and leases should align with provider timeouts and update intervals.

For multi-step pipelines, save checkpoints after each completed step. For example, if documents were already downloaded and extracted, a retry does not necessarily need to download and extract again. Checkpoints should record input version, prompt version, model, and output references to avoid mixing stale data or outputs from different attempts.

## Do Not Hold Database Transactions Open During AI Calls

Calling a provider is a network operation with high latency and failure risk. Never open a database transaction and hold it open while waiting for the model.

A sound structure:

1. Short transaction: claim the job and transition to `RUNNING`.
2. Outside any transaction: load inputs, call the model, and process data.
3. Short transaction: save output references, update stage/progress, or set terminal status.

If you record intermediate steps, make each update its own short transaction. Never hold row locks or database connections open while waiting on a provider.

## Worker Idempotency and Side Effects

Brokers can frequently deliver messages more than once. A worker may also restart after a crash even when the provider processed the call before the application saved the result. Never assume a job executes strictly once.

Safeguards:

- Claim jobs with atomic state updates.
- Use `jobId` and `attempt` to identify each execution.
- Save checkpoints before/after critical steps.
- Use idempotency keys on writes or external service calls when supported.
- Check whether the result already exists before regenerating.
- Separate content generation from side effects like sending emails, charging payments, or updating orders.

If the model produced output but the worker crashed before saving, calling the model again may incur another charge. If subsequent steps perform side effects, track state and idempotency separately so they are not executed twice by mistake.

## Storing Large Results

AI outputs can be long text, JSON, PDFs, audio, or images. Do not stuff large payloads into status columns or return them on every poll response.

A common design:

- Store small results in the database if appropriate.
- Store large files in object storage.
- Store `resultRef`, MIME type, size, checksum, and creation timestamp in the job record.
- Expose an authorized download endpoint or short-lived signed URL.
- Enforce retention and cleanup for both inputs and outputs.

Never expose internal filesystem paths to clients. `resultRef` is an internal ID or object key; the server mints a download URL only after checking permissions.

## Security and Privacy

Background jobs outlive a single HTTP request and may hold sensitive data. Enforce controls across:

- **Authorization:** only the owner/tenant may view, cancel, or download job results.
- **Input storage:** encrypt data, restrict bucket permissions, and limit retention.
- **Prompt/data minimization:** send only the data needed by the model.
- **Provider policy:** use only providers approved for that data classification.
- **Secret management:** never store API keys in job inputs or logs.
- **Status/error DTOs:** return only safe error codes and messages, never stack traces or raw exceptions.
- **Retention:** define lifetimes for inputs, outputs, transcripts, events, and logs.
- **Audit:** record who created, viewed, cancelled, or downloaded a job without logging sensitive payloads by default.

An unpredictable job ID does not replace authorization. Every `GET`, `cancel`, `events`, and `result` endpoint must verify owner/tenant access on the server.

## Load Limiting and Tenant Fairness

Background jobs absorb bursts, but a queue is not an infinite resource. Configure:

- Maximum pending jobs system-wide and per tenant.
- Worker counts and concurrency limits per model/provider.
- Rate limits on the submission endpoint.
- Limits on input size, document count, page count, audio duration, and output tokens.
- Overall deadlines and maximum attempts.
- Job priorities if the product offers multiple service tiers.
- Rejection or `429`/`503` policies when the system is overloaded.

Do not let a single tenant enqueue thousands of jobs and starve the entire queue. Use quotas, weighted scheduling, or separate queues for distinct workloads.

## Observing Jobs in Production

Useful metrics:

- Job counts by status.
- Queue depth and age of the oldest queued job.
- Time from submission to start.
- Processing duration by stage and total duration.
- Success, failure, retry, and cancellation rates.
- Count of jobs recovered after lease expiration.
- Provider timeout/rate-limit and fallback counts.
- Token usage, estimated cost, and result sizes.
- Active worker counts and concurrency per provider.

Attach `jobId`, pseudonymized `tenantId`, `attempt`, provider/model, and trace ID to logs/traces. Do not log prompts, transcripts, source files, or full responses without an explicit purpose and policy.

Set alerts for growing queues, `RUNNING` jobs missing heartbeats, rising error rates, abnormal retries, and SLA wait-time breaches. Job state should support operations debugging without inspecting sensitive payloads.

## Testing Background Jobs

Unit tests should verify:

1. Submission creates the job and outbox event properly.
2. Duplicate `Idempotency-Key` with the same payload returns the existing job.
3. Same key with a different payload returns a conflict.
4. Two workers claiming one job: only one succeeds.
5. State transitions follow only valid edges.
6. Progress and stage update accurately.
7. Transient errors schedule retries; non-retryable errors move to `FAILED`.
8. Cancelling when queued, running, and terminal behaves properly.
9. Stale jobs are recovered based on leases/heartbeats.
10. Worker reruns do not duplicate side effects.
11. Other users cannot read, cancel, or download results.
12. Input/result cleanup honors retention policies.

Integration tests should verify that the database, outbox/broker, workers, and status API work together. Use a fake provider to simulate timeouts, rate limits, slow responses, and malformed outputs. Run against a real provider only in a dedicated profile with bounded quota and approved test data.

## Common Pitfalls

| Symptom | Possible Cause | Remedy |
|---|---|---|
| Job stays `QUEUED` forever | Message not published or worker not consuming. | Check outbox relay, broker, queue, and worker health. |
| Job stays `RUNNING` forever | Worker crashed or stopped updating heartbeat. | Add leases and a recovery worker. |
| Job runs twice | Message redelivered or non-atomic claim. | Use conditional claims, idempotency, and checkpoints. |
| Client creates duplicate jobs on POST retry | Missing idempotency key. | Enforce unique key per tenant/operation and return existing job. |
| Job cancelled but provider keeps running | Adapter/provider lacks immediate cancellation. | Use cooperative cancellation and discard results; note cost may still apply. |
| Polling overloads the database | Clients poll too aggressively. | Increase interval, use `ETag`, or switch to SSE. |
| Large results slow down status responses | Embedding payload in status API. | Store in object storage and return a download reference. |
| One tenant starves the queue | Missing quotas or fairness controls. | Enforce rate limits, per-tenant queues/concurrency, and submission caps. |

## Design Checklist

- [ ] The task genuinely needs background execution and has clear completion criteria.
- [ ] Jobs carry ID, owner/tenant, status, stage, and timestamps.
- [ ] State transitions are controlled strictly on the backend.
- [ ] Submissions use an idempotency key.
- [ ] Jobs and events are stored/published reliably for the required durability level.
- [ ] Worker claiming is atomic and tolerates duplicate messages.
- [ ] AI calls run outside database transactions.
- [ ] Timeouts, bounded retries, backoff, and checkpoints are implemented.
- [ ] Heartbeats/leases and recovery handle dead workers.
- [ ] Status API and polling/SSE fit client needs.
- [ ] Cancellation is cooperative and reflects actual state.
- [ ] Large results are stored outside the status response.
- [ ] Authorization is enforced across status, events, cancel, and result endpoints.
- [ ] Quotas, concurrency limits, retention, and observability are in place.

## Takeaways

- Background jobs handle long AI tasks without holding HTTP requests open; APIs typically return `202 Accepted` with a job ID.
- Jobs need explicit states, stages, timestamps, attempt counts, and input/result references.
- `@Async` runs only in-process and is not a durable queue; high-durability workloads need a broker/outbox or suitable workflow engine.
- Combine idempotency, atomic claiming, leases/heartbeats, and checkpoints to survive duplicate messages and worker restarts.
- Never hold database transactions open during model calls; update state in short transactions.
- Polling or SSE delivers progress notifications; the database remains the authoritative state store.
- Handle cancellation cooperatively; never assume the provider stops immediately when a client cancels.
- Protect owner/tenant boundaries, input/result data, provider policies, retention, and load limits.
