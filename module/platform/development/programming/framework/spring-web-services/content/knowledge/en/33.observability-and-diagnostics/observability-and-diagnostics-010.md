# Connection Pool Exhaustion, Timeouts, and Unreleased Pending Requests

## Learning Objectives

In the **SPRING_WEB_SERVICES** module, a SOAP client can stop serving requests even while the endpoint remains healthy. The HTTP connection pool can run out of connections; requests wait to acquire leases; unclosed response bodies/streams prevent connections from returning to the pool. With JMS, consumers/sessions/temporary reply destinations and request-reply waiters can also be held too long. This lesson shows how to identify pool exhaustion, distinguish timeout types, manage resource lifecycles, and diagnose hung requests.

After this lesson, you will be able to distinguish connection-pool exhaustion, connection leaks, slow upstreams, and thread starvation; understand acquire/connect/read/end-to-end timeouts; handle response bodies, attachments, and JMS resources; configure pools/concurrency/backpressure; use metrics/thread dumps/heap diagnostics; and design cancellation, retries, idempotency, and cleanup tests.

## 1. Symptoms and Hypotheses

| Symptom | Possible Cause | Indicator |
| --- | --- | --- |
| SOAP calls grow progressively slower | Unreleased connections or slow upstream | Leased/available/pending, latency trend |
| Waiting before sending requests | Pool out of connections | Acquire wait/timeout |
| Connect timeout | DNS/TCP/TLS/network | Connect/TLS timing |
| Read timeout | Slow server processing or stalled response | Server duration/socket read |
| Thread pool saturated | Threads blocked on pool/socket/JMS | Thread dump, active/queue |
| Reply arrived yet request stays pending | Unclosed stream, correlation mismatch | Release state, `JMSCorrelationID` |
| Memory growth | Retained response/attachment buffers | Heap, temp files |
| Mass timeouts under load spikes | Pool/capacity mismatch or retry storm | Arrival rate, retries, pending |

Connection exhaustion is a symptom. Increasing pool size can mask a leak or slow upstream while amplifying load on the partner.

## 2. Distinguishing Timeout Types

| Timeout | Measures | Expiration Means |
| --- | --- | --- |
| Pool acquire / connection-request | Waiting for a lease from the pool | No connection available |
| DNS | Resolving hostname | Could not resolve address in time |
| Connect | Establishing TCP (and related setup per client) | Could not connect to peer |
| TLS handshake | Completing negotiation | Could not establish secure channel |
| Response/read | Waiting for response or next bytes | Upstream did not respond fast enough |
| JMS receive/reply | Waiting for matching response message | No matching reply received |
| End-to-end deadline | Entire operation | Operation exhausted its time budget |

Acquire timeout differs from connect timeout: a request may wait in the pool queue long before connecting begins. Read timeout is also not a total deadline; a peer can trickle bytes within each timeout interval and prolong the operation. Propagate the remaining deadline across hops rather than resetting the full timeout at every service.

## 3. HTTP Connection Lifecycle of a SOAP Client

```mermaid
sequenceDiagram
 participant A as Application
 participant T as WebServiceTemplate
 participant P as HTTP pool
 participant S as SOAP server
 A->>T: marshalSendAndReceive
 T->>P: acquire
 alt Pool exhausted
  P-->>T: wait / acquire timeout
  T-->>A: transport exception
 else Lease acquired
  P-->>T: connection
  T->>S: connect / TLS / send
  S-->>T: status + headers + body
  T->>T: parse SOAP / Fault / unmarshal
  T->>P: consume + close + release
  T-->>A: result or exception
 end
```

Connections must be released on both success and exception paths. With a pooled sender, response bodies typically need to be consumed or closed for safe connection reuse. Never hold onto a response stream beyond the invocation without a dedicated lifecycle. Keep-alive connections can still be closed by the peer, go stale, or hit idle lifetime; that is not automatically a leak.

## 4. Distinguishing Exhaustion, Leak, Slow Upstream, and Starvation

- **Pool exhaustion:** leased connections reach the limit; new requests must wait.
- **Connection leak:** response/connection is not released after invocation; leased count fails to return to baseline.
- **Slow upstream:** connections are held longer because the server/proxy responds slowly despite proper cleanup.
- **Thread starvation:** worker threads block waiting for connections/sockets/JMS; new requests cannot be processed in time.

These conditions can occur simultaneously. Only by comparing leased/available/pending, acquire wait, request latency, thread counts, and server duration can you tell them apart.

## 5. Configuring HTTP Pools and Timeouts

Spring-WS supports several HTTP sender implementations; properties depend on sender and version. Conceptual example using Apache HttpComponents 5:

```java
RequestConfig requestConfig = RequestConfig.custom()
    .setConnectionRequestTimeout(Timeout.ofSeconds(2))
    .setConnectTimeout(Timeout.ofSeconds(3))
    .setResponseTimeout(Timeout.ofSeconds(8))
    .build();

PoolingHttpClientConnectionManager pool =
    PoolingHttpClientConnectionManagerBuilder.create()
        .setMaxConnTotal(100)
        .setMaxConnPerRoute(30)
        .build();

CloseableHttpClient httpClient = HttpClients.custom()
    .setConnectionManager(pool)
    .setDefaultRequestConfig(requestConfig)
    .evictExpiredConnections()
    .build();
```

This uses the HttpComponents 5 API, not a universal configuration for all Spring-WS senders. HttpComponents 4 and JDK senders have different classes and timeout APIs. Verify your BOM and production sender. Create HTTP clients/pools scoped to the application lifecycle; never create a client/pool per SOAP call. Shut down the pool when the application context stops.

## 6. Pool Sizing and Little's Law

An initial estimate using Little's Law:

\[
L = \lambda W
\]

Where \(L\) is the average number of in-flight requests, \(\lambda\) is the arrival rate (requests/second), and \(W\) is the average service time (seconds). For example, 40 calls/second with an average service time of 0.25 seconds produces roughly 10 in-flight calls on average. Real pools must account for bursts, p95/p99 latency, route limits, and headroom, without exceeding partner capacity.

Account for cluster-wide concurrency. 8 replicas × 50 connections/replica can open up to 400 outbound connections. Cross-check quotas, server capacity, and route counts; larger pools do not automatically yield higher throughput.

## 7. Backpressure and Bounded Concurrency

When arrival rate exceeds service capacity, unbounded queues inflate latency and memory. Use:
- Semaphores/bulkheads per partner or downstream.
- Bounded executor queues.
- Rate limiters and admission control.
- Circuit breakers when upstreams fail repeatedly.
- Finite deadlines and fail-fast behavior upon hitting saturation.

Never block servlet threads indefinitely waiting on a pool. Emit metrics when acquire wait/pending crosses thresholds, return clear overload errors, and avoid immediate retries when the local pool is already exhausted.

## 8. Response Body, Stream, and Attachment Lifecycle

Common leak sources:
- Response body stream never consumed/closed.
- Custom callbacks retaining `WebServiceMessage`/`Source` after invocation.
- MTOM attachments/temp files not cleaned up.
- Exceptions thrown before cleanup.
- Custom senders failing to release connections in `finally`.
- Logging interceptors reading non-rewindable streams or buffering unboundedly.

Close streams directly owned by the application; let the sender/framework manage connections when the framework owns them. Never consume/close a stream inside an interceptor if the framework still needs to parse it. Never store an `InputStream` in a singleton/service field.

```java
try (InputStream input = resource.getInputStream()) {
    return parseOrCopyWithinLimit(input);
}
```

With MTOM, check per-part/total byte limits, streaming/buffering thresholds, temp storage, and cleanup on exceptions/cancellation.

## 9. Cancellation and Deadlines

When a caller cancels or a deadline expires:
- Do not initiate new downstream calls.
- Cancel tasks/futures if the transport supports it.
- Close streams/connections according to ownership.
- Never leave threads blocked indefinitely on sockets.
- Propagate the remaining deadline downstream.
- Record cancelled/timeout outcomes separately.

Client cancellation does not prove the server stopped processing. For write operations, the server may have committed before cancellation took effect; perform status lookup/idempotency checks before retrying.

## 10. JMS Request-Reply and Pending Resources

JMS does not use an HTTP connection pool, yet still has resource lifecycles:
- Connections/Sessions/Producers/Consumers leaked or created with the wrong scope.
- Temporary reply queues not cleaned up.
- Listener/consumer threads lacking capacity.
- `ReplyTo` or `JMSCorrelationID` mismatches.
- Requests hitting TTL expiration before processing.
- Client timing out while late replies still arrive.
- Transaction rollbacks triggering redelivery loops.
- Broker flow control/queue backlogs.

Separate broker send timeout, receive/reply timeout, TTL, and end-to-end deadline. TTL is message lifetime on the broker, not the client response timeout. Use connection/session caching per container/provider guidance; avoid creating and closing a connection per message if deployment calls for pooled/cached resources.

## 11. Correlation and Late Reply Cleanup

Request-reply requires unique correlation, response matching by convention, proper selectors/dispatch on shared reply queues, and pending-map cleanup on every path. Handle late responses after timeout by discarding or reconciling; never assign an old reply to a new request.

Correlation ID pairs transport request-response; idempotency keys guard business side effects. The two values may be linked, yet do not replace each other. During shutdown, cancel pending waiters and clean up temporary destinations/consumers per ownership.

## 12. Metrics for Diagnosing Pool Exhaustion

Track bounded labels by sender/route/partner alias:
- Pool max, leased, available, pending.
- Acquire wait histogram and acquire timeout count.
- Connect/TLS duration/failures.
- Response/read duration/timeouts.
- In-flight SOAP calls and p50/p95/p99 latency.
- Connection create/reuse/close counts.
- Response/attachment byte histograms.
- Executor active threads, queue depth, rejected tasks.
- JMS consumer count, queue depth, oldest age, expired/redelivered/DLQ.
- Pending reply count, reply timeouts, and late reply counts.

Never use URLs with customer IDs, correlation IDs, trace IDs, order IDs, or raw payloads as metric labels. Use a route/operation allowlist.

## 13. Logs, Thread Dumps, and Heap Diagnostics

During an incident:
1. Record pool snapshots of leased/available/pending/max and acquire wait.
2. Compare request rate, p95/p99 latency, upstream health, and retry counts.
3. Capture multiple thread dumps spaced apart to see whether threads make progress.
4. Look for wait-for-pool-lease, socket read, TLS handshake, JMS receive, and lock contention.
5. If suspecting a leak, check whether leased counts drop after completion.
6. Use heap histograms/dumps to spot byte arrays, response buffers, attachment temp objects, and pending futures.
7. Cross-reference correlation between client/server to see if requests reached the endpoint.
8. Inspect release/close logic on success, Fault, parser error, and cancellation paths.

Thread dumps/heap dumps may contain hostnames, credentials, and business data. Store them in access-restricted, encrypted locations with short retention; never attach raw payloads to tickets.

## 14. Reading Thread States

| Thread State/Stack | Clue | Cross-Check |
| --- | --- | --- |
| Waiting for pool lease | Pool exhausted/acquire queue | Leased/pending, holder stacks |
| Socket read | Slow server/proxy | Read timeout, upstream latency |
| Socket connect/TLS | DNS/network/certificate | Connect/TLS timing |
| JMS receive | Waiting for reply or idle listener | Reply timeout, correlation, queue depth |
| Blocked on lock | Contention/deadlock | Lock owner/cycle |
| Executor queue saturation | Thread starvation | Active/max/queue/rejections |

A single thread dump is a snapshot. Take multiple snapshots and correlate with metrics; many `WAITING` threads do not by themselves prove a connection leak.

## 15. Retry Storms and Overload Cascades

Timeouts can trigger retries; retries increase arrival rates and continue occupying the pool. 100 requests retrying 3 times can generate nearly 4× the initial attempt volume. Only retry classified transient errors, using exponential backoff, jitter, retry budgets, deadlines, circuit breakers, and bulkheads. Do not immediately retry pool-acquire timeouts, as they usually indicate local saturation.

A read timeout after SOAP `SubmitOrder` may happen after commit. Distinguish pre-send connect failures from post-send read timeouts; use idempotency/status reconciliation before retrying write operations.

## 16. Exception Classification

| Category | Meaning | Handling |
| --- | --- | --- |
| Pool acquire timeout | Could not obtain lease | Backpressure, check leaks/capacity |
| Connect timeout | Could not establish peer connection | DNS/network/TLS; controlled retry |
| Read/response timeout | Peer did not send data in time | Check upstream; outcome may be unknown |
| `WebServiceIOException` | I/O error via Spring-WS | Preserve cause/sender context |
| `WebServiceTransportException` | HTTP/transport failure per sender | Classify status/body |
| `SoapFaultClientException` | Parsed SOAP Fault | Inspect code/detail, usually do not retry verbatim |
| Message parse exception | Response is not a valid SOAP message | Check bytes/content type/provider |
| Cancellation/interruption | Caller/task stopped | Clean up; preserve interrupt semantics |

Exception wrapping depends on the sender/library. Base retry decisions on root cause, request-sent state, and operation semantics, not just a single exception class.

## 17. Connection Leak Tests

Use a real HTTP sender/pool in tests; mocking `WebServiceTemplate` does not test connection manager lifecycles. Verify:
- After success, leased count returns to baseline.
- After a SOAP Fault, the connection is released.
- After a malformed response, the body/connection closes.
- After a read timeout/cancellation, the lease is released.
- When pool max is occupied, waiters queue and time out per configuration.
- Shutdown closes the pool/client and idle connections.

If the sender does not expose metrics, wrap the manager or write instrumentation tests. Never assert with long fixed sleeps; use bounded await/polling or latches.

## 18. Testing Pool Exhaustion and Timeouts

Deterministic scenario with an embedded HTTP server:
1. Configure pool max 1 for the route.
2. First request reaches the handler and holds the response unsent.
3. Second request attempts to acquire.
4. Verify pending/acquire wait and connection-request timeout.
5. Release the first request.
6. Verify the next request acquires a lease.
7. Ensure server/client/pool cleanup completes.

Connect timeout requires a controlled network fixture; read timeout uses a server accepting the request but delaying its response. Avoid non-deterministic sleeps whenever latches/barriers/controllable handlers are available.

## 19. Testing Cleanup on Success and Failure

```java
@Test
void releasesConnectionAfterResponse() {
    // Use a real pooled sender and controllable HTTP server.
    // Send SOAP request and assert the valid response.
    // Wait for completion and assert leased count is at baseline.
}

@Test
void releasesConnectionAfterReadFailure() {
    // Server accepts the request and stalls/closes its response.
    // Assert failure within the configured deadline.
    // Assert connection lease is released.
}
```

This is pseudocode; pool metric accessors depend on implementation. Add tests for Faults, parser failures, and cancellation. Use bounded awaits instead of arbitrary sleeps.

## 20. Load Testing and Capacity Planning

Measure arrival rate, in-flight count, p50/p95/p99, acquire wait, leased/pending, upstream 429/5xx/Faults, CPU/heap/GC/thread counts, retries/circuit breakers, and JMS queue age. Find the knee point where latency/errors spike before throughput plateaus.

Test steady load, bursts, slow dependencies, pool saturation, and post-outage recovery. Too small a pool/bulkhead throttles throughput; too large a pool can overload partners. Calculate total concurrency across all replicas, not just one process.

## 21. Resource Cleanup Checklist

- Response body consumed/closed.
- Streams closed by their true owner.
- HTTP connections released after success/Fault/parser errors.
- Attachment temp files cleaned up.
- JMS connections/sessions/producers/consumers scoped to container lifecycle.
- Temporary reply queues cleaned up.
- Pending correlation/future entries removed.
- Interrupted/cancelled tasks hold no resources.
- Retry tasks cancel when the deadline expires.
- Pools/HTTP clients shut down on application stop.
- Metrics/threads do not grow monotonically after tests.

## 22. Security During Diagnostics

Never log `Authorization`, cookies, `UsernameToken`, private keys, full certificate contents, SOAP Bodies, or attachments. Redact query params containing secrets. Thread/heap dumps can contain business data; restrict access, encrypt, and enforce short retention. Use sanitized correlation IDs and verified partner aliases; never use IDs/payloads as metric labels.

## 23. Connection/Timeout Test Matrix

| ID | Scenario | Expectation |
| --- | --- | --- |
| C01 | Pool acquire exceeds deadline | Classified as acquire timeout |
| C02 | Slow upstream | Read timeout or measured latency |
| C03 | Connect unreachable | Connect timeout |
| C04 | Response body leak | Leased metric stays above baseline; test catches it |
| C05 | Success response close | Connection released |
| C06 | SOAP Fault | Released and Fault mapped cleanly |
| C07 | Malformed XML | Cleaned up and parse error |
| C08 | Caller cancellation | Task/connection cleaned up |
| C09 | Retry storm | Bounded by budget/backoff/circuit breaker |
| C10 | Pool max 1, concurrent calls | Pending/acquire timeout behaves accurately |
| C11 | JMS late reply | Not mis-paired with another request |
| C12 | JMS TTL expiry | Expiry/DLQ metric |
| C13 | Correlation mismatch | Request timeout with diagnostics |
| C14 | Temporary queue | Consumer/destination cleaned up |
| C15 | Executor saturation | Backpressure/rejection |
| C16 | Large MTOM | Size/memory/temp cleanup |
| C17 | Application shutdown | Clients/pools/sessions closed |
| C18 | Multiple replicas | Total concurrency stays within partner quota |

## 24. Exercises and Answers

1. **Acquire vs. connect timeout?** Acquire waits for a pool lease; connect establishes the TCP peer connection.
2. **Read timeout vs. deadline?** Read timeout bounds waiting for bytes/responses; deadline bounds the entire operation.
3. **Leased count keeps climbing?** Check body/stream/attachment cleanup and exception paths.
4. **Is increasing pool size enough?** No; it can mask leaks/slow upstreams and overload partners.
5. **10 replicas, pool 40?** Potential outbound connections can reach 400; calculate cluster-wide.
6. **Thread dump shows many socket reads?** Check upstream latency/read timeouts.
7. **Does SOAP Fault need release?** Yes; connections must be released on the Fault path.
8. **Is JMS TTL equal to response timeout?** No; TTL is broker message expiration.
9. **Does correlation prevent duplicate orders?** No; an idempotency key is required.
10. **Read timeout after `SubmitOrder`?** Outcome is unknown; perform lookup/idempotency checks before retrying.
11. **Does MDC cross async automatically?** No; context propagation is required.
12. **Immediately retry acquire timeout?** No; it usually signals local saturation.
13. **Temporary reply queue lingers?** Check owner/close lifecycle.
14. **Is one thread dump enough to prove a leak?** No; collect multiple snapshots and pool metrics.
15. **Correlation ID as metric label?** No; keep it in logs/traces.
16. **MTOM temp files growing?** Check attachment cleanup/response lifecycle.
17. **Create an HTTP client per request?** Avoid; use an application-scoped client/pool.
18. **Task passes deadline yet keeps running?** Cancel if possible, clean up; never assume the server stopped.

## 25. Troubleshooting Runbook

| Symptom | First Check | Action |
| --- | --- | --- |
| Pool acquire timeout | leased/max/pending/wait | Bulkhead, backpressure, locate holder/leak |
| Unreleased connections | Response body/stream lifecycle | Fix consume/close on all paths |
| Connect timeout | DNS/TCP/TLS timing | Check network/routes/certificates |
| Read timeout | Server p95/p99 and socket states | Investigate upstream, deadlines, idempotency |
| Rising `WAITING` threads | Thread dump and pool metrics | Distinguish pool wait/socket read/locks |
| JMS reply timeout | Correlation/`replyTo`/queue depth | Fix selectors/listeners/late replies |
| JMS redelivery loop | Transactions/ack/DLQ | Idempotency and poison messages |
| Rising memory | Heap histogram/attachment temps | Limit body sizes and clean up |
| Slow recovery after outage | Retry backlog/circuit breaker | Rate-limited recovery, drain backlog |

## 26. Production Checklist

- [ ] Pool max total/per route sized to upstream capacity.
- [ ] Acquire, connect, TLS/read, and end-to-end timeouts separated.
- [ ] Finite timeouts at every boundary.
- [ ] HTTP client/pool application-managed, never created per request.
- [ ] Response body/stream/attachment cleanup verified.
- [ ] Alerts configured for leased/available/pending/acquire wait metrics.
- [ ] Bounded concurrency/bulkhead/rate limits in place.
- [ ] Executor queues/thread pools bounded.
- [ ] JMS `replyTo`/correlation/TTL/receive timeouts clearly defined.
- [ ] Temporary queue/consumer/session cleanup verified.
- [ ] Redelivery/DLQ/idempotency designed.
- [ ] Cancellation/deadline propagation tested.
- [ ] Retry budget/backoff/jitter/circuit breaker configured.
- [ ] Load tests cover steady, burst, slow dependency, and recovery scenarios.
- [ ] Thread/heap diagnostics access-controlled.
- [ ] Logs contain no SOAP payloads/tokens/private keys.
- [ ] Metric labels contain no request/trace/business IDs.
- [ ] Release tested across success/Fault/parser error/timeout paths.
- [ ] Cluster-wide concurrency stays within partner quotas.
- [ ] Shutdown closes sender/pool/broker resources.

## 27. Official References

1. [Spring Web Services 4.1.4 Reference](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/) — `WebServiceTemplate` and HTTP/JMS transport.
2. [Spring-WS WebServiceTemplate API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/client/core/WebServiceTemplate.html) — sender integration/lifecycle.
3. [Spring-WS HttpComponents5MessageSender API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/http/HttpComponents5MessageSender.html) — HttpComponents 5 integration.
4. [Apache HttpComponents 5 Connection Management](https://hc.apache.org/httpcomponents-client-5.3.x/current/tutorial/html/connmgmt.html) — pools/leases.
5. [Apache HttpComponents 5 Advanced Configuration](https://hc.apache.org/httpcomponents-client-5.3.x/current/tutorial/html/advanced.html) — timeout/request config.
6. [JDK 17 HttpClient API](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html) — HTTP client.
7. [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/) — Connection/Session/request-reply/transactions.
8. [Micrometer Reference](https://docs.micrometer.io/micrometer/reference/) — gauges/timers/histograms.
9. [OpenTelemetry Specification](https://opentelemetry.io/docs/specs/otel/) — tracing/context propagation.
10. [Google SRE — Handling Overload](https://sre.google/sre-book/handling-overload/) — load shedding/overload.
11. [Google SRE — Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/) — retries/resource exhaustion.
12. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — safe diagnostics.

**Example scope:** Targets Spring-WS 4.1.4, Java 17+, and Apache HttpComponents 5 in pool examples. Timeout APIs differ across HttpComponents 4/5 and JDK senders; verify your active BOM/sender. Cleanup tests are pseudocode requiring pool metrics/accessors and a controllable HTTP server. STEP 4 did not run Maven/Gradle/JUnit, a JMS broker, or load tests.

## Summary

**Connection pool exhaustion, timeouts, and unreleased pending requests are related yet have distinct causes.** Pool acquire timeout means no lease could be obtained; connect timeout happens while establishing a connection; read timeout happens while waiting for a response/bytes; end-to-end deadline bounds the whole operation. Connection leaks typically happen when bodies, streams, or attachments are not consumed/closed; slow upstreams hold leases longer even when cleanup is correct.

Measure leased/available/pending counts, acquire wait, connect/read latency, in-flight calls, thread states, and JMS reply metrics. Enforce finite timeouts, bounded concurrency, backpressure, and retry budgets; clean up every resource across success, Fault, exception, and cancellation paths. For write operations, a timeout never proves the server did not commit: require idempotency or reconciliation before retrying. These practices keep SOAP clients resilient under slow downstreams, broker backlogs, or unreliable networks.
