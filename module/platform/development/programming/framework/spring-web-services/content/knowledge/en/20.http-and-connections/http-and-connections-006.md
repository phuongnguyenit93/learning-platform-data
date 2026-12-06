# Connection Timeout, Response Read Timeout, and Overall Call Time Budget

## 1. Why Are Timeouts Part of SOAP Client Design?

In the **SPRING_WEB_SERVICES** module, systems are built **contract-first**: XSD/WSDL defines messages and interfaces, Spring Web Services (Spring-WS) provides endpoints and SOAP clients, JAXB/OXM maps Java–XML, while SOAP Faults, interceptors, XML security, WS-Security, and certificates make enterprise integration secure.

Even when a SOAP payload conforms to XSD and Java code invokes `marshalSendAndReceive` properly, a call can still **hang too long** because the network cannot connect, the server accepts the request without replying, the connection pool is exhausted, the TLS handshake stalls, or the client retries repeatedly.

A configuration like:

~~~java
sender.setConnectionTimeout(Duration.ofSeconds(3));
sender.setReadTimeout(Duration.ofSeconds(5));
~~~

**does not automatically mean** the entire SOAP call finishes within 8 seconds. Other unbounded steps may exist, or individual timeouts may reset per connection, per read, or per retry attempt.

Therefore, separate three distinct decisions:

1. **Connection timeout**: how long is the client willing to wait to establish a network connection?
2. **Response read timeout**: once connected, how long will the client wait for response data?
3. **Overall call time budget**: from the moment the application begins the operation until it returns a final result or failure, how much total time may be consumed?

This lesson belongs to the **HTTP and Connections** chapter and focuses on **Connection Timeout, Response Read Timeout, and Overall Call Time Budget** for a Spring-WS SOAP client.

### After This Lesson, You Will Be Able To

- Distinguish connect timeout, pool acquisition timeout, response/read timeout, and overall deadline.
- Model the phases DNS → pool → TCP → TLS → upload → server → download → JAXB.
- Configure the message sender on `WebServiceTemplate` without confusing it with JAXB/`SOAPAction`.
- Understand why individual timeouts do not automatically enforce a total cap.
- Design deadlines across retries and downstream services.
- Avoid unsafe retries on side-effecting SOAP operations.
- Test timeouts, SOAP Faults, slow responses, TLS errors, and connection pool exhaustion.
- Select operational metrics for enterprise SOAP services.

## 2. Which Steps Does a `marshalSendAndReceive` Call Actually Traverse?

Suppose the application calls a partner service:

~~~java
GetOrderResponseType response =
    partnerOrderClient.getOrder("ORD-2048");
~~~

Inside the adapter, Spring-WS may execute:

~~~java
Object result = template.marshalSendAndReceive(
    "https://partner.example.test/ws/orders",
    requestRoot,
    new SoapActionCallback(
        "urn:example:orders:action:GetOrder"
    )
);
~~~

The steps may include:

~~~mermaid
flowchart TD
    A["Start operation"] --> B["Build JAXB request and SOAP Envelope"]
    B --> C["SOAP callback / ClientInterceptor"]
    C --> D["Wait for connection from pool (if pooled)"]
    D --> E["DNS / route / proxy"]
    E --> F["TCP connect"]
    F --> G["TLS handshake / certificate verification"]
    G --> H["Send HTTP headers and SOAP body"]
    H --> I["Server processing / query / downstream calls"]
    I --> J["Wait for headers and read SOAP response"]
    J --> K["SOAP Fault / WS-Security verification"]
    K --> L["JAXB unmarshal / domain mapping"]
    L --> M["Operation complete"]
~~~

In practice, request/response streaming, TLS, and callbacks may interleave or execute lazily depending on the HTTP client and message factory. This diagram illustrates **time slices that must fit inside the budget**, rather than asserting an identical rigid execution order across all libraries.

### 2.1. Do Not Bound Only the HTTP Segment

If you measure only from `HttpClient.execute(...)` until headers arrive, you miss:

- JAXB request marshalling.
- Constructing SOAP Headers and computing WS-Security signatures.
- Waiting in thread queues or for a pool connection.
- Reading the full XML response.
- Verifying signatures/decryption and unmarshalling.
- Mapping the response to a domain object.
- Backoff delays and earlier retry attempts.

To the caller, all of these count toward the duration of **one business call**.

### 2.2. Timeout and Deadline Are Not the Same Concept

- **Relative timeout**: permits a phase to last at most some duration, e.g., a 2-second connect timeout.
- **Absolute deadline**: the latest point in time by which the operation must finish, e.g., 1.4 seconds left in the budget.
- **Budget**: total time allotted to the operation, used to compute the deadline when starting.

Compute deadlines using a monotonic clock:

~~~text
deadline = startMonotonic + operationBudget

remaining = max(0, deadline - nowMonotonic)
~~~

Do not use `System.currentTimeMillis()` to measure elapsed durations because wall-clock time can jump during NTP syncs or clock adjustments; prefer `System.nanoTime()` for elapsed time inside a single process.

## 3. Four Common Timeout Types in HTTP Clients

| Type | Common English term | What does it bound? | What it does **not** automatically bound |
|---|---|---|---|
| **Connect timeout** | Connection timeout | Time waiting to establish a TCP socket/connection to target or proxy per implementation | Total call duration; DNS/TLS are not always fully covered |
| **Connection acquisition timeout** | Pool lease / connection request timeout | Time waiting to borrow a connection from the pool | Connect time or server processing time |
| **Read/socket timeout** | Read/Socket timeout | Time waiting on a read operation for data; often an inactivity gap between reads | Total response download if data trickles in chunks |
| **Response timeout** | Response timeout | Response wait threshold defined by the HTTP client | May omit full XML parsing/JAXB and retries |
| **Overall deadline** | Total call budget | Time cap across the entire operation enforced by the application | Becomes a hard cap only if transport/cancellation enforces it |

API names **are not uniform across libraries**. For instance, `HttpURLConnection`'s `readTimeout`, Apache HttpClient 5's `responseTimeout`, and async HTTP client timeouts differ in when timers start, whether counters reset, and how reused connections are handled.

### 3.1. Connect Timeout

Connect timeout helps when a host cannot accept connections or the network fails to finish the TCP handshake promptly.

Example:

~~~text
Connect timeout = 2 s
TCP connection not established within the applied window
    -> client throws connection/timeout error
~~~

**Do not assume DNS always finishes inside 2 seconds.** Java DNS resolvers or OS settings behave independently, and HTTP libraries handle resolution, multiple A/AAAA addresses, proxies, and retries differently.

Connect timeout also does not prove the TLS handshake completes strictly in 2 seconds. Check how your library applies timeouts to the handshake, including certificate verification and network round-trips.

### 3.2. Read Timeout

Read timeout typically guards a single socket read when the peer sends no further bytes for a given interval.

Example with a 4-second read timeout:

~~~text
Server sends response headers
   -> 3.5 seconds later sends a data chunk
   -> 3.5 seconds later sends the next chunk
   -> ...
~~~

No individual read hits the timeout even though the full body takes tens of seconds. Thus **read timeout is not equivalent to total response timeout**.

Some HTTP clients define response timeouts with different scopes; read your exact API's semantics and test trickle responses before treating it as a total-time guarantee.

### 3.3. Pool Connection Request Timeout

If a SOAP client uses a pool capped at 20 connections to a partner and 20 requests already hold them all, request 21 must wait **to acquire a connection**, even when the partner's network is healthy.

A pool acquisition timeout keeps callers from blocking indefinitely when the pool saturates. Never mistake pool exhaustion for the partner refusing TCP connections.

### 3.4. Overall Deadline

The overall deadline is an **application-level requirement**: the operation must return a result or failure within an agreed budget covering retries and all intermediate steps.

To enforce it properly, pass **remaining time** down into each step/attempt and support **cancelling or aborting** an in-flight HTTP call. Simply holding a deadline variable in Java without wiring it to transport does not stop a blocked request on time.

## 4. Example Showing `connectTimeout + readTimeout` Is Not Total Duration

Suppose:

~~~text
connectTimeout = 2 s
readTimeout = 4 s
poolLeaseTimeout = 1 s
~~~

What can happen:

1. Wait 0.8 seconds for the pool.
2. DNS resolution, TCP connect, and TLS handshake take additional time.
3. SOAP request is marshalled, signed, and uploaded.
4. Server processes for 3.9 seconds before sending the first byte.
5. Server trickles the body in chunks spaced 3 seconds apart.
6. Client verifies the signature and unmarshals the response.
7. Business logic performs mapping.

Nothing guarantees total time ≤ 2 + 4 = 6 seconds. A call with multiple attempts adds backoff on top.

### 4.1. Simple Timeline Example

~~~text
0 ms      250     700     1200     1600      4100      6000     6400
|---------|-------|--------|--------|----------|---------|---------|
 marshal    pool    connect  TLS      server      body      JAXB
            wait                         work       receive

  Total operation = 6,400 ms
~~~

If the business requirement has a **5,000 ms budget**, the call above already breached it even though none of the individual HTTP timeouts fired.

### 4.2. Multiple IPs or Redirects Can Inflate Total Time

Depending on the HTTP client:

- A hostname may resolve to multiple IP addresses; trying each can apply its own connect timeout.
- A proxy may add a `CONNECT` tunnel step and TLS negotiation.
- HTTP redirects can add round-trips unless disabled because SOAP operations should rarely follow untrusted redirects automatically.
- The library may retry connections at the transport layer if enabled.
- A pool may hand out a stale connection that fails and forces opening a new one.

Verify the **actual behavior** of your configured message sender and HTTP client; never add timeouts together as a mathematical guarantee.

## 5. Timeout Layers in Service-to-Service SOAP Calls

A user request can traverse multiple services:

~~~mermaid
flowchart LR
    A["HTTP API / UI\nbudget 5s"] --> B["Order service\nSOAP client"]
    B --> C["Partner SOAP\nservice"]
    C --> D["Database / queue"]
~~~

Setting a 5-second timeout at each tier **does not keep** the end-to-end transaction within 5 seconds. If the edge API waits 5 seconds for service two, which waits 5 seconds for service three, actual runtime can far exceed the original budget once retries and overhead are included.

### 5.1. Propagate Remaining Budget, Do Not Grant a Fresh Budget

Suppose the caller starts with a 5-second budget:

~~~text
Start at T0:          5,000 ms
Before SOAP call:     4,300 ms remaining
After connect/TLS:    3,800 ms remaining
After response:         700 ms remaining
Mapping + return:       300 ms remaining
~~~

When calling the partner, the client layer should cap itself at the **4,300 ms remaining** instead of inventing a brand-new 5-second deadline.

If a flow makes two sequential SOAP calls, both must draw from **one shared budget**, rather than each claiming a full 5 seconds.

### 5.2. Should You Propagate Deadlines via a SOAP Header?

An operational header might look like:

~~~xml
<com:DeadlineUtc
    xmlns:com="urn:example:common:v1">
    2026-11-27T10:00:05Z
</com:DeadlineUtc>
~~~

Use this only when both sides **agree on header semantics and clock-skew policy**. Unsolicited SOAP Headers can be rejected by `mustUnderstand`, WSDL policies, or WS-Security.

When propagating deadlines across machines, consider:

- Wall clocks on two hosts can drift; prefer relative timeouts/remaining budgets adjusted for transit latency, or ensure tight time synchronization.
- A deadline header is advisory unless the remote supports cancellation.
- The header may need to be signed under security policies.
- Never forward an unvalidated client-supplied deadline that could hold server resources arbitrarily long.

Inside one process, measure elapsed time with a monotonic clock. Across the network, pass **controlled contract metadata**—never treat `System.nanoTime()` values from two machines as comparable.

## 6. Setting Budgets from SLAs/SLOs, Not Guesswork

Suppose an enterprise API has a target SLA of **4 seconds** from receiving an HTTP request. It runs middleware, validation, domain mapping, and one partner SOAP call.

Illustrative allocation:

| Phase | Expected reserve |
|---|---:|
| API authentication/validation | 250 ms |
| Domain prep + JAXB + WS-Security | 350 ms |
| SOAP call and network/server | 2,800 ms |
| Response handling + HTTP write | 300 ms |
| Safety margin | 300 ms |
| **Total** | **4,000 ms** |

These numbers are illustrative, not optimal defaults for every system. Derive them from p95/p99 latency, network RTT, SOAP payload size, cryptography cost, pool behavior, and load tests.

### 6.1. Which Value Should Be Smaller Than Which?

Typical design inequalities:

~~~text
connection acquisition timeout
      <= attempt time budget

connect timeout
      <= attempt time budget

response/read timeout
      <= attempt time budget

attempt budget + retry backoff + parse/other work
      <= remaining overall budget
~~~

These are **design-guidance inequalities**. Because each timeout covers only its own scope, placing them `<= attempt budget` alone does not guarantee the total deadline; you still need overall operation enforcement.

### 6.2. Align Timeouts to Failure Modes

- Partner down or blackholed IP → keep connect timeout short enough to free resources promptly.
- Partner genuinely slow → response timeout protects the caller.
- Pool exhausted under spike → pool lease timeout enables fast-fail.
- Slow DNS or TLS → HTTP client and overall deadline must observe those phases.
- Huge or trickling responses → overall budget and payload size caps matter.
- Retries/backoff → must fit inside the remaining budget without keeping callers waiting indefinitely.

## 7. Where Does `WebServiceTemplate` Sit in Timeout Configuration?

`WebServiceTemplate` coordinates SOAP send/receive but does not provide a single unified API guaranteeing an **overall deadline** across all transports.

Connect/read timeouts and pooling settings live primarily in **`WebServiceMessageSender` and the underlying HTTP client**, not in `Jaxb2Marshaller` or `SoapActionCallback`.

~~~text
PartnerOrderClient
  |
  +-- WebServiceTemplate
  |     +-- Jaxb2Marshaller
  |     +-- ClientInterceptor[]
  |     +-- SOAP message factory
  |     +-- WebServiceMessageSender
  |             +-- HttpURLConnection / Apache HttpClient
  |                      +-- connect/read/lease timeouts
  |
  +-- Application deadline / retry / circuit breaker
~~~

Merely calling:

~~~java
template.setDefaultUri("https://partner.example.test/ws");
~~~

configures only the **address**—it does not choose timeouts, TLS, proxies, or connection-pooling policies.

### 7.1. Connection Timeout Is Not a JAXB Timeout

Common configuration misconception:

~~~java
Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
// Makes no sense: "Set network timeout on the marshaller."
~~~

The marshaller converts Java objects ↔ XML; it is not responsible for TCP connections. Conversely, a SOAP client with tight HTTP timeouts can still burn significant CPU time marshalling huge XML payloads or signing SOAP Bodies.

### 7.2. The Message Sender Must Match the HTTP Stack

Spring-WS provides senders for different HTTP implementations. For example:

- `HttpUrlConnectionMessageSender` uses JDK `HttpURLConnection`.
- `HttpComponentsMessageSender` targets Apache HttpClient 4 in matching releases.
- `HttpComponents5MessageSender` targets Apache HttpClient 5 in supporting Spring-WS releases.

**Never mix HttpClient 4 and 5 APIs.** `RequestConfig`, `Timeout`, `ConnectionConfig`, connection managers, and setter signatures changed. Pick examples matching your project's dependency versions; never copy configuration without checking Javadocs and your runtime build.

## 8. Simple Configuration with `HttpUrlConnectionMessageSender`

For a SOAP client not needing complex pooling, `HttpUrlConnectionMessageSender` is straightforward.

Configuration **using the `Duration` API on supporting Spring-WS branches**:

~~~java
import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.transport.http.HttpUrlConnectionMessageSender;

@Configuration
public class OrdersHttpSenderConfiguration {

    @Bean
    public HttpUrlConnectionMessageSender ordersHttpSender() {

        HttpUrlConnectionMessageSender sender =
            new HttpUrlConnectionMessageSender();

        sender.setConnectionTimeout(
            Duration.ofSeconds(2)
        );

        sender.setReadTimeout(
            Duration.ofSeconds(4)
        );

        return sender;
    }
}
~~~

**Version compatibility note:** Some older Spring-WS lines take `int` milliseconds instead of `Duration`; newer lines changed or deprecated older setters. Check the API signature of your exact Spring-WS artifact before copying snippets.

Wiring the sender to the template:

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.transport.http.HttpUrlConnectionMessageSender;

@Configuration
public class OrdersClientConfiguration {

    @Bean(name = "ordersTemplate")
    public WebServiceTemplate ordersTemplate(
            @Qualifier("ordersMarshaller")
            Jaxb2Marshaller marshaller,
            HttpUrlConnectionMessageSender ordersHttpSender) {

        WebServiceTemplate template =
            new WebServiceTemplate();

        template.setMarshaller(marshaller);
        template.setUnmarshaller(marshaller);
        template.setDefaultUri(
            "https://partner.example.test/ws"
        );
        template.setMessageSender(ordersHttpSender);

        return template;
    }
}
~~~

Here `ordersMarshaller` assumes a `Jaxb2Marshaller` bean initialized with the contract's XSD/JAXB package. When multiple sender or marshaller beans share a type, use `@Qualifier` to wire the intended client.

### 8.1. What Do These Two Timeouts Protect?

- `setConnectionTimeout`: bounds the connection phase per JDK connection implementation semantics.
- `setReadTimeout`: bounds blocking reads per `URLConnection` semantics.
- Neither provides an **overall deadline** for the full `marshalSendAndReceive` invocation.

Moreover, `HttpURLConnection` does not expose pooling/lease APIs like Apache's pooled HTTP client; if you need explicit connection caps, pool-pressure visibility, or advanced reuse controls, evaluate an HTTP sender backed by a dedicated HttpClient and connection manager.

### 8.2. Choosing 0 or Negative Timeouts Is Risky

Some HTTP APIs interpret `0` as infinite; others reject negative values or interpret them differently. Never pass `0` thinking it means "do not wait." Define a strict policy and validate configuration values at startup.

### 8.3. TLS Handshake May Not Fit Entirely Inside Connect Timeout

`HttpURLConnection`/HTTPS traverses DNS, TCP, proxy tunnels, and TLS negotiation. Whether `connectTimeout`/`readTimeout` cover the handshake depends on the implementation. If you require a hard cap within a strict bound, combine timeouts with overall enforcement and tested transport cancellation.

## 9. Apache HttpClient and Connection Pools in High-Load Integrations

Under high traffic, connection pooling reuses TCP/TLS sockets and cuts handshake overhead. Yet the pool introduces a queue that must itself be bounded.

Architecture:

~~~text
Business thread
    |
    v
WebServiceTemplate
    |
    v
HttpComponents5MessageSender (when using HttpClient 5)
    |
    v
Pooling connection manager
    |-- max total connections
    |-- max connections per route
    |-- lease wait / connection request timeout
    |-- connect timeout
    |-- response timeout
    |-- idle/expired connection eviction
    |
    v
Remote SOAP endpoint
~~~

Pool parameters carry different trade-offs:

| Parameter | Risk if too small | Risk if too large |
|---|---|---|
| Max total connections | Queue/lease timeouts, low throughput | Too many sockets, TLS sessions, file descriptors |
| Max per route | One partner becomes a bottleneck | Floods remote partner under load spikes |
| Lease timeout | Frequent fast-fails during bursts | Threads wait on the pool too long |
| Keep-alive / idle TTL | Frequent re-handshakes | Risk of stale connections if eviction/validation is weak |
| Connect timeout | False timeouts on transient network jitter | Holds threads/sockets too long when host is down |
| Response timeout | Fails before partner finishes valid work | Callers hang when server slows down |

Never enlarge the pool indefinitely to "fix" lease timeouts. Investigate why connections stay checked out: slow server, unclosed response bodies, excessive concurrency, retry storms, or missing caller-side load limits.

### 9.1. An HttpClient 5 Configuration Example

In a **Spring-WS stack with `HttpComponents5MessageSender` and Apache HttpClient 5**, you can configure pooling and timeouts at the Apache layer:

~~~java
import org.apache.hc.client5.http.classic.HttpClient;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.core5.util.Timeout;

import org.springframework.ws.transport.http.HttpComponents5MessageSender;

RequestConfig requests = RequestConfig.custom()
    .setConnectionRequestTimeout(Timeout.ofSeconds(1))
    .setResponseTimeout(Timeout.ofSeconds(4))
    .build();

ConnectionConfig connections = ConnectionConfig.custom()
    .setConnectTimeout(Timeout.ofSeconds(2))
    .build();

PoolingHttpClientConnectionManager manager =
    PoolingHttpClientConnectionManagerBuilder.create()
        .setDefaultConnectionConfig(connections)
        .setMaxConnTotal(100)
        .setMaxConnPerRoute(20)
        .build();

CloseableHttpClient httpClient = HttpClients.custom()
    .setConnectionManager(manager)
    .setDefaultRequestConfig(requests)
    .disableAutomaticRetries()
    .build();

HttpComponents5MessageSender sender =
    new HttpComponents5MessageSender(httpClient);

// Attach sender to WebServiceTemplate via setMessageSender(...).
~~~

This is an **implementation guide for compatible versions**, not a complete standalone Java file. Verify package imports, constructors, your Spring-WS version's HTTP sender API (e.g., `SimpleHttpComponents5MessageSender` in 4.1+), TLS/proxy policies, and lifecycle management closing `CloseableHttpClient` and the pool cleanly at shutdown.

Minor Apache HttpClient 5 releases can change or deprecate timeout or connection-manager builder APIs. Never mix `HttpComponentsMessageSender` (HttpClient 4) and `HttpComponents5MessageSender` (HttpClient 5).

### 9.2. Why Disable Silent HTTP-Layer Retries When Managing a Budget?

Some HTTP stacks retry connection failures silently at the transport layer. For side-effecting SOAP POSTs, an invisible retry can cause duplicate requests or silently burn time budget.

Using `disableAutomaticRetries()` **elevates retry decisions to a layer that understands business semantics**. Exact retry rules depend on client configuration, but the principle is always knowing how many times an operation is sent.

### 9.3. Configuring HttpClient Alone Still Lacks an Overall Deadline

Even with lease=1s, connect=2s, and response=4s, a call can exceed 4s due to pool wait, SOAP parsing, XML signing/verification, and retries. Add budget orchestration and genuine cancellation.

## 10. Read Timeout and Response Timeout: Trickling Server Responses

Suppose a `GetReport` SOAP operation produces a large response. The server sends headers and then drips chunks every 2 seconds:

~~~text
T=0s   Connection succeeds
T=1s   Response headers arrive
T=3s   XML fragment A arrives
T=5s   XML fragment B arrives
T=7s   XML fragment C arrives
T=9s   XML fragment D arrives
T=11s  SOAP Body completes
~~~

If read timeout measures **inactivity between reads** and is set to 3 seconds, no single wait exceeds the timeout, yet the full response still takes 11 seconds.

### 10.1. Why Is This Dangerous for SOAP?

JAXB typically cannot return the final response object until enough of the XML has arrived and parsed. With WS-Security on large SOAP messages, the client must also verify signatures or decrypt before trusting the payload.

Hence, a socket that "still receives bytes" does not mean the call will finish inside its budget.

### 10.2. Protective Measures

- Enforce an **overall deadline** spanning the entire operation.
- Cap SOAP body size, XML nesting depth, and element counts.
- Choose an HTTP client supporting request cancellation when the deadline expires.
- Apply stream-level limits or response body size caps where supported.
- Avoid buffering entire response bodies in memory merely for logging.
- Measure time-to-first-byte separately from total body download time where tooling permits.
- For massive datasets, consider streaming/StAX or paginated/asynchronous API designs rather than giant SOAP responses.

### 10.3. Time-to-First-Byte Is Not Total Response Time

Some metrics stop when headers or the first byte arrive; that does not capture JAXB unmarshalling time. If the business SLA ends when the Java method returns, the timer must start at operation entry and stop after mapping and validation.

## 11. Designing `DeadlineBudget` with a Monotonic Clock

A simple component can track remaining time from operation start:

~~~java
import java.time.Duration;

public final class DeadlineBudget {

    private final long startedNanos;
    private final long budgetNanos;

    private DeadlineBudget(Duration allowed) {
        if (allowed == null
                || allowed.isZero()
                || allowed.isNegative()) {
            throw new IllegalArgumentException(
                "Budget must be greater than 0"
            );
        }

        this.startedNanos = System.nanoTime();
        this.budgetNanos = allowed.toNanos();
    }

    public static DeadlineBudget start(Duration allowed) {
        return new DeadlineBudget(allowed);
    }

    public Duration remaining() {
        long elapsed = System.nanoTime() - startedNanos;
        long left = budgetNanos - Math.max(0L, elapsed);

        return Duration.ofNanos(Math.max(0L, left));
    }

    public boolean expired() {
        return remaining().isZero();
    }

    public void requireRemaining() {
        if (expired()) {
            throw new CallDeadlineExceededException(
                "SOAP time budget exhausted"
            );
        }
    }
}
~~~

`CallDeadlineExceededException` is an application-defined exception. This example deliberately uses `System.nanoTime()` to measure **elapsed time**, not wall-clock time. `Duration.toNanos()` can overflow for absurdly huge durations; enforce a sensible upper configuration bound (e.g., seconds or tens of seconds per policy).

### 11.1. What This Helper Solves

- Prevents resetting the budget on every retry.
- Tracks when the operation has run out of time.
- Lets subsequent steps receive only the remaining time.
- Separates **caller budget expiration** from **transport connect/read timeouts** in logs and metrics.

### 11.2. What This Helper Does Not Solve Yet

It **does not automatically interrupt** a `WebServiceTemplate.marshalSendAndReceive(...)` blocked inside a socket read or TLS handshake. Checking only before invoking the template still lets an operation overrun the deadline.

Insufficient example:

~~~java
DeadlineBudget budget =
    DeadlineBudget.start(Duration.ofSeconds(3));

budget.requireRemaining();

Object response = template.marshalSendAndReceive(request);

// Can still return after 10 seconds despite a 3-second budget.
~~~

To achieve a reliable **hard deadline**, choose an HTTP transport/client API supporting request cancellation and configure per-attempt timeouts bound to `remaining()`. Test with a server that intentionally holds connections open rather than trusting arithmetic alone.

### 11.3. Where Does the Deadline Live?

For a business operation:

~~~text
OrderApplicationService.lookup(...)
    |
    +-- Create DeadlineBudget once
    |
    +-- Validation, SOAP request marshal, WS-Security
    |
    +-- Attempt 1
    |      +-- pool wait, connect, request, response, unmarshal
    |
    +-- If retryable and budget remains
    |      +-- Bounded backoff
    |      +-- Attempt 2 uses remaining budget
    |
    +-- Return or DeadlineExceeded
~~~

If an upstream API layer already carries a deadline, the client adapter **adopts the existing deadline** rather than minting a fresh one. This is critical across multi-hop downstream service chains.

## 12. Soft Deadlines, Hard Deadlines, and Request Cancellation

Distinguish three enforcement levels:

| Level | Mechanism | Guarantee |
|---|---|---|
| **Monitoring** | Measures elapsed time, alerts on SLO breach | Does not stop long-running calls |
| **Soft deadline** | Returns an error to the caller when budget expires | Caller stops waiting, but network work may keep running |
| **Enforced/hard deadline** | Transport timeouts/cancellation and controlled cleanup | Capable of halting work at the designed boundary; must be verified |

Never call a mechanism a "hard timeout" merely because code uses `Future.get(timeout)`.

### 12.1. Why `Future.get` Is Not Enough

Example:

~~~java
Future<Object> pending = executor.submit(
    () -> template.marshalSendAndReceive(request)
);

Object result = pending.get(
    3,
    java.util.concurrent.TimeUnit.SECONDS
);
~~~

`pending.get(3s)` bounds only how long **the calling thread waits on the Future**. When it throws `TimeoutException`, the background thread may remain blocked on the socket or JAXB parsing.

Even:

~~~java
pending.cancel(true);
~~~

only sends an interrupt signal. Nothing guarantees every blocked HTTP stack or XML parser stops immediately. The worker thread can keep holding a pool connection, exhausting the pool and slowing subsequent requests.

If using `Future` for a soft deadline, pair it with a compatible **connection close/abort mechanism**, cap in-flight tasks, bound the executor pool, and test resource release.

### 12.2. `CompletableFuture.orTimeout` Does Not Close Sockets Either

Common pattern:

~~~java
CompletableFuture.supplyAsync(
    () -> template.marshalSendAndReceive(request),
    executor
).orTimeout(3, TimeUnit.SECONDS);
~~~

This completes the future exceptionally on timeout, yet **does not automatically cancel I/O** inside the running task. It limits only how the caller observes completion, not connection or thread release.

### 12.3. When Stricter Enforcement Is Needed

A stronger design combines:

1. An HTTP client supporting per-request deadlines/response timeouts and cancellation.
2. No shared mutable timeout configuration altered across concurrent calls.
3. Request abort hooks when the deadline expires, if supported by the transport API.
4. Bounded connection pools and caller concurrency.
5. Payload size and XML parser complexity limits.
6. Cleanup/recovery and monitoring for timed-out operations.
7. Integration tests verifying both error latency **and** connection release latency.

With synchronous `WebServiceTemplate`, true end-to-end deadline enforcement depends on the chosen HTTP sender. When stricter guarantees are required, build a dedicated transport wrapper or use a client stack supporting explicit end-to-end cancellation rather than expecting a template property to do it.

## 13. Allocating Time Across Attempts

Suppose the full operation has a 4-second budget and policy allows up to two attempts for the **read-only** `GetOrder` operation.

Illustrative plan:

~~~text
Total budget: 4,000 ms

Attempt 1:
  pool wait max 200 ms
  connect max 400 ms
  response/read max 1,600 ms

If retryable error:
  backoff 150 ms

Attempt 2:
  uses actual remaining budget
  never resets back to 4,000 ms
  leaves margin for JAXB and return
~~~

Never add those figures mechanically and promise exact completion; they are **per-phase ceilings**, and DNS/TLS/serialization steps can fall outside individual timeout scopes.

### 13.1. Remaining-Time Retry Algorithm

Conceptual pseudocode:

~~~java
DeadlineBudget budget =
    DeadlineBudget.start(Duration.ofSeconds(4));

for (int attempt = 1; attempt <= 2; attempt++) {
    budget.requireRemaining();

    Duration remaining = budget.remaining();

    // Pick an attemptBudget <= remaining, leaving reserve
    // for mapping, cleanup, and returning to the caller.
    Duration attemptBudget = chooseAttemptBudget(remaining);

    try {
        // Send SOAP via a transport configured/cancellable
        // genuinely bound to attemptBudget.
        return executeSoapAttempt(attemptBudget);

    } catch (TransientPartnerException transientFailure) {
        if (attempt == 2
                || !isRetrySafeOperation()
                || budget.expired()) {
            throw transientFailure;
        }

        Duration delay = chooseBackoff(attempt);
        if (delay.compareTo(budget.remaining()) >= 0) {
            throw new CallDeadlineExceededException(
                "No remaining budget for retry"
            );
        }

        sleepWithinBudget(delay);
    }
}

throw new IllegalStateException("No result produced");
~~~

This is **architectural pseudocode**; helpers `chooseAttemptBudget`, `executeSoapAttempt`, `chooseBackoff`, `sleepWithinBudget`, `isRetrySafeOperation`, and the exception types must be implemented by the application. Do not copy verbatim as a standalone compilable class.

The key point is not the `for` loop, but the contract: **`executeSoapAttempt` must push the budget down into transport/cancellation**; otherwise `budget.expired()` is checked only after an attempt has already blocked too long.

### 13.2. Backoff and Jitter Consume Budget Too

If retries sleep 300 ms then 900 ms, 1.2 seconds are gone from the budget. Never pair a fixed 5-attempt retry policy with backoffs exceeding the deadline and still expect SLA compliance.

Jitter spreads simultaneous client retries after an outage, yet total wait must stay within `remaining`. Typically compute:

~~~text
delayApplied = min(delayWithJitter, remaining - reserveForWork)
~~~

If insufficient time remains for a meaningful attempt, fail fast instead of generating wasted load.

### 13.3. Retry Budget and Time Budget Are Two Separate Ceilings

- `maxAttempts = 2` caps transmission count.
- `overallBudget = 4s` caps elapsed time.
- `maxConcurrent = 100` caps concurrent calls.
- `rateLimit` caps outbound request rate.

Coordinate all four. Tight timeouts paired with unlimited retries still trigger retry storms.

## 14. Idempotency Determines Whether a SOAP Call May Retry

A query like `GetOrder` can typically retry transient transport failures if the partner permits it and the call has no side effects. By contrast, `CreateOrder`, `SubmitPayment`, or `CancelOrder` may have succeeded even when the client timed out waiting for the response.

### 14.1. Example: Timeout Does Not Prove the Server Did Nothing

~~~text
Client                   Server
  |---- CreateOrder ------>|
  |                        | DB commit succeeds
  |<--- response ...       | (network drops mid-flight)
  | timeout                |
  |---- CreateOrder ------>| (retry)
  |                        | May create a second order
~~~

If the operation is not idempotent, retries create duplicates. Define a strategy:

- An idempotency key or request ID understood and persisted by the server per policy.
- A SOAP contract documenting duplicate-submission semantics.
- Without idempotency, retry only failures provably prior to transmission, or run reconciliation instead of resending.
- Represent "unknown outcome" as an explicit error state with a clear investigation workflow.

### 14.2. Do Not Retry Every SOAP Fault

SOAP 1.1 `Client` Faults or SOAP 1.2 `Sender` Faults usually indicate malformed requests, bad credentials, schema errors, or policy rejections; resending the identical message rarely helps.

SOAP 1.1 `Server` or SOAP 1.2 `Receiver` Faults may be transient, yet do not automatically prove a retry is safe. Inspect Fault Details, the WSDL error contract, business impact, and idempotency.

### 14.3. Control HTTP-Level Retries

An HTTP client may automatically retry connection errors depending on settings. If the application also retries, wire attempts multiply silently.

For side-effecting SOAP POSTs, designate a single layer to decide retries. If HTTP-layer auto-retry is enabled, prove it triggers only in safe cases and is counted in budgets and metrics.

## 15. Deadlines Across Multiple Calls and Fan-Out

An API request may call two SOAP services in parallel:

~~~mermaid
flowchart LR
    A["API request: budget 3s"] --> B["Orders SOAP"]
    A --> C["Billing SOAP"]
    B --> D["Join / response"]
    C --> D
~~~

When two calls run **in parallel**, total time is not the sum of both response times, yet joining them must still honor the overall budget. Decide whether partial results are valid when one lags, or if the whole operation cancels and rolls back/reconciles.

When calls run **sequentially**, the second call receives only the time remaining after the first. Never grant two separate 3-second budgets.

### 15.1. Account for Pre- and Post-SOAP API Work

Before sending SOAP, the caller may spend 600 ms on authentication, DB lookups, and JAXB mapping. With a 3s total deadline, the SOAP call only has 2.4s **minus reserve** for response processing and HTTP serialization.

Example:

~~~text
API SLA:                  3,000 ms
Auth + validation:          350 ms
Domain lookup:              250 ms
Response write reserve:     250 ms
Available for SOAP:       2,150 ms
~~~

This is an illustrative allocation. Actual remaining time must be read from the monotonic clock when the SOAP step begins, never assumed from static estimates.

### 15.2. Deadlines in Distributed Tracing

Traces should record:

- Parent span for the API operation.
- Child spans for each SOAP client attempt.
- Operation name, partner alias, and attempt number attributes.
- Duration and error kind (`connect`/`lease`/`read`/`deadline`/`Fault`).
- A correlation ID with a clear lifecycle.

Never use `orderId`, per-request UUIDs, or raw addresses as high-cardinality metric labels. Keep trace data compliant with security and masking policies.

## 16. A SOAP Fault Is Not a Timeout

When the remote server returns a valid SOAP Fault, that is a **SOAP-layer response**, not a "missing response."

SOAP 1.1 Fault example:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Server</faultcode>
            <faultstring>Backend temporarily unavailable</faultstring>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
~~~

`WebServiceTemplate` invokes `ClientInterceptor.handleFault` and `FaultMessageResolver` for Faults. If the network fails to connect, there is no SOAP Envelope to parse and `handleFault` may not run.

### 16.1. Classification Matrix

| Outcome | Valid SOAP message? | Timeout-related? | Handling |
|---|---|---|---|
| Normal response | Yes | Possibly slow, but completed | JAXB/domain response |
| SOAP Fault | Yes | May reflect server overload, but is not a client socket timeout | Fault resolver, policy |
| Connect timeout | Not necessarily | Yes | Transport exception |
| Pool lease timeout | Never sent to server | Yes | Local saturation/backpressure |
| Read timeout | Possibly partial | Yes | Transport/parse exception |
| Overall deadline exceeded | Depends on timing | Yes | Caller budget/cancellation |
| TLS handshake failure | No trusted SOAP body | Not necessarily a timeout | TLS/certificate error |
| JAXB unmarshal failure | SOAP payload arrived | Not necessarily | Contract mismatch |

### 16.2. Timeout Errors Carry Different Accountability

**Connect timeout** stems from network issues, DNS/proxy routing, or a remote host refusing/dropping connections.

**Read timeout** stems from slow remote processing, reverse proxy buffering, packet loss, or slow streaming. It does not prove the fault lies exclusively on the server.

**Deadline exceeded** can result from an overly tight caller budget, client pool congestion, or multiple retries even when each attempt responded reasonably fast.

Therefore, log both stage and attempt when recording a `timeout` rather than printing a generic "SOAP timeout."

## 17. Impact of TLS, Certificates, and WS-Security on the Budget

Enterprise SOAP commonly uses HTTPS and may add mutual TLS, XML Signatures, Timestamps, or partial payload encryption.

### 17.1. TLS Handshake

A fresh connection can traverse:

1. DNS/route/proxy tunnel.
2. TCP connect.
3. TLS handshake.
4. Certificate chain and hostname verification.
5. Optional client certificate exchange for mTLS.
6. Writing the HTTP SOAP request.

These steps take time; in some HTTP stacks the TLS handshake falls under different timers or is not fully bounded by connect timeout. Never assume `connectTimeout=2s` means **TLS-ready within 2s**.

### 17.2. Connection Reuse Cuts Handshakes, Not Every Risk

Pooling reuses TCP/TLS connections across SOAP requests, lowering average latency. However:

- Idle connections can be closed by load balancers.
- Certificate rotation/truststore updates require pool lifecycle handling.
- Pools still saturate when the remote server slows down.
- Multi-route systems need tuned per-route caps.
- Timeouts on a reused connection behave differently from a fresh connection doing TCP connect.

Test both **cold connections** and **warm pooled connections**.

### 17.3. WS-Security Adds Message-Processing Cost

With WS-Security, steps may include:

~~~text
Marshal SOAP payload
   -> add Timestamp, Security Header
   -> sign Body/Headers
   -> (if required) encrypt
   -> send over HTTPS
   -> receive response
   -> verify signature and certificate
   -> decrypt
   -> JAXB unmarshal
~~~

Cryptographic operations and XML canonicalization can burn notable CPU on large payloads—and none of that is bounded by socket read timeout. Include them in **overall latency metrics**.

### 17.4. Never Disable Certificate Validation to Save Time

If TLS handshakes or certificate checks are slow or failing, never "fix" them by trusting all certificates or disabling hostname verification. Inspect truststores, chains, DNS, proxies, and mTLS policies properly. Weakening security to meet an SLA introduces far greater risk than a timeout.

## 18. Connection Pools, Concurrency, and Backpressure

A synchronous SOAP client holds a worker thread for the duration of the network call. If 500 threads call a partner concurrently and each waits 5s, thousands of requests can pile up rapidly without ingress caps.

### 18.1. Little's Law as a Thinking Tool

In steady state, the approximate relationship is:

~~~text
Concurrency ~= throughput x mean latency
~~~

If a partner serves 100 requests/s at 0.5s mean latency, average concurrent calls sit near 50. If latency climbs to 3s while traffic holds steady, concurrency climbs toward 300.

This is a steady-state statistical relation, **not a formula for peak pool sizing**. Size pools for bursts, p99 tail latency, route counts, and partner capacity.

### 18.2. Cap Callers Before the Pool

Controls include:

- Semaphore/bulkhead capping concurrent SOAP calls.
- Bounded queues with explicit wait limits.
- Pool lease timeouts to avoid infinite waits.
- Circuit breakers when a partner fails persistently.
- Rate limits matching partner quotas.
- Load shedding / fast-fail when budget is insufficient.
- Separate retry budgets to prevent retry storms.

If pool lease timeouts climb steadily, do not blindly raise `maxConnections`. Check for calls holding connections too long, unconsumed/unclosed response bodies, slow TLS/network, or concurrent retry storms.

### 18.3. Timeouts Release Resources, Not Just Caller Threads

A call whose caller stops waiting while its HTTP task remains alive continues holding:

- A thread.
- A socket/connection pool lease.
- Memory buffers holding the SOAP body.
- JAXB/WS-Security objects.
- Tracing/logging contexts.

Measure **resource reclamation time** after timeout, not solely how quickly the caller caught an exception.

## 19. Handling Retries When Very Little Budget Remains

Suppose 200 ms remain in the overall budget after attempt one. Attempt two would need 100 ms pool wait, 300 ms connect, and 900 ms read. **Do not retry** merely to use up the attempt count when the remaining time cannot realistically succeed.

Suggested policy:

~~~text
if remaining <= reserveForReturn:
    fail DEADLINE_EXCEEDED

if remaining < minimumUsefulAttempt:
    fail DEADLINE_EXCEEDED

if operation is not retry-safe:
    fail with original classified error

if retry quota exhausted:
    fail with original classified error

else:
    backoff <= remaining - minimumUsefulAttempt
    attemptTimeout <= remaining - reserveForReturn
    execute attempt with real cancellation/transport limits
~~~

Thresholds like `minimumUsefulAttempt` and `reserveForReturn` must be measured in your real environment; never apply a single hardcoded constant to every SOAP service.

### 19.1. Do Not Reset Deadlines in Recursive Retries

Wrong:

~~~java
Object call() {
    try {
        return template.marshalSendAndReceive(request);
    } catch (Exception ex) {
        // Recursing into call() can reset timeouts indefinitely.
        return call();
    }
}
~~~

Beyond risking stack overflow, this loses attempt bounds and conflates Faults with network errors. Implement retries with bounded loops or circuit breakers anchored to the original operation deadline.

### 19.2. Hedging and Speculative Retries Can Duplicate Side Effects

Sending the same SOAP request across two connections simultaneously to take the faster reply (hedging) can help read-only idempotent queries, yet is dangerous for data-creating/mutating operations. Unless the partner guarantees idempotency and cancellation, hedging can execute two real mutations.

Never use hedging on payments or order creation just to shave p99 without proven business safety.

## 20. Testing Timeouts Requires Real HTTP at the Transport Layer

Spring-WS's `MockWebServiceServer` is great for verifying SOAP payloads, `SOAPAction`, JAXB responses, and SOAP Faults. However, it **replaces HTTP transport**, so it cannot prove:

- TCP connection timeouts.
- DNS/proxy/TLS handshake latency.
- Read timeouts when a server holds a socket open.
- Connection pool lease timeouts.
- Connection cancellation and resource reclamation.
- Total deadline accuracy across retries.

This is the crucial divide between **contract tests** and **transport resilience tests**.

### 20.1. Failure-Mode Test Matrix

| Test | How to simulate | Assertion |
|---|---|---|
| T1 | Fast, valid SOAP response | Unmarshals cleanly within budget |
| T2 | Server accepts TCP but sends no headers | Read/response timeout fires cleanly |
| T3 | Server sends headers then stalls body | Blocking read timeout fires cleanly |
| T4 | Server trickles body chunks under read timeout | Overall deadline still enforced |
| T5 | HTTP connection refused immediately | Fast-fails as connection error; skips Fault handler |
| T6 | Controlled network blackhole | Connect timeout matches real transport |
| T7 | Pool of size 1, two concurrent calls | Pool lease timeout/backpressure triggers |
| T8 | Untrusted TLS certificate | TLS handshake fails; security never bypassed |
| T9 | Valid SOAP Fault in HTTP error response | Fault resolver classifies as SOAP Fault |
| T10 | HTTP 503 returning HTML, no SOAP Envelope | Transport/parse error; never treated as SOAP Fault |
| T11 | Very slow JAXB unmarshalling on huge payload | Overall latency includes parsing |
| T12 | Retry 2 attempts with backoff | Budget never resets; attempt count verified |
| T13 | Caller deadline expires while socket blocks | Caller fails on time and resources release |
| T14 | Same endpoint reusing keep-alive connection | Does not assume connect timeout runs per call |
| T15 | SOAP message with WS-Security | Sign/verify time included in total budget |

To simulate blackholes or TLS failures safely, use controlled, reproducible test harnesses (network simulators, Toxiproxy, WireMock/MockWebServer where supported, or dedicated test gateways). Never point tests at random public IPs trying to "force a timeout"—results depend on live networks and are irreproducible.

### 20.2. Testing Read Timeout with a Local HTTP Server

A JUnit skeleton using the JDK HTTP server to simulate a server withholding its response:

~~~java
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

import com.sun.net.httpserver.HttpServer;

import org.junit.jupiter.api.Test;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.transport.http.HttpUrlConnectionMessageSender;

class SoapHttpTimeoutTest {

    @Test
    void timesOutWhenServerWaitsBeforeHeaders() throws Exception {

        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 0),
            0
        );

        server.createContext("/soap", exchange -> {
            try {
                // Server accepts request then deliberately delays
                // sending response headers.
                Thread.sleep(1200);

                byte[] response = """
                    <soap:Envelope xmlns:soap=
                        "http://schemas.xmlsoap.org/soap/envelope/">
                      <soap:Body/>
                    </soap:Envelope>
                    """.getBytes(StandardCharsets.UTF_8);

                exchange.getResponseHeaders().set(
                    "Content-Type",
                    "text/xml; charset=utf-8"
                );

                exchange.sendResponseHeaders(
                    200,
                    response.length
                );

                try (var body = exchange.getResponseBody()) {
                    body.write(response);
                }
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            } catch (java.io.IOException connectionClosed) {
                // Client may have timed out and closed the connection.
            } finally {
                exchange.close();
            }
        });

        server.start();

        try {
            HttpUrlConnectionMessageSender sender =
                new HttpUrlConnectionMessageSender();

            sender.setConnectionTimeout(
                Duration.ofMillis(500)
            );

            sender.setReadTimeout(
                Duration.ofMillis(200)
            );

            WebServiceTemplate template =
                new WebServiceTemplate();

            template.setMessageSender(sender);

            // Supply a valid SOAP XML fixture request
            // and invoke sendSourceAndReceiveToResult(...) here.
            // Assert the Spring-WS-version-appropriate exception,
            // measure elapsed time, and verify cleanup.

        } finally {
            server.stop(0);
        }
    }
}
~~~

This is a **test skeleton** illustrating server/sender setup only. To run and assert meaningfully, wire a SOAP request fixture, call the template, assert the exception, drain the request body cleanly, and use your project's test setup. Under certain JVM/module configs, `com.sun.net.httpserver.HttpServer` requires module `jdk.httpserver`. `Duration` setters depend on compatible Spring-WS versions; adjust for older branches.

The purpose of this skeleton is underscoring that **`MockWebServiceServer` does not test socket timeouts**; transport tests must actually traverse HTTP.

### 20.3. Measuring Elapsed Time with a Monotonic Clock

In integration tests:

~~~java
long started = System.nanoTime();

try {
    // Send SOAP operation through local HTTP test server.
} finally {
    long elapsedNanos = System.nanoTime() - started;
    Duration elapsed = Duration.ofNanos(elapsedNanos);

    // Record/assert elapsed with reasonable tolerance
    // for CI so tests are not overly brittle.
}
~~~

Do not assert "a 200 ms timeout must finish at exactly 200 ms" on shared CI runners. OS scheduling, JVM warm-up, GC, and host load introduce jitter. Equally, do not widen tolerances so far that disabled timeouts would still pass.

### 20.4. Verify Resources Return After Timeout

After a request times out, send a second request into the **same pool**. If pool size is 1 and the first call is still holding its connection despite the caller timing out, the second call will hit a lease timeout. This is a practical check to catch soft deadlines that fail to stop underlying network work.

## 21. Testing Connection Pool Lease Timeouts

With an Apache pooled HTTP client, you can stage a controlled scenario:

~~~text
Pool maxPerRoute = 1
Pool lease timeout = 200 ms

Thread A:
  calls SOAP, remote holds response for 2 seconds
  -> connection is held by A

Thread B:
  starts after A
  -> waits for pool connection
  -> no connection free after 200 ms
  -> lease timeout
~~~

**Do not conclude the server is unreachable** when a lease timeout happens. This is local client resource contention even though the server may be healthy.

A solid test suite documents:

- Maximum pool connections.
- Number of competing requests.
- How long request A holds the connection.
- B's lease wait cap.
- Resulting exception type / `pool_acquisition_timeout` metric.
- Connection return to the pool once A finishes or cancels.

### 21.1. Testing Pooled Connections Closed by the Server

Load balancers often drop idle sockets on their own schedule. A client reusing a pooled socket may grab a stale connection:

~~~text
T0: Client succeeds; pool keeps alive socket.
T1: Load balancer closes idle socket.
T2: Client borrows old connection to send SOAP.
T3: Socket/reuse failure occurs; new connection needed.
~~~

Verify the HTTP connection manager's eviction/validation policy, whether retries are safe, and the actual attempt count. Do not simply raise read timeout; stale-connection errors are not cured by waiting longer.

### 21.2. Measuring Pool Metrics

Where supported by your library/monitoring stack, watch:

~~~text
pool.leased
pool.available
pool.pending
pool.max
connection.acquire.duration
connection.acquire.timeout.count
~~~

Exact metric names depend on your instrumentation stack. Use these signals to distinguish a slow partner from client-side pool saturation.

## 22. Classifying Spring-WS Exceptions at the Client Boundary

`WebServiceTemplate` throws distinct exceptions depending on the failure source:

- `WebServiceIOException`: I/O/transport errors on several paths.
- `WebServiceTransportException`: HTTP transport/status errors per Spring-WS.
- `SoapFaultClientException`: SOAP Fault handled by the configured resolver.
- `XmlMappingException`: JAXB/OXM marshalling or unmarshalling failure.
- Other exceptions from JAXB, TLS, XML parsers, or custom client stacks.

Exact exception classes and nested causes can differ across Spring-WS versions. **Never rely on a single generic exception class name alone to tell where a timeout occurred.**

### 22.1. Defining Application Failure Codes

Example classification at the client adapter:

~~~java
public enum PartnerCallFailure {
    POOL_ACQUISITION_TIMEOUT,
    CONNECT_TIMEOUT,
    READ_TIMEOUT,
    DEADLINE_EXCEEDED,
    SOAP_FAULT,
    TRANSPORT_ERROR,
    TLS_SECURITY_ERROR,
    JAXB_CONTRACT_ERROR,
    UNKNOWN
}
~~~

Classify using:

- HTTP client exception type or root cause.
- The phase recorded by instrumentation.
- Whether a valid SOAP Fault was received.
- Remaining deadline budget at failure time.
- Contract/QName check outcomes.

If the cause chain cannot distinguish the phase reliably, record `TRANSPORT_ERROR` or `UNKNOWN` instead of guessing. Never parse locale- or version-dependent exception message text.

### 22.2. Preserving Root Causes

An adapter can wrap errors cleanly:

~~~java
catch (WebServiceIOException io) {
    throw new PartnerUnavailableException(
        "Unable to complete SOAP call",
        io
    );
}
~~~

`PartnerUnavailableException` is an application exception. Always retain `cause` for safe internal diagnostics, while never exposing raw stack traces or certificate details to external callers.

### 22.3. Do Not Retry Every `WebServiceIOException`

A network timeout does not prove the server never processed the request. For write operations, enforce idempotency and handle unknown states explicitly. For GET-like SOAP queries, retrying may be safer yet must still stay within deadlines and partner quotas.

## 23. Observability: What to Measure to Spot Timeouts

A single `soap_call_duration` metric is not enough to pinpoint root causes.

A useful dashboard tracks:

| Metric | Meaning |
|---|---|
| Operation end-to-end latency p50/p95/p99 | True caller-facing SLA/SLO |
| HTTP attempt latency | Individual network attempt |
| Connect duration/timeouts | TCP/route/host issues |
| Pool acquire duration/timeouts | Local saturation |
| Time to first response byte | Whether server/proxy began replying |
| Response body download duration | Large or trickling bodies |
| JAXB marshal/unmarshal duration | XML mapping CPU/size overhead |
| WS-Security sign/verify duration | Cryptographic/security cost |
| Retry attempts/backoff | Extra time and request amplification |
| Deadline exceeded count | Caller budget breaches |
| SOAP Faults by code | SOAP-layer errors separated from transport |
| TLS handshake/certificate errors | Trust/protocol issues |
| Active threads / pool leased / pending | Resource pressure |

Not every HTTP sender exposes all metrics out of the box; you may need custom instrumentation or OpenTelemetry/HTTP client monitoring.

### 23.1. Tracking One Logical Call Across Multiple Attempts

Example:

~~~text
logical_call_id: 7f0d...
operation: GetOrder
logical_budget_ms: 3500

attempt=1, duration=900ms, error=READ_TIMEOUT
backoff=100ms
attempt=2, duration=800ms, outcome=SOAP_RESPONSE

logical_elapsed=2050ms
logical_outcome=SUCCESS
~~~

Total logical elapsed includes marshalling, attempts, backoff, and response handling, so it need not equal the sum of attempt durations. Design metrics so retries are not miscounted as new business calls.

### 23.2. Avoid High-Cardinality Metric Labels

Use stable labels:

~~~text
partner=order-provider
operation=GetOrder
outcome=deadline_exceeded
transport=http
soap_version=1.1
~~~

Never put `orderId`, `userId`, request UUIDs, raw certificate fingerprints, or full URLs containing secret query strings into metric labels. That causes extreme cardinality explosions and leaks sensitive data.

### 23.3. Timeout Logs Must Identify the Phase

Structured log example:

~~~text
partner=order-provider
operation=GetOrder
phase=pool_acquire
attempt=2
elapsed_ms=850
remaining_budget_ms=1750
outcome=timeout
~~~

Add policy-governed correlation IDs as needed, but never log raw SOAP requests/responses or credentials. Under WS-Security, signatures, tokens, and certificate materials must stay protected.

## 24. Rollout Plan and Production-Like Staging Tests

Never enable ultra-short timeouts based solely on local tests—staging and production have real DNS, TLS, proxies, and latency profiles.

Rollout plan:

1. **Read the contract**: WSDL SOAP 1.1/1.2, endpoint URI, message sizes, WS-Security, side-effecting operations.
2. **Choose the HTTP sender**: JDK connection or Apache pooled client matching traffic and dependencies.
3. **Set explicit timeouts**: lease, connect, read/response; never rely on defaults.
4. **Set overall budgets**: aligned with application SLAs/SLOs and upstream remaining time.
5. **Design cancellation**: know whether the client can abort I/O and reclaim connections when deadlines expire.
6. **Set retry policies**: max attempts, backoff, retryable errors, idempotency, and quotas.
7. **Set concurrency caps**: pool max, bulkhead/semaphore, and rate limits.
8. **Run failure injection**: stalled headers, trickling bodies, pool exhaustion, TLS failures, SOAP Faults.
9. **Test SOAP contracts**: JAXB, XML namespaces, XSD, `SOAPAction`, WSDL binding, and independent generated clients.
10. **Load test**: p95/p99, throughput, memory, GC, active threads, pool pressure.
11. **Monitored rollout**: enable for a fraction of traffic or specific partner/operation groups where supported.
12. **Prepare rollback**: in case overly tight timeouts trigger false failures or retry storms.

### 24.1. Fast Dev Environments Mask Timeout Bugs

A SOAP server running on localhost has sub-millisecond round-trips and skips real TLS. It hides cross-region latency, proxies, HSM signing, certificate validation, cold connections, and overloaded partners.

Use latency injection alongside safely configured production-like certificates and proxies in staging to catch unrealistic timeout budgets.

### 24.2. Never Mask Contract Errors with Timeout Tweaks

If `marshalSendAndReceive` repeatedly throws JAXB unexpected-element errors, raising read timeout will not help. If the server returns a SOAP Fault due to a wrong `SOAPAction`, raising connect timeout is futile. Classify the error accurately before touching timeouts.

## 25. Hands-On Exercise: Designing Budgets for `GetOrder` and `SubmitPayment`

Suppose a system exposes two operations:

| Operation | Semantics | Time target |
|---|---|---|
| `GetOrder` | Queries order status | 3 seconds |
| `SubmitPayment` | May create side effects | 5 seconds |

The integration uses a Spring-WS SOAP client, JAXB `ObjectFactory`/`JAXBElement`, `WebServiceTemplate`, and HTTPS. The partner caps concurrency at 30 concurrent calls and requires SOAP 1.1 with WS-Security Timestamp + Signature.

### 25.1. Tasks

1. Author a minimal XSD/WSDL for both request/response pairs with explicit QNames.
2. Configure `Jaxb2Marshaller` and the SOAP message factory matching the binding.
3. Choose either the JDK HTTP sender or Apache pooled client and justify your choice.
4. Set pool max-per-route within partner policy, adding a bulkhead/rate limit where needed.
5. Choose explicit lease, connect, and read/response timeouts.
6. Create `DeadlineBudget` once at each operation's entry point.
7. Draw a diagram/timeline covering JAXB, pool, TCP, TLS, WS-Security, remote server, and response parsing.
8. Allow `GetOrder` up to two attempts on retryable errors, always bound to remaining budget.
9. Require `SubmitPayment` retries only with explicit idempotency and partner policy support.
10. Test normal SOAP responses with `MockWebServiceServer`.
11. Test SOAP Faults separately, distinct from network timeouts.
12. Test read timeout using an HTTP server that intentionally withholds headers.
13. Test a trickle response proving read timeout does not enforce total deadline.
14. Test a `max=1` connection pool with two competing calls.
15. Test TLS trust failure without disabling certificate validation.
16. Test caller deadline expiration and verify resource reclamation.
17. Test that retries never exceed max attempts, total budget, or partner quota.
18. Measure end-to-end p95/p99 with WS-Security and connection reuse active.
19. Build a dashboard with outcome tags separating lease/connect/read/deadline/SOAP Fault.
20. Document rollback steps if deadline errors spike after deployment.

**Passing criteria:** no unintended infinite timeouts; total budget tracked and enforced with proper transport cancellation; no blind retries on side-effecting operations; protocol, network, pool, and SOAP Faults all tested; TLS and WS-Security kept intact.

### 25.2. Two Reasoning Scenarios

**Scenario A:** Connect timeout is 1 second, read timeout is 3 seconds, and the server drips one XML fragment every 2 seconds so the full body takes 20 seconds. Why does the client never time out on any individual read while the user waits 20 seconds? Which mechanism must be added?

**Scenario B:** The client calls `SubmitPayment`, times out after 4 seconds, and does not know whether the server processed the payment. May it retry immediately? What data/contract additions are required to make retries safe?

## 26. Pre-Production Timeout Checklist

- [ ] Overall budget/SLO defined per SOAP operation and upstream caller.
- [ ] Connect timeout, read/response timeout, and pool lease timeout clearly separated.
- [ ] Never sum `connect + read` expecting a guaranteed total deadline.
- [ ] DNS, proxies, TLS, upload, download, and JAXB accounted for in timelines.
- [ ] `WebServiceTemplate` explicitly wired to the intended `WebServiceMessageSender`.
- [ ] Timeout APIs match Spring-WS/HttpClient versions without mixing HttpClient 4 and 5.
- [ ] No accidental 0/infinite timeouts outside explicit policy.
- [ ] Connection pool sizing, per-route limits, and backpressure configured.
- [ ] Budget created once; each retry draws from remaining budget.
- [ ] Retries enforce max attempts, backoff, timeout budget, and idempotency policy.
- [ ] HTTP client supports cancel/abort and passes resource-reclamation tests on expiration.
- [ ] `Future.get(timeout)` or `orTimeout` never mistaken for automatic socket closure.
- [ ] SOAP Faults classified separately from HTTP/transport/JAXB errors.
- [ ] Never blindly retry all SOAP Faults or payment operations.
- [ ] TLS certificate validation and WS-Security remain strictly enforced.
- [ ] Tests cover stalled headers, trickling bodies, and pool exhaustion.
- [ ] Tests cover cancellation, retry storms, and concurrency.
- [ ] Independent JAXB/XSD/WSDL/`SOAPAction` compatibility tests maintained.
- [ ] End-to-end p50/p95/p99 latency, attempt durations, and error phases monitored.
- [ ] Raw SOAP payloads, tokens, passwords, and secrets never logged.
- [ ] Production-like load tests and rollout/rollback plan ready.

## 27. Key Takeaways

- **Connect timeout** bounds the HTTP stack's connection setup phase; it does not mean DNS/TLS and the full call always finish within that window.
- **Read/response timeout** bounds part of receiving the reply; depending on the implementation, trickling bodies can still stretch total duration.
- **Pool acquisition timeout** bounds waiting for a connection from the pool, surfacing client-side saturation.
- **Overall deadline** is the shared budget across JAXB, SOAP interceptors, pool, network, TLS, server, response processing, and retries.
- **Individual timeouts do not automatically create a hard deadline.** Enforcing total time requires passing remaining budget down to transport and cancelling I/O on expiration.
- **Retries are not automatically safe:** side-effecting SOAP operations need idempotency/reconciliation and explicit budgets.
- **SOAP Faults differ from transport timeouts:** only a valid received SOAP Fault enters the Fault resolver flow.
- **Transport tests must go through real HTTP or network simulators**; `MockWebServiceServer` validates SOAP contracts, not socket timeouts.
- **Security and reliability go together:** never disable TLS/certificate validation or drop WS-Security to avoid timeout failures.

**Self-check question:** A SOAP client uses `WebServiceTemplate` and `HttpUrlConnectionMessageSender` with a 2-second connect timeout and a 4-second read timeout. The caller's overall SLO is 5 seconds, yet a server returns response chunks 3 seconds apart so `marshalSendAndReceive` takes 18 seconds. Explain why the two timeouts failed to protect the SLO, distinguish read timeout from overall deadline, propose how to enforce remaining budget/cancellation, and list three tests proving your solution does not leave sockets or threads pinned after the caller expires.
