# Experimenting with an overloaded service with and without leasing

When multiple clients send requests simultaneously, an RSocket service can receive more work than it can process. Queues grow, response times lengthen, error counts climb, and resources such as threads, connection pools, or memory can become overcommitted. RSocket provides **Leasing** so a responder can grant a request quota to a requester for a time period. As a result, the requester can throttle how many new interactions are started on the connection.

This lesson constructs an experiment with the same input load in two modes: leasing disabled and leasing enabled. We observe requests admitted by the server, rejected requests, in-flight requests, wait time, and throughput. The goal is to understand how leasing protects a service at the request-admission step, while recognizing its limitations when the system has many connections or long-running requests.

After this lesson, you can:

- Explain overload phenomena and why stream-level backpressure alone is insufficient to limit new requests.
- Describe the LEASE frame, TTL, granted request count, and the leasing flag in SETUP.
- Configure RSocket Java and Spring RSocketRequester to use leasing.
- Design load experiments with and without leasing using the same workload.
- Read throughput, latency, in-flight, pending, and rejected metrics.
- Combine leasing with concurrency limits, bounded queues, and application-layer protections.

## 1. How does service overload happen?

Suppose a service can process an average of 120 requests per second. If clients send 200 requests per second over an extended period, more requests arrive than complete. The surplus accumulates in queues or gets rejected.

Notation:

- λ: incoming request rate, measured in requests/second.
- μ: average processing capacity, measured in requests/second.
- L: average number of requests waiting or processing.
- W: average time a request spends in the system.

As λ approaches or exceeds μ, latency and queues can spike rapidly. If the system does not bound queues, rising load can drive up memory usage and slow down even requests that would otherwise succeed.

~~~mermaid
flowchart LR
    A[Client requests] --> B[Network connection]
    B --> C[Request admission]
    C --> D[Work queue]
    D --> E[Service workers]
    E --> F[Response]
    D --> G[Queue grows]
    G --> H[Timeout / rejection / resource pressure]
~~~

RSocket supports multiplexing many interactions over one connection. That reduces connection-establishment overhead, yet also means a single connection can initiate many concurrent requests. Multiplexing itself imposes no business limit on the number of new requests.

### Example of load exceeding capacity

Suppose a handler takes about 100 ms to process each request and has 12 concurrent processing slots. Theoretical capacity is approximately:

\[
\mu \approx \frac{12}{0.1} = 120 \text{ requests/second}
\]

If the client sends 200 requests/second, roughly 20 requests on average need processing simultaneously. With a 12-slot limit, requests beyond the limit must wait or be rejected.

These numbers are only a model for designing the experiment. Real capacity also depends on CPU, database, network, uneven processing durations, and serialization/deserialization overhead.

## 2. Without leasing: requests are sent right after SETUP

Leasing is an optional RSocket feature. If leasing is disabled, after the connection is established, the requester can start interactions without waiting for a LEASE frame.

Interaction-initiating request types include:

- REQUEST_RESPONSE
- REQUEST_FNF (fire-and-forget)
- REQUEST_STREAM
- REQUEST_CHANNEL

Without leasing, the client is still subject to other limits such as stream backpressure, connection limits, timeouts, and application policies. However, the protocol imposes no time-window quota on how many new interactions are initiated.

Example client creating a default RSocketRequester:

~~~java
RSocketRequester requester = RSocketRequester.builder()
    .tcp("localhost", 7000);
~~~

In this default configuration, the builder does not request leasing. When requests arrive, the requester can send interactions as soon as the connection is established.

### Why doesn't backpressure completely solve overload?

Reactive Streams backpressure regulates the number of items in a single publisher. For request-stream, the requester uses demand to signal how many response payloads it is ready to receive. RSocket translates demand into REQUEST_N.

This mechanism controls **the number of response items in a stream**. It is not a quota for the total number of new interactions a client can open.

For example:

- One REQUEST_STREAM opens one interaction and can produce thousands of response items.
- Many independent REQUEST_RESPONSE calls can be opened concurrently on the same connection.
- A REQUEST_FNF has no response yet still consumes server work.
- Many clients can open long-lived streams simultaneously.

Therefore, distinguish:

| Mechanism | What does it throttle? | Scope |
|---|---|---|
| REQUEST_N / backpressure | Number of response items the requester is ready to receive | One stream |
| Leasing | Number of new interactions the requester is allowed to initiate within a validity window | One connection |
| Application concurrency limit | Number of jobs executing simultaneously | Handler or service |
| Per-user/tenant rate limit | Request rate of a business subject | User or tenant |
| Queue limit | Number of jobs waiting to be processed | Admission component |

Without leasing, the service must rely on concurrency limits, bounded queues, rate limits, bulkheads, and rejection policies to protect resources.

## 3. How does leasing work?

**Leasing** is a mechanism for granting permission to initiate requests over a period of time. The responder sends a LEASE frame to the requester containing:

- **Time-To-Live (TTL):** duration the lease remains valid, in milliseconds.
- **Number of Requests:** maximum number of new interactions the requester is allowed to send within that duration.
- **Optional metadata:** extra context if the application needs it.

The LEASE frame uses stream ID 0 because it applies at the connection level. The requester must respect the quota: never send more requests than granted within the TTL.

~~~mermaid
sequenceDiagram
    participant C as Requester
    participant S as Responder
    C->>S: SETUP (L flag set: leasing supported)
    S-->>C: LEASE (TTL = 1 second, 50 requests)
    loop Within lease validity
        C->>S: REQUEST_RESPONSE / REQUEST_STREAM / REQUEST_FNF
        S-->>C: PAYLOAD or process request
    end
    Note over C: Requests exhausted or lease expired
    C->>S: Wait for new lease before next request
    S-->>C: New LEASE
~~~

The L flag in SETUP indicates the requester is ready to comply with leasing. If a connection uses leasing, each side must wait for a lease from the corresponding peer before initiating requests in that direction. In a client-calling-server scenario, the server grants leases to the client.

The latest LEASE frame replaces the previous lease value. Do not carry over remaining requests from an old lease into a new lease. If the responder receives a request exceeding the lease it issued, the protocol specifies that the responder rejects the interaction with ERROR[REJECTED].

### Which requests does leasing apply to?

The quota counts initiated interactions, not response payloads inside a stream:

| Request type | Quota accounting |
|---|---|
| REQUEST_RESPONSE | Each initiated interaction counts as one request |
| REQUEST_FNF | Each initiated interaction counts as one request |
| REQUEST_STREAM | One request for the entire stream, not counting individual response items |
| REQUEST_CHANNEL | One request when opening the channel; subsequent payloads belong to that interaction |

This is critical when a service has many long-lived streams. A request-stream can hold resources for minutes while consuming only one quota unit upon initiation. Thus, leasing does not replace limits on active stream count or stream lifetime.

### Who creates leases?

The protocol does not automatically compute server processing capacity. The responder application must decide TTL and granted request count, then supply leases to the RSocket implementation to send.

This means leasing is a protocol-layer quota enforcement mechanism; quota calculation logic still must rely on service health, connection count, tenants, and resource capacity.

## 4. Enabling leasing with RSocket Java

In RSocket Java, leasing is not enabled by default. Both server and requester must configure this feature.

### Configuring the responder to grant leases

RSocketServer accepts a LeaseSender via LeaseSpec.sender. Example granting five requests per 100 ms cycle, with a 150 ms TTL:

~~~java
RSocketServer server = RSocketServer.create(acceptor)
    .lease(spec -> spec.sender(() ->
        Flux.interval(
                Duration.ZERO,
                Duration.ofMillis(100)
            )
            .map(tick ->
                Lease.create(
                    Duration.ofMillis(150),
                    5
                )
            )
    ))
    .bind(TcpServerTransport.create("localhost", 7000))
    .block();
~~~

In this example:

- Flux.interval emits one lease immediately upon subscription, then emits a new lease every 100 ms.
- Each lease allows at most five interactions.
- A 150 ms TTL keeps the lease valid briefly if the next emission is slightly delayed.
- When a new LEASE frame arrives, the previous lease value is replaced.

acceptor is a SocketAcceptor configured to handle requests. In a Spring application, you can create a responder from RSocketMessageHandler and pass it to RSocketServer. For a Spring Boot-managed server, leasing must be configured at the corresponding RSocket server/connection creation layer; configuring only the client is not enough for the server to emit leases.

The example above illustrates a fixed policy. Real systems should compute quotas based on current capacity and allocate budgets per connection.

### Configuring the requester to honor leases

The requester must enable leasing to send the L flag in SETUP and track granted quotas:

~~~java
RSocketRequester requester = RSocketRequester.builder()
    .rsocketConnector(connector ->
        connector.lease(spec ->
            spec.maxPendingRequests(512)
        )
    )
    .tcp("localhost", 7000);
~~~

maxPendingRequests(512) bounds how many requests can wait for a lease on the requester side. It is not the number of requests granted by the server in each lease.

In RSocket Java 1.1.x, the default size of the lease-wait queue is 256. Setting it to 0 causes requests to terminate immediately if no lease is available. Choose a limit based on client waiting tolerance and memory.

### Both sides must enable leasing consistently

| Server | Client | Outcome |
|---|---|---|
| Leasing disabled | Leasing disabled | Requests are sent after SETUP, with no LEASE quota |
| Leasing enabled and emitting LEASE | Leasing enabled | Client obeys TTL and granted request count |
| Leasing enabled | Client does not request leasing | Client does not follow the leasing workflow as configured by contract |
| Leasing unsupported | Client requests leasing | Server may reject SETUP because it does not support the requested configuration |

Do not enable leasing on only one side and assume requests are already throttled.

## 5. Integrating with Spring RSocketRequester

Spring RSocketRequester offers a fluent API for request-response, request-stream, and other interactions. The builder provides an rsocketConnector callback to configure the underlying RSocketConnector.

Example requester with leasing enabled:

~~~java
RSocketRequester leasedRequester =
    RSocketRequester.builder()
        .rsocketConnector(connector ->
            connector.lease(spec ->
                spec.maxPendingRequests(512)
            )
        )
        .tcp("localhost", 7000);
~~~

Requester without leasing:

~~~java
RSocketRequester unleasedRequester =
    RSocketRequester.builder()
        .tcp("localhost", 7000);
~~~

The Spring handler can remain unchanged:

~~~java
@Controller
public class WorkController {

    private final WorkService workService;

    public WorkController(WorkService workService) {
        this.workService = workService;
    }

    @MessageMapping("work.simulate")
    public Mono<WorkResult> simulate(WorkRequest request) {
        return workService.process(request);
    }
}
~~~

Leasing is a connection-level feature. It requires no changes to routes or handler return types. The same handler can be tested in both modes by changing requester and server configuration.

## 6. Building a service to simulate overload

For a repeatable experiment, create a handler with relatively steady processing duration and a cap on concurrent jobs.

For instance, a service with 12 concurrent processing slots where each request takes about 100 ms. If no slot is free, the handler rejects the request to simulate overload:

~~~java
@Service
public class WorkService {

    private final Semaphore slots = new Semaphore(12);
    private final AtomicInteger inFlight = new AtomicInteger();
    private final LongAdder rejected = new LongAdder();

    public Mono<WorkResult> process(WorkRequest request) {
        return Mono.defer(() -> {
            if (!slots.tryAcquire()) {
                rejected.increment();
                return Mono.error(
                    new RejectedExecutionException(
                        "Service capacity reached"
                    )
                );
            }

            int active = inFlight.incrementAndGet();

            return Mono.delay(Duration.ofMillis(100))
                .map(ignored ->
                    new WorkResult(request.id(), "OK", active)
                )
                .doFinally(signal -> {
                    inFlight.decrementAndGet();
                    slots.release();
                });
        });
    }
}
~~~

Semaphore.tryAcquire does not wait for a slot. If the service already has 12 running jobs, new requests receive an error immediately. In a real system, the simulation can be replaced by a database, downstream API, or CPU task with deterministic processing time.

doFinally decrements the counter and returns the slot when the publisher completes, errors, or is canceled. As a result, slots are not leaked when clients cancel requests.

Measurements to collect:

- inFlight: number of executing requests.
- rejected: number of requests rejected because slots ran out.
- completed: number of successfully completed requests.
- latency: processing time and client wait time.
- pending: number of requests waiting for a lease on the requester.

## 7. Generating an identical workload for both runs

Use the same load stream for a fair comparison. For example, generate 500 requests, emitting a new request every 5 ms, equivalent to an injection rate of roughly 200 requests/second over 2.5 seconds.

~~~java
Flux<LoadOutcome> runLoad(RSocketRequester requester) {
    return Flux.interval(Duration.ofMillis(5))
        .take(500)
        .flatMap(id ->
            requester
                .route("work.simulate")
                .data(new WorkRequest(id))
                .retrieveMono(WorkResult.class)
                .map(result -> LoadOutcome.success(id, result))
                .onErrorResume(error ->
                    Mono.just(LoadOutcome.failure(id, error))
                ),
            500
        );
}
~~~

Concurrency of 500 lets the workload generate enough requests to observe differences. In leasing mode, requests without quota yet may wait at the requester. In non-leasing mode, requests are sent immediately and the handler may reject them when slots run out.

Run the same workload with both requesters:

~~~java
Flux<LoadOutcome> baseline =
    runLoad(unleasedRequester);

Flux<LoadOutcome> withLease =
    runLoad(leasedRequester);
~~~

Run each pass separately so the two workloads do not compete for resources simultaneously. Keep payload, request count, emission interval, server, processing duration, and server concurrency limit identical.

## 8. Experiment without leasing

In the first pass:

- Server does not configure RSocketServer.lease(...).
- Client does not configure RSocketConnector.lease(...).
- Workload emits 500 requests at 200 requests/second.
- Each request needs about 100 ms to process.
- Server has at most 12 concurrent slots.

The model's theoretical throughput is roughly 120 requests/second. An input load of 200 requests/second exceeds capacity, so you can observe:

1. Many requests arrive at the server within a short window.
2. inFlight quickly reaches 12.
3. Subsequent requests are rejected because no slots remain.
4. Error rate rises and the client receives failed outcomes.
5. If slot limits were removed and replaced with an unbounded queue, latency and memory could grow over time.

Without leasing does not mean RSocket lacks backpressure. Streams still obey Reactive Streams demand. What is missing is a quota at the step of initiating new interactions.

## 9. Experiment with leasing

In the second pass, keep the same server handler and workload but enable leasing:

- Server issues five requests per lease.
- Each lease has a 150 ms TTL.
- A new lease is issued every 100 ms.
- Client enables leasing and allows up to 512 requests waiting for a lease.

Granted quota corresponds to roughly 50 new requests per second when leases are issued steadily. The requester must wait when out of quota instead of sending all requests to the server at once.

Under these simulation conditions, roughly five requests start every 100 ms on average. With 100 ms processing time, executing requests usually stay below the 12-slot limit. Requests in the client queue are sent gradually as new quota arrives.

Expected outcomes:

- Server-side rejected requests drop sharply.
- inFlight is lower and steadier.
- Client-side request latency rises due to waiting for quota.
- The pending queue at the requester grows while workload arrives faster than quota.
- Total completion time for all 500 requests is longer because the server admits requests by quota.

Leasing does not eliminate the workload's 200 requests/second demand. It shifts part of the wait time to the requester and helps the responder admit requests within its granted budget.

## 10. Reading and comparing results

Record metrics from each pass over the same measurement window:

| Metric | Without leasing | With leasing |
|---|---|---|
| Offered request rate | Driven by workload | Driven by workload |
| Accepted request rate | Can exceed instantaneous capacity | Bounded by lease |
| Server rejected | Can be high under overload | Usually drops if quota is appropriate |
| Max in-flight | Easily hits service limit | Usually steadier if quota and concurrency align |
| Client pending | Little protocol-level quota waiting | Can rise due to waiting for leases |
| End-to-end latency | Can be high due to reject/retry or queueing | Rises from waiting for quota yet more predictable |
| Completion time | Can be short for successful requests yet many errors | Can be longer due to controlled admission |

Do not conclude that leasing always lowers latency. Under an over-capacity workload, leasing can increase client wait time while reducing server-side errors and server-side latency. Inspect successful latency, overall latency, and completion rate together.

With the 12-slot and 100 ms-per-request example, theoretical capacity is about 120 requests/second. Granting around 50 requests/second leaves headroom for variance and other work. Actual numbers may vary due to lease emission timing, network latency, and scheduler execution.

### Results table to record

| Metric | Without lease | With lease |
|---|---:|---:|
| Total requests generated | 500 | 500 |
| Successful requests | Measure in practice | Measure in practice |
| Server-rejected requests | Measure in practice | Measure in practice |
| Peak client pending requests | N/A or measure app queue | Measure in practice |
| Peak server in-flight | Measure in practice | Measure in practice |
| p50 latency | Measure in practice | Measure in practice |
| p95 latency | Measure in practice | Measure in practice |
| p99 latency | Measure in practice | Measure in practice |
| Total completion time | Measure in practice | Measure in practice |

Never enter estimated numbers into an experiment report. Record configuration, library versions, connection counts, and measured values so others can reproduce the run.

## 11. Leasing is not a concurrency limit

Leasing controls new requests within a TTL. It does not directly limit running requests or open streams.

For example, the server grants 100 requests in one second. The requester can consume that quota in a short burst. If each request takes several seconds, many requests may still be running when the next quota is granted.

Therefore, combine:

- **Leasing:** limits new initiated interactions.
- **Concurrency limit:** limits executing jobs.
- **Bounded queue:** limits waiting jobs.
- **Timeout/deadline:** limits how long one request holds resources.
- **Bulkhead:** isolates budgets across dependencies or business groups.
- **Circuit breaker:** temporarily stops calling failing or overloaded dependencies.

If the interaction is request-stream or request-channel, also add active stream count limits and backpressure policies for response items.

### Quota must be calculated across total connections

A lease is a per-connection quota. If the server grants 50 requests/second per connection and has 100 connections, the total budget can reach 5,000 requests/second.

Do not grant the same fixed quota to every connection when server capacity is a global budget. Use a quota allocator that accounts for:

- Total active connections.
- Executing requests.
- Queue depth.
- CPU, memory, and connection pool health.
- User groups or tenants.
- Request priority levels.

Quotas can be lowered when the system is busy and raised again as load drops. Rules must include safety caps to prevent many connections from receiving large quotas simultaneously.

## 12. Lease-wait queue on the requester side

When leasing is enabled, the requester may accept requests from the application while lacking quota and place them into a lease-wait queue, depending on configuration and implementation.

RSocket Java lets you bound waiting requests via:

~~~java
RSocketConnector.create()
    .lease(spec ->
        spec.maxPendingRequests(128)
    );
~~~

If the queue is full, new requests can fail rather than wait indefinitely. Decide clearly whether the application will:

- Return an overload error to the caller.
- Retry after a bounded wait.
- Lower request generation rate.
- Drop older requests if they are replaceable state updates.
- Persist requests in a durable queue if business rules forbid data loss.

Do not raise maxPendingRequests simply to mask an under-provisioned server. Large queues increase wait times, memory usage, and the risk of requests expiring before being sent.

## 13. Additional scenarios to test

After the basic experiment, test the following scenarios:

| Scenario | What to observe |
|---|---|
| Lease TTL expires before new lease | Requester stops sending new requests until valid quota arrives |
| Lease request count exhausted | New requests wait or fail per requester policy |
| New lease arrives before old lease expires | New lease values replace the old lease |
| Requester queue full | New requests are not queued indefinitely |
| Server emits a 0-request lease | Requester has no quota to initiate requests |
| Server lowers quota under high CPU | New request rate drops per new lease |
| Multiple connections | Total quota does not exceed server-wide budget |
| Long-running request-stream | One initiation consumes quota while stream still holds resources |
| Client no longer needs data | CANCEL frees the stream and work can stop |
| Server does not support leasing | Client requesting leasing receives an appropriate setup outcome, not assuming connection is ready |

Also test requests being rejected with ERROR[REJECTED]. This is a responder-side safeguard when requests arrive without lease permission.

## 14. Common misconceptions

| Misconception | Reality |
|---|---|
| Enabling leasing makes the server compute quotas automatically | The responder application must create and emit Leases |
| A 100-request lease means 100 requests/second | Only if TTL is set to one second; quota is request count within TTL |
| A new lease adds to the old quota | The latest LEASE frame replaces the previous lease value |
| Leases limit Flux response count | Leases count initiated interactions; response items are regulated by demand |
| Having leases removes the need for concurrency limits | Requests can be initiated in bursts and run long |
| Quota on one connection is server-wide quota | Each connection has its own lease; a global budget allocator is needed |
| The bigger the client queue, the better | Large queues can raise latency, memory usage, and expired requests |
| No leasing means no backpressure | Stream backpressure still works; only new-request quotas are absent |

## 15. Procedure for deploying leasing in a real service

1. Measure the service's safe processing capacity with a representative workload.
2. Define the global request budget and per-connection/tenant budgets.
3. Choose TTL and requests per lease based on latency, bursts, and processing capacity.
4. Enable leasing on requester and responder; verify SETUP carries the L flag and the server emits LEASE.
5. Bound the client's lease-wait queue.
6. Maintain concurrency, queue, and timeout limits on the server.
7. Monitor issued leases, used requests, pending, rejected, and latency.
8. Load-test with multiple connections and multiple interaction types, not only request-response.
9. Tune quotas from metrics and re-verify when dependency capacity changes.

Leasing is a useful admission control tool for RSocket when a server needs to throttle new interactions from peers. Combined with concurrency limits, bounded queues, and proper metrics, the service can respond in a controlled manner to rising load instead of letting requests pile onto server resources.

## Takeaways

- Without leasing: the requester can initiate requests after SETUP with no time-window quota.
- With leasing: the responder grants request count and TTL via LEASE frames; the requester must obey.
- The L flag in SETUP indicates the requester will use leasing.
- LEASE applies to all interaction types; a request-stream consumes one quota unit when opened.
- The latest LEASE frame replaces the previous lease.
- maxPendingRequests bounds the requester's lease-wait queue, not server-granted quota.
- Leasing limits new requests, while backpressure regulates response items inside a stream.
- Concurrency limits, queues, timeouts, and global quotas across multiple connections are still required.

## References

- [RSocket Protocol — LEASE frame and Lease Semantics](https://rsocket.io/about/protocol/)
- [RSocket Java — RSocketServer 1.1.5](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketServer.html)
- [RSocket Java — RSocketConnector 1.1.5](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketConnector.html)
- [RSocket Java — LeaseSpec 1.1.5](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/LeaseSpec.html)
- [RSocket Java — Lease 1.1.5](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/lease/Lease.html)
- [Spring Framework — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
