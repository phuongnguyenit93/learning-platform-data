# Separating Long-Running Tasks from Single-Request Processing Time

## 1. The Problem Is Not Just User Wait Time

In a Spring Web Flow journey, a user selects a date range, confirms filters, and requests generating a booking report. If the report generation action takes several minutes and runs synchronously inside the confirmation request, the entire HTTP request must wait until processing finishes.

During that time, the application can hold onto an HTTP worker thread, connection resources, and the flow execution protection lock. When users click again or many similar requests arrive, the system suffers both rising response times and difficulty distinguishing active work from duplicate submissions.

This lesson belongs to the **Performance and Operations** chapter of the **SPRING_WEB_FLOW** module. Its goal is to decouple task lifecycles from a single web interaction: a short request accepts the work, a background worker executes it, and subsequent requests read status and advance the flow.

Examples use a report generation model. Java snippets illustrate JDK 17 and common Spring APIs; notes on locking and request context are based on Spring Web Flow **3.0.1**. Code snippets are architectural building blocks, not a complete application with pre-configured database, broker, and templates.

## 2. Why Do Long-Running Actions Make Flows Hard to Operate?

In the 3.0.1 `FlowExecutorImpl` implementation, the resume path acquires the repository lock before loading the execution, invokes `resume`, and then saves or removes the execution; the lock is released in `finally`. Thus, if an action runs long during a resume, the time spent inside the protected critical section stretches as well. See [FlowExecutorImpl](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/executor/FlowExecutorImpl.java).

Lock scope and coordination also depend on the repository/conversation manager; never assume all applications have the exact same locking granularity or cross-node behavior. Measure actual execution times and lock wait times in your running setup.

The following patterns still force the request to wait on the task:

```java
// Still waits for the result directly inside the action.
Report result = reportService.buildReport(command);

// Offloaded to another thread, yet still blocks the current request waiting for it.
Report resultFromFuture = reportExecutor.submit(
        () -> reportService.buildReport(command)).get();
```

Similarly, calling `join()`, `Thread.sleep()` in a polling loop, or waiting on a latch inside an action merely changes how the thread blocks. Raising HTTP timeouts may reduce mid-flight aborts, but does not shorten requests or reduce workload.

### Quick Estimate to Spot the Risk

Suppose 6 report requests arrive per second and each report averages 20 seconds. In steady state, in-flight/waiting work is on the order of:

```text
6 requests/second × 20 seconds = 120 concurrent in-progress requests
```

This is an illustrative estimate from arrival rate and average duration, not a recommended thread pool size. After offloading to the background, those 120 tasks do not vanish; they are managed at the job/worker layer instead of forcing 120 corresponding HTTP requests to block until completion.

## 3. Acceptance, Execution, and Observation Model

```mermaid
sequenceDiagram
    participant U as Browser
    participant F as Spring Web Flow
    participant J as Job Service and State Store
    participant W as Worker

    U->>F: submit valid form
    F->>J: accept command with idempotency key
    J-->>F: accepted jobId
    F-->>U: processing view
    W->>J: receive or claim job
    W->>W: build report
    U->>J: short authorized status read request
    J-->>U: RUNNING
    W->>J: store result then mark SUCCEEDED
    U->>F: refresh flow status
    F->>J: read authoritative status
    J-->>F: SUCCEEDED and artifactId
    F-->>U: result view
```

A system may poll directly through the flow or via a separate Spring MVC endpoint. The diagram combines a read-only endpoint for UI updates with a flow event for navigation. The worker never mutates `flowScope` itself or holds an HTTP request open until finished.

### Two Separate Lifecycles

| Flow Lifecycle | Job Lifecycle |
| --- | --- |
| Tied to user journey and interactive session | Tied to accepted unit of work |
| Can expire or be abandoned by the user | Can continue if policy permits |
| Holds form, `jobId`, and display state | Holds command, owner, state, attempts, and result |
| Transitions state when processing events in requests | Changes when worker claims, runs, and finishes |

Never use the flow's execution key as the sole durable identifier for a job. Execution keys serve flow continuation; jobs need their own IDs and lookup policies.

## 4. Contracts to Finalize Before Writing the Worker

For the report generation example, a job may traverse these states:

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING: worker claim
    RUNNING --> SUCCEEDED: result ready
    RUNNING --> FAILED: retries exhausted
    QUEUED --> CANCELLED: cancelled before start
    RUNNING --> CANCELLED: worker stops at checkpoint
```

This is a proposed application model, not a built-in Spring Web Flow state set. If retries exist, internal states may add `RETRY_WAIT` or per-attempt tracking. Never surface `FAILED` to the UI as final while the system is still retrying automatically.

Minimum fields typically needed:

| Data | Purpose |
| --- | --- |
| `jobId` | Work identifier |
| `ownerId` and tenant if applicable | Controls who may read, cancel, and fetch results |
| Job type and captured command | Specifies work to run, independent of editable form state |
| Idempotency key and payload fingerprint | Detects resubmissions of the same intent |
| State, version, timestamps | Conditional updates, diagnostics, and timing |
| Attempts, lease/heartbeat if needed | Detects dead workers and governs reprocessing |
| `artifactId` or stable error code | Returns results/failure reasons without storing exceptions in flow |

Only return "accepted" once the system reaches the durability commitment defined by the product. For jobs that must survive restarts, that commitment typically requires persisted state or messages—not merely a `Runnable` in RAM.

## 5. A Bridge Layer Between the Flow and the Job Service

### 5.1. Commands Are Immutable Data

Do not pass mutable models sitting in the flow straight to a worker. Snapshot inputs into a command, separating needed choices from the request context and open resources.

Example Java contract; place each public type in its own file in implementation:

```java
package example.reports;

import java.io.Serializable;
import java.time.LocalDate;

public record ReportCommand(Long hotelId, LocalDate fromDate,
                            LocalDate toDate) implements Serializable {
}
```

```java
package example.reports;

public enum JobState {
    QUEUED, RUNNING, SUCCEEDED, FAILED, CANCELLED
}
```

```java
package example.reports;

import java.io.Serializable;
import java.util.UUID;

public record JobSnapshot(UUID jobId, JobState state,
                          String artifactId, String failureCode)
        implements Serializable {
}
```

```java
package example.reports;

import java.util.UUID;

public interface ReportJobs {
    UUID submit(ReportCommand command, String ownerId,
                String idempotencyKey);

    JobSnapshot findOwned(UUID jobId, String ownerId);
}
```

`submit` here carries this contract: validate command/permissions, accept work quickly, deduplicate by owner and key, and return the existing job when the same intent is resubmitted. It does not wait for report generation. `findOwned` must enforce ownership server-side rather than looking up solely by UUID.

If a command contains collections, records only make the field reference immutable; you must still defensively copy and bound elements so workers never see mutated data.

### 5.2. Actions Only Submit or Read Status

The snippet below assumes the app has `ReportForm` with `toCommand()`, a `ReportJobs` service bean, and two business exceptions `JobCapacityExceededException` and `JobNotVisibleException`. The form is bound and validated in the edit step; `toCommand()` constructs a new command. These types and the job store are application components you implement, not Web Flow APIs.

```java
package example.reports;

import java.util.UUID;
import org.springframework.binding.message.MessageBuilder;
import org.springframework.webflow.execution.RequestContext;

public final class ReportJobActions {
    private final ReportJobs jobs;

    public ReportJobActions(ReportJobs jobs) {
        this.jobs = jobs;
    }

    public String submit(ReportForm form, String ownerId,
                         RequestContext context) {
        String key = (String) context.getFlowScope().get("submissionKey");
        try {
            UUID jobId = jobs.submit(form.toCommand(), ownerId, key);
            context.getFlowScope().put("jobId", jobId.toString());
            return "accepted";
        } catch (JobCapacityExceededException ex) {
            context.getMessageContext().addMessage(new MessageBuilder()
                    .error()
                    .code("report.capacity.exceeded")
                    .defaultText("The system is busy, please try again later")
                    .build());
            return "busy";
        }
    }

    public String check(String jobId, String ownerId,
                        RequestContext context) {
        final JobSnapshot snapshot;
        try {
            snapshot = jobs.findOwned(UUID.fromString(jobId), ownerId);
        } catch (JobNotVisibleException ex) {
            return "missing";
        }
        context.getFlowScope().put("jobStatus", snapshot);

        return switch (snapshot.state()) {
            case QUEUED, RUNNING -> "pending";
            case SUCCEEDED -> "ready";
            case FAILED -> "failed";
            case CANCELLED -> "cancelled";
        };
    }
}
```

`RequestContext` is used solely inside the current action invocation to write IDs/status and messages. It is never passed into `jobs.submit` or captured by background tasks. Fields stored in flow scope are all small data items—never a `Future`, executor, or worker object.

In Spring Web Flow 3.0.1, [RequestContextHolder](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/execution/RequestContextHolder.java) binds context to the current thread and does not inherit it across child threads. Even passing a Java reference manually does not grant safe authority to mutate the execution outside the request.

`busy` in this contract means the job was not accepted. If submission fails at the network layer and it is unknown whether the server committed, query/resubmit using the same idempotency key; never mint a new key and assume the prior job doesn't exist.

## 6. Modeling the Waiting Page with States and Events

The flow below uses the application beans/models already introduced. It assumes Spring MVC integration, authentication, view resolver, Bean Validation provider, and validator config are wired. `currentUser.name` must be a principal identifier matching the application's account policy; multi-tenant systems must also supply/verify the tenant server-side.

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="reportForm" class="example.reports.ReportForm"/>

    <on-start>
        <set name="flowScope.submissionKey"
             value="T(java.util.UUID).randomUUID().toString()"/>
    </on-start>

    <view-state id="edit" model="reportForm">
        <binder>
            <binding property="hotelId"/>
            <binding property="fromDate"/>
            <binding property="toDate"/>
        </binder>
        <transition on="submit" to="submitJob"/>
    </view-state>

    <action-state id="submitJob">
        <evaluate expression="reportJobActions.submit(
                    reportForm, currentUser.name, flowRequestContext)"/>
        <transition on="accepted" to="waiting"/>
        <transition on="busy" to="edit"/>
    </action-state>

    <view-state id="waiting">
        <transition on="refresh" to="checkJob"
                    bind="false" validate="false"/>
        <transition on="leave" to="detached"
                    bind="false" validate="false"/>
    </view-state>

    <action-state id="checkJob">
        <evaluate expression="reportJobActions.check(
                    flowScope.jobId, currentUser.name, flowRequestContext)"/>
        <transition on="pending" to="waiting"/>
        <transition on="ready" to="result"/>
        <transition on="failed" to="failed"/>
        <transition on="cancelled" to="cancelled"/>
        <transition on="missing" to="unavailable"/>
    </action-state>

    <view-state id="result">
        <transition on="finish" to="finished"/>
    </view-state>

    <view-state id="failed">
        <transition on="leave" to="detached"/>
    </view-state>

    <end-state id="finished"/>
    <end-state id="detached"/>
    <end-state id="cancelled"/>
    <end-state id="unavailable"/>
</flow>
```

The flow simply pauses at `waiting` awaiting the next interaction; no Java thread loops to keep it there. When the worker updates job status, the flow does not automatically jump states. A subsequent request sends the `refresh` event, the action reads authoritative state, and then decides the transition.

`leave` means exiting the web journey while keeping the option to inspect the job later via another feature. It does not request job cancellation. If the UI needs a cancel button, add an explicit cancellation command and communicate that the worker may only stop at its next checkpoint.

Never create jobs inside `on-render`: re-renders, refreshes, or history Back navigation can spawn multiple jobs. `on-render` may perform fast read-only status checks for display if needed, while job submission requires an explicit event and clear deduplication contract.

Once the job is `SUCCEEDED`, the result view uses `artifactId` through an authorized download endpoint. Never keep the entire report file inside flow scope; snapshot counts and concurrent sessions would multiply memory cost.

## 7. Choosing Background Execution Based on Job Durability Needs

| Execution Mechanism | Appropriate When | Limitations to Accept |
| --- | --- | --- |
| In-process web executor | Moderately short tasks, recreatable or with separate recovery | RAM queue does not survive restarts; shares resources with web requests |
| DB-persisted jobs claimed by workers | Need durable tracking, coordinated via stored state | Must implement claims, leases, retries, and efficient queries |
| Durable broker/queue with dedicated workers | Need independent scaling and backpressure isolation | Must handle redeliveries, acks, and DB consistency |
| Dedicated batch/workflow platform | Multi-step tasks, checkpoints, high volume | Adds operational model and integration overhead |

Spring provides `TaskExecutor` to abstract task execution; the interface does not guarantee every implementation is asynchronous. For example, a synchronous executor still runs tasks directly on the calling thread. See [Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html).

Do not stand up a message broker just because one call adds a few hundred milliseconds. Base your choice on processing duration, recreatability, restart survival requirements, and load—rather than simply the word "async" on an annotation.

### Configuring a Bounded Pool for In-Process Execution

```java
package example.reports;

import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class ReportExecutorConfig {
    @Bean
    public ThreadPoolTaskExecutor reportExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix("report-worker-");
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(40);
        executor.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());
        return executor;
    }
}
```

The numbers 4 and 40 merely illustrate a fixed pool and bounded queue, not a universally optimal config. Spring manages bean lifecycle; this config creates only the executor, not a durable job store or post-restart job recovery.

[ThreadPoolTaskExecutor](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html) configures pool/queue sizes and surfaces task rejections. At the submission layer, translate capacity exhaustion into an appropriate business response or a durable queuing policy.

Using `CallerRunsPolicy` on an HTTP submit path can cause rejected tasks to run directly on the calling HTTP thread, making requests slow again. Queue and rejection rules are documented in [ThreadPoolExecutor JDK 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html). Pick a policy aligned with your acceptance latency guarantees.

An overly huge queue merely masks insufficient capacity by making users wait longer. An overly huge pool shifts bottlenecks onto the DB, memory, or external services. Measure the whole system before bumping any number.

## 8. What Do `@Async` and Servlet Async Solve?

### 8.1. `@Async` Is Not a Job Store

`@Async` can dispatch calls onto an executor when configured and invoked properly through a Spring proxy. Self-invocation within the same instance under standard proxy mode bypasses the async interceptor. When using this annotation, separate the accepting bean from the executing bean or use a verified invocation structure.

Return types supported by the [Async API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/scheduling/annotation/Async.html) include `void`, `Future`, or `CompletableFuture`. These are in-process execution handles—they do not automatically provide job history, authorization, durable queues, or post-restart recovery.

In flow actions, never put a `CompletableFuture` into flow scope expecting a later render to read its result. Doing so ties session state to a runtime object and fails to recover jobs if the node dies. Storing `jobId` and reading status via a job service yields a much cleaner contract.

When an `@Async` method returns `void`, worker failures cannot propagate back to the already-completed request like synchronous validation errors. Workers must persist failure state, and the application must observe exceptions through proper handlers/logging.

### 8.2. Servlet Async Still Holds an Open Response

Spring MVC supports `Callable`, `DeferredResult`, and `WebAsyncTask` for asynchronous request processing. The initial servlet thread can be released while the HTTP response stays open to complete later. See [Asynchronous Requests](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-async.html).

This differs from the job model in this lesson: here the submission request finishes immediately, the work gets its own identifier, and the user reads results on subsequent requests. Servlet async can fit results bounded within a request timeout; it does not make work survive restarts or keep flow sessions alive indefinitely.

Never assume a Web Flow action shares the full return-value handling of an MVC `@Controller` method merely because both live in the same app. Integrate via supported extension points and verify actual behavior.

## 9. Durable Acceptance and Duplicate Submission Prevention

### 9.1. Job ID and Idempotency Key Have Distinct Roles

`jobId` identifies the created job. The idempotency key identifies a single submission intent even before the browser knows the job ID.

In the example flow, `submissionKey` is generated once at journey start. Retrying after a timeout or going back to an old snapshot must reuse that key if it represents the same command. The acceptance layer can enforce a unique constraint on `(owner, jobType, idempotencyKey)` and additionally verify a payload fingerprint:

- Same key, same payload: return the already accepted job.
- Same key, different payload: reject or require an explicit new intent; never silently return results for old filters.
- User intentionally creates a different report: generate a fresh key for that new request.

A key inside a flow does not protect new flows opened in other tabs. If business rules require deduplication across multiple journeys, define the deduplication scope in the business service rather than relying solely on a web session variable.

Disabling the submit button in the UI improves UX, yet never replaces unique constraints or synchronization at the acceptance layer.

### 9.2. Avoiding the Gap Between DB Write and Work Dispatch

Suppose a request writes a `QUEUED` record to the DB and then publishes a message. If the process crashes after commit and before publishing, the job can stay stuck in `QUEUED` forever. Reversing the order—publishing before committing—can cause workers to pick up jobs that do not yet exist or rolled back.

Two common designs:

1. Write the job to the DB; workers periodically claim eligible jobs directly from the DB via conditional updates.
2. Write the job and an outbox entry in the same transaction; a dispatcher reads the outbox, publishes messages, and handles retries per contract.

Even with an outbox, the dispatcher can publish a message more than once if it crashes before marking it sent. Workers must identify jobs/attempts and prevent duplicate side effects. Outbox does not mean external side effects automatically happen once across external systems.

`@TransactionalEventListener` can bind handlers to transaction phases, defaulting to after-commit. However, an in-process listener does not become a message store capable of replaying after a crash. See [Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html).

### 9.3. Workers Have Their Own Transactions and Lifecycles

Workers must open appropriate transactions for their claim and status updates. A request's thread-bound transaction does not propagate to a new thread; this is documented in the [Transactional API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/annotation/Transactional.html).

Never keep a single DB transaction or persistence context open for the entire multi-minute report generation just to mark `RUNNING`. Use short update transactions, batch processing, or business snapshots/versions when consistency is needed.

A contract-level worker loop might look like:

```text
claim(jobId) via conditional status/version update
→ read persisted command and verify execution preconditions
→ generate report with dependency timeouts
→ store artifact in result store
→ update SUCCEEDED with artifactId only if claim ownership still holds
→ ack message if applicable
```

Mark `SUCCEEDED` only after the artifact is ready to be read. If a worker dies mid-step, the system must detect stalled jobs and reconcile orphaned artifacts or incomplete runs.

When using leases, lease expiration does not prove the old worker actually stopped. Use versioning/fencing or conditional updates so a zombie worker cannot overwrite newer results. For side effects outside the DB, enforce idempotency keys/contracts with the target system.

## 10. Polling Without Creating a New Bottleneck

### 10.1. Read-Only Status Endpoint

An MVC controller alongside the flow lets the waiting page read status:

```java
package example.reports;

import java.security.Principal;
import java.util.UUID;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/report-jobs")
public final class ReportJobStatusController {
    private final ReportJobs jobs;

    public ReportJobStatusController(ReportJobs jobs) {
        this.jobs = jobs;
    }

    @GetMapping("/{jobId}")
    public ResponseEntity<JobSnapshot> status(@PathVariable UUID jobId,
                                              Principal principal) {
        JobSnapshot snapshot = jobs.findOwned(jobId, principal.getName());
        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(snapshot);
    }
}
```

Assuming security configuration enforces authentication on this endpoint, `principal` must exist before entering the controller. The app should map missing/forbidden errors per policy and return only safe public metadata. Hard-to-guess UUIDs never replace ownership checks.

This endpoint never calls `submit`, never mutates the flow execution, and never streams large file contents. `artifactId` is merely a reference; the download endpoint must enforce its own authorization checks.

Once the endpoint reports a terminal state, the browser sends the `refresh` event to the current flow execution URL. The flow re-reads authoritative status via `ReportJobs`; never trust a client parameter like `success=true` to jump straight to `result`.

### 10.2. Backoff Poll Intervals and Avoid Overlapping Requests

Example UI policy: check after 2 seconds, then step up to 5 seconds and cap at 10 seconds, adding small jitter so pages do not synchronize bursts. These numbers are starting points for measurement, not Web Flow defaults.

Each page should allow at most one in-flight status request at a time. Scheduling the next poll only after the previous one completes prevents `setInterval` from piling up overlapping requests when the server slows down.

When the tab is hidden, reduce polling cadence; when the user leaves the page or the job finishes, stop polling. On transient errors, show "unable to read status yet" and back off—never mark the job `FAILED` on the client.

Read load estimate:

```text
4,000 watching pages / 5 seconds per poll ≈ 800 status requests/second
```

This is read traffic even when workers only run a few dozen jobs. Keep status queries lightweight with proper indexes, and avoid reading full commands/artifacts on every poll.

If every poll is sent as a flow event, each poll can hit execution locks and snapshots. A read-only endpoint separates observation load from navigation; if you still choose to poll through the flow, measure that cost and always use the latest execution URL/key returned by each response.

SSE or WebSockets can reduce polling in some architectures, yet push notifications remain hints to refresh. After disconnects, applications still require an authoritative state source and resync path.

## 11. Timeouts, Retries, Cancellation, and Session Expiration

### 11.1. Separating Timeout Types

| Limit Type | When Expired | Meaning for the Job |
| --- | --- | --- |
| Submission request timeout | Client does not know if job was accepted | Query/resubmit using the same idempotency key |
| Status read timeout | Failed to fetch status this turn | Job may still be running normally |
| Job deadline | Task exceeded business time limit | Needs stop, status marking, and reconciliation policies |
| Dependency timeout | A DB/HTTP/file-store call took too long | Classify retryability and ambiguous outcomes |
| Lease/heartbeat timeout | Worker stopped renewing claim | May need reclaim; old worker isn't guaranteed dead |
| Session/flow execution expiration | Old journey can no longer resume | Job may still exist and remain queryable with proper auth |

Never use one blanket timeout for everything. An HTTP timeout also does not prove the downstream operation was cancelled, especially when the receiver keeps running after the socket closes.

### 11.2. Budgeted Retries and Error Classification

Transient errors can be retried with backoff and a maximum retry budget. Validation errors, permission errors, or invalid requests usually require a distinct response rather than blind retries.

Worker retries and submission-request retries are two different things. Resubmitting with the same submission key should return the existing job; a job's retry attempts must obey claim and side-effect contracts. A UI "Retry" button after failure must clarify whether it re-runs the same job or submits a new request.

Never create a new job merely because a poll failed. Never treat a user pressing Back and clicking submit again as proof they want a second independent job.

### 11.3. Cancellation Is a Coordinated Request

For a `QUEUED` job, the system can cancel before claim via conditional update. For a `RUNNING` job, the worker usually must poll a cancellation flag at safe checkpoints and release resources before confirming `CANCELLED`.

Closing a tab, ending a flow, or cancelling a `Future` does not roll back side effects already written in external systems. If compensation is needed, design explicit compensating actions in business logic. Also define how races between "cancel" and "complete" resolve.

### 11.4. Following Up After the Flow Expires

Durably saved jobs remain inspectable via an account jobs page or an authorized URL. If a new flow must open to view results, the new flow takes `jobId` as input and re-reads state—never attempt to revive an expired request context.

Job viewing rights and artifact retention periods may differ from HTTP session lifetimes. The UI should distinguish "session expired", "unauthorized", "job no longer retained", and "artifact expired" per policy.

## 12. Measuring Effectiveness and Setting Resource Limits

### 12.1. Measuring Each Segment

```text
T_accept  = time jobId returned - request arrival time
T_queue   = worker start time - job accepted time
T_exec    = finish time - worker start time
T_total   = result ready time - job accepted time
```

Measure p50/p95/p99 for key segments alongside rejection and error rates. Fast acceptance combined with an endlessly growing queue merely defers wait time without solving a capacity deficit.

Useful operational metrics:

- Queued/running job counts, oldest job age, and queue wait times.
- Active workers, queue depth, rejections, and completion throughput.
- Per-dependency durations, DB pool usage, CPU, heap, and I/O.
- Retries, stalled jobs, expired leases, failed jobs, and unreconciled outcomes.
- Polling traffic, status endpoint latency, and flow resume lock-wait rates.

Job IDs and correlation IDs belong in logs/traces; never put per-job IDs into metric labels because cardinality grows unboundedly with work. Logs do not need full commands or sensitive report payloads.

### 12.2. Calculating Capacity from Real Work

With `C` worker slots, each job averaging `S` seconds, and no other bottlenecks, ideal throughput is roughly `C / S` jobs per second. This is a sanity-check estimate; CPU, DB, external API limits, and duration skew can yield lower real capacity.

With 4 slots at 20 seconds/job, capacity is ~0.2 jobs/second. Under a sustained arrival rate of 6 jobs/second from the opening example, queues will grow rapidly unless you add capacity, speed up the work, or throttle intake. Backgrounding does not permit unbounded intake.

Enforce per-user/tenant quotas, report size caps, and active job caps when business rules allow. If background tasks share a DB pool with web traffic, reserve headroom for short web requests; scaling up workers without sizing DB pools can slow down even the status endpoint.

### 12.3. Shutdown and Cleanup Are Part of the Design

During new deployments, stop accepting/claiming new jobs per policy, give running tasks reasonable time to finish, and rely on leases/queues so incomplete jobs are safely re-claimed. Graceful shutdown does not guarantee every multi-minute report completes before process termination.

Define retention policies for jobs, outboxes, temporary files, and artifacts. Delete only per business policy without destroying active jobs or results users still have a right to download. Track orphaned files left when workers crash prior to updating results.

## 13. Testing Without Relying on `sleep`

Flow tests can use a mocked/stubbed `ReportJobs`: `submit` immediately returns a UUID, while fixtures drive state from `QUEUED` to `RUNNING` to `SUCCEEDED`. This verifies navigation without actually building large files.

| Scenario | What to Assert |
| --- | --- |
| Valid submit | Action returns quickly once accepted; flow pauses in `waiting` holding `jobId` |
| `QUEUED` or `RUNNING` | `refresh` returns to `waiting` without calling `submit` again |
| `SUCCEEDED` | Only authoritative status from the service advances the flow to `result` |
| `FAILED` or `CANCELLED` | Routes to matching branch without silently recreating work |
| Resubmit same key and payload | Returns same job; creates no extra business records |
| Same key with changed filters | Rejects/resolves per policy, never returns mismatched results |
| Queue or quota full | Clear busy response; never reports accepting a non-existent job |
| Another account reads `jobId` | Cannot access another owner's status/results |
| Flow expires while worker runs | Job continues per policy; user has a follow-up path |
| Worker dies after artifact creation, before `SUCCEEDED` | Reconciliation/retry avoids corrupt side effects or exposing unready results |
| Two workers receive same notification | Conditional claims and updates protect results per contract |
| Submit response lost after commit | Resubmitting same key locates the already accepted job |

At the unit/flow test layer, drive states with stubs, latches, or test executors instead of `Thread.sleep(10000)`. Always bound test latches/futures with finite timeouts so suites never hang; waiting inside tests is completely different from blocking production requests on tasks.

Integration tests should exercise the real database/queue of your target config to verify commits, claims, and recovery. Load tests must measure submission, completion time, and polling together; measuring only `submit` misses unbounded queue growth.

These scenarios form a verification plan for learners; this document does not claim to have executed them against a pre-built deployment.

## 14. Practice Exercise

1. Pick a synchronously running report-generation action and record request duration, service duration, and data kept in the flow.
2. Design the command, job ID, owner, idempotency key, and terminal states under an explicit contract.
3. Replace the long action with a fast acceptance call; keep `jobId` in the flow and transition to `waiting`.
4. Have a worker process the command independently and write results to the job/artifact store.
5. Add an authorized status endpoint or `refresh` event; stop polling when no longer needed.
6. Reproduce duplicate submissions, full queues, worker crashes, and expired flows; document recovery conditions for each.
7. Compare acceptance latency, completion time, and resource usage before/after; tune limits from measured data.

The goal is a web journey driven by short requests, while background work has an independent lifecycle and observability. Users know whether their request was accepted, can review results later, and never spawn duplicate work merely by retrying a web interaction.
