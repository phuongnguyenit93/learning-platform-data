# Identifying Requests Missing from Measurements Due to Timeouts or Client Errors

A request can disappear from server-side dashboards even though the user submitted an action and saw an error. Causes include the request never reaching the gateway, the client timing out before receiving a response, mid-stream connection drops, the server continuing execution after the client gave up, or missing observability data. Counting only requests logged by the application or only successful HTTP responses can cause test teams to underestimate how often users actually encounter failures.

In reliability testing, reconcile signals across client, gateway, and application layers to determine how far requests traveled, how they ended, and whether they were fully recorded. The goal is to distinguish transport errors, processing errors, measurement gaps, and intentional cancellations, thereby building SLIs/SLOs that reflect real user experience.

## 1. Why Might a Request Not Appear in Measurements?

A user action typically traverses multiple boundaries: client app, DNS, network, load balancer, API gateway or reverse proxy, application middleware, downstream dependencies, and finally response generation. Each component may record only part of the lifecycle. Consequently, request counts across layers do not necessarily match.

Common scenarios:

- **Pre-send failures:** DNS resolution fails, TCP fails to establish, TLS fails, or the client cannot acquire a connection from its pool. The gateway may see no request at all.
- **Requests lost in transit:** connection resets, packet loss, or the client closes the socket while sending. Depending on timing, the gateway receives all, part, or none of the request.
- **Gateway rejections or timeouts:** the request reaches the gateway but is blocked by rate limits, payload size limits, authentication, timeouts, or routing errors before reaching the application.
- **Client times out while server keeps processing:** the client stops waiting after its deadline, yet the application continues querying the database or writing data. Any late response may have no receiver.
- **Lost responses:** the application processes and sends a response, but the connection breaks before the client receives it. The client sees only a timeout or connection error even though server-side work may have succeeded.
- **Client-initiated cancellation:** the user navigates away, closes the app, or cancels the action. Cancellation can happen before sending, during transmission, or after the server received the request.
- **Missing observability events:** the request traversed the system, yet logs were dropped, telemetry was sampled, collectors overloaded, or error branches failed to emit completion events.

Crucially, “no application log” does not mean “the client never sent the request.” Concluding a request never reached the server requires cross-checking traces across boundaries and considering whether telemetry at that boundary was itself lost.

## 2. Distinguishing Business Operations, Requests, and Attempts

Separate these three concepts to avoid miscounting:

| Concept | Meaning | Example |
| --- | --- | --- |
| Logical operation | An action the user or system intends to complete | Create an order |
| Request | A network message sent to perform or continue an operation | Call the create-order API |
| Attempt | One specific request transmission; retries create new attempts | Resend API call after timeout |

One logical operation can generate multiple attempts due to retries. Summing all attempts into the SLI denominator skews error rates upward or downward depending on calculation rules. Conversely, counting only logical operations without tracking attempts hides retry storms, duplicate requests, or failures along a single network hop.

Assign distinct identifiers:

- **operation_id:** stable across a logical operation, including retries.
- **attempt_id:** unique per transmission, linking events across client, gateway, and application.
- **trace_id/span_id:** links distributed processing steps; you may organize one trace per operation with separate spans per attempt, provided conventions stay consistent.
- **idempotency key:** kept constant across retries of the same write operation, if supported by the API, to prevent duplicate business effects.

Do not use user IDs, order IDs, full URLs, or request IDs as high-cardinality metric labels. Those belong in controlled logs or traces. Metrics should use bounded labels such as service, method, endpoint group, outcome type, and region.

## 3. Timeouts Do Not Prove Whether a Request Executed

A timeout is a component's waiting time limit. It indicates the component did not receive a result within its budget; a timeout alone does not prove the request failed to reach the server or that work was not executed.

Distinguish these boundaries:

1. **Client deadline:** when the client stops waiting for a result. Afterward, users may see an error even as the server continues processing.
2. **Gateway timeout:** the gateway stops waiting on upstream or cannot complete the exchange within its budget.
3. **Application timeout:** the application or a dependency library halts the operation due to elapsed time.
4. **Dependency timeout:** a database query, RPC, or external service call fails to finish on time.

Timeouts should fit an intentional time budget. Inner-layer deadlines must align with outer-layer deadlines so the application has time to return controlled errors. If the gateway waits longer than the client, the client may give up first while the gateway and server continue consuming resources. If every layer retries independently without a shared budget, load can surge right when dependencies weaken.

Example status codes requiring contextual interpretation:

- **408 Request Timeout** typically indicates the server or HTTP component did not receive the complete request within its timeout.
- **504 Gateway Timeout** typically indicates the gateway did not receive a timely response from upstream.
- **499 Client Closed Request** is a code commonly seen in some Nginx configurations when the client closes the connection before the response finishes; it is not a standard status code used by all servers.
- **502 Bad Gateway** can occur when the gateway receives an invalid upstream response or hits an upstream connection error.

You cannot pinpoint failure location from a single status code. Inspect which component emitted it, whether the request was forwarded, upstream duration, and client-side events.

If a client times out after the server wrote data but before receiving the response, the client's view of business outcome is undetermined. Retrying can create a second transaction if writes are not idempotent. For critical operations, support status lookups by `operation_id` or idempotency key and check transaction state before retrying.

## 4. Placing Measurement Points at Every Boundary

To detect missing requests, every layer must emit reconcilable events. Not every system needs every metric type, yet measurement points must answer how far requests progressed and why no final outcome appeared.

| Measurement Layer | Events to Record | Questions Answered |
| --- | --- | --- |
| Client or SDK | Operation start, attempt start, response receipt, timeout, DNS/connect/TLS error, cancellation, retry | What action did the user try and what outcome did the client observe? |
| Gateway or load balancer | Request received, rejected, forwarded, upstream timeout, client disconnect, status code, upstream time | Did the request reach the system edge and how did the gateway handle it? |
| Application middleware | Request start, auth, routing, completion, exception, cancellation | Did the request enter the application and via which exit path? |
| Business service | Business outcome, commit/rollback, idempotency state, transaction ID | Did the operation mutate data? |
| Downstream dependency | Query duration, timeout, connection error, retry, commit outcome | Did the failure originate in the database, queue, or external service? |

On the client, record cases where no HTTP response arrives. A counter incremented only on response receipt misses DNS, connect timeout, TLS, and pre-status failures. Classify attempt outcomes into mutually exclusive terminal groups:

- **success:** received a response meeting success criteria.
- **http_error:** received an HTTP response that failed business or service criteria.
- **dns_error, connect_error, tls_error:** connection establishment errors.
- **timeout:** client deadline expired before receiving a result.
- **cancelled:** operation cancelled; record reason if known.
- **unknown:** client lost ability to determine outcome, such as abrupt process crash.

At the gateway and application, emit events on both success and error branches. Logging only at the end of the happy path lets exceptions, cancellations, and timeouts vanish from counts. Middleware should capture start and final outcomes in constructs guaranteed to run on normal exit paths; hard process kills must still be detected via in-flight counts and `attempt_id` reconciliation.

For asynchronous jobs, separate when the API accepts the request from when workers finish the task. Track enqueue, dequeue, processing, retries, dead-letter, and completion. An HTTP 202 confirms contract acceptance only; it does not prove background execution succeeded.

## 5. Matching Events and Reconciling Request Counts

Reconciliation must use one request definition and a time window accounting for late arrivals. Before comparing, align on handling retries, duplicates, in-flight requests, log ingestion lag, and deployment regions.

For each `attempt_id`, track these stages:

1. Client starts attempt.
2. Gateway receives attempt.
3. Gateway forwards attempt.
4. Application starts processing.
5. Application or business service records outcome.
6. Client receives response or ends with timeout, connection error, cancellation, or unknown status.

After waiting out allowable telemetry lag, compare ID sets across stages:

- **Present at client, missing at gateway:** likely pre-gateway failure, request never reached the edge, or gateway logs dropped.
- **Present at gateway, missing at application:** likely gateway rejection, routing failure, upstream connection failure, or missing application instrumentation.
- **Started at application, missing final outcome:** likely still running, process killed, request cancelled, or exit path lacks telemetry.
- **Completed at application, missing response at client:** likely lost response, client timed out before receipt, or missing client telemetry.
- **Multiple attempts per `operation_id`:** distinguish valid retries, duplicate requests, or repeated writes.

Basic calculations:

**Gateway gap** = unique `attempt_id`s started on client but not found at gateway after the reconciliation wait window.

**Application gap** = attempts forwarded by gateway lacking an application start event, excluding gateway rejections and upstream connection failures.

**Requests lacking final outcome** = attempts that started processing without a completion event past the reconciliation deadline.

Gaps are investigation signals, not automatic proof of network drops. For instance, client attempts missing from gateway logs could mean requests never arrived or that the gateway log pipeline itself dropped events. Cross-check load balancer counters, network logs, collector health, and overall test results before classifying.

Never sum total requests across layers when counting definitions differ. The gateway may count retries individually, the application may log once per forwarded request, and the user SLI may count logical operations. Join by ID and state counting units explicitly.

## 6. Designing SLIs That Do Not Miss Client-Side Errors

SLIs must reflect service objectives. When the objective is user experience, client-side measurement must usually be included because only the client knows whether users received results within deadline. Measuring only server-side 2xx rates misses pre-gateway failures and response-path timeouts.

One logical-operation SLI definition:

**Timely operation success rate** = valid logical operations receiving successful outcomes before deadline / total valid logical operations started.

Under this definition, client timeouts are not timely successes even if the server finishes late. DNS, connect, and TLS errors also count as failures if they block completion. Business errors returned as HTTP 4xx may represent valid API contract enforcement or service defects; classify per specific goal rather than assuming all 4xx are client mistakes.

Denominator selection principles:

- Count logical operations for user outcomes; count attempts separately to assess network load, retries, and fault tolerance.
- Explicitly define valid operations, user-initiated cancellations, and out-of-scope exclusions.
- Do not strip timeouts or connection errors from denominators merely because servers never logged the request.
- Do not immediately mark in-progress operations past deadline as failed without checking pending states and finalizing after an appropriate window.
- Define handling for undetermined outcomes, late arrivals, and retries so one operation is not double-counted.

Maintain supporting SLIs: attempt arrival ratio at gateway, gateway forwarding success ratio, application completion ratio, per-hop timeout rates, and p50/p95/p99 latency. These diagnose root causes while logical-operation SLIs evaluate end-to-end experience.

## 7. Distinguishing Missing Requests from Missing Telemetry

A trace missing from an observability UI does not prove a request was lost. Tracing systems commonly sample to control costs. Traces may be dropped probabilistically, by rules, or because collectors missed spans. Therefore:

- Do not use displayed trace counts as the primary SLI denominator.
- Use metric counters updated at appropriate boundaries to count requests and outcomes; understand sampling or loss behavior in metric pipelines.
- Use traces to inspect execution paths of sampled requests, not as a complete ledger of all requests.
- Monitor dropped spans, telemetry queues, export errors, drop rates, and collector health.
- Use trace exemplars or linked IDs from metrics to open representative traces without storing every trace.

Logs can also drop when buffers fill, processes crash, networks to log collectors break, or sampling policies drop events. For reconciliation-critical events, use appropriate delivery reliability, bounded buffers, drop alerts, and independent pipeline health metrics.

Clocks across systems can skew. Use UTC timestamps for cross-machine comparisons and monotonic clocks for in-process durations. When reconciling by time, account for clock skew, log transit lag, and late-data windows; do not conclude a request was lost merely because its event has not appeared yet.

## 8. Test Scenarios to Reproduce Vanishing Requests

Execute in controlled test environments using test data and bounded blast radius. Each scenario must state its hypothesis, fault injection point, sample IDs, expected per-layer outcomes, and stop conditions.

| Scenario | How to Reproduce | Evidence to Reconcile |
| --- | --- | --- |
| DNS or connection failure | Break DNS resolution or refuse connections to gateway | Client records DNS/connect error; gateway has no matching attempt; client error metrics rise |
| Packet loss or network delay | Inject latency, packet loss, or connection resets in test environment | Client times out; gateway sees none, partial, or full request; reconcile `attempt_id` and timestamps |
| Client timeout shorter than processing | Set short client deadline with slower backend work | Client logs timeout; server may finish late; check data, `operation_id`, and retry behavior |
| Response lost after processing | Let application finish but sever connection on return path | Application records final outcome; client sees no response; retries do not duplicate business effects |
| Client closes connection mid-flight | Cancel request during upload or while awaiting response | Client logs cancellation; gateway logs disconnect if supported; app logs cancellation or continues per design |
| Gateway timeout or upstream error | Slow down or break connectivity to upstream in test env | Gateway logs code and upstream duration; verify whether request entered app |
| Retry after timeout | Have client retry same logical operation after ambiguous first attempt | Attempts carry distinct IDs, constant `operation_id`; verify idempotency and actual transaction count |
| Telemetry loss | Disrupt collector or overload telemetry ingestion | Requests still process; collector drop and queue metrics expose observability gaps |

A test passes only when the system classifies outcomes at each boundary, SLIs accurately reflect user errors as defined, and zero uncontracted duplicate writes occur. When deliberately dropping telemetry, verify the system detects degraded observability coverage; never interpret missing data as zero error rate.

## 9. Reconciliation Example from a Test Run

Suppose the client executes 1,000 attempts. The SDK records:

| Client-Side Outcome | Attempts |
| --- | ---: |
| Received success response | 960 |
| Received application error response | 15 |
| Exceeded deadline and timed out | 10 |
| DNS/connect/TLS error before gateway | 8 |
| User voluntarily cancelled before sending | 7 |
| **Total** | **1,000** |

The gateway records 985 attempts: 960 success responses, 15 error responses, and 10 ending in timeout or client disconnect. Among the 10 timed-out attempts, application reconciliation shows 6 finished past deadline; 4 lack any application start event. Thus:

- 15 attempts have no gateway record matching client records: 8 connection setup failures and 7 pre-send user cancellations.
- 4 attempts were received by the gateway without application start events; investigate routing, upstream connectivity, or telemetry completeness.
- 6 backend operations completed late after client timeout. They count as successes in an appropriate backend metric, yet remain timely-completion failures from the user perspective.

If the SLI definition excludes the 7 pre-send user cancellations, the denominator is 993 operations. Only 960 succeeded on time, yielding ~96.68% success. If the SLO contract includes those cancellations in scope, the denominator is 1,000 and success is 96%. Either formula can be valid if defined upfront; what is invalid is silently dropping the 10 timeouts or 8 connection errors simply because they never appeared as application requests.

This example also shows you must not count the six late-completing backend operations as six successful user operations. Inspect written data, provide status lookup mechanisms, and ensure retries sharing `operation_id` do not create duplicate transactions.

## 10. Common Measurement Design Errors

- Counting only application HTTP 2xx responses, missing pre-gateway errors and lost responses.
- Counting only completed requests, causing hung requests or missing completion events to vanish from denominators.
- Merging client timeouts, gateway timeouts, and dependency timeouts into one label, obscuring which boundary failed.
- Treating all HTTP 4xx responses as client faults even when some represent valid business outcomes or service defects.
- Assuming all timeouts mean the server never executed, triggering retries that duplicate writes or corrupt state.
- Counting retries as new logical operations, distorting rates and traffic volume.
- Using sampled traces as a complete request counter.
- Ignoring in-flight requests, late events, clock skew, and failures in the telemetry pipeline itself.
- Using high-cardinality metric labels like `request_id`, `user_id`, or full URLs, inflating costs and risking metric system overload.

When discrepancies appear between client and server, inspect definitions and measurement points first, then join by ID and analyze missing cases. Conclude root causes only with evidence from the relevant layers.

## 11. Measurement Completeness Verification Checklist

- [ ] Logical operations, requests, and attempts are separated; retries carry distinct IDs.
- [ ] Clients record HTTP responses as well as DNS, connect, TLS, timeout, and cancellation errors.
- [ ] Gateways record received, rejected, forwarded, upstream timeout, and client disconnect events.
- [ ] Applications emit start and end events across success, error, and cancellation paths.
- [ ] `operation_id`, `attempt_id`, and trace context propagate across layers under consistent conventions.
- [ ] Timeouts are measured per boundary; late backend completions are separated from timely user outcomes.
- [ ] ID sets are reconciled after telemetry lag windows; requests lacking final outcomes are tracked separately.
- [ ] SLIs specify denominators, valid operations, and handling of cancellations, timeouts, retries, and unknown outcomes.
- [ ] Trace sampling and log/metric drops are monitored separately; traces are not used as full counters.
- [ ] Failure scenarios verify both missing-request detection and business data correctness after retries.

Reliability measurement is trustworthy only when it accounts for operations that produce no server-side response. Combining events from clients, gateways, and applications, uniquely identifying attempts, reconciling gaps, and defining SLIs around user outcomes uncovers hidden timeouts and client errors while providing clear evidence to investigate and improve resilience.
