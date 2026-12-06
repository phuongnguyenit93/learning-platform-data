# Measuring Latency by Layer: Transport, XML, Security, and Business Logic

A 1.8-second SOAP call does not tell you where to fix it. That time could be spent in the HTTP connection queue, DNS/TLS, XML serialization, XSD parsing and validation, JAXB marshalling/unmarshalling, WS-Security signature verification, waiting on a database, or business processing. If you only measure the total duration of `WebServiceTemplate.marshalSendAndReceive`, the operations team knows the request is slow, but does not know which layer is causing the slowdown and which layer is merely waiting on another.

The solution is to **measure layer by layer and correlate those measurements into the same trace**. Start with total latency from the caller's perspective; then break down time across client transport, server transport, XML processing, security, and business logic; and finally cross-reference with queues, connection pools, CPU, GC, and errors. Measurements should use a monotonic clock for durations, histograms for distributions, tags with controlled cardinality, and trace context to link spans across multiple services.

This lesson belongs to the **Performance and Operations** chapter of the **SPRING_WEB_SERVICES** module. The module covers contract-first SOAP development with Spring Web Services, XSD/WSDL design, JAXB mapping, endpoints, and SOAP clients; handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and enterprise integration testing. This lesson focuses on how to measure and diagnose latency across the transport, XML, security, and business layers so that optimizations are backed by evidence.

## 1. Defining the Exact Latency Being Measured

Before creating metrics, you must define the start and end points:

| Perspective | Start | End | Meaning |
| --- | --- | --- | --- |
| **Caller end-to-end** | Before invoking the SOAP client | Client receives response or exception | Time the caller actually waits |
| **Client transport** | Start sending via message sender | Full response received from transport | Connection, writing request, waiting for server, reading response |
| **Server processing** | Server receives message after transport | Server finishes building response | Server-visible portion of the request lifecycle |
| **Endpoint/business** | Before endpoint handler/domain call | After business result is ready | Business processing time |
| **XML** | Start parse/unmarshal/validate | Completion of each step | Cost of XML representation and validation |
| **Security** | Start security processing | Completion of verify/decrypt/sign/encrypt | Cost of cryptography and policy enforcement |

These figures can be **nested**. For example, client round-trip includes time waiting for the server; server processing in turn contains XML, security, and business logic. Do not sum all span durations together as independent intervals. When building a breakdown, only sum non-overlapping **exclusive** segments, or present parent and child spans separately.

### 1.1. Timeline of a SOAP Request

~~~mermaid
flowchart LR
    A["Caller starts"] --> B["Client marshal"]
    B --> C["Pool / connect / TLS"]
    C --> D["Send request"]
    D --> E["Server receives"]
    E --> F["Parse SOAP / XML"]
    F --> G["WS-Security verify / decrypt"]
    G --> H["XSD validation / unmarshal"]
    H --> I["Endpoint / business / DB"]
    I --> J["Marshal response"]
    J --> K["Sign / encrypt response"]
    K --> L["HTTP write"]
    L --> M["Client reads / unmarshal"]
    M --> N["Caller completes"]
~~~

The diagram shows the conceptual steps; actual order depends on transport, interceptor chain, validation, and security configuration. Some systems validate before or after certain steps; MTOM, streaming, and custom interceptors also change the execution path. Always measure on the real pipeline and document span boundaries clearly.

### 1.2. Latency, Throughput, and Saturation Are Three Distinct Views

- **Latency**: how long a single request takes.
- **Throughput**: number of requests completed per unit of time.
- **Saturation**: a resource nearing its serving capacity, such as worker threads, pool connections, CPU, or queue capacity.

Throughput can increase while p99 degrades because the system begins to queue requests. Conversely, a low p50 does not prove the system is healthy if a rare but critical subset of requests is slow. Always inspect latency alongside traffic, error rate, and resource saturation.

## 2. Choosing Measurement Tools and Telemetry Models

In Java, use `System.nanoTime()` for intervals within the same process. Do not use `System.currentTimeMillis()` to compute durations because wall-clock time can be adjusted by NTP or the operating system. Record calendar timestamps to correlate logs; use a monotonic clock to calculate elapsed time.

### 2.1. Three Complementary Types of Telemetry

| Type | Question Answered | Examples |
| --- | --- | --- |
| **Metric** | Which layer is slowing down over time? | Timer p50/p95/p99, error count, pool active |
| **Trace/span** | Where did a specific request go and where did it wait? | client span → server span → DB span |
| **Log/event** | What happened during this specific call? | SOAP Fault code, timeout class, partner code |

Metrics reveal trends and SLOs; traces locate the path of a specific request; logs explain event details. Attach the same trace ID/correlation ID across them, but avoid logging raw SOAP XML, credentials, tokens, signatures, or customer data into telemetry.

### 2.2. Micrometer Timer for Duration

Micrometer `Timer` is designed to measure short-duration latencies and event frequencies; it records count and total time, and can also export max, percentiles, or histograms depending on registry/configuration. Timer supports recording via `record(Duration)`, `record(Runnable)`, and callable overloads. [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)

Example recording client round-trip time:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.Callable;

public final class TimedOrderClient {
    private final OrderSoapClient delegate;
    private final Timer roundTrip;

    public TimedOrderClient(
            OrderSoapClient delegate,
            MeterRegistry registry) {
        this.delegate = delegate;
        this.roundTrip = Timer.builder("soap.client.roundtrip")
                .description("SOAP client end-to-end duration")
                .tag("operation", "get-order")
                .register(registry);
    }

    public OrderResponse getOrder(OrderRequest request) {
        return roundTrip.record(() -> delegate.getOrder(request));
    }
}
~~~

This is a caller round-trip measurement: it includes marshalling, transport, server processing time, and unmarshalling within the delegate scope. It is not a metric for the HTTP socket or the server alone. Record duration even when the Callable throws an exception; classify errors with a separate metric or a tag with a bounded set of values, and do not put exception messages into tags.

### 2.3. Timer.Sample When Outcome Must Be Attached at Completion

`Timer.Sample` lets you start at the beginning of a flow and choose the Timer at stop time, for example choosing a success/fault/error outcome at the end. Pattern:

~~~java
Timer.Sample sample = Timer.start(registry);
String outcome = "success";
try {
    return invokePartner();
} catch (SoapFaultClientException ex) {
    outcome = "soap_fault";
    throw ex;
} catch (RuntimeException ex) {
    outcome = "error";
    throw ex;
} finally {
    Timer timer = Timer.builder("soap.client.call")
            .tag("operation", "get-order")
            .tag("outcome", outcome)
            .register(registry);
    sample.stop(timer);
}
~~~

Do not attach Fault messages or full exception names to tags; those values create unbounded cardinality and may contain sensitive data. Choose `outcome` from a small normalized enum. Specific exception details needed for diagnostics can be placed in filtered logs or span events.

## 3. Decomposing Transport Latency

Transport latency can consist of multiple phases:

1. Waiting for a connection from the pool.
2. DNS lookup and opening a TCP connection when a new connection is needed.
3. TLS handshake, certificate validation, and hostname verification.
4. Writing request bytes and waiting for response bytes.
5. Reading the response body; this may include server processing and network transit.
6. Closing or returning the connection to the pool.

A reused persistent connection does not pay DNS/TCP/TLS costs on every call. Therefore, do not assume every request incurs a handshake. Distinguish between **pool wait**, **new connection**, **TLS handshake**, and **time to first byte/response read**.

### 3.1. Useful Client-Side Measurements

| Measurement | Interpretation When Increasing |
| --- | --- |
| Pool pending/acquire wait | Pool exhausted, connections held too long, or limit too low |
| New connection rate | Poor reuse, keep-alive being closed, or endpoint changes |
| DNS/TCP connect | DNS or network issues |
| TLS handshake duration/failure | Certificate chain, cipher negotiation, remote load, or full handshake |
| Request write duration | Large payload, socket backpressure, or network congestion |
| Time to first byte | Slow server, queueing, or network path |
| Response read duration | Large response, slow server streaming, or downstream link |
| Client timeout count | Timeout budget too short or saturation present |

Not every `WebServiceMessageSender` exposes all of these phases. Choose an HTTP client/connection manager with appropriate metrics or event instrumentation; when needed, instrument at the transport implementation rather than inferring phases from total `marshalSendAndReceive`.

### 3.2. Connection Pool and Keep-Alive

Monitor at minimum:

- Total connections, leased/active, available/idle, and pending acquisition.
- Max connections across the whole pool and per route/host.
- Connection TTL/idle eviction, reuse rate, and connection churn.
- Connection acquire timeout, connect timeout, and response/read timeout.

A small pool causes queue waits even when the server is idle. An overly large pool can put pressure on partners, file descriptors, TLS contexts, and server concurrency. Tune based on load, host count, connection hold time, and partner quotas; do not raise max pool size just to hide queueing without checking server-side saturation.

### 3.3. Separating Per-Phase Timeouts and Total Deadline

Timeouts must have distinct meanings:

| Timeout | Limit |
| --- | --- |
| Connection request/acquire | Waiting for a connection in the pool |
| Connect | Opening the TCP socket |
| TLS handshake | Completing TLS negotiation (if exposed separately by the client) |
| Response/read | Waiting for response data |
| Application deadline | Entire call including marshal, queue, transport, processing, and parse |

A single request might wait 500 ms in the pool, 1 s to connect, 2 s for the response, and exceed the caller deadline. Establish hierarchical budgets so inner layers stop before or at the overall deadline, leaving headroom for serialization/cleanup. Do not set every timeout to the same arbitrary number; specify clearly which timeout counts toward which budget.

### 3.4. Measuring Server Ingress/Egress

Server-side timing begins when the container/transport receives the message and ends when the message is serialized/written out. It does not include the full network time from the caller. Compare:

- Client round-trip span.
- Server request-processing span.
- Server response-write/transport metrics if available.
- Gateway/proxy duration if the request traverses multiple hops.

The gap between client and server can be network transit, proxy queue, caller pool wait, or time before/after the instrumented region. Do not attribute the gap to "network" until other phases have been ruled out.

## 4. Decomposing XML and JAXB/OXM Overhead

A SOAP Body can consume CPU and allocations across XML parsing, object tree creation, XSD validation, JAXB unmarshalling, payload processing, response marshalling, and byte serialization. The larger the payload or deeper the nested collections, the more pronounced the CPU/memory cost becomes.

### 4.1. XML Phases to Measure Separately

| Phase | Suggested Unit | Related Indicators |
| --- | --- | --- |
| SOAP envelope parse | ms/message | XML bytes, element count |
| XSD validation | ms/message | Schema complexity, validation failures |
| JAXB/OXM unmarshal | ms/message | Payload bytes, object count, allocations |
| Endpoint payload transform/XSLT | ms/message | Input/output bytes, transform errors |
| JAXB/OXM marshal | ms/message | Response object size/collection count |
| XML serialization | ms/message | Output bytes, compression |

Do not instrument individual XML nodes or fields if the overhead is high. Choose boundaries sufficient to pinpoint the costly step and measure under a representative workload.

### 4.2. Payload Size and Time Are Not Always Linear

Doubling the XML payload does not necessarily double latency. Schema validation can be affected by structure; JAXB allocates more objects than raw byte counts suggest; XPath/XSLT may traverse the tree multiple times; GC can spike with allocation rate. Monitor simultaneously:

- Request/response bytes (bucketed if needed).
- Number of items/records in collections.
- Depth and element count if the application can measure them cheaply.
- Parse/validate/marshal duration.
- Allocation rate, GC pauses, and heap occupancy.

Avoid tagging exact payload sizes or per-request IDs. Use histograms/size buckets or sampled logging.

### 4.3. Reducing Cost Through Evidence-Based Optimization

- Use pre-initialized schemas/JAXB contexts and reuse them according to their thread-safety contract; avoid compiling schemas/contexts per request.
- Avoid unmarshalling the same payload multiple times across interceptors.
- Do not serialize and re-parse XML when you can pass an already-available payload/object.
- Use streaming/StAX when payloads are large and the processing model permits; verify attachment/MTOM handling.
- Keep XSLT stylesheets and compiled templates managed under an appropriate lifecycle; measure actual processor and memory usage.
- Only disable XSD validation at runtime when there is an explicit contract/risk decision; validation may be a correctness/security boundary, not mere overhead.

## 5. Measuring WS-Security and Certificate Overhead

WS-Security may perform UsernameToken validation, timestamp checks, signature verification, decryption, signing, and encryption. These steps are typically more CPU-intensive when messages are large, contain many signed references, use complex certificate chains, or rely on heavy asymmetric keys.

### 5.1. Separating Inbound and Outbound Security

| Phase | Component | Suggested Metrics |
| --- | --- | --- |
| Inbound credential processing | UsernameToken/callback/password validation | Duration, reject count |
| Timestamp/replay checks | Clock skew, replay cache/store | Duration, expired/replay count |
| Signature verification | Canonicalization, digest, public-key verify | Duration, signature failure |
| Decryption | Key lookup, private-key operation, XML decrypt | Duration, decrypt failure |
| Outbound signing | Canonicalization, digest, private-key sign | Duration, sign failure |
| Outbound encryption | Key wrapping, content encryption | Duration, encrypt failure |

Do not lump every failure into a single `security.failed` metric if you need to distinguish certificate/trust, signature, timestamp, and decryption issues. Still, tags should only use a bounded error category; certificate subject/serial details belong in controlled logs, not metric tags.

### 5.2. Certificate/Key Lookup and Caching

Latency may reside in:

- Reading keystores or parsing certificate chains.
- Trust path construction and revocation checks (if enabled).
- Looking up key aliases/partner identities.
- Accessing a remote HSM/KMS or signing service.
- Key rotation/cache misses.

Measure cold start separately from steady state. Do not cache trust/revocation decisions beyond policy limits merely to reduce latency. Track key operation duration and HSM/KMS errors separately from JVM cryptographic CPU time.

### 5.3. Security and Performance Must Coexist

Do not drop signature verification, timestamps, replay defenses, encryption, or certificate validation just because they slow down p99. First measure each phase, eliminate repeated lookups, optimize caching within policy, choose appropriate keys/providers, and bound message complexity. Every security policy change must be tested for interoperability and against the threat model.

## 6. Measuring Endpoint and Business Logic

Business time typically comprises several segments: validating business data, authorizing resources, reading/writing databases, calling other services, publishing events, and committing transactions. Wrapping a single timer around the endpoint only tells you total handler duration; to find the root cause, add child spans/timers around key dependencies.

~~~mermaid
flowchart TD
    A["SOAP endpoint span"] --> B["Request mapping / validation"]
    B --> C["Authorization"]
    C --> D["Application service"]
    D --> E["Database query"]
    D --> F["Downstream service"]
    D --> G["Transaction commit"]
    G --> H["Build response"]
~~~

Child spans may overlap if the service makes parallel calls. The wall-clock time of the application service does not equal the sum of dependency durations when they execute concurrently. Traces show parent/child and parallel relationships; exclusive time breakdowns reveal which segment accounts for the remainder.

### 6.1. Useful Business-Layer Timers

| Metric | Purpose |
| --- | --- |
| `soap.server.endpoint` | Total time from endpoint invocation until the handler returns |
| `soap.business.validation` | Business rule validation |
| `soap.business.authorization` | Permission/authorization checks |
| `soap.business.database` | Repository/query or transaction segment timing |
| `soap.business.downstream` | Dependent service call timing |
| `soap.business.transaction` | Commit/rollback duration if measurable at the right boundary |

Do not create a separate timer per order/customer/partner ID. Use bounded tags such as normalized operation, outcome, error category, and dependency name.

### 6.2. Separating Queue Wait from Execution Time

When processing asynchronously or over JMS, total business completion time can include:

- Time the message spent sitting in the queue.
- Time waiting for a consumer/worker.
- Endpoint/business processing time.
- Time to send the reply and for the client to receive it.

Attach an enqueue timestamp or messaging trace context to the message to compute queue age; record a separate execution timer when the consumer starts. For request-response over JMS, measure both caller send-to-reply round-trip and consumer processing. Do not attribute the entire queue delay to endpoint code.

### 6.3. Example: Timing a Dependency

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class TimedOrderRepository {
    private final OrderRepository delegate;
    private final Timer queryTimer;

    public TimedOrderRepository(
            OrderRepository delegate,
            MeterRegistry registry) {
        this.delegate = delegate;
        this.queryTimer = Timer.builder("soap.business.database")
                .description("Database duration for SOAP operations")
                .tag("repository", "order-by-id")
                .register(registry);
    }

    public Order findById(String id) {
        return queryTimer.record(() -> delegate.findById(id));
    }
}
~~~

This is an illustrative wrapper; if the repository returns `Optional<Order>`, `CompletableFuture`, or a reactive publisher, choose an overload/wrapper that measures up to actual completion. Do not stop the timer as soon as a future/publisher is constructed, since actual work has not finished yet.

## 7. Connecting Metrics with Distributed Tracing

Metrics only provide aggregate distributions; traces let you inspect a specific request and see its phases. For SOAP over HTTP, you can propagate W3C Trace Context using `traceparent` and `tracestate` when both sides support it and trust policy allows it. W3C Trace Context defines the headers and format for sharing tracing context across systems over HTTP. [W3C Trace Context](https://www.w3.org/TR/trace-context/)

SOAP can run over HTTP, JMS, or other transports. `traceparent` is an HTTP header; do not assume it will appear inside SOAP Headers or JMS messages automatically. For non-HTTP transports, use the tracing framework's corresponding propagator or a contracted correlation SOAP header; define trust boundaries and validate incoming context.

### 7.1. Recommended Span Model

~~~text
soap.client get-order                 [client span]
  ├─ soap.client.marshal              [internal]
  ├─ http.connection.acquire          [internal]
  ├─ http.client request              [client/transport]
  │    └─ soap.server request         [server span]
  │         ├─ soap.xml.parse
  │         ├─ soap.security.verify
  │         ├─ soap.xml.validate
  │         └─ soap.endpoint get-order
  │              ├─ business.authorize
  │              ├─ db.query
  │              └─ downstream.inventory
  │         ├─ soap.security.sign
  │         └─ soap.response.serialize
  └─ soap.client.unmarshal
~~~

The span names above are a suggested internal convention, not mandatory OpenTelemetry standard names. Do not create spans for every field or XML node; choose actionable spans and avoid spawning excessive spans inside large loops.

### 7.2. Propagation, Sampling, and Privacy

- Generate one trace ID per logical request; each hop creates its own span ID.
- Do not use customer ID/order ID/username as the trace ID.
- Do not treat trace context from the Internet/partners as implicitly trustworthy; restart the trace at the trust boundary according to policy.
- Sampling must retain enough errors and slow requests for investigation while controlling volume.
- Do not place PII, tokens, credentials, or sensitive business data into \`tracestate\`, baggage, or span attributes.
- Do not log entire SOAP Body/WS-Security headers to "improve traceability"; use filtered identifiers and payload hashes when genuinely needed.

W3C explicitly states that trace context must not be used to carry personal information; trace fields are for correlation. [W3C Trace Context — Privacy Considerations](https://www.w3.org/TR/trace-context/#privacy-considerations)

## 8. Histograms, Percentiles, and SLOs

A 120 ms mean can hide a 3-second p99. For partner-facing SOAP services, track latency distributions by operation and outcome:

- **p50**: typical experience.
- **p95**: tail affecting a meaningful share of users.
- **p99**: tail latency; critical for timeouts and batch orchestration.
- **Max**: useful as a signal, though sensitive to outliers and window length.
- **SLO buckets**: proportion of requests completing within specific thresholds.

Micrometer Timers can emit histograms/percentiles depending on the backend. Histograms allow the backend to aggregate buckets; client-side percentiles are usually computed per instance and cannot necessarily be aggregated accurately across replicas. Choose the export mode based on backend capabilities and aggregation needs. [Micrometer Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)

### 8.1. Configuring Histograms and SLOs in Spring Boot

Example configuration for the `soap.client.roundtrip` timer:

~~~yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        soap.client.roundtrip: true
      slo:
        soap.client.roundtrip: 100ms,250ms,500ms,1s,2s
~~~

This is an illustrative configuration; verify the exact prefix/property format for your application's Spring Boot version and backend registry. Spring Boot supports per-meter histogram/percentile/SLO configuration and a metrics endpoint to inspect registered meters. [Spring Boot Actuator — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)

### 8.2. Cardinality Can Become an Operational Incident

Do not put the following values into metric tags:

- Request ID, trace ID, order ID, customer ID.
- Raw endpoint URLs containing variable paths/queries.
- SOAP Fault messages or exception messages.
- Certificate serial/subject if each partner/cert rotation generates unbounded new values.
- Payload QNames from unallowlisted input data.

Prefer `operation=get-order`, `transport=http`, `outcome=soap_fault`, `error_category=signature`. A partner tag should only be used if partner count is bounded and managed. Use traces/logs to locate individual requests.

### 8.3. Defining a Latency SLO with the Right Population

For example: "99% of valid `GetOrder` requests complete under 800 ms over a 30-day window." You must clarify:

- Is it measuring caller end-to-end or server processing?
- Are timeouts, retries, and SOAP Faults included?
- Are health checks/batch polling excluded?
- Is it split per operation or aggregated across all operations?
- Are requests counted per attempt or per logical operation after retries?

Do not exclude all failed requests from the latency denominator if errors/timeouts are part of the caller's experience. You may define separate SLIs for successful latency and availability, but the counting rules must be explicitly published.

## 9. Reading Signals to Locate Bottlenecks

| Observation | Possible Cause | Check Next |
| --- | --- | --- |
| Client p99 rises, server processing stable | Pool wait, proxy/network, client marshal/unmarshal | Pool metrics, client spans, gateway duration |
| Server p99 rises, endpoint/business timer rises | DB, downstream, or lock contention | Child spans, query latency, thread dump |
| XML timer rises with payload bytes | Parse/validation/JAXB/XSLT | Payload size buckets, allocations, schema |
| Security timer rises, high CPU | Signature/canonicalization/encryption | WSS4J phases, key provider, message complexity |
| Security latency rises but CPU is low | Remote HSM/KMS, trust lookup, revocation/OCSP | Dependency span, cache hit/miss |
| Pool pending rises while server is idle | Pool sizing/connection leak/slow read | Leased count, response close, timeout |
| p50 stable but p99 degrades | Tail dependencies, queueing, GC pauses, noisy neighbor | Histograms, trace exemplars, GC/thread metrics |
| Throughput stalls despite low CPU | Blocking I/O, bounded pool, semaphore, downstream quota | Thread dump, pending queue, pool metrics |
| Many timeouts while server timer is low | Caller deadline/pool/connect/network or server work aborted elsewhere | Timeout phase, cancellation, matching trace |
| SOAP Faults rise alongside security time | Cert/token/signature rejection or partner drift | Fault categories, cert expiration, algorithm |

Correlation is not proof of causation. For example, security latency and CPU rising together might be caused by larger payloads rather than slower crypto algorithms; inspect payload size and configuration simultaneously.

## 10. Comparable Load Testing and Benchmarking

Measuring once in an idle environment is not enough to predict production behavior. You need a workload reflecting real request distributions:

1. Choose realistic operations, XML sizes, SOAP version, header/attachment counts, and Fault ratios.
2. Use test certificates/security policies equivalent to production; do not disable security when benchmarking if production enables it.
3. Run a warm-up so JIT, class loading, schema/JAXB initialization, and connection pools stabilize.
4. Ramp concurrency in steps; record throughput, p50/p95/p99, errors, pool pending, CPU, heap/GC, and dependency latency.
5. Maintain steady state long enough for histograms to gather sufficient samples; run soak tests to uncover leaks/cache expiry/certificate refresh issues.
6. Repeat with the same version/configuration/dataset and document the environment.

### 10.1. Workload Matrix

| Workload | Objective |
| --- | --- |
| Small payload, warm connection | Baseline overhead |
| Large payload/nested XML | Parse, validate, allocation |
| Signature + encryption enabled | WS-Security CPU/key cost |
| Cold connections/TLS handshake | Connection establishment |
| Slow downstream database | Business wait propagation |
| High concurrency | Pool saturation/queueing |
| Error/Fault burst | Exception/resolver/logging overhead |
| Long-running soak | Memory leaks, connection leaks, stale cert/cache |

### 10.2. Open-Loop vs. Closed-Loop Load

A closed-loop load generator sends a new request only after the previous one completes; when the server slows down, the generator throttles itself and can mask queueing. An open-loop generator produces an arrival rate independent of completion; it is suited for finding saturation points, though it can quickly build a large backlog. Report the model and queue limits clearly so results are not misinterpreted.

### 10.3. Avoiding Coordinated Omission

If a load generator fails to account for the time when requests should have been sent while it was waiting on responses, percentiles can underestimate tail latency. Choose tools/configurations that handle coordinated omission appropriately. Micrometer describes pause detection/compensation for some histogram implementations; that does not replace proper load generator and workload design. [Micrometer Timers — Pause Detection](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)

## 11. Workflow for Investigating a Slow SOAP Operation

Suppose `GetOrder` p95 jumps from 400 ms to 1.6 seconds:

**Step 1 — Confirm population and recent changes.** Slice latency by operation, bounded partner/transport, outcome, and release version; distinguish a single affected operation from the entire service.

**Step 2 — Compare client/server spans.** If caller latency rose while server did not, inspect connection pool, DNS/TLS, proxy, response read, or client unmarshalling. If server span increased, continue.

**Step 3 — Compare XML and security layers.** Inspect request/response bytes, parse/validation/marshal, and WS-Security verification/signing. Observe CPU/allocations and errors in the same phase.

**Step 4 — Inspect business dependencies.** Open child spans for database, remote APIs, locks, and transactions. Check pool pending/query plans/connection waits rather than looking only at total database timer.

**Step 5 — Check saturation and queues.** Thread pool active/queued, HTTP pool pending, JMS age, CPU throttling, GC pauses, heap, and file descriptors.

**Step 6 — Form a hypothesis and test in a controlled manner.** Change only one variable, run a reproducible workload, compare p95/p99/throughput/errors, and verify correctness/security.

**Step 7 — Verify after deployment.** Compare the same SLIs before/after, check error budget, rollback thresholds, and monitor for at least one representative load cycle.

## 12. Example Metric and Trace Structure

Suggested metric names:

~~~text
soap.client.roundtrip
soap.client.marshal
soap.client.transport.acquire
soap.client.transport.connect
soap.client.transport.response
soap.server.processing
soap.server.xml.parse
soap.server.xml.validation
soap.server.jaxb.unmarshal
soap.server.jaxb.marshal
soap.server.security.verify
soap.server.security.sign
soap.server.endpoint
soap.business.database
soap.business.downstream
soap.server.faults
~~~

Not every layer can necessarily be measured individually from a default Spring-WS interceptor. Some phases sit deep inside the HTTP client, XML provider, or WSS4J; instrument via the appropriate extension point, wrapper, Observation instrumentation, or library exporter. If you only have a total timer, name it accurately as total; do not label duration that includes server time as "transport" or "XML".

Suggested tags: `operation`, `soap_version`, `transport`, `outcome`, `error_category`, `client_name` (bounded). Trace attributes can be more detailed than metric tags, but must still limit sensitive data and size.

## 13. Operating Dashboards and Alerts

Per-operation dashboards should display in the same row:

- Request rate, error/Fault rate, and timeout rate.
- Caller and server p50/p95/p99 latency.
- SLO compliance and error budget burn.
- Active/pending HTTP connections and pool acquire wait.
- XML bytes/validation failures and security verify/sign latency.
- Endpoint/business/database/downstream spans.
- CPU throttling, GC pauses, heap, worker threads/queues.

Alerts should reflect sustained caller symptoms or saturation, not fire just because a single request hit a max value. Examples: p99 breaching SLO over consecutive windows, pool pending rising alongside latency, or Fault rate/security rejections exceeding baseline. Set thresholds according to the service's SLO, traffic, and error budget.

## 14. Common Measurement Pitfalls

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Using currentTimeMillis for duration | Clock adjustments distort measurements | nanoTime or Timer |
| Summing parent and child spans | Double-counting the same time | Exclusive time or hierarchical view |
| Measuring only p50 | Misses tail latency | p50 + p95/p99 + histograms |
| Putting request ID in metric tags | Cardinality explosion | Trace ID in tracing/logs, not metrics |
| Recording timer only on success | Hides slow/error paths | Record every outcome |
| Timeout aborts request before server finishes writing | Caller/server numbers diverge | Correlate timeouts with server spans |
| Benchmarking TLS with a mock server | Fails to measure TLS/real transport | Load test real HTTP/TLS |
| Benchmarking without warm-up | Measures class loading/JIT/cold cache | Separate warm-up and cold-start tests |
| Reducing security to boost throughput | Invalid comparison to production | Keep equivalent policy |
| Logging full SOAP messages | Leaks PII/secrets, increases I/O | Filtered structured metadata |
| Turning every arbitrary partner/URL into a tag | Data-driven cardinality growth | Allowlisted bounded tags |
| Looking only at server CPU | Misses queues/remote dependencies | Traces and pool/queue metrics |

## 15. Hands-On Exercises

1. Wrap a `WebServiceTemplate` call with a Micrometer Timer; record count, total time, and p95 histogram.
2. Measure JAXB marshalling/unmarshalling separately using a wrapper around the configured marshaller/unmarshaller.
3. Add a timer around the endpoint/business handler; compare against caller round-trip and explain the differences.
4. Enable XSD validation and measure cost across simple/complex schemas and small/large payloads.
5. Measure WS-Security verify/sign across multiple payload sizes and test certificates.
6. Monitor pool active/pending/acquire wait; deliberately induce pool saturation in a lab.
7. Build parent/child traces for SOAP client → SOAP server → database; do not sum nested spans.
8. Configure histogram/SLO buckets for an operation and build a p95/p99 dashboard.
9. Run closed-loop and open-loop load tests; compare tail latency and backlog.
10. Simulate a slow downstream service and determine whether latency sits in the queue, dependency, or endpoint.
11. Generate a Fault burst and determine logging/exception mapping overhead.
12. Write an investigation runbook for rising p99 covering client/server spans, transport, XML, security, business logic, and saturation.

## 16. Instrumentation Implementation Checklist

| Item | Pass Criteria |
| --- | --- |
| **Boundary** | Caller, transport, server, XML, security, and business timing defined |
| **Clock** | Durations use a monotonic clock |
| **Metrics** | Bounded timers/histograms by operation/outcome |
| **Tracing** | Trace context propagation supported across transport with clear trust policy |
| **XML** | Parse, validation, JAXB, XSLT/serialization measured where possible |
| **Security** | Verify/decrypt/sign/encrypt and key lookup have clear measurement boundaries |
| **Business** | DB, downstream, transaction, and queue wait separated |
| **Percentiles** | p50/p95/p99/histograms and SLO with clear population |
| **Cardinality** | No request ID, payload, fault message, or PII in tags |
| **Pool/queue** | Active, pending, wait, age, timeout, and saturation metrics present |
| **Load test** | Warm-up, representative workload, concurrency, and soak included |
| **Privacy** | No raw SOAP/XML, security tokens, or certificate secrets exported |
| **Runbook** | Investigation procedure from caller span down to dependencies documented |

## 17. References

- [Spring-WS Reference 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/): client/server architecture, \`WebServiceTemplate\`, message senders, endpoint interceptors, and transport configuration.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): timer count/total time, histograms, percentiles, SLOs, and pause detection.
- [Spring Boot Actuator — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): metrics endpoint and Micrometer Observation integration.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): standardized \`traceparent\` and \`tracestate\` for propagating distributed trace context over HTTP.
- [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation.html): Observation model linking metrics and tracing instrumentation.

**Conclusion:** Effective SOAP latency measurement starts with a total latency figure bounded accurately at the caller, then decomposes across transport, XML/JAXB, WS-Security, and business logic. Micrometer Timers/histograms reveal trends and tail latency; tracing follows individual requests; pool/queue/CPU/GC metrics distinguish resource waiting from actual execution time. Avoid summing nested span durations, bound cardinality, protect sensitive SOAP data, and benchmark with production-equivalent security policies and workloads. When each measurement has clear boundaries, operations teams can pinpoint the layer causing p95/p99 spikes and verify improvements with data instead of guesswork.
