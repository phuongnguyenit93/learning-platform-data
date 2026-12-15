# Provider dependency monitoring — Monitoring provider dependencies in account recovery

Account recovery flows can depend on email, SMS, identity verification, risk evaluation, key management, or session revocation services. The recovery API may still respond quickly while SMS messages fail to arrive, verification dossiers stall, or session revocation requests back up.

**Provider dependency monitoring is observing each dependency from the consumer system's side, linking technical health to recovery impact, and providing enough evidence for incident response.** A green status page or an HTTP 200 is not enough to prove users can recover accounts safely.

This lesson describes an illustrative design. Metric names, error categories, thresholds, and queries below must be adapted to each provider contract, traffic profile, and operation time budget.

## 1. Start from a dependency map and failure consequences

Do not merely list provider names. Know which dependency sits on which execution path, at which step, and with what impact.

| Dependency | Related recovery operations | When the dependency fails |
| --- | --- | --- |
| Email | Sending links and security alerts | Users do not receive notifications or receive them too late |
| SMS | Sending codes or receiving delivery reports | Codes arrive expired; resend requests spike |
| Identity verification | Submitting dossiers, fetching verification results | Workflows stall or outcomes stay unknown |
| Risk engine | Evaluating anomalous requests | Missing inputs for risk decisions |
| Key store / KMS | Protecting or reading required recovery data | Required cryptographic operations cannot run |
| Session system | Revoking sessions after credential change | Old sessions may remain unrevoked contrary to policy |
| Directory / identity service | Reading or writing account state | Recovery changes are not applied consistently |

For each operation, document:

- Integration owner and incident responder.
- Configured endpoint or route, deployment region, and service account.
- Required permissions, quotas, certificates, and sender configurations.
- Timeouts, retries, idempotency mechanisms, and indeterminate outcome types.
- Callbacks, polling, or asynchronous reconciliation sources.
- Fallback behavior when the dependency is unavailable.
- Security constraints when rerouting or switching providers.

Two different commercial names do not guarantee two independent paths. They may share underlying network infrastructure, an SMS aggregator, or a cloud region. The dependency map must highlight critical shared points of failure.

## 2. Monitor three outcome layers

### 2.1. Connectivity layer

Can the system actually place calls from the running environment?

For example:

```text
DNS resolution
→ TCP connection
→ TLS handshake
→ send request
→ receive response
```

DNS failures, blocked egress, exhausted connection pools, and invalid certificates can make a dependency unusable even while the provider operates normally.

### 2.2. API or protocol layer

What result did the provider return for the operation?

Distinguish request acceptance, rate limiting, invalid credentials, invalid payloads, exhausted quota, and transient errors. HTTP status is only one input; some APIs embed business errors inside HTTP-level success responses.

### 2.3. Business outcome layer

What state has the recovery-required work actually reached?

```text
Email send: provider accepted → recipient mail server accepted → user consumes token
Verification: dossier received → processing finished → result applied
Revocation: request accepted → sessions actually invalidated per system model
```

In Amazon SES, a `Send` event indicates the send call succeeded and the service will attempt delivery; `Delivery` indicates the message was delivered to the recipient's mail server. These are distinct milestones, and `Delivery` still does not prove the user read the email or controls the account. [Amazon SES: Event publishing terminology](https://docs.aws.amazon.com/ses/latest/dg/monitor-using-event-publishing.html)

Dashboards must keep these layers separate to avoid turning "job accepted" into "recovery completed."

## 3. Define success per operation

A verification rejection can be a valid provider response. It is not automatically an availability failure.

| Observed outcome | Interpretation to check |
| --- | --- |
| Risk engine returns valid DENY decision | Technical call succeeded; request denied by business rules |
| Verification provider returns dossier failed | Business outcome received; no evidence of provider outage |
| API returns invalid credentials | Integration unusable; requires credential/permission fix |
| Provider returns rate limited | May exceed quota or burst limit; analyze load and contract |
| HTTP 200 missing required fields | Protocol/schema error or contract change |
| Client timeout after sending request | May be unknown whether provider applied side effect |
| No callback after expected window | Work outcome unknown; or callback pipeline is failing |
| Session revoke receives ACCEPTED | Insufficient to conclude all sessions are revoked |

An illustrative taxonomy:

```text
accepted
business_denied
invalid_request
auth_error
rate_limited
quota_exhausted
unavailable
network_error
timeout
protocol_error
cancelled
```

Each attempt has a final outcome per the measurement layer's definition. If a response carries rich details, keep extra diagnostic data in bounded logs rather than exploding label cardinality.

Error categories help route to the right owner. They do not excuse impact: credential errors from internal misconfiguration can still break an entire recovery path.

## 4. Distinguish logical calls from physical attempts

One SMS send request may trigger three HTTP calls via SDK auto-retries. Measuring only the final outcome can show high success on the dashboard while quota and costs surge.

```text
Logical request L1
    attempt A1: timeout
    attempt A2: unavailable
    attempt A3: accepted
```

Know what your instrumentation layer observes:

- **Logical operation**: from when the adapter accepts the work until returning a final outcome.
- **Physical attempt**: each individual request transmission to the dependency.
- **Workflow outcome**: final outcome of the associated recovery step.

If an SDK hides retries internally, a span wrapping the SDK method reflects only the SDK's logical operation. Do not call it "all network attempts" without measurements at the corresponding boundary.

Also avoid double-counting a single send through both automatic HTTP instrumentation and a custom wrapper, then summing both sources as the same attempt set.

Retry amplification can be tracked as:

```text
physical attempts / logical operations
```

Both sets must share the same operation scope and compatible windows. Work spanning window boundaries can skew ratios in short windows; check cohorts or longer trends when needed.

## 5. Minimum metric set with clear semantics

The names below are custom example metrics, not mandatory standard names of a library.

| Metric | Type | Meaning |
| --- | --- | --- |
| recovery_provider_attempts_total | Counter | Finished attempts, classified by result |
| recovery_provider_request_duration_seconds | Histogram | Observed attempt duration in seconds |
| recovery_provider_operations_total | Counter | Finished logical operations |
| recovery_provider_in_flight | Gauge | Calls currently executing at measurement point |
| recovery_provider_blocked_total | Counter | Work blocked before calling due to circuit/bulkhead |
| recovery_provider_pending | Gauge | Work awaiting outcome per durable catalog |
| recovery_provider_oldest_pending_age_seconds | Gauge | Age of the oldest unfinished job |
| recovery_provider_callbacks_total | Counter | Callbacks received and processed by outcome type |
| recovery_provider_reconciliation_total | Counter | Reconciliation results for unknown-outcome operations |

Histograms must include both successes and failures per the measurement definition, not only successful calls. Excluding timeouts from histograms makes latency look better right when a dependency degrades.

OpenTelemetry defines `http.client.request.duration` as a histogram of HTTP client request duration in seconds; attributes like `error.type` classify errors where appropriate. When combining standard telemetry with business metrics, reconcile scopes and units rather than assuming they are identical. [OpenTelemetry: HTTP metrics](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/)

Labels can use a bounded set:

```text
environment
region
provider
provider_route
operation
result
```

In this article, `region` is the caller's execution region; destination region can be represented in the configured route. Do not mix these two concepts on the same chart.

Never use email, phone number, account ID, token, provider message ID, or full URL as metric labels. For multi-tenant systems, use controlled analytics mechanisms rather than adding every tenant ID to all time series.

## 6. Measure wait, call, and completion times accurately

A fast provider call does not mean the recovery code arrived on time.

```text
t0: notification enqueued
t1: worker picks up job
t2: provider call starts
t3: provider responds accepted
t4: system receives delivery outcome
```

Each interval answers a different question:

| Interval | Meaning |
| --- | --- |
| t1 − t0 | Queue wait time |
| t2 − t1 | Preparation, resource acquisition, or pre-call checks |
| t3 − t2 | Client-observed call duration |
| t3 − t0 | Latency from enqueue to provider acceptance |
| t4 − t3 | Outcome observation lag, potentially including processing and callback transit |

Do not call `t4 − t3` "time to reach user" when the data source only indicates when a callback reached your system.

In-process latency measurements should use an appropriate monotonic clock. When comparing timestamps across systems, account for clock skew, timestamp semantics, and ingestion lag.

For tokens expiring after a fixed duration, monitor remaining lifetime at send time. If queuing already consumed most of the window, a fast provider recovery will not make stale emails useful. Workers must enforce challenge state and generation rather than extending token lifetimes to boost success metrics.

## 7. Example Prometheus queries

The following queries assume metrics are implemented as described with corresponding labels. These are examples for reading metrics, not complete alert configurations.

### 7.1. Timeout, network, and unavailability error ratio per attempt

```promql
sum by (provider, operation, region) (
  rate(recovery_provider_attempts_total{
    environment="production",
    result=~"timeout|network_error|unavailable"
  }[5m])
)
/
sum by (provider, operation, region) (
  rate(recovery_provider_attempts_total{
    environment="production"
  }[5m])
)
```

This ratio intentionally excludes `business_denied`, `auth_error`, and `rate_limited` from the numerator. Those groups need separate charts and can still disrupt recovery.

The denominator is finished attempts, not unique users or recovery requests. This is not yet the end-to-end flow success SLI.

Handle series initialization, zero denominators, and missing data in dashboard design. "No traffic," "no series," and "0% errors" are three distinct states. Never fill missing-data gaps with success values.

### 7.2. p95 latency with a classic histogram

```promql
histogram_quantile(
  0.95,
  sum by (provider, operation, region, le) (
    rate(recovery_provider_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
```

With classic histograms, preserve the `le` label when aggregating buckets. Quantiles are estimated from buckets, so select buckets covering the target latency range. Do not average per-instance p95s and treat that as an aggregate p95. [Prometheus: Histograms and summaries](https://prometheus.io/docs/practices/histograms/)

Charts must show sample counts. A quantile computed from a few calls lacks the stability of one from thousands of calls.

### 7.3. Observing circuit breakers and pending work

When a circuit opens, actual call volume can drop sharply. Hence a declining HTTP error rate is not sufficient proof of recovery.

Monitor in parallel:

```text
blocked due to circuit_open
unfinished logical operations
oldest pending age
traffic shifted to alternate route
probe or half-open outcomes per policy
```

Pending gauges need clear data ownership. Never sum multiple copies of the same catalog scan as though they were distinct jobs.

## 8. Monitor asynchronous outcomes by cohort

Do not divide delivery callbacks received in the current minute by requests sent in the same minute and call it the delivery success rate.

For example, delayed callbacks from the previous hour can push the ratio over 100%, while newly sent batches lacking time for outcomes to arrive can be misread as failures.

One approach is cohort tracking:

```text
Cohort: logical notifications accepted within a defined interval
After the specified observation window:
    delivered per provider definition
    failed per provider definition
    no outcome yet / unknown
```

Define:

- Whether the unit is a logical notification or individual recipient; a batch request may target multiple destinations.
- Which callbacks constitute terminal outcomes.
- Observation wait time before evaluating a cohort.
- Callback deduplication and out-of-order event handling.
- Reconciliation when no callback arrives.
- Which outcomes the provider is actually capable of confirming.

For SMS, delivery receipt semantics can vary across routes and carriers. Never infer from a `"delivered"` status that the user read the OTP or holds authority over the account.

For identity verification, track pending dossier age, polling error rate, and callback lag. A high HTTP 200 API rate can coexist with thousands of dossiers stuck without state transitions.

## 9. Measure quota, credentials, and local bottlenecks

A dependency can become unusable for reasons invisible in published availability.

| Signal group | Examples to watch | Isolation direction |
| --- | --- | --- |
| Credentials / permissions | `auth_error` spike after deploy or rotation | Secret version, permission scope, service account |
| Quota | Volume or rate limits nearing exhaustion | Legitimate load, retries, abuse, and quotas |
| Sender / route | Errors isolated to one sender or route | Configuration, registration, provider policy |
| Network | DNS, TLS, connect timeouts | Resolver, certificates, egress, proxy |
| Caller resources | Pool wait, busy threads, rising in-flight | Connection pool, bulkhead, worker capacity |
| Protocol | `protocol_error` after version upgrade | Schema, SDK version, response mapping |
| Callbacks | Sparse arrivals, signature verification errors, backlog growth | Endpoint, webhook secret, ingest pipeline |

Never place API keys, secrets, or certificate private keys into logs for diagnostics. You may use internally approved configuration version identifiers.

Quota metrics have their own reporting lag or account scope. If one provider account serves multiple products, remaining quota depends on more than the recovery module. Know shared consumers before blaming one flow.

## 10. Traces and logs sufficient for reconciliation without exposing recovery authority

Traces connect recovery steps, asynchronous work, and dependency calls. For queued jobs, use propagation or links suited to the tracing model instead of keeping an HTTP request open for hours.

An illustrative call-completion log:

```json
{
  "event": "recovery.provider_call.completed",
  "provider": "sms_primary",
  "provider_route": "route_a",
  "operation": "send_otp",
  "result": "timeout",
  "timeout_phase": "response",
  "duration_ms": 1450,
  "attempt_no": 2,
  "outcome_known": false,
  "notification_ref": "notification-217",
  "trace_ref": "trace-example-42",
  "config_version": "provider-config-12"
}
```

Identifiers are illustrative. `outcome_known=false` indicates external side effects are uncertain, not that the OTP was not sent.

Data selection principles:

- Never log tokens, OTPs, document images, authorization headers, or intact recovery URLs.
- Never automatically capture provider request/response bodies if they contain sensitive data.
- Keep only normalized error codes; raw error messages may contain recipients or inputs.
- Reconciliation identifiers belong only in log/trace stores with appropriate access controls and retention.
- Never send baggage containing identities or recovery state externally without control.
- Govern automatic instrumentation, exporters, and storage alike; redacting in one layer does not protect copies already recorded in another.

Traces are usually sampled, so span counts are not total call counts by default. Aggregate metrics must be collected at appropriate boundaries if used for ratios.

## 11. Combine real traffic, probes, and published status

Three observation sources complement one another:

| Source | Strengths | Limitations |
| --- | --- | --- |
| Live application calls | Reflects active credentials, routes, network, and real load | Sparse data during low traffic or open circuits |
| Controlled probes / synthetics | Detects failures without real traffic | May bypass full delivery paths and production quotas |
| Provider status page or advisories | Adds context for declared incidents | Does not prove your own integration works |

Probes need clear boundaries: DNS/TLS checks, low-side-effect APIs, or synthetic workflows with dedicated accounts and destinations.

Never send OTPs to real user phone numbers just to test the system. If a probe must trigger sends, cap cost, frequency, and payload, and use separately managed destinations. Sandboxes do not guarantee full simulation of production delivery paths.

Avoid probes that trigger MFA replacement, real session revocation, or out-of-band recovery proof issuance. Monitoring mechanisms must never create shortcuts to modify accounts.

Monitor the telemetry pipeline's own health: scrape/exporter errors, stale data, and collector backlogs. If metrics drop out, dashboards must show an unknown state rather than continuing to display healthy status from old samples.

## 12. Alerts must tie to impact and actionability

A good alert answers:

```text
Which route is affecting which operation?
In which environment/region?
Since when, and affecting how much traffic?
Which users or recovery steps are impacted in aggregate?
What must the owner check and do next?
```

Alert groups may include:

- Sustained rise in connectivity/timeout errors on a route.
- Spikes in `auth_error` following configuration changes.
- Rising rate limits alongside retry amplification and falling quota.
- Pending counts or job ages exceeding allowed budgets.
- Interrupted callback outcomes even as APIs keep accepting jobs.
- Rising rate of notifications expiring before send.
- Session revocation requests failing to reach completion per the defined model.
- Telemetry stopping updates.

Thresholds like "over 5% errors across multiple windows with at least 100 attempts" are merely examples of combining ratios and sample counts. Do not apply them identically to every provider. Even one auth error on a low-traffic route may require immediate action.

Dependency SLOs and recovery SLOs have different denominators. Monitor both primary routes and user outcomes: failover may keep recovery running while the primary route remains broken and redundancy is degraded.

When multiple alerts reflect a single outage, group by provider/route/operation and region appropriately. Do not send separate operational alerts per account or per OTP.

## 13. Observe retries, timeouts, and circuit breakers

Retries help overcome transient failures, yet can overload an already strained dependency. Timeouts also do not prove external side effects did not occur. AWS describes using timeouts, backoff, and jitter alongside idempotency considerations to mitigate these effects. [AWS: Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)

Signals to view side by side:

```text
logical operations
physical attempts
retry delay
in-flight
pool waiting
timeout by phase
circuit state / blocked operations
pending age
unknown outcomes
```

If retries climb without improving completed operations, recovery mechanisms may be burning extra quota without delivering value.

Set an overall budget for the operation, not just per-attempt timeouts. Account for queue wait, backoff, and challenge lifetime. Multi-layer retries can amplify call counts; know what both SDKs and application code do.

When a circuit opens, the system must still track affected work and next steps. Never drop pending work just to lower error charts. Upon recovery, drain backlogs in a controlled manner, preserve idempotency, and discard recovery evidence no longer valid under policy.

## 14. Handle incidents without lowering verification requirements

An illustrative runbook:

1. Identify affected operation, route, region, and start time from caller-side metrics.
2. Verify telemetry completeness; compare attempts, logical outcomes, and pending work.
3. Compare recent configuration, credential, network, quota, and callback pipeline changes.
4. Gather error codes and minimal reconciliation references inside protected stores.
5. Cross-check provider information sources; do not hastily blame every timeout on a global outage.
6. Apply pre-defined mitigations: load shedding, bounded retries, valid route failover, or pausing the dependent step.
7. Monitor backlogs, unknown outcomes, and impact once the route begins recovering.

Security boundaries to uphold:

- An unavailable risk engine does not automatically turn risk decisions into `ALLOW`.
- A failing identity verification service does not permit marking dossiers verified.
- Slow email does not permit accepting expired tokens.
- Failing SMS does not permit switching to an untrusted phone number merely because the requester supplied it.
- Incomplete session revocation must not be recorded as full session invalidation.
- A failover provider must meet the operation's data and verification-level policies.

Alternative recovery methods may be used only if already permitted by policy and the user satisfies the corresponding evidence. Provider status is never proof of identity.

For timed-out sends with unknown outcomes, switching providers or routes can cause duplicate sends. Runbooks must state that boundary and reconciliation mechanism rather than regenerating idempotency keys to hide old attempts.

## 15. Integrated analysis scenario

Suppose a dashboard reports:

```text
Recovery API: still responding fast
SMS provider accepted: no clear drop
physical attempts / logical operations: rising
queue oldest age: rising
callback completion: falling
timeouts in one caller region: rising
```

There is insufficient evidence to conclude the provider is globally down.

An analysis guide:

| Additional observation | Hypothesis strengthened |
| --- | --- |
| Connect timeouts in only one caller region | Regional egress, DNS, or network path issue |
| All regions report `rate_limited`, quota nearly exhausted | Shared quota exhaustion or retry overload |
| Sends succeed, yet callback endpoint returns errors | Outcomes stuck in callback pipeline |
| Errors started right after secret rotation | Wrong credentials/permissions or config rollout issue |
| Poor delivery restricted to one SMS route | Carrier/route outage or route misconfiguration |
| Open circuit reduces attempts while pending keeps rising | Dependency still unhealthy despite lower HTTP error rate |

If a code expires in 10 minutes and queuing, processing, and transport consume most of that window, recovery experience still degrades even if the provider request eventually succeeds. Evaluate remaining lifetime per policy rather than extending token lifetimes to shrink expiration counts.

After remediation, verify all three layers: stable connectivity, usable API, and proper processing of backlogged business work. `UNKNOWN` outcomes must be reconciled separately.

## 16. Measurements that easily lead to false conclusions

| Measurement practice | What may be hidden |
| --- | --- |
| Looking only at HTTP 200 | Business errors, schema failures, and unfinished async work |
| Measuring only success latency | Timeouts and cancelled calls |
| Looking only at system-wide averages | Regional/route failures and tail latency |
| Averaging per-instance p95s | Fails to yield a meaningful aggregate p95 |
| Treating every SDK call as all physical attempts | Hidden retries and true cost |
| Dividing this minute's callbacks by this minute's requests | Skew from latency and mismatched cohorts |
| Treating missing metrics as zero errors | Telemetry loss or zero traffic |
| Relying solely on provider status page | Credential, quota, network, or private integration issues |
| Treating successful failover as primary route health | Lost redundancy and lingering impact |
| Treating `delivered` as identity proof | Bypassing recovery evidence verification |
| Putting account ID/token into labels | Data leakage and time-series explosion |

Dependency monitoring is valuable when it clarifies what the system knows, what remains unknown, and which recovery steps are impacted. Telemetry must drive controlled actions while preserving the verification boundaries, evidence lifetimes, and session states required by the recovery flow.
