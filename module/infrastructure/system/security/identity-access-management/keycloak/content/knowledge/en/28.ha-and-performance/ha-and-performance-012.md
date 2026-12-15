# Setting SLOs for Login, Token Issuance, and Availability

## Objectives and Scope

Keycloak running enough instances and returning successful health checks does not prove users can log in. An API still using old access tokens can also keep working while the token endpoint is already broken. SLOs must describe the service users and applications actually receive, plus measurements thorough enough to expose those gaps.

This lesson is part of the **HA and Performance** chapter, helping you:

- Define separate SLIs/SLOs for login, token issuance/refresh, and service reachability.
- Choose measurement points, denominators, good/bad events, and clear exclusions.
- Combine HTTP metrics, user event metrics, and synthetic journeys.
- Measure latency by distributions and threshold compliance rather than averages alone.
- Calculate error budgets, burn-rate alerts, and use results for operational decisions.

Examples use a learning platform with a portal, APIs, and machine clients. All numeric targets in this lesson are **illustrative values requiring agreement**, not default Keycloak commitments. The content applies to general security systems, independent of application language and framework.

## 1. Start From Journeys to Guarantee

### 1.1. What Do Users and Clients Need?

Statements easy to translate into objectives:

```text
Learners can complete a valid login and return to the right portal.
Authorized clients can exchange codes or refresh to receive valid tokens.
Machine services can obtain tokens via registered flows.
Identity endpoints are reachable from committed locations.
When an instance is lost, flows recover within agreed bounds.
```

A successful `GET` of the login page does not cover credential entry, MFA, callback, and token issuance. Returning a token also falls short if issuer/audience is wrong or clients cannot use it per protocol.

### 1.2. SLI, SLO, and SLA

| Concept | Meaning | Example |
|---|---|---|
| SLI | Quantitative measure of service level | Proportion of eligible token requests completing accurately within deadline |
| SLO | Target and evaluation window of an SLI | At least 99.9% over 30 days |
| SLA | Agreement with specific conditions/obligations between parties | Scope, exceptions, and contractual remedies |
| Error budget | Allowed portion of missed events/time under the SLO | 0.1% for a 99.9% target |

Internal SLOs do not automatically become SLAs. Load scope, observation points, maintenance, and exclusions must be documented before using results to report commitments.

The guide [Monitoring performance with Service Level Indicators](https://www.keycloak.org/observability/keycloak-service-level-indicators) provides starting points and examples based on Keycloak metrics. Adapt them to actual users, topology, and telemetry systems.

## 2. Define an SLI by Both Numerator and Denominator

### 2.1. Basic Pattern

```text
SLI = good events / eligible events
```

A usable definition must include:

- Action/flow and client/user group.
- Start point, end point, and deadline if applicable.
- Conditions making an event eligible for the denominator.
- Good, bad, and excluded criteria.
- How retries, cancellations, timeouts, and missing data are counted.
- Measurement source, evaluation window, and segmentation dimensions.

Never write just "99.9% login SLO" without those details.

### 2.2. Requests and Journeys Are Two Different Units

**Request SLI** counts each eligible request. A retry is typically another request if the definition chooses so.

**Journey SLI** counts an intent/journey, potentially spanning multiple requests and retries within an overall deadline. It requires correlation to avoid counting one user multiple times or dropping journeys that fail before the final endpoint.

Never switch between counting methods during an incident. You can keep both: request SLIs help pinpoint server layers, while journey SLIs reflect end-user impact. A retry succeeding long after the deadline does not automatically make a journey meet its deadline.

### 2.3. Do Not Pick Denominators Just to Keep Dashboards Green

Counting only requests Keycloak processed can miss DNS, TLS, load balancers, and requests dropped before the server. Counting only successful login events makes journeys that never reached that step vanish from the denominator.

Client/edge instrumentation and synthetics can fill those gaps. Clearly document which SLIs describe only server-side behavior and which cover the user path.

## 3. Login SLO: Separate Human Wait Time from Technical Processing

### 3.1. A Login Has Multiple Phases

```mermaid
flowchart LR
    A[Open login] --> B[Authentication page/flow]
    B --> C[User enters credentials/MFA]
    C --> D[Keycloak / IdP processing]
    D --> E[Callback to right application]
    E --> F[Application confirms completion]
```

Total elapsed time can include the user finding an OTP code, reading prompts, or walking away from the screen. If the goal is measuring server capacity, separate technical processing from human wait intervals.

However, do not ignore failures in MFA/IdP steps just because they sit outside the local password handler. Users still experience login failure; causes can be categorized, yet end-to-end SLOs must keep the impact within committed scope.

### 3.2. Two Complementary Measurements

| Measurement | Benefits | Limitations |
|---|---|---|
| Keycloak HTTP/event metrics | Broad, low-intrusion, pinpoints server causes | Misses pre-server failures, lacks automatic journey correlation |
| Controlled synthetic login | Knows valid credentials/flows, checks full path | Samples only designed locations and flows |

Synthetics need dedicated accounts, least privilege, protected credentials, and bounded traffic. Never disable MFA or open weak flows for real users just to make probes easy to run. If a method cannot be automated as designed, choose appropriate technical metrics and add controlled drills.

### 3.3. Classify Legitimate Failures

Typing a wrong password or a user canceling voluntarily may not count as service errors by definition. Yet do not exclude all 4xx responses, because system-owned client config, callback, refresh, or session-state bugs can also surface as 4xx.

Use a verifiable taxonomy:

```text
Expected invalid user/client input
Accurate security policy rejection
Service-owned configuration/integration bug
Dependency failure within committed scope
System error/overload/timeout
Unclassified outcome or missing evidence
```

Keep exclusion counts and rates visible on dashboards. A spike in "user error" could actually be a broken flow change or credential stuffing, requiring separate investigation.

## 4. Token Issuance SLO: Separate Flows with Different Characteristics

### 4.1. Do Not Lump All Token Requests Into One Number

| Flow | Technical Success to Verify |
|---|---|
| Authorization code → token | Valid code handled accurately, response matches protocol and deadline |
| Refresh token | Valid grant/session continued, new token returned per policy |
| Client credentials | Valid client receives token within registered scope |
| Token exchange/extended flows if used | Matches conditions, policies, and goals of that flow |

High client-credentials volume can hide refresh failures if looking only at an aggregate rate. One broken client can also generate excessive errors and skew service-wide numbers if not segmented by defined groups.

Do not create labels by token or user ID for segmentation. Pick bounded dimensions such as flow type, environment, critical client/realm groups, and IdP when needed.

### 4.2. Valid Tokens Mean More Than HTTP 200

Synthetics or client-side checks can verify issuer, audience, expiration, and structure per protocol. Wrong tokens or broken redirects do not count as good just because the response was 200/302.

Conversely, responses correctly rejecting an invalid request are security behavior to preserve, not something to "fix" by issuing tokens anyway.

### 4.3. Timeouts and Indeterminate Outcomes

A request may be processed by the server while the client misses the response. With single-use codes or refresh rotation, retries can fail on the next attempt. From the user's side, failing to receive a token within the deadline is real impact.

SLIs must capture that at the chosen observation point; do not rely solely on server-side success events to claim all clients received tokens. Track retries/recovery separately to see whether workflows finish without breaking replay protection.

## 5. Availability: Distinguish Instances from Service

### 5.1. `up` Is a Narrow Signal

Prometheus `up` reflects whether a target can be scraped. It is useful for monitoring metrics collection, yet it does not prove browsers can traverse DNS/TLS/proxy to log in or that the token endpoint works properly.

One of three instances being down does not mean the service lost one-third of its availability. Conversely, all instances being scrapeable while the public proxy fails can lock out every user.

### 5.2. Measure Along the Real Serving Path

Combine:

- Reachability/probes via the public endpoint or committed private path.
- Local synthetic flows and critical external IdP flows.
- HTTP outcomes at the edge to catch timeouts/502/503 and pre-server errors.
- Server metrics to isolate causes and per-node impact.

Readiness/liveness are operational signals, not replacements for user SLIs. A TCP-only probe can miss protocol or data failures.

### 5.3. Request-Based vs. Time-Based Availability

Request-based SLIs weight by eligible requests. Time-based SLIs weight by defined time intervals or probe samples. Both can diverge when traffic fluctuates.

For a 99.9% time-based target over exactly 30 days, the allowed non-compliant budget equals:

```text
30 × 24 × 60 × 0.001 = 43.2 minutes
```

This is not an automatic conversion of request budgets into outage minutes. Under a request-based SLO, one peak-hour minute can burn far more budget than one night-time minute.

## 6. Illustrative Target Set

The following targets are solely examples for discussion with product/operations teams:

| Objective | Illustrative SLI | Illustrative SLO/Window |
|---|---|---|
| Controlled end-to-end login | Valid synthetic journey completes accurately within chosen total deadline | 99.9% over 30 days, reported separately by critical location/flow |
| Token availability | Eligible requests receive accurate outcome within deadline | 99.9% over 30 days, separating refresh and client credentials |
| Token latency | Eligible requests succeed within 500 ms | 99% over 30 days |
| Server authentication latency | Share of relevant server-side requests within 250 ms | 95% over 30 days, as a supplemental SLI |
| External reachability | Eligible probe samples reach endpoint and pass checks | 99.9% over 30 days across chosen locations |

If latency is measured only on succeeded requests, pair it with an availability SLO. If fast errors also counted as "good latency," a system rejecting everyone would look very fast.

Good events can be defined as **accurate + successful + within deadline** to avoid that trap. Numerator and denominator must share the same scope.

## 7. Collecting Data from Keycloak

### 7.1. HTTP Metrics and Histograms

Keycloak exposes metrics such as:

- `http_server_requests_seconds_count`: processed request count.
- `http_server_requests_seconds_sum`: total processing time.
- `http_server_requests_seconds_bucket`: buckets when histograms are enabled.
- `http_server_active_requests`: active requests.

The [HTTP metrics](https://www.keycloak.org/observability/metrics-for-troubleshooting-http) documentation describes `method`, `outcome`, `status`, `uri` tags and histogram/SLO bucket options.

Configuration snippet example, requiring appropriate build/runtime setup per release:

```ini
KC_METRICS_ENABLED=true
KC_HTTP_METRICS_HISTOGRAMS_ENABLED=true
KC_HTTP_METRICS_SLOS=100,250,500,1000,2000
```

`http-metrics-slos` values use the configuration unit specified in documentation; in this example, milliseconds. Time metrics ending in `seconds` are queried in seconds, so a 500 ms bucket corresponds to the 0.5-second boundary.

Verify actual URI labels before writing selectors. They may be templated rather than full URL strings seen by users. Never create labels containing query strings, codes, or tokens.

### 7.2. User Event Metrics

`keycloak_user_events_total` reflects user events with event types and errors. Depending on configuration, client/IdP dimensions may be included. Counters are per-instance and reset on instance restart; scrape all nodes and aggregate accurately. See [Monitoring user activities with event metrics](https://www.keycloak.org/observability/event-metrics).

Events such as login, code-to-token, refresh, or client login help analyze flows. They do not automatically form complete journey denominators and do not replace HTTP latency.

Do not mistake error events for another metric name via guessed suffixes. Check the release's schema, labels, and examples in [Self-provided metrics](https://www.keycloak.org/observability/metrics-for-troubleshooting-keycloak).

### 7.3. Data Outside Keycloak

Edge/synthetic/client instrumentation must fill what the server cannot see. Prevent double counting when multiple collectors, retries, or HA metrics systems scrape one target.

Metrics can carry sensitive environment/tenant/client details. Restrict access to management endpoints, keep cardinality controlled, and never use emails, user IDs, tokens, or cookies as labels.

## 8. Computing Accurately in Metrics Systems

### 8.1. Sum Counts Before Dividing

Cluster-wide SLIs require:

```text
Sum of good events across nodes / sum of eligible events across nodes
```

Never average per-node percentages when traffic differs. A node with 10 requests and a node with 100,000 requests do not carry equal weight in a request-based SLI.

For counters, compute `rate`/`increase` per time series first, then sum to handle resets properly. Monitor scrape gaps and missing sources; never treat lost telemetry as 100% success.

### 8.2. Example Recording Metric Matching Defined Taxonomy

Suppose the observability pipeline generates a dedicated metric:

```text
iam_slo_events_total{
  environment="production",
  objective="token_available",
  result="good" or "bad" or "excluded"
}
```

**This is an illustrative observability schema, not a built-in Keycloak metric.** It is produced only after mapping edge/server/client sources to the SLI definition and deduplicating.

Illustrative PromQL for a 30-day ratio:

```promql
sum(increase(iam_slo_events_total{
  environment="production",
  objective="token_available",
  result="good"
}[30d]))
/
sum(increase(iam_slo_events_total{
  environment="production",
  objective="token_available",
  result=~"good|bad"
}[30d]))
```

Track `excluded` separately. When the denominator is 0 or data is insufficient, represent "insufficient data" and rely on appropriate fallback signals instead of forcing 100%.

You can create an objective `token_within_500ms` where good means only eligible events receiving a valid token within 500 ms, and bad includes errors or deadline misses. Do not merge it with the availability objective if the two definitions differ.

### 8.3. Histograms: Never Average Per-Node p95

With classic histograms, sum buckets sharing boundaries across required nodes/groups before calculating threshold ratios or quantiles. Never compute per-node p95 and average them; that does not yield cluster-wide p95.

SLOs like "99% within 500 ms" are often conveniently measured as observations in the 0.5-second bucket divided by total matching observations. p95/p99 remain useful for diagnostics, yet do not replace the SLO's good-event definition.

Histogram/summary usage and aggregation rules are covered in [Prometheus: Histograms and summaries](https://prometheus.io/docs/practices/histograms/). Keep needed buckets and bound dimensions so observability overhead does not become a resource issue.

### 8.4. Segment So Large Groups Do Not Mask Small Groups

An aggregate SLO can be green while a critical IdP or tenant fails completely. Keep overall SLIs alongside meaningful slices: flow, observation region, critical client groups, or key realms.

You do not need a separate SLO for every user. For low-traffic groups, percentages fluctuate easily; supplement with synthetics, absolute error counts, and impact duration to make sound decisions.

## 9. Error Budgets and How to Use Them

### 9.1. Calculate in the Same SLI Unit

With 20,000,000 eligible events in the window and a 99.9% target:

```text
Allowed bad rate = 1 - 0.999 = 0.001
Budget           = 20,000,000 × 0.001 = 20,000 bad events
```

If 15,000 bad events have occurred, 75% of the budget is consumed under that dataset. Clarify whether the window is rolling or calendar and how missing data is treated.

Never add budgets from two SLOs with different denominators into one number. Nor treat remaining error budget as an excuse to accept invalid tokens or unauthorized access; security correctness must be managed as a separate constraint and incident class.

### 9.2. Burn Rate

```text
Burn rate = observed bad rate / (1 - SLO target)
```

With a 99.9% SLO, if the recent bad rate is 1%, burn rate equals 10. If that rate persists under comparable volume/scope, the budget burns 10 times faster than planned pace.

Do not convert burn rate into a fixed "days remaining" figure when traffic varies sharply. Inspect remaining budget, request volume, and impact duration.

### 9.3. Multi-Window Alerting

Combine a longer window to confirm meaningful impact with a shorter window to ensure the incident is still active. Commonly discussed starting examples include high burn over a 1-hour/5-minute pair or lower burn over a 6-hour/30-minute pair; exact values must be tuned per service.

Budget-consumption alerting and multi-window principles are detailed in [Google SRE Workbook: Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/). Do not wait for a 30-day dashboard to turn red before paging on-call.

For low-traffic services, add synthetic/loss-of-serving checks and missing-data rules. A single failed request can produce a high percentage yet not always warrant the same response as a region-wide outage.

## 10. Operational Policies Tied to SLOs

### 10.1. Agree in Advance What Happens When Budget Runs Low

An internal policy might state:

- When burn is high and ongoing: prioritize mitigation per the affected flow's runbook.
- When budget is nearly exhausted: curtail risky changes, prioritize identified reliability work.
- When a change degrades an SLI: evaluate rollback based on evidence and data compatibility.
- When targets are consistently exceeded by far: reassess need/cost rather than raising targets indefinitely.
- When telemetry is incomplete: fix telemetry before claiming compliance.

Never alter numerators, exclude maintenance, or lower targets retroactively just to report a prettier period. If definitions need revision, record revision, rationale, and effective timestamp.

### 10.2. External Dependencies and Maintenance

If login via an external IdP is part of the committed user service, IdP outages represent end-to-end impact that must stay visible. Separate internal SLOs can clarify ownership, yet never strip user experience out of overall reporting.

Whether maintenance is excluded must be agreed upfront. Keep both raw data and scoped calculations for reader clarity, avoiding "available" merely meaning "we stopped counting during downtime."

### 10.3. Load and Operational Thresholds

SLOs describe service quality; contracts/scope may need to specify valid load and abuse protections. Monitor rate limiting, 429/503s, and false positives against legitimate users.

Never strip all rate-limited requests from SLIs without asking whether they were valid traffic within commitments. Overly tight rules can break valid logins even when node CPU stays low.

## 11. Testing the SLO System

### 11.1. Inject Known Faults in a Controlled Environment

| Scenario | What Must Be Seen |
|---|---|
| One instance lost, yet service recovers | Node health changes; user SLI reflects only true impact |
| Public proxy/TLS fails | Synthetics/edge alert even while internal metrics still scrape |
| Token endpoint 5xx/timeouts | Right objective drops and burn alerts fire |
| Client intentionally sends bad credentials | Classified per taxonomy, does not corrupt denominator unexpectedly |
| Valid client config broken by deploy | Not dropped silently just because responses are 4xx |
| Slow external IdP | End-to-end login degrades; segmentation pinpoints flow/source |
| Fast-returning failed requests | Availability/combined latency do not score good just for being fast |
| Scrape/collector loss | Missing-data alert fires instead of defaulting to 100% |
| Counter restarts and multiple nodes | `rate`/`increase` and aggregation produce no false jumps |
| Small cohort fails completely | Critical slice detects it, unmasked by high-volume groups |

You do not need a real outage to test formulas. Synthetic data can test rules/queries, followed by safe-scope drills to verify the end-to-end pipeline.

### 11.2. Verify Actionable Notifications

Every alert should include the objective, affected flow/scope, burn/budget, timestamp, dashboard link, and runbook. Avoid forcing on-call to infer from a CPU number whether users can log in.

Retain logs/traces aiding investigation, yet never embed passwords, tokens, or personal data in alert payloads. Test notification delivery paths and ownership schedules routinely.

## 12. Applied Exercise

A team reports 99.99% Keycloak availability because pods were nearly always scrapeable. However, during a semester kickoff:

- Proxies returned 502 to several users.
- The enterprise IdP was slow, stretching MFA logins.
- Refresh failed for one client group while client credentials succeeded at high volume.
- Latency dashboards showed only the average of 200 responses.

**Task:** redesign the SLI suite to reveal actual impact.

**Analysis approach:**

1. Keep `up` as a metrics-collection/instance signal, adding reachability and journeys through actual proxy/TLS.
2. Separate human wait time from technical processing while measuring end-to-end IdP logins within committed scope.
3. Create token SLIs by critical flow/group so refreshes are not masked by client credentials.
4. Use histograms and deadline-compliance rates, keeping errors/timeouts in appropriate objectives rather than only fast 200 responses.
5. Define eligible/good/bad/excluded and how retries/journeys are counted before picking percentages.
6. Compute error budgets and test burn-rate alerts with controlled fault data.

SLO document template:

```text
Service, users/clients, and flows:
Objective and rationale:
Measurement points, start/end timestamps:
Eligible / good / bad / excluded:
Deadline, retries, and journey correlation:
Metrics/edge/synthetic sources, labels, and deduplication:
Target, window, and region/realm/client scope:
Handling zero traffic and missing telemetry:
Error budget and burn alerts:
Dependencies/maintenance/load scope:
Owner, runbook, and change policy:
Test evidence and definition revision:
```

SLOs are useful when they answer whether users and applications complete logins/token issuance at target quality while enabling operations teams to act before impact drags on. Clear definitions, sufficient measurement points, and consistent math matter far more than picking a rate with many nines.