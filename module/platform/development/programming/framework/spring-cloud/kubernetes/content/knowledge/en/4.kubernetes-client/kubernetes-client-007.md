# Handling Client Timeouts, Retries, and Connection Limits

A Java client calling the Kubernetes API or an internal service does not simply have success and failure states. A request can wait on DNS, TCP/TLS setup, a connection pool, API server processing, or the response body. Without bounds, a brief hiccup can hold threads, tie up connections, generate extra retries, and cascade into a system-wide outage.

This lesson belongs to the **Kubernetes client** chapter of the **Spring Cloud Kubernetes** (`SPRING_CLOUD_KUBERNETES`) module. The module integrates Spring with Kubernetes through `DiscoveryClient`, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher; therefore, designing timeouts, retries, and connection limits must cover both the Kubernetes API client and HTTP clients calling services inside the cluster.

The goal of this lesson is to build an explainable, measurable policy:

- distinguish the different types of timeouts in a request;
- choose which errors may be retried and which must fail fast;
- configure backoff, jitter, retry counts, and time budgets;
- limit connection pools, concurrency, and watches;
- avoid retry storms, connection leaks, and blocking the event loop;
- coordinate clients, LoadBalancer, readiness, and the Kubernetes API within one system.

## 1. Treating a Request as a Time Budget

A call from `catalog-service` to the Kubernetes API or `inventory-service` typically passes through multiple stages:

```mermaid
flowchart LR
    A[Application request] --> P[Connection pool]
    P --> DNS[DNS lookup]
    DNS --> TCP[TCP connect]
    TCP --> TLS[TLS handshake]
    TLS --> H[HTTP request]
    H --> S[Server processing]
    S --> B[Response body]
    B --> A
```

Total elapsed time is not just server processing time. It can be modeled simply:

```text
Total time
  = pool wait
  + DNS
  + TCP
  + TLS
  + request write
  + server processing
  + response read
  + in-app processing
```

If the overall timeout is 2 seconds but pool acquisition already consumed 1.8 seconds, the server has very little time left. If each retry receives another 2 seconds while the outer request only allows 3 seconds, two retries can cause the system to respond long after the caller gave up.

Therefore, treat the request deadline as a shared budget. Inner timeouts must fit inside that deadline, and retries must account for elapsed time already spent.

## 2. Timeout Types to Distinguish

| Timeout Type | Question | Consequence When Exceeded |
|---|---|---|
| Pool acquisition | Can an idle connection be acquired in time? | Reveals high concurrency or an undersized pool |
| DNS | Can the hostname be resolved? | Target address unknown |
| Connect | Can a TCP connection be opened? | Network, port, or backend problem |
| TLS handshake | Does the security handshake complete? | CA, certificate, or network issue |
| Write | Does sending the request finish? | Client/server congestion or broken connection |
| Response/header | Does the server start responding? | Slow server, long queue, or failing endpoint |
| Read/body | Does reading the response finish? | Large body, slow stream, or dropped connection |
| Request/deadline | Does the whole operation finish within budget? | Stops the retry chain and returns an error on time |

Not every client exposes every timeout under the same name. Fabric8, Kubernetes Java Client, WebClient, RestClient, and underlying transport libraries have version-dependent configuration APIs. The key principle is knowing which timeout is configured and which metric proves it takes effect.

## 3. Timeouts Must Fit the Client's Role

### Clients Calling the Kubernetes API

The Kubernetes API generally serves control operations: reading ConfigMaps, reading Services, listing resources, or opening watches. A startup config read may tolerate a different duration than a request sitting on a user-facing HTTP path.

```text
Application startup
  -> read ConfigMap
  -> bind beans
  -> ready for traffic
```

If a ConfigMap is mandatory, a short timeout and fail-fast behavior prevent a Pod from becoming "alive" while misconfigured. If the ConfigMap is optional, provide an explicit fallback and non-sensitive logging.

### Clients Calling Business Services

A call from `catalog-service` to `inventory-service` sits inside the user request's deadline. The timeout must be shorter than what the user or upstream accepts. Retries must never turn a 500 ms timeout into a 10-second request.

### Watch Clients

A watch is a long-lived connection and does not use the same short response timeout as CRUD requests. Even so, watches still need transport-level timeouts, dead-connection detection, reconnects, and resync mechanisms. "No events for a while" is not necessarily an error; distinguish healthy idle streams from dropped connections.

## 4. Choosing Timeout Values Using Data

Do not start with a habitual number and apply it to every client. Measure normal latency and latency when downstream is overloaded.

A way to reason about it:

```text
client timeout
  > normal p99 latency + expected network overhead
  < caller deadline
```

For example, if `inventory-service` normally responds in 80 ms, p99 is 220 ms, the caller allows 800 ms, and one retry is permitted, you cannot grant 800 ms per attempt. Allocate attempt timeouts, backoff, and response processing inside that 800 ms window.

| Component | Question to Measure |
|---|---|
| p50/p95/p99 | How fast does downstream normally respond? |
| Cold start | How much DNS/TLS overhead hits the first connection? |
| Pool wait | How many requests wait for a connection? |
| API server | Does Kubernetes API latency differ for list vs. watch? |
| Response size | How long does reading large bodies take? |
| Retry | How much does one transient error extend total request time? |

Document timeouts in operational docs alongside rationale and SLOs. Whenever you change connection pools or retries, revisit the timeout budget.

## 5. When Is Retrying Appropriate?

Retries are only appropriate when the error is likely transient and the operation can be repeated safely. Commonly retryable failures:

- brief TCP connection drops;
- timeouts occurring before knowing whether the server processed the request;
- HTTP 429 when the server supplies an appropriate wait or Retry-After header;
- certain transient 5xx errors;
- watches closed due to reconnect or session expiration.

Errors that should generally not be retried infinitely:

- `401 Unauthorized` or expired credentials;
- `403 Forbidden` due to missing RBAC permissions;
- `404 Not Found` when a resource name is wrong or a mandatory resource is missing;
- validation errors from invalid manifests/requests;
- ConfigMap/Secret parsing failures caused by malformed data;
- HTTP 4xx indicating a business request that cannot succeed by resending.

Retrying does not fix permanent root causes. Resending a `Forbidden` request ten times only adds load and slows down diagnosis.

## 6. Idempotency and Resending Risks

Reading a ConfigMap, reading a Service, or listing Pods is generally safer to retry. For resource-mutating operations, exercise more caution:

```text
GET ConfigMap       -> usually retryable
LIST Services       -> usually retryable
WATCH ConfigMap     -> reconnect per policy
CREATE resource     -> may have succeeded while response was lost
DELETE resource     -> requires checking current state
PATCH/UPDATE        -> requires resourceVersion and concurrency checks
```

If a `CREATE` request times out after the server already created the resource, blind retries may hit `AlreadyExists` or apply side effects twice. For mutations, use idempotency keys if supported by the API/domain, re-read state, or design reconciliation instead of unconditionally repeating the same command.

In Spring apps calling business services, retrying POSTs is only safe when the endpoint has an idempotency contract. Even retrying GETs requires checking whether the request has hidden side effects.

## 7. Backoff and Jitter

Immediate back-to-back retries cause multiple Pods to resend at the exact same moment. This is a retry storm. Backoff spaces out consecutive attempts:

```text
delay(n) = min(cap, base * 2^n) + jitter
```

Illustrative example:

```text
attempt 1 -> wait ~100 ms + jitter
attempt 2 -> wait ~200 ms + jitter
attempt 3 -> wait ~400 ms + jitter
```

Concrete numbers must fit within the deadline and match traffic patterns. Jitter prevents Pods from retrying in lockstep on the exact same millisecond.

```java
RetryBackoffSpec policy = Retry
        .backoff(2, Duration.ofMillis(100))
        .maxBackoff(Duration.ofMillis(500))
        .jitter(0.5)
        .filter(this::isTransientFailure);
```

This is a reactive example; actual APIs and error-classification predicates must match the project. With blocking clients, use the corresponding retry mechanism while keeping the same principles: finite attempts, backoff, jitter, and error filtering.

## 8. Retries Must Respect the Deadline

A retry policy that ignores the outer deadline easily produces erratic behavior. Model it as:

```text
caller deadline
  = attempt 1 timeout
  + backoff 1
  + attempt 2 timeout
  + processing/fallback time
```

If nearly all of the deadline has been consumed, do not start another attempt. In multi-tier call chains, an outer tier's timeout must exceed the inner tier's total timeout plus overhead; if every tier retries, the product of attempts multiplies rapidly.

For example, three tiers each retrying up to three times can produce up to 27 calls in the worst case. Prefer placing retries at one tier with sufficient context, or trimming retries at lower tiers.

## 9. Connection Pools and Concurrency Limits

Connection pools reuse connections but are not infinite. Three bounds should be separated:

| Limit | Meaning |
|---|---|
| Max connections per host | Concurrent connections allowed to a single target API/server |
| Max total connections | Total client connections across all hosts |
| Pending acquisition | Number of requests permitted to wait for a free connection |

If the pool is too small, requests wait on the pool even when the server has spare capacity. If the pool is too large, clients can overload servers, nodes, or the network. An unbounded pending queue creates hidden memory pressure and latency.

```text
request burst
  -> pool full
  -> requests wait in acquisition queue
  -> pool timeout or deadline expires
```

Connection limits must be calculated alongside replica counts:

```text
total potential connections
  ≈ application Pod count * max connections per Pod * downstream count
```

That estimate does not even include watchers, health checks, metrics connections, or other clients. Scaling a Deployment from 2 to 20 replicas increases total connections tenfold even though per-Pod settings stay unchanged.

## 10. Pool Timeout Differs from Connect Timeout

A "timeout" error can happen before the client even attempts to connect:

```text
pool acquisition timeout
  != DNS timeout
  != TCP connect timeout
  != server response timeout
```

If metrics only report "request timeout," you might raise the wrong timeout. Break down timing into phases:

- `connection.pending` or pool wait duration;
- DNS lookup duration;
- connect duration;
- TLS duration;
- time to first byte;
- response body duration;
- total request duration.

Metric names depend on the transport. If the client does not expose per-phase metrics, use distributed tracing or controlled timing logs at the adapter boundary.

## 11. Keep-Alive and Idle Connections

Keep-alive connections reduce handshake overhead, though load balancers, proxies, or the API server may close them while idle. Clients need to handle stale connections via pool eviction, idle timeouts, or safe connection retries.

A connection kept idle too long can cause the first attempt to hit a reset while subsequent attempts succeed. That differs from a slow server. Observe the sequence:

```text
idle connection closed
  -> client detects failure during write/read
  -> evicts broken connection
  -> opens fresh connection
  -> retries if operation is safe and deadline remains
```

Do not disable keep-alive globally as a blanket cure. Disabling it increases CPU usage, TLS handshakes, and API server pressure. Choose idle policies based on network infrastructure and traffic patterns.

## 12. Kubernetes API Client: CRUD and Watch Are Not the Same

A client calling `get` on a ConfigMap is a short request. Watching a ConfigMap is a long-lived connection with a different lifecycle:

| Type | Timeout | Retry/Reconnect | Connection Limit |
|---|---|---|---|
| `get`/`list` | Short request/deadline | Retry transient errors | Shared or dedicated request pool |
| `create`/`patch` | Per mutation and idempotency | Cautious since server may have applied it | Bounded to avoid mutation bursts |
| `watch` | Transport/idle and disconnect detection | Reconnect + resync | Limit watches per resource/namespace |

Never open a new watch for every HTTP request. An application tracking three ConfigMaps should maintain a fixed number of watches by design, not scale watch counts with incoming endpoint calls.

When a watch loses connection, the client must re-fetch current state before or while resuming events. If a cache stays stale for too long, the application may run on outdated configuration silently.

## 13. Retries and Configuration Watcher

Configuration Watcher may monitor ConfigMaps/Secrets and trigger refreshes or rollouts. Watcher timeouts and retries must be separated from user request timeouts:

```text
Watcher
  -> long-lived watch connection
  -> reconnect on connection close
  -> resync current state
  -> emit change notification

Business request
  -> short timeout per SLO
  -> finite retries per idempotency
```

Do not apply an HTTP request retry policy directly to a watch. A watch may retry reconnects many times over an extended period, provided it uses backoff, appropriate log levels, and staleness reporting. Business requests must still respond within their deadlines.

When a watcher detects a change, refreshing beans can also trigger a connection burst if multiple beans initialize new clients simultaneously. Reuse clients and bound concurrency during refresh.

## 14. MVC, WebFlux, and Blocking Clients

### Servlet/MVC

Blocking clients fit servlet threads naturally, yet each request waiting on I/O holds a thread. If retries and pool queues grow, the thread pool can exhaust:

```text
thread pool full
  -> requests wait for threads
  -> threads wait for connections
  -> connections wait on server
  -> cascading timeouts
```

Place limits on thread pools, connection pools, and pending queues together. Do not simply raise thread counts to mask downstream latency.

### WebFlux/Reactive

Reactive clients use the event loop efficiently for I/O, but blocking operations must be isolated. Never call `.block()` on the request path. If using a blocking Java client to read the Kubernetes API, offload it onto an appropriate scheduler and bound concurrency:

```java
Mono<ConfigMap> readSettings() {
    return Mono.fromCallable(() -> kubernetesClient
                    .configMaps()
                    .inNamespace("shop")
                    .withName("catalog-settings")
                    .get())
            .subscribeOn(Schedulers.boundedElastic())
            .timeout(Duration.ofSeconds(2));
}
```

A bounded scheduler is not an infinite pool. If many requests wait on a blocking client concurrently, a semaphore or bulkhead is still needed to protect resources.

## 15. Spring Cloud LoadBalancer and Retries

When using Spring Cloud LoadBalancer, multiple layers may decide to retry:

```text
controller
  -> HTTP client
  -> LoadBalancer selects instance
  -> client/load-balancer retry
  -> inventory-service
```

If every layer retries independently, one request can hit far more instances than expected. Determine:

- whether retries happen before or after instance selection;
- whether retries hit the same instance or pick another instance;
- which failures count as transport errors, HTTP errors, and business errors;
- whether deadlines propagate across layers or reset;
- whether metrics count attempts or logical requests.

An instance with readiness false may be removed from backends, yet discovery or load-balancer caches can update with a lag. Retries do not replace readiness checks and must never mask wrong selectors or ports.

## 16. Circuit Breakers, Bulkheads, and Rate Limits

Timeouts and retries are foundational, yet insufficient when a downstream stays broken for extended periods.

- **Circuit breaker** stops sending requests to a persistently failing target for a period of time.
- **Bulkhead** caps concurrent or queued requests to a dependency so one failure does not consume all resources.
- **Rate limit** bounds request rate per caller or dependency.
- **Load shedding** rejects requests early when the system lacks capacity.

```mermaid
flowchart LR
    R[Request] --> D[Deadline]
    D --> BH[Bulkhead / concurrency limit]
    BH --> CB[Circuit breaker]
    CB --> RP[Retry with backoff]
    RP --> C[Connection pool]
    C --> S[Downstream]
```

Whether to place a circuit breaker before or after LoadBalancer depends on the goal. A per-logical-service breaker cuts off the entire target when the whole service fails; a per-instance breaker isolates one bad instance at the cost of extra state. Choose based on topology and metrics.

## 17. Common Configuration Mistakes

### Raising Timeouts to Lower Error Counts

Huge timeouts briefly reduce timeout rates on dashboards while increasing in-flight requests, held threads/connections, and recovery time. Find the slow stage and set timeouts from SLOs.

### Retrying Every Exception

Retrying `Forbidden`, validation errors, or parse errors only multiplies load. Filter by exception type and HTTP status.

### Pool Larger Than Server Capacity

With 100 connections per Pod, 20 Pods can open 2,000 connections to the Kubernetes API or database. The API server or proxy can overload before the client sees errors.

### Missing Pool Acquisition Timeout

Requests sit in an unbounded queue, driving up latency without clear errors. Always cap queued pool requests and wait times.

### Watch Reconnects Without Jitter

When many Pods lose watches simultaneously, all reconnect together. Backoff with jitter prevents reconnect bursts.

### Retrying Non-Idempotent Mutations

A timeout does not tell you whether the server processed the request. Resending CREATE/PATCH can cause duplicate side effects or resourceVersion conflicts.

### Configuring a Client Without Checking the Actual Transport

An application may configure one builder while Spring Cloud Kubernetes or an HTTP client constructs a different transport. Identify the active bean/transport and verify with metrics or timing logs.

## 18. Illustrative Policy Design

Suppose `catalog-service` reads a ConfigMap at startup, watches for changes, and calls `inventory-service` on the request path. An illustrative policy:

| Path | Timeout | Retry | Pool/Concurrency |
|---|---|---|---|
| Startup ConfigMap read | 2–5 s per startup SLO | A few attempts on transport errors, fail fast on RBAC | Small pool, never per request |
| Watch ConfigMap | Long-lived connection + disconnect detection | Backoff/jitter + resync | One controlled watch for the target resource |
| Call inventory | Within request deadline | 1–2 attempts on transient errors if idempotent | Bulkhead and pool sized to downstream capacity |
| Discovery list | Short timeout per cache policy | Limited retries | Cached, non-synchronized refreshes |
| Health check | Very short timeout | Usually no long retries | Never share the business request pool |

These are not universal defaults. Exact numbers must be derived from measured latency, replica counts, API server capacity, SLOs, and traffic patterns.

## 19. Observability to Verify Policy Behavior

Metrics should distinguish at least:

- logical requests vs. attempt counts;
- timeouts across pool, connect, response, and deadline phases;
- requests waiting for a connection;
- active/idle connections per host;
- retries by cause and status;
- circuit breaker open/half-open/closed states;
- active watches, reconnects, stale duration, and resyncs;
- Kubernetes API request counts by resource and verb;
- p50/p95/p99 latency and errors per Pod/instance.

Logs should include request ID, non-sensitive resource/namespace, attempt number, and elapsed time. Never log tokens, Secret values, or full Authorization headers.

Distributed traces answer the key question: was time spent in the pool, DNS, connect, server, or retries? If a trace only has one coarse span, adjusting timeouts becomes guesswork.

## 20. Testing Procedure

A realistic test suite should simulate:

1. Fast API server or downstream responses.
2. Slow or failing DNS resolution.
3. TCP connect timeouts and connection resets.
4. Server returning 429, 500, 403, and 404.
5. Responses slower than the deadline.
6. Full connection pool with queued acquisitions.
7. Watch closure, reconnect, and resync.
8. Multiple Pods retrying concurrently after an outage.
9. Scaling replicas to verify total connection growth.
10. WebFlux executing a blocking operation to confirm event-loop protection.

Measure latency, attempt counts, connection counts, server load, and final outcomes. A test that only asserts "an error was returned" does not validate anti-retry-storm behavior.

## 21. Implementation Checklist

- [ ] Every call path has an explicit deadline.
- [ ] Pool, connect, response, and total timeouts are separated.
- [ ] Retries apply only to transient errors and safe operations.
- [ ] Max attempts, backoff, jitter, and deadline budgets are enforced.
- [ ] Mutations have proper idempotency or reconciliation.
- [ ] Connection pools have max sizes and acquisition timeouts.
- [ ] Total connections are calculated across replica counts and downstreams.
- [ ] Watches implement reconnect, resync, clean close, and count limits.
- [ ] WebFlux never runs blocking clients on the event loop.
- [ ] LoadBalancer does not add unintended extra retry layers.
- [ ] Metrics cover pool wait, attempts, timeouts, and stale watches.
- [ ] Health checks avoid long retries and do not consume business pools.
- [ ] Secrets, tokens, and sensitive headers are never logged.

## 22. Conclusion

Timeouts bound waiting time, retries recover from selected transient errors, and connection limits protect both client and server from overload. These three mechanisms must be designed together: retries must never exceed the deadline, pools must never exceed downstream capacity, and watches must never use short-request policies.

In Spring Cloud Kubernetes, cleanly separate ConfigMap/Secret reads, discovery, watches, and business service calls. Pick timeouts by role, classify errors by recoverability, apply jittered backoff, enforce idempotency, and observe every request phase. When scaling Pods, recalculate total connections and retry load; when using WebFlux, isolate every blocking operation.

A reliable client is not one that keeps retrying until it succeeds. It is one that knows when to wait, when to retry, when to stop early, and how to fail cleanly so the rest of the system can recover.
