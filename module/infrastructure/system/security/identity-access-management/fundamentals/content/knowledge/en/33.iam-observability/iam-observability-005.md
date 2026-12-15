# Authorization denial rate

## 1. What does authorization denial rate tell us?

**Authorization denial rate** is the proportion of denial decisions out of the total valid authorization decisions within a defined scope and time interval. This metric helps IAM operations teams observe how permission policies impact real operations: who is unable to perform intended actions, which parts of the system see many over-privileged requests, and whether policy changes cause disruptions.

A user who signed in with MFA can still be denied when editing another department's invoice. A workload with a valid identity can still be denied when reading a secret outside its granted namespace. This is an outcome of **authorization**, and does not automatically mean authentication failed or the IAM system is broken.

The denial rate is also not a “lower is always better” metric. Least-privilege policies must block unauthorized requests. A blocked scan can push the rate up while protections are working properly. Conversely, a sudden drop can stem from accidentally granting overly broad permissions, bypassing enforcement points, or losing monitoring telemetry.

The goal of tracking this metric is to **explain fluctuations and impact**, not to reduce every denial by loosening permissions.

## 2. Defining the formula and measurement scope

In time window `W`, let:

- `A(W)`: number of final allow decisions, denoted `allow`.
- `D(W)`: number of final policy-based denial decisions, denoted `deny`.
- `E(W)`: number of evaluations encountering a technical error, denoted `error`.
- `I(W)`: number of evaluations unable to determine a decision under the system's contract, denoted `indeterminate`.

In this lesson, authorization denial rate is defined as:

```text
authorization_denial_rate(W) = D(W) / [A(W) + D(W)]

authorization_denial_percent(W) = authorization_denial_rate(W) × 100%
```

The denominator consists of valid `allow` and `deny` decisions. `error` and `indeterminate` are tracked via separate metrics to avoid mixing operational errors with policy outcomes. A system may choose a different definition, but the metric name, documentation, and dashboard must explicitly publish the denominator; do not compare two ratios with different measurement contracts.

For example, in 5 minutes at the authorization check point of an invoice service:

| Outcome | Count |
| --- | ---: |
| `allow` | 9,600 |
| `deny` | 400 |
| `error` | 50 |
| `indeterminate` | 50 |

The denial rate under the definition above is `400 / 10,000 = 4%`. The error or indeterminate evaluation rate is `100 / 10,100 ≈ 0.99%` if the second metric's denominator includes all four groups.

If all 100 error/indeterminate results are blocked by a fail-closed mechanism, the number of blocked executions is 500. The execution-blocked rate is then `500 / 10,100 ≈ 4.95%`. This figure answers a different question than the policy `deny` rate.

When `A(W) + D(W) = 0`, the denial rate is **undefined**, not 0%. Dashboards should indicate no valid decisions while checking traffic and telemetry completeness.

### 2.1. Distinguishing failure types

| Scenario | Appropriate observation group | Counted in `D` in this lesson? |
| --- | --- | --- |
| Expired token, request stops before permission check | Authentication/token error | No |
| Authenticated user lacks `invoice.approve` permission | Policy-based denial | Yes |
| Valid department attribute does not satisfy ABAC condition | Policy-based denial | Yes |
| No matching grant and policy default rule is deny | Policy-based denial | Yes |
| PDP timeout, PEP blocks request via fail-closed | Evaluation error and blocked execution outcome | No; record `error` with fail-closed info |
| Missing required attribute | Depends on evaluation contract | Only if policy defines this as a valid `deny` |
| WAF blocks attack pattern before entering IAM flow | Edge protection metric | No, unless measurement scope explicitly includes this layer |

`PDP` is where policy decisions are made; `PEP` is where decisions are enforced. Mapping from the policy engine's output into observation groups must be consistent. For example, the same missing-attribute case might be represented as `deny` by one engine and `indeterminate` by another. Do not reclassify them arbitrarily just to make ratios look better.

HTTP status codes are supporting signals, not substitutes for the contract above. `401` typically relates to authentication and `403` to access denial, yet applications may use `404` to hide resource existence or `403` for a business limit. Counting every `403` as an authorization deny will skew the metric if the emitting source is not verified.

## 3. Choosing the counting unit before building dashboards

### 3.1. One decision is not necessarily one API request

An API may check permissions at the gateway, at the service, and per data object. A request reading a list of 100 invoices can generate many object-level authorization decisions. Therefore:

```text
Decision denial rate ≠ API request denial rate
```

To measure caller experience, add a request-level metric: requests ultimately blocked due to authorization divided by requests within the authorization-checked scope. This metric needs its own rules for partial responses, batch processing, and multiple checks within one request.

In the remainder of this lesson, the counting unit is **one final decision at a defined authorization enforcement point**. A request containing two genuinely distinct permission checks counts as two decisions if both fall within the observed scope.

### 3.2. Do not double-count records of the same decision

The PDP may log when evaluating, the PEP logs when enforcing, the gateway writes access logs, and the application writes audit logs. Four records do not mean four independent decisions.

Choose a primary counting source, such as a metric at the PEP after the final outcome is determined. The PDP still has its own metrics for evaluation load and latency, but do not directly add PDP metrics to PEP metrics to compute a combined ratio.

```text
Request
  → PEP requests permission evaluation
  → PDP processes, possibly with internal retries
  → PEP receives or establishes final outcome
  → increment counter once for that permission check
  → allow or block operation
```

Internal technical retries within a single evaluation do not increment the final-decision counter multiple times. If a client resends a request and the system performs a new check, that may be a new decision under the chosen counting unit. When measuring impact on a unique business operation, build an additional measurement with business-level deduplication rules.

`decision_id` can help correlate or deduplicate events. Do not use it as a metric label. If aggregating from an event stream capable of redelivery, the pipeline needs deduplication by identifier and appropriate retention rules.

### 3.3. Caching must also preserve measurement meaning

If the PEP uses a cached decision, still count the final outcome enforced for that check. Counting only cache misses makes the rate fluctuate with the cache hit rate, even when actual experience has not changed.

Decision source can be distinguished in diagnostic data to check caching and revocation propagation. However, a cache hit must not be automatically interpreted as the PDP having just re-evaluated a new policy.

## 4. Designing telemetry to explain fluctuations

### 4.1. Aggregate metrics with a bounded label set

An illustrative counter:

```text
iam_authorization_decisions_total{
  environment="production",
  service="invoice-api",
  enforcement_point="service",
  action_group="invoice_write",
  result="deny"
}
```

The values of `result` in this contract are `allow`, `deny`, `error`, `indeterminate`. The counter increments by the number of final decisions and does not reset to 0 after each collection interval; the monitoring tool computes differences over time and handles counter resets on process restarts.

Commonly useful dimensions are environment, service, enforcement point, and action group. Identity type such as human/workload can be added once time-series cost is evaluated. Each label needs a finite, controlled set of values.

Do not put user ID, token, email, `request_id`, `decision_id`, resource ID, or URL paths containing dynamic IDs into labels. Those values create vast numbers of time series and can expose data. `tenant_id` should also not become a system-wide label by default; when per-tenant analysis is needed, use access-controlled logging systems or an aggregation mechanism with bounded cardinality and access scope.

Policy versions and detailed reasons usually fit events/logs better. If placed in metrics, control value count, lifecycle, and combinations with other labels. Even a small set of labels per dimension can generate many series when multiplied together.

### 4.2. Diagnostic events preserve context of a decision

An illustrative event using dummy identifiers:

```json
{
  "event_type": "authorization_decision",
  "timestamp": "2026-01-15T08:30:00Z",
  "environment": "production",
  "service": "invoice-api",
  "enforcement_point": "service",
  "decision_id": "dec-example-017",
  "trace_id": "trace-example-912",
  "subject_ref": "subj-pseudo-42",
  "subject_type": "human",
  "action": "invoice.approve",
  "resource_type": "invoice",
  "result": "deny",
  "reason_class": "missing_permission",
  "policy_version": "invoice-policy-v17",
  "decision_source": "pdp",
  "enforcement_outcome": "blocked",
  "evaluation_duration_ms": 7
}
```

`reason_class` should belong to a stable catalog such as `missing_permission`, `attribute_mismatch`, `explicit_deny`, `default_deny`, `dependency_timeout`. The actual catalog must fit the system. Avoid logging verbatim policy expressions, tokens, cookies, secrets, or entire attribute profiles just to explain one denial.

Pseudonymous identifiers can still link to a human or workload, so enforce access controls, retention periods, and query governance. Content returned to clients also does not need to reveal the same level of detail as internal logs.

### 4.3. Measuring data completeness as well

A great-looking ratio from a pipeline dropping events does not reflect actual system health. Also monitor telemetry export errors, dropped event counts, pipeline latency, and metric scraping status.

Aggregate metrics and logs can have different sampling rates. If keeping all deny logs but only a fraction of allow logs, do not calculate ratios from raw stored log counts. Using full counters is easier to explain; if estimating from samples, you must know sampling probabilities, weights, and error bounds.

## 5. PromQL calculation examples

The queries below assume counters are emitted at the chosen counting source with the labels shown above. Each aggregation preserves the same label set across numerator and denominator.

### 5.1. Denial rate by service over 5 minutes

```promql
100 *
sum by (service, environment) (
  rate(iam_authorization_decisions_total{result="deny"}[5m])
)
/
sum by (service, environment) (
  rate(iam_authorization_decisions_total{result=~"allow|deny"}[5m])
)
```

The result is in percent. Applying `rate()` to each counter before `sum()` handles individual process resets before summing.

To compare gateway vs. service, add `enforcement_point` to **both** `sum by` clauses. Adding it only to the numerator causes dimension mismatches or series-matching errors. Do not sum two checkpoints to interpret as a request ratio if the same request can pass through both.

Display the query alongside valid decision volume in the window:

```promql
sum by (service, environment) (
  increase(iam_authorization_decisions_total{result=~"allow|deny"}[5m])
)
```

`increase()` extrapolates from scrape data and can yield non-integer values. It is suitable for operational dashboards/alerts and does not replace audit logs requiring exact per-event reconciliation.

### 5.2. Tracking evaluation errors separately

```promql
100 *
sum by (service, environment) (
  rate(iam_authorization_decisions_total{result=~"error|indeterminate"}[5m])
)
/
sum by (service, environment) (
  rate(iam_authorization_decisions_total[5m])
)
```

The denominator includes all four outcome groups of the counter. If the system adds a new group, update the contract and queries; do not let schema changes silently alter the meaning of the ratio.

### 5.3. Illustrative alert with traffic condition

Suppose a service agrees on an illustrative threshold: denial rate greater than 5% with more than 1,000 valid decisions in a 5-minute window. The expression can be:

```promql
(
  sum by (service, environment) (
    rate(iam_authorization_decisions_total{result="deny"}[5m])
  )
  /
  sum by (service, environment) (
    rate(iam_authorization_decisions_total{result=~"allow|deny"}[5m])
  )
  > 0.05
)
and on (service, environment)
(
  sum by (service, environment) (
    increase(iam_authorization_decisions_total{result=~"allow|deny"}[5m])
  ) > 1000
)
```

The threshold `0.05` uses a 0-to-1 ratio because the alert expression does not multiply by 100. A persistence duration like `for: 10m` can be set in the rule to avoid alerting on brief spikes. This means the condition must hold continuously for that time, not that the calculation window automatically changes to 10 minutes.

The numbers 5%, 1,000, and 10 minutes only illustrate the mechanism. Real thresholds depend on traffic, action, criticality, and baseline. For rarely invoked privileged actions, a 1,000-decision condition can hide a serious issue; use separate rules based on failure counts, longer aggregation windows, or business signals.

If an outcome has never occurred, the metric library may not have created that series yet. Necessary bounded label combinations can be pre-initialized or missing series handled explicitly. Do not use a label-less default 0 to mask data loss; simultaneously alert separately when collection stops or when the denominator is 0 during expected load.

## 6. Reading ratios alongside volume and traffic mix

### 6.1. Rising ratio does not necessarily mean rising denials

| Window | Allow | Deny | Denial rate |
| --- | ---: | ---: | ---: |
| Before | 9,900 | 100 | 1% |
| After | 900 | 100 | 10% |

The deny count stays at 100; the ratio rises because allow volume dropped. Perhaps a valid business flow stopped working or the traffic mix shifted. Looking only at percentages, operations can easily misjudge that over-privilege attempts increased tenfold.

### 6.2. Do not take a simple average of percentages

Suppose service A has 1 deny in 10 decisions, and service B has 90 denies in 990 decisions. The overall ratio is:

```text
(1 + 90) / (10 + 990) = 9.1%
```

Do not take `(10% + 9.09%) / 2` to get the overall rate. Sum numerators and denominators first, then divide. This is also why raw counters should be kept rather than storing only a precomputed percentage gauge.

### 6.3. An overall rate can hide an affected group

If most traffic consists of reading public documents, a bug preventing accounting from approving invoices may not noticeably move the system-wide ratio. Slice by critical action group and service before concluding the system is normal.

When the rate fluctuates, check whether traffic mix changed: human/workload share, read/write actions, new APIs, negative testing, business hours, or batch jobs. Compare only meaningfully similar windows, and annotate application deployments, policy changes, and permission syncs.

## 7. Common root causes in IAM

| Observed pattern | Hypothesis to verify | Cross-check data |
| --- | --- | --- |
| Denies rise right after RBAC change | Missing role/permission mapping or intentional change | Policy version, role assignment history, action group |
| A group of new users gets denied | Account provisioning or group sync incomplete | Provisioning events, membership state, sync timestamps |
| Only ABAC actions affected | Incorrect, missing, or stale attributes | Attribute source, update timestamp, reason class |
| Newly deployed workload denied | Wrong service identity binding or resource permission | Actual workload identity, namespace, binding config |
| Errors rise while policy denies stay flat | PDP or permission data source failing | Timeouts, latency, dependency health, fail-closed outcomes |
| Denies rise across many unrelated resources | Scanning or privilege-escalation probing | Action patterns, traces, audits, controlled caller context |
| Denies rise after permission revocation | May be expected outcome | Revocation request, effective time, caches and active sessions |
| Denies drop sharply after deploy | Possible overly broad grant or bypassed check | Check coverage, application version, policy, telemetry |

Each row is a hypothesis, not an automatic conclusion. For instance, proper permission revocation can generate denies, or it can reveal an application still using a credential that should have been rotated. Tie decision traces to identity lifecycle and permission changes.

## 8. Distinguishing legitimate denies from disruptive denies

In operations there are at least two different questions:

1. Is the system blocking what policy requires it to block?
2. Are users or workloads that should be permitted being blocked?

Raw deny metrics answer outcome frequency, not those two questions completely. Determining a disruptive deny requires independent evidence: approved business requests, valid role status, intended policy, test cases, or resource owner confirmation.

Do not infer “should be allowed” merely because the same user was allowed previously. Permission may just have been legitimately revoked, resource ownership transferred, or access conditions changed.

A synthetic test suite can include:

- A test identity permitted to read a test resource must receive allow.
- A test identity lacking write permission must receive deny.
- Cross-tenant scenarios must be blocked.
- Scenarios where an authorization dependency fails must obey the designed enforcement mode.

Tests must use dedicated data and accounts. Tag synthetic traffic in a way that can be separated in analysis so active test denies do not distort real-user dashboards. Do not open up permissions just to keep tests green.

If building an SLI for “disruptive false denials,” define the source of truth for expected permissions and measurement coverage. Do not take `1 - denial_rate` and call it IAM availability: many denies are proper protective outcomes, while blocked evaluation errors may not sit in the deny numerator of this definition.

## 9. Designing actionable dashboards and alerts

An operational dashboard should place the following information side by side:

| Component | Question to answer |
| --- | --- |
| Denial rate over time | Is there a deviation from normal behavior? |
| Allow, deny, and total valid decisions | Did the ratio change due to numerator or denominator? |
| Error/indeterminate rate and blocked execution outcomes | Is there an authorization evaluation outage or fail-closed event? |
| Breakdown by service, enforcement point, action group | Where is the impact located? |
| App, policy, and provisioning change markers | Did the fluctuation accompany a change? |
| Telemetry collection status and latency | Is current data reliable enough? |

Combine short windows for fast detection with long windows for trends. Under low load, one deny out of one decision yields 100% yet is insufficient to infer a trend; for privileged actions, that single event may still warrant investigation. Severity must come from context, not sample size alone.

Separate access-experience alerts, evaluation-infrastructure error alerts, and suspected unauthorized-access alerts when they have different responders. Alerts should include scope, counts, start time, reason group, internal query links, and runbooks. Avoid attaching tokens, sensitive data, or user-identifier lists in broad alert channels.

## 10. Workflow for investigating a denial rate spike

### Step 1: Verify the signal

Check the time window, denominator, absolute deny count, counter resets, missing time series, and collection errors. Confirm the dashboard measures authorization decisions at the right enforcement point rather than counting all HTTP error codes.

### Step 2: Isolate impact

Slice by service, action group, identity type, and enforcement point. Using data with appropriate access controls, determine whether many legitimate users are impacted or primarily one caller is probing ungranted actions.

### Step 3: Read reasons and correlate changes

Pull a representative set of events, link via trace/decision ID, and cross-check policy version. Check provisioning history, group/role changes, ABAC attributes, workload bindings, caches, and sync lag. Verify the version actually evaluated rather than looking only at the version declared in the management system.

### Step 4: Confirm intended outcome

Resource owners or permission governance sources confirm which actions must be allowed. Distinguish intentional denial changes, misconfigurations, and dependency errors. Also check legitimate denies so you do not fix an issue by granting everyone access.

### Step 5: Remediate within proper scope

Depending on the cause, fix role mappings, restore attribute sources, complete provisioning, fix workload bindings, or restore the PDP. Policy rollbacks must follow change procedures and must not accidentally restore legitimately revoked permissions. Never disable authorization or switch to fail-open just to lower the denial rate.

### Step 6: Verify post-fix impact

Verify legitimate actions work again, unauthorized actions remain blocked, evaluation error rates drop, and telemetry is complete. Monitor over a post-fix window long enough to see cache or sync effects, then document root cause and impact scope.

## 11. Illustrative scenario: invoice approvers denied

An invoice service has a baseline of around 1% deny in the `invoice_write` group. After a policy update, a 5-minute window records 8,800 allow and 1,200 deny, corresponding to 12%. Valid traffic plus deny remains 10,000, while error/indeterminate does not rise.

Action-group analysis shows the increase is concentrated in `invoice.approve`; read operations remain normal. Events have reason class `missing_permission` and share the new policy version. Traces show users authenticated successfully, including required MFA, so re-logging in will not solve a permission cause.

Cross-checking the permission governance source shows the approver group is approved, but the mapping from the accounting role to `invoice.approve` was omitted in the new policy release. Operations fixes that exact mapping and verifies both sides: valid approvers receive allow; users in the same department without the approver role still receive deny.

After the fix, an equivalent window shows 9,900 allow and 100 deny, returning the rate to 1%. This confirms remediation when paired with test cases and decision logs. Looking only at a dropping rate would not suffice, because an allow-all config could produce a similar chart.

## 12. Common misinterpretations

- Treating every deny as an incident: ignores least-privilege goals and proper policy blocks.
- Folding PDP timeouts into policy denies: hides dependency outages and loses the fail-closed signal.
- Counting both PDP and PEP logs: double-counts the same decision.
- Counting only cache misses: measures cache behavior rather than all enforced decisions.
- Averaging rates across multiple services: gives small-traffic groups disproportionate weight.
- Comparing two periods with different action mixes: mistakes traffic shifts for policy-quality changes.
- Computing ratios from unequally sampled logs: undercounts allow decisions in the denominator.
- Putting user/resource IDs into metrics: creates high cardinality and expands data-exposure scope.
- Treating a zero denominator as a 0% rate: reports normal when data is actually insufficient to compute.
- Lowering the rate by granting broad permissions: improves numbers while weakening access controls.

Authorization denial rate is useful when definitions of counting unit, outcomes, and denominator are kept consistent. Combining the ratio with counts, reasons, telemetry completeness, and expected permissions helps operators distinguish a protective control blocking properly from an IAM change disrupting legitimate work.
