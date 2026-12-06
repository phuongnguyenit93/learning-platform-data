# Limiting Servlet Threads, Connections, and In-Flight Requests

## 1. Why Must a SOAP Service Limit Concurrency?

A Spring Web Services endpoint may process a SOAP request in a few milliseconds when the system is healthy, while another request may hold resources for several seconds due to a database query, an outbound SOAP partner call, reading an attachment, or waiting on the network. If the server accepts requests faster than it can complete them, the number of in-flight requests grows steadily. Servlet threads, database connections, outbound HTTP sockets, heap, and buffers can all be exhausted.

Without limits, systems easily fall into a failure cascade: latency climbs, threads queue up, connection pools drain, requests time out, clients retry, load climbs further, and recovery becomes harder. Limiting concurrency is part of **capacity management and overload protection**, not merely tweaking one number in Tomcat.

The **SPRING_WEB_SERVICES** module teaches contract-first SOAP development, XSD/WSDL design, JAXB/OXM, endpoints and SOAP clients, SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing. Within the **Performance and Operations** chapter, this lesson focuses on bounding servlet threads, connections, and in-flight requests in a SOAP service.

### Objectives

After this lesson, you will be able to:

1. Distinguish connections, requests, servlet threads, worker threads, and in-flight requests.
2. Trace the path of a SOAP request through the servlet container, Spring-WS, and downstream dependencies.
3. Apply Little's Law to estimate concurrency from throughput and latency.
4. Distinguish thread pools, HTTP connection pools, and database connection pools.
5. Configure bounded executors, max threads, accept queues, and connection limits.
6. Design admission control, backpressure, timeouts, and load shedding.
7. Limit load per partner/operation so one integration cannot consume all capacity.
8. Recognize async servlet/async task risks when offloading work to another executor.
9. Monitor queue depth, active threads, in-flight requests, pool exhaustion, and latency.
10. Build load tests, capacity tests, and overload tests for a Spring-WS service.

## 2. Distinguishing Connections, Requests, and Threads

These concepts are related but not interchangeable.

| Concept | Meaning | Example |
| --- | --- | --- |
| TCP connection | Transport channel between client and server | A keep-alive socket |
| HTTP request | One HTTP exchange over a connection | POST SOAP Envelope |
| Servlet request | Request dispatched by the container into the servlet pipeline | `/soap/shipment` |
| Servlet thread | Container thread handling a synchronous request | `http-nio-8080-exec-17` |
| In-flight request | Request received but not yet completed | Waiting on DB or SOAP partner |
| Outbound connection | Connection the app uses to call a dependency | HTTP connection to a partner |
| DB connection | Session from the application to the database | One HikariCP connection |
| Async worker | Thread in another executor continuing task execution | `soap-async-4` |

An HTTP keep-alive connection can serve many requests sequentially. HTTP/2 can multiplex many streams over one connection. Therefore, socket count does not necessarily equal active request count.

Likewise, a synchronous request typically occupies a servlet thread for the duration of processing. If the request hands work to an asynchronous executor and returns a response, a worker thread may continue running after the servlet thread is released. Concurrency must be counted at each layer rather than inspecting a single pool.

## 3. Path of a SOAP Request in Spring-WS

A Spring-WS application running on a servlet stack generally follows this flow:

~~~mermaid
flowchart TD
    A[Client TCP connection] --> B[Servlet connector]
    B --> C[Servlet thread admission]
    C --> D[Filters / Spring Security]
    D --> E[MessageDispatcherServlet]
    E --> F[SOAP message factory / parsing]
    F --> G[Endpoint interceptors]
    G --> H[Endpoint method]
    H --> I[Application service]
    I --> J[DB connection pool]
    I --> K[Outbound HTTP connection pool]
    J --> L[Business result]
    K --> L
    L --> M[SOAP marshalling / response]
    M --> N[Write HTTP response]
~~~

Not every request traverses every layer. Yet when analyzing load, document which resources a request holds at each point:

- The connector may hold the socket and request buffers.
- The servlet thread may be held throughout synchronous processing.
- The XML parser/marshaller consumes CPU and heap.
- WSS4J may consume CPU for signing, decryption, and certificate validation.
- The service may hold a DB connection across a transaction.
- Outbound SOAP calls hold an HTTP connection and usually block the thread waiting for the response.
- Response serialization and network writes continue consuming CPU/buffers.

A single slow request can tie up multiple resources simultaneously, even though it is logically one request.

## 4. Synchronous Model: Why Are Servlet Threads Held?

In a synchronous flow, the servlet thread remains occupied until the response is complete. Example:

~~~java
@Endpoint
public class ShipmentEndpoint {
    private final ShipmentApplicationService service;

    public ShipmentEndpoint(ShipmentApplicationService service) {
        this.service = service;
    }

    @PayloadRoot(
        namespace = "urn:example:shipment:v1",
        localPart = "GetShipmentStatusRequest")
    @ResponsePayload
    public GetShipmentStatusResponse getStatus(
            @RequestPayload GetShipmentStatusRequest request) {
        ShipmentStatus status =
            service.getStatus(request.getShipmentId());
        return toResponse(status);
    }
}
~~~

If `service.getStatus()` queries the database and then makes a synchronous call to a partner SOAP service, the servlet thread typically blocks for that entire time. Network I/O may consume little CPU, yet the thread stays occupied and cannot serve other requests.

### 4.1. Slow Does Not Mean High CPU

CPU can sit at 25% while the servlet thread pool is completely exhausted because threads are waiting on DB connections, locks/transactions, partner SOAP endpoints, DNS/TLS handshakes, or attachment response bodies. Hence, CPU utilization alone never proves the system has spare capacity.

## 5. Little's Law: Throughput, Latency, and Concurrency

Little's Law:

\[
L = \lambda W
\]

Where L is the average number of items inside the measured boundary, λ is average throughput (requests/second), and W is average residence time inside the boundary (seconds).

For example, a service processing 120 requests/second with an average latency of 0.25 seconds:

\[
L = 120 \times 0.25 = 30
\]

On average, roughly 30 requests are executing or waiting within the measured boundary.

If latency climbs to 2 seconds while throughput stays at 120 requests/second:

\[
L = 120 \times 2 = 240
\]

The system needs to hold 240 in-flight requests to sustain that throughput. If the servlet executor allows only 100 concurrent requests, queueing or client-visible latency grows, eventually leading to timeouts or rejections.

### 5.1. Little's Law Does Not Directly Dictate Optimal Thread Pool Size

Distinguish L for the request boundary, active servlet threads, queued requests, async tasks, DB connections, and outbound HTTP connections. Little's Law applies to a stable boundary with consistently measured throughput and latency. Never take endpoint throughput and multiply by downstream latency to read off servlet thread count directly.

### 5.2. Quick Reference Table

| Throughput | Average latency | Average in-flight |
| ---: | ---: | ---: |
| 50 req/s | 100 ms | 5 |
| 100 req/s | 250 ms | 25 |
| 200 req/s | 500 ms | 100 |
| 300 req/s | 1 s | 300 |
| 100 req/s | 2 s | 200 |

These are averages. Capacity planning must account for peaks, latency distributions (p95/p99), burstiness, CPU, downstream limits, and headroom.

## 6. Why Increasing Max Threads Can Make Things Worse

Raising servlet threads helps when workers are scarce and downstreams still have spare capacity. However, if the bottleneck is the database or a partner SOAP endpoint, adding threads sends more concurrent queries to the DB, pushes more outbound calls than the partner can handle, increases heap pressure and context switching, and triggers simultaneous timeouts and retries. Never use a huge thread count to mask a slow dependency. Identify the bottleneck with metrics and profiling first.

## 7. Servlet Connector and Worker Thread Pool

The servlet container manages the network connector, accept queue, and worker threads. Property names depend on the container:

- Tomcat exposes connector `maxThreads`, `minSpareThreads`, `acceptCount`, `maxConnections`.
- Jetty has its own thread pool and connector accept queue.
- Undertow separates I/O threads and worker task threads with a different model.
- Spring Boot properties vary across versions and containers.

Do not copy Tomcat properties onto Jetty/Undertow and expect identical semantics.

### 7.1. Example Tomcat Configuration in Spring Boot

~~~yaml
server:
  tomcat:
    threads:
      max: 120
      min-spare: 16
    max-connections: 500
    accept-count: 80
    connection-timeout: 5s
~~~

This is an illustrative config, not production sizing. Check your Spring Boot/Tomcat version and actual properties. `max-connections` is not the concurrent SOAP request limit; `accept-count` is connector backlog behavior when workers are busy, not a durable business queue.

### 7.2. `maxConnections` and `maxThreads` Are Different

- `maxConnections`: number of connections managed by the connector.
- `maxThreads`: cap on worker threads processing requests.
- `acceptCount`: backlog/queue behavior when worker capacity is busy, depending on the connector.

A server can keep more keep-alive connections open than worker threads. HTTP/2 streams and connector implementations complicate the relationship further. Observe active connections, request rate, active threads, and queues.

## 8. The Accept Queue Is Not Complete Backpressure

The accept queue/backlog is where connections wait per OS/container behavior. It does not replace application-level admission control:

- Clients may wait a long time and then time out.
- Long queues inflate latency without increasing throughput.
- A full queue can cause connections to be refused or reset.
- Overly large queues mask overload until many clients time out together.

Fail fast and deterministically when capacity is exhausted rather than holding requests indefinitely.

### 8.1. Bounded Queues

If you run a dedicated application executor, use a bounded queue with an explicit capacity. Unbounded queues let backlog and memory grow without limit.

Short queues can absorb brief bursts; long queues require justification from SLAs and deadlines. For synchronous servlet requests, govern connector behavior and application admission policy rather than adding unnecessary intermediate queues.

## 9. Database Connection Pools

SOAP services commonly use a connection pool. With HikariCP, typical knobs include `maximumPoolSize`, `minimumIdle`, `connectionTimeout`, `idleTimeout`, and `maxLifetime`.

~~~yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 24
      minimum-idle: 8
      connection-timeout: 1500
      idle-timeout: 600000
      max-lifetime: 1740000
~~~

Millisecond values are illustrative. Never mechanically set `maximumPoolSize` equal to `maxThreads`. Databases have finite connection, CPU, IOPS, and lock contention limits; an oversized pool can slow the database down.

### 9.1. Sizing DB Pools Across the Whole Application

With 5 replicas, each with a pool of up to 24 connections, total potential DB connections are:

\[
5 \times 24 = 120
\]

Add other services, migration jobs, reporting, admin tools, and monitoring. The total must fit within the database's budget with headroom. Check actual active connections, not just a single pod's config.

### 9.2. Avoid Holding DB Connections Too Long

Do not invoke a slow SOAP partner while holding a transaction/DB connection unless strictly required. Anti-pattern:

~~~java
@Transactional
public ShipmentResult process(String id) {
    Shipment shipment = repository.findById(id).orElseThrow();
    PartnerResponse response = partnerSoapClient.call(shipment);
    shipment.apply(response);
    return mapper.toResult(shipment);
}
~~~

The transaction may hold a connection and locks throughout the outbound network call. Redesign to shorten transactions, use state machines/outbox/sagas for complex workflows, and guard against race conditions.

## 10. Outbound HTTP Connection Pools for SOAP Clients

A SOAP service may call multiple partners concurrently. HTTP clients/connection managers bound total connections, per-route limits, connection acquisition timeouts, connect/TLS timeouts, response/read timeouts, and keep-alive behavior.

Monitor total connections, per-partner connections, pending lease requests, lease wait times, connect latency, response latency, idle eviction, and stale connection failures.

### 10.1. Per-Route Limits

A total pool cap does not stop one partner from monopolizing the pool. Enforce per-route limits or separate HTTP clients by partner profile. A slow partner must not exhaust outbound connections meant for other partners.

### 10.2. Do Not Create an HTTP Client per Request

Create shared HTTP clients/pools per partner profile with a clear lifecycle. Constructing a new client per SOAP request defeats pooling, increases handshake/DNS/socket churn, and makes resource bounds hard to enforce.

## 11. Sizing All Three Pools Together

A synchronous SOAP request may require a servlet worker, a DB connection during a transaction, and an outbound HTTP connection when calling a partner. The pools do not have to be the same size.

~~~text
Servlet worker threads:          120
Database pool per instance:       24
Partner-A HTTP connections:       16
Partner-B HTTP connections:       12
Async worker threads:              8
~~~

This is a sample capacity profile, not a recommendation. If every request path needs the DB and Partner A, throughput is constrained by the smallest bottleneck combined with service time. Read-only DB requests or calls without partners have different demand.

### 11.1. Inspect the Dependency Graph

| SOAP operation | DB demand | Partner HTTP demand | CPU demand |
| --- | --- | --- | --- |
| GetShipmentStatus | 1 short query | 0 | Low |
| CreateShipment | 1 transaction | 1 Partner A call | Medium |
| CancelShipment | 1 transaction | 1 Partner B call | Medium |
| VerifySignedDocument | 0 or 1 | 0 | High CPU (crypto) |
| UploadDocument | 1 metadata write | 1 storage call | High I/O/memory |

Do not capacity plan solely on an "average request" when operations have divergent resource demands.

## 12. Limiting In-Flight Requests at the Application Layer

`maxThreads` caps worker concurrency, not policy by operation or partner. You can enforce admission control/semaphores at the application boundary:

~~~java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class RequestAdmission {
    private final Semaphore permits;

    public RequestAdmission(int maxInFlight) {
        if (maxInFlight <= 0) {
            throw new IllegalArgumentException("maxInFlight must be positive");
        }
        this.permits = new Semaphore(maxInFlight);
    }

    public Permit acquire(long timeout, TimeUnit unit)
            throws InterruptedException {
        if (!permits.tryAcquire(timeout, unit)) {
            return null;
        }
        return new Permit(permits);
    }

    public static final class Permit implements AutoCloseable {
        private final Semaphore semaphore;
        private boolean closed;

        private Permit(Semaphore semaphore) {
            this.semaphore = semaphore;
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                semaphore.release();
            }
        }
    }
}
~~~

This is an application-built component. Use try-with-resources to release permits on every exit path:

~~~java
try (RequestAdmission.Permit permit =
         admission.acquire(50, TimeUnit.MILLISECONDS)) {
    if (permit == null) {
        throw new ServiceOverloadedException();
    }
    return applicationService.execute(command);
}
~~~

In production, handle `InterruptedException`, map overload to a SOAP Fault/HTTP response, and scope permits carefully. A semaphore inside each pod only bounds per-instance concurrency; global per-partner caps require distributed policies or capacity allocation, typically preferring local bulkheads combined with downstream limits.

## 13. Where Should Admission Control Live?

Admission control belongs at boundaries that understand the operation/partner and sit before expensive resource consumption:

- API gateway/load balancer: global/per-client rate limits.
- Servlet filter: overall request/route limits prior to SOAP parsing.
- Spring-WS interceptor/endpoint boundary: per-SOAP-operation/partner policies once metadata is available.
- Application service: limits around heavy tasks or specific dependencies.
- Outbound client: concurrent call limits per partner/route.

Do not wait until the DB pool is exhausted to reject. Early admission avoids wasting XML parsing, signature verification, and thread capacity on requests destined to fail.

### 13.1. Authentication and Fairness

If quotas are keyed by partner, identity must be verified before using it as the quota key. Never trust a `partnerId` inside the Body. For WS-Security-only endpoints, apply coarse pre-WSS4J limits by IP/route and enforce partner quotas after authentication.

Do not let clients flood invalid XML/signatures unchecked to burn parser/crypto CPU; enforce request size limits, rate limits, connection limits, and track security failures.

## 14. Backpressure and Load Shedding

**Backpressure** signals producers to slow down when consumers cannot accept more work. For SOAP over HTTP, mechanisms include admission rejection, HTTP 429/503, timeout/deadline propagation, bounded queues, and capped retry policies.

**Load shedding** proactively rejects a portion of load to keep the remainder healthy. Under overload, rejecting low-priority requests early is generally better than letting every request crawl to a timeout.

### 14.1. Choose Responses According to the Contract

A SOAP service may return a SOAP Fault with a `SERVICE_OVERLOADED` detail or HTTP 503 depending on the integration contract. Never invent Fault QNames that violate the WSDL. If a gateway returns 429/503 ahead of the SOAP stack, callers may not receive a SOAP Envelope.

### 14.2. Retries Must Not Defeat Backpressure

If the server returns 503 and clients retry immediately, overload worsens. Use `Retry-After` where appropriate, exponential backoff, jitter, max attempts, retry budgets, and idempotency for commands.

## 15. Timeout Hierarchy and Deadline Propagation

~~~text
Client total deadline
  └── Gateway timeout
       └── Servlet request budget
            ├── SOAP parsing / WS-Security budget
            ├── DB acquire + query/transaction budget
            └── Outbound SOAP call budget
                 ├── connection lease
                 ├── connect/TLS
                 └── response/read
~~~

For instance, a 5-second client total deadline cannot coexist with a 10-second outbound partner timeout on a synchronous call waiting for a result. Downstream timeouts should be shorter than the remaining budget and leave room to serialize and write the response.

### 15.1. Timeout Differs from Cancellation

A client timing out does not automatically stop server work. The request may keep querying the DB or calling partners. Implement cancellation propagation where APIs support it, query timeouts, statement cancellation, bounded workers, and idempotency.

Arbitrarily short timeouts are also dangerous: transactions or external calls may already have committed, leaving an unknown outcome.

## 16. Bounding Queues and Wait Times

If a request sits in a queue for 4 seconds with only 3 seconds left on its deadline, processing it upon dequeue almost guarantees a client timeout. Admission policies can drop expired requests before expensive work begins.

A sound queue has finite capacity, a queue wait timeout, request deadline/age checks, an explicit rejection policy, depth/oldest-age metrics, and cleanup on client cancellation where supported.

A queue cannot fix a service whose throughput stays below arrival rate for sustained periods. If λ_in > λ_out over time, backlog grows until full.

## 17. Bulkheads by Partner and Operation

One slow partner SOAP endpoint can drain shared thread and connection pools. **Bulkheads** isolate capacity by dependency or workload:

~~~mermaid
flowchart TD
    A[SOAP requests] --> B{Operation / partner routing}
    B --> C[Partner A bulkhead]
    B --> D[Partner B bulkhead]
    B --> E[Local read-only pool]
    C --> F[Partner A HTTP pool]
    D --> G[Partner B HTTP pool]
    E --> H[Database]
~~~

Per-partner limits can include max concurrent call semaphores, outbound connection pools, timeouts, retry budgets, and circuit breakers. One exhausted partner must not block all other partners.

Splitting into too many tiny pools fragments capacity. Choose bulkheads around dependencies with distinct failure/performance profiles, measure utilization, and stay within the global resource budget.

## 18. Async Servlets and Async Processing Do Not Create Free Capacity

An async servlet frees the container thread when offloading work asynchronously, yet the work still runs on another executor. If that executor is unbounded, its queue is infinite, or downstream pools are uncapped, overload merely moves elsewhere.

~~~text
Servlet thread:
  parse/admit -> submit task -> release servlet thread

Bounded worker:
  call service / DB / partner -> complete async response
~~~

With Spring-WS SOAP endpoints, do not assume returning a `CompletableFuture` automatically makes message processing asynchronous. Verify support for your Spring-WS version, servlet async mode, message context lifecycle, response completion, Fault mapping, and WSS4J context propagation.

### 18.1. Security Context and Transaction Context

Worker threads do not automatically inherit `ThreadLocal` `SecurityContext`, transactions, or MDC. When running asynchronously:

- Propagate verified principals using the appropriate Spring Security mechanism.
- Never span a transaction/`EntityManager` across another thread.
- Propagate correlation/trace context per your instrumentation.
- Re-authorize before side effects if policy requires.
- Clear context upon task completion.

Never pass raw security headers to a worker and treat them as an already-verified `Authentication`.

## 19. Attachments and XML Processing Have Separate Resource Profiles

SOAP messages are not always small payloads. MTOM attachments, large XML documents, or WS-Security encryption/signing raise CPU, heap, disk I/O, and temp storage demand.

Enforce limits on HTTP request body/content length, SOAP message size, XML depth/element count if supported by the parser, attachment count/size and MIME parts, decompression ratio, JAXB object graphs, crypto algorithms, and total deadlines.

Streaming can lower memory versus buffering, but verify the actual implementation. A 100 MB upload should not share the same concurrency budget as a 2 KB `GetShipmentStatus` call.

### 19.1. Separate Workload Classes

| Workload | Resource policy |
| --- | --- |
| Small status reads | Higher concurrency, short timeouts |
| Create/cancel commands | Moderate concurrency, aligned with DB capacity |
| Large MTOM uploads | Low concurrency, streaming/temp storage quotas |
| XML signature-heavy operations | CPU-aware limits |
| Partner fan-out operations | Bulkheads per downstream |

Do not rely on a single global semaphore when workload demands diverge; at the same time, avoid creating excessive unmanaged independent limits.

## 20. Multi-Replica Capacity Planning

Suppose you deploy 4 replicas:

- Each replica has 120 max servlet threads.
- DB pool of 24 connections.
- Partner A pool of 16 connections.
- Partner B pool of 12 connections.

| Resource | Per replica | 4 replicas |
| --- | ---: | ---: |
| Servlet max threads | 120 | 480 |
| DB max pool | 24 | 96 |
| Partner A connections | 16 | 64 |
| Partner B connections | 12 | 48 |

These are configuration ceilings, not throughput guarantees. The DB may only tolerate 60 app connections; Partner A may only allow 30 concurrent requests. Allocate from a global cluster budget:

\[
perInstanceLimit \leq \frac{globalBudget - reserve}{replicaCount}
\]

Autoscaling additional pods can push total DB or outbound connections over budget even when each pod looks properly configured. CPU-based HPA can also miss I/O thread starvation when CPU stays low while pending queues grow.

## 21. Empirical Capacity Measurement

Capacity depends on CPU time/request, p95/p99, DB query/lock times, downstream latency, payload/attachment sizes, workload mix, heap/GC, network, retries, and replica count.

Process:

1. Define the realistic workload mix.
2. Start at low concurrency.
3. Step load up and hold long enough for steady state.
4. Measure throughput, p50/p95/p99, errors, and saturation.
5. Locate the knee point where latency/errors climb rapidly while throughput barely rises.
6. Maintain headroom below the knee point.
7. Repeat with downstream slowdowns/failures and large payloads.
8. Verify recovery after load drops.

Do not load test only `GetStatus` if `CreateShipment` involves transactions and partner calls. Build a production-like mix and test each group to uncover bottlenecks.

## 22. Servlet Thread Metrics

Track current/active/busy worker threads, max/available threads, request throughput, p50/p95/p99 request duration, queue/backlog if exposed by the container, active connections, and rejected requests.

Spring Boot Actuator/Micrometer exposes certain server/HTTP metrics depending on servlet container and version. Do not hardcode metric names without checking the actual registry; inspect the deployed endpoint and dashboards.

### 22.1. When Busy Threads Approach Max

When busy threads stay near max continuously, inspect request latency, `WAITING`/`BLOCKED`/`RUNNABLE` thread states, downstream acquisition/response waits, synchronized bottlenecks, retry storms, and queue growth. A thread dump taken during overload is often more informative than a single utilization percentage.

## 23. Database and Outbound Pool Metrics

Database pool: active/idle/total connections, pending borrowers, acquisition wait/timeouts, query/transaction duration, DB sessions/locks/CPU/slow queries.

Outbound HTTP pool: leased/available/pending connections, lease wait, per-route utilization, connect/TLS/response latency, timeouts/resets/reuse failures.

If servlet busy threads are high while DB active equals max and pending climbs, requests are likely waiting on the DB. If the DB is idle while outbound pending rises, the bottleneck may be an HTTP dependency.

## 24. In-Flight Requests and Queue Age

Counting in-flight requests separates throughput from concurrency. Instrument at a servlet filter or Spring-WS/application boundary:

- Increment when the request enters the measured scope.
- Decrement in a `finally` block when the scope exits.
- Record active count and high-water mark.
- Tag operation class once QName is resolved.
- Track duration and outcome.
- For async flows, hold the measurement until async completion rather than decrementing when the servlet thread releases.

Instrumentation must clean up on exceptions and Faults alike. Queue age is equally important: a 50-task queue may be harmless with a 1 ms wait, yet dangerous if the head task has waited 30 seconds. Track oldest age and remaining deadline.

## 25. Logging and Tracing During Saturation Investigations

Traces/logs can include correlation/trace IDs, operation/QName, verified partner class, request size class, per-boundary durations (parse, auth, service, DB, partner, marshal), timeout/rejection reasons, retry attempts, and pool wait times.

Never log raw SOAP Bodies, UsernameTokens, private data, or attachments to diagnose latency. Use span events/metrics and sampled traces; avoid shipment IDs as metric labels due to high cardinality.

## 26. Load Testing and Overload Testing

Gatling, JMeter, or k6 can generate SOAP HTTP POST traffic. Tests send contract-compliant Envelopes and measure client latency alongside server saturation.

| Scenario | Goal |
| --- | --- |
| Constant arrival rate | Sustained throughput |
| Ramp-up concurrency | Find saturation knee |
| Burst traffic | Queue/admission behavior |
| Slow DB | DB pool waits and timeouts |
| Slow partner SOAP | Outbound pool/bulkheads |
| Partner unavailable | Circuit breakers/load shedding |
| Large MTOM | Memory/attachment limits |
| WS-Security signature load | CPU/crypto capacity |
| Multi-partner mix | Fairness/isolation |
| Recovery after overload | Backlog draining/recovery |

### 26.1. Open Model vs. Closed Model

A closed model uses fixed virtual users where each sends the next request after receiving a response; when the server slows, arrival rate drops automatically. An open model controls arrival rate independently; when the server slows, in-flight requests/queues grow unless admission control intervenes. Closed models can mask overload by throttling offered load. Match the model to production traffic.

## 27. SLOs and Headroom

Illustrative SLOs: 99% of status requests under 300 ms; 99% of creates under 1.5 seconds; overload rejections within agreed bounds under normal traffic; never exceeding DB/global partner budgets; a slow partner never halts status reads.

These are not universal defaults. Derive SLOs from business contracts, client timeouts, partner SLAs, and empirical data. Headroom must cover bursts, rolling deployments, and single-replica loss. Test nominal, peak forecast, and N-1/partner degradation scenarios.

## 28. Graceful Shutdown and Rolling Deployments

When an instance stops:

1. Fail readiness checks to stop receiving new traffic.
2. Allow load balancers to stop routing requests per propagation behavior.
3. Let in-flight requests complete within the graceful shutdown window.
4. Cancel/terminate work exceeding deadlines per policy.
5. Close outbound HTTP and DB pools.
6. Flush essential telemetry.
7. Do not hang shutdown indefinitely on stuck downstream calls.

Align grace periods with request deadlines and orchestrator termination grace periods. If a pod is killed before returning a response, the client sees an unknown outcome; idempotency remains vital for commands.

## 29. Overload Responses and SOAP Fault Policy

Rejections at a gateway/connector may return HTTP 429/503. If a request reaches Spring-WS and policy calls for a Fault, use an explicit contract:

- SOAP Sender/Client for requests the caller must fix.
- SOAP Receiver/Server or application-defined details for temporary overload per policy.
- Fault details with codes like `SERVICE_OVERLOADED`, `DEPENDENCY_BUSY`, or `RETRY_LATER` if published in the contract.
- Correlation ID and appropriate retry/backoff guidance.
- Never expose stack traces, thread names, pool sizes, or topology.

Test both HTTP-level rejections and SOAP-level overload responses. Avoid infinite retries or turning overload into fake business successes.

## 30. Step-by-Step Initial Limit Selection

1. Determine the global database connection budget and divide across max replicas, keeping a reserve.
2. Determine per-partner concurrency quotas and total outbound connection budgets.
3. Measure active service times and latency distributions by operation.
4. Estimate concurrency via Little's Law for target throughput.
5. Compare against CPU/DB/partner limits to set per-boundary caps.
6. Size servlet threads to handle the workload mix without overloading downstreams.
7. Configure short bounded queues, queue wait timeouts, and rejection policies.
8. Align connect/lease/read/total deadlines consistently.
9. Load test and increase capacity incrementally while preserving headroom.
10. Verify autoscaling cannot breach global DB/partner budgets.

There is no universal `maxThreads = DB pool × N` formula for every SOAP service. Sizing requires measured workloads, blocking times, and dependency graphs.

## 31. Common Anti-Patterns

- **Raising `maxThreads` to fix every latency spike:** pushes overload onto DB/partners. Locate the bottleneck first.
- **Unbounded queues:** backlog and heap grow uncontrollably. Use bounded queues/deadlines.
- **Arbitrary per-service pool numbers:** breaches global resource budgets. Sum limits across all replicas.
- **One HTTP pool for all partners:** a slow dependency starves others. Use per-route limits/bulkheads.
- **Holding transactions during partner calls:** pins DB connections/locks across network waits. Shorten transactions.
- **Timeouts larger than client deadlines:** server keeps working after the client gave up. Propagate deadlines/cancellation.
- **Async with an unbounded executor:** shifts exhaustion to another layer. Use bounded workers.
- **Watching only CPU:** misses I/O thread starvation. Monitor pools and thread dumps.
- **Treating `maxConnections` as max requests:** wrong due to keep-alive/HTTP2 multiplexing. Measure request concurrency separately.
- **Retry storms during overload:** lengthen queues further. Use backoff/jitter/budgets/idempotency.
- **Quotas keyed on untrusted caller data:** tenants spoof quotas. Key on verified identity.
- **Decrementing in-flight counts before async completion:** produces artificially low metrics. Track full lifecycle.

## 32. Implementation and Operations Workflow

1. Map the request path from connector to `MessageDispatcherServlet`, endpoints, services, and dependencies.
2. Classify workloads by operation, payload size, and dependency demand.
3. Measure throughput, latency, active threads, in-flight counts, and DB/outbound pool utilization.
4. Estimate average concurrency with Little's Law; check p95/p99 and peaks.
5. Establish global DB/partner budgets across all replicas.
6. Configure connector threads, connections, and accept/backlog per the actual container.
7. Configure bounded DB pools and connection/query timeouts.
8. Configure outbound HTTP pool total and per-route limits.
9. Add admission control/bulkheads at the right boundaries.
10. Set queue size/age limits, deadlines, load shedding, and retry contracts.
11. Bound XML, MTOM, and crypto workloads.
12. Load test sustained, burst, slow dependency, and recovery scenarios.
13. Build dashboards and alerts for saturation, pending borrowers, p95/p99, and rejections.
14. Verify autoscaling, graceful shutdown, and rolling deployments.
15. Review limits whenever traffic mix or partner SLAs change.

## 33. Hands-On Exercises

### Exercise 1 — Calculating Concurrency
A service receives 80 requests/second with an average latency of 400 ms. Use Little's Law to compute average in-flight requests. Suppose partner latency climbs to 2 seconds and most requests wait on that partner; recalculate.

### Exercise 2 — Reading Tomcat Metrics
Configure max threads 100, max connections 400, accept count 50. Ramp load and observe busy threads, active connections, duration, and rejections. Explain why connections can exceed busy threads.

### Exercise 3 — DB Pool Exhaustion
Set a Hikari pool to 10 connections and run 50 concurrent create requests. Measure acquisition waits/timeouts. Slow down the query and identify which servlet threads are being held.

### Exercise 4 — Partner Bulkhead
Create two mock SOAP partners: Partner A delays 5 seconds, Partner B responds in 50 ms. Compare a shared pool against per-partner limits. Prove Partner A does not starve Partner B's connections.

### Exercise 5 — Admission Control
Add a semaphore limiting in-flight document uploads to 20. Send a burst of 100 requests; verify accepted/rejected counts, queue wait, memory, and permit release on exceptions.

### Exercise 6 — Timeout Hierarchy
Set client deadline 4 seconds, outbound connect 1 second, response 2 seconds, and DB acquire 500 ms. Simulate a slow partner and verify responses stay within budget.

### Exercise 7 — Load Shedding and Retries
Have the service return overload 503 at capacity. Use clients with jitter/bounded retries. Compare against immediate retries and measure recovery.

### Exercise 8 — Large MTOM
Send attachments across varying sizes and concurrencies. Measure heap, temp storage, CPU, in-flight counts, and rejection policy. Define dedicated upload limits.

### Exercise 9 — Graceful Shutdown
While requests are waiting on a partner, mark the instance not-ready and trigger shutdown. Verify request completion/cancellation, client behavior, and command idempotency.

### Exercise 10 — Capacity Report
Produce a per-operation report: target RPS, p95/p99, servlet threads, DB pool demand, outbound per-partner limits, peak in-flight, headroom, and failure-mode results.

## 34. Pre-Production Checklist

- [ ] Distinguished TCP connections, HTTP requests, servlet threads, async workers, and in-flight requests.
- [ ] Documented request paths and per-operation resource demands.
- [ ] Collected throughput/latency measurements and Little's Law estimates with clear boundaries.
- [ ] Servlet connector max threads/connections/accept queue aligned with actual container/version.
- [ ] Not treating `maxConnections` as request concurrency limit.
- [ ] Application executor queues bounded with explicit rejection policies.
- [ ] Total DB pool across all replicas fits inside database budget with reserve.
- [ ] Transactions do not hold DB connections across unnecessary outbound calls.
- [ ] Outbound HTTP pools enforce total/per-route limits and lease timeouts.
- [ ] Partner failures isolated via bulkheads/circuit breakers where needed.
- [ ] Admission control uses verified identity for per-partner quotas.
- [ ] In-flight requests and queue age track full lifecycle accurately.
- [ ] Read/connect/lease/DB/total deadlines aligned consistently.
- [ ] Overload responses/Faults and `Retry-After` adhere to contract.
- [ ] Client retries use backoff/jitter/budgets; commands enforce idempotency.
- [ ] Async workers bounded with context propagation and cleanup tested.
- [ ] XML/MTOM/crypto workloads have size and concurrency limits.
- [ ] Metrics track busy threads, pool active/idle/pending, latency, and rejections.
- [ ] Logs/traces omit SOAP credentials and PII.
- [ ] Load tests cover sustained, burst, slow dependency, recovery, and N-1 scenarios.
- [ ] Open/closed workload model matches real traffic.
- [ ] Autoscaling cannot exceed global DB/partner budgets.
- [ ] Graceful shutdown aligns with request deadlines.
- [ ] Dashboards/alerts and runbooks exist for thread starvation, pool exhaustion, and overload.

## 35. References

- [Spring Boot — Web Server Configuration](https://docs.spring.io/spring-boot/reference/web/servlet.html): embedded servlet web server and container integration.
- [Apache Tomcat — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): maxThreads, maxConnections, acceptCount, and connector behavior.
- [Spring Web Services — Reference](https://docs.spring.io/spring-ws/reference/): MessageDispatcherServlet, endpoints, transports, and message processing.
- [Spring Web Services — WebServiceTemplate Javadoc](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/client/core/WebServiceTemplate.html): SOAP client invocation lifecycle.
- [HikariCP — Configuration](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby): pool sizing, connection timeouts, and lifecycle.
- [Micrometer — JVM Metrics](https://docs.micrometer.io/micrometer/reference/reference/jvm.html): JVM, thread, and memory instrumentation.
- [Micrometer — Metrics](https://docs.micrometer.io/micrometer/reference/reference/metrics.html): instrumentation patterns; verify meters per app/container.
- [OpenTelemetry — Java Instrumentation](https://opentelemetry.io/docs/zero-code/java/): traces and metrics for JVM applications.
- [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/): load shedding, queueing, and graceful degradation.
- [Google SRE Book — Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/): overload amplification, retries, and dependency failures.
- [Little — A Proof for the Queuing Formula L = λW](https://doi.org/10.1287/opre.9.3.383): foundation of Little's Law.
- [Resilience4j — Bulkhead](https://resilience4j.readme.io/docs/bulkhead): concurrent call limits and isolation.
- [Resilience4j — CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker): circuit breaker states and behavior.

Property and metric names vary across Spring Boot, servlet container, Micrometer, and datasource versions. Verify against your exact deployed versions; numerical configs in this lesson are examples, not fixed capacity recommendations.

## 36. Summary

**Limiting servlet threads, connections, and in-flight requests is an end-to-end capacity discipline.** `maxThreads` only bounds how many container workers run concurrently; `maxConnections` does not equal concurrent SOAP requests; DB pools and outbound HTTP pools govern separate dependencies. A synchronous request can pin a servlet thread while waiting on a DB or partner, meaning low CPU can still accompany thread starvation.

Use **Little's Law** to estimate average concurrency from throughput and latency, while basing final sizing on workload mix, p95/p99, CPU, DB/partner quotas, queue age, bursts, and failure modes. Bounded pools, short queues, admission control, bulkheads, timeout hierarchies, and load shedding let the system reject work gracefully before resources run dry. Async does not invent free capacity; it shifts work onto another executor that must still be bounded.

For **SPRING_WEB_SERVICES**, load test end-to-end from `MessageDispatcherServlet` through endpoints/services to databases and outbound SOAP partners. Monitor busy threads, in-flight requests, pool acquisition waits, queue age, and latency; validate autoscaling, retries, and graceful shutdown against the total cluster budget. When capacity is measured, limits are justified, and overload responses honor the contract, a SOAP service sustains performance and resilience under real-world traffic.
