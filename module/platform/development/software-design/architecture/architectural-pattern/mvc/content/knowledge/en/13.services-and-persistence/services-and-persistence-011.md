# Moving Long-Running Work Outside UI Request Handling

In the **MODEL_VIEW_CONTROLLER** module, the Controller receives requests, invokes the application layer or Model, and returns a response to a browser or API client. Some operations finish quickly, while others take significant time: exporting large reports, importing datasets, processing images/video, aggregating thousands of records, or calling multiple external services. Keeping all of that work inside request-handling time forces users to wait and risks HTTP connections timing out before the job finishes.

For suitable tasks, the application should accept the request quickly, persist a trackable job, and hand long-running execution to a worker running outside the UI request flow. The Controller replies that the request has been accepted; the interface displays status and lets users view results once completed. This structure makes MVC flows respond faster and decouples job lifecycles from individual HTTP request lifecycles.

## 1. When Should Work Be Moved Out of the Request?

In standard synchronous handling, a request finishes only after the entire operation completes. That flow fits short, bounded tasks needing immediate results, such as reading a page of data or updating a simple field.

Consider background processing when a task:

- Has long or unpredictable execution time, such as generating reports from millions of rows.
- Processes many records, converts large files, or provisions many resources.
- Calls multiple external services and may need retries when services are temporarily unavailable.
- Does not need to return the final outcome immediately in the initiating request's response.
- Can continue after the user closes the tab or loses connectivity.
- Needs progress tracking, history, failure states, or re-run capability.

Not every slow operation belongs in a queue. If the user needs an immediate result and the work has a small bound, synchronous processing can be simpler and easier to reason about. Before moving work to the background, weigh the operational cost of queues, workers, state persistence, and error handling against the benefits.

## 2. Why Shouldn't Requests Stay Open Too Long?

An HTTP request often passes through browsers, proxies, load balancers, web servers, and the application. Each layer may enforce its own timeouts. When work drags on, several problems arise:

- **Timeouts:** clients or proxies close connections before the server finishes.
- **Resource holding:** request-handling threads, connection pools, or related resources stay occupied for long durations.
- **Poor user experience:** users cannot tell whether the job is still running, failed, or safe to retry.
- **Hard recovery:** if the application process restarts, in-memory-only work is lost.
- **Hard retry control:** users click submit again when no response arrives, causing duplicate runs.
- **Poor observability:** logs from a single long request are insufficient to track job progress and attempts.

A dropped response does not prove server-side work stopped. Therefore, never use HTTP connection state as the source of truth for the business status of a long-running task.

## 3. Background Processing Model: Accept, Enqueue, and Execute

A common pattern splits work into three parts:

1. **Accept request:** the Controller authenticates the request, checks permissions and inputs, and calls a use case to create a job.
2. **Persist and enqueue:** the application layer saves job metadata with its initial state, then dispatches a message notifying workers there is work to process.
3. **Execute:** a worker picks up the job, loads needed data, performs business logic, saves results or errors, and updates status.

~~~mermaid
flowchart LR
    U[User] --> C[Controller]
    C --> A[Job acceptance use case]
    A --> J[(Job store)]
    A --> Q[Queue]
    Q --> W[Background worker]
    W --> D[(Database / file storage)]
    W --> J
    U --> S[Job status page]
    S --> C2[Job status Controller]
    C2 --> J
    C2 --> U
~~~

The Controller initiates the job and returns early. The worker executes the work within its own lifecycle. The status page reads progress from storage so users can leave and return later.

Queues and job stores play distinct roles:

- **Queue** signals that work awaits processing, often supporting distribution, retries, and worker coordination.
- **Job store** stores queryable state such as requester, creation timestamp, current status, progress, and result reference.

A small system can use a database table as a job queue; a larger system can use a message broker. Choose based on durability, throughput, retry capabilities, and operational complexity.

## 4. Lifecycle of a Job

Jobs need clearly defined states so Controllers, workers, and Views share the exact same semantics. A basic state set:

| Status | Meaning | Typical Next Action |
| --- | --- | --- |
| `QUEUED` | Accepted, waiting for a worker | Worker claims job |
| `RUNNING` | Worker is processing | Update progress or finish |
| `SUCCEEDED` | Completed successfully | Allow viewing or downloading result |
| `FAILED` | Processing failed | Show safe message, allow re-run request if appropriate |
| `CANCEL_REQUESTED` | Cancellation request received | Worker checks and stops safely |
| `CANCELLED` | Cancelled | Terminated |

State transitions must be controlled. For example, a job must not transition from `FAILED` back to `SUCCEEDED` simply because a late status update arrives. If retries are supported, create a new run or transition back to `QUEUED` according to documented rules.

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    QUEUED --> CANCELLED
    RUNNING --> CANCEL_REQUESTED
    CANCEL_REQUESTED --> CANCELLED
    CANCEL_REQUESTED --> SUCCEEDED
    FAILED --> QUEUED: Retry accepted
~~~

This diagram is illustrative. Some systems forbid cancellation after a worker begins; others accept cancellation requests and stop only at safe checkpoints. Clearly define valid transitions and who is permitted to request them.

## 5. Responding with HTTP 202 Accepted

For APIs, when the server has accepted a request without yet finishing the work, **202 Accepted** is usually appropriate. It indicates the request was accepted for processing; it does not assert the work has succeeded.

Example Controller:

~~~java
@RestController
@RequestMapping("/api/exports")
public class ExportController {
    private final RequestExportUseCase requestExport;

    public ExportController(RequestExportUseCase requestExport) {
        this.requestExport = requestExport;
    }

    @PostMapping
    public ResponseEntity<JobAcceptedResponse> create(
            @Valid @RequestBody ExportRequest request,
            @AuthenticationPrincipal AppPrincipal principal) {
        JobId jobId = requestExport.execute(
                principal.userId(),
                request.toCommand()
        );

        URI statusUri = URI.create("/api/jobs/" + jobId.value());
        JobAcceptedResponse body = new JobAcceptedResponse(
                jobId.value(),
                "QUEUED",
                statusUri.toString()
        );

        return ResponseEntity.accepted()
                .location(statusUri)
                .body(body);
    }
}
~~~

A Response DTO can be defined as:

~~~java
public record JobAcceptedResponse(
        String jobId,
        String status,
        String statusUrl
) {}
~~~

The client receives the ID and URL to poll status. The status endpoint can return `200 OK` with current state, whereas the job creation endpoint returned `202 Accepted`. Never return `200` with a "completed" message while the worker has not finished.

## 6. Storing Jobs and Job Messages

A job typically needs to persist a minimal set of fields:

| Field | Purpose |
| --- | --- |
| `id` | Unique identifier of the job |
| `type` | Job type, e.g., `ORDER_EXPORT` |
| `requested_by` | Initiating user |
| `tenant_id` | Organization scope if multi-tenant |
| `status` | Current status |
| `created_at`, `started_at`, `finished_at` | Tracking timestamps |
| `progress` | Progress if reliably measurable |
| `result_ref` | Reference to saved file or outcome |
| `error_code` | Safe error code for display or support lookup |
| `attempt` | Number of worker attempts |

Queue messages should contain the job ID or minimal command for the worker to load needed data. Avoid stuffing full entities, HTTP requests, sessions, or principal objects into messages. Those objects can be large, serialize poorly, or hold sensitive data.

Example command:

~~~java
public record ExportOrdersCommand(
        JobId jobId,
        UserId requestedBy,
        TenantId tenantId,
        Instant requestedAt
) {}
~~~

The worker uses `jobId` to fetch the persisted job configuration, then queries data scoped to `requestedBy` and `tenantId`. Job input parameters should be persisted as a snapshot or stable reference if results must reflect state at the time the user submitted the request.

## 7. Preventing Lost Jobs Between Persistence and Queueing

A common mistake is saving a job to the database and publishing a message separately:

1. Database commits the job successfully.
2. Application fails before publishing the message.
3. The job remains `QUEUED` forever, yet no worker ever receives notification.

The reverse can happen too: a message is published, then the job-saving transaction rolls back. A worker receives the message and finds no valid job.

For high-reliability systems, use a **Transactional Outbox**. Within the same database transaction, the application persists the job and an outbox record. A publisher reads the outbox and sends messages to the queue; upon success, it marks the record published. Thus, the intent to enqueue is durably saved alongside job creation.

~~~mermaid
sequenceDiagram
    participant C as Controller
    participant A as Application service
    participant DB as Database
    participant P as Outbox publisher
    participant Q as Queue
    participant W as Worker
    C->>A: Request job creation
    A->>DB: BEGIN
    A->>DB: INSERT job (QUEUED)
    A->>DB: INSERT outbox event
    A->>DB: COMMIT
    P->>DB: Read unpublished outbox
    P->>Q: Publish JobRequested
    Q-->>W: Deliver message
    P->>DB: Mark outbox published
    W->>DB: Update job status
~~~

The publisher can send duplicates if the process crashes after publishing and before marking the outbox. Therefore, workers still need to handle duplicate messages safely. Outbox avoids losing publish intent, though it does not automatically deliver strictly-once guarantees across the entire workflow.

## 8. How Workers Execute Jobs

A worker is the component executing background tasks. It can run in the same application on a separate executor, or as an independent process/service. For durability and scalability, separate workers are usually easier to size and deploy independently.

A worker typically performs:

1. Receives a message or polls a pending job.
2. Verifies the job is still eligible and claims it so multiple workers do not process the same job.
3. Transitions status to `RUNNING` and records start time.
4. Loads needed data, verifies access scope, and executes business logic.
5. Updates progress at meaningful milestones.
6. Stores results in a database or object storage.
7. Transitions to `SUCCEEDED`, or records a safe error and transitions to `FAILED`.

Example processing skeleton:

~~~java
public final class ExportOrdersWorker {
    private final JobRepository jobs;
    private final OrderExportService exporter;

    public void handle(JobId jobId) {
        Job job = jobs.claim(jobId).orElse(null);
        if (job == null) {
            return; // Job is no longer in a claimable state
        }

        try {
            jobs.markRunning(jobId);
            ExportResult result = exporter.export(
                    job.requestedBy(),
                    job.tenantId()
            );
            jobs.markSucceeded(jobId, result.reference());
        } catch (RetryableExportException exception) {
            throw exception; // Let queue mechanism retry per policy
        } catch (Exception exception) {
            jobs.markFailed(jobId, "EXPORT_FAILED");
            // Log exception details in a controlled manner
        }
    }
}
~~~

This is an illustrative skeleton. Exact claim mechanics, transactions, retries, and error logging must fit your specific queue and database. Never keep a database transaction open across the entire time spent generating large files or calling external services; split work into steps with short transactions and clear recovery checkpoints.

## 9. Retries, Idempotency, and Duplicate Messages

Workers or message brokers can deliver the same job multiple times. A process may crash after completing part of the work and before acknowledging the message. Never assume every job executes strictly once.

**Idempotency** means re-executing the same operation does not create unintended side effects. Common techniques:

- Store a unique `jobId` or idempotency key and check before creating new work.
- Use job status and conditional claim operations so only one worker claims a job at a time.
- When writing results, use unique keys or appropriate upserts to avoid duplicate outputs.
- For external services, forward idempotency keys when supported by the provider.
- Design steps to be resumable or clearly track which steps already finished.

Retries need an explicit policy:

- Retry only transient failures such as timeouts or recoverable service errors.
- Use exponential backoff and bound retry attempts.
- Add jitter so multiple workers do not retry simultaneously.
- Never infinitely retry bad data or unrecoverable business errors.
- After max attempts, move the job to a terminal failed state or a dead-letter queue for inspection.

Not every operation can be safely retried. Sending emails or charging funds can duplicate effects without proper idempotency. Identify commit points and how to detect whether an effect already occurred.

## 10. Tracking Progress and Displaying Results

While a job runs, users need to know its current status. A status endpoint can return:

~~~java
public record JobStatusResponse(
        String jobId,
        String status,
        Integer progressPercent,
        String message,
        Instant createdAt,
        Instant finishedAt,
        String resultUrl
) {}
~~~

The Controller returns only information the current user is permitted to see:

~~~java
@GetMapping("/api/jobs/{id}")
public JobStatusResponse status(
        @PathVariable String id,
        @AuthenticationPrincipal AppPrincipal principal) {
    return jobQuery.getStatusForOwner(new JobId(id), principal.userId());
}
~~~

The interface can:

- Show "Queued", "Processing", "Completed", or "Unable to complete".
- Display percentage if the worker can measure actual progress.
- Provide a download button once the job succeeds.
- Allow requesting cancellation if the job supports cancellation.
- Allow resubmitting or creating a new job per policy when a job fails.

Never fabricate fake percentages just to make the UI look lively. If reliable progress cannot be measured, showing status and a brief message is more honest.

### Polling, Server-Sent Events, and WebSockets

There are several ways to push status updates to browsers:

| Approach | Characteristics | Suitable When |
| --- | --- | --- |
| Polling | Browser sends periodic `GET` requests | Simple approach, moderate job and user volume |
| Server-Sent Events (SSE) | Server pushes one-way events to browser | Continuous server → client progress updates needed |
| WebSocket | Long-lived bidirectional connection | UI requires frequent two-way event exchange |

Polling should use reasonable intervals, stop when the job reaches a terminal state, and avoid flooding requests. SSE or WebSockets require connection management, authentication, and routing events to the right recipient. Regardless of mechanism, the database/job store remains the queryable source of truth after browser reloads.

## 11. Showing Results Only to Authorized Users

Jobs often contain data private to the requester. Knowing a `jobId` does not grant permission to inspect status or download results. Status and result endpoints must enforce owner or tenant authorization just like any other resource.

Principles to uphold:

- Bind jobs to the authenticated user/tenant at creation time.
- Enforce permissions on the job when viewing status, requesting cancellation, or downloading results.
- Never use predictable public file URLs; use protected endpoints or time-limited signed URLs per policy.
- Never place tokens, sensitive data, or full requests into message queues.
- Define result retention windows and cleanup schedules for temporary files.
- Record requester and data scope for auditability.

If a user's permissions are revoked while a job is running, the application needs a clear policy on whether authorization is checked at job creation, during execution, or also upon downloading results. For sensitive data, re-checking permissions at download time is usually essential.

## 12. Cancelling Jobs and Resource Limits

Cancelling a job cannot always stop work instantaneously. A worker might be mid-batch, writing a file, or calling an external service. Cancellation usually persists a cancel request on the job; the worker polls that flag at safe checkpoints and halts.

Essential safeguards include:

- Capping queued jobs and concurrent running workers.
- Bounding file sizes, record counts, runtimes, and output sizes.
- Applying per-call timeouts to external services.
- Limiting retries and job time-to-live.
- Cleaning up stale jobs, temporary files, and expired results.
- Prioritizing or partitioning resources across job types when workloads vary.

Do not allow a single user to enqueue unbounded jobs. Job creation endpoints require authentication, authorization, validation, and rate limiting to prevent queue starvation.

## 13. Background Tasks and Data Transactions

A background job often reads large datasets, builds outputs, and updates status. Define transaction boundaries carefully:

- Short transaction to create the job and outbox record.
- Short transaction to claim the job and update status.
- Batched transactions if the job updates many records.
- Separate transaction to persist result references and mark success.

Never keep one transaction open across a multi-minute task. That holds locks, pins connections, and raises deadlock or timeout risks.

If a job executes multiple steps that cannot fit in one transaction, design step-by-step consistency. Persist checkpoints, use Sagas/compensation when actions must be undone, or stage temporary outputs before publishing upon completion. The choice depends on business rules and the impact of partial interruption.

## 14. Observability, Logging, and Error Handling

The request creating a job and the worker executing it may run in different processes and at different times. Correlate them with identifiers:

- Unique `jobId` to trace the entire job lifecycle.
- `correlationId` or trace ID linking the initiating request with logs and messages.
- Creation, start, finish timestamps, and execution duration.
- Attempt count, claiming worker, and error category.
- Processed record counts, plus success/failure counts where applicable.

Users should see only safe error codes and messages, such as "Unable to generate report. Please try again or contact support with job ID...". Server logs can contain stack traces and technical details per security policy, without logging tokens, passwords, or full personal data.

Useful operational metrics include queued job count, age of oldest queued job, failure counts, median processing time, and retry rates. These help detect stalled workers or backed-up queues before users report issues.

## 15. Complete MVC Flow Example

Suppose a user requests an order report export:

1. The user picks filters and clicks "Export report".
2. The Controller authenticates the request, checks permissions, and invokes `RequestExportUseCase`.
3. The use case creates a `QUEUED` job and saves an outbox message in the same transaction.
4. The Controller redirects to a status page for HTML forms, or returns `202 Accepted` with a status URL for APIs.
5. The outbox publisher dispatches the message to the queue.
6. The worker receives the message, claims the job, queries data scoped to user/tenant, builds the file, and stores it in private storage.
7. The worker marks the job `SUCCEEDED` with a result reference; on error, marks `FAILED` with a safe error code.
8. The View queries status and renders a download link once authorized.

~~~mermaid
sequenceDiagram
    actor User as User
    participant C as ExportController
    participant A as RequestExportUseCase
    participant DB as Job store + Outbox
    participant Q as Queue
    participant W as Worker
    participant FS as File storage
    User->>C: POST /exports
    C->>A: Create export request
    A->>DB: Save QUEUED job and outbox
    DB-->>A: Commit
    A-->>C: JobId
    C-->>User: 202 Accepted / redirect
    DB->>Q: Publisher sends JobRequested
    Q->>W: Receive job
    W->>DB: Claim and mark RUNNING
    W->>DB: Read scoped data
    W->>FS: Generate and store file
    FS-->>W: Result reference
    W->>DB: Mark SUCCEEDED
    User->>C: GET /jobs/{id}
    C->>DB: Read status by owner
    DB-->>C: SUCCEEDED + result reference
    C-->>User: Show secure download link
~~~

The View does not need to know which host runs the worker or which technology powers the queue. It only needs the job status contract and result path provided by the Controller.

## 16. Testing Background Work

Tests should not stop at verifying the endpoint returns `202`. Verify job persistence, proper worker execution, and final reflected states.

| Scope | What to Verify |
| --- | --- |
| Controller | Valid requests create jobs and return `202`/redirect; invalid requests are rejected |
| Use case | Job is created with accurate user/tenant and parameters |
| Outbox publisher | Unpublished records are dispatched; send failures can retry |
| Worker | Job transitions `QUEUED` → `RUNNING` → `SUCCEEDED` or `FAILED` |
| Idempotency | Duplicate messages do not produce duplicate outputs or side effects |
| Retries | Transient failures retry within limits; permanent failures do not retry endlessly |
| Authorization | Other users cannot view status or download job outputs |
| Cancellation | Job halts at safe checkpoints and transitions state properly |
| Recovery | Restarted workers resume or reclaim abandoned jobs |

In integration tests, an in-memory fake queue or adapter can test the flow without external brokers. Still, maintain dedicated tests for real broker configuration, transactions, and retry policies when the system relies on them.

## 17. Common Design Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Running large tasks inside Controllers | Slow requests, timeouts, and pinned threads | Controller only accepts jobs; workers execute |
| Keeping jobs only in memory | Work lost on process restarts | Persist job state durably and use an appropriate queue |
| Returning `200` as if completed | Client misinterprets status | Return `202` on acceptance and provide a status URL |
| Missing authorization checks on jobs | Others can inspect or download results | Enforce owner/tenant checks on all job endpoints |
| Assuming at-most-once message delivery | Side effects may duplicate | Design idempotency and job claiming |
| Infinite retries | Queue clogged by unrecoverable errors | Bound retries, use backoff, and dead-letter queues |
| Holding one transaction across the entire job | Holds locks and connections too long | Split work into short steps/transactions |
| Failing to persist errors or run history | Difficult support and troubleshooting | Persist error codes, attempt counts, and timestamps |
| Faking progress percentages | Erodes user trust | Report percentages only when measurable; otherwise show status |

## 18. Decision and Implementation Workflow

When facing a slow operation, follow this sequence:

1. Measure or estimate actual runtime and resources; decide whether background execution is warranted.
2. Identify input data, requester, tenant, and required permissions.
3. Define job states, outputs, error codes, retry rules, and cancellation semantics.
4. Choose an execution mechanism: simple executor, job table, or durable message queue.
5. Design job persistence and ensure messages are never lost between transaction and publish.
6. Build a Controller that accepts requests fast and returns `202` or redirects to a status page.
7. Build workers with claiming, idempotency, resource limits, and short transactions.
8. Build status and download endpoints/pages with authorization checks.
9. Add logs, metrics, cleanup jobs, and retention policies.
10. Test failures, retries, duplicate messages, worker restarts, and cross-user access.

## Conclusion

Moving long-running work outside UI request handling keeps request responses fast and lets work continue even if users navigate away. In MVC, Controllers accept requests and return job IDs; the application layer persists state and enqueues work; workers execute tasks, store outputs, and update progress; Views render status and outputs according to user permissions. Durable job storage, idempotency, bounded retries, well-scoped transactions, and authorization checks make background workflows reliable.
