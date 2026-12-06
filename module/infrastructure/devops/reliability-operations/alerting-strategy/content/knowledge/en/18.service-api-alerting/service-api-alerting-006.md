# Distinguishing Overload, Rate Limiting, and Intentional Rejection

In the **Services and APIs** chapter of `DEVOPS_ALERTING_STRATEGY`, this lesson helps determine why an API fails to accept or complete a request, then translates that cause into actionable operational signals. The module's goal is to design alerts based on service health, SLOs, and user impact. Therefore, a failed HTTP response must be classified before alerting: the system may lack processing capacity, the client may have exhausted its quota, or the service may be intentionally rejecting a request by rule.

These three situations can produce the same status codes, yet require different remediation actions and alert recipients. Lumping them all together as "API failing" floods on-call with noisy alerts, risks raising quotas at the wrong time, or misses a policy bug wrongly blocking valid users.

## Learning Objectives

After this lesson, operators will be able to:

- Distinguish service-level overload, quota-based rate limiting, and rejections driven by business or protection rules.
- Use reason codes, impact scope, latency, queues, and saturation to identify root causes instead of guessing from HTTP status alone.
- Decide which cases affect SLIs/SLOs, and which require paging, ticketing, or monitoring only.
- Design metrics with stable cause labels, reduce noise via grouping and inhibition, and route to the right owning team.
- Use runbooks and staging tests to verify the entire pipeline from API response to on-call responder.

## 1. Three Outcome Categories to Distinguish

### Overload

Overload occurs when available processing capacity cannot keep up with incoming work volume or complexity. Causes can include traffic spikes, a slow query, exhausted connection pools, CPU or memory saturation, continuously growing queues, or a slow dependency. Overload does not necessarily mean entire servers are at 100% CPU: a thread pool, connection pool, or concurrency limit can saturate while CPU stays low.

Common accompanying signs:

- p95/p99 latency rises, and timeouts or 5xx errors increase across multiple clients or routes.
- Queue depth, queue wait time, in-flight requests, or active connections grow without returning to baseline.
- One or more resources approach limits: CPU, memory, workers, threads, connection pools, file descriptors, or dependency capacity.
- Client retries add effective traffic, making recovery harder.

Overload often manifests as `503 Service Unavailable`, `504 Gateway Timeout`, or network-layer timeouts. Some systems use `429` for admission control or load shedding. Hence, response codes alone are insufficient to conclude rate limiting; examine the rejection reason and health signals at that moment.

### Rate Limiting

Rate limiting controls the request count or resource consumption of an entity over a time window. The entity may be an API key, tenant, account, IP address, route, or service plan tier. Its purpose is enforcing published quotas, preserving fairness across customers, or preventing one client from monopolizing shared capacity.

For example, tenant A is allowed 100 requests per minute. When tenant A exceeds its quota, the gateway rejects excess requests while other tenants continue receiving normal service. This is correct policy behavior if quotas and accounting are configured accurately.

Rate limiters can use token buckets, fixed windows, sliding windows, or concurrency caps. Token buckets permit bounded bursts; fixed windows are prone to request spikes across window boundaries; sliding windows smooth accounting over time. During investigation, know the algorithm, quota scope, enforcement point, and reset timing.

The typical response is `429 Too Many Requests`, often with `Retry-After` or remaining/reset quota headers. Clients should honor wait times, use exponential backoff with jitter, and cap retries. Immediate or synchronized retries can add load and turn a normal quota event into an incident.

Rate limiting is a form of intentional technical rejection, yet it needs separate tracking because its causes, API contracts, and owning teams differ from business or security rejections.

### Intentional Rejection

This occurs when the service evaluates a request and decides not to execute it due to a specific rule or state. The decision may be completely valid and does not indicate insufficient capacity.

Examples:

- `400` or `422`: invalid input data or unsatisfied business preconditions.
- `401` or `403`: missing authentication, insufficient permissions, locked account, or security policy denial.
- `409`: state conflict, such as an order already processed.
- Rejections due to disabled features, maintenance windows, or a business rule disallowing the action.
- An open circuit breaker proactively rejecting dependency calls to prevent worsening degradation.

The last item deserves close attention: a circuit breaker or admission guard may return `503`, yet the rejection decision is intentional. The underlying cause may be an overloaded or unreachable dependency. Record `rejection_reason=circuit_open` and the affected dependency; do not classify every `503` as an internal processing failure in the receiving API itself.

Business, authentication, or validation rejections are usually normal behavior. They only become an operational issue when rates jump abnormally, policies are misconfigured, an authentication dependency fails, or valid users are blocked broadly.

## 2. Quick Comparison Table

| Criterion | Overload | Rate Limiting | Rule-Based Rejection |
|---|---|---|---|
| Triggering condition | Processing capacity or dependency cannot meet load | Entity exceeds configured quota or limit | Request violates rule, permission, or state |
| Typical scope | Multiple clients, routes, instances, or a shared dependency | One client, tenant, key, IP, or quota group | A request group matching a state or policy |
| Health signals | Latency, timeouts, queues, or saturation worsen | Service resources remain healthy; one quota is hit | Usually no saturation signals |
| Common HTTP codes | 503, 504, timeouts; sometimes 429 during load shedding | 429 | 400, 401, 403, 409, 422; possibly 503 for guardrails |
| First action | Shed load safely, locate bottleneck or dependency | Check quota, client, and retry policy | Inspect reason code, permissions, state, and rules |
| Typical owning team | Service owner or dependency owner | API gateway/platform team or quota owner | Business logic, identity, or security team by cause |

The "Common" entries are guidelines only. An API may use different HTTP codes per its contract, and one code can represent multiple causes. Systems must emit structured rejection reasons so responders can verify where and why the decision occurred.

## 3. Triage Workflow During Investigation

Follow this sequence to avoid jumping to conclusions from a single dashboard or status code:

1. **Read the reason code at the rejection point.** Check if the response body contains a stable error code, whether the gateway or application rejected it, and which component recorded the decision in traces/spans. Values may include `overload`, `rate_limit`, `business_rule`, `authentication`, `authorization`, `validation`, `circuit_open`, or `maintenance`.
2. **Determine the scope.** Do failures affect only one API key/tenant, one route, one region, one version, or multiple customers simultaneously? Isolation to one tenant points toward quota or policy; multiple tenants affected together points toward the service or a shared dependency.
3. **Cross-check service health.** Inspect p95/p99 latency, timeout/5xx rates, queue depth, queue wait, in-flight requests, CPU, memory, workers, and connection pools. No single metric suffices; look for signals changing together over time.
4. **Verify active policies.** Check applicable quotas, plan tiers, reset windows, account state, permissions, feature flags, and config versions. Compare against the API contract and recent deployments.
5. **Follow a sample request through logs and traces.** Use correlation IDs or trace IDs to see which gateway, limiter, application, and dependencies the request traversed. Never put tokens, credentials, or personal data in metric labels or unprotected logs.
6. **Separate root cause from impact.** A circuit breaker may intentionally reject requests because the payment service is overloaded. Record the guardrail as the immediate mechanism, dependency overload as the root cause, and affected user requests as the impact.

### Decision Tree

```mermaid
flowchart TD
    A[API rejects or fails to complete request] --> B{Reliable reason code present?}
    B -->|Yes| C{Is reason quota?}
    C -->|Yes| D[Rate limiting]
    C -->|No| E{Is reason rule, permission, or state?}
    E -->|Yes| F[Intentional rejection]
    E -->|No| G{Guardrail or circuit breaker?}
    G -->|Yes| H[Check dependency and guardrail open condition]
    G -->|No| I[Cross-check health and traces]
    B -->|No| I
    I --> J{Latency, queue, timeout, or saturation worsening?}
    J -->|Yes| K[Investigate overload or dependency]
    J -->|No| L[Check quota, rules, and config at rejection point]
    D --> M[Assess affected cohort and quota]
    F --> N[Assess false-rejection rate or policy changes]
    H --> O[Separate guardrail from root cause]
```

If reason codes are missing, treat the conclusion as provisional and add telemetry. Never rely on a single CPU threshold or status code to auto-classify all requests.

## 4. Designing Telemetry to Explain Decisions

### Standardizing Rejection Reasons

Every request should record a final outcome and queryable rejection reason. A minimal taxonomy:

| Field | Example Values | Meaning |
|---|---|---|
| `outcome` | `accepted`, `rejected`, `failed` | Processing result from the API's perspective |
| `rejection_reason` | `overload`, `rate_limit`, `business_rule`, `authorization`, `circuit_open` | Direct reason at the decision point |
| `enforcement_point` | `gateway`, `application`, `dependency_guard` | Component that enforced the decision |
| `slo_outcome` | `good`, `bad`, `excluded` | How the request counts under the SLI definition |
| `route` | `/v1/orders/{orderId}` | Route template, not a URL containing real IDs |

Use the same taxonomy across gateway, application, dashboards, and alerts. For instance, do not let the gateway log `quota_exceeded`, the app log `too_many`, and dashboards merge both into `server_error`; inconsistency skews ratios and complicates runbooks.

### Metrics, Logs, and Traces

An aggregate counter might look like:

```text
api_requests_total{
  service="orders-api",
  route="/v1/orders",
  outcome="rejected",
  rejection_reason="rate_limit",
  enforcement_point="gateway",
  region="ap-southeast-1"
}
```

This is a schema example; metric and label names must match your deployed system. Also collect request rate, latency histograms, timeouts, in-flight requests, queue depth/wait, resource saturation, circuit breaker state transitions, and dependency success rates.

In structured logs and traces, store attributes sufficient for debugging such as `rejection.reason`, `limit.name`, `limit.scope`, `retry_after`, `dependency.name`, `policy.version`, and correlation IDs. Only log customer identifiers where proper access controls and retention policies exist.

Never use `user_id`, API keys, request IDs, IP addresses, or tenant IDs as high-cardinality metric labels. Those values can spawn millions of time series and overload the monitoring system itself. Use bounded labels like service, environment, region, route template, status class, rejection reason, and plan tier; query access-controlled logs or analytics systems when investigating a specific tenant.

### PromQL Query Examples

The queries below illustrate reading metrics; replace metric and label names with your implemented schema.

Count overload rejection rate by service and region:

```promql
sum by (service, region) (
  rate(api_requests_total{rejection_reason="overload"}[5m])
)
```

Compute the ratio of rate-limited requests by route:

```promql
sum by (service, route) (
  rate(api_requests_total{rejection_reason="rate_limit"}[5m])
)
/
clamp_min(
  sum by (service, route) (rate(api_requests_total[5m])),
  1e-9
)
```

Measure bad-event ratio per SLI definition:

```promql
sum by (service, region) (
  rate(api_requests_total{slo_outcome="bad"}[5m])
)
/
clamp_min(
  sum by (service, region) (rate(api_requests_total[5m])),
  1e-9
)
```

Ratio queries are only valid when every request in the denominator is instrumented consistently. If requests are rejected by the gateway before reaching the app, ensure gateway metrics feed into the aggregated source; otherwise, dashboards may completely miss those rejected requests.

## 5. Linking Classification to SLIs, SLOs, and Impact

Define the SLI before setting alert thresholds. For an API, the SLI might measure the ratio of valid requests handled successfully within committed latency limits. Clearly describe "valid request," "accepted for processing," and which rejection types are excluded from the denominator.

- **Overload:** usually a bad event when requests within service commitment time out, fail, or are rejected for lack of capacity. When load shedding is active, user requests shed must count in the SLI per the service contract; protecting the system does not erase user impact.
- **Rate limiting:** if a client exceeded its published quota, 429 responses may be classified as `excluded` from the service availability SLO. Even so, track 429 rates separately by cohort and route. If wrong quotas apply, limits change unexpectedly, or valid customers are blocked, that may constitute a bad event.
- **Rule-based rejection:** invalid input, missing permissions, or business conflicts are usually not API availability errors. However, if a release causes all valid users to receive 403, or the identity provider fails to validate tokens, count and alert on that impact under the appropriate SLO.
- **Circuit breaker/maintenance:** determine whether rejected requests fall under service commitments while monitoring dependency health and fallback rates. Do not exclude all 503 responses from SLIs merely because a guardrail emitted them.

Avoid simplistic rules like "all 4xx are out of SLO" or "all 5xx are in SLO." Document classification criteria in the SLI spec, implement the exact same logic in telemetry, and verify with sample requests. If an API serves a quota-governed user journey, two metrics may be needed: service availability within committed bounds and overall completion rate for customer requests, including quota blocks.

## 6. Designing Actionable Alerts

### Overload Alerts

Prioritize alerting when users are impacted or the SLO error budget is burning rapidly. Combine signals:

- SLO burn rate elevated across short and long windows matching paging policy.
- Sustained increases in timeouts, errors, or overload rejections.
- Rising p95/p99 latency alongside queue depth, queue wait, or saturation.
- Multiple routes/tenants affected or a shared dependency degrading.

Saturation alone may serve as a low-severity early warning before user impact occurs. Once latency and errors rise with saturation, priority increases. Avoid paging just because CPU touches a number for a few seconds while the service still meets its SLO and queues are not growing.

### Rate-Limiting Alerts

Do not page for an individual tenant legitimately exceeding its quota per contract. Record it on dashboards, send quota usage notifications, or open customer-support tickets per product policy.

Alert when signs of operational misconfiguration appear, such as:

- Sudden 429 spikes across multiple tenants or plan tiers simultaneously.
- A config change unexpectedly shrinking quotas for valid customers.
- The gateway applying the wrong key, scope, reset window, or burst limit.
- Rising 429s while traffic stays within published quotas, or quota/reset headers disagreeing with policy.

Attach affected cohorts, routes, policy version, enforcement point, and 429 rate versus baseline. If only one tenant exceeds limits while others are healthy, route through quota/customer-support workflows instead of waking the entire service on-call rotation.

### Intentional Rejection Alerts

Break down by reason code. Baseline validation or business rejections usually belong on dashboards only. Rising 401s may indicate clients sending stale tokens; however, if valid clients fail en masse, check the identity provider, certificates, key rotation, or auth changes. Rising 403s after a policy update may indicate misconfigured permissions. Rising `circuit_open` rates require checking dependency health and fallback impact.

Alerts should state the specific condition requiring action—for example, "valid requests receiving 403 spiked across multiple tenants after new policy version," rather than "403s increased." If an event is security-related, route to the security team per incident procedures; do not bury security signals by lumping everything into availability alerts.

### Choosing Thresholds and Hold Durations

No single 429, CPU, or queue-depth threshold fits every API. Base thresholds on SLOs, baseline traffic, hourly variance, capacity headroom, published quotas, and recovery time. Use windows long enough to ignore transient noise yet fast enough to leave time to act. For SLO incidents, consider multi-window/multi-burn-rate alerts to detect severe incidents rapidly without paging on tiny spikes.

Each rule should have:

- Stable `service`, `environment`, `region`, `severity`, and `cause` values.
- Conditions and `for` durations validated against historical data or staging.
- Impact scope descriptions, relevant dashboards, and concrete runbooks.
- Clear owners or receiver routes; ticket and page thresholds distinctly separated.

## 7. Grouping, Inhibition, and Routing

### Grouping to Reduce Duplicate Notifications

Group alerts sharing a root cause at a sensible granularity, such as `alertname`, `service`, `environment`, and `region`. During overload, dozens of routes may simultaneously fire latency, timeout, and queue alerts. Grouping delivers one consolidated notification listing affected routes rather than separate alerts per request or tenant.

Never group by request ID, user ID, or API key. Only include `route` in the group key when routes genuinely have different owners or handling procedures; otherwise, a multi-route incident splits into too many groups.

### Inhibition to Suppress Duplicate Symptoms

Inhibition can suppress lower-level symptom alerts when a root-cause alert is already firing. For instance, when the payment dependency is confirmed unreachable, per-route timeout alerts calling payment can be inhibited to prevent duplicate notifications.

Keep user-impact or SLO burn alerts active if they provide independent information needed for decisions. Inhibition must never hide impact severity, and must enforce tight matching conditions such as identical service, environment, region, or dependency. After configuring, also test when the root-cause alert is not firing to confirm symptom alerts still deliver.

### Reference Routing Matrix

| Signal Type | Primary Recipient | Suggested Handling |
|---|---|---|
| Overload with SLO burn or broad impact | Service on-call; involve platform/dependency team when evidenced | Page |
| Rising saturation without user impact yet | Service or capacity owner | Ticket / low-severity alert |
| Normal per-contract 429 for one tenant | Dashboard / quota management or customer support workflow | Monitor, do not page |
| Abnormal 429 spike from policy/gateway | API gateway/platform team and policy owner | Page or ticket by impact scope |
| Abnormal business rejection spike | Business domain owner | Ticket or incident by impact |
| Widespread auth/authz failures | Identity team; engage security if risk indicators appear | Page per SLO or security workflow |
| Circuit breaker open due to dependency | Dependency owner and affected service owner | Page if impacting users/SLOs |

Team names and severities must map to your actual on-call roster. Alerts must reach people authorized to inspect quotas, update policies, restore dependencies, or scale capacity.

## 8. Investigation and Mitigation Runbook

When paged or alerted, on-call engineers can follow this sequence:

1. **Confirm impact:** check SLO burn, failed request counts, latency, routes, regions, tenant tiers, and start time. Identify affected customers on dashboards/logs with proper access controls.
2. **Classify the immediate cause:** inspect `rejection_reason`, `enforcement_point`, HTTP status, response headers, and sample traces. If reason codes are missing, note uncertainty and query deeper logs/traces.
3. **If overload:** inspect queues, workers, connection pools, CPU/memory, dependency latency, and retry rates. Identify the bottleneck before adding replicas or resources. Shed load using approved measures such as capping concurrency, pausing background jobs, shedding low-priority traffic, or rolling back load-inducing changes. Verify retries use backoff and jitter.
4. **If rate limiting:** verify quota, scope, window, burst, key mapping, and policy version. Compare request volume against published quotas. Adjust quotas only after verifying authorization and shared-capacity impact; ensure clear `Retry-After` headers and guide clients on fixing retry loops if needed.
5. **If rule-based rejection:** inspect policies/feature flags, account states, permissions, input payloads, and recent changes. For widespread auth failures, check identity providers, JWKS/key rotation, and clock sync. For circuit breakers, check dependency health, trip thresholds, probe counts, and closing criteria.
6. **Mitigate and verify:** apply the smallest reversible change; watch valid-request success rates, latency, and rejection rates per reason. Confirm SLO recovery without introducing risk to other tenants.
7. **Capture learnings:** document timeline, scope, root cause, rejection mechanism, changes made, and duration of user impact. Update runbooks or taxonomy if responders could not classify rapidly.

Do not raise quotas broadly just to make 429s drop; that can push the system into overload. Do not disable authentication, authorization, or circuit breakers to "clear errors" without understanding consequences. Do not infinitely retry a request rejected by quota or business rules.

## 9. Real-World Example: Order Creation API

Suppose `orders-api` receives `POST /v1/orders` through the API gateway and calls inventory and payment.

**Scenario A — one tenant exceeds quota:** tenant A sends 150 requests/minute against a 100 quota. The gateway returns 429 for excess requests with `Retry-After`; orders-api CPU, queues, and latency stay normal, and tenants B/C are unaffected. Classify as `rate_limit`, verify quota, and advise the client to throttle. Do not page on-call if this matches the contract.

**Scenario B — system overload:** a sales campaign drives a surge in legitimate traffic. The orders-api queue grows steadily, p99 jumps from 300 ms to 4 seconds, the inventory connection pool exhausts, and multiple tenants receive timeouts/503s. Classify as service/dependency overload; if SLO burn exceeds threshold, page the service owner and inventory/platform teams. Controlled load shedding, concurrency limits, or dependency recovery may be required.

**Scenario C — business-rule rejection:** an order was already created, so the API returns 409 to prevent duplicates. This is the right result; no page needed. However, if after a deploy 409s jump sharply because idempotency keys are miscomputed and users cannot complete orders, open a ticket/incident for the orders team with sample traces and deployment version.

**Scenario D — dependency guardrail:** slow payments trip the circuit breaker; orders-api fails fast with 503 for requests requiring payment. Classify the immediate mechanism as `circuit_open`, investigate payments as root cause, and measure affected orders. Route alerts to both payments and orders owners; keep SLO alerts active since the checkout journey is disrupted.

These examples show the same API can return 409, 429, or 503 with very different severity. Reason codes, scope, system health, and service contracts determine the right action.

## 10. Testing the Alerting Pipeline

Testing must verify more than metric math. It must prove a scenario produces accurate telemetry, SLI classification, alerts, grouping, recipients, and runbooks.

In staging or a bounded test environment:

1. Send valid requests within quota and confirm `outcome=accepted` and accurate SLI computation.
2. Exceed quota using a dedicated test key/tenant; confirm 429, `rate_limit` reason, accurate retry/quota headers, and no page fired under normal policy behavior.
3. Generate controlled load or simulate saturation in staging; verify queue/latency/overload metrics rise and overload alerts fire on schedule.
4. Send malformed, unauthorized, or conflicting requests; verify each reason code records accurately without getting lumped into overload.
5. Simulate an open circuit breaker; verify traces identify the dependency, alerts route to appropriate owners, and inhibition hides only duplicate symptoms.
6. Confirm notifications reach the right channel/on-call rotation with working dashboard/runbook links, can be acknowledged, and auto-resolve upon recovery.
7. Test negative cases: a single tenant exceeding quota does not page; a validation failure does not open an incident; symptom alerts still fire when the root-cause alert is inactive.

Never generate production overload purely to test alerts. If production verification is needed, use synthetic canaries or approved fault injection with narrow blast radius and automatic abort conditions. After changing thresholds, labels, grouping, or inhibition, re-run related cases to avoid silently breaking alerts.

## 11. Common Design Mistakes

- **Classifying by status code alone:** 429 can mean quota or load shedding; 503 can mean overload, maintenance, or circuit breaker. Add reason codes and enforcement points.
- **Paging on every 4xx/429:** creates noise from client mistakes or normal quota enforcement. Track rates by cohort and alert on policy errors or broad impact.
- **Excluding all 4xx from SLIs:** can hide widespread auth/authz failures or business regressions blocking valid users. Classify per contract and user journey.
- **Watching only CPU:** connection pools, queues, workers, or dependencies can saturate long before CPU. Monitor the actual bottlenecks along the request path.
- **Using tenant ID as a metric label:** cardinality explodes and can crash the metrics backend. Use plan tier or bounded groups; look up individual tenants in access-controlled logs.
- **Disabling rate limiters during 429 spikes:** can convert a quota issue into system-wide overload. Verify configuration, capacity, and scope before adjusting.
- **Inhibiting SLO alerts:** hides user impact once a root cause is detected. Only inhibit duplicate symptom alerts; preserve essential impact visibility.
- **Skipping negative test cases:** rules may page on normal traffic or get suppressed when needed. Test both should-alert and should-not-alert scenarios.

## 12. Pre-Production Checklist

- [ ] API emits stable reason codes for overload, rate limit, business/policy rejection, and guardrails.
- [ ] Metrics include requests rejected at the gateway before reaching the app.
- [ ] Labels use route templates and bounded value sets; no high-cardinality IDs or secrets.
- [ ] SLI/SLO definitions document included requests, excluded rejections, and rationale.
- [ ] Overload alerts tie to SLO/user impact and are backed by queue, latency, or saturation signals.
- [ ] Normal rate limiting does not page; broken quotas or widespread 429s have clear alert paths.
- [ ] Business, identity, security, and circuit breaker rejections have proper owners and routes.
- [ ] Grouping bundles incidents cleanly; inhibition never hides user-impact alerts.
- [ ] Every alert includes severity, owner, dashboard, runbook, and recovery criteria.
- [ ] Staging tests verified firing, routing, acknowledging, resolving, and negative cases.

When these three outcome categories are classified consistently, operations teams can tell the difference between "the service lacks capacity," "the client hit its quota," and "the service rejected by rule." That clarity ensures alerts reflect real impact, cuts unnecessary notifications, and routes incidents to the people who can fix the root cause.
