# Investigate Hypotheses Using Metrics, Logs, and Traces

During an incident, a rising error chart only tells you something is abnormal; it does not explain why. Logs may show a request failed, yet fail to reveal which dependency it waited on. A trace may highlight a slow span, but without cross-checking against metrics and other requests, a single trace does not prove a systemic problem. Strong investigations combine all three lenses: metrics reveal trends and scope, logs capture specific events, and traces map a single request's path and latency across components.

This lesson belongs to the **Hands-on Exercises** chapter of module **DEVOPS_INCIDENT_MANAGEMENT**. It is a lab on investigating a simulated checkout incident using metrics, logs, and distributed traces. Learners establish scope, formulate falsifiable hypotheses, query telemetry, link requests via correlation/trace IDs, weigh supporting versus refuting evidence, and write a conclusion with confidence levels and recommended next steps.

> **Principle:** Start from symptoms and testable questions. Never pick a root cause first and hunt for confirming data afterward. Metrics, logs, and traces must share the same service, environment, time window, and scope when compared. A single observation is a clue; conclusions require multiple independent evidence sources and must state what remains unknown.

All service names, IDs, logs, traces, figures, and queries in this lesson are simulated data. Perform the lab in a sandbox or on the mock dataset; never run mutations, restarts, rollbacks, or queries against production customer data.

## 1. Learning Objectives

After this lab, learners will be able to:

- Confirm incident signals, time windows, and affected scope;
- Read error rates, request volumes, p95/p99 latency, and saturation metrics;
- Group by version, region, and outcome to avoid masking a failing cohort;
- Search structured logs and correlate events using correlation IDs;
- Read trace waterfalls and distinguish span duration from dependency wait time;
- Formulate multiple falsifiable hypotheses;
- Use evidence to raise or lower confidence instead of jumping to early conclusions;
- Distinguish symptoms, contributing factors, and root causes;
- Propose safe mitigations and the metrics needed to verify them;
- Write an investigation summary citing sources, timestamps, unknowns, and next actions.

## 2. Deliverables

The lab is complete when all of the following artifacts are produced:

1. **Incident snapshot:** symptoms, start time, service/region/version, and verified impact;
2. **Metric findings:** queries, time windows, sample counts, and results;
3. **Log findings:** queries, event/correlation IDs, and relevant events;
4. **Trace findings:** trace IDs, slow spans, durations, and dependencies;
5. **Hypothesis matrix:** hypotheses, supporting evidence, refuting evidence, confidence;
6. **Conclusion:** evidence-backed explanation, limitations, and unknowns;
7. **Next actions:** proposed mitigation/validation, owner roles, and checkpoints;
8. **Incident update:** brief summary for the IC or technical lead.

Do not force a single definitive answer at all costs. If evidence is insufficient, the right conclusion is "undetermined", accompanied by next verification steps.

## 3. Lab Context: Checkout Degradation After Canary

A checkout API release recently expanded its canary in region `ap-southeast`. Minutes later, monitoring reports rising error ratios and latency. Responders need to determine:

- Which service, region, and version are affected?
- Is all of checkout failing, or only the canary cohort?
- Are requests slowing down in the application, database, or payment provider?
- Is there evidence of connection pool saturation?
- Is the deployment/config change involved?
- Is there enough evidence to recommend pausing rollout and restoring configuration?

### 3.1. Simplified Architecture

```mermaid
flowchart LR
    U["Client"] --> G["API Gateway"]
    G --> C["Checkout API"]
    C --> D["PostgreSQL"]
    C --> P["Payment Provider"]
    C --> O["Order Service"]
    M["Metrics"] -.-> C
    L["Structured Logs"] -.-> C
    T["Distributed Traces"] -.-> C
```

In this lab, metrics, logs, and traces all carry simulated labels/attributes for service `checkout-api`, environment `production-sim`, region `ap-southeast`, and version.

### 3.2. Initial Incident Report

```text
[EXERCISE DATA]
10:02 UTC — Alert checkout_5xx_ratio fired.
10:03 UTC — p95 latency is above the service objective.
10:04 UTC — A canary rollout expanded from 5% to 20%.
10:05 UTC — Customer impact is not yet confirmed.
Incident ID: INC-LAB-042
Service: checkout-api
Environment: production-sim
Region: ap-southeast
```

The initial report triggers investigation, not a causal conclusion.

## 4. Telemetry Working Rules

Before querying, align on:

| Attribute | Lab Value |
|---|---|
| Incident ID | `INC-LAB-042` |
| Service | `checkout-api` |
| Environment | `production-sim` |
| Region | `ap-southeast` |
| Start time | ~10:02 UTC |
| Comparison | 09:45–10:00 UTC vs. 10:00–10:15 UTC |
| Canary version | `v2.18.4` |
| Stable version | `v2.18.3` |

Use UTC for all timestamps. Record the query and retrieval time for every source. If metrics use a 5-minute window while log searches span 15 minutes, state that explicitly to avoid invalid comparisons.

Never include emails, user IDs, payment tokens, or personal payloads in shared queries. Use mock trace/correlation IDs.

## 5. Step 1 — Confirm Symptoms Using Metrics

Start with these questions:

- Did request volume change?
- When did the error ratio start rising?
- How did p95/p99 latency shift?
- Is the issue confined to one region or version?
- Is the sample count large enough to interpret percentiles?

Do not start with CPU or memory when the initial symptom is checkout errors. Confirm the user-facing symptom and its cohort breakdown first.

### 5.1. Synthetic Metrics Dataset

Around 10:05 UTC, simulated data by version:

| Metric | Stable `v2.18.3` | Canary `v2.18.4` |
|---|---:|---:|
| Traffic share | 80% | 20% |
| Request rate | 600 req/s | 150 req/s |
| 5xx ratio | 0.4% | 18% |
| p50 latency | 180 ms | 820 ms |
| p95 latency | 260 ms | 2,400 ms |
| p99 latency | 480 ms | 4,800 ms |
| DB pool active | 36/40 | 10/10 |
| DB pool wait p95 | 12 ms | 1,650 ms |
| PostgreSQL query p95 | 18 ms | 19 ms |
| Payment provider p95 | 120 ms | 122 ms |

Additional database-wide data: PostgreSQL CPU is 45% vs. a 42% baseline; lock-wait p95 is 4 ms vs. a 3 ms baseline. Neither metric shows clear database-wide saturation during the simulated window.

The data suggests the canary cohort exhibits much stronger symptoms than the stable cohort. The canary pool is maxed out with high wait times, while query durations and payment latency are virtually unchanged. This is a strong clue, not yet final proof.

### 5.2. PromQL Query: Error Ratio by Version

```promql
sum by (version) (
  rate(http_requests_total{
    service="checkout-api",
    environment="production-sim",
    region="ap-southeast",
    status=~"5.."
  }[5m])
)
/
sum by (version) (
  rate(http_requests_total{
    service="checkout-api",
    environment="production-sim",
    region="ap-southeast"
  }[5m])
)
```

**Question:** Which version has the higher error ratio? Did that ratio spike at the same time the canary expanded? Record the query window and sample volume.

### 5.3. PromQL Query: p95 by Version

```promql
histogram_quantile(
  0.95,
  sum by (le, version) (
    rate(http_request_duration_seconds_bucket{
      service="checkout-api",
      environment="production-sim",
      region="ap-southeast"
    }[5m])
  )
)
```

This example uses a classic Prometheus histogram. Aggregate buckets by `le` only when metric semantics and bucket boundaries are compatible. Never average per-pod p95 values.

### 5.4. Check Pool Wait and Query Duration

```promql
histogram_quantile(
  0.95,
  sum by (le, version) (
    rate(db_pool_acquire_duration_seconds_bucket{
      service="checkout-api",
      environment="production-sim"
    }[5m])
  )
)
```

```promql
histogram_quantile(
  0.95,
  sum by (le, version) (
    rate(db_query_duration_seconds_bucket{
      service="checkout-api",
      environment="production-sim"
    }[5m])
  )
)
```

**Interpretation:** If pool acquisition wait surges while query execution time stays normal, time is being spent before obtaining a connection. Verify this with traces and logs.

### 5.5. Metrics Exercise

1. Record which version has the highest error ratio;
2. Compare p50, p95, and p99 between stable and canary;
3. Identify which metric indicates saturation;
4. Compare DB pool wait against DB query duration;
5. Check whether the payment provider shows signs of degradation;
6. Note at least one thing that cannot be concluded from metrics alone.

## 6. Step 2 — Scope by Time and Cohort

Use deployment markers and time series to test correlation:

- Did the error ratio start climbing before or after the canary expanded?
- Do stable and canary follow the same trend?
- Do other regions exhibit the same symptoms?
- Was there a traffic spike or request mix shift?
- Are sample counts adequate for comparison?

### 6.1. Simulated Timeline

| Time UTC | Event |
|---|---|
| 09:45 | Baseline stable; canary at 5% |
| 10:00 | Canary expansion begins |
| 10:02 | 5xx alert |
| 10:04 | Canary reaches 20% |
| 10:05 | Canary p95/p99 visibly elevated |
| 10:07 | Pool wait p95 breaches guardrail |
| 10:10 | Investigation ongoing |

A deployment occurring prior to symptoms does not prove the deployment is the cause. Find the technical mechanism linking the change to the symptom.

### 6.2. Compare Region and Version

If only region `ap-southeast` is affected, inspect:

- Version distribution in that region;
- Per-region config, secrets, and feature flags;
- Traffic routing;
- Dependency endpoints;
- Capacity and database topology.

Do not collapse regions into a single aggregate query if doing so can hide a failing cohort.

## 7. Step 3 — Search Structured Logs

Logs identify which requests failed, which events occurred, and the surrounding context. Prefer structured fields such as:

- `timestamp`;
- `service`, `environment`, `region`, `version`;
- `level`, `event`, `error_code`;
- `trace_id`, `span_id`, `correlation_id`;
- `dependency`, `duration_ms`;
- `retry_count`, `pool_wait_ms`;
- `incident_id` if tagged by the system.

Do not rely solely on plain-text searches for `error`. Logs need enough context to correlate with metrics and traces.

### 7.1. Log Samples

```json
{
  "timestamp": "2026-12-01T10:07:14.218Z",
  "level": "ERROR",
  "service": "checkout-api",
  "environment": "production-sim",
  "region": "ap-southeast",
  "version": "v2.18.4",
  "event": "db_pool_wait_timeout",
  "error_code": "POOL_ACQUIRE_TIMEOUT",
  "pool_active": 10,
  "pool_max": 10,
  "pool_wait_ms": 2000,
  "trace_id": "tr-lab-7f31",
  "span_id": "sp-lab-021",
  "correlation_id": "co-lab-1042",
  "incident_id": "INC-LAB-042"
}
```

```json
{
  "timestamp": "2026-12-01T10:07:14.221Z",
  "level": "INFO",
  "service": "checkout-api",
  "environment": "production-sim",
  "region": "ap-southeast",
  "version": "v2.18.4",
  "event": "request_completed",
  "route": "POST /checkout",
  "status_code": 503,
  "duration_ms": 2018,
  "trace_id": "tr-lab-7f31",
  "correlation_id": "co-lab-1042",
  "incident_id": "INC-LAB-042"
}
```

```json
{
  "timestamp": "2026-12-01T10:07:14.230Z",
  "level": "INFO",
  "service": "checkout-api",
  "environment": "production-sim",
  "region": "ap-southeast",
  "version": "v2.18.4",
  "event": "db_pool_config_loaded",
  "pool_max": 10,
  "config_revision": "cfg-lab-882",
  "trace_id": "tr-lab-config",
  "incident_id": "INC-LAB-042"
}
```

```json
{
  "timestamp": "2026-12-01T09:58:02.104Z",
  "level": "INFO",
  "service": "checkout-api",
  "environment": "production-sim",
  "region": "ap-southeast",
  "version": "v2.18.3",
  "event": "db_pool_config_loaded",
  "pool_max": 40,
  "config_revision": "cfg-lab-871",
  "trace_id": "tr-lab-config-stable",
  "incident_id": "INC-LAB-042"
}
```

The logs show canary waiting for connections until timeout when active pool reaches max. Verify whether this is an isolated request or a systemic pattern, and compare loaded config against the stable version.

### 7.2. Example LogQL Queries

```logql
{service="checkout-api", environment="production-sim", region="ap-southeast", version="v2.18.4"}
| json
| event="db_pool_wait_timeout"
```

Search by correlation ID:

```logql
{service="checkout-api", environment="production-sim"}
| json
| correlation_id="co-lab-1042"
```

Compare loaded pool configuration across versions:

```logql
{service="checkout-api", environment="production-sim", event="db_pool_config_loaded"}
| json
```

Syntax depends on the log backend and parser. If your system uses Elasticsearch/OpenSearch, Splunk, or another tool, translate into the equivalent predicates for your schema.

### 7.3. Logs Exercise

1. Find `db_pool_wait_timeout` logs in the canary;
2. Filter by `version`, `region`, and time window;
3. Extract the `trace_id` and `correlation_id` of a request;
4. Locate the `db_pool_config_loaded` event;
5. Compare `pool_max` between stable and canary;
6. Record the source, timestamps, and limitations of your results.

## 8. Step 4 — Use Traces to Pinpoint Where Requests Slow Down

Distributed traces show which services/spans a request traverses and where time is spent. Read the waterfall in order:

1. Root span: route and total duration;
2. Child spans: dependencies and operations;
3. Span duration: execution vs. waiting time inside an operation;
4. Events/attributes: timeouts, retries, pool waits, statuses;
5. Parent-child relationships: which spans lie on the critical path.

Never blindly sum durations of parallel spans. The root span usually reflects total elapsed request time, whereas child spans can overlap.

### 8.1. Trace Sample

```text
Trace ID: tr-lab-7f31
Root: POST /checkout                         2,310 ms
  middleware/auth                               8 ms
  order.validate                               15 ms
  db.pool.acquire                            1,620 ms
  db.query INSERT checkout_orders              22 ms
  payment.authorize                            138 ms
  response.serialize                             5 ms
  remaining application work                  502 ms
```

Spans may overlap or contain sub-timings; this table is an illustrative waterfall. Notably, `db.pool.acquire` accounts for most of the elapsed time, while both the query and payment spans are brief.

### 8.2. Span Attributes

```json
{
  "trace_id": "tr-lab-7f31",
  "span_id": "sp-lab-021",
  "parent_span_id": "sp-lab-root",
  "name": "db.pool.acquire",
  "service": "checkout-api",
  "version": "v2.18.4",
  "duration_ms": 1620,
  "status": "ERROR",
  "attributes": {
    "db.system": "postgresql",
    "db.pool.max": 10,
    "db.pool.active": 10,
    "db.pool.wait_ms": 1620
  },
  "events": [
    {
      "name": "connection_acquire_timeout",
      "timestamp": "2026-12-01T10:07:14.218Z"
    }
  ]
}
```

### 8.3. Traces Exercise

1. Open trace `tr-lab-7f31`;
2. Identify root duration;
3. Identify the span consuming the most time on the critical path;
4. Compare `db.pool.acquire` with `db.query` and `payment.authorize`;
5. Check whether span attributes match the logs;
6. Locate a trace from the stable version for comparison;
7. Explicitly note that a single trace represents one request and cannot be generalized to all traffic on its own.

## 9. Step 5 — Build a Hypothesis Matrix

Use evidence to compare multiple explanations. Never record a hypothesis as root cause before testing alternative explanations.

| ID | Hypothesis | Evidence to Look For | What Weakens the Hypothesis |
|---|---|---|---|
| H1 | PostgreSQL is overloaded | CPU, locks, query duration, connection saturation | CPU/query/locks normal; waiting occurs mostly in app pool |
| H2 | Payment provider is slow | Provider latency/errors, payment spans | Provider p95 steady; spans remain short |
| H3 | App DB connection pool is too small | Pool active/max, acquire wait, config diff, traces | Pool has spare capacity; acquire wait is low |
| H4 | Traffic spike causing overload | Request rate, concurrency, workload mix | Canary traffic is lower than stable; only canary fails |
| H5 | Region/network issue | Regional errors, network spans, cross-service impact | Stable cohort in same region healthy; network spans normal |
| H6 | Release introduced regression | Version breakdown, deployment marker, config/artifact diff | Stable and canary show identical symptoms or no relevant change |

Every hypothesis must yield testable predictions. For example, H2 predicts elevated payment spans/metrics; if payment latency is flat, confidence drops.

## 10. Step 6 — Construct an Evidence Chain

A conclusion is stronger when multiple independent sources point to the same mechanism:

| Evidence | Source | Observation | Meaning |
|---|---|---|---|
| E1 | Metrics | Canary error 18%, stable 0.4% | Impact concentrated in canary |
| E2 | Metrics | Canary pool active 10/10, wait p95 1,650 ms | Pool hitting its cap |
| E3 | Metrics | DB query p95 19 ms, payment p95 122 ms | Neither dependency shows matching latency spike |
| E4 | Logs | `db_pool_wait_timeout`, `pool_max=10` | Requests fail to acquire connections |
| E5 | Traces | `db.pool.acquire` 1,620 ms, query 22 ms | Wait occurs before query execution |
| E6 | Config comparison | Canary pool max 10, stable pool max 40 | Config difference aligns with symptoms |
| E7 | Timeline | Config revision deployed right before symptoms | Temporal correlation; mechanism requires verification |

E1–E7 collectively support H3. E7 alone is merely temporal correlation. E2/E4/E5/E6 form a mechanistic chain: smaller pool → connection exhaustion → waits/timeouts → checkout latency and errors.

## 11. Step 7 — Test Alternative Explanations

Before concluding, answer:

- Did DB CPU, locks, or query latency increase?
- Did payment provider timeouts or errors increase?
- Did request volume spike abnormally?
- Is the stable version in the same region failing?
- Are other regions running the same config showing symptoms?
- Were connection pool configs altered outside the deployment?
- Could traces have sampling bias or missing spans?
- Could logs be duplicated or have clock skew?

If an important branch has not been checked, list it as `unknown`. You do not need to disprove every conceivable scenario; you need to show that the leading hypothesis explains the evidence better than alternatives while stating remaining limits.

## 12. Step 8 — Propose Mitigation and Verification

Given the lab dataset, one mitigation path to evaluate is pausing canary expansion and restoring the known-good pool configuration after the service owner verifies compatibility/capacity and an authorized approver signs off.

Do not execute changes in this lab. Write only the proposal and verification criteria:

- Hold the canary at its current cohort or pause rollout;
- Verify the config revision and expected pool limit;
- Propose restoring config per change/incident policy;
- Monitor pool active/max and acquire wait;
- Monitor checkout 5xx, p95/p99, and synthetic journeys;
- Confirm DB query and payment metrics do not worsen;
- Resume canary expansion only after guardrails hold through the defined stability window;
- Document residual risk and rollback path.

"Applied" does not mean "effective". Confirm effectiveness only when metrics and user journeys validate it.

## 13. Expressing Confidence

Use a consistent qualitative scale:

| Level | Interpretation |
|---|---|
| **Low** | Single observation or indirect evidence; multiple explanations still fit |
| **Medium** | Multiple supporting pieces, but key checks remain incomplete |
| **High** | Multiple independent sources align on one mechanism; primary alternatives checked |
| **Confirmed** | Verified per organizational standard, e.g., controlled validation or owner confirmation |

Never claim "100% certain" from a single trace. Attach confidence to specific hypotheses rather than to the whole incident generically.

## 14. Distinguishing Symptom, Contributing Factor, and Root Cause

- **Symptom:** rising checkout 5xx errors and latency;
- **Contributing factor:** canary traffic expanded to 20%, exposing more requests to the pool limit;
- **Root cause candidate:** canary config set `pool_max=10`, lower than the operating baseline;
- **Mechanism:** pool quickly saturated at 10/10, causing requests to wait for connections and time out;
- **Detection gap:** guardrails did not alert on pool wait before user-facing errors spiked.

Final root cause determination must follow the organization's postmortem process and be confirmed by the service owner. Avoid turning "a deployment happened near the incident" into a blame statement.

## 15. Disciplined Investigation: Questions Before Queries

Before running each query, state the question:

- "Which version has the errors?" → metric breakdown by version;
- "Which event caused requests to fail?" → log filter by error code;
- "Where is time spent?" → trace waterfall;
- "What differs in config?" → config/deployment evidence;
- "Is this a pattern or one request?" → distribution/sample count and multiple traces;
- "Did mitigation work?" → before/after metrics plus user journey checks.

If a query does not answer a specific question, reconsider running it or narrow its scope.

## 16. Query Workflow and Linking Across the Three Pillars

A practical workflow:

1. Spot symptoms in metrics; note time window and cohort;
2. Pick a spike/error window with sufficient sample count;
3. Use exemplars or log fields to retrieve a trace/correlation ID;
4. Search logs by ID to confirm events and errors;
5. Open the trace and identify the critical path;
6. Return to metrics to confirm whether the pattern is systemic;
7. Compare stable vs. canary and across regions;
8. Populate the hypothesis matrix and evidence references;
9. Check alternative explanations;
10. Update the incident record and next actions.

If exemplars or correlation IDs are unavailable, match by timestamp, route, and labels to locate sample traces, and note the weaker linkage explicitly.

## 17. Telemetry Limitations and False Conclusions

### 17.1. Sampling

Trace sampling may drop slow or failing requests. One fast trace does not disprove tail latency; one slow trace does not prove every request is slow. Cross-check against histogram metrics and sample counts.

### 17.2. Cardinality

Never use raw user IDs or request IDs as metric labels. Use route templates, version, region, and bounded cohorts. Correlation IDs belong in logs and traces with proper retention and access controls.

### 17.3. Clock Skew

Clock drift between services can distort timelines. Rely on trace parent-child relationships and timezone-aware timestamps; record both event time and observed time if they differ.

### 17.4. Missing Spans/Logs

The absence of a span or log does not prove an operation did not occur. Instrumentation gaps, collector drops, or sampling may be responsible. Explicitly document coverage gaps.

### 17.5. Correlation Is Not Causation

A deployment preceding an incident is correlation. Identify a mechanism that explains the symptom, compare cohorts, verify configuration, and validate results after mitigation.

## 18. Investigation Worksheet

```markdown
# Investigation Worksheet — INC-LAB-042

## Incident snapshot
- First observed:
- Service/environment/region:
- Versions/cohorts:
- User-facing symptom:
- Confirmed impact:
- Unknowns:

## Metrics
- Query/reference:
- Window/timezone:
- Sample count:
- Error ratio:
- p50/p95/p99:
- Saturation/dependency signals:
- Findings:

## Logs
- Query/reference:
- Event/error codes:
- Correlation IDs:
- Relevant timestamps:
- Findings:

## Traces
- Trace IDs:
- Root duration:
- Critical path spans:
- Dependency wait vs execution:
- Findings:

## Hypotheses
| ID | Hypothesis | Supporting evidence | Refuting evidence | Confidence |
|---|---|---|---|---|

## Conclusion
- Best-supported explanation:
- Evidence chain:
- Remaining uncertainty:
- Alternative explanations checked:

## Next actions
| Action | Owner role | Checkpoint | Validation evidence |
|---|---|---|---|

## Incident update
- Severity/state:
- Impact:
- Current understanding:
- Next update time:
```

## 19. Sample Incident Update After Initial Investigation

```text
[EXERCISE ONLY] 10:20 UTC | INC-LAB-042 | INVESTIGATING

Impact:
Checkout errors and latency are elevated in the ap-southeast canary cohort.
Stable version metrics remain near baseline. Exact customer count is not established.

Current evidence:
- Canary 5xx ratio is 18% versus 0.4% on stable.
- Canary DB pool is at 10/10 with elevated connection-acquire wait.
- Logs show POOL_ACQUIRE_TIMEOUT.
- Traces show most request time in db.pool.acquire; query and payment spans are near baseline.

Working hypothesis:
The canary database connection pool limit is too low. This is strongly supported by current evidence; service owner validation is pending.

Next actions:
- Service lead: verify config revision and compatibility.
- IC: keep rollout paused pending approval.
- Scribe: preserve metric/log/trace references.

Next update: 10:30 UTC.
```

This update separates evidence from the working hypothesis and avoids declaring a confirmed root cause.

## 20. Reference Answer Key and Reasoning

Use this answer key for self-review after completing the queries, not to skip investigation steps.

### 20.1. Most Strongly Supported Hypothesis

H3 — canary application DB connection pool is too small — has the strongest support:

- Metrics show canary pool active 10/10 and acquire wait p95 at 1,650 ms;
- Logs record `db_pool_wait_timeout` with `pool_max=10`;
- Traces show 1,620 ms spent in `db.pool.acquire` while query execution took only 22 ms;
- Config comparison shows canary using max 10 vs. stable max 40;
- The stable cohort in the same region remains near baseline.

### 20.2. Weakened Hypotheses

- **PostgreSQL overload:** query p95 is virtually unchanged and CPU/locks show no saturation in the dataset;
- **Payment provider:** p95 latency matches stable and payment spans are brief;
- **Traffic spike:** canary request rate is lower than stable and errors isolate by version;
- **Network/region-wide:** stable version in the same region does not share the symptom level.

These hypotheses are weakened within the lab dataset; conclusions cannot be applied to production without inspecting live sources.

### 20.3. Qualified Conclusion

Strong evidence indicates that a lower connection pool configuration in the canary caused connection-acquire waits and contributed to checkout errors and latency. The service owner must confirm config provenance, inspect database-side connection limits, and approve mitigation. Exact affected customer/transaction counts remain unknown, and controlled post-fix validation has not yet occurred.

## 21. Self-Assessment Rubric

| Competency | 0 — Not Met | 1 — Partial | 2 — Met |
|---|---|---|---|
| Metric triage | Failed to establish scope | Identified symptom without cohort/window | Included queries, windows, samples, and breakdowns |
| Log analysis | Disconnected log lookups | Found errors without correlation | Linked events, versions, and correlation IDs |
| Trace analysis | Viewed total duration only | Found spans but confused wait/execution | Identified critical path and cross-checked logs |
| Hypothesis quality | Single premature conclusion | Multiple hypotheses without tests | Testable predictions plus supporting/refuting evidence |
| Evidence discipline | No sources recorded | Links present without timestamps/uncertainty | Traceable evidence chain |
| Communication | Asserted root cause prematurely | Listed unknowns without next actions | Separated facts, hypotheses, owners, and checkpoints |

Total score helps identify areas for further practice; never use it to evaluate individuals in real incidents.

## 22. Extension Exercises

### Exercise A — Second Region

Suppose region `eu-west` also exhibits elevated p99 latency without pool wait. Analyze whether this shares the same cause or represents a second incident.

### Exercise B — Sampling Bias

Suppose traces sample only 1% of requests and failing requests are uncaptured. Determine which metrics/logs can compensate and how confidence changes.

### Exercise C — Queue Backlog

Add queue age p95/p99 and consumer lag. Determine whether the backlog is a cause, effect, or contributing factor.

### Exercise D — Post-Mitigation

Simulate restoring `pool_max` back to 40. Identify which metrics, logs, and traces must improve, define the stability window, and specify conditions to resume canary expansion.

### Exercise E — Data Integrity

Add a payment outcome log showing `UNKNOWN`. Write next actions to prevent blind retries and verify transaction states.

## 23. Lab Completion Checklist

- [ ] Recorded incident ID, service, environment, region, and time window.
- [ ] Confirmed symptoms via error ratio, latency, and request volume.
- [ ] Broke down metrics by version/cohort and region.
- [ ] Recorded sample counts and metric queries.
- [ ] Distinguished p50/p95/p99 from saturation metrics.
- [ ] Searched structured logs by service/version/error code.
- [ ] Correlated logs with trace/correlation IDs.
- [ ] Read the root span and critical path.
- [ ] Distinguished connection wait from query execution.
- [ ] Compared stable and canary cohorts.
- [ ] Formulated at least three testable hypotheses.
- [ ] Recorded both supporting and refuting evidence.
- [ ] Tested alternative explanations.
- [ ] Stated confidence levels and unknowns.
- [ ] Proposed a mitigation with approvals, owner, and guardrails.
- [ ] Defined metrics and user journeys to validate mitigation.
- [ ] Drafted an incident update separating facts from hypotheses.
- [ ] Saved queries, timestamps, and evidence references in the worksheet.

**Remember:** Metrics show what is changing and which scope is affected; logs reveal specific events; traces show where requests traveled and where time was spent. Combine all three sources to test competing hypotheses, retain refuting evidence, and state uncertainty openly. A credible conclusion rests on a traceable evidence chain paired with verification steps before modifying any system.
