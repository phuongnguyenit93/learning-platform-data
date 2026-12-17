# Correlating Application Logs with Network Flows Using Timestamps and Request IDs

## Learning Objectives

This lesson belongs to the **Java Applications** chapter of the **NETWORK_TROUBLESHOOTING** module. The module builds systematic network diagnostics from identifying symptoms and impact scope through DNS, IP, routing, TCP, TLS, and HTTP—using probes, logs, and packet analysis to pinpoint causes instead of changing settings by guesswork. In Java systems, a single failed request leaves traces across **application logs**, **distributed traces**, **proxy access logs**, **PCAP TCP streams**, and **flow logs**, none of which automatically share a single universal identifier.

This lesson explains how to stitch them together using **normalized timestamps, request identifiers, connection metadata, and stage-by-stage evidence**. Good analysis goes beyond finding an error log line: it proves how far a specific request traveled, which process handled it, which upstream attempts it triggered, and whether it stopped at DNS, TCP, TLS, HTTP/gRPC, or application logic.

After this lesson, you will be able to:

- Design **structured logs** containing UTC `timestamp`, `service`, `instance`, `request_id`, `trace_id`, `span_id`, `parent_span_id`, `attempt`, `remote_ip:port`, and redacted error codes without leaking secrets.
- Distinguish **correlation ID**, W3C Trace Context (`traceparent`/`tracestate`), **span ID**, session/user ID, **connection ID**, HTTP/2 stream ID, and TCP 5-tuple.
- Safely initialize and clear SLF4J **MDC** around servlet requests, while spotting context loss across `CompletableFuture`, executors, Reactor, virtual threads, and async callbacks.
- Separate Java wall-clock time (`Instant.now()`) from monotonic elapsed timing (`System.nanoTime()`), and compute uncertainty bounds when comparing skewed clocks across hosts.
- Trace `client -> reverse proxy/API gateway -> Java server -> Java HTTP client -> backend` using **trace propagation**, request IDs, logs, and NAT/connection mappings.
- Explain why **one TCP connection carries many HTTP requests**, one HTTP request can spawn **multiple TCP connections/attempts**, and HTTP/2/gRPC multiplex streams.
- Interpret `UnknownHostException`, `ConnectException`, `HttpConnectTimeoutException`, `SSLHandshakeException`, `SocketTimeoutException`, HTTP 502/503/504, and gRPC statuses without guessing root cause from exception names alone.
- Pick proper capture points, BPF/display filters, SYN/ACK/RST/FIN/retransmission clues, TLS ClientHello/SNI, and log correlations without decrypting payloads.
- Run an investigation built on **falsifiable hypotheses**, explicit confidence levels (Observed / Inferred / Confirmed), bounded impact, and sensitive-data protection.
- Practice using JDK HTTP Client, Spring Servlet filter, structured JSON logs, multi-hop timelines, 12 real-world scenarios, and 20 exercises with solutions.

> **Core Rule:** A `request_id` identifies a *logical request*; a TCP 5-tuple identifies a *transport flow at a single vantage point*. They are rarely 1:1—especially with keep-alive, pooling, retries, proxies, NAT, and HTTP/2.

## 1. Opening Problem: Java Times Out While PCAP Shows No HTTP Response

A Java service `orders-api` records a request:

```text
2026-12-08T02:10:04.120Z orders-api
 request_id=req-f83 trace_id=4bf92f3577b34da6a3ce929d0e0e4736
 method=POST path=/v1/orders status=504 duration_ms=3012
 upstream=inventory.internal:8443 error=upstream_timeout
```

Other teams report:

- Ingress/gateway logs `status=504`, yet the `inventory` backend logs `200` on some calls.
- A PCAP on `orders-api`'s node captures SYN/SYN-ACK, TLS Application Data, and ACKs, yet **HTTP content is unreadable due to TLS**.
- Networking sees several retransmissions; the app team sees `java.net.http.HttpTimeoutException`.
- Traffic from `orders-api` to `inventory` crosses an L7 proxy, NAT, and a pooled HTTP/2 connection.

Possible causes include inventory responding after caller timeout, the L7 gateway expiring before Java, ACK/packet loss, slow TLS handshakes, queues/circuit breakers, DNS shifts, or stale idle-expired pooled sockets. TLS ciphertext inside a PCAP never proves "the server never sent HTTP."

**Problem to solve:** Determine **which request**, **which attempt**, **reached which proxy/backend**, **at what exact time**, **over which TCP/TLS stream**, **which hop timed out**, and **what evidence rules out competing hypotheses**.

## 2. Request Flow and Packet Flow Diagram

```mermaid
flowchart LR
  U["User client<br/>trace/correlation"] --> G["Ingress / LB / WAF<br/>edge request log"]
  G --> A["orders-api JVM<br/>MDC + span + client pool"]
  A --> P["Egress proxy / NAT<br/>connection and flow logs"]
  P --> B["inventory JVM<br/>server request log"]
  A -. "outbound TCP/TLS" .-> N["Client/container/host PCAP"]
  B -. "ingress TCP/TLS" .-> M["Backend/node PCAP"]
```

Telemetry layers:

| Source | Helps Confirm | Insufficient Alone to Prove |
|---|---|---|
| Java server access/app log | Method/path, arrival time, status, request ID, handler errors | Packets left NIC or backend received upstream call |
| Java HTTP client log/span | Upstream target, attempt, timeout, status, elapsed | Fresh vs. reused socket unless logged |
| Distributed trace | Parent/child RPC links, relative spans, topology | Every network hop instrumented or every span sampled |
| Gateway/proxy access log | Frontend request, route/upstream, 5xx emitter, retries, upstream code | Whether client actually received response over return path |
| DNS/TCP/TLS telemetry | Resolver IP, socket peer, handshake/socket errors | Encrypted HTTP bodies/statuses |
| PCAP | IP/port/flags/seq/ACK/time, TLS record sizes, path loss | HTTPS `request_id` without parallel app logs |
| Flow logs / NAT / conntrack | Tuple translations, allow/deny, byte counts/times | HTTP/gRPC status or business commit |
| Backend app log | Request reached handler, app status, processing duration | Whether client got reply or proxy timed out first |

**No single source holds absolute truth.** Every claim is bounded by capture location, clock state, sampling rate, and logging coverage.

## 3. Identifiers: Request, Trace, Span, and Connection

### 3.1. What Each Identifier Tracks

| Identifier | Typical Scope | Common Pitfall |
|---|---|---|
| `request_id` | One inbound logical request at ingress/service | Gateways may regenerate it; retries may preserve or swap it |
| `trace_id` | One distributed trace across services | Drops under sampling or broken propagation; never use as auth/secret |
| `span_id` | One operation in a trace (server/client/internal) | One request spawns many spans; span ID != HTTP/2 stream ID |
| `parent_span_id` | Causal link between spans | Async fan-out / span links differ from strict parent-child |
| `attempt` | Nth try of a downstream call | Retries may switch connections/endpoints |
| `connection_id` | Process/proxy connection ID if instrumented | Reused across many requests; not always present |
| HTTP/2 `stream_id` | Stream inside *one* HTTP/2 connection | Not globally unique across sockets; not trace/span ID |
| TCP 5-tuple | Src IP:port, dst IP:port, protocol **at one hop** | Rewritten by NAT/LB/proxy; tuples get reused post-close |
| User / session ID | Business identity | Sensitive; never correlate packets via it or expose publicly |
| `X-Request-ID` header | Transport header if enabled | Untrusted clients can spoof or inject newlines/log-injection |

One trace spans multiple inbound requests, async queues, and retries; one request spawns multiple spans. **Request -> span -> attempt -> connection** is **many-to-many**, not 1:1.

### 3.2. W3C Trace Context: Standard Carrier

`traceparent` in W3C Trace Context follows:

```text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
               version     trace-id (16 B)          parent-id (8 B)      flags
```

- `trace-id`: 16 bytes (32 hex chars), cannot be all zeros.
- `parent-id`: 8 bytes (16 hex chars), cannot be all zeros.
- `trace-flags`: indicates sampling state per spec; `01` does not prove backends stored every log.
- `tracestate`: carries vendor-specific fields; bound and validate per trust policy.
- `baggage`: propagates key-value context; **never stuff PII, tokens, or credentials** into baggage or span attributes.

In production, rely on **OpenTelemetry or supported SDK instrumentation** to parse/inject/extract headers; avoid hand-rolled parsers lacking strict format/length checks. Sanitize headers from untrusted edges; `trace_id` is never proof of authorization.

### 3.3. Standalone Correlation IDs Without Tracing

When distributed tracing is unavailable, trusted ingress can generate a random UUID `request_id` and forward it internally, or services generate internal IDs safely.

Never blindly trust public client `X-Request-ID` headers to anchor incident timelines: attackers inject newlines, control characters, collisions, or spoofed strings. Enforce **trusted boundaries, max length, allowed charset, and normalization**. Otherwise generate a fresh server ID and log any sanitized client-provided header purely as untrusted metadata.

### 3.4. Uniqueness Alone Does Not Link Logs Across Proxies

Proxy A logs `req-123`, Proxy B generates `pxy-999`, and backends log only OTel `trace_id`. Verify the **propagation/mapping rules**: either gateways log `incoming_id -> outbound_id` pairs or every hop preserves a shared trace ID. Never match unrelated strings across namespaces by appearance.

### 3.5. One ID Does Not Replace Network Flow Evidence

Two logs sharing `trace_id` show they **claim the same trace context**, not that packets shared one TCP stream. Conversely, matching TCP 5-tuples across PCAPs suggests the same flow only after verifying NAT, port reuse, SYN sequence numbers, and timestamps. Both datasets complement—never replace—each other.

## 4. Time: Normalizing Wall Clocks and Monotonic Elapsed Timing

### 4.1. Two Clock Types in Java

- `Instant.now()` / `System.currentTimeMillis()`: **wall-clock time** for cross-system log timestamps; jumps forward/backward on NTP steps, VM snapshots, or wrong timezone formatting.
- `System.nanoTime()`: **monotonic elapsed source** solely for measuring durations **within the same process/runtime**; its origin is arbitrary (not UNIX epoch) and incomparable across machines/processes.
- Standardize logs on **ISO 8601 UTC** (`Z` or explicit offset), millisecond or microsecond precision, alongside service/instance fields.

Example:

```java
import java.time.Duration;
import java.time.Instant;

Instant eventTime = Instant.now(); // timestamp for cross-source alignment
long started = System.nanoTime();

// ... measured operation ...
long elapsedNs = System.nanoTime() - started;
long elapsedMs = Duration.ofNanos(elapsedNs).toMillis();

// Never convert System.nanoTime() into a Unix epoch timestamp.
```

Never compute one-way network latency by subtracting raw wall-clock timestamps from two machines without verified clock synchronization.

### 4.2. Normalizing Mixed Timezones

```text
Client event          2026-12-08T09:10:04.120+07:00
UTC equivalent        2026-12-08T02:10:04.120Z

Gateway event         2026-12-08T02:10:04.125Z
Backend event         2026-12-08T02:10:04.410Z
```

The first two events sit **5 ms apart, not 7 hours apart**. Convert every timestamp to UTC while recording original offsets/sources before correlating.

### 4.3. Uncertainty and Clock Skew

Suppose three hosts have UTC offsets:

```text
Client:   +120 ms
Gateway:   -20 ms
Backend:   +65 ms
```

A gateway log showing an earlier wall timestamp than the client's send log does not prove time travel—it shows clock skew. If Host A has +/-50 ms uncertainty and Host B has +/-30 ms, A–B comparisons carry roughly +/-80 ms uncertainty. Never rank two events separated by 10 ms across poorly synced hosts.

### 4.4. Time Sync and Measurement Sources

- Inspect NTP/`chrony`/PTP sync health across hosts/VMs as authorized.
- Distinguish timestamps from Java logs, kernel PCAPs, proxy access logs, cloud flow logs (often minute-aggregated), and observability collectors.
- **Event time** differs from **ingestion time**: shipper buffering/retries delay arrival in Elasticsearch/OpenSearch/Loki.
- Document **clock skew bounds**, timestamp precision, sampling, and timezones; "same minute" dashboards cannot align single requests.
- Containers/Kubernetes share host kernel clocks, yet sidecars, log shippers, and external SaaS APIs still vary in formatting and ingestion lag.

### 4.5. Where Did the Timeout Fire?

```text
orders-api wall clock start: 02:10:04.120Z
Java monotonic duration:     3012 ms
orders-api wall clock end:   02:10:07.132Z
gateway upstream timeout:    3000 ms (separate policy)
```

Close numerical values never prove the same timer fired without inspecting logs on each hop. Even with zero skew, client-side timeout frequently leaves the server finishing and logging `200` **after the caller gave up**.

## 5. Structured Log Schema for Java Network Diagnostics

### 5.1. Example Structured Log Record

```json
{
  "timestamp": "2026-12-08T02:10:04.120Z",
  "level": "WARN",
  "service": "orders-api",
  "environment": "prod",
  "instance": "orders-api-7f5b",
  "zone": "zone-a",
  "request_id": "req-f83",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "event": "http.client.attempt.complete",
  "http_method": "GET",
  "http_route": "/internal/inventory/{sku}",
  "peer_service": "inventory",
  "peer_host": "inventory.internal",
  "peer_port": 8443,
  "attempt": 2,
  "duration_ms": 1508,
  "outcome": "timeout",
  "error_type": "java.net.http.HttpTimeoutException"
}
```

Illustrative **JSON schema**—not out-of-the-box output from default Logback/OTel/Spring. App code, MDC, or agents must populate fields; never assume an agent automatically logs `peer_host`, `attempt`, and `http_route`.

### 5.2. Recommended Fields and Sources

| Field | Source | Notes |
|---|---|---|
| `timestamp`/`timezone` | UTC logger formatter | Record event time, not ingestion time |
| `service/env/version/instance/node` | Deployment metadata | Pod IP/zone updates on rescheduling |
| `request_id` | Trusted gateway or app-generated | Never copy raw untrusted client headers |
| `trace_id/span_id` | Tracing SDK/agent | Watch sampling and async gaps |
| `event`/`operation` | Instrumented app code | Keep low-cardinality enums |
| `method/route` | Servlet/WebFlux/gRPC metadata | Route template instead of raw URI with PII |
| `peer host/port/IP` | HTTP client / socket / tracing | Logical DNS name != resolved IP |
| `attempt` | Retry wrapper/instrumentation | Distinguish logical call from physical attempts |
| `http_status/grpc_status` | Protocol reply | HTTP 200 != gRPC OK |
| `duration_ms` | `nanoTime`/instrumentation | Document exact phase start/end |
| `error_type/phase` | Exception taxonomy | Strip secrets/URL queries from error strings |
| `connection_id/local_ip/port` | Proxy/socket telemetry if exposed | JDK `HttpClient` omits local ephemeral port by default |
| `upstream_target/zone` | LB/proxy/backend telemetry | Can shift across retries |

### 5.3. Structured Event Logs vs. Prose Logs

```text
POOR: API call timed out, network must be down.
GOOD: http.client.attempt.complete peer=inventory.internal:8443
      attempt=2 duration_ms=1508 outcome=timeout
      error_type=HttpTimeoutException request_id=req-f83
      trace_id=... sampling=recorded
```

Attach **stage** (`dns`, `connect`, `tls`, `write`, `response`, `pool_acquire`) whenever telemetry captures it. Never stamp "TLS timeout" purely from seeing a 3,012 ms total duration.

### 5.4. Never Trade Security for Debuggability

Avoid logging `Authorization`, `Cookie`, tokens, passwords, signed query strings, session IDs, raw bodies, TLS keys, or PII. Stick to route templates, header allowlists, opaque random IDs, and auditable redaction.

**`trace_id` is not a secret**, yet it can help outsiders correlate internal systems if leaked—never treat it as auth proof, and protect observability backends with RBAC, encryption, and bounded retention.

## 6. Request Context Propagation and Preventing MDC Contamination

### 6.1. SLF4J MDC Is Bound to Execution Context

SLF4J MDC stores per-thread/context correlation keys injected into log lines. Never assume MDC propagates automatically across `Executor` threads, reactive subscribers, virtual threads, or async HTTP callbacks.

Because servlet containers reuse worker threads from pools, omitting `MDC.remove` in `finally` leaks Request A's `request_id` onto Request B, producing **false correlations** and cross-user metadata leakage.

### 6.2. Scoping Rules

1. Generate or validate a **trusted request ID** at the inbound boundary.
2. Put into MDC **before** writing request logs, sanitizing external inputs.
3. Inject `trace_id`/`span_id` via tracing integration; never fabricate fake span IDs.
4. Propagate **context explicitly** across async handoffs using library hooks.
5. **Restore/clear** MDC on every exit branch (success, exception, cancellation).
6. Never store credentials or session secrets inside MDC.

### 6.3. Java 17 / Spring Boot 3 vs. Legacy Stacks

Examples below use `jakarta.servlet.*` (Spring Boot 3+), rather than `javax.servlet.*` from Spring Boot 2. Spring WebFlux uses Reactor `Context` rather than thread-local MDC, so the servlet filter below **does not apply directly to WebFlux**.

## 7. Technical Limitations Before Writing Instrumentation Code

### 7.1. A Single Filter Does Not Build Distributed Tracing

A Spring filter creates a local `request_id` and logs begin/exit, yet does **not** automatically:

- Emit compliant distributed spans or inject W3C `traceparent` on outbound HTTP calls.
- Propagate `trace_id` into `CompletableFuture`/`Executor`/Reactor callbacks.
- Track hidden SDK/proxy retries underneath calls.
- Expose local TCP ephemeral ports, DNS answers, or pool socket IDs.
- Link HTTP/2 streams 1:1 to PCAP `tcp.stream` indices.

Use version-matched tracing agents/SDKs for full spans and validate emitted fields live.

### 7.2. Never Mistake `X-Forwarded-For` Client IPs for Socket Peers

Behind proxies/LBs, `request.getRemoteAddr()` reflects the proxy TCP peer (unless proxy headers are safely processed). `X-Forwarded-For` / `Forwarded` are trustworthy **only when parsed along a trusted proxy chain**. Never copy raw untrusted XFF strings into `peer_ip` for PCAP filtering.

### 7.3. Not Every Network Error Enters an HTTP Request Context

DNS lookups, TLS handshakes, and idle pool pruning occur **before servlets run** or on background pool threads. Network failures may emit zero servlet request logs; when IDs are absent, correlate via **UTC windows, socket/proxy metadata, and real traces** instead of fabricating request IDs for raw packets.

## 8. Practical Example: Spring Boot 3 Servlet Filter Generating Request IDs

This Java 17+ / Spring Boot 3+ / `jakarta.servlet` / SLF4J sample demonstrates **safe MDC scoping**, not a replacement for production distributed tracing. It generates a fresh server ID **regardless of incoming headers** to block header spoofing/injection.

```java
package example.diagnostics;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public final class RequestCorrelationFilter extends OncePerRequestFilter {
    private static final Logger LOG =
        LoggerFactory.getLogger(RequestCorrelationFilter.class);

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        // Server-generated, not a raw untrusted X-Request-ID.
        String requestId = UUID.randomUUID().toString();
        long started = System.nanoTime();

        // Useful to client support, but not an authorization credential.
        response.setHeader("X-Request-ID", requestId);

        try (MDC.MDCCloseable ignored =
                 MDC.putCloseable("request_id", requestId)) {
            LOG.info("http.server.filter.begin method={}", request.getMethod());
            try {
                chain.doFilter(request, response);
            } finally {
                long durationMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - started
                );
                LOG.info(
                    "http.server.filter.exit status_at_exit={} duration_ms={}",
                    response.getStatus(), durationMs
                );
            }
        }
    }
}
```

### 8.1. Strengths of This Sample

- Assigns an opaque, PII-free ID per filter execution.
- Restores/clears `request_id` in MDC automatically via `try-with-resources`, even on exceptions.
- Computes duration monotonically via `System.nanoTime()`.
- Avoids logging query strings, cookies, JWTs, bodies, or untrusted `X-Request-ID` values.
- Echoes the ID in response headers for support/client correlation when an HTTP reply arrives.

### 8.2. Known Limitations

- `filter.exit` marks **when `chain.doFilter` returns**. Under async servlets or late error handlers, final status may change later—never call `status_at_exit` the wire status without an `AsyncListener` completion hook.
- `OncePerRequestFilter` has async/error dispatch semantics; track context across dispatches properly.
- OTel Java agents manage trace/span propagation automatically; avoid duplicate manual trace ID generation.
- If you want **one shared ID across gateway <-> services**, let trusted ingress generate/validate it or standardize on W3C Trace Context; otherwise log `parent_request_id -> local_request_id` mappings safely.
- Pre-servlet rejections (TLS handshake failure, TCP resets) **never execute this filter**.

### 8.3. Structured JSON Layout and MDC Keys

MDC stores context key-value pairs; **it does not serialize JSON itself**. Configure your Logback/Log4j2 JSON encoder with UTC ISO 8601 timestamps and consistent field names:

```json
{
  "timestamp": "2026-12-08T02:10:04.120Z",
  "service": "orders-api",
  "level": "INFO",
  "event": "http.server.filter.begin",
  "request_id": "f6aa747c-93a0-4c78-bc84-04db16fb60be",
  "method": "POST",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7"
}
```

`trace_id`/`span_id` appear only if tracing instrumentation populates them; the filter only sets `request_id`. Standardize field casing (`request_id` vs. `requestId`) across log pipelines.

### 8.4. Log HTTP Route Templates Instead of Raw URIs

Never log `/users/123456/orders?token=...` verbatim. Once MVC routes match, emit templates such as `/users/{userId}/orders`. Strip secret query parameters and user identifiers from logs.

## 9. Asynchronous Processing: Context Propagation and MDC Restoration

### 9.1. Why Async Execution Loses Request IDs

`CompletableFuture.supplyAsync`, executors, Reactor pipelines, Kafka consumers, async servlets, and Netty loops switch threads. Standard thread-local MDC **does not traverse thread boundaries safely**. Typical symptoms:

- Inbound request logs `request_id=req-A` while outbound async logs lack any ID.
- Request B inherits `request_id=req-A` from an uncleaned pooled thread.
- Child spans split into orphan traces with fresh `trace_id`s.

Never "solve" this with global static request IDs or reckless `InheritableThreadLocal` over pools—both leak user contexts across concurrent threads.

### 9.2. Recommended Propagation Patterns

Prefer **native framework / OpenTelemetry context propagation**:

- Spring MVC async: configured `TaskExecutor`/OTel hooks covering `Callable`/`DeferredResult`.
- Reactor/WebFlux: Reactor `Context` + context-propagation libraries rather than assuming one thread's MDC holds truth.
- gRPC: Context/call interceptors and tracing integrations.
- Messaging: inject/extract trace headers per trusted boundary rules.
- Java virtual threads: verify context lifecycle, cancellation, and OTel propagation support per JDK version.

### 9.3. Runnable Wrapper Example for Manual Executors

Illustrative **MDC scoping** only—does not replace OpenTelemetry span propagation:

```java
import java.util.Map;
import org.slf4j.MDC;

public final class DiagnosticMdc {
    private DiagnosticMdc() {}

    public static Runnable wrap(Runnable task) {
        Map<String, String> captured = MDC.getCopyOfContextMap();

        return () -> {
            Map<String, String> previous = MDC.getCopyOfContextMap();
            try {
                if (captured == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(captured);
                }
                task.run();
            } finally {
                if (previous == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previous);
                }
            }
        };
    }
}
```

Usage with **owner code approval**:

```java
executor.execute(DiagnosticMdc.wrap(() -> {
    // Worker logs inherit captured MDC strictly for this task.
    service.refreshSnapshot();
}));
```

**Caveat:** Never ship `captured` over networks or store secrets in MDC (`getCopyOfContextMap()` can return `null`). This wrapper does not propagate OTel spans, cancellations, or deadlines, and double-wrapping executors already instrumented by OTel can conflict.

### 9.4. Restoring Previous Scopes Cleanly

Notice the wrapper restores `previous` instead of blindly calling `MDC.clear()`—preventing nested synchronous calls from wiping outer framework keys like `tenant` or `trace_id`.

### 9.5. Context Across Retry Callbacks

Outbound retries often schedule onto timer threads. Ensure retry instrumentation preserves `trace_id`, `request_id`, `attempt`, and parent span rather than letting retry logs look like detached calls.

## 10. JDK HTTP Client: Logging Bounded Durations and Error Categories

Java 17+ synchronous `java.net.http.HttpClient` snippet measuring total **one `send()` invocation**, without claiming to measure DNS/TCP/TLS individually. Uses documentation domain without tokens or PII.

```java
package example.diagnostics;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import javax.net.ssl.SSLHandshakeException;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;

public final class InventoryProbe {
    private static final Logger LOG =
        LoggerFactory.getLogger(InventoryProbe.class);

    private final HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

    public int fetchStatus() throws IOException, InterruptedException {
        // In a real request, pull the trusted ID from request context.
        String requestId = UUID.randomUUID().toString();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://inventory.example.test/stock"))
            .timeout(Duration.ofSeconds(5))
            .header("X-Request-ID", requestId)
            .GET()
            .build();

        long started = System.nanoTime();

        try (MDC.MDCCloseable ignored =
                 MDC.putCloseable("request_id", requestId)) {
            try {
                HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding()
                );
                long duration = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - started
                );
                LOG.info("http.client.complete peer=inventory.example.test"
                    + " status={} duration_ms={}",
                    response.statusCode(), duration);
                return response.statusCode();
            } catch (HttpConnectTimeoutException e) {
                logFailure("connect_timeout", started, e);
                throw e;
            } catch (HttpTimeoutException e) {
                logFailure("request_timeout", started, e);
                throw e;
            } catch (SSLHandshakeException e) {
                logFailure("tls_handshake_failure", started, e);
                throw e;
            } catch (IOException e) {
                logFailure("io_failure", started, e);
                throw e;
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                LOG.warn("http.client.interrupted peer=inventory.example.test");
                throw e;
            }
        }
    }

    private static void logFailure(
            String category, long started, Exception error) {
        long duration = TimeUnit.NANOSECONDS.toMillis(
            System.nanoTime() - started
        );
        LOG.warn("http.client.failed category={} error_type={}"
                + " duration_ms={}",
            category, error.getClass().getName(), duration);
    }
}
```

### 10.1. What This Example Measures

- Whether a logical `send()` succeeded or hit one of the categorized exceptions, with monotonic `duration_ms`.
- Received HTTP status when an HTTP response arrived.
- Coarse failure taxonomy choosing the next diagnostic step without logging raw `e.getMessage()` containing URIs/PII.
- `connectTimeout=2s` and request `timeout=5s` per JDK `HttpClient` behavior.

### 10.2. What It Does **Not** Measure

- **Does not isolate DNS, TCP handshake, or TLS handshake durations**: `send()` may reuse sockets, multiplex HTTP/2, cross proxies, or trigger internal retries.
- **Does not reveal local ephemeral port or actual remote IP**: FQDNs resolve dynamically and proxies/NAT rewrite peers.
- `connectTimeout` only bounds **new connections**, not pooled requests.
- `HttpTimeoutException` indicates an API request timeout—not proof of packet loss or TLS failure.
- `discarding()` still executes an actual HTTP request with network/server side effects; run only in small counts against authorized targets.
- Generating a fresh UUID per call works for standalone tests; live services propagate trusted inbound IDs and record `attempt` per retry.

### 10.3. Layer-Based Exception Taxonomy

| Java Exception / Signal | Clue | Differentiating Evidence |
|---|---|---|
| `UnknownHostException` | Resolver failed lookup | DNS A/AAAA/`ndots`, cache, resolver logs |
| `ConnectException: Connection refused` | TCP RST/rejection at connect | SYN/RST sender, port/listener, firewall |
| `HttpConnectTimeoutException` | Fresh connection setup timed out | SYN/SYN-ACK, proxy/DNS, connect timer |
| `SocketTimeoutException` | Connect/read socket timeout per call site | Stack/call phase, TCP ACK, app reply |
| `HttpTimeoutException` | JDK `HttpRequest` timeout | Overall request timer, reuse, server/proxy logs |
| `SSLHandshakeException` | TLS handshake/cert/protocol/trust | SNI/SAN/CA/ALPN, TLS alerts, cert metadata |
| `SSLException` | Broader TLS-layer failure | TLS logs, RST/alerts, peer policy |
| `EOFException` / `SocketException` | Connection close/reset or I/O drop | FIN/RST direction, idle pool reuse |
| HTTP `502/503/504` | Actual HTTP reply arrived | LB vs. proxy vs. backend logs, selected target |
| gRPC `UNAVAILABLE`/`DEADLINE_EXCEEDED` | Transport/backend/deadline failure | `grpc-status`/trailers, peer/proxy/backend logs |

Exceptions frequently **wrap underlying causes** (e.g., `CompletionException`/`ExecutionException` on async futures); inspect sanitized causal chains across your exact client library/version rather than assuming identical taxonomy across Apache HttpClient, OkHttp, Reactor Netty, and JDBC.

## 11. OpenTelemetry for Java: Multi-Service Traces

### 11.1. Difference from Manual ID Logging

An OTel tracer creates **server spans** on inbound HTTP, **client spans** on outbound HTTP/gRPC, injects/extracts `traceparent`, and links everything under one `trace_id` across Spring MVC, WebFlux, gRPC, JDBC, and HTTP clients **depending on agent/library version and config**.

Hypothetical hierarchy:

```text
Trace 4bf92f3577b34da6a3ce929d0e0e4736
 |
 +-- Server span orders-api POST /v1/orders
      |
      +-- Client span inventory GET /stock, attempt 1 (timeout)
      |
      +-- Client span inventory GET /stock, attempt 2 (200)
           |
           +-- Server span inventory GET /stock
```

If instrumentation creates **one** client span covering all retries, attempts appear as attributes/events rather than child spans. **Check actual instrumentation and proxy retries** rather than assuming every retry spawns a span.

### 11.2. Correlating Logs via Trace Context

Log entries inside active spans pull `trace_id` and `span_id` from **active SDK context** rather than fabricating values:

```text
orders-api log:
  request_id=req-f83 trace_id=4bf... span_id=00f...
inventory log:
  trace_id=4bf... span_id=9a8... parent=00f...
```

When traces are sampled out by policy, logs may still show `trace_id` while tracing UIs lack spans—that **never proves the request skipped the backend**.

### 11.3. Propagation Across Proxies and Meshes

Proxies may forward `traceparent` untouched, overwrite request IDs, create **new spans** on TLS/HTTP termination, require B3/proprietary propagation formats, or add retries/SNI overrides. Audit **permitted headers** and proxy propagation rules, keeping sensitive `tracestate`/`baggage` fields out of public logs.

### 11.4. Async Fan-Out, Queues, and Batching

An inbound request fanning out to async queues or batch consumers breaks strict parent-child spans; OTel **span links** express multi-producer causality better. Rather than forcing one `request_id` across decoupled batches, pair trace links with pseudonymized operation/message IDs per policy.

### 11.5. Never Turn Request IDs into User-Tracking Cookies

`trace_id` and `request_id` are operational correlation keys, not persistent cross-day/cross-user tracking IDs. Enforce sampling, retention limits, and RBAC matching data classification.

## 12. Mapping Logical Requests onto Network Flows

### 12.1. Step-by-Step Hop Mapping

```text
Logical operation:
  request_id=req-f83, trace_id=4bf...
  orders-api calls inventory, attempt=2

At client socket (if instrumented):
  10.12.1.25:51142 -> 10.25.2.80:8443 TCP

At egress proxy/NAT:
  10.40.1.5:60022 -> 10.35.1.42:8443 TCP

At backend:
  peer 10.40.1.5:60022 -> 10.35.1.42:8443
```

Private/documentation IPs are illustrative. Never merge two tuples solely from timestamp proximity—verify **NAT mappings, egress proxy request logs, connection lifecycles, and synchronized clocks**.

### 12.2. TCP 5-Tuples Are Not Permanent IDs

A 5-tuple (protocol, src IP, src port, dst IP, dst port) recycles ephemeral ports after closure. With HTTP keep-alive/multiplexing, multiple requests share one 5-tuple sequentially or concurrently. Mid-stream captures also miss initial SYN/window-scale options.

### 12.3. Local and Remote Socket Metadata in Java

Not every Java HTTP API exposes local ephemeral ports, resolved IPs, or connection IDs; Netty channel IDs exist **only inside one JVM process**. Combine proxy logs, OS socket telemetry, and transport instrumentation rather than guessing ports from `HttpTimeoutException`.

### 12.4. Narrow Candidate Flows Carefully With Timestamps

If a PCAP captures 12 TLS streams to `inventory:8443` within 200 ms around one Java timeout, timestamps alone cannot pick one stream. Intersect Pod IP, local port, target backend, proxy ID, NAT logs, SNI, and timing—if ambiguity remains, report **multiple candidate flows** honestly rather than guessing a `tcp.stream`.

## 13. Keep-Alive, Pooling, HTTP/2, and gRPC Complicate Correlation

### 13.1. Multiple Requests Share One Socket

HTTP/1.1 keep-alive reuses **one TCP socket over time**; HTTP/2 runs multiple concurrent streams on **one TCP/TLS session**, sharing congestion control and sockets. One TCP retransmission stalls multiple concurrent streams rather than mapping exclusively to one `request_id`.

```text
TCP 10.12.1.25:51142 -> 10.25.2.80:8443
  TLS session
    HTTP/2 stream 1: request_id=A, GET /inventory/1
    HTTP/2 stream 3: request_id=B, GET /inventory/2
    HTTP/2 stream 5: request_id=C, GET /inventory/3
```

Encrypted PCAPs **hide stream IDs and `request_id`s**; rely on HTTP/2 client/proxy per-stream telemetry for request attribution alongside packet timing for transport analysis.

### 13.2. One Request Spawns Multiple Connections

A single logical call may resolve multiple IPs, open two socket legs across a proxy, retry across endpoints on connect/503/deadline errors, incur hidden gateway retries, fail over after stale pool resets, or fan out downstream—so one `request_id` legitimately touches multiple 5-tuples or reaches backends twice.

### 13.3. Retry Amplification and Idempotency

Suppose Java retries 2x and the gateway retries 2x per upstream try:

```text
Logical request req-A
  Java outbound attempt 1
    Gateway upstream attempt 1 -> inventory Pod P1 (timeout)
    Gateway upstream attempt 2 -> inventory Pod P2 (200)
  Java outbound attempt 2 (if caller unaware attempt 1 succeeded)
    Gateway upstream attempt 1 -> inventory Pod P3 (200)
```

Two backend commits can occur for one user action. On non-idempotent POSTs, this creates **business/data corruption**, not just network noise. Audit retry budgets and enforce idempotency keys rather than broadening retries.

### 13.4. Redirects and Transparent Middleware

3xx redirects, service meshes, SDK caching, and proxy rewrites shift target hosts/ports away from original URLs. Track sanitized redirect chains, selected upstreams, and physical attempts. (Note `followRedirects(NEVER)` in Section 10's probe isolates variables cleanly.)

### 13.5. gRPC Status Differs from HTTP Status

gRPC over HTTP/2 can return HTTP 200 alongside trailers carrying `grpc-status=14` (`UNAVAILABLE`) or `4` (`DEADLINE_EXCEEDED`). `CANCELLED` often means caller cancellation rather than a backend TCP RST. Correlate method, trace ID, remaining deadline, peer endpoint, and `grpc-status` **per stream**.

### 13.6. Scopes of Stream, Connection, and Socket IDs

Wireshark `tcp.stream` is local to **one PCAP file**; HTTP/2 `stream_id` is local to **one socket**; JVM PID/FD/channel IDs belong **strictly to one host/process lifetime**. Always pair every ID with its scope and timestamp.

## 14. DNS and Java Resolver: Hostnames in Logs Are Not Wire IPs

### 14.1. Steps Before TCP SYN

```text
Application URI host: inventory.internal
    |
Java/JDK/framework resolver -> A/AAAA/search domains/cache
    |
Address selection -> IPv4/IPv6 target IP
    |
Optional proxy / mesh service discovery
    |
TCP SYN to effective destination
```

JVMs use JVM caches, OS resolvers, custom Netty resolvers, service discovery, or egress proxies depending on stack. Logging `peer_host=inventory.internal` **never proves which IP handled that attempt**.

### 14.2. `UnknownHostException` Emits Zero SYNs

Failed DNS lookups emit zero `tcp port 8443` packets. Conversely, valid DNS caches skip wire DNS queries during the request—absence of DNS packets proves neither skipped resolution nor DNS failure, and forward proxies often resolve remotely.

### 14.3. Keep IPv4 and IPv6 Separate

Dual-stack endpoints return A and AAAA. If the JVM dials IPv6 while captures filter IPv4, captures look empty. Track **address family, resolved IP:port, destination tuple, and IPv6 routes**; never blindly disable IPv6 across production as a first test.

### 14.4. Java DNS Cache and TTL

`InetAddress` caching varies by JDK, `java.security` properties, and runtime environment. Never hardcode a universal assumed TTL; compare **actual resolved endpoints** in client/conn telemetry across fresh attempts.

### 14.5. Proxies Shift the DNS Boundary

When Java dials a forward proxy, local DNS resolves the proxy name while **the proxy resolves upstream targets**. Check proxy configs, schemes, `CONNECT` logs, and proxy-side DNS telemetry.

## 15. TCP Timeline: Locating SYN, ACK, Retransmissions, and Resets by Direction

### 15.1. Sample Transport Sequence

```text
02:10:04.150 Client -> Server SYN, MSS 1460
02:10:04.172 Server -> Client SYN, ACK
02:10:04.173 Client -> Server ACK
02:10:04.180 Client -> Server TLS ClientHello
02:10:04.207 Server -> Client TLS ServerHello ...
02:10:04.240 Client -> Server TLS application data
02:10:04.480 Server -> Client TLS application data
02:10:07.120 Client -> Server FIN,ACK (or RST depending on scenario)
```

Hypothetical trace; TLS 1.3, resumption, coalescing, offloads, and LBs alter exact packet patterns. A Java `HttpTimeoutException` at 02:10:07.132 can occur after receiving earlier TLS bytes; app/proxy logs reveal whether headers/body stalled or the client canceled.

### 15.2. Reading TCP Flags Responsibly

| Packet | Observation | Insufficient Alone to Conclude |
|---|---|---|
| SYN with no SYN-ACK at sender | Connect incomplete at capture point | Which hop dropped; wrong filter/capture drops |
| SYN -> SYN-ACK -> ACK | TCP handshake succeeded on that leg | TLS/HTTP/app success |
| RST from endpoint/middlebox | Socket aborted/reset | Root cause without process/flow/policy context |
| FIN | One-way half-close | App success; may just be benign idle shutdown |
| Retransmission | Sender retransmitted range | Congestion vs. MTU vs. loss vs. reordering vs. capture artifact |
| Duplicate ACK / SACK | Receiver reports received/missing gaps | Specific HTTP/2 request affected under multiplexing |
| TLS alert / `close_notify` | TLS signal when unencrypted/visible | Exact cause if handshake encrypted or server reason unseen |

### 15.3. Pick the Exact Capture Point

`eth0` inside a Pod veth differs from host `eth0`, and Kubernetes sidecars/kube-proxy/eBPF overlays rewrite tuples/encapsulation. Verify network namespace, Pod IP, bridge/veth, LB/NAT, and direction before picking an interface.

### 15.4. TCP ACK Is Not HTTP Acknowledgment

ACK confirms **kernel TCP receipt**, never HTTP parsing, DB commit, or HTTP 200 delivery. Conversely, backend `http.status=200` logs can precede full client transmission. Always pair transport and application evidence.

### 15.5. PCAP Quality and Offload Artifacts

- Dropped capture packets mimic network loss.
- TSO/GSO/GRO/LRO create oversized segments in host captures that never match wire MTU.
- `-i any` duplicates packets across interfaces.
- Mid-stream captures omit SYN/MSS/window scaling.
- Clock skew across PCAPs creates phantom packet losses.
- VLAN/VXLAN/VPN/QUIC/HTTP3 bypass plain `tcp port 8443` filters.

Never declare packet loss strictly from Wireshark "TCP Retransmission" markers without ruling out capture artifacts.

## 16. TCP/Packet Tools: Read-Only Inventory and Bounded Capture

### 16.1. TCP Socket Inventory on Authorized Hosts/Containers

```bash
# Inspect sockets only inside authorized host/namespace.
ss -tn
ss -tnp
ss -s

# If permitted to inspect verified Java process:
ps -ef | grep '[j]ava'
```

`ss -tnp` may need privileges to print PIDs/names; transient sockets vanish once failures end, so record timestamps and netns. Never paste raw `ps` output if JVM CLI arguments expose secrets.

### 16.2. Flow-Scoped Packet Capture

```bash
# Strictly on verified, authorized interface/netns.
# 198.51.100.20 / 203.0.113.8 are documentation addresses.
tcpdump -ni eth0 -p -s 128 -c 100 \
  '(host 203.0.113.8 and tcp port 8443) or icmp or icmp6'

# Save to ACL-protected path when authorized; never share freely.
tcpdump -ni eth0 -p -s 160 -c 200 \
  -w /secure/incident/java-outbound.pcap \
  '(host 203.0.113.8 and tcp port 8443) or icmp or icmp6'
```

`/secure/incident` illustrates ACL-, quota-, and retention-enforced storage. `-p` avoids promiscuous mode without replacing capture privileges, and `-s 128` still retains sensitive headers/SNI. Behind forward proxies, filter the **actual proxy peer** rather than the distant origin IP.

### 16.3. Reading PCAPs for Connection Timelines

```bash
# Read authorized PCAPs without decrypting payloads.
tshark -r /secure/incident/java-outbound.pcap \
  -Y 'tcp.flags.syn==1 or tcp.flags.reset==1 or tcp.analysis.retransmission' \
  -T fields -e frame.time_epoch -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport -e tcp.flags -e tcp.stream

# Summarize TCP conversations:
tshark -r /secure/incident/java-outbound.pcap -q -z conv,tcp
```

`-Y` applies **Wireshark display filters**, distinct from `tcpdump` BPF filters (and IPv6 uses `ipv6.src/dst`). Because `tcp.stream` is file-local, correlate back to Java logs via timestamps, peers, and runtime events.

### 16.4. Filtering TLS in PCAPs

```text
Wireshark display filters (version dependent):
  tls.handshake.type == 1
  tls.handshake.extensions_server_name
  tcp.flags.reset == 1
  tcp.analysis.retransmission
```

Cleartext SNI appears in ClientHello unless ECH/obfuscation applies, whereas TLS 1.3 encrypts post-ServerHello handshake and app data. Absence of visible HTTP status or `Authorization` inside ciphertext **proves nothing**. Never enable TLS key logging or export private keys for routine exercises.

### 16.5. When Captures Are Unavailable

Use `ss`, platform-approved eBPF telemetry, gateway access logs, VPC flow logs, JVM traces, and server logs. Document limits clearly ("PCAP unavailable on managed LB") rather than claiming "no packet crossed the wire."

## 17. TLS, SNI, Certificates, and Multiple Encryption Legs

### 17.1. Frontend and Upstream TLS Are Independent

```text
Mobile client --TLS #1--> API gateway
              gateway --TLS #2--> orders-api JVM
              orders-api --TLS #3--> inventory backend
```

Each leg uses separate SNI, certs, trust anchors, mTLS identities, and lifetimes. An `SSLHandshakeException` in `orders-api`'s outbound client never proves the public frontend certificate broke.

### 17.2. SNI Differs from HTTP `Host`

TLS ClientHello SNI chooses server virtual-host certificates *before* HTTP begins; HTTP/1.1 `Host` or HTTP/2 `:authority` travel inside the encrypted tunnel afterward. When pinning an IP:

```bash
# Pin VIP while preserving URL hostname for SNI/Host/verify.
curl -v --max-time 10 \
  --resolve inventory.example.test:8443:203.0.113.8 \
  https://inventory.example.test:8443/health

openssl s_client \
  -connect 203.0.113.8:8443 \
  -servername inventory.example.test \
  -verify_hostname inventory.example.test \
  -verify_return_error </dev/null
```

Names/IPs are illustrative. `curl -H 'Host: inventory.example.test' https://203.0.113.8` **is not equivalent**, because URL host governs TLS SNI/hostname verification. `--resolve` bypasses DNS for that probe; never use `-k/--insecure` to claim TLS passes.

### 17.3. TrustStore and Java Runtime vs. Host OpenSSL

JVMs enforce custom `javax.net.ssl.trustStore` files and TLS policies. Host `curl`/`openssl` passing never proves the JVM trusts the same CA, cipher/TLS versions, SNI, or clock. Inspect active Java runtime trust metadata and exception causes **without printing passwords/private keys**.

### 17.4. TLS Handshake Logs Are Sensitive and Heavy

`-Djavax.net.debug=ssl,handshake` logs cert chains, SNI, and internals at high volume. **Never turn on fleet-wide in production** or restart JVMs unapproved; use existing TLS alert counters, sanitized causes, proxy TLS metrics, and tightly scoped diagnostics.

### 17.5. mTLS and Service Meshes Shift Where Logs Appear

Under Istio/Envoy sidecar mTLS, Java talks plaintext HTTP to the local sidecar while Envoy handles TLS—so TLS errors appear in Envoy rather than JVM logs. Conversely, app HTTPS inside mesh mTLS creates double TLS. Verify **who owns the TLS handshake** first.

## 18. HTTP Status, gRPC, and Identifying Response Origin

### 18.1. Same HTTP 504, Three Possible Sources

1. **Ingress gateway** returns 504 timing out waiting on `orders-api` (app may never receive the request).
2. **`orders-api` Java** returns 504 after outbound `inventory` deadline expires; ingress forwards it.
3. **`inventory` proxy/backend** returns 504, which `orders-api` propagates or remaps.

Log `downstream_status`, `upstream_status`, `selected_upstream`, `request_id`, `trace_id`, and hop timestamps; never assume identical status codes share one emitter.

### 18.2. Separating Java Logs from Network Reality

| Java or Proxy Event | Valid Inference | Needs Further Verification |
|---|---|---|
| `server.request.begin` | Servlet/filter entered inside JVM | Client->edge TLS and final response delivery |
| `http.client.connect.start` | Client initiated connect stage | Effective DNS IP, TCP SYN, proxy |
| `http.client.response.headers` | Response headers reached client | Full body completion, cancellation, server outcome |
| `http.client.complete status=503` | Client received HTTP 503 | Gateway vs. backend emitter, retries, target |
| `http.client.timeout` | Client timer/deadline expired | Whether server kept running; exact slow phase |
| `server.complete status=200` | Server decided to send 200 | Whether client received all response bytes |
| `grpc-status=14` | gRPC returned `UNAVAILABLE` | HTTP/2 transport, app errors, retries/deadline |
| `tcp.reset` | Socket reset at capture point | RST sender, seq/ACK, idle age |
| PCAP TLS Application Data | Encrypted bytes crossed capture point | HTTP/gRPC meaning without matching app logs |

### 18.3. Backend `200` Can Finish After Caller Deadline

```text
T0  orders-api -> inventory request (HTTP client timeout=3 s)
T1  inventory receives request, processes for 4 s
T3  orders-api deadline expires, returns 504 to client
T4  inventory finishes, logs 200
T4+ response attempt arrives at already-canceled client socket
```

No contradiction exists between "client 504" and "backend 200"—they measure **different boundaries**. Check idempotency/cancellation propagation instead of blindly repeating mutations to "check if 200 happens."

### 18.4. Proxy Rejections Never Reach Java Handlers

WAF/auth gateways returning 401/403/429, or pre-servlet TLS/TCP failures, produce zero inbound Java `request_id` logs. Inspect edge LB/proxy logs, TLS alert logs, and captures before the app instead of claiming "app logs went missing."

## 19. From PCAP to Candidate Requests: Evidence-Based Process

### 19.1. Narrowing Candidate Flows

1. Confirm capture host/netns/interface, UTC time, skew bounds, and packet drops.
2. Filter IP family, destination IP:port, NAT/proxy translations, and direction.
3. List TCP streams (`tcp.stream`) inside the target window.
4. Match SYN/handshake, FIN/RST, TLS record lengths, and DATA/ACK bursts against Java `connect`/`send`/timeout logs.
5. Intersect proxy connection IDs, NAT mappings, local source ports, and backend targets where available.
6. Under HTTP/2/gRPC or keep-alive, pull **per-stream/request logs from app/proxy** instead of forcing 1:1 stream-to-request mapping.
7. State exact confidence honestly; when socket IDs are absent, list "candidate flows 12, 13, 14" and request narrower telemetry.

### 19.2. Why `trace_id` Never Appears in Ciphertext

HTTP headers (`traceparent`, `X-Request-ID`) stay encrypted inside HTTPS/TLS. Never expect to `grep` `req-f83` out of TLS PCAPs. Only plaintext post-termination hops expose headers—requiring strict access controls due to credentials/PII.

### 19.3. NAT Mappings Require Timestamps

```text
10.12.1.25:51142 -> 10.25.2.80:8443 TCP
NAT at 02:10:04.180Z:
  10.40.1.5:60022 -> 10.35.1.42:8443 TCP
expires at 02:11:14Z (illustrative)
```

Expired NAT ports get reused; inspecting `conntrack` at 03:00 **never** proves the mapping at 02:10. Rely on timestamped flow/NAT logs and never flush conntrack or bounce gateways mid-incident.

### 19.4. Differing Peer IPs vs. DNS Failover

Logs show logical `inventory.internal` yet captures hit `10.35.1.42` while live DNS returns `10.35.1.43`. That does not automatically prove stale DNS caching: pooled connections opened **before DNS cutover** stay valid, or proxies resolve independently. Verify socket creation age and proxy routing.

## 20. Minimizing Diagnostic Data and Observability Risk

### 20.1. What Never to Collect Just to Correlate Logs

Never enable full HTTP body dumps, log raw `Authorization`/`Cookie`/JWTs, turn on `SSLKEYLOGFILE`, export private keys, or dump full JVM system properties/envs. Never upload raw PCAPs, heap dumps, or PII traces to unauthorized tickets, vendors, or tools.

### 20.2. Least-Invasive Evidence Order

1. Existing structured logs by `request_id`/`trace_id` and UTC window.
2. Existing proxy/gateway logs (route, target, upstream status, response flags).
3. Existing metrics (errors, RTT, connect/TLS latency, retries/pool saturation).
4. Node socket/flow metadata when permitted.
5. Short, flow-scoped packet captures with strict snaplen and retention.
6. Verbose TLS debug/JFR/full tracing strictly with owner approval and short windows.

### 20.3. Avoid High-Cardinality Metrics

Never put `request_id` or `trace_id` into Prometheus labels. Keep high-cardinality IDs in logs/traces while keeping metrics bounded by service, route template, peer service, status class, error category, and zone/region.

### 20.4. Sampling and Log Drops

Trace sampling drops spans, log pipelines drop bursts under backpressure, and proxy access logs can be off. Confirm enabled logging, sampling rules, ingestion lag, and timestamps before asserting "request never hit X." Absence in sampled telemetry is **conditional negative evidence**, not absolute absence.

### 20.5. Clock Metadata and Retention

Retain source timezones, clock skew bounds, and collection intervals with artifacts stored under strict ACLs, redaction, and retention expiry. Even `tcpdump -s 128` carries sensitive metadata requiring access governance.

## 21. Sixteen-Step Runbook: From Java Request Log to Network Flow

### Step 1 — Lock Down Single-Request Symptoms

Capture client network, host, method/route template, UTC window, `request_id`/`trace_id`, status/exception, p95/p99, and retries. "Java timeout" alone is unactionable.

### Step 2 — Verify Identity and Trust Boundaries

Did a trusted gateway or app generate the ID? Did a proxy overwrite `X-Request-ID`? Is tracing W3C, B3, or custom? Check gateway mappings rather than trusting raw user-supplied IDs.

### Step 3 — Pinpoint Service, Instance, and Java Runtime

Record namespace/Pod/VM/node/zone, app version, container restarts, JDK version, and exact HTTP client library/pool (a single JVM often owns multiple clients).

### Step 4 — Normalize Timelines

Convert every log/PCAP timestamp to UTC, separating event time vs. ingestion time, skew bounds/NTP status, and precision. Use monotonic durations locally rather than cross-host wall-clock subtraction.

### Step 5 — Build Causal Chains from Traces/Logs

Align inbound server spans/logs, outbound client attempts, and backend logs, mapping proxies and async fan-outs with explicit source provenance per edge.

### Step 6 — Classify Failures by Stage, Not Exception Name

Split DNS -> pool acquire/connect -> TCP handshake -> TLS handshake -> write -> headers/body -> app result. Mark unmeasured stages `UNKNOWN` rather than assuming packet loss.

### Step 7 — Confirm Effective Destination

Logical hostnames diverge from wire peers due to DNS caches, proxies, LBs, meshes, and IPv6. Record actual resolved peer/proxy targets, methods, paths, and statuses.

### Step 8 — Separate Logical Calls from Physical Attempts

Check retries across Java clients, SDKs, proxies, and meshes, building `request_id/trace_id -> attempt -> chosen endpoint/connection -> outcome`. Audit write idempotency before enabling retries.

### Step 9 — Identify Candidate Connections

Narrow via host/Pod IP, peer IP, source port, time window, TCP 5-tuples, and proxy/client connection IDs—respecting many-to-many HTTP keep-alive/HTTP/2 multiplexing.

### Step 10 — Inspect LB / Proxy Logs

Extract listeners, routes, selected upstreams, downstream/upstream codes, reset flags, connect timings, TLS alerts, and retries tied to request IDs/timestamps.

### Step 11 — Inspect Backend Evidence

Check whether the backend saw the `request_id`/`trace_id`, execution time, status, and cancellations. Verify logging/sampling status before asserting packets vanished.

### Step 12 — Inspect Two-Sided TCP/TLS If Needed

Capture at exact netns/interfaces for both sides, checking SYN/SYN-ACK, retransmissions/FIN/RST, TLS SNI/alerts, response byte timing, and capture drop counters (TLS decryption keys unnecessary for transport drops).

### Step 13 — Rule Out Instrumentation Artifacts

Audit async MDC drops, trace sampling, proxy ID rewrites, ingestion lag, clock skew, `-i any` duplicates, NAT port reuse, and HTTP/2 multiplexing. Missing spans never prove missing network hops.

### Step 14 — Form Falsifiable Hypotheses

Example: "Proxy idle timeout closed the socket, then Java's pool reused it and hit reset." Predict failures strictly post-idle, passing fresh sockets, matching proxy FIN/RST timing, and reuse markers; failing fresh connects/SYNs falsifies it immediately.

### Step 15 — State Confidence Explicitly

**Observed:** "Attempt 2 timed out at 1,508 ms; proxy logged upstream reset; PCAP shows RST from hop X." **Inferred:** "Likely idle pool reuse." **Confirmed:** once matching idle timeout configs, connection IDs/timestamps, and fresh-socket controls align.

### Step 16 — Fix via Right Owner and Verify End-to-End

Adjust DNS/caches, pool timeouts, TLS trust, retry budgets, proxy timeouts, readiness, or network rules strictly with owner approval, blast-radius review, rollback, and positive/negative post-change verification.

## 22. Twelve Timestamp- and ID-Based Diagnostic Scenarios

### Scenario A — Async `CompletableFuture` Drops Request IDs

**Symptom:** Spring controller logs show `request_id=req-81`; outbound async HTTP timeout logs lack any ID, creating orphan log alerts.

**Observation:** Controller sets SLF4J MDC; outbound call runs on a shared executor, with some child spans missing parent links.

**Hypothesis:** Missing context propagation across the async boundary broke correlation—not unrelated orphan calls.

**Test:** Send a synthetic test call logging minimal thread/task IDs pre/post async handoff and check OTel executor propagation without static `ThreadLocal`.

**Falsifier:** If spans/tasks carry matching `trace_id`/`request_id` yet logs omit them due to encoder mapping, the fault is in the **logging pipeline**, not async propagation.

**Action:** App/observability owner fixes context propagation, adds MDC restoration, and validates concurrent A/B calls do not mix IDs.

### Scenario B — Untrusted Client Request IDs Pollute Logs

**Symptom:** Support sees `request_id=req-good` shared across 30 users alongside fake newline-split log lines; the gateway forwards raw Internet `X-Request-ID`.

**Hypothesis:** Clients spoofed/injected IDs, corrupting correlation and creating log-injection risk.

**Test:** Audit trusted ingress ID generation/sanitization, schemas, and header handling with invalid-length synthetic tests in a lab.

**Falsifier:** If the gateway strictly overwrites with collision-resistant UUIDs, duplicates may stem from log collector duplication or test harnesses.

**Action:** Edge/security/app owners issue trusted IDs, enforce charsets/length caps, escape logs, and correlate via distributed traces rather than user IDs.

### Scenario C — Node A Clock Skewed +400 ms

**Symptom:** Backend logs receipt at `02:10:04.100Z` while frontend logs send at `02:10:04.350Z`, looking like negative network latency.

**Observation:** Backend host clock lags ~400 ms while frontend syncs cleanly; local `nanoTime` durations remain accurate.

**Hypothesis:** Inverted wall timestamps stem from clock skew rather than causality reversal.

**Test:** Check host NTP offsets, UTC formatting/ingestion lag, monotonic durations, and trace parent-child order; never assert causality across 250 ms gaps inside large skew windows.

**Falsifier:** If all clocks sync within single-digit ms and IDs match cleanly, inspect queues, fan-out, cached replies, or misaligned timestamp fields.

**Action:** Platform/observability owners repair clock sync rather than altering code timeouts around offsets.

### Scenario D — Java DNS Cache Sticks to Pre-Failover IP

**Symptom:** Current DNS returns `10.25.2.81`, yet Java keeps dialing `10.25.2.80` post-cutover and timing out.

**Observation:** Client pool retains open keep-alive sockets from before cutover, JVM resolver cached the old A record, or a proxy resolves separately.

**Hypothesis:** Stale endpoint selection or socket reuse—insufficient alone to blame misconfigured JVM DNS TTL.

**Test:** Correlate socket creation time, last DNS lookup, peer socket IPs, proxy configs, and fresh-connection tests in authorized labs.

**Falsifier:** If Java dialed the new IP and failed during TLS handshakes, DNS caching does not explain the outage.

**Action:** App/platform/proxy owners align DNS/pool lifetimes and failover rather than blindly flushing caches cluster-wide.

### Scenario E — Java Times Out Yet Backend Logs 200

**Symptom:** `orders-api` throws `HttpTimeoutException` at 3s while `inventory` logs 200 for the same `trace_id` at T+4s.

**Observation:** Backend took 4s, caller budget was 3s, and processing continued past caller cancellation.

**Hypothesis:** Client deadline expired before backend completion—not dropped inbound traffic.

**Test:** Compare parent/child spans, request IDs, backend start/end, socket FIN/RST, proxy timers, clock bounds, cancellation propagation, and side effects.

**Falsifier:** If the backend `200` came from a later retry attempt under the same trace, separate attempt IDs rather than conflating attempts.

**Action:** Owners fix backend latency, cancellation, idempotency, or timer budgets rather than hiding slow backends behind huge timeouts.

### Scenario F — HTTP/2 Multiplexing Over One TCP Stream

**Symptom:** Server logs three concurrent gRPC calls A/B/C while PCAP shows one TLS stream with a Wireshark retransmission coinciding with RPC B timing out.

**Hypothesis:** Multiplexed calls share one HTTP/2 socket; retransmissions delay streams collectively yet cannot prove the dropped segment held B specifically.

**Test:** Pull gateway/client gRPC stream IDs, per-call spans, TCP seq/ACK/retransmission timelines, RTT, and flags while noting TCP HOL blocking.

**Falsifier:** If B actually rode a fresh socket or the backend returned a logical deadline error without transport delay, do not blame Connection A's retransmission.

**Action:** Network/Java/proxy owners inspect congestion, stream/pool limits, and upstream latency without shrinking MTUs or turning off HTTP/2.

### Scenario G — Proxy Idle Timeout Breaks Stale Pooled Sockets

**Symptom:** First request after 90s idle throws `SocketException: Connection reset`; retry on a fresh socket passes, and steady traffic passes.

**Observation:** Proxy idle close fires earlier than Java pool eviction, with matching FIN/RST tuples/timestamps.

**Hypothesis:** Stale socket reuse after middlebox close triggered first-write reset.

**Test:** Compare idle duration distributions, last-used ages, proxy FIN/RSTs, fresh vs. pooled calls, retries, and idle timeouts.

**Falsifier:** If fresh SYNs also time out or reset pre-TLS, suspect firewalls, routes, or backend listeners rather than stale pools.

**Action:** App/proxy owners align idle timers, eviction/keepalive, and safe retries without restarting LBs for one flow.

### Scenario H — Java TLS SNI Differs from Curl Control

**Symptom:** Host `curl` succeeds against `inventory.example.test`, while Java throws `SSLHandshakeException` hostname mismatch.

**Hypothesis:** Java's effective TLS target identity, proxy path, or truststore differs from `curl`'s—not a routing outage.

**Test:** Compare effective URI host, resolved IP, backend cert SAN/issuer/chain, and Java truststore metadata using `curl --resolve` and `openssl s_client -servername` properly.

**Falsifier:** If Java finishes TLS and fails on HTTP 503, TLS mismatch did not cause that failure.

**Action:** PKI/app owners align SNI, truststores, and chains without disabling hostname checks or installing `trustAllCerts`.

### Scenario I — NAT Port Translation Causes PCAP Mismatch

**Symptom:** Java logs local socket `10.12.1.25:51142` while backend PCAP shows `10.40.1.5:60022`, tempting networking to say traffic never arrived.

**Observation:** Egress NAT/proxy sits between hops with timestamped conntrack logs linking tuples and backend request IDs present.

**Hypothesis:** Both 5-tuples track separate legs of the same logical request without contradiction.

**Test:** Match NAT flow logs, proxy request/upstream IDs, synced clocks, and timestamps rather than matching IP suffixes manually.

**Falsifier:** If the NAT entry came from an unrelated flow or post-expiry port reuse, gather finer socket/proxy IDs before linking.

**Action:** Enrich correlation telemetry rather than modifying firewalls to "preserve source ports."

### Scenario J — Trace Sampling Omits Backend Spans

**Symptom:** `orders-api` logs `trace_id=...`, tracing UI misses backend spans, yet backend access logs show the same trace ID finishing 200.

**Hypothesis:** Tail/head sampling, exporter drops, or missing backend SDK hooks dropped the span—traffic still reached the backend.

**Test:** Check sampling flags, propagation logs, collector health, SDK versions, backend instrumentation, and timestamps.

**Falsifier:** If the backend logged a reused/untrusted carrier ID from another attempt, fix trust/correlation rules.

**Action:** Observability owners fix sampling/trace-log linkage without setting 100% production tracing blindly regardless of cost/PII.

### Scenario K — Gateway Retries Duplicate POST Execution

**Symptom:** Client sends one `POST` (`req-POST-1`); backend logs two executions and two DB transactions while client sees HTTP 200.

**Observation:** Gateway attempt 1 timed out after backend commit, retried attempt 2 onto another Pod without idempotency enforcement.

**Hypothesis:** Retry across an ambiguous timeout produced **at-least-once execution** and duplicate mutations.

**Test:** Correlate gateway retry logs, per-attempt backend transaction IDs, commit/cancel timing, and idempotency checks without replaying mutations live.

**Falsifier:** If duplicate log ingestion duplicated one log line while only one DB transaction committed, double execution did not occur.

**Action:** API/gateway/app owners restrict unsafe retries and enforce idempotency keys cleanly.

### Scenario L — Missing `request_id` Because TLS Failed Before Servlet

**Symptom:** Clients hit TLS handshake errors calling `orders-api`; Java app logs lack `request_id`, while ingress TCP counters climb.

**Hypothesis:** Failure happened **pre-Servlet** at ingress/connector/sidecar TLS termination before entering HTTP filters.

**Test:** Inspect TLS listener/edge logs, SNI/certs/mTLS, `openssl` controls, ClientHello/alerts, and source tuples rather than waiting for servlet logs that never ran.

**Falsifier:** If the servlet actually logged the request ID returning 403, TLS completed on that leg (verify separate upstream mTLS legs if applicable).

**Action:** TLS/edge/platform owners diagnose trust/certs/protocols instead of adding HTTP filter logging to catch ClientHello.

## 23. End-to-End Case Walkthrough: Java 504 While Inventory Logs 200

### 23.1. Hypothetical Dataset

Client sends `POST /v1/orders`; synchronous Java service calls `inventory` over HTTPS via an egress proxy. All sources normalized to UTC:

```text
Time UTC         Source          Event
02:10:04.100     edge-gw         request_id=gw-901, route=orders, upstream=orders-a
02:10:04.120     orders-a JVM    request_id=req-f83, trace_id=4bf..., inbound.begin
02:10:04.132     orders-a JVM    trace_id=4bf..., inventory logical call begin
02:10:04.148     orders-a JVM    attempt=1, peer=inventory.internal:8443
02:10:04.160     egress-proxy    request_id=req-f83, upstream=inventory-pod-7
02:10:04.180     inventory-7     trace_id=4bf..., server.begin
02:10:06.172     orders-a JVM    attempt=1, category=request_timeout, elapsed=2024ms
02:10:06.190     orders-a JVM    attempt=2, peer=inventory.internal:8443
02:10:06.204     egress-proxy    request_id=req-f83, upstream=inventory-pod-9
02:10:06.235     inventory-9     trace_id=4bf..., server.begin
02:10:07.132     orders-a JVM    outbound logical deadline reached; status=504
02:10:07.140     edge-gw         request_id=gw-901, upstream_status=504, client_status=504
02:10:08.210     inventory-7     trace_id=4bf..., server.complete status=200
02:10:08.580     inventory-9     trace_id=4bf..., server.complete status=200
```

Assume host clocks sync within +/-10 ms while log ingestion lags up to 20s; timestamps above are **event times**. Simulated data, not live production evidence.

### 23.2. ID Mapping Required

```text
Edge logical request:        gw-901
Gateway -> orders ID:        req-f83 (edge-logged mapping)
Distributed trace:           4bf...
orders outbound call:        inventory logical call #1
  Client attempt 1:          req-f83, upstream inventory-pod-7
  Client attempt 2:          req-f83, upstream inventory-pod-9
Potential physical sockets:  need client/proxy socket IDs and NAT mappings
```

Because `request_id` stays constant across retries, **`request_id` alone cannot separate the two inventory calls**—`attempt`, client span IDs, or proxy attempt IDs are required. Also check whether the proxy added internal retries.

### 23.3. Questions by Layer

1. **DNS:** Which IPs did `inventory.internal` resolve to on attempts 1/2, or did the forward proxy resolve remotely?
2. **TCP:** Fresh sockets or reused? Did PCAP capture SYNs or strictly TLS Application Data (expected under reuse)?
3. **TLS:** New handshake or resumed session? Ciphertext hides HTTP codes.
4. **Proxy:** What target Pod 7/9 flags and upstream timeout reasons did egress logs emit?
5. **Backend:** Both Pods logged 200 after 4.03s and 2.345s respectively—did callers stay around?
6. **Deadline:** Java budget ~3s, attempt 1 ~2s, attempt 2 truncated by remaining budget or separate timer?
7. **Side effects:** Is the inventory call pure `GET` or a mutation? Was retry safe?

### 23.4. Valid vs. Invalid Inferences

- **Observed:** `orders-a` returned 504 at ~3.012s post-arrival; gateway passed 504 to client.
- **Observed:** `inventory-pod-7` and `inventory-pod-9` logged 200 for the same trace across **separate attempts**.
- **Inferred:** `orders-a`'s timeout budget expired before either backend finished; backends continued post-timeout.
- **Unknown:** Whether 200s reached the egress proxy, whether streams/TCP canceled cleanly, whether mutations duplicated; check PCAP/egress logs.
- **Wrong:** "Backends logged 200 so the network is healthy."
- **Wrong:** "PCAP lacks plaintext HTTP 200 so backends never replied."
- **Wrong:** "Java 504 vs. backend 200 proves clock skew." Synced clocks still diverge across expired deadlines.

### 23.5. Short Hypothetical PCAP

```text
02:10:04.149 SYN 10.12.1.25:51142 -> 10.25.2.80:8443
02:10:04.168 SYN,ACK ...
02:10:04.175 ClientHello
02:10:04.210 TLS Application Data
02:10:07.131 RST from orders-a (example)
```

This proves TLS bytes and an RST at deadline on one transport socket, **yet cannot pin the RST to attempt 1 vs. 2 without socket/stream telemetry**. Under HTTP/2 multiplexing, a TCP RST affects every active stream whereas HTTP/2 `RST_STREAM` need not trigger a TCP RST.

### 23.6. Non-Destructive Next Steps

Audit timeout budgets (`edge -> orders -> inventory`), backend p95/p99, pool usage, retry rules, and idempotency. Add finer canary telemetry only with owner approval. **Never** inflate fleet timeouts, disable TLS verification, or raise global retry limits from a single trace.

## 24. Investigation and Handoff Template Across Network/Java/Platform Teams

### 24.1. Copyable Report Template

```text
INCIDENT ID       : JAVA-NETWORK-CORRELATION-DEMO-012
Service/module    : orders-api / NETWORK_TROUBLESHOOTING
Scope/time        : 2026-12-08 02:10:04-02:10:10Z
Clock assurance   : Host offsets within +/-10 ms (illustrative)
Request           : POST /v1/orders (route template)
Client request ID : gw-901 (trusted edge)
Java request ID   : req-f83 (mapping edge->Java verified)
Trace ID          : 4bf92f3577b34da6a3ce929d0e0e4736
Java instance     : orders-a, zone-a, JDK 17
Upstream host     : inventory.internal:8443
HTTP client       : JDK HttpClient; HTTP version/pool to verify
Attempts          : #1 timeout 2024ms; #2 started 02:10:06.190Z
Gateway selected  : inventory-pod-7 then inventory-pod-9
Socket identity   : not captured (candidate flows only)
NAT mapping       : unknown; netflow/conntrack follow-up needed
Frontend TLS      : client->edge successful
Upstream TLS      : app/proxy legs not yet proven separately
Java outcome      : HTTP 504, duration 3012ms
Inventory result  : Pod-7 200 at 02:10:08.210Z
Inventory result  : Pod-9 200 at 02:10:08.580Z
Capture location  : orders-a netns eth0, BPF scoped, drops unknown
Observed          : Java timeout before inventory completion
Inferred          : Deadline budget shorter than backend service time
Unknown           : Retry idempotency, cancellation, NAT/stream correlation
Next experiment   : Per-attempt spans/proxy logs and bounded socket telemetry
Other hypotheses  : Idle connection reset, backend queueing, TLS delays
Not performed     : No restart, no DNS flush, no firewall/TLS changes
Owner             : orders-api + inventory + gateway/net platform
Potential fix     : Review timeout/retry/idempotency/performance
Verification      : Same synthetic route, 200/latency/retries and negative tests
Data handling     : Minimal logs, no tokens, ACL and retention approved
```

### 24.2. Pre-FINISH Checklist for Real Incidents

```text
[ ] A request is specified (method/route, timestamp, client outcome)
[ ] Inbound request ID and distributed trace IDs are trusted/validated
[ ] Source system/instance/namespace/JDK and version identified
[ ] Wall times normalized to UTC; clock errors and ingestion lag noted
[ ] Java durations measured monotonic; timeout stage is explicit or unknown
[ ] Parent/child spans, async propagation, retry/attempt IDs verified
[ ] Effective DNS result, IPv4/IPv6, proxy and LB path identified
[ ] TCP peer local/remote port (if known), NAT mappings scoped by time
[ ] Per-connection vs per-request/HTTP2 stream distinction preserved
[ ] Gateway/access logs linked to backend request ID/trace/time
[ ] TCP/TLS/HTTP/gRPC outcomes distinguished, response source identified
[ ] Backend processed? latency/status/cancel/idempotency checked
[ ] Packet capture location/filter/drops/offload and timestamps recorded
[ ] Missing evidence and alternative explanations stated explicitly
[ ] Change owner/approval/rollback, test route and privacy scope documented
```

### 24.3. Writing Three-Level Conclusions

| Level | Valid Phrasing | Avoid Saying |
|---|---|---|
| **Observed** | "Proxy logs routed attempt 1 to Pod-7; JVM timed out at 2,024 ms; Pod-7 logged 200 at T+4s." | "The proxy dropped the packets." |
| **Inferred** | "Caller timeout budget sits below backend execution time; caller likely aborted first." | "The backend is completely healthy because it logged 200." |
| **Confirmed** | "Deadline configs, per-attempt traces, cancel logs, and controlled tests verify caller aborted before backend completion." | "Every timeout has this exact root cause." |

### 24.4. Disclosing Missing Telemetry Honestly

If managed LB access logs or egress PCAPs are inaccessible, say so. If sampling omitted traces, report "trace not recorded" rather than "backend never received it." If Java omits local ephemeral ports, list candidate flows honestly and request targeted telemetry from the owning team.

## 25. Common Pitfalls When Correlating Java Logs and Packet Captures

- **"Same `request_id` equals same TCP connection."** Keep-alive, HTTP/2, and retries make them many-to-many.
- **"Same `trace_id` means every span exists."** Sampling/exporter drops leave gaps.
- **"Matching `trace_id` proves user authentication."** Trace headers never replace auth tokens.
- **"Any client `X-Request-ID` is trustworthy."** Unvalidated headers enable spoofing, collisions, and log injection.
- **"Missing Java `request_id` means zero packets reached the host."** Pre-Servlet TCP/TLS drops never hit HTTP filters.
- **"MDC auto-propagates across `CompletableFuture`."** Requires explicit framework/OTel propagation.
- **"`MDC.remove` is unnecessary since each request gets its own thread."** Thread pools recycle threads and contaminate subsequent requests.
- **"Static `request_id` solves async logging."** Leaks contexts across concurrent users and breaks thread safety.
- **"Java `HttpClient` always logs local TCP ports."** High-level HTTP APIs rarely surface OS ports by default.
- **"`connectTimeout` applies to every call, including pooled sockets."** Covers fresh socket establishment only.
- **"`HttpTimeoutException` always equals packet loss."** Slow apps, pools, proxy timeouts, and tight budgets throw it too.
- **"`UnknownHostException` proves firewalls dropped TCP."** Lookup failed before sending TCP SYN.
- **"No DNS packets during a timeout means Java never resolved."** Caches and proxies resolve ahead or remotely.
- **"Hostname in Java logs equals wire IP."** DNS, NAT, proxies, and service discovery rewrite destinations.
- **"Empty IPv4 PCAP means zero traffic."** Check IPv6 or alternate Pod/proxy namespaces.
- **"Subtracting Java and gateway wall clocks gives RTT."** Clock skew and ingestion lag distort subtraction.
- **"`System.nanoTime()` is a Unix epoch timestamp."** Arbitrary origin—use strictly for local elapsed math.
- **"Log ingestion time equals event time."** Shipper buffering and retries lag ingestion.
- **"Two events in the same second belong to the same request."** Concurrency requires IDs, instances, and hop proofs.
- **"`tcp.stream` is a system-wide ID."** Index applies strictly inside one PCAP file.
- **"Wireshark TCP retransmission proves local packet drops."** Offloads, capture loss, congestion, and reordering complicate interpretation.
- **"TCP ACK means the app processed and committed."** ACK reflects kernel TCP receive buffering only.
- **"TLS PCAP lacks HTTP replies so backend never answered."** Payload is ciphertext.
- **"TLS 1.3 ClientHello always shows cleartext SNI."** ECH/obfuscation can mask SNI.
- **"Host `curl` TLS OK means Java trusts the same cert."** Truststores, providers, ciphers, and SNIs differ.
- **"Turning on `javax.net.debug` cluster-wide is lightweight."** Leaks metadata and floods I/O.
- **"Server log `200` proves client received `200`."** Replies still drop, reset, or hit caller cancellations afterward.
- **"Client 504 and backend 200 are contradictory."** Caller deadlines fire before slower backend completion.
- **"HTTP/2 200 guarantees gRPC success."** Always check `grpc-status` trailers.
- **"A gRPC stream reset equals a TCP RST."** HTTP/2 `RST_STREAM` differs from TCP RST.
- **"One TCP connection holds one HTTP/2 request."** HTTP/2 multiplexes concurrent streams.
- **"Gateway + Java retries still hit the backend once."** Retries multiply across tiers.
- **"Retrying a timed-out POST is harmless."** Without idempotency, retries duplicate writes.
- **"Current NAT conntrack tuple equals incident tuple."** Entries expire and recycle ephemeral ports.
- **"Zero access logs mean zero packets."** Pre-HTTP failures or disabled logging explain empty logs.
- **"`tcpdump -s 128` strips all PII."** Headers and metadata still expose sensitive details.
- **"Trace IDs are non-secret so logs can be public."** Observability data requires ACLs and retention limits.
- **"Putting `request_id` on Prometheus metrics aids debugging."** High cardinality breaks metric stores.
- **"Restarting JVMs/LBs to get fresh logs is harmless."** Mutates state and erases evidence.
- **"Restarting fixed it, so the connection pool was root cause."** Restarts reset dozens of unrelated variables.
- **"Without PCAPs, nothing can be diagnosed."** Metrics, traces, and proxy logs remain highly effective.
- **"One exception class names the root cause."** Combine phase, timestamps, attempts, protocols, and controls.

## 26. Self-Assessment Exercises with Solutions

### Exercise 1 — Aligning UTC

Java logs `2026-12-08T09:10:04.120+07:00`. Gateway logs `2026-12-08T02:10:04.125Z`. How far apart are they?

**Solution:** **5 ms** after converting Java time to `02:10:04.120Z`. Yet you cannot conclude one-way latency is 5 ms without accounting for clock skew or whether each event recorded a different stage.

### Exercise 2 — `nanoTime` Elapsed Math

An operation starts at `System.nanoTime()=5_000_000_000` and finishes at `6_500_000_000`. Duration?

**Solution:** 1,500,000,000 ns = **1.5 seconds = 1,500 ms**. Never treat these figures as Unix seconds.

### Exercise 3 — Clock Offsets

Two hosts have +/-50 ms and +/-30 ms clock bounds. Two event timestamps sit 10 ms apart. Can you prove Event A occurred before Event B?

**Solution:** **No.** Relative skew spans up to ~80 ms under additive bounds. Rely on tighter clock sync, trace causality links, or local monotonic timers.

### Exercise 4 — MDC in Thread Pools

Request A puts `MDC.request_id=A`, returns without removing it, and Request B runs on the same worker thread. What happens?

**Solution:** Request B logs carry `request_id=A`. Always wrap with `MDC.remove`/`putCloseable` in `finally`, and restore MDC cleanly across executor wrappers.

### Exercise 5 — `CompletableFuture` Drops Trace Context

Inbound HTTP has `trace_id`, yet `CompletableFuture` callback logs lack it. Did the network drop `traceparent`?

**Solution:** Not likely. Callbacks switch threads/contexts; check OTel/MDC propagation and exporter field mappings before blaming the network.

### Exercise 6 — W3C `traceparent` Sizes

In `traceparent`, how many bytes are `trace-id` and `parent-id`?

**Solution:** **`trace-id` is 16 bytes (32 hex chars); `parent-id` is 8 bytes (16 hex chars)**, neither all zeros per spec. Sampling flags never prove every downstream logged spans.

### Exercise 7 — Untrusted Public Request IDs

A client sends `X-Request-ID=req-abc` repeatedly across calls. Can you treat it as proof of a single request?

**Solution:** No if from an untrusted source. Let trusted ingress generate/validate/sanitize IDs, or create internal IDs with explicit mapping; headers never prove identity/security.

### Exercise 8 — TCP 5-Tuples and Keep-Alive

Five HTTP/1.1 requests reuse one TCP keep-alive socket. How many TCP tuples and how many logical requests exist?

**Solution:** Potentially **one 5-tuple at a hop** during that socket's life, yet **five logical requests**. 5-tuples do not isolate individual HTTP calls.

### Exercise 9 — HTTP/2 Multiplexing

One TCP/TLS socket carries three HTTP/2 streams with separate trace IDs when a TCP retransmission hits. Can an unencrypted-keyless TLS PCAP tell which stream stalled?

**Solution:** Not reliably. Inspect HTTP/2 per-stream telemetry, proxy logs, and timings; TLS ciphertext hides framing and stream IDs.

### Exercise 10 — TLS Ciphertext

`tshark` shows zero `HTTP 503` lines inside an HTTPS/8443 PCAP. Did the server never send 503?

**Solution:** No. TLS encrypts application payloads; cross-check Java client/proxy/backend logs and TCP/TLS timing instead of enabling keyloggers blindly.

### Exercise 11 — DNS Failure With Zero SYNs

Java throws `UnknownHostException`; `tcpdump` filtered to TCP/8443 sees zero SYNs. Is an LB blocking TCP?

**Solution:** No. DNS lookup likely failed pre-TCP. Inspect resolvers, hostnames, search domains, A/AAAA, caches, and proxy DNS rules.

### Exercise 12 — JDK `HttpConnectTimeoutException`

Java throws `HttpConnectTimeoutException` calling `inventory`. Can that pinpoint which hop dropped packets?

**Solution:** No. It only signals connect timeout in JDK `HttpClient`; pair actual peers, two-sided SYN/SYN-ACK captures, LB/flow logs, DNS/proxy/timers, and capture quality.

### Exercise 13 — `HttpTimeoutException` vs. Backend 200

Client times out at 3s while backend logs 200 at 4s for the same attempt. Sound verdict?

**Solution:** Backend finished after the caller's deadline expired; delivery to client is unproven. Verify monotonic timings, backend boundaries, proxy timeouts, cancellation, and side effects.

### Exercise 14 — Two TLS Legs

Public ingress certs look valid while Java outbound hits `SSLHandshakeException` toward the backend. Should you rotate the ingress TLS Secret first?

**Solution:** No. Outbound TLS is a separate leg; audit JVM URI host/SNI, backend certs/truststores/mTLS, and proxy TLS logs without turning on trust-all.

### Exercise 15 — NAT Port Rewrite

`orders-api` uses `10.12.1.25:51142` while backend sees `10.40.1.5:60022`. Are these necessarily two different requests?

**Solution:** No. Egress NAT/proxies rewrite source IPs and ports. Confirm using timestamped flow mappings and proxy/request metadata rather than guessing by time proximity.

### Exercise 16 — Connection Reuse vs. DNS Failover

New DNS returns IP B while Java still talks to IP A successfully. Does that prove Java DNS caching is broken?

**Solution:** No. Java may be reusing an already-open TCP connection to A created pre-cutover, or a proxy resolves separately. Check connection age and endpoints.

### Exercise 17 — Java Retries Multiplied by Gateway Retries

Java retries a logical call up to 2 attempts, and the gateway retries each up to 2 backend tries. Maximum backend attempts?

**Solution:** Assuming every Java attempt triggers both backend tries, **up to 4 backend attempts** (damped in practice by budgets, early success, and cancellations; check POST idempotency).

### Exercise 18 — gRPC Status

HTTP/2 returns status 200 with trailer `grpc-status=14`. Did the RPC succeed?

**Solution:** No; code 14 is **`UNAVAILABLE`**. Always inspect per-call `grpc-status` and proxy/backend logs rather than relying on HTTP 200 alone.

### Exercise 19 — File-Local `tcp.stream`

Wireshark assigns `tcp.stream=7` in File A and `tcp.stream=7` in File B. Same connection?

**Solution:** Not guaranteed. `tcp.stream` is file-local; match 5-tuples, SYN/sequence lifecycles, NAT mappings, and synced timestamps.

### Exercise 20 — TCP ACK vs. DB Commit

PCAP proves the server ACKed request bytes, yet backend logs show zero DB commits. Did the DB transaction commit?

**Solution:** No. TCP ACK reflects TCP stack receipt only; parsing, auth, handler dispatch, or transactions may have failed or never run.

### Exercise 21 — Tracing UI Missing Backend Spans

`orders-api` logs `trace_id`, backends log the same `trace_id`, yet tracing UI omits backend spans. Did the HTTP call never reach the backend?

**Solution:** No. Sampling, collector drops, disabled SDK hooks, or exporter issues explain missing UI spans; inspect backend access logs, sampling flags, and proxy statuses.

### Exercise 22 — Pinpointing 503 Origin

Gateway logs `client_status=503, upstream_status=503, selected_backend=inventory-7`, and `inventory-7` logs 503 for the same request ID. Did the gateway fail to find a backend?

**Solution:** No. Telemetry confirms `inventory-7` was picked and emitted 503; investigate the backend and its dependencies rather than blaming gateway service discovery.

### Exercise 23 — Sensitive Data Controls

An engineer proposes logging full `Authorization`, raw query strings, and TLS session keys to tie Java `request_id` to PCAPs. Approve?

**Solution:** No. That exposes credentials, PII, and unnecessary traffic plaintext; use trusted trace/request IDs, structured metadata, socket/proxy mappings, and bounded ACL-protected captures.

### Exercise 24 — Controlled Comparison Tests

An HTTP call fails strictly after 90s idle while immediate retries succeed. Check before raising retry counts?

**Solution:** Compare Java/proxy idle timeouts, FIN/RST traces, reused vs. fresh sockets, NAT timeouts, idempotency guarantees, and correlations; adjust idle eviction/keepalive/retries solely with owner approval.

## 27. Summary: Link via IDs, Prove via Timelines and Network Paths

Diagnostic workflow summary:

```mermaid
flowchart TD
  A["Failing request<br/>host/path/time/status"] --> B["Trusted request_id<br/>trace_id/span_id"]
  B --> C["UTC timeline + clock uncertainty<br/>monotonic durations"]
  C --> D{"Enough causal logs/traces?"}
  D -->|Yes| E["Align inbound, outbound attempts<br/>proxy/upstream/backend"]
  D -->|No| F["Audit sampling, async MDC<br/>trust mapping and log coverage"]
  F --> E
  E --> G["Effective DNS IP / proxy / NAT<br/>candidate TCP socket tuples"]
  G --> H["PCAP / flow logs at right hop<br/>SYN ACK FIN RST TLS metadata"]
  H --> I{"Which hop failed?"}
  I -->|Transport| J["DNS/TCP/TLS/route/MTU/conntrack"]
  I -->|Application| K["HTTP/gRPC/status/deadline/retry/side effects"]
  J --> L["Observed / Inferred / Confirmed"]
  K --> L
  L --> M["Owner + approved fix<br/>rollback + end-to-end verification"]
```

**Essential Takeaways:**

1. **Request IDs and trace IDs connect business logs**, never replacing TCP socket identities. Always separate logical calls, attempts, streams, and 5-tuples.
2. **Timelines demand normalized UTC and clock uncertainty bounds.** Use `Instant`/wall-clock for alignment, `nanoTime` for local elapsed math, and never mistake ingestion time for event time.
3. **Logging must preserve context accurately.** Clean and propagate SLF4J MDC across async handoffs; pair with OpenTelemetry while accounting for sampling and proxy header rules.
4. **DNS, TCP, TLS, HTTP, and gRPC remain distinct layers.** Single exceptions/statuses narrow candidates rather than proving causes without peers, connection events, and server outcomes.
5. **TLS, pooling, HTTP/2, NAT, and retries break 1:1 assumptions.** Never equate a `tcp.stream` index or TCP ACK with completed request execution.
6. **Minimum data, maximum security.** Extract needed metadata without capturing bodies, tokens, private keys, or leaking raw PCAPs/configs; state gaps openly when telemetry is incomplete.

**Conclusion:** To **correlate Java application logs with network flows using timestamps and request identifiers**, start from **trusted request/trace IDs**, construct a **UTC timeline with uncertainty bounds**, align **outbound attempts and proxy/backend logs**, and then map onto **exact-hop sockets/flows** via timestamped TCP/TLS, DNS, and NAT telemetry. Conclude root cause only when converging evidence and falsification tests agree—**never change network or application configs by guesswork**.
