# Limiting Concurrency Based on Client, Server, and Dependent Service Capacity

In HTTP request–response communication, sending multiple requests concurrently can shorten overall wait time. However, **more concurrent requests do not automatically mean faster**. When a client opens too many requests, the server must handle more work simultaneously, queues grow, and connections and memory remain tied up; if the server also calls a database or downstream service, the bottleneck may lie further downstream.

Therefore, HTTP performance should be designed as a chain of **concurrency budgets**: the client bounds how many requests are awaiting results; the server bounds accepted and executing work; and each dependent service has its own limit. When any layer hits its threshold, the system must **wait in a controlled way, throttle rates, or reject early** instead of accepting unbounded work.

Example: A Java program sends 10,000 GET requests to fetch product information. Launching 10,000 tasks at once can exhaust client RAM, deplete server threads or streams, and saturate the database connection pool. If only eight requests are active at a time, the program can reuse connections, measure latency, process results continuously, and tune the limit up or down based on metrics. This lesson explains how to choose, enforce, and verify those limits within proper HTTP semantics.

## 1. Concepts That Must Be Separated

| Concept | Question Answered | Units and Example |
|---|---|---|
| **Concurrency** | How many requests are currently being processed or awaiting completion? | 8 in-flight requests |
| **Throughput** | How many requests complete within a time interval? | 100 requests/second (RPS) |
| **Latency** | How long does one request take from start to result at the chosen boundary? | 200 ms; p95 is 500 ms |
| **Rate limit** | How many requests may be initiated within a time window? | 60 requests/minute |
| **Queue length** | How many accepted jobs are waiting to be served? | 20 queued requests |
| **Capacity** | How much load can a layer handle while keeping target latency, error rate, and resource headroom? | Depends on CPU, I/O, pools, and request type |

**Concurrency** is the number of active tasks in progress; **rate** is the pace at which work starts or finishes. A program can fire 10 requests simultaneously in a short burst while staying within an average limit of 10 requests/minute; conversely, a program keeping exactly eight requests in flight continuously can generate thousands of requests/minute if each completes very quickly. Therefore, **a concurrency-limiting semaphore** and **a rate-limiting token bucket** solve different requirements and sometimes must be used together.

**In-flight** needs a consistent definition. For a client fetching a small JSON payload, it can be measured from request start until the full body is read or cancelled. For a long-lived streaming endpoint, a request can continue occupying a stream, connection, and resources even after response headers arrive. Releasing a permit as soon as headers arrive can undercount the concurrency actually in flight.

### One Request Traverses Multiple Limits

~~~mermaid
flowchart TD
    C["Client: max 8 active HTTP requests"]
    G["Gateway: inbound load control"]
    S["Application: processing and queue limits"]
    D["Database: pool and concurrent query cap"]
    X["Search/payment service: separate quota"]
    C --> G --> S
    S --> D
    S --> X
~~~

The number **8** is only a starting example. No single value fits every client, endpoint, HTTP version, or infrastructure.

## 2. Why Can Increasing Concurrency Slow the System Down?

At low load, raising concurrency typically reduces CPU and I/O idle time. Beyond a threshold, however, resources can saturate:

1. **Client:** more sockets/streams, buffers, response payloads, and pending tasks; the UI or process may run out of memory.
2. **Gateway or reverse proxy:** queues and open connections grow, potentially hitting connection/stream limits or timeouts.
3. **Application server:** CPU, thread pools, event loops, heap, locks, and connection pools suffer contention.
4. **Database and dependent services:** concurrent queries/calls exceed serving capacity; connection acquisition waits rise before queries even start.
5. **Network:** bandwidth limits and congestion make each body transfer take longer; timeout-triggered retries add even more load.

The typical symptom is **latency rising before throughput grows further**, followed by increasing timeouts, 503s, and 429s. When responses slow down, the same arrival rate keeps more requests in flight, holding resources even longer. This load-amplification loop must be detected through empirical observation.

### Little's Law for Estimating In-Flight Requests

For a stable system over a measurement interval, **Little's Law** states:

\[
L = \lambda \times W
\]

Where:

- \(L\): **average number of tasks** inside the measured boundary;
- \(\lambda\): **average completion/arrival rate** (requests/second) in steady state;
- \(W\): **average time a task stays** inside that boundary (seconds).

If a client completes an average of **80 requests/second** and each request remains in flight for **0.25 seconds** on average, the average in-flight count is approximately:

\[
L = 80 \times 0.25 = 20\ \text{requests}
\]

If average duration climbs to **1 second** while trying to sustain 80 requests/second, average in-flight requests would need to reach roughly **80**. When resources are finite, trying to preserve throughput by inflating concurrency worsens saturation.

**Do not over-extrapolate:** This formula does **not** say "setting the limit to exactly 20 is optimal". It relates **observed averages in steady state**, not p95/p99 values for deriving a safe cap. Choosing a limit requires measuring peak load, latency variance, SLA targets, workload types, and spare resource headroom.

## 3. Client-Side Limits: How Many HTTP Requests Can Fly at Once?

The client is often the most convenient place to prevent a burst of thousands of tasks from turning into thousands of simultaneous requests. Before sending, the client checks **whether a permit is available**; if none is free, it waits, queues finitely, or reports overload. When a request completes, fails, or is cancelled, the client releases the permit.

~~~text
List of 10,000 URLs
        |
        v
  Bounded scheduler
        |
        +----> [GET 1] ----\
        +----> [GET 2] -----+----> Complete -> process result -> grant new slot
        +----> [GET 3] ----/
        |
  Remaining URLs stay at the input source or in a bounded queue
~~~

### 3.1. Limiting by Task or by Target Host?

A client may need several distinct budgets:

- **Global cap:** maximum active requests across the whole application to protect RAM, file descriptors, CPU, and bandwidth.
- **Per-origin/per-host cap:** limits calls to a single target server so one endpoint cannot consume all resources.
- **Per-endpoint/per-dependency cap:** endpoints downloading large files, running heavy queries, or billing per call may need separate budgets.
- **Per-user or per-tenant cap:** prevents one user from starving all slots for others.

Using only **one** global semaphore can cause **head-of-line blocking**: a slow group of requests occupies all slots and forces fast requests to wait. Using only per-host semaphores allows the sum across many hosts to exceed client capacity. Designs often combine a **global limit** with **per-group limits**, acquiring permits in a consistent order to reduce the risk of holding one permit while waiting too long for another.

### 3.2. HTTP Version Affects Transport, Not Backend Capacity

| Version | Parallelism Related to Client | What Not to Conclude |
|---|---|---|
| **HTTP/1.1** | Can maintain and reuse multiple connections; many clients use separate connections for concurrent requests. | There is no universal fixed "six connections" number for every browser, library, and configuration. |
| **HTTP/2** | Multiple concurrent streams over one connection; peers can advertise a stream cap via **SETTINGS_MAX_CONCURRENT_STREAMS**; has flow control. | One HTTP/2 connection does not mean the backend handles infinite requests. Stream caps are not database limits. |
| **HTTP/3** | Multiple streams over QUIC with protocol stream limits and flow control. | Removing TCP-level head-of-line constraints does not eliminate origin CPU, RAM, quotas, or latency. |

Even when HTTP/2/HTTP/3 permits many requests on one connection, the server may handle only a few heavy operations effectively. Conversely, setting an overly tiny limit for lightweight requests can leave CPU and network idle. **HTTP framing and multiplexing govern how messages travel; concurrency budgets govern how much application load is allowed.**

Do not open extra HTTP/2/HTTP/3 connections just to bypass a peer's advertised stream limit. Use standard client APIs, measure performance, and respect server policies.

## 4. Server-Side Limits: How Much to Accept, How Long to Queue?

An HTTP server faces three distinct questions:

1. **How many connections/streams are open?** A connection may be idle or slowly streaming a response without tying up a worker thread.
2. **How much actual work is running?** Handler/service tasks contending for CPU, thread pools, event loops, or downstream dependencies.
3. **How many tasks are allowed to wait?** An overly long queue causes requests to time out before being served while holding resources needlessly.

Thus **connection**, **active request**, **worker**, and **queue** limits are not interchangeable. Depending on the runtime (thread-per-request, event loop, virtual threads, etc.), a request waiting on I/O has a different cost from heavy CPU computation.

### 4.1. Admission Control and Bounded Queues

When the server hits maximum active processing capacity, there are three options:

| Option | Suitable When | Risks to Avoid |
|---|---|---|
| **Wait briefly in a bounded queue** | Short load spikes that recover quickly | Long queues cause deadlines to expire before reaching a worker. |
| **Reject early** | Capacity is exhausted and waiting more helps nothing | Must return an appropriate status, optionally with Retry-After. |
| **Offload to asynchronous processing** | Long-running work where business flow supports job IDs | Requires job status tracking, progress checks, queue bounds, and durability. |

Pseudocode model for a synchronous handler:

~~~text
When a request arrives:
    if unable to acquire a permit before deadline:
        return 503 Service Unavailable (on service overload)
        optionally include Retry-After if a valid estimate exists
        stop

    try:
        execute work within the permit scope
        produce and complete response
    finally:
        release permit
~~~

**Note on streaming/async:** "Completing the response" may occur after the handler returns control. A permit protecting a resource used for the entire response lifetime must be released in the **completion/error/cancel** callback, not immediately when body emission begins. Conversely, if a permit only protects CPU work or a DB query, it can be released as soon as that resource is no longer held.

Do not hold a database permit for the entire time a client downloads a video or listens to an SSE stream for hours if the task is no longer holding a database connection. Limits must match the **lifecycle of the protected resource**.

### 4.2. Status Codes and Overload Signals

- **429 Too Many Requests:** the client sent too many requests under the applicable rate/quota policy, typically scoped by user, API key, source address, or quota. A **Retry-After** header may suggest how long to wait.
- **503 Service Unavailable:** the server is temporarily unable to serve, such as during overload or maintenance; may include **Retry-After**.
- **504 Gateway Timeout:** the gateway/proxy did not receive a timely upstream response; not necessarily a client quota issue.
- **502 Bad Gateway:** the gateway/proxy received an invalid upstream response; diagnose the dependency side.
- **200 OK** with full body: request succeeded; however, this does not prove the system has unlimited capacity for more requests.

**Retry-After** can be a non-negative number of seconds (e.g., **Retry-After: 3**) or an HTTP-date. Clients must parse both formats properly, honor their own deadlines, avoid synchronized retries across all clients, and never retry indefinitely. Do not return **200 OK** for an actually rejected request and force clients to inspect an undocumented error field.

If long-running work is accepted to run outside the request lifecycle, **202 Accepted** paired with a status-check endpoint can be appropriate, though the job queue itself still needs bounds to avoid piling up downstream load.

## 5. Dependent Services May Have the Tightest Limit

Many endpoints do more than local computation:

~~~mermaid
flowchart LR
    C["Clients"] --> A["API: auth and aggregation"]
    A --> D["DB: 24-connection pool"]
    A --> S["Search: quota of 12 concurrent tasks"]
    A --> P["Payments: per-API-key quota"]
~~~

Suppose one application replica has a **24-connection** database pool, reserving **4 connections** for admin/background tasks. Initial concurrency budget for queries from the request path is roughly **20**. If a request holds one DB connection during its query, concurrent DB queries should not exceed this budget; **this does not mean the whole HTTP server can only accept 20 requests**, because requests that skip the DB or have finished querying can proceed with other work.

If **three replicas** share the same database with a cluster-wide limit of **60 connections**, each replica cannot assume it gets 60 connections. The budget must be partitioned across replicas, accounting for background workers, admin tools, and other services sharing the same DB.

### 5.1. One HTTP Request Can Fan Out Into Many Downstream Requests

For instance, **GET /dashboard** calls:

- one database query;
- three calls to the search service for lists;
- one call to the notification service.

If 50 dashboard requests run concurrently, search may see **up to 150** in-flight calls if those three calls fan out in parallel without a per-dependency cap. Limiting the application to 50 HTTP requests is **not enough** to protect search.

Add a **per-dependency bulkhead**: for example, each replica allows only eight active search calls and a bounded queue of up to 20 waiting tasks, or an explicit allocation matching real capacity. When search slows down, requests that do not need search still have a chance to succeed.

### 5.2. The Effective Budget Is Not Always a Simple Minimum

In a pipeline where **every** request simultaneously holds a slot at every layer for its entire lifetime, effective concurrency is capped by the **tightest limit**. Real systems, however, have distinct phases: authentication, DB query, search call, body generation, and client delivery. Each phase holds resources for a different duration. Therefore:

- Set a **global cap** to protect total client and application resources.
- Set **per-dependency caps** based on each downstream's connections, quotas, and serving capacity.
- Set **per-operation caps** when certain requests are especially heavy or fan out widely.
- Measure permit wait times to see which layer is actually bottlenecked.

A request should not unnecessarily hold multiple permits while waiting on another resource; avoid inconsistent permit acquisition orders across threads that could cause deadlocks or waste capacity.

## 6. Java 11+ Example: Maximum Eight In-Flight GETs

Java **HttpClient** supports synchronous **send()** and asynchronous **sendAsync()**. Calling **sendAsync()** inside a loop 10,000 times can spawn massive pending work; being "async" only describes how each call completes and **does not automatically impose an application-appropriate concurrency limit**.

The example below keeps **at most eight requests executing concurrently** while processing a list of URLs. It uses **ExecutorCompletionService** to retrieve results in completion order without submitting all 10,000 tasks upfront. The endpoint is a placeholder and must be replaced with a real API before running.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CompletionService;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class BoundedHttpRequests {
    private static final int MAX_IN_FLIGHT = 8;

    public static void main(String[] args) throws Exception {
        List<URI> urls = new ArrayList<>();
        for (int id = 1; id <= 40; id++) {
            urls.add(URI.create("https://api.example.com/items/" + id));
        }

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        ExecutorService workers = Executors.newFixedThreadPool(MAX_IN_FLIGHT);
        CompletionService<Result> finished =
                new ExecutorCompletionService<>(workers);
        Iterator<URI> remaining = urls.iterator();
        int inFlight = 0;

        try {
            // Submit up to the first MAX_IN_FLIGHT tasks.
            while (remaining.hasNext() && inFlight < MAX_IN_FLIGHT) {
                URI uri = remaining.next();
                finished.submit(fetch(client, uri));
                inFlight++;
            }

            // Whenever one task finishes, submit at most one new task.
            while (inFlight > 0) {
                Future<Result> future = finished.take();
                try {
                    Result result = future.get();
                    System.out.println(result.uri + " -> HTTP " + result.status);
                } catch (ExecutionException ex) {
                    System.err.println("Request failed: " + ex.getCause());
                }
                inFlight--;

                if (remaining.hasNext()) {
                    URI uri = remaining.next();
                    finished.submit(fetch(client, uri));
                    inFlight++;
                }
            }
        } finally {
            // Cancel running tasks if main stops due to an exception or interrupt.
            workers.shutdownNow();
        }
    }

    private static Callable<Result> fetch(HttpClient client, URI uri) {
        return () -> {
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(10))
                    .header("Accept", "application/json")
                    .GET()
                    .build();

            // Read and discard body so the example does not retain payloads in RAM.
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());
            return new Result(uri, response.statusCode());
        };
    }

    private static final class Result {
        final URI uri;
        final int status;

        Result(URI uri, int status) {
            this.uri = uri;
            this.status = status;
        }
    }
}
~~~

Properties of this pattern:

1. **Submitted but incomplete tasks never exceed eight**. Only after a request finishes (success or failure) does the program submit the next URL.
2. **HttpClient is shared**, allowing the library to manage and reuse connections where appropriate. Creating a new HttpClient per URL typically adds connection overhead and complicates resource management.
3. **BodyHandlers.discarding()** consumes and discards the body. This fits an example that only needs status codes; if JSON is needed, choose an appropriate body handler and budget memory for **concurrent bodies**. For large responses or long streams, read incrementally and hold the permit until consumption/closing finishes.
4. **Results are processed in completion order**, not guaranteed to match the original URL order. If business logic needs original order, attach an ID/index and use a bounded buffer or sorting step.
5. **Network errors are reported**, though the sample omits retries, status classification, and durable storage. Statuses 429/503 are HTTP responses, so they do not automatically throw **ExecutionException**.
6. **connectTimeout** mainly bounds connection establishment; the request timeout here applies to a finite call. For long-lived SSE/streams, design separate timeout, cancellation, and permit-management policies.

The example pre-builds a list of 40 URIs for readability. For millions of input records, pull URIs from an **iterator or bounded source** instead of loading millions of URIs into a List upfront. Here the executor queue stays bounded only because the main thread submits at most eight tasks at a time; using **newFixedThreadPool** alone does not guarantee a bounded queue if other code submits unchecked.

### 6.1. Bounding Properly with sendAsync()

If choosing **sendAsync()**, use a semaphore or bounded scheduler:

~~~text
Only initiate a new request when a permit is available.
Register callbacks for both result and error paths.
Release the permit when the body completes/closes or the request is cancelled.
Completion callbacks must run on error paths too; never leak permits.
~~~

Crucial detail: **sendAsync(..., BodyHandlers.ofInputStream())** can complete its future as soon as headers arrive and the InputStream is ready, while the application **is still reading the body**. If your limit governs open requests/responses, **do not release the permit when the future yields the InputStream**. With **BodyHandlers.ofString()**, the future typically completes after the body is collected into a String; even then, account for memory held by completed responses awaiting downstream processing.

When using a semaphore, every cancellation, timeout, and exception branch must release the permit exactly **once**. Distinguish "holding a client slot until body completion" from "holding a downstream slot only during the downstream call"; those are two different intervals.

## 7. Backpressure, Queues, and Deadlines

Suppose a system receives 200 requests/second but finishes only 100 requests/second. Without throttling, the queue grows by about 100 requests per second. After 30 seconds, roughly 3,000 requests may be queued, most likely past the user's wait tolerance. **Growing the queue adds no processing capacity.**

### 7.1. Backpressure Flows from Saturation Point Back to Load Source

A healthy policy can apply these steps in order:

1. **Bound active tasks** via semaphores, pools, or bulkheads.
2. **Bound queued tasks**, enforcing max queue wait or deadlines.
3. If no slot is free and waiting is futile, **reject early** with an appropriate status or application error.
4. When a client sees 429/503 or wait signals, it **slows down, applies controlled retries, or reports failure** instead of opening unbounded requests.
5. For heavy, deferrable work, move to a durable **job queue** with its own bounds and status-lookup API.

Network-layer backpressure such as **TCP flow control**, **HTTP/2 stream/connection flow control**, or **QUIC flow control** paces byte transfer, but **does not automatically bound** business tasks in your application queues. A gateway can read headers very quickly and spawn work regardless of a slow-reading client.

### 7.2. Deadlines Must Include Queue Wait Time

If a client has only **2 seconds** for an operation, waits **1.8 seconds** for a permit, and still sends a request with a **2-second** timeout, total elapsed time can exceed expectations. Track the deadline from the **start of the operation**, subtract time already spent waiting, and pass only the remaining budget to connection, processing, body reading, and any retries.

~~~text
Total deadline: 2,000 ms
  ├── Permit wait:      300 ms
  ├── Connect/TLS:      100 ms
  ├── Upstream work:    900 ms
  ├── Body read:        200 ms
  └── Remaining margin: 500 ms
~~~

If insufficient time remains for a meaningful attempt, timing out/cancelling early saves resources compared to enqueueing hopeless work. When calling downstream, propagate reasonable time budgets and stop remaining work once the original caller no longer needs the result.

### 7.3. Fair Waiting and Avoiding Starvation

A FIFO queue is simple to implement, yet heavy requests can occupy resources for a long time and stall lightweight ones. Queues can be partitioned by priority class, user, or workload type, provided there are caps and anti-**starvation** mechanisms for lower-priority classes. Per-tenant limits are essential when one customer sends heavy traffic or a batch cron job runs alongside interactive UI calls.

## 8. Retries, Redirects, and Unexpected Load Amplifiers

### 8.1. Retries Add Load Right When the Server Is Weakest

Suppose the server slows down and 100 clients time out. If each client immediately retries three times, the origin may receive 300 extra requests right when it is least able to cope. Across multi-hop service chains, retries at **each layer** multiply downstream calls exponentially.

A retry policy should:

- Retry only **likely transient failures** and operations **safe to repeat** per contract. **GET** is typically eligible; **POST** must never be retried blindly if it could duplicate transactions. For writes, consider **idempotency keys** and actual state checks.
- Enforce **max attempts**, an **overall deadline**, and **exponential backoff** with **jitter** so clients do not hammer simultaneously.
- Respect **Retry-After** when present and compatible with deadlines/quotas; values can be delta-seconds or HTTP-date.
- Count **every retry** against the same concurrency/rate budget rather than spawning an uncapped retry lane.
- Stop when the user cancels or the result is no longer useful.

**429** and **503** signal clients to back off; they do not guarantee a retry will succeed. **502/504** require inspecting gateway/upstream behavior; retrying must account for HTTP method and potential side effects. If a server processed a request whose response was lost, a client cannot use timeout alone to assume the operation never ran.

### 8.2. Redirects Can Shift Load to Another Origin

When a server returns **3xx** and the client follows redirects, the new request may hit a **different host**. Per-host budgets, Authorization/cookie policies, and redirect caps must apply to the target origin; never treat redirected URLs as free. Long redirect chains add round trips and load across multiple tiers.

With Java HttpClient, redirect following depends on client configuration. Do not assume all redirects are followed automatically or that methods/bodies stay unchanged across all 3xx codes. Inspect 301, 302, 303, 307, 308 and the final endpoint to explain observed behavior.

## 9. Choosing and Tuning Thresholds from Metrics

### 9.1. Setting Up Controlled Experiments

A practical workflow for **GET /api/search**:

1. Define targets: throughput, **p50/p95/p99 latency**, error rate, resource limits, and acceptable wait times.
2. Map topology: replica count, request fan-out, downstream pools/quotas, and whether responses are cached.
3. Start with modest limits, e.g., 4 in-flight requests/client and explicit server/dependency budgets.
4. Ramp concurrency gradually in a controlled load test while keeping request patterns and test duration consistent.
5. At each step, record **successful** throughput, percentile latency, **queue wait**, 429/503/timeouts, CPU, memory, connection pools, and dependency latency.
6. Stop increasing once throughput gains flatten, latency/queues climb sharply, error rates exceed thresholds, or resource headroom narrows. Pick a setting with headroom for real-world variance.

Numbers like **4**, **8**, and **16** are only starting points for testing; they do not replace measuring under production-like traffic and data.

### 9.2. Diagnostic Table to Locate the Bottleneck Layer

| Signal | Likely Cause | Next Analysis Step |
|---|---|---|
| Client in-flight constantly hits cap while server is idle | Client cap may be throttling throughput | Measure more, then try stepping up one notch. |
| Throughput stalls while p95/p99 rises as concurrency increases | Some layer is saturated | Inspect CPU, DB pool, queues, and dependency latency. |
| Long DB pool waits while app CPU is idle | Database or DB pool is the bottleneck | Limit DB queries, optimize SQL/pool; do not just add HTTP workers. |
| App queue grows and many requests expire | Admission/queue outstrips capacity | Shrink queue, reject early, or shed upstream load. |
| Many 429s and Retry-After headers | Hitting rate/quota policy | Slow request pace, add client rate limiting, respect wait hints. |
| Many 503/504s when backend slows | Origin or upstream overloaded/timing out | Inspect dependencies, timeouts, retries, and fan-out. |
| Heap grows with in-flight request count | Buffering whole responses, oversized buffers/queues | Stream bodies, bound queues, close streams, scope permits to full lifecycle. |
| High p99 despite steady p50 | Tail latency from contention, queueing, or heavy outliers | Segment request classes, trace spans, measure wait per layer. |

Do not watch **total RPS** alone: a failing system can return fast error responses at high RPS while delivering little useful throughput. Measure **successful RPS** alongside timeout and retry rates.

### 9.3. Fixed Limits vs. Adaptive Adjustment

**Fixed limits** (e.g., 8 requests/client, 20 DB queries/replica) are easy to reason about and make a solid starting point. When load and latency shift continuously, **adaptive concurrency control** can be used: slowly increasing when latency and errors are healthy, and decreasing quickly on overload signals. This requires reliable telemetry, safe min/max bounds, and damping against oscillation.

Never automatically raise concurrency just because latency rose: if latency rose from saturation, adding slots worsens congestion. Likewise, do not cut concurrency under high traffic when resources still have headroom: separate artificial caps from genuine capacity limits.

## 10. Case Study: Learning Aggregation Page

An application exposes three endpoints:

- **GET /api/lessons/{id}** returns small JSON, fast on the server, and cacheable.
- **GET /api/search?q=...** calls a search service limited to 12 concurrent queries per replica.
- **GET /api/report/export** builds a large CSV and streams the body over several seconds.

Suppose a client expects to issue **60 requests** simultaneously to render a dashboard. If the client's global cap is **8**, it can reserve a smaller budget for search—say **4** active search requests—so lesson requests are not completely starved. For report exports, set an even smaller separate budget for long-lived streams and release database permits as soon as the query completes.

On the server, the search service supports only **12 concurrent queries per replica**. The application may accept more than 12 HTTP requests if some hit cache without querying search, yet **actual calls to search** must respect that cap. If multiple replicas hit a search service with a shared cluster-wide quota, partition or coordinate the quota centrally; **12 per replica** could exceed the global quota.

On receiving 429, the client should not spin up a separate retry loop outside its 8/4 budget. Instead, record the response, check **Retry-After** and deadline, and throttle pacing. If a report export is cancelled, the client must close the response body; the application must stop generating unneeded output and free its held slots.

The core lesson is that **each limit protects an identified resource**: total HTTP in-flight, search calls, active exports, and queue depth. Concrete numbers must be validated with load measurements.

## 11. Self-Check Questions

**Question 1.** A client keeps exactly eight requests in flight, each finishing in 10 ms. Does this guarantee the client stays under a 100 requests/minute quota?

**Answer:** No. A concurrency cap does not bound how many requests start per minute. Add a **rate limiter** if the server enforces time-window quotas.

**Question 2.** HTTP/2 multiplexes 100 streams over one connection. Can the backend safely execute 100 concurrent database queries?

**Answer:** No. Protocol stream limits do not equal DB capacity. Separate budgets are needed based on actual resources and performance goals.

**Question 3.** In steady state, average throughput is 50 requests/second and average in-flight time is 0.4 seconds. By Little's Law, roughly how many requests are in flight on average?

**Answer:** \(50 \times 0.4 = 20\) requests. Do not treat 20 as an optimal limit without measuring latency distributions and bottlenecks.

**Question 4.** An HTTP handler starts streaming SSE that will stay open for an hour. If a permit protects open HTTP streams, should it be released as soon as headers are sent?

**Answer:** No. If the permit protects open streams, hold it until the stream completes, errors, or is cancelled. A permit scoped only to a finished DB query can be released earlier.

**Question 5.** An endpoint fires three parallel calls to the search service. There are 40 in-flight HTTP requests. Up to how many search calls could be active if no dependency limit exists?

**Answer:** Up to **120** in-flight search calls if every request fans out three calls simultaneously. Dependency-level concurrency control is needed for search.

**Question 6.** The server returns **503 Service Unavailable** with **Retry-After: 5**. Should the client immediately retry five times?

**Answer:** No. Respect the suggested wait when appropriate, enforce bounded retries, overall deadline, and jitter, and count retries inside the shared concurrency/rate budget. Retry only when operation semantics permit.

**Question 7.** A program uses newFixedThreadPool(8) and submits one million Callables in a loop. Is memory bounded to eight tasks?

**Answer:** No. Eight is only the concurrent worker count; the executor queue can hold massive numbers of waiting tasks. Bound **submitted-but-incomplete tasks** or use a bounded queue with rejection/backpressure.

**Question 8.** Raising client concurrency from 8 to 32 leaves successful RPS unchanged while p99 and DB connection wait times spike. Should you increase concurrency further to 64?

**Answer:** There is no basis to do so. Signals indicate the DB, pool, or downstream logic is saturated. Inspect queries/pools and reduce or throttle DB load and re-measure rather than adding more in-flight requests.

## 12. Implementation Checklist and References

Before deploying a high-concurrency HTTP application to production, verify:

- **In-flight** is clearly defined, and permits are released accurately on completion, error, and cancellation.
- **Global caps**, heavy-group limits, and per-dependency/quota budgets exist where needed.
- Queues are bounded; permit wait times and deadlines are measured.
- Retries, redirects, and fan-out do not exceed budgets or violate quotas.
- Statuses **429/503**, **Retry-After**, timeouts, and request cancellations are handled properly.
- Successful throughput, p95/p99, error rates, queue waits, pool saturation, and memory are measured under representative load.
- Separate protections cover large response bodies or long-lived streams; HTTP/2/HTTP/3 multiplexing does not replace admission control.

**Further reading:**

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): status codes, retries, Retry-After, redirects, and method semantics.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): **429 Too Many Requests**.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): HTTP/1.1 connections and framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): multiplexing, streams, and **SETTINGS_MAX_CONCURRENT_STREAMS**.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP over QUIC and stream management.
- [Java 11 HttpClient API](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): send, sendAsync, connection settings, and timeouts.
- [Java 11 ExecutorCompletionService API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/ExecutorCompletionService.html): retrieving task results in completion order.

**Takeaway:** An effective concurrency cap is an **end-to-end synchronized budget from client to server and each dependent service**, backed by bounded queues, deadlines, sensible retries, and observability. Raising concurrency only helps when spare capacity exists; once latency and queues climb without throughput gains, fix the bottleneck and throttle load rather than sending more requests.
