# Defining Acceptance Criteria Before Building a Dashboard

A Grafana dashboard can look polished, contain many panels, and run valid queries yet still be **incomplete** if on-call engineers cannot pinpoint failing services, managers misunderstand the metrics, or developers cannot verify the underlying data. Therefore, before creating the first panel, agree on **observable and testable acceptance criteria**.

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources—while using **Explore, panels, variables, transformations, signal links, permissions, and provisioning** to support incident analysis. In this context, "dashboard done" does not mean "charts draw cleanly"; it means "supports an agreed set of operational decisions, from input telemetry through investigative actions and post-handover maintenance."

## 1. What Are Acceptance Criteria and Why Define Them Early?

**Acceptance criteria** are concrete conditions under which end users or operational owners accept the dashboard. Each criterion must be clear enough for two independent reviewers to test and largely arrive at the same **pass / fail** verdict.

Distinguish three concepts often confused:

| Concept | Question answered | Example for a payment service dashboard |
|---|---|---|
| **Usage goal** | Who does the dashboard help decide what? | Within 5 minutes, on-call identifies which service drives rising payment errors |
| **Acceptance criteria** | What is observed or tested to confirm the goal? | Has a per-service 5xx error ratio panel, filters by environment, and links to matching logs and traces when trace ID exists |
| **Team Definition of Done (DoD)** | Which technical and handover steps apply to every dashboard? | Queries verified against real data, permissions tested, JSON/provisioning in version control, owner assigned |

**SLOs/SLIs are not dashboard acceptance criteria.** For instance, "99.9% successful requests per month" may be a service quality target (SLO); whereas "panel accurately displays success ratio using the agreed SLI definition, time window, and data source" is a dashboard acceptance criterion.

Designing panels first and asking about acceptance criteria later commonly leads to three failures: collecting many numbers without clear supported decisions, building on low-quality data, and debating "done" based on layout taste instead of evidence.

## 2. Start from Users, Decisions, and Real Scenarios

Before opening Grafana, clarify four questions:

1. **Who will use it?** On-call SREs, developers, service leads, operations managers, or report readers?
2. **What do they need to decide?** Roll back, scale replicas, open an incident, locate timeout root cause, or review SLOs?
3. **Under what conditions do they decide?** Emergency incident response, weekly review meetings, post-deploy checks, or trace-ID debugging?
4. **What evidence do they need to trust it?** Scrape lag, service coverage, logs/traces access, error-ratio definitions, timestamp accuracy?

A concise problem statement can read:

> **User:** checkout on-call engineer.  
> **Scenario:** customers report payment failures after a deployment.  
> **Decision:** tell whether the issue is system-wide or isolated to one service/instance, size impact, inspect failing requests, and route to the responsible team.  
> **Desired outcome:** move smoothly through metrics → logs → traces from the dashboard within the team's agreed time budget.

Every panel request should support at least one decision in this statement. If a metric "looks nice" yet nobody can explain what decision it informs, it does not deserve priority build effort.

### 2.1. Define Scope Up Front

Example **in-scope** items: `checkout` service, `production` environment, HTTP requests, 5xx errors, p95 latency, logs with trace ID, and trace waterfalls. Example **out-of-scope** items: financial reporting, phone-call alerting, tracing batch jobs outside the checkout path.

Scope documentation should specify:

- Environments, clusters, services, and user groups supported.
- Prometheus/Loki/Tempo sources that exist, are missing, or need new instrumentation.
- Desired analysis windows, e.g., 1 hour for triage and 24 hours for comparison.
- Mandatory release blockers versus post-acceptance enhancements.
- Owners responsible for metric definitions, backend operations, content review, and handover acceptance.

**Missing inputs must be logged as dependencies to resolve**, rather than writing acceptance criteria nobody can verify. For example, without `trace_id` in logs, you cannot accept a log → trace journey as ready.

## 3. Writing Criteria in Measurable Form

Good criteria typically follow the structure:

**Under [condition/scenario], when [user] performs [action], [observable outcome] must [measurable/verifiable condition], validated via [source and test method].**

Compare:

| Vague criterion | Testable criterion |
|---|---|
| Dashboard is easy to use | A new on-call engineer finds `checkout` using the `service` variable and identifies the error-ratio panel following the agreed test walkthrough |
| Accurate data | Over the same window, filter labels, and expression, panel values match Prometheus queries in Explore; units and rounding are documented |
| Loads fast | In the test environment on representative data, key panels load within the team's agreed threshold, recorded via measurement |
| Has logs and traces | From a log containing a valid trace ID, a tester opens the matching trace in Tempo when data source and link permissions are granted |
| Secure | Viewer accounts cannot edit the dashboard; data access respects configured and verified permission boundaries |
| Maintainable | Dashboard is managed via the chosen provisioning workflow, version-controlled, with an assigned owner and rehearsed update process |

Not every criterion needs a numeric threshold. Qualitative aspects like "clear labels" can be verified via **scripted usability testing**, such as asking the handover recipient to accurately explain each core panel. When setting latency, load-time, or discrepancy thresholds, teams must **pick values suited to their needs and system conditions** rather than imposing a universal threshold across all dashboards.

## 4. Seven Criterion Categories to Consider

### 4.1. Data Accuracy and Completeness

Ask: "Do these measurements accurately represent what they claim?"

- **Source:** Which data source supplies each metric, log, and trace; what is its UID/config name; which environment?
- **Definition:** Is error rate 5xx / total HTTP requests, or does it include 4xx? Which histogram supplies p95? Are units seconds, milliseconds, bytes, or requests/sec?
- **Labels:** Do `service`, `namespace`, `cluster`, and `environment` exist, stay complete, and match dashboard variables?
- **Timing:** Does actual data span match the time range? How are timestamps, display timezones, and ingestion lag handled?
- **Edge cases:** Zero requests, backend outages, counter resets, logs lacking trace IDs, newly onboarded services with no data yet.

Example: a criterion "error rate displays accurately" must specify the denominator. Summing 5xx without dividing by total requests yields *error count*, not *error ratio*. Conversely, an empty denominator yields *No data*, not necessarily 0%.

### 4.2. Question-Answering Capability and Navigation

Panels must move users from overview to cause:

- Overview shows **impact**: traffic volume, error ratio, latency.
- Filter by **service, environment, cluster** as needed; each variable accepts only values valid for queries.
- Distinguishes charts for **current values, averages, p95, cumulative totals**.
- Provides paths to **Explore** or detail panels for verification; offers data links or navigation to logs/traces when sources support them.
- Empty states and labels clearly indicate **no data** instead of leading viewers to assume health.

An individual panel can be accurate yet the dashboard still fails if the investigation flow forces users to guess metric names, copy trace IDs manually, or update five filters by hand.

### 4.3. Multi-Signal Observability and Correlation

For incident-investigation use cases, specify requirements for metrics, logs, and traces separately:

| Signal | User outcome needed | Acceptance condition |
|---|---|---|
| Metrics — Prometheus | Spot onset time and spike size for errors/latency | Clear query, accurate metric type and unit, matches Explore |
| Logs — Loki | Find relevant messages in the same time window | Stream/line filters match ingested labels; timestamps and bodies visible |
| Traces — Tempo | Inspect path and span durations for a concrete request | Valid traces openable by ID or TraceQL where backend supports it |
| Cross-signal links | Move from aggregate view to request-level detail | Data links, derived fields, exemplars, or correlation links configured and tested end-to-end |

Never write "clicking traces always works" when sampling can drop traces or logs lack trace IDs. State cleanly: **"For logs carrying a valid trace ID still retained in Tempo and accessible to the viewer's account, the link opens the matching trace."**

### 4.4. Visual Presentation and Chart Semantics

Accept the details that shape decisions:

- Titles and descriptions state quantity, scope, and unit: "HTTP 5xx rate (%) — checkout."
- Time series use proper time axes; Stats use appropriate reduction modes; Tables have readable columns and sort order.
- Units match query output (e.g., seconds values are not labeled milliseconds).
- Legends distinguish series when a panel displays multiple services or instances.
- Thresholds, colors, and value mappings are documented; viewers do not rely solely on color to read status.
- *No data*, *Error*, and *Zero* states are visually distinct.

A red threshold inside a panel is purely visual—it **does not automatically create a Grafana Alerting rule**. If the team needs proactive alerts, create a separate alerting requirement with evaluation rules, thresholds, contact points, and testing steps.

### 4.5. Interactive Experience

- Variables have sensible defaults and consistent names and filtering across panels.
- *All* and multi-value selections are tested; queries using regex matchers use the right operators.
- Default time range fits the scenario; zooming and time changes do not break queries.
- Dashboard/data links forward service, environment, and time range as required.
- Layout remains readable at the team's typical screen width; text and labels are not awkwardly truncated.
- Refresh interval meets monitoring needs without exceeding query budgets.

### 4.6. Permissions, Security, and Operations

- Viewers only access dashboards, folders, and data sources they are authorized to use.
- Viewer/editor/admin roles are tested with **representative role accounts**, not solely admin accounts.
- Granular data source permissions depend on Grafana version, edition, and RBAC setup; never assume identical permission support across environments.
- Never embed tokens, passwords, or secret connection strings in dashboard JSON, queries, variables, or screenshots.
- Assign a dashboard owner, review cadence, data-source outage guidance, and update-frequency expectations.

### 4.7. Performance, Deployment, and Maintainability

- Define acceptable load/query latency limits against **representative datasets, time ranges, and concurrent viewers**.
- Avoid wide scans, high-cardinality queries, or overly frequent refreshes; verify using Query Inspector and backend monitoring.
- Use stable dashboard UIDs and repeatable deployment; match data source UIDs/mappings across environments.
- If using **provisioning**, manage dashboard/data source configs via the team's chosen workflow and verify after updates; never rely on ad hoc UI edits as the sole source of truth.
- Document how to update queries, variables, links, permissions, and how to roll back faulty releases.

## 5. Acceptance Criteria Template Before Opening Grafana

Instead of writing a vague bullet list, build a **traceable acceptance matrix**. Each row should carry an ID, user value, test condition, evidence source, priority, and approver.

| Field | Meaning | Illustrative value |
|---|---|---|
| Planned dashboard / UID | Management identifier | `checkout-operations` |
| Target user | Who accepts the scenario | Checkout on-call |
| Decision supported | Reason for existing | Separate service-wide failure from single-instance failure |
| Priority | Release blocker vs. improvement | Must / Should / Later |
| Data source dependencies | Required backends and telemetry | Prometheus + Loki + Tempo |
| Criterion ID | Tracking key for feedback/evidence | `AC-01` |
| Test method | Execution steps and expectation | Compare panel query against Explore over same time range |
| Evidence | Proof of passing | Query Inspector output, comparison results, screenshots, config version |
| Owner | Responsible person | Service owner + ops reviewer |
| Status | Result per test cycle | Untested / Pass / Fail / Blocked |

A minimal YAML spec can look like:

```yaml
dashboard:
  title: "Checkout Operations"
  uid: "checkout-operations"
  audience: "Checkout on-call"
  decision: "Determine scope and preliminary cause when HTTP 5xx rises"
  environments: ["production"]
  primary_time_range: "1h"
  data_sources:
    metrics: "Prometheus"
    logs: "Loki"
    traces: "Tempo"
acceptance:
  - id: "AC-01"
    priority: "Must"
    statement: "Per-service 5xx rate renders per agreed definition"
    evidence: "Compare PromQL against Explore over identical time range"
    owner: "Checkout team"
  - id: "AC-02"
    priority: "Must"
    statement: "Can filter by service and environment"
    evidence: "Test single value, multiple values, and empty match"
    owner: "On-call reviewer"
  - id: "AC-03"
    priority: "Must"
    statement: "Logs with valid trace ID open matching trace in Tempo"
    evidence: "End-to-end check using test request carrying trace ID"
    owner: "Observability team"
```

This is a **requirements specification template**, not a Grafana provisioning file ready for direct import. Naming, deployment paths, and data source UIDs must follow your actual environment.

### 5.1. Enforcing the "Evidence Before Pass" Rule

For each criterion, record **test conditions**, **verifier**, and **link/artifact of evidence**. For example:

- **Pass:** reviewer executed the scenario in the target environment, logged output, and approved.
- **Fail:** observed behavior diverged from expectation or query semantics were wrong.
- **Blocked:** missing metrics, missing trace IDs, ungranted permissions, or unavailable backend; log the dependency and assignee.
- **Untested:** no evidence yet. Never mark "pass" merely because the panel exists.

Recording "blocked" prevents data gaps from being disguised as "dashboard layout isn't ready."

## 6. Complete Example: Criteria for the Checkout Dashboard

Suppose the team wants to detect payment incidents using a dashboard combining Prometheus, Loki, and Tempo. Metric and label names below **are illustrative only**; replace them with actual instrumented names stored in your backends.

### 6.1. Target Outcomes

**Scenario:** after a deployment, `checkout` HTTP 500s rise. On-call must determine when the incident started, affected ratio, which request group times out, and inspect traces of failing requests stored in Tempo.

**Agreed definitions:**

- **Error ratio:** HTTP 5xx requests / total HTTP requests in the same window; unit percent.
- **Latency p95:** 95th percentile of HTTP request duration from instrumented histogram; unit seconds or milliseconds, configured consistently.
- **Logs:** log lines carrying `service_name="checkout"` and error payloads matching actual collection format.
- **Trace:** trace ID propagated from request context into logs; Tempo retains matching data within retention limits.

### 6.2. Queries to Pre-Verify

**HTTP 5xx ratio (%), with illustrative counter:**

```promql
100 *
sum(
  rate(http_server_requests_total{
    service="checkout",
    status=~"5.."
  }[$__rate_interval])
)
/
sum(
  rate(http_server_requests_total{
    service="checkout"
  }[$__rate_interval])
)
```

Note explicitly: if there are no requests or samples are missing, the output may be empty/undefined; never interpret *No data* as 0% errors. If zero-traffic periods need special handling, decide and document that rule in the metric definition.

**p95 request latency for classic histogram:**

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_request_duration_seconds_bucket{
      service="checkout"
    }[$__rate_interval])
  )
)
```

This query requires a histogram with `le` buckets and only works when the exporter emits that exact metric. For native histograms or summaries, adapt the expression. Reconcile semantics in Prometheus/Explore before choosing panel units.

**Logs in Loki:**

```logql
{service_name="checkout"} |= "timeout"
```

This filters by stream label and substring. If your real system uses `app` or `service`, or logs JSON requiring field filters, update the query accordingly. Metrics label `service` does not automatically match logs label `service_name`.

**Traces in Tempo:**

```traceql
{ resource.service.name = "checkout" }
```

Beyond TraceQL search, you can look up directly by trace ID copied from logs if Tempo retains the trace. Log → trace navigation requires derived fields/data links aligned with log structure and the Tempo data source.

### 6.3. Sample Acceptance Criteria Matrix

Numeric values below are **illustrative requirements invented by a hypothetical team**, not default limits or performance guarantees from Grafana.

| ID | Must/Should | Specific acceptance condition | Evidence |
|---|---|---|---|
| **AC-01** | Must | Dashboard has traffic (req/s), error ratio (%), and p95 latency panels; titles, units, and math match approved definitions | Run equivalent query in Explore with matching time range and filters |
| **AC-02** | Must | `environment` and `service` variables filter related panels properly; test single service, multi-service if supported, and a non-matching value | Record results for each case |
| **AC-03** | Must | When 5xx appears in test data, onset time is visible and responders can drill down to logs in matching time/service context | Known incident replay or controlled test data |
| **AC-04** | Must | Given a test log with a valid trace ID retained in Tempo, that exact trace opens; missing trace IDs fail clearly | Log tested ID, match opened trace |
| **AC-05** | Must | Viewer account reads the dashboard per granted rights and cannot edit; unauthorized accounts cannot view restricted data | Test with representative role accounts |
| **AC-06** | Must | When a data source disconnects or returns empty results, viewers distinguish query errors from missing data without fake "healthy" displays | Test broken query and empty time range |
| **AC-07** | Should | In the team's representative environment and load, core panels render within agreed latency target, e.g., ≤ 3 s at p95 across test runs; record measurement conditions | Repeatable measurements noting time range and user count |
| **AC-08** | Must | Dashboard is stored per chosen workflow; re-applying provisioning succeeds while preserving target UID and data source mappings | Version-controlled config and test deployment output |
| **AC-09** | Should | A first-time on-call user accurately answers three questions: which service failed, when, and where to investigate next | Scripted test sheet and user feedback |

To prevent criteria from being "gamed," test both normal data **and** negative cases: zero traffic, missing service metrics, expired trace retention, mismatched variable labels, unauthorized users. Negative cases must have **pre-written expectations**, not post-hoc rationalizations.

### 6.4. Given–When–Then Acceptance Scenarios

Part of the criteria can be written as reproducible scenarios:

```gherkin
Scenario: Investigating HTTP 5xx errors across metrics and logs
  Given Prometheus has checkout request metrics
  And Loki has checkout error logs in the same time window
  When the on-call engineer opens the Checkout Operations dashboard
  And selects environment=production, service=checkout
  And selects the incident time window
  Then the error ratio panel displays the 5xx rate per definition
  And the engineer can open matching logs to investigate

Scenario: Opening a trace from a log entry
  Given a log entry contains a valid trace ID
  And Tempo still retains the trace with that ID
  And the user account has read permissions for the related sources
  When the engineer clicks the trace link in the log
  Then Grafana opens the matching trace in Tempo

Scenario: Zero incoming requests
  Given there is no request data in the active time window
  When the engineer views the error ratio panel
  Then the panel does not claim 0% errors when actual data
       cannot support that conclusion
```

Scenarios are meaningful only with **reproducible test data**, appropriate test accounts, and clear expectations. Gherkin above is plain-text behavioral specification; automation requires separate tooling and test harness setup.

## 7. Mapping Requirements to Grafana Implementation and Checks

Once criteria are set, map them to concrete Grafana components:

| Requirement | Grafana component / activity | Verification |
|---|---|---|
| View error level over time | Time series panel + PromQL `rate()` and ratio formula | Compare query in Explore, check unit (%) and time range |
| Filter multiple services | Dashboard variables + proper query matchers | Test single/multi-select and *All* if used; inspect actual query |
| Compare multi-query results | Panel query targets, transformations, field options | Check data frames, join keys, and before/after transformation output |
| Investigate error logs | Loki data source + Explore/Logs visualization | Test filters matching real labels, timestamps, and payloads |
| Open traces | Tempo data source + derived field/data link/exemplar where present | End-to-end test with known trace ID |
| Block unauthorized access | Folder/dashboard permissions, RBAC, backend controls | Sign in using role-specific accounts |
| Repeatable deployment | Dashboard JSON/provisioning or chosen API/IaC flow | Apply config in test environment and verify UID/panels |
| Prove performance | Query Inspector and environment timings | Inspect query duration, payload size, refresh frequency |

**Never make a transformation the criterion instead of the outcome.** For instance, "has a Reduce transformation" only confirms configuration; the true criterion is "Stat panel displays the latest value of the selected series with the right unit." A well-crafted query may need no transformations at all.

Similarly, **do not force every dashboard to include Prometheus, Loki, and Tempo**. If the use case is solely storage capacity monitoring, traces may be unnecessary. In the checkout example, the three-signal workflow is mandatory because the goal requires request-level tracing.

## 8. Acceptance-Driven Design Sequence

```mermaid
flowchart TD
    A["Users + decisions to support"] --> B["Scope, data sources, and dependencies"]
    B --> C["Metric / log / trace definitions"]
    C --> D["Coded acceptance criteria with test methods"]
    D --> E["Storyboard: layout and drill-down flow"]
    E --> F["Test queries in Explore"]
    F --> G["Build panels, variables, and links"]
    G --> H["Run scenarios + edge cases"]
    H --> I{"All Must criteria passed?"}
    I -->|No| J["Log bugs / dependencies, fix, retest"]
    J --> H
    I -->|Yes| K["Hand over, set permissions, provisioning, owner"]
```

This sequence catches **missing instrumentation or flawed data definitions before investing effort in layout**. Storyboards can be sketched early, yet completion happens only once every investigative flow is verified against real data.

### 8.1. Prioritization and Scope-Change Rules

When stakeholders request extra panels mid-build, ask:

1. Does the panel serve an existing decision or introduce a new one?
2. If added, **which acceptance criteria change or get added?**
3. Are the data and verifier ready?
4. Is this a **Must** release blocker or a **Should/Later** backlog item?

You do not need to wait for a "visually perfect" dashboard to ship, yet every **Must** criterion for the target version must have passing evidence or an approved, transparent scope adjustment. Blocked criteria must never be marked passed just to hit a schedule.

## 9. Common Mistakes That Fail Acceptance

### "The panel renders, so we're done"

A plausibly shaped curve can still use wrong units or filter the wrong environment. Acceptance must verify sources, definitions, and reconciled results.

### "Data showed up in the demo, so data is always there"

Telemetry depends on collectors, scrape intervals, retention, sampling, permissions, and query windows. Include missing-data criteria and verify diagnostic clarity.

### "Error rate is below threshold, so the dashboard passes"

Service quality and dashboard correctness are separate. When a service is severely broken and the dashboard reports it accurately, the dashboard **passes acceptance** while operations handles the outage.

### "Every user has admin permissions"

Testing solely as admin hides permission bugs and broken data links for actual on-call responders. Test with target roles and data scopes.

### "Drawing one sample trace proves linking works"

A trace existing in Tempo does not mean every log carries a trace ID or Tempo retention matches. Test starting from logs with real IDs and verify behavior for nonexistent IDs.

### "Saved in the Grafana UI means production-ready"

If dashboards are managed via provisioning files or GitOps, verify how changes are persisted and redeployed. If automated deployment overwrites UI edits, establish the single source of truth and update ownership.

## 10. Pre-Build Checklist

Use this checklist during requirements sign-off. Check each box only once concrete details are documented.

- [ ] **Users, decisions, and incident scenarios** the dashboard must serve are identified.
- [ ] **Scope** is agreed: services, environments, time frames, mandatory items, and explicit exclusions.
- [ ] **Data sources** are inventoried and existing metrics/logs/traces or instrumentation confirmed; missing data logged.
- [ ] **SLI/metric definitions** locked: denominator, time window, aggregation, unit, filter labels, and *No data* handling.
- [ ] **Investigation journey** mapped across Explore, panels, variables, and log/trace links where required by the use case.
- [ ] **Coded criteria table** prepared with Must/Should priority, observable expectations, evidence, and sign-off owners.
- [ ] **Access roles, deployment/provisioning model, owner, and realistic performance targets** defined.
- [ ] **Normal and edge-case test scenarios**, test data, and result-recording method prepared.

Once this checklist is complete, the team can build the dashboard toward an unambiguous finish line. At handover, evaluate not by panel count, but by **support for accurate decisions, trustworthy data, and passing evidence against agreed acceptance criteria**.
