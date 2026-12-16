# Connection resets, connection refusals, and hanging connections

When a request cannot reach a service or fails to receive a response, the client-side symptom may be a connection reset, connection refused, or a connection hanging until timeout. All three symptoms can appear together during a network incident, yet they describe different situations in a connection's lifecycle. If misclassified, operations teams may retry improperly, overlook network-layer root causes, or declare a service recovered while a subset of requests remain hung.

This lesson belongs to the **Networking and Connectivity** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. The module focuses on reliability testing through SLIs/SLOs, long-running tests, fault injection, failover, and incident recovery; learners must build scenarios to measure dependency failures, overload, data consistency, and verify recovery evidence against RTO/RPO. For this topic, the objective is to inject controlled connection failures, distinguish signals at the client and server, measure the impact on business flows, and verify service recovery once the network dependency or endpoint is repaired.

After this lesson, learners can:

- Distinguish connection reset, refused, and hang by timing, symptoms, and observable evidence.
- Identify layers capable of causing failures: application, socket, OS, network, proxy, load balancer, and target service.
- Design fault injection for connection resets, connection refusals, packet loss, latency, and blackholes.
- Evaluate timeouts, retries, connection pools, circuit breakers, and load impact.
- Collect logs, metrics, and traces to prove that connections and business flows have recovered.

## 1. Three connection symptoms to distinguish

Clients usually see only an error from an API or networking library. To understand the failure, determine which stage the request reached: name resolution, TCP connection setup, TLS handshake, sending the request, server processing, or reading the response.

| Symptom | Connection-level meaning | Typical timing | What the client may observe |
| --- | --- | --- | --- |
| Connection refused | TCP connection was rejected during setup; usually receives an active rejection signal such as TCP RST | Before the TCP connection is established | Immediate or near-immediate connect error |
| Connection reset | An in-progress or established connection was closed abruptly via reset | Can occur during handshake, sending request, or reading response | Socket exception, read/write error, truncated response |
| Connection hang | No progress or response received within the observation window | Can occur during connect, TLS handshake, sending data, or waiting for response | Request waits a long time then times out, or hangs indefinitely if missing a timeout |

These symptoms alone do not identify the root cause. Connection refused may occur because the service is not listening, the port is wrong, or a network device actively rejects it. A reset can originate from the server, proxy, load balancer, or an intermediate network device. A hang can stem from dropped packets, a network blackhole, server overload, a stalled process, or a request waiting on a downstream dependency.

### Connection refused

When a client calls connect on a TCP address and port with no listening process, the target OS typically returns a rejection signal. The client fails fast instead of waiting out the full connect timeout. However, do not assume every refused error proves the target host is up with no listener: a firewall or network device may actively return a rejection packet on behalf of the destination.

Common causes:

- The service has not started, failed to start, or failed to bind to the right address/port.
- Incorrect port, interface, or destination address configuration.
- Container or pod is not ready, or the service endpoint is not yet registered.
- Load balancer routes requests to an unhealthy backend.
- Firewall policy or network policy actively rejects the connection.
- The service just restarted and the listener has not reopened yet.

What must be verified is the actual destination address, listener state, selected endpoint, and timing of the error relative to the deploy or restart lifecycle.

### Connection reset

A reset indicates a connection was terminated abruptly. If a reset happens after the client has sent a request, the client may not know how far the server processed it. The server may not have received all data, may have received it without processing, or may have committed side effects before the response was reset on the return path.

Common causes:

- Server process closed the socket abnormally or crashed.
- Proxy or load balancer closed the connection when a backend failed or exceeded limits.
- Network device issued a reset due to policy, session state, or an intermediate error.
- Client sent malformed protocol data or closed the connection while the server was still reading.
- A pooled connection went stale, was closed by the server, and the client still attempted to reuse it.
- Server restarted or failed over while the request was in flight.

When a reset happens after sending a request, do not treat it as proof that the business operation failed. Look up the status using an operation ID or idempotency key before creating a new operation.

### Connection hang

A hang is observed when no progress occurs during the wait period. There may be no rejection or reset packet for the client to detect immediately. A request may be stuck waiting in connect, TLS handshake, writing the request, reading the response, or waiting on a server-side dependency.

Common causes:

- Packets are dropped or the route is no longer active.
- A firewall silently drops traffic instead of returning a reject.
- Network congestion, packet loss, or prolonged retransmissions.
- Server exhausted workers, threads, connection slots, or system resources.
- Server received the request, but processing is blocked by a database, broker, or external service.
- Proxy holds the request in a queue or waits on an unresponsive backend.
- The application lacks a timeout for a specific stage of the request.

Hangs often require multiple timeouts across layers to isolate. Connect timeout, TLS handshake timeout, write timeout, read timeout, and overall deadline carry distinct meanings; a single timeout value may be insufficient to pinpoint the stuck stage.

## 2. Request lifecycle and failure location

A request passes through multiple stages. Which stage fails dictates what evidence to collect and how to handle it:

1. **DNS or service discovery:** the client resolves the service address.
2. **TCP connect:** the client establishes a connection to the IP and port.
3. **TLS handshake:** both peers negotiate protocol and verify certificates if TLS is used.
4. **Sending request:** the client writes headers and body to the socket.
5. **Server processing:** the application reads the request, calls dependencies, and executes business logic.
6. **Commit or side effect:** data changes are persisted according to transaction boundaries.
7. **Sending response:** the server writes the response to the socket, returning through proxies and network to the client.
8. **Reading response:** the client receives and decodes the response.

| Stage | Observable signs | Evidence to collect |
| --- | --- | --- |
| DNS/service discovery | Resolution errors, stale addresses, missing endpoints | DNS response, TTL, cache, endpoint list |
| TCP connect | Refused, connect timeout, SYN retransmissions | Connect duration, socket error, listener state, flow logs |
| TLS handshake | Handshake timeout, alert, reset | TLS version, certificate, SNI, handshake logs |
| Sending request | Write timeout, reset, socket error | Bytes sent, request ID, connection state |
| Server processing | Read timeout or slow response | Access logs, trace spans, queue depth, dependency durations |
| Commit | Client may not have received a response | Transaction ID, commit logs, operation records |
| Sending/reading response | Reset, truncated response, read timeout | Server response logs, proxy logs, bytes returned |

A complete trace should record the start and end times of each stage, selected endpoint address, request ID, and outcome. With only client logs, it is hard to tell whether a request reached the server or committed. With only server logs, it is hard to know whether the response reached the client.

## 3. Timeouts, deadlines, and retries

A timeout limits the wait duration at one stage; a deadline limits the total time an operation is allowed to consume. If each layer sets long timeouts independently without sharing a deadline, total duration can exceed business limits. Conversely, if timeouts are too short, the system may generate retries while the server is still processing.

A policy typically needs to distinguish:

- **Connect timeout:** maximum time to establish TCP.
- **TLS handshake timeout:** maximum time to complete the TLS handshake.
- **Write timeout:** maximum time to write the request.
- **Read timeout:** time waiting for response data or read progress.
- **Request deadline:** total time from start to completion or cancellation.

Illustrative example:

    total_deadline = 3 seconds
    connect_timeout = 500 milliseconds
    tls_timeout = 500 milliseconds
    read_timeout = remaining_deadline

Actual values must be grounded in the service's latency baseline and SLOs. Clients should propagate deadlines or remaining time budgets across internal services if the protocol supports it, so downstream layers do not continue working longer than the caller is still waiting.

### Retrying by error type

| Observed error | Initial handling | Preconditions before retrying |
| --- | --- | --- |
| Connection refused | Check listener, endpoint, deploy, and policy | Confirm service can accept connections; retry with backoff for transient errors |
| Reset before sending request | Establish a new connection after checking endpoint | Confirm request created no side effects or use idempotency mechanisms |
| Reset after sending request | Look up operation status | Use the same operation ID/idempotency key; do not create a new business intent |
| Connect/read hang | Cancel per deadline, record timeout stage | Distinguish network loss from slow server processing; bound retries |
| Auth or certificate error | Check configuration and certificate validity | Fix root cause; retries cannot resolve static misconfigurations |

Retries should use exponential backoff, jitter, attempt limits, and a retry budget. If many clients retry simultaneously as soon as a service recovers, traffic can spike and trigger another wave of failures. For refused errors during a rollout, retrying can make sense if an endpoint is starting up; for persistent misconfigurations, continuous retries merely waste resources.

Operations with side effects require idempotency. The client generates an idempotency key before the first attempt and reuses that key across all retries of the same business intent. If the server already committed but the response was reset, duplicate requests must return the recorded outcome rather than re-executing side effects. If the same key is sent with a different payload, the service should return a conflict error.

## 4. Connection pools and stale connections

Connection pools reduce connection setup overhead, but they can hold sockets already closed by the server or network devices. If a client checks out a stale socket from the pool right after it expired, the request may encounter a reset or read/write error.

Principles to verify:

- Maximum connection lifetime in the pool must align with timeouts and idle timeouts of the server, proxy, and load balancer.
- Connections can be validated before reuse, though validation itself carries a race condition; the connection may still close immediately afterward.
- Upon detecting a broken socket, evict it from the pool and establish a new connection per policy.
- Bound concurrent connections and acquisition wait queues to prevent resource exhaustion.
- Measure active, idle, pending connections, connection creation rate, and stale connection eviction counts.
- When servers restart or fail over, verify the pool evicts old connections and establishes new ones without triggering a retry storm.

A service may be healthy at the process level while client pools still hold stale sockets. Therefore, post-failover tests must execute requests through the actual client library and pool used in production while observing new connection rates, resets, and latency.

## 5. Proxies, load balancers, and network dependencies

Requests may traverse many tiers: client, DNS, ingress, service mesh, load balancer, proxy, backend, and downstream dependencies. One tier may refuse or reset connections while other tiers remain healthy.

When investigating, compare logs and metrics on both sides of each boundary:

- Which endpoint the client recorded, which stage failed, and which request ID was used.
- Which backend the load balancer chose, whether the backend was healthy, and why the connection closed.
- Whether the proxy enforces idle timeouts, max connection age, request timeouts, or size limits.
- Whether the backend received the request, started processing, and returned a response.
- Whether a service mesh performs retries, circuit breaking, or connection draining that alters request counts.
- Whether a network policy or firewall is dropping or rejecting traffic.

Proxy and backend timeouts must be compatible. If a proxy closes a connection before the backend finishes, the client may see a reset even while the backend keeps processing. If a backend restarts while the proxy is waiting, the proxy may return an upstream reset error. If a load balancer sends traffic to an unready endpoint, refusals or resets can spike during deployments.

During rolling updates, verify readiness before adding a backend to the pool and connection draining before stopping a backend. Draining lets in-flight requests complete within a defined window; after the deadline, remaining connections may be closed per policy. Test both short and long requests to catch premature connection termination.

## 6. Designing fault injection for the three failure types

Fault injection should inject errors at a specific layer and point in time. Every scenario needs a blast radius, test data, stop conditions, pass criteria, and a restoration method. Execute in test environments or controlled scopes with clear load limits and rollback capabilities.

| Scenario | Controlled fault injection | What to verify | Evidence |
| --- | --- | --- | --- |
| No listener | Stop test service or deregister endpoint | Client receives fast refusal; readiness and alerts detect unready endpoint | Listener state, endpoint list, connect error rate |
| Policy rejection | Configure test policy to reject specific port | Error is distinguished from missing listener if telemetry allows | Firewall/network policy logs, flow logs |
| Reset before server finishes reading request | Close test socket mid-stream | Client records reset; server creates no out-of-contract side effects | Bytes sent, server access logs, operation records |
| Reset after commit before response | Fault proxy drops response after server commit | Client may see error, yet operation executes only once | Transaction ID, operation ID, idempotency records |
| Packet drop causing connect hang | Drop test traffic between client and endpoint | Connect timeout triggers within deadline; alerts detect connectivity loss | Packet/flow telemetry, connect latency, timeout count |
| Response drop causing read hang | Server processes, but response never reaches client | Read timeout is distinguished from slow processing; operation status is queryable | Server trace, client read timeout, operation state |
| Backend delay | Add bounded latency at test service | Deadlines propagate properly; resources are not held indefinitely | Span duration, queue depth, request latency |
| Backend restart mid-request | Restart one test backend | In-flight requests have deterministic outcomes or unknown states are handled safely | Restart event, reset rate, transaction logs |
| Load balancer failover | Shift endpoints to standby backend | New connections work, pools evict old sockets, and traffic converges | Backend selection, connection creation, error rate |
| Connection pool exhaustion | Constrain pool under test load | Wait queue is bounded, deadlines are respected, and alerts fire | Active/idle/pending pool, acquire timeout |
| Overload causing retry storm | Generate load exceeding processing capacity in sandbox | Backoff, jitter, retry budget, and circuit breaker limit amplification | Retry rate, request rate, queue depth, CPU |

### Testing sequence

1. Record baselines for request rate, p50/p95/p99 latency, error rate, connection counts, pool usage, and backend health.
2. Select a scenario and pinpoint the exact fault injection point.
3. Attach request IDs, trace IDs, and operation IDs to test operations.
4. Confirm fault injection actually produced the intended symptom.
5. Observe client, proxy, server, and dependencies to determine how far requests progressed.
6. Inspect business data to determine whether side effects occurred.
7. Restore the network or endpoint, then check new connections and pools.
8. Send verification requests, including both mutating requests and read requests.
9. Monitor until errors, backlogs, and metrics return within acceptable thresholds.
10. Save evidence and evaluate against predefined SLIs/SLOs.

If no fault was actually injected or observed at the injection point, the test is invalid. A run where no fault manifested must not be treated as proof of resilience.

## 7. Observability and root cause isolation

A reliable system must record connection errors by stage, endpoint, and dependency. Counting only total exceptions obscures the difference between refused, reset, and timeout errors.

### Recommended metrics

| Metric | Recommended dimensions | Purpose |
| --- | --- | --- |
| Connect attempts and connect failures | Endpoint, error class, zone | Detect connection setup failures |
| Connection refused rate | Backend, port, deployment version | Detect missing listeners or policy rejections |
| Connection reset rate | Client/server side, proxy, endpoint | Detect abnormally closed sockets |
| Connect timeout and read timeout | Request stage, dependency | Distinguish setup failure from missing response |
| Request latency | p50, p95, p99, and dependency | Detect degradation before timeouts spike |
| Active/idle/pending connections | Pool, backend, client | Detect pool exhaustion or lingering connections |
| Retry rate | Error class, attempt number | Detect load-amplifying retries |
| Circuit breaker state | Dependency, state transition | Identify when dependencies are isolated and recovered |
| Backend health and readiness | Node, zone, deployment | Detect traffic reaching unready backends |

Do not label metrics with high-cardinality fields like request IDs or user IDs. Use bounded-cardinality labels such as service, zone, endpoint, error class, and deployment version; put request IDs in logs or traces.

### Logs and traces

Client-side logs should capture:

- Request ID, trace ID, operation ID, and target dependency.
- Host, port, and actual IP address resolved via service discovery.
- Failure stage: DNS, connect, TLS, write, read, or response parsing.
- Error type, elapsed wait time, and retry count.
- Idempotency state or lookup outcome if the operation has side effects.

Server- or proxy-side logs should capture:

- Whether the request arrived and which backend was selected.
- Timestamps for receipt, processing start, commit, and response send.
- Connection close reason or upstream error code if available.
- Health, readiness, restart, and connection draining states.
- Trace spans of downstream dependencies called during processing.

Never log sensitive data, tokens, or secrets. You may log request fingerprints or sanitized metadata to aid correlation.

## 8. SLIs/SLOs and recovery criteria

A service may show zero errors in health checks while clients still cannot establish connections to some backends. Therefore, measure from the caller's and business flow's perspective.

| SLI | How to measure | Meaning |
| --- | --- | --- |
| Connection setup success rate | Successful connects / total valid connect attempts | Measures endpoint reachability |
| Request success rate | Requests completed per contract / total valid requests | Measures user-facing outcomes |
| Reset/refused/timeout rate | Errors by type / total requests or connect attempts | Distinguishes network failure modes |
| Request latency | p95/p99 by endpoint and dependency | Detects slow connections or slow server processing |
| Retry rate | Retried requests / total logical requests | Measures failure-induced amplification |
| Connection recovery time | From fault onset until connects and requests return within threshold | Measures recovery capability after remediation |
| Business operation resolution rate | Operations reaching terminal state / total accepted operations | Ensures network faults do not lose or duplicate work |

SLOs must specify the measurement window, denominator, request classes, and thresholds. For example, a team may require critical request success rate to hit target within a post-failover window while unknown-outcome operations drop below a defined threshold. Exact thresholds must be anchored to baselines and product commitments rather than a universal number across all services.

### Recovery criteria

- New connections to healthy endpoints succeed within defined limits.
- No new traffic is routed to unready backends.
- Connection pools evict broken sockets and neither exhaust nor grow unbounded.
- Reset, refused, and timeout rates return to baseline or within SLO.
- Retries and circuit breakers return to normal states without causing a retry storm.
- Requests with side effects are reconciled; no transactions are lost or duplicated out of policy.
- Standby dependencies and zones can absorb planned traffic.

## 9. Failover and incident recovery

When a backend or network path fails, failover can shift connections to another node or zone. Shifting roles does not guarantee existing sockets remain valid. TCP connections bind to a specific endpoint and session state; after failover, clients typically need to establish new connections.

Post-failover verification procedure:

1. Record failure detection time, failed endpoint, and scope of affected clients.
2. Confirm the standby backend or network path is healthy and ready for traffic.
3. Verify the load balancer or service discovery updated its endpoints.
4. Verify clients establish new connections and evict reset stale sockets.
5. Check in-flight requests at the time of failover using operation IDs.
6. Reconcile data and side effects before retrying requests with unknown outcomes.
7. Monitor request success, latency, connection errors, pool usage, and retry rates.
8. Run a soak test across multiple reconnects or health check cycles to uncover recurring faults.

RTO must be measured until critical business flows return to acceptable operation, not just until the standby backend reports healthy. RPO must verify that durably committed changes remain intact after failover or restore. If a reset happened after commit but before the response, inspect the transaction to confirm the outcome; RPO cannot be inferred from socket error counts.

## 10. Common design mistakes

- **Treating refused, reset, and timeout as the same error:** loses information about which stage failed. Classify by phase and error class.
- **Retrying every error immediately:** can amplify overload. Use backoff, jitter, retry budgets, and deadlines.
- **Retrying side-effecting requests with a new key:** can create duplicate transactions. Preserve the idempotency key for the same business intent.
- **Checking only health checks:** a healthy backend does not prove clients, proxies, and connection pools work. Run end-to-end requests.
- **Failing to distinguish connect timeouts from read timeouts:** makes it hard to tell whether failures lie in connection setup or request processing. Measure each stage separately.
- **Keeping old sockets in pools too long:** clients keep reusing already-closed connections. Set appropriate max connection age and idle timeouts.
- **Adding backends to load balancers before readiness:** requests get refused or reset during startup. Verify readiness and connection draining.
- **Setting inconsistent timeouts:** proxies close connections while backends are still processing. Design deadlines across all layers.
- **Not reconciling requests after resets:** operations may have committed even if the client received no response. Look up operation state and data.
- **Testing only one zone:** faults may only affect a single network path or backend. Group metrics by zone and endpoint.

## 11. Practice exercise

An ordering API runs behind a load balancer with three backends. During a deployment, the third backend is not yet ready yet still receives a portion of traffic. Clients observe rising connection refused and reset errors; other requests wait until read timeout. After the backend restarts, the health dashboard turns green, yet retry rates remain high and several orders have unknown outcomes.

Build a test plan and answer:

1. Which signals distinguish a refused error during the connect phase from a reset after the request was sent?
2. What evidence must be collected at the client, load balancer, and backend to determine how far requests progressed?
3. How do you test backend readiness and connection draining to prevent traffic from reaching unready nodes?
4. Why is a read timeout after sending a request insufficient to conclude an order was not created? How should operation IDs or idempotency keys be used?
5. Which metrics must be tracked to confirm connection pools and retries have returned to normal?
6. What criteria prove the system has recovered after failover against SLO, RTO, and RPO?

A sound plan classifies errors by stage, correlates logs using request/trace IDs, checks side effects before retrying, verifies pools and backends after recovery, and monitors long enough to ensure errors do not recur.

## Conclusion

Connection refused usually indicates rejection right at setup; connection reset indicates an abruptly closed socket; connection hang indicates no progress until timeout or deadline expiration. These symptoms narrow the investigation but do not by themselves identify root causes or business outcomes. Reliability testing must inject each fault in a controlled way, measure connection stages separately, observe both client and server, manage retries alongside idempotency, and verify connection pools and failover. Only when end-to-end requests, business data, and SLIs/SLOs return within acceptable thresholds—backed by RTO/RPO recovery evidence—can the service be confirmed recovered.
