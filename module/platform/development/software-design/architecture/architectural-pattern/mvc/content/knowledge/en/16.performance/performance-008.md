# Asynchronous Tasks and Progress Feedback

In an MVC application, an HTTP request is typically processed quickly: the Controller receives input, invokes a use case, builds a response, and finishes. Yet some tasks take many seconds or minutes—such as exporting large reports, importing data, processing files, sending bulk notifications, or syncing with external systems. Holding the HTTP request open throughout makes users wait, risks connection timeouts, and ties up web server resources.

A suitable design is to **accept the request quickly, offload the work to background processing, and return a job ID to the client**. Workers execute the task independently; status and progress are stored where they can be queried; and the View uses polling, Server-Sent Events (SSE), or WebSockets for updates. The Controller remains an HTTP adapter, the application service orchestrates the use case, and the worker performs the long-running work.

Asynchronous tasks are not simply spawning another thread. You must design the job lifecycle, durable state, access control, retries, cancellation, idempotency, transactions, and recovery after process restarts. This lesson belongs to the **MODEL_VIEW_CONTROLLER** module, covering request flows, data contracts, error handling, security, and testing in web applications.

## 1. When Should a Task Run Asynchronously?

A task fits background execution when processing takes a long time or does not need to finish before returning the HTTP response. Examples:

- Exporting large reports or generating PDF/Excel files.
- Importing thousands of records with validation.
- Processing uploaded videos, images, or large files.
- Syncing data with partner systems.
- Sending batch emails or notifications.
- Expensive computations or data aggregations.
- Multi-step workflows requiring tracking and recovery.

Not every slow operation should become a background job. Queries slow due to missing indexes, N+1 queries, or poor algorithms should be optimized first. Putting a small operation onto a queue adds complexity and forces users to wait across extra round trips.

Use these criteria:

| Criterion | Synchronous Processing | Background Processing |
|---|---|---|
| Duration | Short, predictable | Long or highly variable |
| Immediate result needed | Client needs result in the response | Client can take a job ID and wait |
| Resources | Does not tie up workers long | Can use dedicated workers |
| Recoverability | Client can simply resend request | Requires persisted jobs and status |
| Progress tracking | Unneeded or brief loading spinner | Needs status, progress, or events |
| Side effects | Usually scoped to request | May need retries and idempotency |

If users need the output immediately to proceed and the task is brief, synchronous execution is simpler. If tasks risk proxy timeouts or must continue after the browser closes, consider durable background jobs.

## 2. Distinguishing Async Requests from Background Jobs

Two concepts are frequently confused:

**Asynchronous request processing** in Spring MVC lets the servlet request release its container thread temporarily and complete the response later via Callable, DeferredResult, or WebAsyncTask. The HTTP request is still open waiting to finish; it does not automatically make the work a durable job.

**A background job** has a lifecycle independent of the initial request. The server returns an acceptance response, a worker executes later, and the client queries status in subsequent requests. Jobs can survive even after the browser closes if job storage and queues are designed for recovery.

| Characteristic | MVC Async Request | Background Job |
|---|---|---|
| Initial request | Remains open until response completes | Ends quickly after acceptance |
| Servlet thread | Can be freed while awaiting async result | Usually handles only initial enqueueing |
| Lifecycle | Tied to HTTP request/container timeout | Independent of the request |
| State across restarts | Not durable by default | Recoverable with persisted jobs and durable queues |
| Progress tracking | Can stream or complete single response | Usually uses job resource, polling, SSE, or WebSockets |
| Best suited for | Short async I/O within one request | Long tasks needing retries, cancellation, or tracking |

~~~mermaid
flowchart TD
    A["User submits request"] --> B["Controller receives"]
    B --> C{"Long-running or request-independent?"}
    C -->|No| D["Invoke synchronous use case"]
    D --> E["Return HTTP result"]
    C -->|Yes| F["Create Job and enqueue"]
    F --> G["Return 202 Accepted + job URL"]
    G --> H["Worker processes in background"]
    H --> I["Persist status and progress"]
    I --> J["Client polls or receives events"]
    J --> K["View displays progress/result"]
~~~

Core takeaway: freeing a servlet thread does not mean the work is durably persisted or recoverable if the server stops.

## 3. Designing the HTTP Contract for Background Jobs

For background tasks, the creation request does not return the final output. It returns acknowledgment that the server accepted the request and where the client can track it.

Example:

~~~http
POST /api/reports
Content-Type: application/json
~~~

~~~json
{
  "from": "2026-01-01",
  "to": "2026-03-31",
  "format": "PDF"
}
~~~

Response:

~~~http
HTTP/1.1 202 Accepted
Location: /api/jobs/8b1e4f5a
Retry-After: 3
Content-Type: application/json
~~~

~~~json
{
  "jobId": "8b1e4f5a",
  "status": "QUEUED",
  "statusUrl": "/api/jobs/8b1e4f5a"
}
~~~

HTTP 202 Accepted means the request has been accepted for processing, though processing is incomplete and may not succeed. It does not prove a worker has started or output is ready. APIs must document where clients poll and which statuses represent terminal outcomes.

### 3.1. Job Resource

Model job status as a resource:

~~~http
GET /api/jobs/8b1e4f5a
~~~

~~~json
{
  "jobId": "8b1e4f5a",
  "status": "RUNNING",
  "progress": {
    "completed": 420,
    "total": 1000,
    "percent": 42
  },
  "message": "Processing data",
  "createdAt": "2026-11-19T10:00:00Z",
  "startedAt": "2026-11-19T10:00:02Z",
  "updatedAt": "2026-11-19T10:00:18Z"
}
~~~

A job resource may contain:
- Job ID.
- Current status.
- Numeric or stage-based progress.
- Created, started, updated, and completed timestamps.
- Short user-safe message without sensitive data.
- Link to the result upon success.
- Public error code upon failure.
- Retry or cancellation info if supported by the contract.

Never expose stack traces, SQL, hostnames, internal paths, or credentials in job resources.

### 3.2. Common Endpoints

An API contract might include:

| Endpoint | Purpose |
|---|---|
| POST /api/reports | Create a report export job |
| GET /api/jobs/{id} | Fetch status and progress |
| GET /api/jobs/{id}/result | Download output if job succeeded |
| POST /api/jobs/{id}/cancel | Request job cancellation |
| GET /api/jobs | List jobs the user is permitted to view |

DELETE can remove job metadata post-completion per contract, but deleting a job should not accidentally delete business records or retained output files. Define result lifecycle and file retention limits explicitly.

## 4. State Model and Job Lifecycle

Jobs require unambiguous states shared by the Controller, worker, and View. Example:

| Status | Meaning |
|---|---|
| QUEUED | Accepted and waiting for a worker |
| RUNNING | Worker is actively executing |
| SUCCEEDED | Completed successfully |
| FAILED | Ended due to an unrecoverable error |
| CANCEL_REQUESTED | User requested cancellation; worker has not confirmed stop yet |
| CANCELLED | Stopped following cancellation request |
| RETRY_WAIT | Waiting for the next retry attempt |
| EXPIRED | Job or result passed its retention deadline |

Not every system needs all of these states. What matters is valid state transitions and explicit rules for each transition.

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING
    QUEUED --> CANCELLED
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    RUNNING --> RETRY_WAIT
    RUNNING --> CANCEL_REQUESTED
    RETRY_WAIT --> QUEUED
    CANCEL_REQUESTED --> CANCELLED
    CANCEL_REQUESTED --> SUCCEEDED
    SUCCEEDED --> EXPIRED
    FAILED --> EXPIRED
    CANCELLED --> EXPIRED
~~~

Some systems disallow CANCEL_REQUESTED transitioning to SUCCEEDED; others allow it if work finishes before the worker observes the cancellation flag. Contracts must define this race. For instance, if a job finishes right before cancel is processed, the cancel endpoint can return the completed status instead of pretending cancellation succeeded.

### 4.1. State Transitions Must Be Controlled

Never let clients send status=SUCCEEDED or progress=100 directly. State is managed by the server and workers. APIs only accept commands like create, cancel, or retry when authorized.

Check current state before transitioning. For example, only QUEUED or RUNNING jobs can accept cancellation requests. FAILED jobs might be retried per policy; SUCCEEDED jobs generally should not re-run under the same job ID.

Use optimistic locking or conditional updates so two workers never claim the same job:

~~~sql
UPDATE jobs
SET status = 'RUNNING',
    started_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE id = ?
  AND status = 'QUEUED';
~~~

A worker claims the job only if the updated row count equals 1. Timestamp syntax and update counts vary by DBMS, yet the principle is atomic conditional state transitions.

## 5. Where to Store Status and Progress?

If progress lives only in a worker thread variable, other clients cannot read it, and worker restarts wipe it out. For long or recoverable jobs, persist status durably.

A job table might look like:

~~~sql
CREATE TABLE jobs (
    id              VARCHAR(64) PRIMARY KEY,
    owner_id        VARCHAR(64) NOT NULL,
    job_type        VARCHAR(80) NOT NULL,
    status          VARCHAR(24) NOT NULL,
    progress_done   BIGINT,
    progress_total  BIGINT,
    progress_unit   VARCHAR(32),
    stage           VARCHAR(80),
    result_ref      VARCHAR(512),
    error_code      VARCHAR(80),
    created_at      TIMESTAMP NOT NULL,
    started_at      TIMESTAMP,
    updated_at      TIMESTAMP NOT NULL,
    completed_at    TIMESTAMP,
    version         BIGINT NOT NULL
);
~~~

This schema is illustrative; exact ID types, timestamps, indexes, and columns depend on your database and job types. Index owner_id, status, and created_at when querying jobs by user or queue status.

Data placement options:
- Relational database for durable job metadata and states.
- Message broker for distributing work queues.
- Object storage for large output files.
- Cache for transient, reconstructible progress updates while keeping final states in the database.

Avoid storing huge output files directly in text columns or job payloads when object storage fits better. Keep result_ref or a time-limited download link in the job resource.

### 5.1. Distinguishing Status, Progress, and Result

- **Status** tells which lifecycle phase the job is in.
- **Progress** reports measurable completion.
- **Result** is the output produced upon completion.
- **Message** is user-facing informational text.

A job can be RUNNING without a percentage yet if total work is unknown. Never fabricate fake percentages. Display stage labels like "Preparing data" or an indeterminate spinner until total steps are known.

### 5.2. Progress Must Reflect Real Work

If a job processes 1,000 records, update completed counts after each batch:

~~~java
for (int start = 0; start < rows.size(); start += batchSize) {
    List<Row> batch = rows.subList(
        start,
        Math.min(start + batchSize, rows.size())
    );

    processBatch(batch);
    progressStore.update(jobId, start + batch.size(), rows.size());
}
~~~

A 42% progress figure is only meaningful if completed and total share the same unit and a stable denominator. If total record count changes mid-execution, pick an appropriate calculation or stage display.

Do not write to the database on every byte or every single row at high throughput. Batch updates by chunk count, time interval, or percentage delta to limit write load while balancing progress freshness.

## 6. Separating Controller, Application Service, and Worker

In MVC, Controllers should not spawn threads directly or hold background execution logic. Split responsibilities:

- **Controller:** validate requests, bind inputs, invoke job submission use case, return 202.
- **Application service:** verify permissions, persist job record, record enqueue intent, enforce business rules.
- **Queue/Dispatcher:** deliver work to workers.
- **Worker:** claim job, run use case, update progress, result, and terminal status.
- **Repository:** persist job metadata and domain data.
- **View:** show status and allow users to monitor or request cancellation.

~~~mermaid
sequenceDiagram
    actor User as User
    participant View
    participant C as MVC Controller
    participant S as Job Application Service
    participant DB as Job Store
    participant Q as Queue
    participant W as Worker
    User->>View: Click export report
    View->>C: POST /api/reports
    C->>S: createReportJob(command)
    S->>DB: Create QUEUED job
    S->>Q: Enqueue job ID
    S-->>C: Job ID
    C-->>View: 202 Accepted + status URL
    Q->>W: Job ID
    W->>DB: Claim job, RUNNING
    W->>W: Process stages
    W->>DB: Update progress
    View->>C: GET /api/jobs/{id}
    C->>DB: Read status
    DB-->>C: Status/progress
    C-->>View: JSON progress
    W->>DB: Save result, SUCCEEDED
~~~

In production implementations, persisting the job and enqueueing must be coordinated so a committed job never goes unsent, and a message never arrives before the database record exists.

## 7. Spring @Async and TaskExecutor

Spring provides @Async and TaskExecutor for in-process async tasks. They suit simple, bounded background tasks that do not require a separate durable broker. However, @Async alone provides no job persistence, durable retries, progress tracking, or crash recovery across restarts.

Example bounded executor configuration:

~~~java
@Configuration
@EnableAsync
class AsyncConfiguration {

    @Bean("jobExecutor")
    ThreadPoolTaskExecutor jobExecutor() {
        ThreadPoolTaskExecutor executor =
            new ThreadPoolTaskExecutor();

        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("job-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy()
        );

        return executor;
    }
}
~~~

Never use unbounded thread pools or unbounded queues for tasks that can spike. When the queue fills, enforce explicit rejection or backpressure—returning 429 or 503 rather than returning 202 and silently dropping work.

### 7.1. Calling @Async Through the Spring Proxy

Example:

~~~java
@Service
class ReportWorker {
    @Async("jobExecutor")
    public CompletableFuture<ReportResult> generate(
        GenerateReportCommand command
    ) {
        ReportResult result = doGenerate(command);
        return CompletableFuture.completedFuture(result);
    }
}
~~~

@Async calls must pass through the Spring proxy in standard proxy configurations. Calling an async method from another method in the same instance (self-invocation) skips async interception. Keep workers in separate beans injected into the application service for clear boundaries.

If an @Async method returns CompletableFuture, exceptions are captured in the future. Callers must observe or handle errors; ignoring the future can swallow failures. For void methods, configure an AsyncUncaughtExceptionHandler to handle uncaught exceptions.

### 7.2. Do Not Treat @Async as a Durable Queue

In-memory thread pools lose queued work when the process terminates. If jobs must survive restarts, persist job records and use a durable queue or a dispatcher that sweeps QUEUED/RETRY_WAIT jobs.

A message broker or job table can serve as the work source. Workers must claim jobs safely and tolerate message redelivery. @Async can still execute work within an instance, but should not be the sole holder of critical job state.

### 7.3. Never Pass Request Objects into Workers

Requests, responses, sessions, and request-scoped beans live only for the HTTP request. Workers may execute after the request completes or on another thread. Extract required inputs into an immutable command:

~~~java
GenerateReportCommand command = new GenerateReportCommand(
    principal.userId(),
    request.from(),
    request.to(),
    request.format()
);

reportWorker.generate(command);
~~~

Never pass HttpServletRequest, HttpServletResponse, BindingResult, or request-bound entity managers to background tasks. Workers should load needed data by ID inside their own transactions.

## 8. Keeping Job Records and Queues Consistent

A classic bug is saving the job to the database and publishing a broker message in two separate operations:

1. Database commits QUEUED job.
2. Application crashes before publishing message.
3. Job sits in the database forever without a worker picking it up.

The reverse can also happen: the message is sent, the job transaction rolls back, and the worker receives a nonexistent ID.

One solution is the transactional outbox:

~~~mermaid
flowchart TD
    A["Begin transaction"] --> B["Insert Job: QUEUED"]
    B --> C["Insert Outbox event"]
    C --> D["Commit in same DB transaction"]
    D --> E["Outbox dispatcher reads event"]
    E --> F["Publish message to broker"]
    F --> G["Mark event published"]
    G --> H["Worker receives Job ID"]
~~~

Both the job record and outbox event commit in the same database transaction. The dispatcher publishes events post-commit and retries on failure. Since messages may be delivered more than once, workers must be idempotent or claim jobs via conditional updates.

Alternatively, workers can periodically poll for unclaimed QUEUED jobs. This works for small systems, provided locking or atomic claiming prevents multiple workers from running the same job.

## 9. Tracking Progress via Polling

Polling is straightforward: the View periodically calls the status endpoint until the job reaches a terminal state.

~~~javascript
async function pollJob(jobId) {
    const response = await fetch(
        "/api/jobs/" + encodeURIComponent(jobId)
    );

    if (!response.ok) {
        throw new Error("Unable to read job status.");
    }

    const job = await response.json();
    renderJob(job);

    if (["SUCCEEDED", "FAILED", "CANCELLED", "EXPIRED"]
        .includes(job.status)) {
        return;
    }

    window.setTimeout(() => pollJob(jobId), 2000);
}
~~~

This is illustrative browser code. Production code must handle network errors, tokens/cookies, timer cleanup on navigation, rate limits, and preventing duplicate overlapping polling loops.

Advantages:
- Simple to implement and test.
- Uses standard HTTP requests.
- Suits moderate job volumes and viewer counts.
- Supports ETag or Last-Modified to shrink payloads.

Disadvantages:
- Generates repeated requests when progress changes slowly.
- UI updates lag by up to roughly one polling interval.
- Many concurrent polling clients can create heavy load.

Use Retry-After or a pollAfterMs field in responses to let clients adapt intervals—lengthening waits for long or slow jobs and tightening within bounds when fast feedback matters.

### 9.1. Avoid Aggressive Polling

Do not poll every 50 ms for a job taking minutes. A 1–5 second interval is a sensible starting point for many UIs, tuned to actual requirements, client counts, and server load.

Apply exponential backoff on transient status errors. Respect Retry-After on 429 or 503 responses. Avoid infinite retries or unbounded concurrent polling across tabs.

## 10. Tracking Progress via Server-Sent Events

SSE lets the server push unidirectional events over an open HTTP connection. It fits when the browser only needs server-pushed progress while create/cancel commands use standard HTTP calls.

Example event stream:

~~~text
event: job-progress
id: 18
data: {"jobId":"8b1e4f5a","status":"RUNNING","percent":42}

event: job-progress
id: 19
data: {"jobId":"8b1e4f5a","status":"RUNNING","percent":58}

event: job-completed
id: 20
data: {"jobId":"8b1e4f5a","status":"SUCCEEDED","resultUrl":"/api/jobs/8b1e4f5a/result"}
~~~

The browser can use EventSource:

~~~javascript
const source = new EventSource(
    "/api/jobs/" + encodeURIComponent(jobId) + "/events"
);

source.addEventListener("job-progress", (event) => {
    renderJob(JSON.parse(event.data));
});

source.addEventListener("job-completed", (event) => {
    renderJob(JSON.parse(event.data));
    source.close();
});

source.addEventListener("job-failed", (event) => {
    renderJob(JSON.parse(event.data));
    source.close();
});
~~~

EventSource natively reconnects and sends Last-Event-ID on reconnect. The server must decide whether to replay event history or send the latest snapshot; if only current state is kept, clients can fetch the job resource upon reconnect.

SSE is unidirectional. Send commands via separate HTTP endpoints. Native EventSource also has limitations setting custom headers; when using Authorization tokens, select a compatible auth mechanism or rely on secure cookies with CSRF protection on mutating endpoints.

## 11. Tracking Progress via WebSockets

WebSockets provide bidirectional channels between browser and server, fitting apps needing continuous real-time interaction across multiple commands, replies, and server pushes.

However, WebSockets are more complex than polling or SSE:
- Requires connection management, heartbeats, and reconnects.
- Requires authentication on connect and authorization per subscription.
- Requires bounding connection counts and message rates.
- Requires handling network drops and multi-tab sessions.
- Requires defining event ordering, deduplication, and recovery.
- Must avoid broadcasting internal updates to unauthorized clients.

If you only need one-way progress percentages, SSE is usually simpler. If your app already runs WebSockets for live collaboration, reuse that infrastructure with properly authorized job/topic subscriptions.

### 11.1. Choosing the Right Channel

| Mechanism | Data Flow | Complexity | When Appropriate |
|---|---|---|---|
| Polling | Client periodically queries server | Low | Few jobs, near-instant progress unneeded |
| SSE | One-way server push | Medium | Continuous status/progress updates |
| WebSocket | Bidirectional | Higher | Real-time two-way interaction |
| MVC async response | Single response completed later | Medium | Shorter async request without durable jobs |

No single mechanism is universally best. Choose based on client count, update frequency, latency needs, proxy infrastructure, security, and operational readiness.

## 12. Cancelling Tasks and Terminal States

Job cancellation is typically cooperative, not forceful thread termination. Workers check cancellation flags at safe checkpoints—such as between batches or before side effects.

Flow:

1. Client calls POST /api/jobs/{id}/cancel.
2. Controller verifies the user is authorized to cancel the job.
3. Application service transitions status to CANCEL_REQUESTED if cancellable.
4. Worker checks for cancellation requests.
5. Worker stops at a safe point and persists CANCELLED.
6. Client reads terminal status.

Never call Thread.stop or forcefully kill threads in ways that leave data half-written. If a worker is calling an external service, local cancellation does not guarantee the partner stopped; use timeouts, cancellation tokens, or partner cancel APIs where available.

Jobs may become non-cancellable once an irreversible step commits. Contracts must document which states allow cancellation and how partial work is handled, such as cleanup or compensation.

## 13. Retries, Idempotency, and Worker Error Handling

Workers can fail from timeouts, transient database unavailability, broker redeliveries, or process restarts. Not every error should be retried.

| Error Type | Typical Policy |
|---|---|
| Transient network errors, timeouts | Bounded retries |
| Temporary database unavailability | Retry with backoff and jitter |
| Invalid input data | Do not auto-retry |
| Unauthorized or missing resource | Typically terminate as FAILED |
| Version conflict | Use-case dependent; controlled reload and retry |
| Unexpected programming bugs | Log, alert; avoid infinite retries |

Retries should define:
- Maximum attempt count.
- Exponential backoff with jitter.
- Clear distinction between retryable and non-retryable failures.
- Dead-letter queues or manual intervention states once attempts exhaust.
- Per-job-type logs and metrics.
- Safeguards against duplicate side effects.

### 13.1. Idempotency

Messages can be delivered more than once. A worker might finish processing and crash before acknowledging the message, causing redelivery. Never assume a job executes strictly once.

Idempotent design techniques:
- Unique job IDs or operation keys.
- Conditional claim status updates.
- Unique constraints on once-only outputs.
- Deduplication tables tracking processed events/steps.
- Partner APIs supporting idempotency keys.
- Recording outputs and terminal status in the same transaction where possible.

If a job writes a file, write to a temporary job-scoped path and publish result_ref upon completion. Retrying workers must know whether an existing temp file can be safely overwritten or reused.

### 13.2. Do Not Retry Every Exception

Retrying validation errors, permission denials, or missing records accomplishes nothing—it wastes capacity and delays failure reporting. Classify errors at application/adapter layers and store stable error_codes for clients.

Never expose raw internal exception messages in job status. Store an error_code and safe message while logging technical details with job ID and trace ID.

## 14. Transactions in Background Tasks

Workers usually need separate short transactions per step or batch. Avoid holding one database transaction open for minutes when work can be partitioned safely.

Structure:
- Short transaction to claim the job.
- Process batches in appropriately sized short transactions.
- Transactions to save progress or checkpoints.
- Final transaction storing result reference and SUCCEEDED status.

If the entire operation must be atomic, a single transaction might be needed, though lock duration, undo logs, and timeouts must be evaluated. For long multi-system workflows, sagas or intermediate states are usually preferable.

Never assume the submitting request's transaction propagates to the worker. Workers run on separate threads/processes and need their own transactions. When enqueueing during a request, bridge the gap between database commit and message publish with an outbox or equivalent consistency pattern.

## 15. Securing Jobs and Results

A job ID is neither a secret nor proof of authorization. Even if a user knows another job's ID, the server must verify access rights.

Required controls:

- Attach owner or tenant to every job record.
- Enforce permissions on GET status, cancel, and download result endpoints.
- Never trust client-supplied ownerId, tenantId, or job status.
- Workers load data using server-established tenant and permission scope.
- Enforce access checks and short expiration times on result file links.
- Exclude sensitive details from public event streams.
- Cap request sizes, job counts, and concurrent running jobs per user.
- Disallow clients from picking arbitrary job types or passing free-form worker commands.
- Audit create, cancel, retry, and result download actions as needed.

When issuing signed URLs for output files, keep lifetimes short and object-scoped. Never log tokenized URLs publicly or expose them in unintended notifications.

### 15.1. Multi-Tenant Jobs

In multi-tenant applications, queue messages typically carry only the job ID. The worker reads the job record and resolves tenant context from server-stored metadata—never from untrusted message headers or payloads without verification.

All business data queries must be scoped to the job's tenant and permissions. Re-verify the job is still permitted to execute if user membership or permissions changed while queued.

## 16. Clear and Accessible Progress UI

Views should communicate status and progress unambiguously:
- QUEUED: "Queued for processing".
- RUNNING: "Generating report".
- SUCCEEDED: "Completed", with download link.
- FAILED: "Unable to complete", with reference code or next steps.
- CANCEL_REQUESTED: "Stopping job".
- CANCELLED: "Cancelled".

For percentage progress, use semantic progress elements:

~~~html
<label for="job-progress">Report export progress</label>
<progress id="job-progress" value="42" max="100">
    42%
</progress>
<p id="job-status" role="status" aria-live="polite">
    Processing data
</p>
~~~

Do not rely solely on color to distinguish success, failure, or active work. Update assistive technologies thoughtfully without flooding announcements—announce stage or status transitions rather than reading every single percentage tick.

Upon completion, keep the result link clearly visible so users can re-download if needed. On recoverable failures, offer a retry control backed by controlled server-side retry logic.

## 17. Load Limiting and Backpressure

Background jobs can exhaust CPU, RAM, disk, connection pools, or third-party quotas. Queues decouple submission rate from processing rate, but queues cannot expand processing capacity infinitely.

Manage:
- Worker counts and concurrency per job type.
- Queue capacity and rejection thresholds.
- Concurrent running jobs per user/tenant.
- Input file sizes and total data volumes.
- Per-step and overall job timeouts.
- Rate limits on job creation endpoints.
- Priority and fairness across job categories.
- Metrics for queue depth, wait time, run time, failure rate, and retry count.

Continuously growing queues indicate submission exceeds processing capacity. Apply backpressure, shed load, or scale workers safely. Never blindly enlarge queue capacities, which inflates wait times and memory pressure.

## 18. Testing Asynchronous Tasks

Tests must cover request acceptance, workers, state transitions, progress channels, and failure modes.

| Area | What to Verify |
|---|---|
| Controller | Returns 202, job ID, and status URL on valid submission |
| Application service | Job creation permissions, validation, and accurate metadata |
| Dispatcher/queue | Jobs are never lost between commit and enqueue |
| Worker | Claims job, processes work, updates progress and terminal status |
| Retries | Transient errors retry up to limits; permanent errors do not |
| Cancellation | Stops at safe checkpoints; terminal state is accurate |
| Authorization | Users cannot read, cancel, or download others' jobs |
| Progress transport | Polling/SSE/WebSockets deliver accurate updates and reconnect cleanly |
| Persistence | Restarts preserve durably stored jobs |
| Load | Queues and executors are bounded; overload triggers clean rejection |

Key scenarios:

1. Successful submission returns 202 and Location/status URL.
2. Client observes QUEUED, then RUNNING, then SUCCEEDED.
3. Worker crashes mid-batch; job recovers or retries without duplicate outputs.
4. User cancels a running job; worker halts at a safe checkpoint.
5. Jobs failing on invalid data do not retry infinitely.
6. Tenant A jobs cannot be read or downloaded by Tenant B.
7. Server restarts while job is QUEUED; another worker picks it up.
8. Queue is full; API explicitly rejects instead of returning false success.
9. SSE reconnect or polling resumes showing latest status.
10. Job finishes after browser closes; result remains accessible under authorization rules.

Avoid brittle tests relying on fixed sleeps assuming workers have finished. Use latches, Awaitility, test queues, or test synchronization hooks with bounded timeouts.

## 19. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Holding HTTP requests open for multi-minute jobs | Timeouts and thread exhaustion | Return 202 and model a job resource |
| Spawning a new thread per request | Thread explosion and lack of bounds | Use bounded executors or worker pools |
| Keeping progress only in RAM | State lost on restart | Persist job metadata and checkpoints durably |
| Returning 202 before safely persisting/enqueueing | Clients poll missing or orphaned jobs | Use transaction/outbox or recovery sweeps |
| Assuming at-most-once message delivery | Duplicate side effects on redelivery | Make workers idempotent |
| Retrying infinitely | Queue congestion and error loops | Classify errors, bound retries, use backoff |
| Cancelling by killing threads forcefully | Partially written inconsistent state | Cooperative cancellation |
| Treating @Async as a durable queue | Queued jobs lost on restart | Persist jobs and use durable queues/dispatchers |
| Authorizing job access by ID alone | Leaks other users' statuses or files | Enforce owner/tenant checks on every endpoint |
| Updating progress too frequently | Overloads database and event channels | Batch/throttle progress updates |
| Unbounded queues | Uncontrolled memory and wait-time growth | Backpressure, quotas, and capacity limits |
| Single long transaction for entire job | Long-held connections and locks | Short batch transactions or sagas |

## 20. Workflow for Designing a Background Task in MVC

When adding a long-running feature, determine:

1. Does the work genuinely require async execution, or can queries/algorithms be optimized?
2. Which request creates the job, and what does the HTTP 202 contract look like?
3. Which status, progress, result, and error code fields belong in the job resource?
4. Who owns the job and who may read, cancel, or download outputs?
5. How are job metadata and queues persisted to prevent lost work?
6. How do workers claim jobs and update state atomically?
7. What unit measures progress; is percentage appropriate, or only stages?
8. Will clients track via polling, SSE, or WebSockets?
9. How are retries, idempotency, and cancellation defined?
10. Which transactions stay short and independent, and what external side effects exist?
11. Are queues, executors, rate limits, and quotas bounded?
12. How will restarts, failures, cancellation, permissions, and load be tested?

Start with the simplest model meeting requirements. Polling plus a job table suffices for many apps. Add SSE when live push updates are needed. Introduce durable message brokers and outboxes when distributing across services. Avoid adding brokers, WebSockets, or workflow engines without clear operational justification.

## 21. Key Takeaways

Asynchronous tasks allow MVC requests to return early while offloading long work to workers. For request-independent jobs, APIs typically return 202 Accepted with a job ID and status URL. Clients monitor via polling or receive updates over SSE/WebSockets; Views render status, progress, errors, and results.

Background jobs need a clear lifecycle, durable state, ownership checks, bounded retries, idempotency, and cooperative cancellation. @Async and TaskExecutor suit simple in-app work but do not provide durable queues or restart recovery on their own. Never pass request objects to workers; use immutable commands and isolated transactions.

Coordinate job persistence with enqueueing via an outbox or recovery sweep, bound executors and queues for backpressure, and enforce authorization on every status/cancel/result endpoint. Progress must reflect actual work, avoid overly chatty updates, and remain accessible to keyboard and assistive technology users.

When job lifecycles and response contracts are cleanly designed, MVC applications handle long-running work without blocking HTTP requests while keeping users informed of progress, completion, and next actions.
