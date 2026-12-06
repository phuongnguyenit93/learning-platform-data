# Polling, Intervals, and Check Rate Limits

## 1. The Problem: Jobs Run Long, HTTP Requests Should Not Wait Forever

A reporting API may take several minutes to aggregate data. If the client keeps `POST /reports` open until completion, the connection easily times out and the client cannot tell whether the job is still running or has already failed. A common REST pattern is to **accept the request, create a job resource, and let the client poll its status**.

```text
POST /report-jobs         -> 202 Accepted, Location: /report-jobs/j-91
GET  /report-jobs/j-91    -> 200, phase: RUNNING
GET  /report-jobs/j-91    -> 200, phase: SUCCEEDED
GET  /reports/r-91       -> 200, download result if authorized
```

The challenge is not just sending repeated GETs: if 10,000 clients check every second, **10,000 requests/second** hit the endpoint solely to ask “done yet?”. Polling too fast spikes CPU, connections, and database queries; too slowly degrades UX responsiveness.

This lesson belongs to the **Asynchronous Processing** chapter of the `INTEGRATION_API_REST` module, focusing on **wait intervals, rate limiting, job status contracts, and when to stop polling**. Topics such as HTTP statuses, caching, idempotency, authorization, and OpenAPI are applied as needed for hands-on practice with Java/Spring.

### Learning Objectives

- Design a **submit + status** endpoint pair with `202`, `Location`, status resource, and terminal states.
- Choose fixed, backoff, or server-directed polling schedules; apply **jitter, deadlines, and retry budgets**.
- Distinguish **“job not finished”** from HTTP errors such as `429`, `503`, `404`, and from a `FAILED` job.
- Estimate load from client count and interval; rate-limit polling by user, tenant, and system.
- Implement a Spring server/client and write tests for polling schedules, security, and terminal states.

## 2. Minimal HTTP Contract for a Job

The client sends:

```http
POST /report-jobs HTTP/1.1
Host: api.example.test
Content-Type: application/json
Authorization: Bearer <token>
Idempotency-Key: export-c42-2026-10

{"month":"2026-10","format":"csv"}
```

The server only **accepts for processing**, with no result yet:

```http
HTTP/1.1 202 Accepted
Location: /report-jobs/j-91
Retry-After: 3
Cache-Control: no-store
Content-Type: application/json

{
  "id": "j-91",
  "phase": "QUEUED",
  "nextPollAfterSeconds": 3,
  "links": {"self": "/report-jobs/j-91"}
}
```

`202 Accepted` means the request has been accepted for processing but **completion is not yet confirmed**; the job may still fail or be cancelled. Under this contract, `Location` points to the **job tracking resource**.

**Caution on `Retry-After` with `202`:** this API adopts the convention that the header suggests how long to wait before the first GET. Do not assume every HTTP client automatically understands that polling meaning; it is an **application convention that must be documented**. The `nextPollAfterSeconds` field expresses the same rule in the body.

After waiting, the client sends:

```http
GET /report-jobs/j-91 HTTP/1.1
Authorization: Bearer <token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{
  "id": "j-91",
  "phase": "RUNNING",
  "progressPercent": 45,
  "nextPollAfterSeconds": 5
}
```

`200` is right because **the status GET succeeded**, even though the job has not finished. Even if `phase = FAILED`, GET can still return 200: a business failure of the job and an HTTP failure of the read request are two separate layers.

### Contract Terms to Publish

| Property | Meaning to specify |
|---|---|
| `Location` | URI of the job, whether readable right after `202` or subject to visibility lag |
| `phase` | Valid states, terminal states, and allowed state transitions |
| Polling hint | Initial/subsequent wait interval, min/max bounds, and fallback |
| Result | `resultUrl` or download link upon `SUCCEEDED` |
| Job error | Safe `errorCode` upon `FAILED`, without exposing internal exceptions |
| Retention | When status/result expire and what response is returned after deletion |
| Permissions | Who may GET status, cancel the job, and read the result |
| Quotas | Polling rate, concurrent jobs per principal/tenant |
| Duplicate requests | How duplicate job creation is prevented if POST loses its response |

Do not stuff every piece of metadata into every response: publish only what genuinely helps clients behave correctly.

## 3. Job Lifecycle: Knowing When to Stop

```mermaid
stateDiagram-v2
    [*] --> QUEUED: 202 Accepted
    QUEUED --> RUNNING: worker claims work
    RUNNING --> SUCCEEDED: completed
    RUNNING --> FAILED: terminal error
    QUEUED --> CANCELLED: cancellation confirmed
    RUNNING --> CANCELLED: worker confirms cancel
    QUEUED --> FAILED: cannot process
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

**`SUCCEEDED`, `FAILED`, and `CANCELLED` are terminal**. Upon reaching a terminal state, the client stops polling; do not keep sending GET every few seconds.

| Phase | GET status HTTP code | Client action |
|---|---|---|
| `QUEUED` | Usually `200` | Wait and retry per hint |
| `RUNNING` | Usually `200` | Show progress if available, poll with bounds |
| `SUCCEEDED` | `200` | Stop, download result via authorized URL |
| `FAILED` | `200` | Stop, display business error code |
| `CANCELLED` | `200` | Stop, confirm cancellation |
| Job does not exist / hidden | Usually `404` | Do not retry indefinitely |
| Job past retention, known to have existed | Optionally `410 Gone` | Stop or offer creating a new job |

If a worker retries a step internally, there may be a `RETRYING` state or attempt counter; the **logical job ID should remain stable** so the client does not have to track multiple new jobs.

### Percentage Progress Is Optional

Many jobs cannot estimate progress accurately. Do not return a fake `80%` and stall there. If `progressPercent` is present, state whether it measures the entire job or a single step, whether it can decrease on worker retry, and how often it updates. Do not make recording progress heavier than the job itself.

## 4. Proper Polling Loop: Wait, GET, Evaluate, Then Schedule Next

```mermaid
sequenceDiagram
  participant C as Client
  participant API as REST API
  participant W as Worker
  C->>API: POST /report-jobs
  API->>W: Enqueue after durable state commit
  API-->>C: 202 + Location + wait 3s
  Note over C: Wait ~3 seconds
  C->>API: GET /report-jobs/j-91
  API-->>C: 200 RUNNING + wait 5s
  Note over C: Wait ~5 seconds
  W-->>API: Update SUCCEEDED
  C->>API: GET /report-jobs/j-91
  API-->>C: 200 SUCCEEDED + resultUrl
  Note over C: Stop polling
```

A well-designed client ensures **at most one in-flight status GET per job at a time**. Do not use `setInterval` unconditionally if the previous GET could take longer than the interval; overlapping requests allow an older response to arrive after a newer one, causing the UI to regress states.

Before scheduling the next GET, check:

1. Is the job still non-terminal?
2. Is there a valid hint?
3. Is the user still viewing/expecting the result?
4. Has the max attempt count or overall deadline been exceeded?
5. Did `429`/`503` require waiting longer?
6. Is another subscription/timer on the device already polling the same job?

**Polling a job is not submitting the job again.** Once the initial POST returned 202, the client must monitor the provided URI rather than repeating POST to check progress.

## 5. Three Wait Interval Strategies

| Strategy | Example | Benefit | Trade-off |
|---|---|---|---|
| **Fixed** | GET every 5 seconds | Simple, predictable | Wastes requests on long jobs |
| **Exponential backoff** | 2s → 4s → 8s → 15s | Cuts load during long waits | May detect completion slightly later |
| **Server-directed** | `nextPollAfterSeconds` by phase/capacity | Adapts to server conditions | Needs consistent schema/hints and a fallback |

### Fixed Interval

Suitable when job duration is fairly consistent and client count is moderate. **Do not pick 1 second just because the UI wants fast updates**: calculate load on the status endpoint and the freshness actually required.

### Backoff with Jitter

An illustrative formula for the wait before poll `n`:

\[
d_n=\min(d_{\max}, d_0 \times 2^{n-1})+J_n
\]

With `d_0=2s`, `d_max=15s`, and `J_n` as non-negative jitter from 0–1 second. If the contract requires a **hard** ceiling, clamp after adding jitter or state clearly that `d_max` is only the base cap.

Jitter reduces the risk of clients simultaneously firing GETs at seconds 2, 4, and 8 after a large burst of job submissions. When the server requires a **minimum wait**, do not use negative jitter that would cause the client to poll earlier.

### Server-Directed

The server can hint `QUEUED → 10s` and `RUNNING → 5s`. Clients still need to clamp invalid values such as negatives while avoiding conflicts with rate limits. One rule:

```text
suggested = valid hint or localBackoff
minimumWait = max(suggested, serverRateLimitMinimumIfAny)
actualWait = minimumWait + nonNegativeJitter

if actualWait exceeds interactive deadline:
    stop polling session and allow the user to check back later
else:
    schedule GET after actualWait
```

**Never clamp below the minimum wait required by the server.** If `Retry-After` is 60 seconds while the deadline only has 5 seconds left, stop cleanly rather than polling after 5 seconds.

## 6. Estimating Polling Load Before Deployment

With `N` jobs actively monitored, each queried roughly every `T` seconds:

\[
\mathrm{poll\ RPS}\approx\frac{N}{T}
\]

| Actively polled jobs | Interval | Approximate poll RPS |
|---:|---:|---:|
| 1,000 | 2 seconds | 500 |
| 10,000 | 2 seconds | 5,000 |
| 10,000 | 10 seconds | 1,000 |
| 50,000 | 10 seconds | 5,000 |

This is the **average when clients are evenly spread**, before accounting for bursts, retries, or multiple open tabs. If all 10,000 clients poll together on the 10-second mark, peaks can still be huge. **Jitter reduces synchronization, rate limits protect the server**, and cheap indexed queries let the endpoint absorb load.

### Keeping GET Status Lightweight

- Query by **job ID and permission/tenant scope**, with an appropriate index.
- Return a small DTO—do not recompute the report or query total result rows.
- Read pre-persisted status—do not enqueue a new job on GET.
- Never JOIN the full report dataset just to fetch progress.
- Separate status read traffic from worker paths if they contend for the same connection pool.
- Monitor p95, DB read QPS, rows scanned, and worker throughput.

A 5,000 RPS polling endpoint must never become the place where heavy reporting SQL runs.

## 7. Distinguishing 202, 200, 429, 503, and Other Errors

| Response | Interpretation | What the client should do |
|---|---|---|
| **202** from POST | Accepted for processing, not done | Take Location, wait, then GET status |
| **200** from GET status | Job read succeeded | Check `phase`; stop if terminal |
| **304** from conditional GET | Representation unchanged | Use stored copy if permitted |
| **429** | Poll exceeded rate/quota | Respect Retry-After/backoff or stop |
| **503** | Status service temporarily unavailable | Retry GET within budget/deadline |
| **401** | Missing/invalid credentials | Refresh credentials within limits |
| **403** | Not authorized to access job | Stop, do not retry blindly |
| **404** | Not found or hidden resource | Stop, except under bounded eventual consistency contracts |
| **410** | Job gone per status code semantics | Stop or intentionally create a new job |

`Retry-After` can be a **non-negative integer number of seconds** or an **HTTP-date**. On `429` and `503`, it is commonly used to schedule when to try again. On **`202`**, the example at the start uses it as an **API-defined polling hint**; GET status polling is not automatically standardized by that header alone.

Rate-limit example:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 12
Content-Type: application/problem+json

{
  "type":"https://api.example.test/problems/poll-rate-limited",
  "title":"Polling rate exceeded",
  "status":429,
  "code":"POLL_RATE_LIMITED"
}
```

A client polling every 2 seconds must not keep that cadence after receiving a 12-second wait instruction. `Retry-After` **does not guarantee the next attempt will succeed**, nor does it replace deadlines and retry budgets.

## 8. The Server Must Enforce Limits, Not Merely Advise Clients

Buggy clients, crawlers, or multiple open tabs can still fire rapid requests. Rate limiting typically needs layered enforcement:

- **Per job**: prevent polling the same job too rapidly.
- **Per user/tenant**: total polling quota across multiple jobs.
- **Per IP**: secondary abuse protection, though not a substitute for auth; many users share a NAT.
- **Global**: protect the status service and database with concurrency/rate caps.
- **Concurrent active jobs**: job-creation quota is separate from polling quota.

A token-bucket limiter provides a **refill rate** and **burst capacity**. When exceeded, the server returns `429` with a wait policy; a small reasonable burst when a user opens the screen is fine, **not unlimited bursting**.

If the API runs multiple instances, in-memory counters per node make quotas inaccurate. Consider a gateway/shared limiter or corresponding distributed mechanism.

Do not update a `lastPolledAt` timestamp on the primary database for **every** GET if doing so turns the status endpoint into a write bottleneck. Use a high-throughput limiter or suitably sampled telemetry.

## 9. Deadlines, Screen Lifecycles, and Stopping on Time

A polling session should not run forever.

| Limit | Meaning | Illustrative example |
|---|---|---|
| `maxPolls` | Max status GETs in a single session | 30 |
| `overallDeadline` | Total wait time before switching UX | 2 minutes |
| `backgroundPolicy` | When tab is backgrounded / user leaves screen | Pause and allow resuming |
| `serverWaitHint` | Minimum wait interval to obey | 3–10 seconds by phase |

Three distinct outcomes require different UI states:

- **SUCCEEDED**: stop polling, allow downloading the report.
- **FAILED/CANCELLED**: stop, show an actionable reason.
- **Deadline exceeded**: stop the active waiting loop and say **“Work may still be running; please check back later”**—never claim the job failed.

When a user closes the tab, cancelling the timer/subscription **does not cancel the server-side job**. If cancellation is needed, expose a dedicated cancel action with published permissions and states; the cancel request itself may only be accepted while a worker later confirms `CANCELLED`.

## 10. Eventual Consistency: Why 404 Right After 202 Is Dangerous

A design bug: POST returns `202 + Location`, yet an immediate GET returns `404` because the job record was not persisted yet, the queue received it before the DB committed, or a read replica lagged.

**Preferred design:** emit `202` only after a **durable and queryable** record/operation identity exists via the committed path. Coordinate transactions and queues to avoid orphan jobs.

If the system **has visibility lag** that cannot be eliminated, the contract must specify:

- Temporary `404` applies only to a **newly created job with a known ID**, within a small bounded window.
- Clients use backoff and deadlines, never retrying every `404` on arbitrary URIs.
- Once the window expires and `404` persists, stop/error instead of polling forever.
- `410 Gone` can indicate expired retention when the server knows the resource used to exist.

Clients must distinguish `404` used to hide unauthorized access from transient post-creation `404`; **never build retry behavior that probes and leaks the existence of other users' jobs**.

## 11. Caching, ETags, and Stale Status Responses

Job status changes frequently and is usually private per user/tenant. For sensitive data, return `Cache-Control: no-store` so it is never kept in shared caches. When policy permits **private caching**, you can use `Cache-Control: private, no-cache` paired with ETags so clients send `If-None-Match` and receive `304 Not Modified` if unchanged.

**304 has no body**, so the client must retain a valid representation from the prior GET. Do not pair `no-store` with logic that expects a stored body to handle 304. ETags must change whenever phase, progress, or result changes; GET must still verify authorization. **304 does not replace polling limits:** revalidation still consumes requests and server resources.

## 12. Separating the Status Read Path from the Worker Path

```mermaid
flowchart LR
  C[Client] -->|POST create| A[Spring REST API]
  A --> D[(Durable job store)]
  A --> Q[(Job queue)]
  Q --> W[Worker]
  W --> D
  W --> R[(Result storage)]
  C -->|GET status| A
  A -->|Query by job ID and tenant| D
```

A solid backend requires:

1. Generate identity and persist job state **durably** before ACKing per contract.
2. Workers transition `QUEUED → RUNNING → terminal`; guard transitions with transactions/versions so terminal states cannot move backward.
3. GET status reads only a lightweight record, never re-invoking heavy business logic.
4. Results have their own retention and authorization.
5. Internal worker retries do not create a new job resource per attempt.
6. Progress updates are throttled rather than written too frequently, avoiding DB write pressure.
7. If the queue/store is temporarily unavailable, POST must return an appropriate HTTP error instead of faking a successful `202`.

Job orchestration can sit on a relational DB, queue, workflow engine, or equivalent technology. What matters is **clear creation/observation path semantics**, not a specific tool.

## 13. Java/Spring Server: Creating and Querying Jobs

Spring MVC example combining DTOs, statuses, and headers; services/types outside the controller are **illustrative abstractions**:

```java
import java.net.URI;
import java.util.UUID;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

enum JobPhase {
    QUEUED, RUNNING, SUCCEEDED, FAILED, CANCELLED;

    boolean terminal() {
        return this == SUCCEEDED || this == FAILED || this == CANCELLED;
    }
}

record ExportRequest(String month, String format) {}

record JobView(
    UUID id,
    JobPhase phase,
    Integer progressPercent,
    Integer nextPollAfterSeconds,
    String resultUrl,
    String errorCode
) {}

@RestController
@RequestMapping("/report-jobs")
class ReportJobController {
    private final ReportJobService jobs;

    ReportJobController(ReportJobService jobs) {
        this.jobs = jobs;
    }

    @PostMapping
    ResponseEntity<JobView> create(
            @RequestBody ExportRequest request,
            Authentication authentication) {
        JobView job = jobs.submitDurably(authentication, request);
        return ResponseEntity.accepted()
                .location(URI.create("/report-jobs/" + job.id()))
                .header(HttpHeaders.RETRY_AFTER, "3")
                .cacheControl(CacheControl.noStore())
                .body(job);
    }

    @GetMapping("/{id}")
    ResponseEntity<JobView> status(
            @PathVariable UUID id,
            Authentication authentication) {
        JobView job = jobs.findVisible(authentication, id);
        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(job);
    }
}
```

**Required in a real application:** `ReportJobService` with persistence/queueing, auth/tenant checks inside `submitDurably` and `findVisible`, input validation, job creation quotas, POST idempotency, 404/429/503/Problem Details, and DTO schemas. Having an `Authentication` parameter alone does not mean authorization is enforced.

`nextPollAfterSeconds` should only appear or carry meaning while the job is non-terminal; `resultUrl` should only be populated when the result is ready and the caller is authorized. **A `FAILED` job read via GET still returns 200**, never wrapped as HTTP 500.

## 14. Java/Spring WebClient: Non-Blocking Polling

The example below uses **Reactor Mono** and a sequential polling loop. It intentionally **does not automatically retry HTTP errors**: production code must add explicit policies for `429/503`, auth, and network errors rather than retrying every exception.

```java
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public class ReportJobPoller {
    private final WebClient client;

    public ReportJobPoller(WebClient client) {
        this.client = client;
    }

    public Mono<JobView> awaitTerminal(UUID id) {
        return poll(id, 0).timeout(Duration.ofMinutes(2));
    }

    private Mono<JobView> poll(UUID id, int polls) {
        if (polls >= 30) {
            return Mono.error(new IllegalStateException(
                    "Status check limit exceeded"));
        }

        return client.get()
                .uri("/report-jobs/{id}", id)
                .retrieve()
                .bodyToMono(JobView.class)
                .flatMap(job -> {
                    if (job.phase().terminal()) {
                        return Mono.just(job);
                    }

                    int hint = job.nextPollAfterSeconds() == null
                            ? 3 : job.nextPollAfterSeconds();
                    int seconds = Math.min(15, Math.max(2, hint));
                    long jitterMs = ThreadLocalRandom.current()
                            .nextLong(0, 1000);

                    return Mono.delay(Duration.ofMillis(
                                seconds * 1000L + jitterMs))
                            .then(Mono.defer(() -> poll(id, polls + 1)));
                });
    }
}
```

### Reading the Example's Boundaries Accurately

- Maximum of **30 GETs per subscription**, overall timeout 2 minutes.
- `Mono.delay` does not block the event loop; the next request starts only after the previous one returned and waited.
- Cancelling the subscription stops active timers/client requests; **it does not cancel the server job**.
- Prevent multiple components from calling `awaitTerminal` on the same job and spawning duplicate polling loops.
- `retrieve()` turns 4xx/5xx into exceptions by default without retrying; this behavior is controllable.
- The snippet **does not yet parse `Retry-After`, handle 429/503, refresh tokens, handle ETags, handle network failures, or enforce rate policies**. Those belong in a tested adapter/policy layer.
- Clamping to at most 15 seconds is **illustrative only**: if the server asks to wait at least 60 seconds, do not clamp down to poll early; stop or schedule according to contract.
- In a standalone client project, define `JobView`/`JobPhase` DTOs or generate them from the contract instead of depending on server packages.

### What Branches Should a Complete Policy Have?

```text
GET status:
  200 + terminal        -> stop, return job outcome
  200 + non-terminal    -> schedule next GET per hint and budget
  304                   -> reuse cached representation only if allowed
  429 + Retry-After     -> wait at least as instructed or stop on deadline
  503                   -> bounded backoff, circuit breaker, then GET again
  401                   -> authenticate correctly, prevent refresh loop
  403, 410              -> stop
  404                   -> stop unless bounded visibility contract applies
  network timeout       -> retry GET only within budget/deadline
```

Do not attach `retryWhen` to all exceptions: 403/404/410, validation failures, or schema errors rarely recover by resending the exact same request.

## 15. Security: The Status Resource Must Also Be Authorized

`/report-jobs/j-91` can reveal report names, customer data processing progress, file paths, or system errors. **Knowing a job ID does not grant permission to view it.**

- **Authenticate/authorize every GET** by owner/tenant/role, not only on POST.
- Unguessable job IDs reduce enumeration but **do not replace authorization**.
- Derive tenant from verified identity, never trust a caller-supplied `tenantId`.
- `404` may be used to hide existence instead of `403`, applied consistently per policy.
- Do not put SQL, internal hostnames, stack traces, PII, or secret storage paths in `errorCode`/`resultUrl`.
- Result download paths must verify authorization; if using limited signed URLs, mint them only after authorization and manage expiration.
- Limit both **how many jobs can be created** and **polling frequency** to prevent abuse.
- Never allow CDNs to share cached status across users/tenants; choose `no-store`/`private` per policy.
- If permissions are revoked mid-job, the next GET must evaluate **current** permissions.
- CORS does not replace authorization; dynamic tokens and job IDs should not be used as metric labels.

### Multiple Tabs Scenario

A user opens 5 tabs all tracking one job: each tab polling every 2 seconds generates 2.5 GET/s for the same job. The frontend can share subscriptions across components or coordinate across tabs; however, **the server must still enforce quotas**, never relying on client goodwill.

## 16. Testing HTTP Behavior and Polling Schedules in Spring

### Essential Test Matrix

| Scenario | Expectation |
|---|---|
| Valid POST | 202, Location pointing to status resource, body QUEUED, proper hint |
| GET RUNNING | 200, valid progress/hint |
| GET SUCCEEDED/FAILED/CANCELLED | 200 and terminal phase; client stops |
| Poll exceeding quota | 429 and valid Retry-After |
| Status service temporarily unavailable | 503; client backs off within deadline |
| Invalid/expired token | 401; no infinite refresh loop |
| User B reads A's job | 403 or 404; status/result not leaked |
| Expired job | 404/410 per retention contract |
| Polling schedule | No GET before hint, no overlapping requests |
| Client cancels | Timer stops, server job not assumed cancelled |
| Out-of-order responses | UI never regresses from terminal back to RUNNING |
| Visibility after 202 | Status URI queryable per contract |
| Load test | Poll RPS, p95, quotas, and DB load within SLO |

### Illustrative MockMvc Assertions

Assuming `mockMvc`, appropriate service mocks/fixtures, and Spring Security test dependencies:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;

mockMvc.perform(post("/report-jobs")
        .with(user("alice"))
        .contentType("application/json")
        .content("{\"month\":\"2026-10\",\"format\":\"csv\"}"))
    .andExpect(status().isAccepted())
    .andExpect(header().exists("Location"))
    .andExpect(header().string("Retry-After", "3"))
    .andExpect(jsonPath("$.phase").value("QUEUED"));

mockMvc.perform(get("/report-jobs/{id}", id)
        .with(user("alice")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.phase").value("RUNNING"));
```

These are assertion fragments, **not a standalone runnable test class**. If the application enables CSRF protection for session-based POSTs, set up a CSRF token; also verify Location contains the newly created ID rather than merely existing.

### Client and Integration Tests

1. Stub returns RUNNING three times then SUCCEEDED: client stops cleanly with no extra GETs.
2. Stub hints 5 seconds: use **virtual time / test scheduler** to verify no polling before the mark, avoiding real sleeps that cause flaky tests.
3. Stub returns `429 Retry-After: 20` with 4 seconds left on deadline: client stops rather than retrying at 2 seconds.
4. Stub returns 503 repeatedly: stops when budget is exhausted, avoiding a retry storm.
5. Check FAILED job: stops, does not automatically POST another job.
6. Two accounts A/B call the same URL: no data leaks via API or proxy.
7. Load test from 1,000–10,000 virtual clients: measure avg/peak RPS, p95, DB QPS, 429s, and worker throughput.

MockMvc **does not verify** distributed rate limiters, CDNs, replica visibility lag, or real networking. Use an integration environment matching production request paths for those requirements.

## 17. Observability and Alternatives to Polling

Measure **status GET RPS, p95 latency, polls/job, 429/503s, and deadline exceeded** separately from worker **queue depth, queue wait, execution time, and SUCCEEDED/FAILED rates**. Track cross-tenant denials and quota-exceeded requests. Do not put job IDs, user IDs, tokens, or raw URLs in high-cardinality metric labels; use protected logs/traces only when investigating specific jobs.

When near-real-time updates are needed at scale or clients do not keep screens open, consider **SSE** (one-way push), **WebSocket** (two-way), **webhooks** (system-to-system callback), or **long polling** (held GET with timeout). Each option adds requirements for connections, reconnection, or callback protection. Even when using push, `GET /report-jobs/{id}` remains valuable to recover state after a disconnect.

## 18. Case Study: 20,000 Users Waiting on Report Exports

A system has 20,000 monitored jobs. Polling **once per second** generates roughly **20,000 GET/s** before retries, risking connection-pool contention with workers.

**Improvement plan:**

1. POST returns `202` + Location after durably persisting the job; GET reads only a DTO by ID + tenant.
2. `QUEUED` hints 10 seconds, `RUNNING` 5 seconds; clients add jitter and never overlap GETs.
3. Server limits per-job/tenant polling; returns `429`/Retry-After when exceeded, clients enforce deadlines and stop at terminal states.
4. Monitor poll RPS, queue time, and job completion separately; leaving the page only stops polling.

With an average 10-second interval, average GET rate drops from **20,000 down to roughly 2,000 RPS** in the simple model. Peak traffic still requires load testing with jitter, 429/503 responses, and multiple tenants.

### Exercise

Design the status GET contract for a 15-minute job with 5,000 clients: define phases, hints, quotas, expected RPS, terminal states, 429, 404 after 202, result download permissions, and at least five integration tests covering the polling schedule.

## 19. Release Checklist

- [ ] POST returns `202` when only accepting work; `Location` points to a trackable job.
- [ ] Job state is durable; GET never enqueues or re-runs business logic.
- [ ] GET typically returns `200` for both RUNNING and FAILED, with clients branching on `phase`.
- [ ] Terminal states are explicit; clients stop polling promptly.
- [ ] Hints, minimum wait intervals, fallback, jitter, and deadlines are published.
- [ ] `Retry-After` on 202 (if used) is documented as an API convention.
- [ ] 429/503 responses are handled with backoff and budgets, never spamming.
- [ ] No unintended overlapping status GETs.
- [ ] Server enforces rate limits per job/principal/tenant and system-wide load.
- [ ] Status endpoint is lightweight, indexed, and never recomputes reports.
- [ ] 404 after 202 and retention/410 have clear contracts; no infinite retries.
- [ ] Both GET job and result URLs enforce current authorization, preventing cross-tenant leaks.
- [ ] Cache policies protect private data; 304 is used only with valid representations.
- [ ] Tests cover HTTP 202/200/429/503, terminal states, A/B authorization, virtual time, and concurrent load.
- [ ] Separate metrics exist for polling and workers; transition paths to SSE/webhooks exist if workloads demand it.

## 20. Core Takeaways

**Polling is a communication-cadence contract**, not an infinite GET loop. The common REST pattern is: **`POST → 202 + Location`**, followed by **`GET status → 200 + phase`** until the job reaches a terminal state. Sensible intervals, jitter, deadlines, and server-side rate limiting determine whether the system survives thousands of waiting clients.

In Java/Spring, persist job state durably, keep GET lightweight, and verify authorization on every read. Test not only status codes, but **when clients send GETs, request counts, stopping on terminal states, and reactions to 429/503**. When near-real-time updates at scale are needed, choose SSE, WebSockets, webhooks, or long polling—while keeping a reliable job status source to recover after disconnects.
