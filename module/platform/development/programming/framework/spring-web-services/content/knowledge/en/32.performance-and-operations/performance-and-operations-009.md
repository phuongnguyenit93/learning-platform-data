# Load Limiting, Resource Pressure, and Protecting Downstream Dependencies

## 1. Why Does a SOAP Service Need Load Limiting?

A SOAP service in the **SPRING_WEB_SERVICES** module may receive large XML documents, decode MIME attachments, verify WS-Security, map JAXB objects, query databases, and call multiple downstream systems. Every request consumes CPU, heap, threads, connections, and processing time. When arrival rate exceeds processing capacity, requests pile up in queues, threads stay pinned, heap grows, connection pools drain, and latency spills over into unrelated operations.

A SOAP endpoint can still strictly satisfy its WSDL/XSD yet become unstable under rising load. Production design must control:

- **Admission:** which requests are allowed into the system and which are rejected early.
- **Concurrency:** how many requests execute simultaneously.
- **Queueing:** how many requests may wait and for how long.
- **Resource budgets:** limits on bodies, headers, attachments, XML depth, CPU, heap, threads, and connections.
- **Dependency protection:** timeouts, bulkheads, circuit breakers, retries, and rate limits for downstream services.
- **Overload behavior:** returning comprehensible errors, keeping the system alive, and recovering cleanly.

The goal is not maximizing accepted requests. The goal is preserving **useful throughput and latency within SLO**, while preventing one dependency or one request class from taking down the entire SOAP service.

### Learning Objectives

After this lesson in the **Performance and Operations** chapter, you will be able to:

1. Estimate concurrency and queue capacity from latency, throughput, and resource budgets.
2. Place request limits across reverse proxies, servlet containers, SOAP parsers, application code, and dependency clients.
3. Design bounded executors, semaphores, connection pools, and finite timeouts.
4. Distinguish backpressure, admission control, rate limiting, bulkheads, and circuit breakers.
5. Protect databases, HTTP/SOAP downstreams, brokers, and identity services from request storms.
6. Design bounded retries with exponential backoff, jitter, and idempotency.
7. Define safe overload responses/Faults and graceful degradation.
8. Measure queue depth, active requests, saturation, rejections, timeouts, and dependency health.
9. Build load/stress/soak tests and overload incident runbooks.

## 2. Request Flow and Bottleneck Points

An HTTP SOAP request traverses multiple layers. Load limits must sit where they can stop requests before downstream resources are consumed.

~~~mermaid
flowchart TD
    A["Client / partner"] --> B["Load balancer / reverse proxy"]
    B --> C["HTTP connection and request limits"]
    C --> D["Servlet container threads"]
    D --> E["MessageDispatcherServlet"]
    E --> F["SOAP parsing / MIME / XML security"]
    F --> G["Endpoint mapping and interceptors"]
    G --> H["JAXB / endpoint"]
    H --> I["Application service"]
    I --> J["Bounded dependency bulkheads"]
    J --> K["Database / HTTP APIs / broker / identity"]
    K --> L["SOAP response or Fault"]
~~~

| Layer | Resource Prone to Exhaustion | Control Measures |
| --- | --- | --- |
| Load balancer/reverse proxy | Sockets, connections, ingress bandwidth | Connection limits, request rate, body limits, upstream timeouts |
| Servlet container | Request threads, accept queue, connections | Max threads, accept count, connection timeouts |
| SOAP parser/message factory | Heap, CPU, XML parser objects | Body/attachment limits, parser hardening, parser limits |
| WS-Security | CPU, crypto providers, trust/key lookups | Concurrency caps, algorithm policy, reasonable timeouts/caches |
| JAXB/endpoint | Heap, CPU, object graph size | Payload/schema constraints, request limits, bounded concurrency |
| Application service | DB connections, locks, CPU | Admission control, transaction timeouts, bounded pools |
| Downstream client | Socket/connection pools, waiting threads | Connect/read timeouts, bulkheads, circuit breakers |
| Async work/broker | Queue storage, consumers | Bounded queues, retention, consumer concurrency, and DLQs |

**Principle:** do not accept additional work if you lack the budget to process or cleanly reject it. Unbounded queues merely convert overload into latency collapse and memory exhaustion.

## 3. Understanding Throughput, Latency, and Concurrency

### 3.1. Little's Law

In a stable system, Little's Law states:

\[
L = \lambda W
\]

Where L is the average number of requests inside the system, λ is average throughput (requests/second), and W is average time a request spends inside the system (seconds).

Example: a service averages 80 requests/second with an average latency of 0.25 seconds:

\[
L = 80 \times 0.25 = 20
\]

On average, roughly 20 requests are inside the system. This is an average—not the peak concurrency or queue capacity to configure.

If latency rises to 2 seconds while arrival rate stays at 80 requests/second, requests inside the system can grow to:

\[
L = 80 \times 2 = 160
\]

This is how queues and in-flight work balloon when a dependency slows down.

### 3.2. Concurrency Budget Is Not an Arbitrary Number

Concurrency is bounded by HTTP worker threads, CPU cores and crypto/XML parsing time, heap for request/response object graphs, database connection pools, downstream HTTP connection pools, broker consumer capacity, and lock contention/transaction durations.

Suppose the application service uses at most 24 database connections and each request typically holds a connection for 100 ms. Letting hundreds of requests concurrently enter the DB access path leaves most waiting on the pool. Bounding concurrency near the downstream budget keeps queueing in a single observable, bounded place.

### 3.3. Use Latency Percentiles and SLOs

Never size limits on average latency alone. Track p50, p95, p99, timeout/rejection rates, and successful throughput—not just accepted requests. If downstream p99 already nears the overall request timeout, retries or downstream steps will break the SLO. Allocate timeout budgets explicitly per dependency.

## 4. Admission Control and Ingress Request Limits

### 4.1. Limit Early at the Edge

A reverse proxy/API gateway is the right place to block oversized or rate-exceeding requests before they enter the JVM:

- Max request body bytes;
- Max concurrent connections/upstream requests;
- Requests per second by IP, partner, or verified API key;
- Header size/count limits;
- Idle/read timeouts;
- Upload/attachment sizes;
- Connection rates and burst limits.

Exact directives depend on the proxy (Nginx, Envoy, ingress controller, or API gateway). Do not assume Spring-WS caps bodies before the container reads or buffers part of the request.

Rate limiting by IP alone breaks when multiple partners sit behind shared NAT. For B2B services, quotas keyed by partner identity/API credentials make more sense, provided identity is authenticated before trusting the quota key.

### 4.2. Limiting SOAP Message Size

A SOAP Envelope is XML and can grow large via payload, Headers, or MIME attachments. Define:

- Max HTTP request body;
- Max SOAP envelope bytes;
- Max attachment bytes and total MIME message bytes;
- Max number of MIME parts;
- Max XML element depth and attribute count if supported by the parser;
- Max item count in collections per XSD/business contract;
- Max response size.

If you only check XML payload size after parsing, the JVM may already have burned memory receiving and parsing an oversized message. Enforce byte limits at the gateway/container first, then add SOAP-specific checks.

### 4.3. XML Parsers and Entity Expansion

SOAP parsers handle untrusted XML. Alongside XXE protection, enforce parser limits and disable external entities/DTDs per security policy. Billion Laughs/entity expansion can explode CPU and heap if parsers are unprotected.

Never enable DTDs or external entities casually to work around contract errors. For schema validation, use managed XSDs and safe resolvers, preventing requests from fetching schema URLs from the Internet or filesystem.

### 4.4. Reject Early and Respond Appropriately

Requests rejected at the gateway may receive HTTP 413/429/503. Once inside SOAP processing, the application can return a contracted SOAP Fault. Do not try to wrap every overload in a SOAP Fault when the gateway/container already rejected the request before SOAP parsing built a message.

Overload responses should include a stable error category, correlation ID, and a retry hint when safe, while never leaking internal hosts, threads, queues, pools, or stack traces. With HTTP 429, `Retry-After` helps clients back off; clients must still honor retry budgets and idempotency.

## 5. Bounded Concurrency and Queues

### 5.1. Why Must Queues Be Bounded?

When arrival rate exceeds processing rate, queue length grows. Unbounded queues let memory or request age climb indefinitely until requests time out en masse or the JVM hits OOM.

A bounded queue creates a clear decision point: if space remains, requests wait within limits; if full, requests fail fast or callers receive an overload status; queue age is monitored to drop expired work.

Never configure huge queues to hide a slow dependency. Large queues merely delay failure and cause clients to receive responses long after giving up.

### 5.2. Bounded Executors for Background Work

For asynchronous work such as attachment processing, enrichment, or event publishing, use an executor with a finite queue:

~~~java
@Bean
ThreadPoolTaskExecutor invoiceExecutor() {
    ThreadPoolTaskExecutor executor =
        new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(8);
    executor.setMaxPoolSize(16);
    executor.setQueueCapacity(100);
    executor.setThreadNamePrefix("invoice-work-");
    executor.setRejectedExecutionHandler(
        new ThreadPoolExecutor.AbortPolicy());
    executor.initialize();
    return executor;
}
~~~

These numbers are examples only. Measure real CPU, heap, DB connections, downstream limits, and latency before choosing values. `AbortPolicy` throws `RejectedExecutionException`; catch it at the submission boundary and translate it into an appropriate response or operation status.

Do not swap `AbortPolicy` for `CallerRunsPolicy` out of habit: when the queue fills, HTTP request threads get forced into executing background work, breaking bulkhead isolation and inflating inbound latency. Caller-runs fits only when synchronous backpressure is intentional and accounted for in thread budgets.

### 5.3. Bounding Synchronous Concurrency with a Semaphore

A CPU-heavy operation or dependency call may need a concurrency cap:

~~~java
public final class OperationAdmission {
    private final Semaphore permits = new Semaphore(24);

    public <T> T execute(Callable<T> action) throws Exception {
        if (!permits.tryAcquire()) {
            throw new ServiceOverloadedException(
                "Service capacity is temporarily exhausted");
        }
        try {
            return action.call();
        } finally {
            permits.release();
        }
    }
}
~~~

This semaphore is a per-JVM admission guard. It does not cap aggregate concurrency across replicas. With 24 permits per instance and 5 instances, cluster-wide concurrency can reach 120. Divide budgets per instance/cluster or use distributed coordination when a strict cluster-wide cap is truly required.

Never hold a permit while waiting on unrelated tasks after the protected resource is released. Wrap `try`/`finally` tightly around the protected work.

## 6. Backpressure, Rate Limiting, and Load Shedding

### 6.1. Backpressure

Backpressure signals upstream producers to slow down or stop sending work when downstream consumers saturate. In classic HTTP SOAP request/response, backpressure is applied indirectly via bounded concurrency, bounded queues with rejection, rate limiting, timeouts shorter than caller deadlines, controlled client retries, and HTTP 429/503 or SOAP Faults.

Not every `WebServiceTemplate` API speaks Reactive Streams backpressure. Do not call a bounded executor "reactive backpressure"; it is a concrete concurrency throttling mechanism.

### 6.2. Rate Limiting and Quotas

Rate limits bound request velocity over a time window; quotas bound total requests or bytes per hour/day/partner.

| Algorithm | Characteristics |
| --- | --- |
| Fixed window | Simple to implement; can allow double bursts across window boundaries. |
| Sliding window | Smoother enforcement, higher state cost. |
| Token bucket | Allows bounded bursts while maintaining a defined average rate. |
| Leaky bucket | Smooths output to a steady pace. |

Tie rate limits to verified identity, operation cost, and quota contracts. A lightweight `GetStatus` need not consume the same quota as `SubmitLargeInvoice` with attachments.

### 6.3. Load Shedding

Load shedding proactively drops a fraction of traffic near saturation to protect higher-priority work: rejecting over-quota tenants, dropping heavy batch/attachment jobs under high CPU/heap pressure, dropping already-expired requests, prioritizing health/admin/control planes needed for recovery, and skipping optional enrichment when downstreams degrade.

Policies must be fair and observable. Never trust client-declared priority headers unless the client is authenticated and authorized for that tier.

## 7. Protecting Dependencies with Timeouts and Bulkheads

### 7.1. Timeouts as a Budget

A single SOAP operation may call multiple dependencies:

~~~text
Total deadline:                 2.0 s
  authentication/identity lookup: 0.2 s
  order database:                 0.4 s
  inventory service:              0.6 s
  payment risk service:            0.4 s
  response serialization reserve:  0.2 s
  safety margin:                   0.2 s
~~~

These numbers are illustrative. If the sum of dependency timeouts exceeds the overall request deadline, threads stay occupied longer than the client waits, triggering retries while old requests keep running.

Design with an overall operation deadline, separate connect/connection-acquire/response-read timeouts, remaining-deadline propagation where APIs support it, no step timeout exceeding remaining deadline, and reserved time for response serialization and cleanup.

### 7.2. Bulkheads

Bulkheads isolate resources across dependencies or operation groups: separate pools for inventory vs. payment, dedicated semaphores for attachment scanning, separate thread pools for batch reports, dedicated connection pools for slow partners, and admission quotas per partner/operation.

If payment slows down, a bulkhead stops payment calls from exhausting every thread and connection needed by inventory or lightweight status queries.

### 7.3. Resilience4j Example

~~~java
BulkheadConfig config = BulkheadConfig.custom()
    .maxConcurrentCalls(20)
    .maxWaitDuration(Duration.ZERO)
    .build();

Bulkhead inventoryBulkhead =
    Bulkhead.of("inventory", config);

Supplier<InventoryResult> protectedCall =
    Bulkhead.decorateSupplier(
        inventoryBulkhead,
        () -> inventoryClient.checkAvailability(orderId));

InventoryResult result =
    Try.ofSupplier(protectedCall)
        .getOrElseThrow(InventoryOverloadedException::new);
~~~

This snippet illustrates Resilience4j `Bulkhead` and Vavr `Try`; include the required dependencies or replace error mapping with standard `try`/`catch`. `maxWaitDuration(Duration.ZERO)` disables waiting for permits so excess requests fail fast. Size concurrency to the inventory service's capacity and client pool, not just SOAP server CPU.

## 8. Circuit Breakers and Graceful Degradation

### 8.1. Circuit Breakers

A circuit breaker monitors dependency errors/slow calls and transitions states:

- **CLOSED:** permits calls and records outcomes;
- **OPEN:** temporarily short-circuits calls to the dependency;
- **HALF_OPEN:** admits limited probe requests to test recovery.

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: failure/slow-call threshold reached
    OPEN --> HALF_OPEN: wait duration elapsed
    HALF_OPEN --> CLOSED: permitted probes succeed
    HALF_OPEN --> OPEN: probe fails
~~~

Circuit breakers protect callers from piling traffic onto failing dependencies. They do not replace timeouts or bulkheads: without timeouts, threads block long before slow-call metrics fire; without bulkheads, many calls can still queue simultaneously.

### 8.2. Illustrative Configuration

~~~java
CircuitBreakerConfig config =
    CircuitBreakerConfig.custom()
        .failureRateThreshold(50)
        .slowCallRateThreshold(50)
        .slowCallDurationThreshold(Duration.ofMillis(700))
        .slidingWindowSize(20)
        .minimumNumberOfCalls(10)
        .waitDurationInOpenState(Duration.ofSeconds(5))
        .permittedNumberOfCallsInHalfOpenState(3)
        .build();

CircuitBreaker breaker =
    CircuitBreaker.of("inventory", config);
~~~

These thresholds are examples, not production defaults. Tune them to traffic volume, baseline latency, and SLOs so low-traffic bursts of a few errors do not trip the breaker prematurely.

### 8.3. Fallbacks Must Preserve Business Correctness

Fallbacks are safe only when a meaningful substitute exists. You may return "temporarily unavailable" if inventory cannot be confirmed, or serve stale cached data for read queries if business rules permit and freshness is flagged. Never pretend payment succeeded when the payment service timed out, and never downgrade critical writes into fake successes.

When a dependency is mandatory for correctness, return a retryable Fault/error instead of an inaccurate fallback. Fault codes should distinguish dependency unavailability from business rejection.

## 9. Bounded Retries and Preventing Retry Storms

### 9.1. When to Retry

Retries fit transient failures such as connection resets, HTTP 503, or throttling with retry hints. Never retry permanent failures such as SOAP schema validation errors, invalid UsernameTokens/Signatures, authorization denials, business rule rejections, or malformed requests.

Retries are safe on side-effecting operations only with idempotency keys and deduplication semantics.

### 9.2. Exponential Backoff and Jitter

\[
t_n = \min(t_{max}, t_{base} \times 2^n) + jitter
\]

Backoff spaces out attempts; jitter spreads retries across clients. Never retry in a tight immediate loop, as fleets of clients can unleash a retry storm the instant a dependency recovers.

Resilience4j Retry example:

~~~java
RetryConfig retryConfig = RetryConfig.custom()
    .maxAttempts(3)
    .waitDuration(Duration.ofMillis(200))
    .retryExceptions(TransientDependencyException.class)
    .ignoreExceptions(
        InvalidSoapRequestException.class,
        AccessDeniedException.class)
    .build();
~~~

This example uses a fixed wait duration; configure an interval function compatible with your Resilience4j version for exponential backoff and jitter. Verify whether `maxAttempts` includes the initial call per the API and check total latency budgets.

### 9.3. Retry Budgets

If every request makes 3 attempts and 100 requests/second fail, the dependency receives up to 300 attempts/second. Therefore, cap attempts, cap total retry time, retry only allowlisted transient errors, apply jitter, avoid uncoordinated retries stacked across layers (gateway + client + service + SDK), use circuit breakers and rate limits, and keep idempotency keys constant across retries.

Never retry once the caller's deadline has expired.

## 10. Timeouts and Connection Pools for Downstream HTTP/SOAP Clients

A `WebServiceTemplate` calling another service needs bounded waits and pools:

- Connection request/acquisition timeout: waiting for a pool slot;
- Connect timeout: TCP/TLS setup time;
- Read/response timeout: waiting for response data;
- Max total connections and per-route connections;
- Idle connection eviction/validation;
- Keep-alive policies and TLS trust configuration.

Exact properties depend on the `WebServiceMessageSender`/HTTP client implementation (JDK, Apache HttpClient, or another library) and Spring-WS/Spring Framework version. Never assume every `WebServiceTemplate` uses identical timeout properties. Configure the sender and verify timeouts against a slow test HTTP server.

Connection pools must align with concurrency budgets. If a bulkhead allows 40 concurrent calls while the HTTP pool holds 8 connections, 32 calls block on acquisition; if a pool allows 200 connections while downstream serves 20, the caller overloads downstream. Align bulkheads, pools, and remote quotas.

## 11. Database and Transaction Boundaries

Databases are critical SOAP endpoint dependencies:

- Bound connection pools and acquisition timeouts;
- Set query and transaction timeouts;
- Avoid holding DB connections across outbound HTTP calls;
- Avoid long transactions spanning multiple remote calls;
- Use unique constraints/idempotency keys to prevent duplicates;
- Bound batch sizes and page sizes;
- Use appropriate indexes and query plans;
- Monitor lock waits and deadlocks.

Never keep a transaction open while waiting on a slow SOAP downstream when an outbox/workflow pattern can split it. Long transactions pin connections and locks, stalling unrelated requests and driving saturation.

For async operations, persist receipts/outbox rows in a short transaction, then let bounded workers handle downstream calls. Outbox dispatchers need bounded concurrency, retry budgets, dead-letter policies, and idempotent consumers.

## 12. Limiting XML, JAXB, and Attachments

### 12.1. Payload Size Impacts Heap Far More Than Wire Bytes

XML text parses into object graphs; a single request body can occupy multiples of its wire size on the heap across Strings, DOM/SAAJ nodes, JAXB objects, and collections. Attachments may sit in memory or temp files depending on message factory and streaming settings.

Benchmarks should measure request body bytes, parsed XML/message object counts, peak heap and allocation rates, GC pauses/time, attachment counts/sizes, response object graphs, and serialized response sizes.

### 12.2. JAXB Collections and Data Pagination

Never return tens of thousands of records in a single SOAP response merely because XSD allows an unbounded list. Enforce maximum item counts, page sizes, and total response byte caps; expose pagination/cursor operations in the contract where needed.

XSD `maxOccurs` helps constrain the contract, provided validation actually runs on the path. Without active schema validation or enforcement, declaring it in XSD guarantees nothing at runtime.

### 12.3. MTOM and Attachment Limits

MTOM optimizes binaries in SOAP, yet neither caps file size nor guarantees zero-heap streaming. Enforce max attachment counts, max bytes per attachment, max aggregate message bytes, MIME part/header limits, allowed content types, malware scan timeouts/concurrency, storage quotas, and temp-file cleanup.

Malware scanning is an expensive dependency and deserves its own bulkhead. One huge file or slow virus scan must not tie up all SOAP worker threads.

## 13. Deadlines, Cancellation, and Client Disconnects

HTTP clients can disconnect or time out while the server continues executing business logic:

- Client timeout does not mean the server stopped;
- Thread interrupts do not reliably cancel JDBC or remote calls;
- Closing sockets does not roll back already-committed transactions;
- Client retries can trigger duplicate operations.

Design operations with clear deadlines, propagate remaining budgets to dependencies, abort unstarted steps after deadline expiry, and support idempotency/status queries for long operations. Never abort transactions mid-flight in ways that break consistency.

For long-running work, consider an asynchronous receipt pattern:

1. SOAP request creates the operation and returns `accepted` with a receipt ID;
2. a bounded worker processes it;
3. the client polls a status operation or receives an authenticated callback;
4. operation state is durable with defined retention;
5. duplicate request IDs return the same receipt/result.

This is a contract/WSDL design change requiring explicit modeling, not just adding an async annotation.

## 14. Graceful Degradation and Business Prioritization

| Component | Degradable? | Example |
| --- | --- | --- |
| Inventory check for order creation | Usually no | Do not create an order without confirming stock. |
| Product description enrichment | Yes | Serve cached data marked with freshness. |
| Payment authorization | Never fake success | Return temporary failure or pending per contract. |
| Audit/security validation | No | Never skip to raise throughput. |
| Optional recommendations | Yes | Skip recommendations when overloaded. |
| Notifications | Often async-capable | Write to outbox and send later. |

Never degrade security checks, schema validation, or authorization as a "bypass when busy" measure. When an auth service is temporarily unreachable, failing closed versus using short-lived cached decisions must come from threat modeling and policy, clearly specified.

## 15. Metrics and Observability for Overload

### 15.1. Recommended Metrics

~~~text
soap_requests_total{operation, outcome}
soap_request_duration_seconds{operation}
soap_requests_in_flight{operation}
soap_admission_rejected_total{reason, operation}
soap_request_payload_bytes{operation}
soap_executor_active_threads{name}
soap_executor_queue_depth{name}
soap_executor_rejected_total{name}
soap_dependency_duration_seconds{dependency, outcome}
soap_dependency_timeouts_total{dependency}
soap_circuit_breaker_state{dependency}
soap_bulkhead_rejected_total{dependency}
soap_db_pool_active_connections
soap_db_pool_pending_acquires
soap_attachment_bytes{type}
~~~

These are suggested metric names, not out-of-the-box Spring-WS defaults. Instrument them via Micrometer, Spring Boot Actuator, HTTP client metrics, datasource pool metrics, and application counters.

### 15.2. Do Not Turn Personal IDs into Labels

Avoid using emails, JIDs, customer IDs, order IDs, request IDs, or full URLs as Prometheus labels. Cardinality explodes and sensitive data leaks. Stick to operation, dependency, outcome, partner tier, or bounded reason enums; keep correlation IDs in logs/traces instead.

### 15.3. Logs and Traces

Logs are useful when they capture correlation/request ID, SOAP operation QName, normalized policy-approved partner/tenant ID, payload size bucket, queue wait and service duration, dependency name/outcome, timeout/retry counts, rejection category, and circuit state.

Do not log raw SOAP Envelopes, WS-Security tokens, signatures, attachments, or PII by default. Trace spans should separate parse/security, endpoint, DB, and downstream calls, with sampling/retention tuned so tracing itself does not become an overload source.

## 16. Load Testing, Stress Testing, and Soak Testing

| Test | Objective |
| --- | --- |
| Baseline/load | Measure throughput/latency under expected traffic. |
| Capacity | Ramp load to find the maximum stable throughput region. |
| Stress | Exceed capacity to verify controlled rejections and recovery. |
| Spike | Sudden traffic bursts to verify burst/queue/recovery handling. |
| Soak | Sustain load to uncover leaks, queue drift, pool exhaustion, and GC degradation. |
| Dependency fault | Slow/fail downstreams to verify timeouts, bulkheads, breakers, and retries. |

Scenarios should cover small and large SOAP requests, WS-Security signatures, deeply nested XML, tiered MTOM/attachment sizes, read and write operations, rising downstream p50/p95/p99, connection pool exhaustion, HTTP 429/503, socket resets, timeouts, single- and multi-partner bursts, client disconnects/retries, and mixed workloads to test fairness.

Define pass criteria beforehand: p95/p99 latency within SLO at target load; error/rejection rates distinguishing system errors from overload policy; stable memory/GC; bounded queue depth/age; no prolonged DB/HTTP pool starvation; no retry storms on dependency recovery; proper overload responses; and recovery to baseline within a defined window after spikes.

Never pick one generic TPS number for all SOAP services. Capacity depends on payloads, crypto, databases, hardware, topology, and downstreams. Benchmark on production-like setups.

## 17. Scenario Example: Slow Inventory Dependency

Suppose `SubmitOrder` calls an inventory service. When inventory p99 jumps from 100 ms to 3 seconds:

1. SOAP requests pin threads longer;
2. Concurrency climbs per Little's Law;
3. The HTTP connection pool to inventory saturates;
4. Requests block waiting for connections or responses;
5. Clients time out and retry;
6. Inventory receives even more attempts while already degraded;
7. The SOAP server runs out of threads and lightweight read operations suffer too.

A protective design combines connect/read timeouts with an overall operation deadline; a bulkhead capping concurrent inventory calls; a circuit breaker tripping on failure/slow-call thresholds; limited retries with exponential backoff + jitter strictly for transient errors; no retries past the deadline; a temporary dependency Fault per contract when inventory is mandatory; an isolated pool/concurrency budget for lightweight status queries; and metrics tracking waits, in-flight counts, rejections, breaker states, and retry attempts.

This contains inventory overload within its boundary instead of letting it consume the entire SOAP service's capacity.

## 18. Overload Runbook

### 18.1. Symptoms

- p95/p99 latency rising;
- HTTP 429/503 or SOAP overload Faults increasing;
- Active threads/requests near limits;
- Executor queue depth/age climbing;
- DB pending connection acquisitions rising;
- Downstream timeouts / circuit breakers OPEN;
- Heap/GC pressure rising or pods restarting/OOMing.

### 18.2. Response Sequence

1. Identify the offending operation, partner, or dependency; inspect rate, payload bytes, and rejection reasons.
2. Inspect active threads, executor queues, DB pools, and HTTP client pools.
3. Determine whether overload sits in parsing/crypto, the database, or a dependency.
4. Enable or tighten rate limits or load shedding per approved policy; avoid blindly raising concurrency.
5. Inspect timeouts, retry attempts, and circuit breaker states; halt retry storms if occurring.
6. Pause optional workloads or heavy batches while preserving security checks.
7. As dependencies recover, let circuit breakers probe/half-open per config; watch queues drain and p99 recover.
8. Record the timeline, peak metrics, and request categories, then adjust capacity or contract limits.

Never raise max threads, queue capacity, or connection pools based on symptoms alone. If the DB is the bottleneck, adding worker threads usually worsens DB overload.

## 19. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| Bigger queues are safer | Unbounded or oversized queues turn overload into latency collapse and memory growth. |
| Raising HTTP threads always boosts throughput | Can exhaust DB/dependency pools and increase context switching. |
| Timeouts alone protect dependencies | Bulkheads, pool limits, retry budgets, and circuit breakers are also needed. |
| Circuit breakers replace timeouts | Calls can still block threads long before slow-call thresholds trip. |
| Retry every SOAP Fault | Validation, security, authorization, and business Faults are usually non-retryable. |
| Client timeout means the server stopped | The server may still be processing or committed; idempotency/status checks are required. |
| XSD `maxOccurs` automatically caps runtime | Effective only if schema validation executes; byte/resource limits are still needed. |
| MTOM streams with zero heap automatically | Message factories, attachment handling, and clients may buffer; measure in practice. |
| 20 permits per instance means 20 cluster-wide | 5 replicas allow up to 100 permits; calculate cluster budgets. |
| Green health endpoint means healthy dependencies | Health checks do not prove capacity or latency across all operations. |
| Fallbacks are always better than errors | Wrong fallbacks on payment/inventory/auth cause inconsistent business state. |
| Disabling WS-Security under overload saves the system | Dropping security checks opens vulnerabilities; shed load at safe boundaries instead. |

## 20. Load-Limiting Design Checklist

### Ingress and SOAP Messages

- [ ] Body/header/attachment size limits enforced at gateway/container.
- [ ] Per-partner/identity rate limits and cost-based operation quotas configured.
- [ ] XML parser hardened; external entities/DTDs locked down.
- [ ] MIME parts, XML depth, collection counts, and response sizes bounded.
- [ ] Upload/idle connection timeouts and request deadlines set.

### Concurrency and Resource Pools

- [ ] HTTP workers, executors, and queues have explicit limits.
- [ ] Queue capacity/age metrics and rejection policies exist.
- [ ] Separate bulkheads protect dependencies and expensive operations.
- [ ] Semaphore/pool caps align with DB and downstream capacity.
- [ ] Total cluster concurrency calculated across all replicas.
- [ ] No unintended caller-runs behavior or oversized queues.

### Dependencies and Resilience

- [ ] Connect/acquire/read/deadline timeouts are finite.
- [ ] Circuit breaker thresholds match baseline traffic and latency.
- [ ] Retries apply only to transient errors, with attempt/time budgets and jitter.
- [ ] Side-effecting operations have idempotency/deduplication.
- [ ] Fallbacks never fake success for payment/inventory/security.
- [ ] DB transactions are never held open during remote calls.

### Observability and Verification

- [ ] Metrics cover active/in-flight requests, queues, rejections, and latency percentiles.
- [ ] Metrics cover dependency timeouts, retries, bulkheads, and circuit states.
- [ ] Logs/traces carry correlation without SOAP secrets or raw payloads.
- [ ] Load, stress, spike, soak, and dependency-fault tests exist.
- [ ] Acceptance criteria define SLOs and recovery times.
- [ ] Overload runbook and quota/capacity adjustment procedures documented.

## 21. Self-Check Questions

1. How does Little's Law relate queueing/concurrency to throughput and latency?
2. Why is average latency insufficient for capacity design?
3. Why should request body limits be enforced at the gateway/container before SOAP parsing?
4. What distinguishes admission control, concurrency limits, rate limiting, and quotas?
5. Why can unbounded queues cause OOM or latency collapse?
6. Which resources do bounded executors and semaphores protect?
7. When can `CallerRunsPolicy` make things worse?
8. How does backpressure in HTTP SOAP request/response differ from Reactive Streams backpressure?
9. How does a bulkhead differ from a circuit breaker?
10. Why does a circuit breaker not replace a timeout?
11. How do you allocate a timeout budget across multiple dependencies?
12. Which errors should never be retried?
13. How do exponential backoff and jitter prevent retry storms?
14. Why must retry budgets account for gateway, client, and service layers together?
15. Why doesn't a client timeout mean the business operation didn't commit?
16. How do you ensure idempotency when retrying write operations?
17. What limits should be placed on MTOM attachments?
18. Why doesn't giving every instance the same semaphore permits cap the whole cluster at that number?
19. Which metrics pinpoint whether a bottleneck is in the DB, XML parser, or a dependency?
20. How does a stress test differ from a soak test?
21. When is graceful degradation disallowed?
22. Why shouldn't you blindly increase max threads when the DB pool is saturated?

## 22. Hands-On Exercise

**Context:** A `SubmitOrder` SOAP endpoint accepts order XML with optional attachments, verifies WS-Security, checks inventory, and writes to a database. Inventory occasionally slows down or returns 503. You must protect the SLO of the order-status read operation while `SubmitOrder` is under heavy load.

### Part A — Baseline Measurement

1. Build load profiles for small requests, multi-line-item requests, and requests with attachments.
2. Measure throughput, p50/p95/p99, heap, GC, active threads, DB connections, and HTTP pools.
3. Calculate average concurrency via Little's Law at target throughput/latency.
4. Establish budgets for DB connections, inventory concurrency, and worker threads.

### Part B — Admission and Bounded Resources

5. Enforce request body/attachment limits at HTTP ingress.
6. Add a bounded executor and rejection mapping for attachment processing.
7. Add a dedicated concurrency guard for inventory calls.
8. Configure queue capacity, queue age limits, and overload responses.
9. Run a burst test and verify controlled rejections rather than unbounded queueing.

### Part C — Dependency Resilience

10. Configure connection acquisition/connect/read timeouts on the inventory client.
11. Add a bulkhead and circuit breaker; test `OPEN`/`HALF_OPEN`/`CLOSED` transitions.
12. Add transient-only retries with max attempts, deadline, and jitter.
13. Test 503s, connection resets, slow responses, and timeouts.
14. Test duplicate `SubmitOrder` calls after timeouts; verify idempotency prevents duplicate writes.

### Part D — Protecting Critical Operations

15. Drive a mixed concurrent workload: heavy `SubmitOrder` and lightweight `GetOrderStatus`.
16. Isolate bulkheads/connection pools so read requests are not starved of capacity.
17. When inventory is unavailable, verify `SubmitOrder` returns a contract-compliant temporary failure/pending state without faking success.
18. Verify WS-Security and authorization remain active under overload.

### Part E — Evaluation

19. Run load, spike, stress, and soak tests.
20. Record sustainable throughput ceiling, p99, rejection rate, queue age, resource utilization, and recovery time.
21. Write a runbook for DB pool exhaustion, dependency outages, queue saturation, and retry storms.
22. Tune limits, then re-run the same scenarios to prove SLO compliance.

**Pass Criteria:** excess load is rejected cleanly; requests/attachments cannot grow heap or queues unboundedly; inventory outages do not exhaust threads/connections; retries neither trigger storms nor duplicate side effects; critical reads retain capacity; security checks are never bypassed; metrics and runbooks enable diagnosis and recovery.

## 23. Official References

- [Spring Web Services Reference 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/): `WebServiceTemplate`, message factories, transports, and server/client configuration.
- [Spring Boot — Task Execution and Scheduling](https://docs.spring.io/spring-boot/reference/features/task-execution-and-scheduling.html): task execution and thread pool configuration.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `TaskExecutor`, lifecycle, and scheduling abstractions.
- [Resilience4j Documentation](https://resilience4j.readme.io/docs): `Bulkhead`, `CircuitBreaker`, `Retry`, `RateLimiter`, and `TimeLimiter`.
- [Micrometer Documentation](https://docs.micrometer.io/): metrics instrumentation and observation.
- [OpenTelemetry Java](https://opentelemetry.io/docs/languages/java/): tracing and instrumentation for JVM services.
- [OWASP XML Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_Security_Cheat_Sheet.html): XML parser hardening and protection against XML external entity attacks.

The executor/timeout/bulkhead values in this lesson are illustrative configuration examples. Production limits must be benchmarked against real payloads, cryptography, databases, JVMs, containers, and downstream topologies; verify APIs against your project's dependency versions.

## 24. Summary

**Load limiting is a multi-layered system:** ingress limits bytes/rates; Servlets and Spring-WS limit requests/concurrency; parsers/JAXB constrain XML and object graphs; bounded executors/queues keep work within budget; timeouts, bulkheads, circuit breakers, and retry budgets protect dependencies; metrics and load tests prove capacity and recovery.

In enterprise SOAP services, never accept unbounded requests just to avoid returning errors. Size capacity to SLOs, reject early when budgets run out, keep pools and queues finite, never retry non-recoverable errors, guard side effects with idempotency, and degrade only where business rules allow. That keeps a failing dependency contained within its boundary instead of turning it into a system-wide outage.

**Key Takeaway:** sustainable throughput matters more than raw accepted request rate; bounded queues matter more than long queues; timeouts must pair with bulkheads and retry budgets; and controlled overload responses beat resource exhaustion every time.
