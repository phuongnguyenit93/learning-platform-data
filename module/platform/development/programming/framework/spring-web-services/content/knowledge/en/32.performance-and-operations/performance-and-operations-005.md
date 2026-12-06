# Reusing Client Configuration, JAXB Contexts, and Connection Pools

A SOAP client may call the same service thousands of times over an application's lifetime. If every invocation creates a new `WebServiceTemplate`, `JAXBContext`, or HTTP connection manager, the application wastes CPU, memory, sockets, and handshake time. As load rises, repeated initialization costs also inflate latency and make connection counts hard to control.

In **Spring Web Services (Spring-WS)**, client configuration should be constructed once and reused. Three components play distinct roles:

- **`WebServiceTemplate`** holds the SOAP send/receive setup, sender, marshaller, unmarshaller, interceptors, and callbacks.
- **`Jaxb2Marshaller`/`JAXBContext`** holds metadata to convert between XML and Java objects per the model/schema.
- **The HTTP connection pool** reuses TCP/TLS connections and bounds resources under concurrent calls.

The goal is not merely using singletons, but identifying which components are shared, which belong to each invocation, how timeouts and pools are configured, how resources are closed, and how performance is measured.

> **Principle:** share pre-initialized configuration objects that are safe for concurrent access; keep request/response data and mutable state isolated per call. Pools must have explicit limits, timeouts, and lifecycles.

## 1. Why Reuse Matters

```mermaid
flowchart LR
    A["Application service"] --> B["Reusable WebServiceTemplate"]
    B --> C["Reusable JAXB marshaller"]
    B --> D["HTTP sender"]
    D --> E["Pooled connection manager"]
    E --> F["TCP/TLS connection"]
    F --> G["SOAP endpoint"]
    G --> H["XML response"]
    H --> C
    C --> B
    B --> A
```

Initializing per invocation repeats the cost of building JAXB metadata, message factories, transformers, HTTP clients, TCP connections, and TLS handshakes. It also creates excessive sockets, ephemeral port pressure, garbage collection churn, and fragmented mini-pools that are hard to manage.

Reuse cuts setup overhead, boosts keep-alive efficiency, and provides a single place to configure timeouts, security, logging, and metrics consistently.

## 2. Which Components Are Shared?

| Component | Recommended Usage | Reason |
| --- | --- | --- |
| Configured `WebServiceTemplate` | Shared Spring bean | Stable client configuration |
| Initialized `Jaxb2Marshaller` | Shared bean | Manages the JAXB context |
| `JAXBContext` | Reused | Context creation is expensive |
| `Marshaller`/`Unmarshaller` instances | Per implementation lifecycle | Have mutable properties |
| HTTP connection manager | Shared pool | Manages sockets |
| SOAP request/response DTOs | Per invocation | Call-specific data |
| Mutable SOAP Headers/callbacks | Per invocation | Avoid state leakage |
| Security token/request ID | Per request identity | Never shared across calls |
| Metrics registry | Shared | Aggregation |

Do not infer from a singleton that every internal field is immutable or thread-safe. Rely on the API contract and never store request-specific state in fields of a client bean.

## 3. Reusing `WebServiceTemplate`

`WebServiceTemplate` is the primary Spring-WS client entry point. Configure sender, marshaller, unmarshaller, default URI, interceptors, and message factory once:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.transport.WebServiceMessageSender;

@Configuration
class OrdersSoapClientConfiguration {
    @Bean
    WebServiceTemplate ordersWebServiceTemplate(
            Jaxb2Marshaller ordersMarshaller,
            WebServiceMessageSender ordersMessageSender) {
        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(ordersMarshaller);
        template.setUnmarshaller(ordersMarshaller);
        template.setMessageSender(ordersMessageSender);
        template.setDefaultUri("https://soap.example.test/orders");
        return template;
    }
}
```

Clients inject the configured template:

```java
import org.springframework.stereotype.Component;
import org.springframework.ws.client.core.WebServiceTemplate;

@Component
class OrdersSoapClient {
    private final WebServiceTemplate template;

    OrdersSoapClient(WebServiceTemplate template) {
        this.template = template;
    }

    OrderResponse getOrder(OrderRequest request) {
        return (OrderResponse) template.marshalSendAndReceive(request);
    }
}
```

Each remote service or binding can have its own template bean. With multiple endpoints, use explicit bean names and qualifiers. Never mutate the global default URI or sender while concurrent calls are in flight.

### Configure Before Serving Traffic

Do not alter the marshaller, sender, message factory, interceptor list, or default URI after the client begins serving requests. If the URI varies per tenant/request, pass the URI per invocation via the appropriate API instead of mutating a shared template.

## 4. Thread Safety and Shared State

A configured `WebServiceTemplate` is designed for reuse, yet thread safety along the call path also depends on the sender, message factory, custom interceptors, and callbacks.

- Do not store request DTOs in singleton fields.
- Do not modify a shared template map/header without synchronization.
- Do not reuse a single mutable SOAP Header across multiple calls.
- Do not share `Marshaller`/`Unmarshaller` instances across threads unless guaranteed by the implementation.
- Keep mutable per-request fields out of interceptors.
- Have callbacks capture immutable data or per-invocation state.
- Ensure the connection manager supports concurrency.
- Give credential/certificate rotation an explicit lifecycle.

Incorrect example:

```java
@Component
class UnsafeOrdersClient {
    private OrderRequest currentRequest; // Shared mutable state

    OrderResponse getOrder(OrderRequest request) {
        this.currentRequest = request;
        return send(this.currentRequest);
    }

    private OrderResponse send(OrderRequest request) {
        // marshal/send
        return null;
    }
}
```

Two threads can overwrite each other's `currentRequest`. Keep the request as a local variable and pass it directly.

## 5. Reusing `JAXBContext` with `Jaxb2Marshaller`

Constructing a `JAXBContext` requires scanning generated classes and annotation metadata. This is far more expensive than a single marshal/unmarshal call. Spring OXM's `Jaxb2Marshaller` manages JAXB infrastructure initialization and is normally configured as a shared Spring bean.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
class OrdersJaxbConfiguration {
    @Bean
    Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("com.example.orders.v1");
        marshaller.setCheckForXmlRootElement(true);
        return marshaller;
    }
}
```

You can use `setClassesToBeBound(...)` instead of a context path when declaring model classes explicitly. Pick the option matching your generated model and JAXB version; do not mix unrelated contract packages if lifecycles or versions differ.

Distinguish:
- **`JAXBContext`:** XML/Java binding metadata; per the JAXB API, it is thread-safe and shareable.
- **`Marshaller`:** Java object to XML.
- **`Unmarshaller`:** XML to Java object.

`Marshaller`/`Unmarshaller` have mutable properties such as listeners, schemas, adapters, and event handlers; never share an instance across threads unless the implementation explicitly guarantees it. Spring's `Jaxb2Marshaller` manages creating JAXB marshallers/unmarshallers within its lifecycle.

## 6. Do Not Create `JAXBContext` on the Hot Path

Anti-pattern:

```java
// Anti-pattern: re-create JAXBContext for every call.
JAXBContext context = JAXBContext.newInstance(OrderRequest.class);
Marshaller marshaller = context.createMarshaller();
marshaller.marshal(request, output);
```

If the model is invoked thousands of times, `newInstance` repeats metadata introspection. Use a Spring-managed `Jaxb2Marshaller`, or cache `JAXBContext` by model set/classloader if using the JAXB API directly. Avoid unbounded static caches that retain classloaders in reload/plugin environments.

## 7. Configure Schema Validation Once

If the client requires XSD validation, configure schema resources on the marshaller bean rather than compiling schemas on every call:

```java
@Bean
Jaxb2Marshaller ordersMarshaller() {
    Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
    marshaller.setContextPath("com.example.orders.v1");
    marshaller.setSchemas(
        new ClassPathResource("contracts/orders/v1/orders.xsd"),
        new ClassPathResource("contracts/shared/common/v1/common.xsd"));
    return marshaller;
}
```

This example requires importing `ClassPathResource`; handling multiple schemas depends on imports/includes and your Spring OXM version. Validation adds CPU overhead; measure with real payloads and never disable validation when contract/security requires it. Ensure schemas are packaged in the artifact and imports resolve offline.

## 8. HTTP Connection Pooling

Over HTTP transport, each SOAP invocation can open a connection. Keep-alive reuse cuts TCP/TLS setup and latency. A pool manages concurrent connections and waits for a free connection when limits are reached.

Key settings:
- Maximum total connections.
- Maximum connections per route/host.
- Connection lease/request timeout: waiting to acquire a connection from the pool.
- Connect timeout: establishing the TCP connection.
- Read/response timeout: waiting for data.
- Idle/expired connection eviction.
- Keep-alive/server idle timeout.
- TLS trust, hostname verification, client certificates.
- Connection manager ownership and shutdown.

```mermaid
flowchart TD
    A["SOAP invocation"] --> B["HTTP connection pool"]
    B -->|free connection| C["Reuse TCP/TLS connection"]
    B -->|pool full| D["Wait up to lease timeout"]
    D -->|available| C
    D -->|timeout| E["Pool acquisition failure"]
    C --> F["Send SOAP request"]
    F --> G["Read response before timeout"]
    G --> H["Return connection to pool"]
```

A small pool causes queueing and lease timeouts; an oversized pool increases socket counts, backend pressure, and memory usage. Size based on workload rather than raising max connections to mask latency.

## 9. Version-Specific Sender and Pooling Implementations

Spring-WS integrates HTTP senders backed by various HTTP client implementations. APIs vary by Spring-WS/Spring Framework and Apache HttpComponents generation:
- HttpComponents 4.x and 5.x have different packages/APIs.
- Check which sender implementations your Spring-WS version supports.
- Determine whether the connection manager is owned by the sender or an external bean.
- TLS configuration and pooling settings differ across versions.
- Timeouts may use milliseconds, `Duration`, or separate request configuration objects.

Do not copy `HttpComponentsMessageSender` snippets from a different major version without checking compilation and Javadocs. Inspect your dependency tree, pick a version-supported sender, clarify manager ownership, configure pool/timeouts, verify bean closing on shutdown, and run HTTP integration tests.

## 10. Illustrative Pooling Configuration

This is pseudocode; adjust class and constructor names to match your HttpComponents/Spring-WS version:

```java
ConnectionManager manager = createPoolingConnectionManager();
manager.setMaxTotal(100);
manager.setMaxPerRoute(20);

HttpClient httpClient = createHttpClient(manager);
WebServiceMessageSender sender = createSpringWsSender(httpClient);
```

The values 100/20 are purely illustrative, not default recommendations. Max per route must cover concurrency to a single SOAP host; max total accounts for all destinations sharing the manager; pools must be finite. Evict idle/expired connections in line with server/load-balancer keep-alive settings. Never create a new connection manager per request. If multiple senders share a manager, assign a single owner responsible for closing it.

## 11. Explicit Timeout Budgets

| Timeout | Starts When | Prevents |
| --- | --- | --- |
| Pool lease/request | Waiting to acquire a connection | Infinite pool wait |
| Connect | Opening TCP socket | Hanging connect |
| TLS handshake | Negotiating TLS | Stalled handshake |
| Read/response | Waiting for response bytes | Unresponsive downstream |
| Overall deadline | Start to finish of the call | SLA breach |
| Caller timeout | Caller waiting for result | Holding caller too long |

An HTTP client version might not expose every timeout independently; verify actual semantics.

Example 3-second SLA: lease 200 ms, connect/TLS 500 ms, read 2 seconds, leaving the remainder for serialization and scheduling. This is only a budget illustration. Retries must share the overall deadline rather than adding unbounded time per attempt.

## 12. Retries and the Connection Pool

Retries can amplify load when downstream slows down. 100 concurrent calls timing out and retrying 3 times each can generate up to 400 attempts. Retries are no substitute for pool capacity or timeout policies.

- Retry only classified transient failures.
- Do not retry every SOAP Fault; business Sender/Client Faults are typically non-transient.
- Cap attempts, backoff, and jitter.
- Enforce the overall deadline.
- Do not hold a connection during backoff.
- Ensure request bodies are repeatable.
- Side-effecting operations require idempotency keys.
- Monitor retry rates and lease timeouts.

Do not enlarge the pool to absorb a retry storm. Use circuit breakers/bulkheads where appropriate, and check the ordering between retry wrappers and connection acquisition.

## 13. Lifecycle and Closing the Connection Manager

Connection managers own sockets and may spawn eviction threads. At shutdown, the manager must release persistent connections, idle/expired sockets, background threads, TLS/session resources, and any owned executors.

Establish **a single owner**:
- If the sender owns the manager, let the sender close it via its lifecycle.
- If the manager is an injected/shared bean, configure its destroy method per the API.
- Avoid ambiguous dual management between sender and application.
- Never close the pool after each SOAP call; that destroys reuse and risks racing with in-flight calls.

## 14. Separating Pools by Security Identity and Downstream

A shared pool works when calls share TLS/auth settings and routes. Consider separating pools when partners use distinct client certificates, authentication state must not cross tenants, a slow downstream must not starve connections for another service, or SLAs/rate limits differ.

If a sender uses connection-bound authentication or mutable credentials, do not blindly share pools across security identities. Verify the HTTP client's connection context, credential scope, and TLS key selection.

## 15. Concurrency and Backpressure

Pool max connections only cap transport connections, not total concurrency. When the pool is full, threads can block up to the lease timeout while retaining request contexts and buffers. Use semaphores/bulkheads or bounded executors to cap outbound calls.

Size together:
- Inbound/outbound concurrency.
- Pool max total and per-route limits.
- Queue/bulkhead capacity.
- Downstream rate limits.
- Timeouts/deadlines.
- Payload size and per-request memory.

If each request holds a 2 MB payload and 500 calls run concurrently, payload buffers alone can occupy roughly 1 GB before object graphs/XML/HTTP buffers. Measure under real workloads.

## 16. Metrics to Monitor

| Metric | Meaning | Investigation Signal |
| --- | --- | --- |
| SOAP calls total | Invocation volume | Unexpected drop |
| Latency p50/p95/p99 | Duration distribution | Tail latency rising |
| Pool leased/available/pending | Pool state | High pending, zero available |
| Lease timeout count | Failed to acquire connection | Pool starvation |
| Connect/TLS handshake time | New connection overhead | Network/certificate latency |
| Read timeout count | Slow downstream | Backend saturation |
| SOAP Fault by code | Protocol/business errors | Fault spikes per operation |
| Retry attempts | Amplification | Retry storm |
| HTTP status by destination | Transport/server errors | 401/403/5xx/415 |
| JAXB duration | XML conversion | Schema/payload cost |
| In-flight requests | Concurrency | Saturation |
| Connection reuse ratio | Keep-alive effectiveness | Excessive reconnects |

Tag with low-cardinality fields like service/operation/destination group. Never attach request IDs, customer IDs, or URLs with tenant parameters as metric labels.

## 17. Logging and Tracing

Logs should include trace/correlation IDs per policy, operation, destination group, duration, HTTP status, SOAP Fault code, retry attempt, timeout category, pool acquisition failures, and contract version.

Avoid logging raw SOAP Bodies, WS-Security tokens, UsernameToken passwords, Authorization headers, private keys, or certificate secrets. If message logging is enabled in tests, mask data and enforce size/retention caps.

Tracing creates a client span for outbound SOAP calls with operation/destination/status/timeout; never put request bodies into span attributes.

## 18. Memory and SOAP Message Size

JAXB marshalling and XML parsing allocate object graphs, buffers, or DOM trees. Pool reuse does not reduce payload memory.

- Cap request/response sizes.
- Do not retain DTOs/DOMs/XML strings after the call if unneeded.
- Do not log full messages in production.
- Use streaming/attachments/MTOM when supported by the contract and stack.
- Profile heap allocations and GC with representative payloads.
- Check whether response parsing builds a full DOM.
- Bound concurrency within the memory budget.

Do not enable MTOM just because payloads are large if partner contracts do not support it; changing attachment representation is an interoperability change.

## 19. Load Testing and Pool Sizing

Sizing workflow:
1. Define target throughput and concurrent call volume.
2. Measure baseline with `WebServiceTemplate` and `Jaxb2Marshaller` reuse.
3. Start with a modest pool and observe queueing/leases.
4. Increase max per route in controlled steps while monitoring downstream health.
5. Verify connect/read/overall timeouts.
6. Test slow servers and error bursts.
7. Test TLS session reuse and renewal.
8. Test idle eviction and server keep-alive behavior.
9. Measure CPU, heap, GC, sockets, and p95/p99.
10. Pick settings that stay within downstream capacity.

Little's Law estimates average concurrency: L = λ × W. For example, 40 requests/sec with 0.5-second service time averages ~20 in-flight requests. This is an average; sizing still needs headroom for bursts and tail latency. Never set max threads equal to max connections mechanically.

## 20. Multiple SOAP Services in One Application

If an application calls Orders, Payments, and Customer:
- Use explicitly named templates, marshallers, and senders.
- Split pools by downstream/security identity when isolation is required.
- Separate timeouts/retries per SLA.
- Use qualifiers to inject the right template.
- Share immutable JAXB models/contexts only when namespaces and model lifecycles align.
- Track metrics by destination group.
- Prevent slow Payments calls from exhausting Orders capacity when isolation is needed.

```java
@Bean("paymentsWebServiceTemplate")
WebServiceTemplate paymentsTemplate(
        @Qualifier("paymentsMarshaller") Jaxb2Marshaller marshaller,
        @Qualifier("paymentsSender") WebServiceMessageSender sender) {
    WebServiceTemplate template = new WebServiceTemplate();
    template.setMarshaller(marshaller);
    template.setUnmarshaller(marshaller);
    template.setMessageSender(sender);
    template.setDefaultUri("https://soap.example.test/payments");
    return template;
}
```

Bean names and URIs are illustrative; load real settings from environment configuration and secret management.

## 21. Tests Proving Reuse and Concurrency Safety

Do not read configuration and assume pooling works. Verify:
- Multiple calls share the same `WebServiceTemplate` bean identity.
- The marshaller is reused and initialization does not repeat per call.
- The pool reuses connections via HTTP client metrics or a test server.
- Max total and per-route limits are enforced.
- Lease timeout behavior when the pool is exhausted is deterministic.
- Idle/expired connections are handled cleanly.
- Parallel calls do not leak requests or headers.
- Faults/timeouts do not leak connections.
- Application shutdown closes the connection manager.
- TLS trust/hostname checks remain valid across reused connections.

Unit tests check bean identity/config. An embedded HTTP server or real provider is needed to verify transport and pool semantics. A mock sender does not prove socket pooling works.

## 22. Matrix of 40 Reuse and Connection Pool Test Cases

| Code | Scenario | Expected Verification |
| --- | --- | --- |
| P01 | 100 calls on same template | Template instance reused |
| P02 | 100 calls with same JAXB model | `JAXBContext` not recreated per call |
| P03 | Client called from multiple threads | No request state leakage |
| P04 | Different requests concurrently | Payloads do not mix |
| P05 | Interceptor shared across threads | No mutable state leak |
| P06 | Per-request header callback | Headers do not leak |
| P07 | Two separate service templates | No mis-injected endpoints |
| P08 | HTTP pool keep-alive | Connection reuse observed |
| P09 | Pool total max reached | Limit never exceeded |
| P10 | Per-route max reached | Isolation enforced per policy |
| P11 | Pool exhausted | Waits/fails per lease timeout |
| P12 | Lease timeout | Error categorized properly |
| P13 | Connect timeout | TCP failure within budget |
| P14 | Read timeout | Slow downstream bounded |
| P15 | TLS handshake timeout | Request does not hang forever |
| P16 | Overall deadline | Retries do not exceed deadline |
| P17 | Server closes idle connection | Reconnects per policy |
| P18 | Idle eviction | Over-idle connections evicted |
| P19 | Expired connection | Expired connections not reused |
| P20 | HTTP keep-alive reuse | Fewer reconnects/handshakes |
| P21 | HTTP 500 | Connection returned/closed cleanly |
| P22 | SOAP Fault | No connection leak |
| P23 | Malformed XML response | Clean resource cleanup |
| P24 | Retry transient error | Attempts stay within budget |
| P25 | Business SOAP Fault | Not retried against policy |
| P26 | Concurrent retry burst | No retry storm |
| P27 | Connection manager shutdown | Sockets/threads closed |
| P28 | Shutdown with in-flight requests | Clear in-flight policy |
| P29 | Two tenants with distinct certs | TLS identities stay isolated |
| P30 | Dedicated pool for slow downstream | Other service pools unaffected |
| P31 | JAXB schema validation enabled | Validation works, cost measured |
| P32 | Invalid XML payload | Rejected cleanly |
| P33 | Payload near size limit | Memory/size policy enforced |
| P34 | MTOM when contract supports it | Attachment interoperability |
| P35 | Stability under target load | p95/p99/error rate meet SLA |
| P36 | Burst beyond capacity | Backpressure/timeouts hold |
| P37 | Connection reuse over TLS | Trust/hostname verified |
| P38 | Short load-balancer keep-alive | Stale connections handled |
| P39 | Pool leased/pending metrics | Saturation observable |
| P40 | Repeated app restarts | No leftover pool threads/sockets |

## 23. Diagnosing Performance and Connection Pool Issues

| Symptom | Possible Cause | Investigation |
| --- | --- | --- |
| Latency jumps after deploy | Repeated template/JAXB creation | Bean lifecycle/allocations |
| High marshalling CPU | `JAXBContext`/schema/model churn | JAXB config/profile |
| High pool pending | Undersized pool or slow downstream | Lease/route metrics |
| Lease timeouts, healthy backend | Pool sizing or connection leak | Leased/available/cleanup |
| Frequent TLS handshakes | No keep-alive or closing pool | Reuse ratio |
| Socket count climbs continuously | Repeated client/manager or leaks | Lifecycle/close paths |
| Cross-request data mixing | Mutable shared state | Client/interceptor fields |
| Retries amplify load | Retry storm | Classification/budget |
| Slow after idle periods | Server closed keep-alive, stale conn | Eviction/validation |
| Other service impacted | Shared pool lacks isolation | Pool topology |
| OOM under high concurrency | Too many payload buffers/in-flight | Heap/size/bulkheads |
| Shutdown hangs | Eviction threads not closed | Destroy lifecycle |

Diagnostic sequence:
1. Measure end-to-end latency and per-phase timing if available.
2. Verify `WebServiceTemplate`/marshaller bean identity.
3. Check whether JAXB initialization repeats after startup.
4. Inspect pool leased/available/pending/max per route.
5. Distinguish lease, connect, and read timeouts.
6. Check connection reuse and TLS handshake rates.
7. Review retry logic and SOAP Fault classification.
8. Verify manager ownership and close lifecycle.
9. Profile heap/GC under real payloads and concurrency.
10. Re-run load tests after every configuration change.

## 24. Exercise: Optimizing a SOAP Client Calling Three Services

**Context:** A Spring-WS application calls Orders, Payments, and Customer. Every call creates a new `WebServiceTemplate`, `Jaxb2Marshaller`, and HTTP client. At 200 concurrent requests, socket counts spike, TLS handshakes repeat, p99 climbs, and timeouts occur.

**Task:** Redesign reuse and sizing.

**Solution Outline:**
1. Promote `WebServiceTemplate` to beans per remote contract/binding and inject them into clients.
2. Create `Jaxb2Marshaller` beans per model; reuse `JAXBContext`.
3. Use an HTTP sender compatible with your Spring-WS/HttpComponents version.
4. Use a pooling connection manager with total and per-route limits.
5. Set lease, connect, read, and overall timeouts per SLA.
6. Isolate pools/bulkheads between Payments and Orders if SLAs or security identities differ.
7. Keep request DTOs, headers, and correlation IDs scoped per invocation.
8. Keep mutable request state out of interceptors.
9. Define explicit owner/shutdown lifecycles for connection managers.
10. Benchmark before/after with 200 concurrent calls, realistic payloads, Faults, slow responses, and TLS.

**Pass Criteria:** No per-call template/JAXB context/manager creation; sockets and handshakes drop via reuse; pools are bounded; p95/p99/error rates measured; zero state leakage; shutdown releases resources cleanly.

## 25. Operational Checklist

1. **Create `WebServiceTemplate` as a once-configured bean** per contract/binding.
2. **Reuse `Jaxb2Marshaller`/`JAXBContext`**; never construct contexts on the hot path.
3. **Never share mutable `Marshaller`/`Unmarshaller` instances** across threads without implementation guarantees.
4. **Never store request/response/header state in singleton fields**.
5. **Keep interceptors and callbacks thread-safe** without mutable request state.
6. **Use an HTTP connection pool with total and per-route limits**.
7. **Set explicit lease/connect/read/overall timeouts**.
8. **Account for TLS handshakes and keep-alive lifecycles** in latency budgets.
9. **Configure idle/expired connection eviction** aligned with servers/load balancers.
10. **Assign clear ownership and shutdown lifecycles** for connection managers.
11. **Separate pools by destination/security identity** when isolation is needed.
12. **Bound concurrency and backpressure** to match pools, memory, and backends.
13. **Classify SOAP Faults/transport errors** before retrying.
14. **Keep retries within the overall deadline** and enforce idempotency for side effects.
15. **Monitor pool pending/leased, p95/p99, timeouts, retries, and TLS handshakes**.
16. **Limit payload size/logging** and evaluate streaming/MTOM per contract.
17. **Test parallel calls** to catch state leakage.
18. **Load test with realistic payloads and concurrency** before finalizing sizing.
19. **Pin Spring-WS, HttpComponents, JAXB, and JDK versions**.
20. **Document guarantee limits:** pooling eliminates setup overhead, not slow downstreams or low backend capacity.

**Conclusion:** Reusing `WebServiceTemplate` and JAXB contexts eliminates repeated initialization overhead; HTTP connection pooling reduces TCP/TLS setup and bounds concurrent connections. Benefits materialize only when shared objects are pre-configured, safe for concurrent calls, and given clear lifecycles. Request-specific state belongs strictly inside each invocation; pools require bounds, timeouts, eviction, and proper shutdown. Measuring latency, pool saturation, TLS handshakes, JAXB costs, retries, and memory under representative workloads is what leads to a sound configuration for long-running SOAP clients.
