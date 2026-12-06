# Connection Pooling, Per-Destination Limits, and Connection Lease Timeouts

## 1. Why Does a SOAP Client Need a Connection Pool?

In a **Spring Web Services (Spring-WS)** system built **contract-first**, XSD/WSDL specifies the SOAP messages, while `WebServiceTemplate` and the message sender deliver them over HTTP. When sending a single test request, everything may look fine; once dozens or hundreds of concurrent requests arrive, the **HTTP connection pool** often becomes a constraint that must be actively managed.

Suppose an application calls:

```text
https://partner.example.org/soap/orders
```

Three easily confused situations:

1. **The pool hit its per-destination limit:** new requests must wait for a connection even though the partner is healthy.
2. **The pool hit its global limit:** different destinations compete for the same connection budget.
3. **The partner responds slowly:** leased connections stay checked out longer, causing pool waiters to pile up.

Without configuring a **connection lease timeout**, a request can queue for a long time before even sending its SOAP Envelope. Merely raising connection counts while ignoring partner capacity can push too much load outbound, triggering cascading timeouts and retries.

This lesson focuses on **outbound SOAP clients** using Spring-WS, synchronous/classic Apache HttpClient 5, HTTP connection pooling, and timeout bounds. `MessageDispatcherServlet` on the SOAP server receives HTTP from clients and does not use this outbound pool itself.

### Objectives

After this lesson, you will be able to:

- Distinguish a SOAP operation, HTTP endpoint, HTTP connection, and HTTP route.
- Explain `leased`, `available`, `pending`, and `max` pool states.
- Reason about `maxConnTotal`, `maxConnPerRoute`, and per-route overrides.
- Distinguish `connectionRequestTimeout` (waiting for a pool lease), `connectTimeout`, `responseTimeout`, and end-to-end request deadlines.
- Configure `WebServiceTemplate` with Apache HttpClient 5 using `SimpleHttpComponents5MessageSender`.
- Design concurrency caps, eviction, retries, metrics, TLS/mTLS, and pool saturation tests.
- Keep JAXB/OXM, SOAP Faults, XSD/WSDL, and WS-Security intact while optimizing HTTP transport.

URLs, pool sizes, and timeouts in this lesson are **technical examples only**; measure and tune them against real partner SLAs and capacity.

## 2. SOAP Operation, HTTP Connection, and Route Are Three Separate Levels

| Concept | Example | Role |
|---|---|---|
| SOAP operation | `GetOrder`, `CancelOrder` | Business intent and message defined by WSDL |
| HTTP SOAP endpoint | `https://partner.example.org/soap/orders` | Target URI for POSTing the Envelope |
| HTTP connection | TCP socket + TLS state when using HTTPS | Physical/transport resource that may be reused |
| HTTP route | Target scheme/host/port plus proxy/TLS path | Key managed by the connection pool |
| HTTP client | Apache `CloseableHttpClient` | Leases/releases connections, sends/receives requests |
| SOAP message sender | `SimpleHttpComponents5MessageSender` | Bridge between Spring-WS and HttpClient |
| SOAP client API | `WebServiceTemplate` | Marshalling, SOAP sending, response/fault handling |

One `WebServiceTemplate` can invoke multiple SOAP operations against the **same endpoint URL**. When requests share the same HTTP route, they typically share **one per-route quota**, rather than getting separate pools per Java method name or `SOAPAction`.

Three URLs:

```text
https://partner.example.org/soap/orders/v1
https://partner.example.org/soap/orders/v2
https://partner.example.org/soap/customers
```

usually share one transport route if scheme/host/port and proxy/TLS path match. Changing the path or `SOAPAction` **does not automatically create a separate route**.

### 2.1. Outbound Client Architecture

```mermaid
flowchart LR
    A["OrdersClient"] --> B["WebServiceTemplate"]
    B --> C["JAXB/OXM"]
    B --> D["WebServiceMessageSender"]
    D --> E["Apache HttpClient 5"]
    E --> P["PoolingHttpClientConnectionManager"]
    P --> R1["HttpRoute partner A"]
    P --> R2["HttpRoute partner B"]
    R1 --> X["HTTPS / SOAP"]
    R2 --> Y["HTTPS / SOAP"]
```

- `WebServiceTemplate` packages the SOAP payload, delegates to the message sender, and interprets the response.
- Apache HttpClient executes the HTTP POST.
- `PoolingHttpClientConnectionManager` supplies an idle connection or opens a new one if quota permits.
- The connection returns to the pool for reuse after the response is processed and transport resources are released.
- Expired, closed, errored, or non-reusable connections are discarded.

**The pool does not handle the XML contract.** XSD/WSDL, JAXB, `SOAPAction`, and SOAP Faults live in separate layers. A valid SOAP Fault is still an HTTP response received over a connection, whereas a connection lease timeout is a local transport failure where **no request may have been sent to the partner**.

## 3. Lifecycle: lease → connect → send → receive → release

```mermaid
sequenceDiagram
    participant C as Caller thread
    participant H as Apache HttpClient
    participant P as Connection pool
    participant S as SOAP partner
    C->>H: SOAP HTTP POST
    H->>P: Lease connection for HttpRoute
    alt Reusable idle connection available
        P-->>H: Return idle connection
    else Pool has remaining quota
        P-->>H: Grant slot; open new connection
    else Pool reached limit
        Note over H,P: Pending / wait for free connection
        P-->>H: Connection returned or lease timeout expires
    end
    opt Connection acquired
        H->>S: SOAP HTTP request
        S-->>H: HTTP response + SOAP Envelope / Fault
        H->>P: Return reusable or discard connection
        H-->>C: SOAP response / fault / transport error
    end
```

Each stage carries distinct failure risks:

- **Lease/acquire:** waiting for a connection from the pool.
- **Connect:** opening a TCP/TLS connection if not reused.
- **Request/response:** writing bytes and waiting for the HTTP response.
- **XML processing:** JAXB unmarshalling, validation, SOAP Fault handling.
- **Release:** returning a reusable connection to the pool or closing it.

A request can spend substantial time in the **lease** stage before TCP connect even starts; this is why `connectTimeout` alone cannot protect pool queueing.

### 3.1. Pool States

| `PoolStats` field | Meaning | Example |
|---|---|---|
| `leased` | Connections currently checked out | 8 SOAP calls currently occupying 8 connections |
| `available` | Idle connections eligible for reuse | 3 sockets waiting for the next request |
| `pending` | Lease requests currently waiting | 5 worker threads waiting on the pool |
| `max` | Cap of the observed pool or route | Ceiling of 8 connections for a route |

In Apache HttpClient 5:

- `pool.getTotalStats()` returns statistics across the entire manager.
- `pool.getStats(route)` returns statistics for a specific route.
- `pool.getRoutes()` lists routes currently tracked by the manager.

**`available=0` alone does not mean the pool is exhausted:** if `leased<max` and the manager can still open new connections, a request can be served immediately. **`pending>0`**, especially when `leased≈max` persists, is the clearer sign of contention.

## 4. Global Pool Limit vs. Per-Destination Limit

Two core properties of Apache HttpClient 5:

- `maxConnTotal`: maximum connections across **all routes** managed by the connection manager.
- `maxConnPerRoute`: default ceiling for **each HTTP route**.

These limits are **capacity caps**, not connections pre-created at application startup.

### 4.1. Example: Route A Is Throttled Even When Global Capacity Remains

```text
maxConnTotal    = 20
maxConnPerRoute = 8

Route A: 16 concurrent requests
Route B:  5 concurrent requests
```

| Route | Incoming | Max usable connections | Minimum waiting requests in snapshot |
|---|---:|---:|---:|
| A | 16 | 8 | 8 |
| B | 5 | 5 | 0 |
| System total | 21 | 13 | 8 |

In this snapshot model, the pool uses at most 13 connections despite `maxConnTotal=20`, because Route A is capped by its per-route limit. Route A never borrows unused global slots to exceed `maxConnPerRoute`.

These numbers are a **hypothetical snapshot** assuming no other routes and no completed requests yet, not a real scheduler simulation.

### 4.2. Example: The Global Cap Is the Bottleneck

```text
maxConnTotal    = 16
maxConnPerRoute = 12

A: 12 leased
B:  4 leased
C: needs 3 more
```

Total leased connections already equal 16. Even though C has not hit its own per-route ceiling, it must wait for a connection to be freed and reassigned by the manager because the **global cap is full**.

### 4.3. Per-Route Does Not Mean Per-Hostname String

A route may include scheme, host, port, proxy, tunnel, and secure/layered attributes. Two requests to the same hostname—one HTTP and one HTTPS, or one proxied and one direct—can produce different routes.

Do not construct an `HttpRoute` from just a hostname and assume it matches an HTTPS/mTLS client. Route overrides and metrics must use **the exact route HttpClient actually resolves**, or per-route limits may be silently ignored.

### 4.4. Per-Route Does Not Mean Per-Tenant or Per-Operation

If two customers invoke `CancelOrder` and `GetOrder` against the same HTTPS endpoint, they typically compete for the same per-route cap. When you need separate quotas per tenant or operation, use an application-level bulkhead/semaphore, rate limiting, or separate transport profiles per policy; do not rely on `SOAPAction` to carve up pool routes.

## 5. `connectionRequestTimeout`: Waiting to Be Granted a Connection

**`connectionRequestTimeout`** is how long a request may wait to lease a connection from the manager. Apache HttpClient 5 API:

```java
RequestConfig requestConfig = RequestConfig.custom()
    .setConnectionRequestTimeout(Timeout.ofMilliseconds(250))
    .build();
```

Meaning:

1. The SOAP call requests a connection for the route.
2. The pool tries to hand out an idle connection or a slot to open a new one.
3. If none is available due to caps, the request waits.
4. If no connection is granted before the lease deadline, the attempt fails at the **pool layer**.
5. The partner has **likely received no SOAP request** from that failed attempt.

Under some Apache HttpComponents Core versions, the underlying cause may be `org.apache.hc.core5.http.ConnectionRequestTimeoutException`. Spring-WS may wrap `IOException` in a transport exception; diagnose via the cause chain and metrics rather than relying solely on a message string.

### 5.1. Scenario: Three Requests with Only Two Pool Slots

```text
maxConnTotal    = 2
maxConnPerRoute = 2
lease timeout   = 150 ms

Request A: holds connection #1 for 800 ms
Request B: holds connection #2 for 800 ms
Request C: arrives while A and B hold connections
```

If A and B remain busy after 150 ms, C fails to lease a connection before the deadline and is rejected **before sending HTTP**. If a connection is returned after 80 ms, C proceeds.

### 5.2. Why `setConnectTimeout` Cannot Substitute

`connectTimeout` governs establishing a new connection; `connectionRequestTimeout` governs waiting for permission to use a pooled connection. A request waiting in the pool queue has not started connecting yet. Lowering connect timeout therefore does not bound pool-lease queueing.

### 5.3. Zero or Infinite Timeout Should Not Be the Default

In many Apache HttpClient timeout configurations, zero can be interpreted as infinite. Verify the semantics of your exact version; **never pick 0 just to let requests wait forever**. On a synchronous server, infinite waits rapidly exhaust worker threads and trigger cascading failures.

An illustrative starting point for an interactive SOAP call might be 100–500 ms, yet the real value must come from **deadlines, request rate, partner latency, and load tests**. No single number fits every enterprise.

## 6. Distinguishing Lease, Connect, Socket, Response, and Overall Deadlines

| Mechanism | Typical HttpClient 5 setting | What does it wait on? | Might the remote have received the SOAP? |
|---|---|---|---|
| Lease timeout | `RequestConfig.setConnectionRequestTimeout` | Pool granting a connection | Usually no |
| Connect timeout | `ConnectionConfig.setConnectTimeout` | Establishing a new connection | Usually SOAP Body not yet sent |
| Socket timeout | `ConnectionConfig.setSocketTimeout` | Socket I/O operations | Possibly yes |
| Response timeout | `RequestConfig.setResponseTimeout` | Waiting for HTTP response from endpoint | **Possibly yes** |
| Overall deadline | Application boundary/cancellation policy | Entire call including retries | Depends on stage |

A SOAP call typically breaks down across multiple phases:

```text
T_total ≈ T_lease_wait + T_connect_and_TLS
        + T_request_transfer + T_remote_processing
        + T_response_transfer + T_XML_processing
        + T_retries_and_backoff
```

This is a model for measurement, not a deadline equation enforced by HttpClient. Steps such as DNS/TLS, redirects, re-execution, and marshal/unmarshal do not necessarily fit neatly inside individual timeouts.

### 6.1. Response Timeout Is Not an End-to-End Deadline

Apache HttpClient explicitly notes that `responseTimeout` is not an absolute deadline; automatic re-execution or transport differences can push total elapsed time past it. Never add lease + connect + response timeouts and assume an HTTP call always finishes within that sum.

For a service with a 4-second SLO, you might start with lease=200ms, connect≈800ms, response≈2.5s, leaving margin for TLS/serialization/overhead; then test overall call deadlines and cancellation independently.

### 6.2. Classifying Errors Accurately

| Observation | Likely suspect |
|---|---|
| Rising `pending`, frequent lease timeouts | Pool contention/caps |
| Connect timeouts while `pending` stays low | DNS/TCP/proxy/TLS to partner |
| Response timeout after SOAP request was sent | Slow partner or network drop post-send |
| SOAP Fault `Receiver/Server` from partner | Server sent a SOAP error message |
| HTTP 500 returning HTML | Gateway/transport, not valid SOAP Fault XML |
| `No endpoint mapping found` from partner | QName/operation/WSDL mismatch, not the pool |

Specifically, a response timeout **does not prove the partner did not execute the transaction**. A state-changing request may succeed on the partner side while the response arrives too late.

## 7. Generations of Spring-WS Senders and HttpClient

| Stack | Sender / API | Notes |
|---|---|---|
| Legacy Spring-WS + Apache HttpClient 4 | `HttpComponentsMessageSender` | Uses `org.apache.http.*` and HttpClient 4 pool/timeout APIs |
| Spring-WS 4.0.x + Apache HttpClient 5 | `HttpComponents5MessageSender` | Convenience API and version-specific custom client |
| Spring-WS 4.1.x + custom Apache HttpClient 5 | `SimpleHttpComponents5MessageSender` | Accepts a fully constructed HttpClient |
| Sender using `HttpURLConnection` | `HttpUrlConnectionMessageSender` | Not equivalent to Apache's per-route/total pool |

Apache 5 packages are typically `org.apache.hc.client5.*` and `org.apache.hc.core5.*`, **not** generation 4's `org.apache.http.*`.

Spring-WS 4.1.x docs mark certain ways of passing a custom `HttpClient` into `HttpComponents5MessageSender` as deprecated and introduce `SimpleHttpComponents5MessageSender` when controlling the client yourself. **Check your active BOM/version** before copying snippets.

The Java examples below target **Spring-WS 4.1.x with Apache HttpClient 5.x classic/blocking I/O**. They are not meant for reactive Netty, HttpClient 4, or REST client libraries.

## 8. Complete Configuration Example: Apache Pool, HttpClient, and `WebServiceTemplate`

### 8.1. Connection Manager Bean

```java
package org.example.orders.soap.client;

import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class PartnerSoapTransportConfig {

    @Bean(destroyMethod = "")
    public PoolingHttpClientConnectionManager partnerPool() {
        ConnectionConfig config = ConnectionConfig.custom()
            .setConnectTimeout(Timeout.ofSeconds(2))
            .setSocketTimeout(Timeout.ofSeconds(6))
            .setTimeToLive(TimeValue.ofMinutes(5))
            .setValidateAfterInactivity(TimeValue.ofSeconds(2))
            .build();

        return PoolingHttpClientConnectionManagerBuilder.create()
            .setMaxConnTotal(32)
            .setMaxConnPerRoute(8)
            .setDefaultConnectionConfig(config)
            .build();
    }
}
```

Meaning:

- `setMaxConnTotal(32)` is the global pool ceiling.
- `setMaxConnPerRoute(8)` is the default cap per route.
- `setConnectTimeout(2s)` guards connection setup; `setSocketTimeout(6s)` governs socket I/O.
- `setTimeToLive(5m)` caps connection lifetime so sockets are not reused indefinitely.
- `setValidateAfterInactivity(2s)` checks long-idle connections before reuse.

**Why `destroyMethod=""`?** In this pattern, the manager is owned by the `HttpClient` created in the sender bean below. We prevent Spring from closing the manager independently before or outside the `HttpClient`'s lifecycle. If you change bean wiring, ensure **a single clear owner** closes connections at shutdown.

### 8.2. Sender Bean with `connectionRequestTimeout`

Add to the **same** `PartnerSoapTransportConfig` class (do not create a duplicate class name):

```java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;
import org.springframework.ws.transport.http.HttpComponents5ClientFactory;
import org.springframework.ws.transport.http.SimpleHttpComponents5MessageSender;

@Bean
public SimpleHttpComponents5MessageSender partnerSender(
        PoolingHttpClientConnectionManager partnerPool) {

    RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofMilliseconds(250))
        .setResponseTimeout(Timeout.ofSeconds(6))
        .build();

    CloseableHttpClient client = HttpClients.custom()
        .setConnectionManager(partnerPool)
        .setDefaultRequestConfig(requestConfig)

        // Strip HTTP framing headers that the SOAP stack may have set early.
        .addRequestInterceptorFirst(
            new HttpComponents5ClientFactory.RemoveSoapHeadersInterceptor())

        .evictExpiredConnections()
        .evictIdleConnections(TimeValue.ofSeconds(30))

        // Do not auto-replay SOAP POSTs lacking an idempotency policy.
        .disableAutomaticRetries()
        .build();

    return new SimpleHttpComponents5MessageSender(client);
}
```

API breakdown:

- `RequestConfig.setConnectionRequestTimeout(...)`: **caps how long a call waits to lease a connection from the pool**.
- `RequestConfig.setResponseTimeout(...)`: wait limit for the HTTP response per HttpClient semantics.
- `ConnectionConfig.setConnectTimeout(...)`: establishing a new connection.
- `ConnectionConfig.setSocketTimeout(...)`: base I/O timeout.
- `SimpleHttpComponents5MessageSender(client)`: uses the preconfigured `HttpClient` without overriding its timeouts/pool.
- `HttpComponents5ClientFactory.RemoveSoapHeadersInterceptor`: strips `Content-Length`/`Transfer-Encoding` that the SOAP stack may pre-set, avoiding framing conflicts in HttpClient. It does **not** remove `SOAPAction` or WS-Security Headers.
- `evictIdleConnections(...)` and `evictExpiredConnections()`: clean up idle/expired connections; may spawn background resources that must be shut down properly.

In Spring-WS 4.1.x, the sender implements `DisposableBean`. Verify in your running version that `destroy()` closes the underlying client and its owned manager on context shutdown. **Do not also register the same `HttpClient` as a separate bean with an independent destroy callback** unless sharing/ownership is explicit; never close the client after individual requests.

### 8.3. `WebServiceTemplate` Bean with JAXB/OXM

Add the following beans to the corresponding configuration:

```java
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Bean
public Jaxb2Marshaller partnerMarshaller() {
    Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
    marshaller.setContextPath("org.example.partner.contract.v1");
    return marshaller;
}

@Bean
public WebServiceTemplate partnerTemplate(
        Jaxb2Marshaller partnerMarshaller,
        SimpleHttpComponents5MessageSender partnerSender) {

    WebServiceTemplate template = new WebServiceTemplate();
    template.setMarshaller(partnerMarshaller);
    template.setUnmarshaller(partnerMarshaller);
    template.setMessageSender(partnerSender);
    template.setDefaultUri("https://partner.example.org/soap/orders");
    return template;
}
```

Generated JAXB classes/`ObjectFactory` matching the partner's XSD are required. If XJC maps the root via `JAXBElement` instead of `@XmlRootElement`, the client must marshal the right root; the pool does not fix JAXB binding.

Configure `WebServiceTemplate` **once**, then share it after initialization. Never create a new `HttpClient`/pool inside each `marshalSendAndReceive(...)`, which defeats connection reuse and prevents individual pool caps from protecting total JVM connections.

### 8.4. Calling SOAP Through the Shared Pool

```java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public final class PartnerOrdersClient {
    private final WebServiceTemplate template;

    public PartnerOrdersClient(WebServiceTemplate template) {
        this.template = template;
    }

    public Object getOrder(Object jaxbRequest) {
        return template.marshalSendAndReceive(
            jaxbRequest,
            new SoapActionCallback("urn:partner:orders:GetOrder"));
    }
}
```

Returning `Object` here only illustrates the send site; production code should return typed models and handle SOAP Faults and transport exceptions explicitly. `SOAPAction` must come from the WSDL binding, never inferred from Java method names. Multiple concurrent callers share template → sender → `HttpClient` → pool.

## 9. Configuring Limits for a Specific Route

Apache's manager exposes `setMaxPerRoute(HttpRoute, int)`. Crucially, **the route override must match the exact route key in use**.

Example solely for **direct plain HTTP without TLS or proxy** against a local stub:

```java
import org.apache.hc.client5.http.HttpRoute;
import org.apache.hc.core5.http.HttpHost;

HttpHost target =
    new HttpHost("http", "legacy.test.example.org", 8080);

HttpRoute directHttp = new HttpRoute(target);
partnerPool.setMaxPerRoute(directHttp, 3);
```

This is a **fragment** to run once `partnerPool` is constructed and before load testing. `new HttpRoute(target)` in Apache HttpClient 5 represents a direct/insecure route; never pass it for HTTPS/proxied tunnels expecting it to match the real route.

For HTTPS/mTLS or proxies, inspect the exact route built by HttpClient's route planner (including secure/tunnel/proxy attributes), then apply the override and verify with `pool.getStats(actualRoute)`. An override on a **mismatched** route leaves real traffic unaffected.

A per-route cap is also not a quota per user, tenant, SOAP operation, or `SOAPAction`. Business-level fairness requires bulkheads/limiters above transport.

## 10. Keep-Alive, TTL, Stale Checks, and Idle Eviction

Pooling pays off when connections are reused, yet unusable connections must be purged:

| Concept | Meaning | What it is **not** |
|---|---|---|
| HTTP keep-alive | Permits reusing a connection after handling a response | Guarantee a connection stays open forever |
| TTL (*time to live*) | Max age a connection remains eligible for reuse per policy | Timeout of a single SOAP call |
| Idle eviction | Closes connections idle for too long | Changes `maxPerRoute` |
| Validate after inactivity | Checks whether an idle connection went stale before leasing it | Guarantee a socket never resets |
| TCP/TLS keepalive | OS/protocol liveness mechanism | SOAP WS-Security message signing |

For example, a partner or load balancer may close sockets after 45 seconds of idle time while the client keeps connections for 10 minutes. The first request after an idle period can hit `Connection reset`. Align `validateAfterInactivity`, idle eviction, and TTL with your infrastructure.

Do not blame every reset on stale connections: network drops, proxies, mTLS, upstream restarts, or partner overload can also cause resets. Test TLS, connect, and response phases independently.

### 10.1. Background Resources Must Be Cleaned Up at Shutdown

HttpClient eviction methods can schedule background work. Apache recommends closing `CloseableHttpClient` to stop background resources. With a shared manager, evictors and ownership behave differently; maintain a single owner and prevent one sender from closing a manager still used by another sender.

**Never close the pool inside a per-request `finally` block.** The pool lifecycle matches the Spring `ApplicationContext` or transport profile, not a single SOAP call.

## 11. Sizing by Throughput and Connection Hold Time

An **average-case** guideline from Little's Law:

\[
L \approx \lambda \times W
\]

where:

- `L`: average number of active calls.
- `λ`: request rate (calls/second).
- `W`: average time each call holds the resource (seconds).

Suppose a partner receives 40 requests/second with an average connection lease duration of 0.30 seconds:

\[
L \approx 40 \times 0.30 = 12
\]

At steady state, average concurrency is roughly 12 calls. That **does not guarantee** a per-route cap of 12 is enough: traffic bursts and p95/p99 tail latency drive instantaneous concurrency much higher. Measure in practice and leave controlled headroom.

| Partner | Observed rate | Average lease time | Approximate average in-flight |
|---|---:|---:|---:|
| Orders | 40 calls/s | 0.30 s | 12 |
| Pricing | 10 calls/s | 0.20 s | 2 |
| Legacy reporting | 5 calls/s | 1.00 s | 5 |

A summed average of ≈19 does not mean `maxTotal=19` is production-ready. Account for bursts, backend capacity, tail latency, and thread/memory budgets; slow Reporting traffic can still contend with critical Orders traffic.

### 11.1. Balancing Global and Per-Route Caps

- `maxTotal=200`, `maxPerRoute=1`: each route is still limited to 1 connection.
- `maxTotal=20`, `maxPerRoute=16`: one slow route can monopolize most of the total pool.
- `maxTotal=32`, `maxPerRoute=8`: each route caps at 8; if one route needs 20 concurrent calls, requests wait or need a different transport design.

### 11.2. Do Not Forget Replica Count

If each instance sets `maxPerRoute=20` and you run 10 replicas, the cluster **can open roughly 200 connections** to the same partner when every replica hits its local ceiling. While global caps and route behavior affect the exact total, this illustrates that **one JVM's pool cap is not a cluster-wide limit**.

SLOs, partner quotas, HPA/autoscaling, and rate limiters must be designed together.

## 12. Pool Saturation, Pending Queues, and Backpressure

When a partner slows down, leased connections stay checked out longer, forcing subsequent requests to wait:

```mermaid
flowchart TD
    A["Incoming HTTP/API requests"] --> B["Worker threads"]
    B --> P["HTTP pool: route A max=8"]
    P -->|8 leased| R["Partner responds slowly"]
    B --> Q["Pending lease requests"]
    Q --> T{"Waited past connectionRequestTimeout?"}
    T -->|Yes| E["Lease timeout: no SOAP sent from this attempt"]
    T -->|No| G["Connection returned → send SOAP"]
```

Signs of pool saturation:

- `leased` pinned near per-route or `maxTotal` ceiling for sustained periods.
- `available` near 0 while `pending>0`.
- Lease timeout rate and p95/p99 request latency rising together.
- Worker threads blocked in synchronous calls, backing up upstream queues.
- Repeated timeouts and retries to the same partner amplifying pressure.

### 12.1. Raising Lease Timeout Does Not Add Capacity

Suppose a request has a 2-second business deadline and the partner already takes 1.8 seconds to process. Raising `connectionRequestTimeout` from 200 ms to 10 seconds lets requests sit in the queue past their deadline before ever being sent.

**Lease timeout is a queue bound**, not a throughput knob. Relieving saturation requires examining concurrency, actual connection needs, remote speed, cross-route fairness, and incoming request rates.

### 12.2. Bulkhead in Front of the HTTP Pool

One option is capping concurrent calls to a partner in the application via a semaphore or bulkhead library. Illustrative example:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class PartnerBulkhead {
    private final Semaphore permits = new Semaphore(8);

    public <T> T call(Callable<T> task) throws Exception {
        boolean entered;
        try {
            entered = permits.tryAcquire(100, TimeUnit.MILLISECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw e;
        }

        if (!entered) {
            throw new PartnerBusyException("Partner capacity exhausted");
        }

        try {
            return task.call();
        } finally {
            permits.release();
        }
    }
}
```

This is an architectural pattern; import `java.util.concurrent.Callable`, define `PartnerBusyException`, and add appropriate metrics and exception mapping. A permit count of 8 is illustrative. In production, you can use Resilience4j Bulkhead or equivalent alongside error budgets and integration tests.

A bulkhead throttles concurrent calls **before** workers enter the Apache pool queue. Keep `connectionRequestTimeout` on the pool as a secondary safeguard. Note that an in-JVM semaphore is not a cluster-wide limit.

### 12.3. Queueing Fairness Is Not Guaranteed by Default

If route A has 100 pending requests and route B has 1, Apache's pool uses its own scheduling policy. Never assume strict FIFO or absolute fairness without verifying your version and configuration. Run burst/priority tests or isolate pools when a slow partner could starve critical flows.

## 13. Retries and SOAP Operation Safety

A connection acquisition failure usually means that attempt never sent an HTTP request. By contrast, a **response timeout after sending POST** can occur even when the partner processed the request successfully.

| Failure | Might the remote have executed business logic? | Handling direction |
|---|---|---|
| Lease timeout before acquiring connection | Usually no request sent by that attempt | Bounded retry if deadline remains |
| Connect failure | Usually SOAP Body not transmitted | Check DNS/network/TLS/proxy and backoff |
| Response timeout after sending SOAP | **Possibly already executed** | Retry only per idempotency contract |
| Business SOAP Fault | Remote returned structured error | Inspect error code; do not retry blindly |
| HTTP 503 / gateway reset | Processing state may be uncertain | Policy depends on operation and attempt history |

A read operation like `GetOrder` is far safer to retry than state-changing operations like `CreatePayment` or `CancelOrder`. Mutating operations require a request identifier, idempotency key, or real status lookup before re-sending.

### 13.1. Do Not Let the HTTP Layer Replay Requests Unintentionally

In section 8, we included:

```java
.disableAutomaticRetries()
```

This states that the application does not want HttpClient replaying SOAP POSTs behind the business layer's back. It does not claim **all** retries must be disabled in every product; it is a safe baseline for non-idempotent operations.

When enabling retries:

1. Retry only genuinely recoverable exceptions/statuses.
2. Bound attempt counts and total deadline.
3. Use exponential backoff and jitter.
4. Never raise concurrency while the pool or partner is saturated.
5. Align idempotency and timeout semantics in the partner contract.
6. Track request IDs and retry rates to spot duplicate effects.

Never pair a tiny `connectionRequestTimeout` with unbounded retries, creating a **pool-thrashing retry loop**.

## 14. Observing Metrics: `leased`, `available`, `pending`, `max`

Because `partnerPool` in section 8 is a Spring bean, you can inject it to read metrics:

```java
import org.apache.hc.core5.pool.PoolStats;

PoolStats s = partnerPool.getTotalStats();

int leased = s.getLeased();
int idle = s.getAvailable();
int pending = s.getPending();
int capacity = s.getMax();
```

This is a code fragment; `partnerPool` is declared/injected in the application. Expose metrics via Micrometer gauges or scheduled monitoring with normalized partner/client labels.

For the **direct HTTP route** from section 9:

```java
HttpRoute directHttpRoute = new HttpRoute(
    new HttpHost("http", "legacy.test.example.org", 8080));

PoolStats routeStats = partnerPool.getStats(directHttpRoute);
```

For HTTPS/proxy routes, do not use the illustrative key above; pass the exact route used by HttpClient, cross-checking `getRoutes()` and the route planner policy. Never log sensitive hostnames or URLs with query tokens when compliance policies forbid it.

### 14.1. Metrics to Track

| Metric | Unit / labels | Meaning |
|---|---|---|
| `http.pool.leased` | Connection manager + route | Connections currently in use |
| `http.pool.available` | Connection manager + route | Reusable idle connections |
| `http.pool.pending` | Connection manager + route | Waiting lease requests |
| `http.pool.max` | Connection manager + route | Capacity ceiling |
| `soap.outbound.duration` | Partner + operation | Time from call start to outcome |
| `soap.outbound.lease_timeout` | Partner/route | Failures to lease a connection |
| `soap.outbound.connect_error` | Partner/route | Network/connection setup failures |
| `soap.outbound.response_timeout` | Partner/operation | No response within limit |
| `soap.outbound.soap_fault` | Fault code | Partner returned a SOAP Fault |
| `soap.outbound.retry_count` | Partner/operation | Extra load driven by retries |
| `soap.outbound.inflight` | Partner | In-flight application calls |

**Never merge SOAP Fault counts with transport timeout counts.** One is a remote SOAP error response; the other may be local pool saturation before sending anything.

### 14.2. Trend-Based Alerting

Warning signs to watch:

- `pending>0` sustained across multiple sampling intervals.
- `leased/max` persistently high **while** latency and error rates climb.
- Route A consuming most of `maxTotal`, starving Route B.
- Lease timeouts spiking after deploys changing replica counts or traffic bursts.
- `Connection reset` errors right after long idle periods.

A single snapshot of `available=0` or `leased>0` **is not automatically an incident**. Evaluate alongside request rate, latency, partner health, and duration of the condition.

### 14.3. Avoid High Cardinality and Data Exposure

Use fixed or allowlisted partner/route labels; never place `orderId`, `customerId`, raw SOAP Bodies, tokens, WS-Security signatures, or full URIs with secret query strings into metric labels. For client-supplied correlation IDs in logs, sanitize characters/length and guard against log injection.

## 15. One Shared Pool vs. Separate Pools per Partner

A single shared `PoolingHttpClientConnectionManager` across multiple routes shares resources efficiently, yet introduces coupling because `maxConnTotal` spans the whole manager.

| Approach | Pros | Risks / costs |
|---|---|---|
| One pool, multiple routes | Saves socket overhead, easy global budget | One slow route can starve global slots |
| Separate pool per partner/priority | Isolates timeouts, TLS/mTLS, connection budgets | More resources and lifecycles to manage |
| One pool + per-operation bulkhead | Combines reuse with business concurrency limits | Requires aligning policies at both layers |
| Multiple pools by trust boundary | Separates certs/truststores/credentials | Must sum connections across the process/cluster |

Illustrative profiles:

```text
Orders partner:
  maxTotal=32; maxPerRoute=8; leaseWait=250ms

Legacy reporting:
  maxTotal=8; maxPerRoute=4; leaseWait=500ms

Payment gateway:
  maxTotal=16; maxPerRoute=8; leaseWait=100ms
  dedicated mTLS profile; contract-defined idempotency + retries
```

Never copy these numbers into production without testing. If Partner B handles at most 5 concurrent requests, setting per-route to 50 overloads it instead of improving throughput.

### 15.1. Splitting Pools Does Not Replace Rate Limiting

A pool bounds active connections, **not** requests/second or transaction volume. If the remote enforces a request-rate quota, add a rate limiter. If the quota spans tenants or a cluster, coordinate outside a single JVM.

### 15.2. Never Create a Pool per Request

Anti-pattern:

```java
public Object invoke(Object request) {
    // Illustrative anti-pattern: creating an HTTP client/sender per call.
    var sender = new HttpComponents5MessageSender();
    var template = new WebServiceTemplate();
    template.setMessageSender(sender);
    return template.marshalSendAndReceive(request);
}
```

This snippet lacks URI/JAXB setup and is not runnable; it solely illustrates a lifecycle mistake. Giving every request its own pool eliminates any meaningful global connection budget and breaks persistent keep-alive reuse.

Use Spring singleton senders/clients per transport profile with immutable post-init configuration.

## 16. Environment Configuration Instead of Hardcoding

Externalize pool and timeout settings:

```yaml
soap:
  partner:
    uri: ${SOAP_PARTNER_URI:https://partner.example.org/soap/orders}
    pool:
      max-total: 32
      max-per-route: 8
    timeouts:
      lease: 250ms
      connect: 2s
      response: 6s
      socket: 6s
    connection:
      ttl: 5m
      validate-after-inactivity: 2s
      evict-idle-after: 30s
```

**This is a custom property namespace**, not properties Spring Boot automatically applies to Apache HttpClient. Bind them with `@ConfigurationProperties` and feed the values into the builders from section 8.

### 16.1. Strongly Typed Configuration Record

```java
import java.net.URI;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "soap.partner")
public record PartnerSoapProperties(
    URI uri,
    Pool pool,
    Timeouts timeouts,
    Connection connection
) {
    public record Pool(int maxTotal, int maxPerRoute) {}
    public record Timeouts(
        Duration lease,
        Duration connect,
        Duration response,
        Duration socket
    ) {}
    public record Connection(
        Duration ttl,
        Duration validateAfterInactivity,
        Duration evictIdleAfter
    ) {}
}
```

Enable binding via `@EnableConfigurationProperties(PartnerSoapProperties.class)` or configuration-properties scanning. Then map the bound `Duration` values to Apache `Timeout`/`TimeValue` using the proper APIs; declaring the record **does not configure the pool on its own**.

Fail fast when:

- `uri` is empty or outside the allowlist; production uses HTTPS.
- `maxTotal>0`, `maxPerRoute>0`, and values make sense by design.
- Timeouts are finite and positive per SLA.
- External requests cannot arbitrarily override the destination URL (SSRF risk).
- Secrets/truststore passwords or sensitive paths are never logged.

### 16.2. Local, Staging, and Production Have Different SLOs

- Local: HTTP stubs can reproduce saturation deterministically.
- Staging: mirrors production TLS/mTLS, proxies, WSDL/XSD, and key traffic patterns.
- Production: sized for committed quotas, autoscaling, monitoring, and fallback/bulkhead policies.

Runtime pool changes require careful planning: avoid swapping managers while calls are in flight or closing sockets actively used by other requests.

## 17. TLS, DNS, Proxies, and WS-Security

### 17.1. HTTPS and mTLS

In enterprise integrations, outbound SOAP commonly requires HTTPS or mutual TLS. A custom `HttpClient` must enforce:

- Valid CA/truststore with hostname verification enabled.
- Client certificate/private key when the partner mandates mTLS.
- Policy-compliant TLS versions/ciphers.
- Certificate rotation plans for swapping transport profiles/connection pools.
- HTTP proxies, `CONNECT` tunnels, and proxy authentication when required by the network.

**Never use trust-all SSL or disable hostname verification** just to get past handshake errors. That is a security vulnerability, not a fix for pool timeouts.

### 17.2. DNS Changes and TTL

A persistent connection stays tied to the IP address of its open TCP socket even if DNS records change. Connection TTL and idle eviction shorten how long stale connections persist, though failover must be verified on real infrastructure. Connect timeout may not cover all DNS/TLS delays depending on providers/proxies; manage overall deadlines separately.

### 17.3. Never Confuse TLS with WS-Security

- The pool manages transport connections.
- TLS/mTLS protects the network channel and can authenticate endpoints.
- WS-Security protects SOAP messages/headers via signatures, encryption, timestamps, and tokens.
- JAXB/XSD validation enforces the XML contract.
- SOAP Faults convey application/protocol errors.

Pool tuning must never disable `SOAPAction`, WS-Security headers, or validation. A request that obtains a connection yet is rejected by a SOAP security interceptor is **not a lease timeout**.

## 18. Testing Real Concurrency: SOAP Mocks Are Not Enough

`MockWebServiceServer` verifies that `WebServiceTemplate` emits the right XML and `SOAPAction` and handles responses/faults per contract without remote HTTP. Yet it **does not prove** pool leasing, TCP reuse, TLS, or `connectionRequestTimeout`. Testing the pool requires a real HTTP server (stub/embedded server) where latency and concurrency can be controlled.

### 18.1. Deterministic Lease Timeout Scenario

Setup:

```text
maxTotal=1
maxPerRoute=1
connectionRequestTimeout=150ms
responseTimeout=3s
```

Steps:

1. Stand up a SOAP stub handler that receives request A and holds the response behind a synchronization latch.
2. Send A from one thread; wait until **the stub confirms it received A**, proving the connection is leased.
3. Send B from another thread to the **same route** while A has not returned.
4. Assert B fails to acquire a connection before the lease timeout expires.
5. Verify the stub **never received B** before B errored.
6. Release A's response, then verify B or a subsequent request C succeeds if still within deadline.
7. Assert pool stats return to baseline (`leased` drops back) with no leaks.
8. Close `HttpClient` when the test context shuts down.

**Never call `Thread.sleep(100)` assuming A has leased the connection.** Thread scheduling variance makes such tests flaky; synchronize on observable state via latches/awaits.

### 18.2. Verifying `maxTotal` vs. `maxPerRoute`

Stand up two HTTP stub destinations on two distinct routes:

```text
maxTotal=3
maxPerRoute=2
A: 2 slow requests
B: 2 slow requests
```

Hold the responses and observe that at any instant total leased ≤3 and per-route leased ≤2. The fourth request must wait or fail with a lease timeout if no connection frees in time. Never assume A/B requests are served in strict FIFO order unless verified by pool policy.

### 18.3. Verifying Keep-Alive and Stale Recovery

- Send sequential SOAP calls through a shared `WebServiceTemplate`.
- Count new TCP connections on the stub compared to HTTP request count.
- Have the stub close an idle socket, wait briefly, and send another request to observe stale handling.
- Simulate resets, connect failures, and response delays as separate cases.
- Verify `getTotalStats().getLeased()` does not stay stuck at max when idle.

### 18.4. Parallel Contract and Security Testing

Alongside pooling tests, continue verifying:

- SOAP 1.1/1.2 Envelopes and content types per WSDL.
- JAXB/XSD requests/responses and fault detail namespaces.
- Cross-stack interoperability clients.
- TLS/mTLS trust chains, hostname verification, expired/rotated certificates.
- Negative WS-Security token/signature/timestamp cases.
- State-changing operations protected by idempotency before retries.

An HTTP 500 carrying a valid SOAP Fault is fundamentally different from an HTTP 500 HTML gateway error or a pool lease failure.

## 19. Recommended Test Matrix

| # | Scenario | Expected outcome |
|---|---|---|
| 1 | Single SOAP request, pool has slots | Succeeds, `pending=0` |
| 2 | Two requests same route, `maxPerRoute=2` | Both lease connections concurrently |
| 3 | Third request while two are leased | Waits or hits lease timeout |
| 4 | `maxTotal=100` but `maxPerRoute=2` | Route still capped at 2 |
| 5 | Two routes demanding total > `maxTotal` | Global cap constrains total |
| 6 | `available=0` while quota remains | Opens new connection |
| 7 | Sustained `pending>0` under load | Metrics and alerts flag congestion |
| 8 | Lease timeout before HTTP send | Stub receives no request from that attempt |
| 9 | Connect timeout | Classified accurately as connect error |
| 10 | Response timeout | Remote may have already received request |
| 11 | Remote sends SOAP Fault | Parsed as Fault, not lumped into pool failure |
| 12 | HTTP 503/HTML from gateway | Never treated as SOAP Fault XML |
| 13 | Sequential reuse | No new TCP socket per call when reusable |
| 14 | Stale socket after long idle | Pool recovers and replaces broken connection |
| 15 | Client shutdown | Connections and evictor resources released |
| 16 | Scale out replicas | Total transport capacity accounted cluster-wide |
| 17 | Slow partner | Bulkhead prevents unbounded queueing |
| 18 | Retry mutating operation | Protected by idempotency and retry budget |
| 19 | Wrong HTTPS certificate | Rejected; TLS never bypassed |
| 20 | Invalid WS-Security signature | Rejected at security layer |
| 21 | SOAP request fails XSD | Domain logic not invoked |
| 22 | Wrong WSDL endpoint/proxy URL | Routing error distinguished from pool |
| 23 | Two SOAP operations on same route | No automatic quota split by `SOAPAction` |
| 24 | Route override mismatches TLS/proxy | Test catches ineffective override |

## 20. Common Symptoms and Investigation Steps

| Symptom | Possible cause | What to inspect |
|---|---|---|
| High `pending`, `leased≈maxPerRoute` | Single destination saturated | Request rate, response latency, per-route cap |
| `leased≈maxTotal` across routes | Global pool exhausted | Cross-route isolation and global capacity |
| Rising connection request timeouts | Waiting too long for lease | Per-route stats, concurrency |
| Connect timeouts, low `pending` | Network/proxy/DNS/TLS | TCP route and certificates |
| Response timeout | Slow upstream or stalled response | Server latency; check if request was sent |
| Connection reset after idle | Stale keep-alive | TTL, validation after inactivity, LB idle timeout |
| Pool has available connections yet calls are slow | JAXB, WS-Security, remote processing | Per-phase timing |
| `leased` stuck at max with no active calls | Response/connection lifecycle leak | Stream/HTTP response consumption |
| Raising pool does not raise throughput | Partner overloaded | Quotas, p95 latency, backoff |
| Duplicate requests on timeout | Retries without idempotency | Key/operation semantics |
| WSDL returns 404 | Metadata URL/servlet/proxy | Not a pool lease issue |
| Business SOAP Fault | Partner rejected per contract | Fault code/detail XSD/WSDL |

### Diagnostic Workflow

1. Determine whether the error is on the **outbound SOAP client** or inbound Spring-WS server.
2. Measure acquire/connect/response/unmarshal timings and inspect the exception cause chain.
3. Check total and per-route `leased`, `available`, `pending`, and `max`.
4. Check traffic volume, p95/p99 latency, retry rates, and replica count.
5. Distinguish per-route caps, global caps, bulkheads, and partner capacity.
6. Change **one parameter at a time**, re-test under load, and re-verify WSDL/SSL/security.
7. Add regression tests for the saturation and transport errors reproduced.

## 21. Hands-On Exercise

Build a mock Spring-WS client calling a partner `GetOrder` operation against a SOAP HTTP stub capable of holding responses:

1. Create a simple XSD/WSDL, generate JAXB request/response types, and configure `WebServiceTemplate`.
2. Configure a pool with `maxTotal=3`, `maxPerRoute=2`, `leaseTimeout=200ms`.
3. Hold two concurrent requests on the same route; confirm with a latch that both reached the stub.
4. Send a third request and verify it hits a lease timeout **before** reaching the stub.
5. Release one response and send another request; verify connection reuse.
6. Raise `maxTotal` to 50 while keeping `maxPerRoute=2`; explain why Route A's concurrency does not increase.
7. Add Route B and prove `maxTotal=3` still caps total connections across both routes.
8. Experiment with 100ms, 250ms, and 2s lease timeouts; measure pending counts and tail latency.
9. Simulate remote response delay; distinguish response timeouts from lease timeouts.
10. Simulate closing an idle socket; verify stale-connection recovery.
11. Add an application bulkhead; verify early rejection when the partner saturates.
12. Return a valid SOAP Fault and an HTML 503; verify the client classifies both cleanly.
13. Verify TLS/mTLS and SOAP WS-Security in staging if mandated by contract.
14. Calculate cluster-wide connection capacity across replicas given SLAs and partner quotas.
15. Add pool-leasing/metrics tests into CI or a suitable performance regression suite.

### Self-Check Questions

1. Why doesn't `maxConnTotal=100` allow one route to exceed `maxConnPerRoute=2`?
2. Does `available=0` always mean the pool is exhausted?
3. Does `connectionRequestTimeout` bound DNS/TLS wait times?
4. At which step do `connectTimeout` and `responseTimeout` differ from lease timeout?
5. Why does a response timeout not prove the remote did not process the SOAP request?
6. Do two `SOAPAction` values targeting the same URL get separate pool routes?
7. What goes wrong when overriding an HTTPS/proxied route with a direct/insecure `HttpRoute`?
8. Why should `WebServiceTemplate` be shared rather than instantiated per call?
9. How do TTL, idle eviction, and stale validation differ in purpose?
10. Why can increasing lease timeout worsen latency and queueing?
11. When should you split pools between two partners instead of raising `maxTotal`?
12. How does replica count impact cluster-wide connection limits?
13. Why is `MockWebServiceServer` insufficient for testing pooling?
14. What distinct problems do WS-Security, TLS, and HTTP pooling solve?
15. If SOAP returns a Server Fault while the pool is not saturated, should you immediately enlarge the pool?

## 22. Definition of Done

A SOAP client with HTTP connection pooling is integration-ready only when:

- [ ] Spring-WS and Apache HttpClient versions are locked without mixing HttpClient 4/5 APIs.
- [ ] `HttpClient`/message sender/pool are managed by the application lifecycle, never created per request.
- [ ] `maxTotal` and `maxPerRoute` are justified by traffic, p95/p99 latency, and partner quotas.
- [ ] HTTP routes accurately include scheme/host/port/proxy/TLS and are not confused with SOAP operations.
- [ ] `connectionRequestTimeout` is finite and applied on the exact `HttpClient` used by the sender.
- [ ] Connect/socket/response timeouts and overall deadlines are defined separately.
- [ ] Backpressure/bulkheads and retry budgets prevent unbounded queueing.
- [ ] Connection TTL, stale validation, idle eviction, and single-owner shutdown are configured.
- [ ] Custom HTTP clients strip SOAP framing headers safely without breaking `SOAPAction` or WS-Security.
- [ ] TLS/mTLS/truststore/hostname verification are enforced; trust-all is never used.
- [ ] JAXB/XSD and SOAP Fault contracts are tested independently from transport timeouts.
- [ ] Pool metrics `leased/available/pending/max` and trend alerts are active.
- [ ] Integration tests against an HTTP stub verify deterministic lease contention.
- [ ] Response timeout and stale-connection tests distinguish transport errors from SOAP Faults.
- [ ] Aggregate connection counts across all replicas are accounted for.
- [ ] Retries on state-changing operations strictly follow an idempotency contract.
- [ ] Client interoperability tests run against real WSDL/XSD and SOAP versions.

**Remember:** connection pools enable socket reuse and cap HTTP concurrency. **Per-route limits** protect individual destinations, while **`connectionRequestTimeout` bounds how long a request waits for a connection lease**. Only by combining all three with deadlines, backpressure, telemetry, and proper SOAP/TLS/WS-Security controls will an integration stay resilient under growing traffic.

## 23. References

- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/): `WebServiceTemplate`, HTTP transports, and contract-first SOAP.
- [Spring-WS 4.1 — SimpleHttpComponents5MessageSender](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/transport/http/SimpleHttpComponents5MessageSender.html): using a preconfigured Apache `HttpClient`.
- [Spring-WS 4.1 — HttpComponents5MessageSender](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/transport/http/HttpComponents5MessageSender.html): convenience settings and notes on custom `HttpClient`.
- [Spring-WS 4.1 — HttpComponents5ClientFactory](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/transport/http/HttpComponents5ClientFactory.html): HTTP SOAP framing interceptor helper.
- [Apache HttpClient 5 — Connection management](https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html): per-route/total limits, keep-alive, TTL, and eviction.
- [Apache HttpClient 5 — PoolingHttpClientConnectionManagerBuilder](https://hc.apache.org/components/httpcomponents-client-5.4.x/5.4.4/httpclient5/apidocs/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManagerBuilder.html): pool caps.
- [Apache HttpClient 5 — RequestConfig.Builder](https://hc.apache.org/httpcomponents-client-5.6.x/5.6/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.Builder.html): connection request timeout and response timeout.
- [Apache HttpClient 5 — ConnectionConfig.Builder](https://hc.apache.org/components/httpcomponents-client-5.3.x/5.3.1/httpclient5/apidocs/org/apache/hc/client5/http/config/ConnectionConfig.Builder.html): connect/socket timeouts and connection TTL.
- [Apache HttpCore 5 — PoolStats](https://hc.apache.org/components/httpcomponents-core-5.0.x/5.0.4/httpcore5/apidocs/org/apache/hc/core5/pool/PoolStats.html): leased/available/pending/max.
- [Apache HttpClient 5 — HttpRoute](https://hc.apache.org/components/httpcomponents-client-5.4.x/5.4.4/httpclient5/apidocs/org/apache/hc/client5/http/HttpRoute.html): scheme, target, proxy, and direct/secure routes.
- [W3C — WSDL 1.1](https://www.w3.org/TR/wsdl.html): operations, SOAP bindings, and service addresses.
- [OWASP — Web Service Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Web_Service_Security_Cheat_Sheet.html): TLS and SOAP integration security.
