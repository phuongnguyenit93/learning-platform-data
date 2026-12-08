# Updating the UI After Background Tasks

In the **MODEL_VIEW_CONTROLLER** module, not every request can complete immediately while the user waits. Exporting large reports, processing files, sending bulk notifications, syncing data, or creating backups can take anywhere from several seconds to several minutes. Keeping an HTTP request open throughout that duration can cause connection timeouts, tie up server resources for long periods, and leave users unsure how far work has progressed.

A proper organization is to accept the request, create a background job, return a tracking ID to the client, and update the UI as the job changes state. The Controller still accepts requests and returns responses under the MVC contract; the application service coordinates job creation; a worker executes the work; the Model or state store persists progress; and the View receives updates via polling, Server-Sent Events (SSE), WebSocket, or an equivalent notification mechanism.

This lesson belongs to the **Interactive MVC** chapter. Its focus is keeping the UI accurately reflecting background task state, even when users navigate away, lose connectivity, reload the browser, or receive notifications out of order.

## 1. When Should Work Move to the Background?

A synchronous request works well when tasks are short, have predictable completion times, and results must return immediately to complete the interaction. For instance, reading a paginated list or updating a simple field usually does not require a separate job.

Consider running work in the background when:

- Processing time is long or unpredictable.
- The task processes many records, large files, or multiple steps.
- Retries may be needed when an external service is temporarily unavailable.
- The user does not need to keep an HTTP connection open during processing.
- Work needs to be tracked, resumed, or checked after the user leaves the page.
- Multiple tasks must be queued to bound resource consumption.

For example, a user requests exporting 80,000 transactions to a CSV file. The server can check permissions and parameters, record an export request, enqueue the work, and return a job ID. A worker processes the data and saves the file. The UI shows queued, running, completion percentage, or error messages; once finished, the user receives a download link.

Not every operation exceeding an arbitrary fixed duration must become a job. Consider UX, processing length, timeout limits, operational cost, and recovery needs. A short synchronous request remains simpler if it finishes reliably within system bounds.

### 1.1. Synchronous request-response vs. background tasks

| Aspect | Synchronous Processing | Background Processing |
|---|---|---|
| Completion timing | Before the final response is returned | After the initial acceptance response |
| HTTP connection | Held open during processing | Released early |
| Initial response | Usually the final business outcome | Usually a job ID and tracking URL |
| Progress tracking | Unnecessary for short processing | Possible via polling or event streams |
| Retries | Usually decided by client or request layer | Worker/queue has dedicated retry policies |
| Recovery after leaving page | Client usually re-sends request if needed | Job persists independently of the page |
| Best suited for | Short CRUD, fast queries | Exports, imports, media processing, batch, syncing |

In HTTP, a **202 Accepted** response indicates the server accepted the request for processing; it does not mean the work is done, and a worker may not even have started yet. The contract should provide a job ID and status URL so the client knows what to do next.

## 2. Interaction Flow from Request Submission to Completion

A background task flow usually has two parts: an initiating request and a subsequent update channel.

1. The user selects a potentially long-running action, such as Export Report.
2. The View sends a request to the Controller.
3. The Controller authenticates, authorizes, and validates input.
4. The application service creates a Job record, persists the request, and enqueues work.
5. The Controller returns `202 Accepted` with the job ID and tracking URL.
6. The View displays a Queued state and starts polling or subscribes to an event channel.
7. A worker picks up the job and updates status and progress while processing.
8. The View receives new state and updates progress or error messages.
9. When the job completes, the View displays the result, such as a file download link.

~~~mermaid
flowchart TD
    U["User requests report export"] --> V["View sends request"]
    V --> C["Controller authenticates, authorizes, validates"]
    C --> A["Application Service creates Job"]
    A --> DB[("Job Store")]
    A --> Q["Queue / Broker"]
    C --> R["202 Accepted + jobId + statusUrl"]
    R --> V2["View shows Queued"]
    Q --> W["Background Worker"]
    W --> DB
    W --> P["Update progress"]
    P --> DB
    DB --> S["Polling / SSE / WebSocket"]
    S --> V2
    W --> T{"Outcome"}
    T -- "Success" --> D["Job Succeeded"]
    T -- "Failure" --> F["Job Failed"]
    D --> DB
    F --> DB
    DB --> S
    V2 --> E["Display result or error"]
~~~

The Job Store is the authoritative source of state. The queue distributes work to workers; the queue is not necessarily the final state store read by the UI. A notification channel can signal that state changed, while the View can read back from the Job Store via the status endpoint to receive complete data.

### 2.1. Sequence diagram

~~~mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant View as View
    participant C as MVC Controller
    participant App as Application Service
    participant Store as Job Store
    participant Queue as Message Queue
    participant Worker as Background Worker
    participant Notify as Notification Channel

    User->>View: Select Export Report
    View->>C: POST /exports
    C->>App: startExport(command)
    App->>Store: Create Job in QUEUED state
    App->>Queue: Enqueue processing command
    App-->>C: JobId
    C-->>View: 202 Accepted + statusUrl
    View->>C: GET /jobs/{jobId}
    C->>Store: Read status
    Store-->>C: QUEUED
    C-->>View: Queued state
    Queue-->>Worker: Receive command
    Worker->>Store: Transition to RUNNING
    Worker->>Store: Update progress
    Worker->>Notify: Emit progress event
    Notify-->>View: New progress
    View->>C: GET /jobs/{jobId}
    C->>Store: Read latest status
    Store-->>C: RUNNING, progress
    C-->>View: New status
    Worker->>Store: Record SUCCEEDED and result
    Worker->>Notify: Emit completion event
    Notify-->>View: Job completed
    View->>C: GET /jobs/{jobId}
    C->>Store: Read result
    Store-->>C: SUCCEEDED, resultUrl
    C-->>View: Final result
    View-->>User: Display file download button
~~~

The diagram shows that notifications and state data can be separated. Events tell the View an update is needed; the status endpoint supplies the latest record. This makes handling reconnections and out-of-order notifications much easier.

## 3. Representing Job State

A Job is a resource with a lifecycle. It needs an identifier, status, progress information, and appropriate result data. Do not store only a boolean flag like **isDone**, because the UI needs to distinguish queued, running, failed, or canceled states.

A basic state model:

| Status | Meaning | Terminal State? |
|---|---|---|
| **QUEUED** | Accepted, waiting for a worker | No |
| **RUNNING** | Worker is executing | No |
| **CANCEL_REQUESTED** | Cancellation requested; worker should check and stop safely | No |
| **SUCCEEDED** | Task completed successfully | Yes |
| **FAILED** | Task failed after handling/retry policy | Yes |
| **CANCELLED** | Task stopped per cancellation request | Yes |

States such as **RETRY_WAIT** or **PAUSED** can be added if UX and operational policies require distinguishing them. Avoid creating too many states purely to expose internal details users do not need to know.

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING
    QUEUED --> CANCELLED: Cancel before start
    RUNNING --> SUCCEEDED: Completed
    RUNNING --> FAILED: Retries exhausted / fatal error
    RUNNING --> CANCEL_REQUESTED: Cancellation requested
    CANCEL_REQUESTED --> CANCELLED: Worker stops safely
    CANCEL_REQUESTED --> SUCCEEDED: Completed before stopping
    CANCEL_REQUESTED --> FAILED: Error while stopping
~~~

Allowing **CANCEL_REQUESTED** to transition to **SUCCEEDED** reflects a real-world possibility: a cancellation request arrived late just as the work finished. The system must define precedence and transition rules so two terminal outcomes do not race against each other.

### 3.1. Essential data fields

A Job can include fields such as:

| Field | Purpose |
|---|---|
| **id** | Job identifier |
| **type** | Task type, e.g., `REPORT_EXPORT` |
| **ownerId / tenantId** | Owner and data scope |
| **status** | Current state |
| **progress** | Percentage or progress indicator, if measurable |
| **currentStep** | Current step to explain progress |
| **createdAt, startedAt, updatedAt, finishedAt** | Lifecycle timestamps |
| **attempt** | Number of worker attempts |
| **messageCode** | Message code safe to display |
| **resultRef** | Reference to result, e.g., exported file |
| **errorCode** | Categorizable error code |
| **version** | Version to detect stale or competing updates |

Do not store full stack traces or sensitive data inside message fields returned to clients. Technical details can be written to internal logs with appropriate access controls.

### 3.2. Progress must be meaningful

A percentage figure is only useful if it reflects actual work. If the system cannot estimate it yet, displaying step-based status such as “Reading data,” “Generating file,” and “Finalizing” is more honest than displaying a fabricated percentage.

If using percentages, define the calculation formula. For example, when processing 10,000 rows and 4,000 are done, progress can be 40%. When steps have vastly different costs, dividing completed steps by total steps can mislead users; apply weights or stage descriptions.

Progress should advance consistently within one run. If a worker retries from scratch, the UI may see progress drop. When that happens, announce that the job is retrying or show the new attempt rather than letting the user assume the system broke.

### 3.3. Versioning and update timestamps

Each state change can increment **version** or update **updatedAt**. The View uses `version` to discard stale notifications arriving late. For instance, if the UI already received version 12, it must not replace it with a delayed version 10 event.

Server time should be the authoritative source for start and finish timestamps. The client can format timestamps in the user's time zone, yet should not derive authoritative durations from the client clock if auditing is required.

## 4. Roles of Controller, Application Service, and Worker

Background tasks do not eliminate MVC roles. They extend the interaction flow through a worker running independently of the HTTP request.

| Component | Responsibility |
|---|---|
| View | Sends requests, displays status, receives notifications, lets users download results or request cancellation |
| Controller | Receives initiation requests, queries status, requests cancellation, and returns contract-compliant responses |
| Application Service | Checks use-case conditions, creates Jobs, coordinates transactions and queue ports |
| Job Store / Repository | Persists authoritative status, progress, results, and ownership |
| Queue / Broker | Dispatches work messages to workers |
| Background Worker | Executes work, updates status, handles retries and cancellation |
| Notification Gateway | Pushes events to clients via SSE, WebSocket, or other notification mechanisms |

The worker is not a second Controller. Workers normally do not receive user HTTP requests; they receive an internal command, load job data, and execute work. Core business logic should still reside in independently testable application/domain services.

### 4.1. Controller returning a tracking ID

Example endpoint initiating an export:

~~~java
public record StartExportRequest(
    LocalDate from,
    LocalDate to,
    String format
) {}

public record JobAcceptedResponse(
    UUID jobId,
    String status,
    URI statusUrl
) {}

@PostMapping("/exports")
public ResponseEntity<JobAcceptedResponse> startExport(
    @Valid @RequestBody StartExportRequest request
) {
    var jobId = exports.start(
        new StartExportCommand(request.from(), request.to(), request.format())
    );

    var statusUrl = URI.create("/api/jobs/" + jobId);
    var body = new JobAcceptedResponse(jobId, "QUEUED", statusUrl);

    return ResponseEntity.accepted()
        .location(statusUrl)
        .body(body);
}
~~~

A `202` response along with **Location** tells the client where to read status. Concrete field names and URLs belong to the API contract; different representations can be chosen as long as they remain consistent.

### 4.2. Status reading endpoint

~~~java
public record JobStatusResponse(
    UUID id,
    String status,
    Integer progress,
    String currentStep,
    Instant updatedAt,
    URI resultUrl,
    String errorCode
) {}

@GetMapping("/jobs/{jobId}")
public JobStatusResponse getJob(@PathVariable UUID jobId) {
    return jobs.getStatusForCurrentUser(jobId);
}
~~~

The **getStatusForCurrentUser** method must verify permission to view the job for the current user or tenant. Knowing a job ID does not automatically grant permission to view its status or download its result.

### 4.3. Cancellation request endpoint

~~~java
@PostMapping("/jobs/{jobId}/cancel")
public ResponseEntity<Void> cancel(@PathVariable UUID jobId) {
    jobs.requestCancellationForCurrentUser(jobId);
    return ResponseEntity.accepted().build();
}
~~~

Canceling a running job is usually a cooperative request. The Controller records the request; the worker checks the cancellation flag at safe points and stops when possible. A `202` response may mean the cancellation request was accepted, not necessarily that the worker has stopped immediately.

## 5. Creating and Dispatching Jobs Reliably

A common bug is saving a Job in the database and sending a message to the queue in two separate operations. If the database commits yet sending the message fails, the job sits in `QUEUED` with no worker picking it up. If the message is sent before transaction commit and the transaction rolls back, a worker may receive a job that does not exist.

You can use a **Transactional Outbox**: inside the same transaction, the application service writes the Job and an Outbox record. A publisher reads the Outbox and sends messages to the broker. After successful delivery, the publisher marks the event as sent. This reduces the risk of lost messages between database and queue.

~~~mermaid
flowchart LR
    A["Application Service"] --> TX["Single transaction"]
    TX --> J[("Job record")]
    TX --> O[("Outbox record")]
    O --> P["Outbox Publisher"]
    P --> Q["Message Broker"]
    Q --> W["Worker"]
    W --> J
~~~

The outbox publisher can send duplicates if a failure occurs after the broker accepted the message but before the publisher marked it sent. Therefore, workers must process messages idempotently or include deduplication. Never assume a queue delivers messages strictly once.

### 5.1. Workers must tolerate retries

A worker can stop mid-flight due to a process restart, server failure, or timeout. The queue may redeliver the message. Workers should:

- Check that the job is still in a claimable state.
- Record the attempt count and start timestamp.
- Execute only safely retryable steps or use idempotency keys.
- Perform conditional status updates to prevent stale workers from overwriting newer outcomes.
- Apply bounded retries with backoff for transient errors.
- Transition to `FAILED` or dead-letter per policy once retries are exhausted.

Do not retry indefinitely on invalid data or unrecoverable business errors. Users need a meaningful terminal outcome rather than seeing “Processing” forever.

### 5.2. Keep transaction boundaries short

Do not hold a database transaction open across the entire time it takes to process a huge file or call multiple external services. The worker can read data in batches, update progress in short transactions, and record the final result at the appropriate step.

If a job has multiple steps, persist checkpoints or step states so it can resume from a safe point. Decide whether the job's input data is a snapshot at creation time or the latest data when the worker executes. That choice affects results and must be reflected in the business contract.

## 6. Ways to Update the UI

Three mechanisms are commonly used: polling, Server-Sent Events, and WebSocket. No single mechanism is best for every application.

| Mechanism | How It Works | Advantages | Limitations | Best Suited When |
|---|---|---|---|---|
| Polling | Client periodically calls GET status | Simple, easy to implement and recover after disconnects | Repeated requests and cycle-based latency | Few jobs, low update frequency |
| SSE | Server holds HTTP connection and pushes unidirectional events | Great for server-to-browser progress updates; auto-reconnects in supported environments | Unidirectional; requires connection management and proxy timeouts | Server mainly pushes status to UI |
| WebSocket | Client and server exchange bidirectionally over a persistent connection | Bidirectional interaction, low latency | More complex regarding connections, scaling, auth, and operations | Continuous real-time two-way interaction |

### 6.1. Polling

Polling is the easiest place to start. After receiving a job ID, the client periodically calls `GET /api/jobs/{id}` to read status.

Guidelines:

- Start polling after receiving `202`.
- Poll only while the job is in a non-terminal state.
- Use an appropriate interval, such as a few seconds, based on update importance.
- Gradually increase wait intervals (backoff) if the job takes long or the server returns `429`/`503`.
- Stop polling when the job succeeds, fails, or is canceled.
- Stop or throttle polling when the tab is in the background if instant updates are unnecessary.
- Use **Retry-After**, `ETag`, or `updatedAt` if supported by the API to reduce load.

Do not poll too aggressively, such as multiple times per second across thousands of browsers. That can generate more load than the background job itself.

### 6.2. Server-Sent Events (SSE)

SSE lets the server push a unidirectional event stream to the browser over HTTP. The client opens an `EventSource` connection and receives events such as `job-progress`, `job-completed`, or `job-failed`.

Example payload:

~~~text
event: job-progress
id: 18
data: {"jobId":"...","status":"RUNNING","progress":45,"currentStep":"Generating file"}

event: job-completed
id: 19
data: {"jobId":"...","status":"SUCCEEDED","resultUrl":"/api/jobs/.../result"}
~~~

SSE fits when the server primarily notifies the UI and the client does not need to send commands over the same connection. Browsers can reconnect automatically; servers can use event IDs to resume from the last event if infrastructure supports it. Upon reconnecting, the client should still fetch current status from the endpoint to avoid missing changes.

Watch out for authentication and operational constraints: native `EventSource` restricts setting custom headers, connections can be closed by proxies, and each open connection consumes resources. Use cookie sessions, short-lived signed URLs, or client libraries suited to your auth mechanism; avoid placing long-lived bearer tokens in URLs.

### 6.3. WebSocket

WebSocket establishes a bidirectional connection. The client can subscribe to a job channel, send cancellation requests, or perform other real-time interactions. The server pushes progress over that connection.

WebSocket fits when the app has heavy continuous two-way streams, such as a dashboard monitoring many workers or collaborative UIs. If you only need to display progress for a single report export, WebSocket may be unnecessary complexity.

When using WebSocket, authenticate on connection establishment, verify subscription permissions per job, limit connection counts, and handle reconnection. Never broadcast every event to every client; each user must receive updates only for jobs they are authorized to view.

### 6.4. Combining notifications with status reads

A resilient design often uses events as a “something changed” signal and a GET endpoint as the authoritative data source. When receiving an event, the client can call `GET /jobs/{id}` to fetch the latest snapshot. This makes handling duplicate, dropped, or out-of-order events straightforward.

For systems with low real-time requirements, polling alone may be enough. Choose based on update frequency, client count, latency needs, infrastructure, and operational complexity the team can support.

## 7. Updating View State Consistently

The View must clearly represent job state. Do not just change a percentage; users need to know whether the system accepted the request, what it is doing, whether it failed, and where the result is.

| Job Status | How the View Can Display It |
|---|---|
| **QUEUED** | “Request accepted, waiting to process” |
| **RUNNING** | Progress bar and current step |
| **CANCEL_REQUESTED** | “Stopping task…” |
| **SUCCEEDED** | “Completed” and view/download result button |
| **FAILED** | Safe error message and retry guidance |
| **CANCELLED** | “Cancelled” |

### 7.1. Do not display success before server confirmation

For a background task, receiving `202` only confirms the request was accepted. The View must not show “Report exported successfully” right after that response. Appropriate messages are “Report export started” or “Processing pending.”

Only upon receiving **SUCCEEDED** with a valid result should the View display the file download button. If the job fails, the View shows the error and permitted next actions, such as retrying.

### 7.2. Avoid updating with stale data

Polling requests and events can complete out of order. For example, an earlier polling request takes longer than a newer one and returns later. If the UI applies every response in arrival order, an old `RUNNING` state could overwrite a new `SUCCEEDED` state.

Use an increasing **version**, server-issued **updatedAt**, or sequence number. Apply a snapshot only if its version is newer than the currently displayed version. For duplicate events, UI updates should be idempotent.

### 7.3. Avoid mixing state across jobs

A page may monitor multiple tasks simultaneously. Index state by job ID. Do not share a single global `progress` variable across all tasks, as one job's progress will overwrite another's.

If the user submits the same request again, the server might create a new job or detect a duplicate request via an idempotency key. The View needs to know which job ID corresponds to which action to display results accurately.

### 7.4. Preserve state when reloading or navigating

Jobs exist independently of components or browser tabs. If a user reloads the page, the UI can restore active jobs from the server via an endpoint such as `GET /api/jobs?status=active`. If the user returns to the page minutes later, the View reads current status and shows the final outcome.

Do not store job IDs solely in ephemeral JavaScript variables if UX requires resuming tracking after reload. Non-sensitive references can be stored in the URL or application state, though access permissions must still be verified on the server.

## 8. Polling UI Example

The JavaScript below illustrates polling with backoff that stops once the job reaches a terminal state. This is pseudocode explaining the flow; production apps should integrate with UI framework lifecycles to abort requests and clean up resources when components unmount.

~~~javascript
async function watchJob(jobId, onUpdate, signal) {
  let delayMs = 2000;

  while (!signal.aborted) {
    try {
      const response = await fetch("/api/jobs/" + jobId, {
        headers: { "Accept": "application/json" },
        signal
      });

      if (!response.ok) {
        if (response.status === 429 || response.status >= 500) {
          await wait(delayMs, signal);
          delayMs = Math.min(delayMs * 2, 15000);
          continue;
        }
        throw new Error("Unable to read task status");
      }

      const job = await response.json();
      onUpdate(job);

      if (["SUCCEEDED", "FAILED", "CANCELLED"].includes(job.status)) {
        return;
      }

      delayMs = 2000;
      await wait(delayMs, signal);
    } catch (error) {
      if (signal.aborted) {
        return;
      }
      if (error instanceof TypeError) {
        await wait(delayMs, signal);
        delayMs = Math.min(delayMs * 2, 15000);
        continue;
      }
      throw error;
    }
  }
}
~~~

The caller can create an `AbortController` and pass `signal` to `watchJob`; call `abort()` when the component unmounts or the user leaves the screen. The `wait` helper should support `signal` so pending delays can also be canceled. The loop should avoid starting multiple watchers for the same job and check `version` before updating the UI. The example above illustrates conceptual structure rather than a complete polling library.

### 8.1. Updating the View from state

A View can map statuses to presentation components:

~~~javascript
function renderJob(job) {
  switch (job.status) {
    case "QUEUED":
      return showStatus("Request accepted, waiting to process");

    case "RUNNING":
      return showProgress(job.progress, job.currentStep);

    case "CANCEL_REQUESTED":
      return showStatus("Stopping task...");

    case "SUCCEEDED":
      return showDownloadLink(job.resultUrl);

    case "FAILED":
      return showError(job.message);

    case "CANCELLED":
      return showStatus("Task was cancelled");

    default:
      return showStatus("Unknown status");
  }
}
~~~

If the server returns an unrecognized status due to API versioning changes, the View should render a fallback and log a compatibility warning. Never assume every unknown status means success.

## 9. Cancellation, Retries, and Timeouts

### 9.1. Cancellation is a request, not an instant halt

A worker may be performing an uninterruptible step, such as writing a file or calling an external service. The cancel endpoint typically records **CANCEL_REQUESTED**; the worker checks this flag at safe points and stops.

Clarify:

- Can a `QUEUED` job be removed from the queue or marked canceled for the worker to skip?
- Does a running job check cancellation after each batch or each step?
- If the work finishes right before the cancellation request arrives, is the final state `SUCCEEDED` or `CANCELLED`?
- Are temporary resources cleaned up upon cancellation?
- Are partial outputs kept or deleted?

Never promise the user “Cancelled” immediately when the server only just received the request. Display “Stopping” until the worker confirms the terminal state.

### 9.2. Retries must distinguish transient and permanent errors

Network failures, temporarily unavailable external services, or rate limits can be retried with exponential backoff and jitter. Invalid input, missing permissions, or business rule violations normally should not be automatically retried.

The UI may show “Retrying” if meaningful to users. Otherwise, keep showing an in-progress state and only display `FAILED` once retry attempts are exhausted. Log attempts so operations can diagnose issues.

### 9.3. Timeouts and stuck jobs

A job can get stuck if a worker dies without updating status. Use heartbeats or leases so the system detects inactive workers. A monitor can mark expired jobs, re-enqueue them, or transition them to failed per policy.

Do not use one global timeout for every job type. Small exports and large video processing have different expected durations. Limits must match the resource profile and SLA of each task type.

## 10. Security and Status Access Control

Job status endpoints, event streams, and result URLs are all data access surfaces. Knowing a job ID does not mean a user has permission to read it.

- Verify job owner or tenant on every status read request.
- Verify cancellation permission before accepting a cancel command.
- Verify download permission on results; never rely on guessable URLs as a security boundary.
- For temporary download links, use short-lived, narrowly scoped signed URLs where appropriate.
- Do not emit personal data, file contents, or internal details inside progress events.
- Rate-limit active jobs and polling frequency per user/tenant.
- Protect SSE/WebSocket endpoints with authentication and subscription authorization.
- Audit job creation, cancellation, and result downloads according to system requirements.

If a job runs under a user's privileges, determine whether permissions are checked at job creation time or at worker execution time. Some systems must re-verify permissions or data scope before accessing sensitive resources, because permissions may have been revoked after the job was queued.

## 11. Observability and Operations

A job may traverse the Controller, application service, database, queue, worker, and external services. To investigate failures, propagate a correlation ID or trace ID across all components.

Record:

- Job ID, job type, owner/tenant, and correlation ID.
- Queue time, wait duration, execution duration, and completion timestamp.
- Attempt count, handling worker, and categorized error code.
- Significant progress milestones—no need to log every single percent.
- Counts of `QUEUED`/`RUNNING`/`FAILED` jobs and queue lag.
- Retry rates, timed-out jobs, and notification delivery failures.

Logs must avoid containing access tokens, personal data, or sensitive result payloads. Use message codes so the UI shows friendly messages while internal logs retain necessary technical details.

## 12. Testing Background Task Flows

Tests must verify the initial request, job lifecycle, worker, and View updates.

### 12.1. Testing Controller and HTTP contract

- Valid requests create a job and return `202 Accepted`.
- Responses include a valid job ID and status URL.
- Invalid requests do not create a job.
- Unauthorized users cannot start or view jobs.
- Nonexistent job IDs return `404` per contract.
- Jobs belonging to another tenant do not leak status or results.

### 12.2. Testing application service and worker

- Newly created jobs start in `QUEUED`.
- Messages are dispatched only via the chosen consistency mechanism.
- Workers transition states accurately and update progress.
- Re-running a worker does not produce unintended duplicate side effects.
- Transient errors are retried with bounded attempts.
- Terminal errors transition jobs to `FAILED`.
- Cancellation requests are recognized and handled safely by workers.
- Dead workers or expired leases are detected per policy.

### 12.3. Testing update channels

- Polling stops when the job reaches a terminal state.
- SSE reconnection does not cause the UI to miss the final state.
- Duplicate or out-of-order events do not regress `version`.
- Reconnecting after network loss still retrieves the latest snapshot.
- Multiple jobs update independently by job ID.
- UI does not show success immediately upon receiving `202`.
- Reloading the page still lets users inspect running or completed jobs.

### 12.4. Testing UI and accessibility

- Queued, running, succeeded, failed, and canceled states are displayed clearly.
- Progress bars have proper labels and values; if unmeasurable, use step-based status.
- Status updates are announced to screen readers via appropriate live regions.
- Color is not the sole indicator of state.
- Users can navigate by keyboard and download results via clear controls.
- On errors, the UI offers appropriate next actions.

## 13. Common Design Mistakes

| Symptom | Consequence | How to Improve |
|---|---|---|
| Keeping HTTP requests open for long work | Timeouts and tied-up connection resources | Return `202` with job ID and status URL |
| Returning `200`/`202` while UI reports completion | Users misunderstand task status | Distinguish acceptance from completion |
| Storing job state only in worker memory | State lost on process restart | Persist Jobs in a durable store |
| Saving Job and sending to queue separately without recovery | Jobs may go unprocessed or produce orphan messages | Use outbox or reliable coordination |
| Assuming messages are delivered strictly once | Retries can duplicate side effects | Design idempotent workers and deduplication |
| Polling too frequently | Creates unnecessary load | Backoff, rate limits, and timely termination |
| Treating events as the sole state source | Dropped events prevent UI synchronization | Read snapshots from the Job Store |
| Not checking versions | Stale events overwrite newer state | Use `version` or sequence numbers |
| Treating Job ID as the only secret | Leaks another user's status or results | Enforce authorization by owner/tenant |
| Treating cancellation as instantaneous | UI reports canceled while worker is still running | Use `CANCEL_REQUESTED` and worker confirmation |
| Missing terminal failure states | Jobs can display as running forever | Heartbeats, leases, and timeouts |
| Failing to retain needed job history | Users cannot inspect outcomes after leaving the page | Persist states and define retention policies |

## 14. Checklist for Designing Background UI Updates

- [ ] Long tasks are accepted as a Job with an identifier.
- [ ] Controller returns `202 Accepted` and a status URL.
- [ ] Job Store persists authoritative state and needed progress.
- [ ] Workers implement retries, idempotency, and crash recovery.
- [ ] View distinguishes `QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`, and `CANCELLED`.
- [ ] Polling, SSE, or WebSocket is chosen based on actual requirements.
- [ ] Events only signal changes; UI can read back the latest snapshot.
- [ ] Version or sequence numbers discard stale and duplicate updates.
- [ ] State remains recoverable after page reload or reconnect.
- [ ] Cancellation is a cooperative request with a confirmed terminal state.
- [ ] Permissions to read, cancel, and download results are checked per owner/tenant.
- [ ] Observability covers queues, workers, retries, timed-out jobs, and terminal failures.
- [ ] Requests, workers, notification channels, and UI are tested including failure cases.

Updating the UI after background tasks is an end-to-end contract spanning Controller, application service, worker, state store, and View. When jobs have a clear lifecycle, the server persists state durably, and the client knows how to re-synchronize, users can leave the page or lose connectivity and still understand task progress and receive reliable results.
