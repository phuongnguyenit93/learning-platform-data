# Evaluating a Complete Dashboard Against the Original Operational Question

> **Chapter:** Integrated Practice  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze incidents. This capstone practice evaluates a dashboard from its initial operational question through its ability to support users in making decisions, investigating, and taking action.

## 1. Practice Objectives

After completing this lesson, learners can:

1. Translate an operational question into verifiable goals, decisions, personas, and acceptance criteria.
2. Evaluate whether a dashboard answers its original question rather than merely displaying many charts.
3. Audit coverage across metrics, logs, traces, annotations, and status signals.
4. Verify query scope, units, aggregations, thresholds, time range, freshness, and No data semantics.
5. Verify variables, repeated panels, transformations, data links, Explore, and correlation workflows.
6. Walk user journeys across healthy, warning, incident, and missing-telemetry scenarios.
7. Evaluate readability, information hierarchy, accessibility, and dashboard usability.
8. Measure load speed, query latency, series/point counts, backend cost, and multi-viewer impact.
9. Verify Viewer/Editor permissions, tenant boundaries, privacy, and provisioning ownership.
10. Collect evidence proving outcomes while recording assumptions and limitations.
11. Score using a weighted rubric, classify blockers, and prioritize remediation.
12. Retest after fixes and issue an accept, conditional accept, or reject decision.
13. Hand over the dashboard with runbook, owner, revision, data source contract, and maintenance cadence.

**Core question:** "Does this dashboard help the right user answer the right operational question quickly enough, accurately enough, and take action backed by evidence?"

## 2. Start from the Operational Question, Not from a Panel List

A dashboard only delivers value when it supports a concrete decision. Before evaluating, rewrite the initial question into a clear statement naming actor, scope, and action.

Examples of vague questions:

- Is the system healthy?
- Is anything wrong with Checkout?
- Does the dashboard have enough metrics?

Examples of testable questions:

- When Checkout's production error ratio breaches threshold in a window, can on-call pinpoint the impacted service/region, gauge severity via request rate and p95 latency, and open the log and trace of a failing request within minutes?
- When metrics go missing, can on-call distinguish zero traffic, scrape failure, query error, and stale telemetry?
- Right after a deployment, does the dashboard let operators compare pre/post-release health and spot a slowing dependency?

### 2.1. An Operational Question Must Carry Full Context

| Component | Question to Answer | Example |
|---|---|---|
| User | Who uses it? | On-call engineer |
| Target | What component is monitored? | Checkout service |
| Environment | Which scope? | Production |
| Trigger | When is the dashboard opened? | Error ratio rises |
| Decision | What decision must the user make? | Isolate service/dependency |
| Action | Once known, what do they do? | Open logs/traces, roll back, or escalate incident |
| Timing | How fast must it respond? | Overview usable within seconds |
| Reliability | How fresh must data be? | Within system scrape/ingest SLO |

### 2.2. One Dashboard May Serve Multiple Questions

If a dashboard serves multiple personas or goals, separate primary from secondary questions. Never try to answer everything on one dashboard by piling on unlimited panels.

### 2.3. State What the Dashboard Cannot Conclude

Dashboards surface correlation, never automatic causal root cause. An error spike aligning with a deployment is correlation evidence; logs, traces, change events, and follow-up checks are needed before concluding cause.

## 3. Writing a Decision Contract

A decision contract states the conditions under which the dashboard supports a decision. It feeds directly into the rubric and test cases.

Example:

| Field | Sample Contract |
|---|---|
| Operational question | Is production Checkout causing customer errors? |
| Persona | On-call / service owner |
| Trigger | Error ratio rises or p95 breaches SLO |
| Scope | Environment, service, region, time range |
| Primary signals | RPS, error ratio, p95, freshness |
| Drill-down | Service → logs → trace |
| Action | Identify dependency/operation and coordinate mitigation |
| Freshness | Per system ingest/scrape SLO |
| Response target | Overview dashboard usable within internal budget |
| Evidence | Query results, log record, trace ID/span, timestamps |

### 3.1. Acceptance Criteria Must Be Observable

Do not write "dashboard is easy to use". Write:

- On-call identifies the service with the highest error ratio in the prepared scenario.
- Links open the exact target dashboard preserving environment/service/time range.
- Log records carry a trace ID matching trace detail.
- Viewers query authorized sources strictly within scope.
- Stale/no-data panels render a state distinct from zero.
- p95 and error ratio follow valid semantic calculations.

### 3.2. Set Thresholds to Organizational Standards

Response-time budgets, freshness SLOs, tolerances, and error thresholds must be set by teams/service owners from real operational needs. Illustrative figures in this lesson are neither Grafana defaults nor universal SLOs.

## 4. Comprehensive Evaluation Model

~~~mermaid
flowchart TD
    A["Operational question"] --> B["Decision contract"]
    B --> C["Coverage and data correctness"]
    C --> D["User journey and actionability"]
    D --> E["Performance and freshness"]
    E --> F["Security and ownership"]
    F --> G["Evidence and scoring"]
    G --> H{"Critical gates pass?"}
    H -->|Yes| I["Accept / conditional accept"]
    H -->|No| J["Reject / remediate"]
    J --> K["Retest"]
    K --> G
~~~

Evaluate across six dimensions:

1. Relevance: does the dashboard answer the target questions?
2. Correctness: are data calculations and interpretations accurate?
3. Usability: can users locate and operate controls smoothly?
4. Investigation: do drill-downs and correlation work?
5. Operations: do performance, freshness, and reliability meet targets?
6. Governance: are permissions, privacy, ownership, and provisioning clear?

## 5. Inventory Before Scoring

Build an actual inventory rather than guessing from panel titles.

### 5.1. Dashboard Metadata

| Field | Recorded Value |
|---|---|
| Dashboard UID | |
| Title | |
| Folder/organization | |
| Revision/source commit | |
| Owner/team | |
| Grafana version | |
| Provisioning source | |
| Last reviewed | |
| Primary operational question | |
| Tier/criticality | |

### 5.2. Panel Inventory

| ID | Panel | Question | Datasource | Query Targets | Unit | Critical? |
|---|---|---|---|---:|---|---|
| 1 | Request rate | Did traffic shift? | Prometheus | | req/s | Yes |
| 2 | Error ratio | How many requests fail? | Prometheus | | % | Yes |
| 3 | p95 latency | Are requests slow? | Prometheus | | s/ms | Yes |
| 4 | Service health | Which service is anomalous? | Prometheus | | state | Yes |
| 5 | Error logs | What specific error? | Loki | | logs | Yes |
| 6 | Trace detail link | Where did the request go? | Tempo | | trace | Yes |

### 5.3. Dependency Inventory

Record:

- Datasource UIDs and types;
- Plugin IDs/versions;
- Variables and refresh modes;
- Repeated panels/rows;
- Transformations;
- Library panel references;
- Data links/dashboard links;
- Annotations;
- Related alert rules;
- Folder/data source permissions;
- Provisioning/IaC source.

### 5.4. Never Judge Quality by Panel Count Alone

A focused 6-panel dashboard answering its operational question beats a disorganized 30-panel dashboard. Score coverage and decision value, never length.

## 6. Question → Signal → Panel → Action Traceability Matrix

This is the centerpiece artifact of the evaluation.

| Question | Signal | Panel / Workflow | Supported Action | Evidence |
|---|---|---|---|---|
| Did traffic drop? | Request rate | RPS trend | Identify outage/traffic shift | Query + time range |
| Did errors rise? | 5xx ratio/count | Error panel | Select service to investigate | Numerator/denominator |
| Did latency rise? | Histogram p95/p99 | Latency panel | Assess impact severity | Query semantics |
| Which service is affected? | Service/region labels | Table/top list | Pick drill-down target | Rows/labels |
| What is the concrete error? | Structured logs | Loki/Explore | Identify exception/message | Log record |
| Where did the request travel? | Distributed trace | Tempo | Identify failing span/dependency | Trace ID/span |
| Is it tied to a deploy? | Annotations/change events | Timeline | Compare before/after | Deploy timestamp |
| Is data fresh? | Scrape/ingest health | Freshness panel | Distinguish stale/no data | Last sample/ingest |
| Is it actionable? | Runbook/links | Data links | Open exact next step | Resolved destination |

### 6.1. Coverage Gaps

Every required question must have:

- A trustworthy signal;
- An appropriate visualization;
- A concrete next action;
- Evidence to verify it.

If any link is missing, log a gap. Never paper over gaps with unrelated panels.

### 6.2. Unsupported Questions

Document clearly what the dashboard cannot answer. For instance, an overview dashboard may show `payment` slowing down without revealing which SQL query caused it—requiring traces/logs or DB tools.

## 7. Evaluating Metric Correctness

### 7.1. Request Rate

Verify counter type, reset handling, and aggregation. Example:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

Never treat a counter as a gauge.

### 7.2. Error Ratio

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status_code=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

Confirm numerator and denominator share scope, request population, and time window. Match label names to your real schema.

### 7.3. p95 Latency

Classic histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
~~~

Preserve `le` when aggregating buckets. Never average per-pod p95s to fabricate service-wide p95.

### 7.4. Units and Precision

Check seconds/milliseconds, ratio/percent, bytes/MB/MiB, decimals, and thresholds. Cross-check raw query outputs against formatted panel numbers.

### 7.5. No Data, Zero, and Stale

Verify panels distinguish:

- Measured zero;
- Zero traffic;
- Missing samples;
- Scrape/ingestion failure;
- Query error;
- Stale cached data.

No data never defaults to Healthy.

### 7.6. Freshness

Record scrape interval, ingest delay, last sample timestamp, and freshness target. If panels display values without freshness context, on-call may act on stale numbers.

### 7.7. Cardinality and Aggregation

Confirm labels serve decisions. Keep `request_id`/`trace_id`/`user_id` out of regular metric labels. Aggregations must retain dimensions needed for analysis.

## 8. Evaluating Log and Trace Coverage

### 8.1. Logs

Check:

- Timestamp;
- Service/environment/region;
- Level/status;
- Message;
- Trace ID/span ID;
- Parsing/structured fields;
- Redaction/PII;
- Retention;
- Query filters and limits.

LogQL example:

~~~logql
{service_name="checkout", environment="prod"}
| json
| level="error"
~~~

Use only labels/fields present in your actual log schema.

### 8.2. Traces

Check:

- Trace propagation;
- Service/resource attributes;
- Parent-child spans;
- Error status/events;
- Duration;
- Sampling;
- Retention;
- Tenant scope.

Illustrative TraceQL example:

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Syntax/attribute support depends on Tempo/TraceQL version.

### 8.3. Correlation

Trace IDs in logs must open matching traces; service/environment/time context must stay aligned. When using exemplars, verify exemplar label mappings and trace availability.

### 8.4. Never Assume Every Request Has a Trace

Sampling, export drops, and retention mean traces may be absent. Dashboards should expose those limits, provide fallback search, and avoid broken links.

## 9. Evaluating UX and Readability

### 9.1. Hierarchy

The initial viewport should immediately answer:

1. What state is the system in?
2. What is abnormal?
3. Where is the blast radius?
4. What is the next step?

### 9.2. Panel Titles

Titles should state metric, scope, and unit. "Latency" is vague; "Checkout request latency p95 (seconds)" is clear.

### 9.3. Legends and Axes

Check that series labels distinguish service/region cleanly; axes show clear units and scales; legends stay concise without obscuring charts.

### 9.4. Thresholds and Colors

Colors must share consistent meaning backed by text/state labels. Never rely solely on red/green to convey health.

### 9.5. Table Usability

Check sorting, column order, truncation, links, pagination, and readability with many rows. Never dump thousands of rows when operators need Top N.

### 9.6. Time Controls

Time range and timezone must stand out clearly so viewers know whether they see Last 15m, Last 24h, or an absolute incident window.

### 9.7. Variables

Sensible defaults, clear labels, dependencies free of empty-option traps. Selecting All must not trigger runaway queries.

### 9.8. Responsiveness and Accessibility

Check target viewports, contrast, text legibility, keyboard navigation, and non-color cues. Note explicitly if mobile viewports are out of scope.

## 10. Evaluating the User Journey

A complete dashboard supports a continuous end-to-end journey, not isolated widgets.

~~~mermaid
flowchart TD
    A["Open overview"] --> B["Check freshness and SLO"]
    B --> C["Identify affected service"]
    C --> D["Set incident time window"]
    D --> E["Open service detail"]
    E --> F["Inspect logs"]
    F --> G["Open matching trace"]
    G --> H["Inspect failing span"]
    H --> I["Record evidence and action"]
~~~

### 10.1. Count Interactions

Track clicks, manual re-typing of service/time, tab switches, and time-to-evidence. Reduce friction with context-carrying links while keeping verification steps intact.

### 10.2. Never Lose Context

Across dashboard and data source transitions, verify preservation of:

- Environment;
- Service;
- Region/cluster;
- From/to;
- Trace ID;
- Tenant/organization.

### 10.3. Links Must Land on Valid Targets

Verify UID, folder, data source UID, URL encoding, and permissions. A neat link landing on No data or the wrong tenant is a FAIL.

### 10.4. Fallback Workflows

If exemplars are unavailable, users can pivot to logs by service/time. If traces were sampled out, dashboards should state trace unavailable while retaining log evidence.

## 11. Scenario Testing

Prepare scenarios with explicit expected outcomes before opening the dashboard.

| Scenario | Situation | Expected Dashboard Behavior |
|---|---|---|
| S-01 | Healthy baseline | RPS/errors/latency within baseline |
| S-02 | Checkout 5xx spike | Service stands out, accurate error ratio |
| S-03 | Slow Payment dependency | p95/dependency signals rise |
| S-04 | Zero traffic | Distinct from No data |
| S-05 | Prometheus scrape fails | Freshness/target health alerts |
| S-06 | Loki logs lack trace ID | Correlation gap recognized |
| S-07 | Trace sampled out | Trace unavailable explained clearly |
| S-08 | Recent deployment | Annotation aligns accurately |
| S-09 | Viewer lacks data source permission | Clear Access denied |
| S-10 | Broad `All` variable | Query/repeat load remains controlled |
| S-11 | Overly narrow time range | Sparse samples explained |
| S-12 | Query timeout | Explicit error state, never stale cached numbers presented as current |

### 11.1. Scenarios Need Verifiable Inputs

Each scenario requires:

- Controlled input/fixture or known historical event;
- Time range;
- Expected values/states;
- Expected links;
- Expected permissions;
- Pass/fail criteria.

### 11.2. Never Break Production Just to Test

Use lab/staging or controlled replay fixtures. Never trigger outages, synthetic load spikes, or sensitive data leaks on production merely to evaluate a dashboard.

## 12. Evaluating Explore and Drill-Down

### 12.1. Explore as an Investigation Tool

Verify users can launch Explore, keep query/time context, and iterate ad hoc. Dashboards need not embed every raw log line or trace if Explore forms an explicit next step.

### 12.2. Query Context

When pivoting to Explore, verify data source UID, query, time range, and variables carry over accurately.

### 12.3. Query Scope

Logs/traces must stay scoped by service/environment/time/tenant. Avoid defaulting to 24-hour full-tenant searches unnecessarily.

### 12.4. Data Links

Test placeholders, URL encoding, field names, and null/empty handling. Keep credentials/PII out of URLs.

### 12.5. Evidence Capture

On-call needs clean ways to capture trace IDs, log timestamps, span statuses, queries, and time ranges for peer reproducibility.

## 13. Evaluating Performance and Load

### 13.1. Measurement Layers

| Layer | Measurements |
|---|---|
| Browser | Time to usable, render duration, memory |
| Grafana | Dashboard/API/query orchestration latency |
| Datasource | Request duration, errors, queues |
| Backend | Query duration, CPU, memory, samples/bytes |
| Data volume | Series, points, rows, logs, spans |
| User workload | Sessions, refresh interval, concurrency |

### 13.2. Baseline

Record Grafana/plugin/backend versions, absolute time range, variables, viewport, user role, cache state, and concurrent sessions.

### 13.3. p50 / p95

Measure repeatedly and report p50/p95. One fast warm load never proves consistent performance.

### 13.4. Refresh Load

If $N$ is logical query executions per refresh tick, $T$ is refresh seconds, and $U$ is active sessions:

\[
Q_{\text{minute}}\approx U\times N\times\frac{60}{T}
\]

This is a logical estimate—not HTTP request counts or CPU utilization. Measure backend resource usage separately.

### 13.5. Resolution and Cardinality

Audit Max data points, query step, rate window, series count, transformations, and repeated content. Never coarsen steps so aggressively that incident spikes disappear just to speed up rendering.

### 13.6. Performance Budget

Teams set budgets against SLOs and infrastructure. For example, a lab might target first useful overview under 3 seconds, marked explicitly as a practice target rather than a Grafana guarantee.

## 14. Evaluating Permissions, Privacy, and Governance

### 14.1. Persona Tests

Test realistic personas at minimum:

- Viewer / on-call;
- Editor / service owner;
- Admin / platform operator;
- Service account / provisioning identity.

### 14.2. Datasource Permissions

A Viewer may view the dashboard yet remain blocked from querying a data source. Verify data source access and tenant scope per role.

### 14.3. Variables Are Not Security Controls

Hidden variables, dashboard filters, and link parameters never replace backend authorization.

### 14.4. Privacy

Verify logs/traces/labels never leak:

- Access tokens;
- Passwords;
- Payment data;
- User PII;
- Out-of-scope internal hostnames/URLs;
- Unauthorized tenant identifiers.

### 14.5. Exports

Raw CSV exports can reveal fields hidden in panel views. Test export permissions and privacy separately.

### 14.6. Ownership

Record owner, reviewer, escalation contact, source revision, provisioning path, and review cadence. Ownerless dashboards quickly go stale.

## 15. Evaluating Annotations, Links, and Actionability

### 15.1. Annotations

Deployment/incident markers need exact timestamps, environment, and scope. Misaligned markers mislead root-cause hunts.

### 15.2. Runbook Links

Links must open the current runbook matching the service, and target users must hold read permissions.

### 15.3. Actionability

Dashboards should tell on-call what to do next via panel descriptions, links, or runbooks—never merely flashing red without diagnostic direction.

### 15.4. Correlation Is Not Causal Proof

A deployment coinciding with an error spike is only a clue. Cross-check logs/traces, dependency metrics, and related changes before concluding.

## 16. Scoring Rubric

Score each category 0–4, then weight into a total score.

| Score | Level | Description |
|---:|---|---|
| 0 | Absent | Missing or non-functional |
| 1 | Weak | Present yet flawed/hard to use, lacks evidence |
| 2 | Partial | Partially functional with significant gaps |
| 3 | Meets | Meets requirements backed by evidence |
| 4 | Strong | Strong execution with edge-case tests and clear operations |

### 16.1. Weights

| Category | Weight |
|---|---:|
| Relevance / decision coverage | 20% |
| Data correctness / freshness | 25% |
| UX / user journey | 15% |
| Investigation / correlation | 15% |
| Performance / reliability | 15% |
| Security / governance | 10% |
| **Total** | **100%** |

### 16.2. Formula

With category ratings from 0 to 4:

\[
Score=\sum_i Weight_i\times\frac{Rating_i}{4}
\]

The result falls on a 0–100 scale.

### 16.3. Scoring Example

| Category | Weight | Rating | Weighted Points |
|---|---:|---:|---:|
| Relevance | 20 | 4 | 20 |
| Correctness | 25 | 3 | 18.75 |
| UX | 15 | 3 | 11.25 |
| Investigation | 15 | 2 | 7.5 |
| Performance | 15 | 3 | 11.25 |
| Security | 10 | 4 | 10 |
| **Total** | **100** | | **78.75/100** |

### 16.4. Suggested Lab Acceptance Thresholds

- 90–100: Strong acceptance;
- 80–89.99: Accept;
- 70–79.99: Conditional accept with remediation owner and deadline;
- Below 70: Reject; remediate and retest.

These thresholds are this lab's rubric, not Grafana standards or mandatory organizational policy.

### 16.5. Critical Gates

A high total score never excuses a critical failure. All gates below must PASS:

- Accurate query/metric semantics on critical panels;
- Viewer can complete the on-call workflow;
- Zero tenant isolation or data privacy violations;
- Investigation links open the exact target data/tenant;
- No data/stale states never render as Healthy;
- Tier 0 dashboards meet performance budgets and stay usable;
- Clear owner and source of truth exist for production dashboards.

If any critical gate FAILS, the final verdict is Reject or Blocked until fixed.

## 17. Classifying Findings and Prioritizing Remediation

| Severity | Meaning | Example | Action |
|---|---|---|---|
| Critical | Wrong decisions, data leak, or unusable | Broken error ratio, cross-tenant leak | Block release |
| High | Breaks major workflow | Broken trace link or Viewer access | Fix before acceptance |
| Medium | Hurts usability/performance | Cluttered legend, query over budget | Assign owner/deadline |
| Low | Minor polish | Unclear title/description | Backlog |

### 17.1. Structured Findings

Record:

- ID;
- Severity;
- Scenario;
- Expected;
- Actual;
- Evidence;
- Impact;
- Root cause or hypothesis;
- Owner;
- Remediation;
- Due date;
- Retest result.

### 17.2. Never Write Just "Panel Broken"

Record panel UID/ID, data source UID, query/refId, time range, variable selection, and expected/actual values so reviewers can reproduce it.

## 18. Evidence Pack

A reviewable evaluation archives sufficient reproducible evidence.

| Artifact | Content |
|---|---|
| Dashboard source | UID/revision/JSON export |
| Environment | Grafana/plugin/backend versions |
| Decision contract | Question/persona/action/SLO |
| Panel inventory | Panels, targets, units, data sources |
| Query evidence | Query Inspector requests/results |
| Data evidence | Golden values, timestamps, labels |
| Scenario results | Input/expected/actual |
| UX evidence | Screenshots/interaction notes |
| Performance | p50/p95, points, series, resource usage |
| Security | Role tests, permission matrix |
| Findings | Severity/owner/remediation |
| Approval | Reviewer/decision/date |

### 18.1. Redact Evidence

Strip secrets, tokens, PII, and sensitive headers. Store raw artifacts inside access-controlled systems per policy.

### 18.2. Reproducibility

Record absolute time range, timezone, variable values, user role, cache state, and source revision. Without these, peers cannot reproduce results.

## 19. Capstone Walkthrough: Checkout Reliability Dashboard

### 19.1. Initial Operational Question

"When production Checkout error ratio spikes, can on-call pinpoint the impacted service/region, gauge impact via RPS/p95, and open the log and trace of a failing request?"

### 19.2. Contract

- Persona: on-call engineer;
- Trigger: error ratio breaches owner-defined threshold;
- Signals: RPS, 5xx ratio, p95, freshness;
- Drill-down: service → Loki log → Tempo trace;
- Context: environment, service, region, time range, tenant;
- Action: isolate failing dependency/operation and trigger incident/runbook;
- Evidence: query, log timestamp, trace ID, failing span.

### 19.3. Baseline Scenario

Steady traffic, low error ratio, p95 within SLO. Dashboard shows fresh data without errors.

### 19.4. Incident Scenario

Inject a payment timeout error in the lab. Expected:

1. Checkout error ratio climbs;
2. p95 climbs;
3. Service detail isolates checkout/payment;
4. Logs display error messages and trace IDs;
5. Tempo opens traces by ID;
6. Payment span shows matching error/duration;
7. Viewer holds right access to inspect data.

### 19.5. Missing Telemetry Scenario

Stop the scrape target or drop `trace_id` in the lab log pipeline. Dashboard surfaces stale/no data or the correlation gap honestly—never Healthy.

### 19.6. Access Control Scenario

Test with a Viewer lacking permission to one data source/tenant. Expect explicit Access denied—never silent fallback to a broader source or data leaks.

### 19.7. Decision

Accept only when all critical gates PASS, weighted score meets threshold, and remaining findings have accepted owners and deadlines.

## 20. Step-by-Step Evaluation Procedure

1. Lock down the operational question and decision contract.
2. Identify personas and dashboard tier.
3. Export source/revision and record environment versions.
4. Build panel/data source/variable/dependency inventories.
5. Map questions to signals, panels, links, and actions.
6. Verify query semantics, units, aggregations, and freshness.
7. Verify logs/traces/correlation.
8. Walk user journeys as Viewer.
9. Run baseline and incident scenarios.
10. Run negative cases: no data, stale, timeout, missing trace, denied access.
11. Measure performance under consistent conditions.
12. Test privacy, RBAC, and tenant isolation.
13. Assemble the evidence pack.
14. Score the rubric and check critical gates.
15. Document findings, owners, and remediation.
16. Fix dashboard and retest affected cases.
17. Reviewer issues accept/conditional/reject decision.
18. Hand over owner, runbook, and review cadence.

## 21. Lab: Evaluating a Complete Dashboard

### 21.1. Prerequisites

- Lab/staging Grafana;
- Checkout or equivalent service dashboard;
- Prometheus data source;
- Loki/Tempo if available;
- Viewer and Editor accounts;
- Query Inspector;
- Incident fixture or known historical window;
- Permission to export dashboards/evidence.

If any data source is absent, evaluate remaining layers and mark `BLOCKED/NOT APPLICABLE` with reasons. Never fabricate results.

### 21.2. Step A — Write the Operational Question

Draft a question specifying persona, scope, trigger, decision, and action. Have reviewers confirm it is testable.

### 21.3. Step B — Build the Inventory

Fill out dashboard metadata, panel inventory, data source UIDs, variables, transformations, links, annotations, and permissions.

### 21.4. Step C — Create the Traceability Matrix

For each question, record panel/query/signal, action, and evidence. Flag gaps.

### 21.5. Step D — Verify Data Correctness

Select an absolute time range. Verify RPS, error ratio, p95, units, labels, numerator/denominator, no data, and freshness.

### 21.6. Step E — Walk the User Journey

As Viewer:
- Open overview;
- Identify service;
- Pick time range;
- Open detail;
- Open logs;
- Open trace;
- Record failing span;
- Open runbook/action.

Record elapsed time and click count.

### 21.7. Step F — Execute Scenarios

Test baseline, error spike, dependency latency, zero traffic, scrape failure, missing trace, timeout, and permission denial.

### 21.8. Step G — Performance

Using fixed time range/variables/viewport, record p50/p95, query errors, series/points, response sizes, and browser render timings. If backend metrics are unavailable, note evidence limitations.

### 21.9. Step H — Security / Governance

Test Viewer/Editor, data source permissions, tenant boundaries, CSV exports, sensitive labels, and dashboard ownership/provisioning.

### 21.10. Step I — Scoring

| Category | Weight | Rating 0–4 | Weighted Score | Evidence |
|---|---:|---:|---:|---|
| Relevance | 20 | | | |
| Correctness | 25 | | | |
| UX | 15 | | | |
| Investigation | 15 | | | |
| Performance | 15 | | | |
| Security/governance | 10 | | | |
| **Total** | **100** | | | |

Compute score using Section 16's formula and verify critical gates separately.

### 21.11. Step J — Remediation

For each finding, record severity, impact, owner, due date, and retest criteria. Never close findings on promises alone.

### 21.12. Step K — Final Decision

Pick one status:

- `ACCEPT`: score meets threshold and all critical gates PASS;
- `CONDITIONAL ACCEPT`: only acceptable findings remain with assigned owners/deadlines;
- `REJECT`: score below threshold or any critical gate FAILS;
- `BLOCKED`: insufficient permissions/environment/evidence to conclude.

### 21.13. Step L — Handover

Record dashboard owner, source revision, runbook, data source dependencies, review cadence, and reporting path when dashboards go stale.

## 22. Evaluation Report Template

~~~text
Dashboard UID:
Title:
Owner:
Revision:
Grafana version:
Datasource/plugin versions:
Operational question:
Persona:
Decision/action:
Scope and time range:
Critical panels:
Data correctness:
Freshness:
User journey result:
Logs/traces correlation:
Performance p50/p95:
Viewer/RBAC:
Privacy:
Critical gates:
Weighted score:
Findings:
Remediation owners:
Final decision:
Reviewer:
Review date:
Next review:
~~~

### 22.1. Reports Must Separate Facts from Assumptions

If backend CPU could not be measured, write `NOT MEASURED`. If exemplars are unconfigured, write `NOT AVAILABLE/BLOCKED`. Never fill gaps with unverified guesses.

### 22.2. Decisions Must Be Traceable

Every major PASS has evidence; every FAIL has a finding; every exception has an approver and deadline.

## 23. Acceptance Matrix

| ID | Item | PASS When |
|---|---|---|
| E-01 | Operational question | Clear persona/scope/trigger/action |
| E-02 | Decision contract | Measurable acceptance criteria |
| E-03 | Inventory | Panels/data sources/variables logged |
| E-04 | Traceability | Questions map to signal/panel/action |
| E-05 | Coverage | No missing mandatory signals |
| E-06 | Query semantics | PromQL/LogQL/TraceQL accurate |
| E-07 | Units | Scale/precision accurate |
| E-08 | Freshness | Stale/no data/zero distinguished |
| E-09 | Aggregation | Does not distort SLOs/percentiles |
| E-10 | UX hierarchy | Key signals stand out |
| E-11 | Legends/titles | Scope/units clear |
| E-12 | Variables | Sensible defaults and valid interpolation |
| E-13 | Time context | `From`/`to`/timezone preserved |
| E-14 | Data links | Accurate destinations and context |
| E-15 | Correlation | Logs/traces match the exact request |
| E-16 | Explore | Workflow continues seamlessly |
| E-17 | Baseline scenario | Expected state confirmed |
| E-18 | Incident scenario | Affected service/error isolated |
| E-19 | Negative cases | No data/timeout/access denied clear |
| E-20 | Performance | Within internal budget |
| E-21 | Concurrency | Multi-viewer impact evaluated |
| E-22 | RBAC | Viewer/Editor scope enforced |
| E-23 | Privacy | Zero sensitive data leaked |
| E-24 | Ownership | Clear owner and source of truth |
| E-25 | Provisioning | Redeploy and revision clear |
| E-26 | Evidence | Reproducible artifacts archived |
| E-27 | Scoring | Rubric and critical gates applied |
| E-28 | Remediation | Findings assigned owners/deadlines |
| E-29 | Retest | Impacted tests re-executed |
| E-30 | Handover | Runbook/review cadence defined |

PASS/FAIL/BLOCKED/NOT APPLICABLE must attach evidence. Critical gates are evaluated independently of the total score.

## 24. Common Mistakes

| Mistake | Consequence | Right Approach |
|---|---|---|
| Evaluating by panel count | Unclear which questions dashboard answers | Traceability matrix |
| Question too vague | Impossible to sign off | Decision contract |
| Reviewing screenshots only | Fails to verify queries/data/permissions | Multi-layer evidence |
| Testing only as Admin | Viewer workflow breaks | Persona tests |
| Assuming numbers shown mean accuracy | Wrong units/aggregations slip through | Golden data / invariants |
| Treating No data as zero | Masks scrape failures | Freshness/state tests |
| Mismatched ratio denominator scope | Wrong percentages | Validate numerator/denominator |
| Averaging per-pod p95s | Broken percentile math | Histogram bucket aggregation |
| Checking only that links open a URL | Drops service/time/tenant silently | Context-preservation tests |
| Trace ID as regular metric label | Cardinality explosion | Exemplars / log correlation |
| Skipping missing-trace tests | Workflow breaks when telemetry drops | Negative scenarios |
| Overly rapid refresh | Adds load without increasing freshness | SLO-aligned refresh |
| Defaulting to `All` | Broad queries/repeats overload backends | Narrow defaults |
| Cache hides stale data | Decisions made on outdated data | Freshness indicators |
| Measuring only average latency | Hides latency tail | p50/p95 |
| Skipping export tests | CSV exposes hidden fields | Export/privacy tests |
| No owner | Dashboard decays stale | Ownership/review cadence |
| Total score masks critical failure | Dangerous dashboard passes | Enforce critical gates |
| Finding lacks an owner | Never fixed | Assign severity/owner/deadline |
| Closing changes without retesting | Regressions slip into production | Retest evidence |

## 25. Self-Assessment Exercises

### Exercise A — Operational Question

Rewrite "Is the system healthy?" into a decision contract with persona, trigger, scope, and action.

### Exercise B — Coverage

A dashboard plots RPS, CPU, and memory without error ratio or latency. Can it answer "is Checkout impacting customers?" Explain.

### Exercise C — Semantics

Error ratio is `0.034` while the panel displays `0.034%`. Determine whether the bug sits in the query or the field unit.

### Exercise D — Freshness

A panel keeps displaying stale values after Prometheus scraping fails. Which extra evidence and state are needed?

### Exercise E — Correlation

Logs contain `trace_id` yet Tempo finds nothing. List hypotheses and inspection order.

### Exercise F — User Journey

Design the step-by-step path from overview to failing span and list the context preserved at each step.

### Exercise G — Scenarios

Define expected outcomes for zero traffic, scrape failure, and query timeout. Why must all three never display identically?

### Exercise H — Performance

A 20-panel dashboard has fast query p95 yet lags in the browser. Which layers should you measure?

### Exercise I — RBAC

Admin opens the dashboard cleanly while Viewer cannot access Loki. Which critical gate fails and what is the release decision?

### Exercise J — Scoring

Compute the weighted score when ratings are Relevance 3, Correctness 4, UX 3, Investigation 2, Performance 3, Security 4.

**Reference answer:** 80/100. Component contributions: `15 + 25 + 11.25 + 7.5 + 11.25 + 10`.

### Exercise K — Critical Gate

A dashboard scores 95/100 yet leaks cross-tenant data. Can it be accepted? Explain.

### Exercise L — Evidence

List minimum evidence letting another reviewer replay an incident scenario.

### Exercise M — Remediation

A data link drops the time range while every panel is accurate. Assign severity, owner, and retest plan.

### Exercise N — Scope

One dashboard serves both on-call response and capacity planning. Split or share? Provide criteria.

### Exercise O — Conditional Accept

When is Conditional Accept appropriate, and what guardrails prevent findings from lingering indefinitely?

## 26. Key Takeaways

**Dashboard evaluation must trace back to the original operational question.** A good dashboard lets the intended persona spot status, isolate blast radius, interpret numbers accurately, and act decisively. Panel counts, aesthetic polish, or clean JSON imports never prove operational usefulness.

Build a decision contract, map questions to signals/panels/actions, verify query semantics and freshness, walk user journeys alongside baseline/incident/negative scenarios, measure performance, test Viewer/RBAC/privacy, and archive reproducible evidence. Score with a weighted rubric while enforcing critical gates independently; bad data, tenant leaks, or broken on-call workflows can never be offset by high UX marks.

After remediation, retest every impacted check and record owner, revision, runbook, and next review date. **Accept only when the dashboard answers the right question, supports the right decision, stays within budget, and provides enough evidence for peers to verify.**
