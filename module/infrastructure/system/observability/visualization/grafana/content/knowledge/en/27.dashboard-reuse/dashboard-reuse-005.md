# Assessing Impact When Changing a Panel Used by Multiple Dashboards

> **Chapter:** Dashboard Reuse  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal correlation links, permissions, and provisioning to analyze system incidents.

The SRE team maintains a panel named **Checkout | Error ratio**. The panel appears on the Checkout team's dashboard, the system-wide on-call dashboard, and the operations summary dashboard. An editor modifies the PromQL to drop the `instance` label, changes the error ratio unit, and clicks Save. On the open dashboard, the chart looks reasonable. Yet on another dashboard, the `service` variable is missing and the Data link fails to pass `instance`; on the on-call dashboard, thresholds start turning red even when the error ratio is tiny. A seemingly local edit becomes an incident across multiple screens.

In Grafana, this happens when a panel is created as a **Library panel**—a shared panel resource. According to Grafana documentation, **changes to a Library panel after saving are reflected in all places where it is used**. That is a major advantage for consistency, yet simultaneously creates a **blast radius**: the scope of dashboards, teams, and workflows affected by a single change.

This lesson focuses on answering four questions before every edit:

1. Is the panel a shared Library panel or an independent copy?
2. Which dashboards currently reference this panel, and who relies on their output?
3. Where does the change touch contracts for data, presentation, interaction, time, or access permissions?
4. How do we test, roll out, monitor, and roll back without breaking the remaining dashboards?

**Learning outcomes:** Learners can find all dashboards using a Library panel; list affected stakeholders; classify risk levels; inspect dependencies on variables, data sources, field labels, and transformations; test Prometheus/Loki/Tempo scenarios; compare global edits with Unlink/Replace; design a change workflow with rollback; and record evidence before handover.

## 1. Understanding the Sharing Mechanism of a Library Panel

A Library panel is a **panel definition that can be referenced by multiple dashboards**. It can contain queries, visualization type, field options, overrides, transformations, and Data links. When someone with permission edits a Library panel and saves changes, dashboards using it receive the new definition.

~~~mermaid
flowchart TD
    LP["Library panel: Error ratio, own UID"] --> A["Dashboard Checkout Service"]
    LP --> B["Dashboard Shared On-call"]
    LP --> C["Dashboard Operations Summary"]
    LP --> D["Dashboard Incident Investigation"]
    LP --> E["Dashboard Team Lead"]
    CH["Modify Library panel and Save"] --> LP
    A --> Q1["Query runs in context A"]
    B --> Q2["Query runs in context B"]
    C --> Q3["Query runs in context C"]
    D --> Q4["Query runs in context D"]
    E --> Q5["Query runs in context E"]
~~~

**One panel definition, many execution contexts.** Dashboards can differ in variables, time range, permissions, data sources, and overall layout. From a governance standpoint, a global change must be tested across **every context group** where the panel is used.

### Three Objects Not to Confuse

| Object | What Is Shared? | When Editing Original |
|---|---|---|
| **Library panel** | Linked shared panel definition | Changes propagate to dashboards using it |
| **Regular Duplicated/Copied panel** | Configuration copy at copy time | Editing one panel does not implicitly edit another copy |
| **Unlinked Library panel** | Independent panel after detaching from library | Subsequent changes to Library panel do not apply to the unlinked copy |

Additionally, a panel using the **Dashboard data source** to reuse another panel's query result within **the same dashboard** is a different mechanism from a Library panel. A Library panel **is not a cache or automatic query-result sharing mechanism** across dashboards.

## 2. What Is Blast Radius?

Blast radius is not just the count of dashboards using a panel. It also includes:

- **Users:** on-call responders, service teams, SRE, product owners, operations management.
- **Data scope:** staging, production, multi-cluster, multi-tenant.
- **Workflows:** on-call monitoring, SLO reviews, log/trace investigation, incident reporting.
- **Timing:** continuous queries with auto-refresh, historical incident reviews, wallboard TV dashboards.
- **Criticality:** a low-traffic reference panel differs from an incident decision-making panel.
- **Reversibility:** adjusting colors/legends is easier to undo than changing metric names/datasources without a backup of the original config.

### Mental Model Formula

~~~text
Actual impact
  = dashboards linked to the Library panel
  × distinct execution contexts
  × severity of the change
  × ability to detect and recover from faults
~~~

This is a risk-reasoning model, **not a technical multiplication computed by Grafana**. A Library panel used by only two dashboards can still carry high risk if both are production on-call screens.

### Example

A p95 latency panel is used on:

| Dashboard | Owner | Typical Variable | Criticality |
|---|---|---|---|
| Checkout — Service — RED | Checkout Team | `service=checkout` | High |
| Payments — Service — RED | Payments Team | `service=payment` | High |
| Shared — On-call — Overview | SRE | `service` allows All | Very High |
| Staging — Performance | Performance Team | `environment=staging` | Medium |
| Incident — Logs and Traces | On-call | `trace_id`/`operation` | High |

Editing the panel from `${service}` to `${application}` can break four out of five dashboards if only one defines the `application` variable. Testing on the one modified dashboard is not enough to declare the change safe.

## 3. Verifying Whether a Panel Is Actually Shared

First, distinguish a **Library panel** from a copied panel:

1. Open the dashboard containing the panel.
2. Inspect the panel menu/Editor to identify Library panel status.
3. Go to **Dashboards → Library panels**.
4. Search by name or filter by folder/type.
5. Open the Library panel details and view which dashboards use it.
6. Compare the name and UID in the catalog with the panel to modify.

According to current Grafana guidance, the **Library panels** page lets you see where a panel is used and open the containing dashboard via the **View panel in ...** link. This is much more reliable direct evidence than manually searching for panel names across every dashboard.

### Common Points of Confusion

- Two panels with the same title are not necessarily linked to the same Library panel.
- A Duplicated panel can look identical to a Library panel yet be an independent copy.
- One dashboard may hold multiple copies of the same panel title while only one remains linked.
- A newly created Library panel requires **Saving the source dashboard** to complete converting the source panel into a shared one per the UI workflow.
- If a Library panel has no consuming dashboards, edits currently propagate to zero dashboards; still check other processes that might add links.

**Names are UI hints; UID/library identity is the information to verify when assessing reference relationships.**

## 4. Building an Inventory Before Editing

Open Library panels → select the panel → view the list of consuming dashboards. For each dashboard, record:

| Field | Reason |
|---|---|
| Dashboard title and UID | Identify precisely, avoiding identically named dashboards |
| Folder and owner | Know who must approve/be notified |
| Environment and cluster | Distinguish staging, production, test |
| Dashboard variables | Identify variable names, single/multi/All, and dependent variables |
| Data source UID | Spot incompatible datasources across locations |
| Dashboard time range/refresh | Check real-time and historical queries |
| Related panel/data links | Spot impacted drill-down flows |
| Audience and criticality | Prioritize testing |
| View/edit permissions | Avoid “works for Admin only” |
| Source of truth | UI, provisioning, API, or IaC |

### Sample Inventory for a Library Panel

~~~text
Library panel name: Shared | HTTP | Error ratio
Library panel UID: [read from actual Grafana]
Library panel folder: Shared Operations
Owner: Observability Platform
Proposed change: [state change]
Reason: [ticket / incident / improvement]

Usage:
  - dashboard UID: checkout-red
    folder: Checkout Team / Service Monitoring
    environment: production
    variable contract: environment, cluster, service
    criticality: high
  - dashboard UID: shared-oncall
    folder: Shared Operations
    environment: multi-cluster
    variable contract: environment, service (multi/all)
    criticality: critical
  - dashboard UID: staging-loadtest
    folder: Performance
    environment: staging
    variable contract: environment, application
    criticality: medium
~~~

These UIDs/owners represent hypothetical scenarios. Do not treat this as an actual system inventory; pull the list from your active Grafana instance.

### Watch Out for Changing Dependency Lists

Between inventory creation and release, a new dashboard may be created that uses that Library panel. Before deploying a major change, reopen Library panels and cross-check the latest usage list. Do not rely solely on a snapshot taken days earlier.

## 5. Boundary Between Shared Definition and Dashboard Context

A Library panel stores the panel definition, yet many query values are determined inside the displaying dashboard.

| Element | Usually Belongs To | Risk When Changing Library Panel |
|---|---|---|
| PromQL/LogQL/TraceQL in panel | Library panel | Changes query across all using dashboards |
| Visualization type | Library panel | May not fit data frames on other dashboards |
| Field overrides, units, thresholds | Library panel | Changes number reading and colors everywhere used |
| Transformations/Reduce | Library panel | May drop/rename fields needed by downstream links |
| Data links | Library panel | Link target and clicked template values change |
| Dashboard variable names/values | Each dashboard | Library panel does not auto-create missing variables |
| Dashboard time range and timezone | Each dashboard | Shared query may yield different results due to different ranges |
| Surrounding dashboard panels | Each dashboard | Comparison meaning may shift even if shared panel works |
| Folder/dashboard permissions | Grafana RBAC | Users may lack view or edit permissions |
| Datasource permissions/tenant | Backend + Grafana | Queries may run against another datasource/tenant |
| Panel position, dashboard navigation | Dashboard layout | Usually not the primary target of Library panel edits |

**Contract rule:** treat a shared panel like an API component: input variable names, data sources, output field/label names, and units are preconditions that dependent dashboards rely on. Breaking part of the contract is a **breaking change**, even if the panel still renders on the source dashboard.

## 6. Variable Contracts: The Most Fragile Point

Suppose a shared panel has PromQL:

~~~promql
sum by (service_name) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service_name=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

The panel implicitly requires:

- The dashboard must have variable `environment`.
- The dashboard must have variable `service`.
- Values must match the metric label `service_name`.
- Matchers using `=~` require interpolation/escaping compatible with Multi-value/All.
- The data source must have metric `http_requests_total` and those labels.
- The time range must be sufficient for `rate()`.

### Proposed Breaking Change

~~~promql
sum by (application) (
  rate(
    http_requests_total{
      env=~"${env:regex}",
      application=~"${application:regex}"
    }[$__rate_interval]
  )
)
~~~

The new query does not merely change a display name. It requires **three new variable/label names**. If existing dashboards only have `environment` and `service`, Prometheus may return No data or query errors from interpolation; if `env` and `application` happen to exist with different meanings, results can be **wrong yet look plausible**.

### Contract Table

| Contract | Before | After | How to Assess |
|---|---|---|---|
| Variable environment | `environment` | `env` | Present on every dashboard using the panel? |
| Variable service | `service` | `application` | Are values and All compatible? |
| Metric label | `service_name` | `application` | Does the new metric have that label? |
| Output series label | `service_name` | `application` | Do legends/data links depend on the old label? |
| Query backend | Prometheus A | Prometheus B | UIDs and permissions on dashboards? |

If you cannot prove all dashboards satisfy the new contract, treat the proposal as a **breaking change**; create a new versioned Library panel, test it separately, or execute a planned migration.

## 7. Configuration Changes Carry Different Risk Levels

| Change | Potential Impact | Failure Example |
|---|---|---|
| Title/description | Low, yet affects recognition | On-call dashboard loses familiar title |
| Colors, legend, line width | Low–Medium | On-call responder misreads critical color |
| Unit/decimals | Medium–High | Error ratio `0.05` displays as `0.05%` instead of `5%` |
| Thresholds/value mappings | High if used for decisions | `0.1%` turns red or `10%` turns green |
| Field overrides | Medium–High | Wrong color/field applied to a series |
| Transformation/Reduce/Join | High | `service_name` field disappears, breaking Data links |
| Query expression / aggregation | High | p95 and error ratio definitions change |
| Metric name/labels | High | No data when dashboards lack new schema |
| Datasource/UID/tenant | Very High | Reads wrong environment or loses permissions |
| Data links/derived context | High | Clicking a service opens logs for another service |
| Visualization plugin/type | Medium–High | New panel type does not support current data frame |
| Query time window / interval | High during incident analysis | Numbers incomparable across dashboards |
| Deleting Library panel | Very High | All referencing dashboards risk failing to display |

These levels are **initial baseline assessments**; adjust according to criticality and the actual dashboard list. Changing a threshold on an on-call dashboard can be riskier than editing a rarely used secondary query.

## 8. A Blast Radius Scoring Rubric for Reviews

To align reviewers, score three dimensions from 1 to 5:

| Score | Reach: Dashboards / Users | Severity: If Broken | Detectability: Spotting Faults |
|---|---|---|---|
| 1 | One lab dashboard, few users | Minor presentation shift only | Clear automated test/preview |
| 2 | One team, a few dashboards | Some panels harder to read | Easy to catch via smoke test |
| 3 | Multiple teams | Partial triage data incorrect | Requires comparing across selectors |
| 4 | On-call / production dashboards | Lost KPI or wrong thresholds | Can fail silently |
| 5 | Widely used / business-critical | Wrong incident decisions, safety risk | Hard to detect, no reference source |

Internal formula example:

~~~text
Risk score = Reach × Severity × Detectability
Minimum score: 1
Maximum score: 125
~~~

Illustrative conventions:

| Risk Score | Suggested Tier | Recommended Action |
|---|---|---|
| 1–15 | Low | Standard review + smoke test |
| 16–45 | Medium | Owner approval, test representative contexts |
| 46–80 | High | Full usage inventory, staged rollout, and rollback |
| 81–125 | Very High | Change window, owner approvals, full regression, post-deploy monitoring |

This is a **lab rubric** proposed by the lesson, not a built-in risk formula/level provided by Grafana. Scores do not replace security/privacy controls.

### Scoring Example

Editing p95 PromQL on a Library panel used across six dashboards, including shared production on-call: Reach=4, Severity=5, Detectability=4, total score **80**. By this rubric, changing the query requires a staged rollout, production-like data testing, and a recovery plan—not merely clicking Save during peak hours.

## 9. Impact on Metrics: A Calculation Bug Can Spread Widely

Calculating error ratio requires **total error rate divided by total request rate**, not taking an unweighted average of per-instance ratios.

PromQL example:

~~~promql
100 *
sum(
  rate(http_requests_total{
    environment=~"${environment:regex}",
    service_name=~"${service:regex}",
    status_code=~"5.."
  }[$__rate_interval])
)
/
sum(
  rate(http_requests_total{
    environment=~"${environment:regex}",
    service_name=~"${service:regex}"
  }[$__rate_interval])
)
~~~

### Illustration Across Two Instances

| Instance | Requests | 5xx Errors | Error Ratio |
|---|---:|---:|---:|
| A | 1000 | 10 | 1% |
| B | 10 | 5 | 50% |
| **Total** | **1010** | **15** | **~1.485%** |

The simple mean of the two ratios is **25.5%**, far off from the service-wide ratio. If someone editing a Library panel switches to `avg by(...)` over per-instance ratios, every dependent dashboard will display wrong numbers together.

### Risk When Changing Units

The query above multiplies by 100, returning `1.485` for `~1.485%`. Grafana has multiple percent unit types depending on scale:

- Values **0 to 1** use the percent format expecting a fraction.
- Values **0 to 100** use the percent unit expecting the actual percentage number.

Changing only the unit without updating the formula can cause the panel to multiply by another 100 when rendering. Check raw query results and displayed numbers on all critical dashboards.

### Counters and Rates

Do not replace `rate(counter[5m])` with viewing the raw total counter directly if the panel means throughput/errors per second. Nor should you switch to `irate` for decisions requiring stable trend lines without proving its effectiveness. Changing a rate window from 5m to 1m makes charts more sensitive to spikes, yet noisier.

## 10. Impact on p95: Do Not Alter Aggregations Incorrectly

For a Prometheus **classic histogram**, service-level p95 is typically calculated as:

~~~promql
histogram_quantile(
  0.95,
  sum by (service_name, le) (
    rate(
      http_server_request_duration_seconds_bucket{
        environment=~"${environment:regex}",
        service_name=~"${service:regex}"
      }[$__rate_interval]
    )
  )
)
~~~

### Changes That Can Cause Errors

- Dropping `le` from `sum by` leaves `histogram_quantile` without required bucket information.
- Renaming `service_name` to another label causes legends/Data links relying on `service_name` to lose values.
- Averaging per-instance `p95` values and calling it service-wide p95 is **not equivalent** to computing p95 from aggregated histogram buckets.
- Switching a metric from seconds to milliseconds without changing the Unit scales latency off by 1000x.
- Using a native histogram query on a classic histogram metric (or vice versa) when the backend does not match.
- Changing bucket/rate intervals can alter percentile shapes and query cost.

### Mind the Data on Each Dashboard

Production dashboards have high request counts so histograms are smooth; staging dashboards with few requests can return No data or wildly jumping quantiles over short windows. A query that looks “fine” in staging does not guarantee production dashboards are right, and vice versa.

## 11. Impact on Logs: LogQL and Data Frames Can Change

A Library panel using Loki:

~~~logql
{environment=~"${environment:regex}", service_name=~"${service:regex}"}
  | json
  | __error__ = ""
  | level = "error"
~~~

If changed to:

~~~logql
{environment=~"${environment:regex}", service_name=~"${service:regex}"}
  |= "error"
~~~

then the query switches from filtering an **exact `level` field** to **substring matching “error” in raw lines**. Lines containing “no errors” will also match. Line counts, alert meanings, and displayed metrics can shift dramatically.

### Dependencies to Check

1. Are Loki stream labels identical between prod and staging?
2. Does the JSON/regexp parser create fields that Table transformations/Data links require?
3. Are query limits and sort directions treated by the dashboard as a **sample list** rather than mistaken for total log event counts?
4. Does Trace ID appear in the log body/structured metadata or as a derived field?
5. Is the dashboard's time range still within Loki retention?
6. Do Loki tenant/datasource UIDs differ across teams?
7. Does the new panel type still support logs display as before?

A shared Logs panel does not automatically mean every dashboard has identical log access permissions. Datasource/backend permissions and tenant configuration must still be verified.

## 12. Impact on Traces and Signal Correlation Links

A Table panel has a Data link from a log/metric row to Tempo:

~~~text
/d/TRACE-DETAILS/trace-investigation?var-service=${__data.fields["service_name"]}&${__url_time_range}
~~~

If the Library panel modifies a transformation so the `service_name` field disappears, the URL will no longer receive the right service. Leaving the Data link in the editor without clicking it on dependent dashboards allows such bugs to slip through.

### Correlation Paths to Distinguish

| Source | Target | Components to Verify |
|---|---|---|
| Prometheus exemplar | Tempo exact trace | Exemplar trace ID label, Tempo datasource, sampling/retention |
| Loki log line | Tempo trace | Loki Derived fields, regex/field, Internal link |
| Tempo span | Loki logs | Tempo Trace to logs config, tags/labels, time shifts |
| Tempo span | Prometheus metrics | Tempo Trace to metrics config, metric labels/query |
| Table/Time series Data link | Investigation dashboard | Field/series label, variable mapping, time range |

Do not assume a trace ID in logs or exemplars guarantees the trace still exists: Tempo sampling/retention may make the trace unfindable even when the link is configured properly.

### If Fields/Labels Change

Before saving Library panel changes, open at least one dependent dashboard with data links, click a real value, and verify:

- The interpolated URL value is the exact service/instance/trace ID, not a raw metric value.
- The `from/to` time range matches the target.
- Destination variables receive values.
- Prometheus/Loki/Tempo queries on the destination dashboard apply the right filters.
- Viewer users have permissions and do not cross tenant boundaries.

## 13. Impact on Transformations and Field Overrides

Transformations alter data frames before visualizations and Data links consume them. Changing transformation order can also alter meaning.

### Example Pipeline

~~~text
Prometheus Query A: Requests by instance
Prometheus Query B: Errors by instance
  → Join by field instance
  → Add field from calculation (error / total)
  → Organize fields (rename/hide/reorder)
  → Field overrides: Unit %, threshold
  → Table with Data link from instance
~~~

### Dangerous Changes

- Joining on `service` instead of `instance` can collapse multiple instances into one row.
- Changing `Error/Total` to `Total/Error` creates meaningless numbers when `error=0`.
- Renaming field label `instance` to `pod` in a transformation can break Data links depending on the old name.
- Hiding the `trace_id` field by removing it from the data frame deprives links of data, unlike merely hiding it visually.
- Using Reduce `Last` instead of `Total` on a time series changes the KPI if the original meaning was period total.
- Changing threshold scales when the query multiplies by `*100` breaks severity colors.
- Plotting raw histogram bucket counters as Time series while labeling it p95 latency is semantically wrong.

### Data Contract Verification Table

| Output Field | Type | Unit | Required For |
|---|---|---|---|
| `instance` | String | None | Legend, Data link |
| `requests_per_second` | Number | req/s | Bar/Stat |
| `error_ratio` | Number | percent 0–100 | Threshold, KPI |
| `p95_seconds` | Number | seconds | Latency chart |
| `trace_id` | String | None | Exact trace link |

Before and after changes, use **Panel → Inspect → Data** to compare field names, types, nulls, and row counts. Then use **Inspect → Query** and **Panel JSON** to compare queries/options. Tab names may differ depending on version and plugin.

## 14. Performance: A Library Panel Is Not a “Query Cache”

A Library panel shares a definition; **it does not mean query results are shared across dashboards**. Each dashboard opening the panel may execute datasource queries according to its own time range, variables, refresh interval, and system caching behavior.

### Load Example

Suppose a Library panel has two PromQL queries:

| Dashboard | Concurrent Viewers | Refresh | Queries/Panel per Refresh |
|---|---:|---|---:|
| Checkout Service | 10 | 30s | 2 |
| Payments Service | 8 | 30s | 2 |
| Shared On-call | 4 | 15s | 2 |
| Operations TV | 2 | 10s | 2 |

Estimated **query request rate** when each viewer has an open page without caching or dedup:

~~~text
Checkout:     10 × 2 / 30 = 0.67 queries/s
Payments:      8 × 2 / 30 = 0.53 queries/s
Shared:        4 × 2 / 15 = 0.53 queries/s
Operations TV: 2 × 2 / 10 = 0.40 queries/s
Total ≈ 2.13 queries/s
~~~

This is an illustrative calculation only; Grafana/browsers/backends may cache, batch, or optimize certain requests. If you modify a panel from one service-aggregated query to a query returning many per-pod/route series, **the cost per query** can jump sharply across all dashboards.

### Changes Requiring Load Assessment

- Expanding query range from 1 hour to 30 days.
- Dropping `cluster` or `service` selectors so queries scan the whole environment.
- Adding `topk` after an expensive calculation without limiting processed volume.
- Adding overly broad regex matchers on high-cardinality labels.
- Switching Loki from aggregated log-metric queries to raw log lines with high limits.
- Adding broad Tempo TraceQL searches without scoping/time bounds.
- Relying on browser transformations instead of proper datasource aggregation.

### Do Not Confuse with the Dashboard Data Source

Grafana has a special **Dashboard data source** allowing one panel to reuse another panel's query result within **the same dashboard** where appropriate. That mechanism differs from Library panels. When editing a Library panel, **do not assume** backend query counts drop just because the definition is shared.

## 15. Security and Permissions of Shared Panels

Library panels are stored in folders; access to them can be controlled by Grafana RBAC and folder permissions. Grafana documentation defines actions such as `library.panels:read`, `library.panels:create`, `library.panels:write`, and `library.panels:delete`.

### Two Permission Layers to Check

1. **Permission to edit/create Library panels:** only maintainers should be allowed to change the shared definition.
2. **Permission to view dashboards and query datasources:** users opening dashboards must hold corresponding access permissions.

A Library panel does not grant extra permissions to Prometheus, Loki, Tempo, or backend tenants. When switching a datasource from `prometheus-staging` to `prometheus-prod`, assess both **information security and data accuracy**, not merely whether the panel renders.

### Real Security Risks

- New query drops `environment`/`tenant` matchers and displays out-of-scope data.
- Panel is linked into a dashboard with broader view access while datasource/backend fails to block unauthorized queries.
- New Data link embeds `trace_id`, `user_id`, API tokens, or sensitive log content into URLs.
- Tooltips/Tables expose labels/fields containing PII or restricted identifiers.
- Someone with Edit on a parent folder inherits edit rights on a Library panel in a child folder.
- Permission changes on a Library panel folder block maintainers from editing or users from using the resource as expected.

**Principle:** do not use hidden dashboard variables, tags, panel titles, or URLs as security boundaries. Real access control must be enforced at Grafana RBAC and the datasource/backend.

### Control Table

| Check | Verified By | Criterion |
|---|---|---|
| Library panel folder owner | SRE/Platform | Clear owner and restricted write permissions |
| Usage dashboards | Dashboard owners | Every dashboard has a reachable contact |
| Datasource UID and tenant | Data platform/Security | No cross-scope querying |
| New Data links | Dashboard maintainer | No secret/PII exposure and right context passed |
| Viewer test | User with on-call-like permissions | Views/queries only authorized data |

## 16. Alerting: Editing a Panel Does Not Mean Editing an Alert Rule

A Library panel is a dashboard presentation and query component. In modern Grafana Alerting, **Grafana-managed alert rules are separately managed alerting resources**. Never assume that modifying a Library panel's PromQL or threshold updates an active alert rule.

Example:

~~~text
Library panel Error ratio:
  Query: 5xx / requests
  Display threshold: 2%

Alert rule CheckoutHighError:
  Evaluation query: separate metric/query
  Condition: ratio > 0.02
  Evaluation interval: 1m
~~~

Raising the Library panel threshold to 5% makes the dashboard look greener, while the alert rule still fires at 2%. The reverse can also happen if the alert rule is updated independently.

### When Changing an Alert-Related Panel

1. Determine whether the panel is used for **visual monitoring** or treated by on-call as reflecting the official alert.
2. Open Grafana Alerting to inspect the actual rule, expressions, labels, and thresholds.
3. Compare queries and units between the panel and the rule.
4. If changing SLI/SLO definitions, raise a separate change for the alert rule with its owner.
5. Check annotations/incident workflows if the dashboard relies on them to explain alerts.
6. Never log “alert updated” just because saving the Library panel succeeded.

## 17. Pre-Change Review Workflow

### Step 1 — Record the Goal

A change must have a verifiable rationale:

~~~text
Change ID: LP-CHG-2026-001
Library panel: Shared | HTTP | Error ratio
Goal: fix error ratio denominator to compute from total requests
Current behavior: unweighted average across instances
Expected behavior: sum(errors) / sum(requests)
Out of scope: no changes to datasource, variables, Data links, thresholds
Owner: Observability Platform
~~~

### Step 2 — Scope Inventory

Open Dashboards → Library panels → select the panel → record every using dashboard, UID, owner, folder, and criticality. Pay attention to rarely opened yet high-impact dashboards, such as incident on-call pages.

### Step 3 — Classify the Change

Mark one or more categories:

- Display only.
- Field/output schema.
- Query semantics.
- Datasource/tenant.
- Interaction/Data link.
- Performance.
- Permissions/security.

If query semantics or output schema changes, **before/after** comparisons with real data are mandatory.

### Step 4 — Define Test Cases

At minimum, test:

- Each critical dashboard or representative context group.
- Each distinct datasource/tenant/label schema.
- Single-value, Multi-value, and All variable states.
- Relative time and absolute incident ranges.
- No data/null/zero and low-traffic cases.
- Data links/correlations from field/series labels.
- Viewer permissions.
- Performance at typical refresh/time ranges.

### Step 5 — Release Decision

If you lack sufficient information about a very critical dashboard, **do not test by editing the production Library panel directly**. Use a candidate Library panel in a lab folder, test on an experimental dashboard, or invite the owner to cross-check first.

## 18. Sample Dependency Matrix: Same Library Panel, Different Contexts

Suppose a Library panel with UID `shared-http-errors` is used by six dashboards:

| ID | Dashboard | Variables | Data Source | Typical Risk |
|---|---|---|---|---|
| P01 | Checkout RED | `environment`, `service` | Prometheus Prod | Right labels and units |
| P02 | Payments RED | `environment`, `service` | Prometheus Prod | Different traffic volume |
| P03 | Shared On-call | `environment`, `service` (Multi/All) | Prometheus Prod | All/regex and high cardinality |
| P04 | Staging Performance | `env`, `application` | Prometheus Staging | Variable name mismatch |
| P05 | Operations History | `environment`, `service` | Prometheus Long-term | Retention and query range |
| P06 | Incident Investigation | `environment`, `service`, `instance` | Prometheus Prod + Tempo | Data links and label propagation |

### Change Assessment Result

A new proposal switches the query from `service_name` to `app`, drops the `instance` label, and changes the unit to milliseconds:

| ID | Valid Query? | Accurate Values? | Data Link Valid? | Decision |
|---|---|---|---|---|
| P01 | Unclear | Needs label mapping | N/A | Do not release |
| P02 | Unclear | Needs label mapping | N/A | Do not release |
| P03 | Risk on All | Needs Multi/All test | Possibly present | Do not release |
| P04 | May fit new variables | Must verify metric label | N/A | Test separately |
| P05 | Unclear | Different retention/unit | N/A | Historical test |
| P06 | Query may run | Uncertain as label dropped | Risk of breaking | Do not release |

Conclusion: **do not update the shared panel in place** before resolving the data contract or planning a migration. A separate candidate panel for P04 might make sense; the remaining dashboards keep the stable version.

## 19. Testing by Data Context

### Testing with Prometheus

Check at least these cases:

| Case | Target | PASS Signal |
|---|---|---|
| Single service | `service=checkout` | Query selects only `checkout` |
| Multi-service | `service=checkout,payment` per UI | Regex interpolation matches multiple values properly |
| All services | `service=All` | Does not accidentally scan other tenants/clusters |
| Zero traffic | Request counter flat | No data/undefined ratio handled transparently |
| Counter reset | Pod restart | `rate()` handles counter resets as designed |
| Low traffic | Staging low request rate | p95/ratio not over-interpreted |
| High traffic | Production peak | Query performance stays stable |
| Absolute time | A historical incident | Query stays within retention and right time range |

### Testing with Loki

Check differing schemas across services:

~~~logql
{environment=~"${environment:regex}", service_name=~"${service:regex}"}
  | json
  | __error__ = ""
  | level = "error"
~~~

If service A logs `level` as a string while service B logs `severity`, a single shared panel cannot filter both accurately. Standardize schemas, branch queries, or accept that the panel cannot truly be shared. Do not “fix” it by substring-matching `error` without checking false positives.

### Testing with Tempo

If the panel contains trace links, test with a valid trace ID from lab data; check datasource/tenant, timestamp, and link. If a trace is not found due to sampling/retention, record the result as **trace unavailable** rather than concluding the link itself is broken.

### Testing with Tables/Time Series

Click the exact field/series label and verify the interpolated URL; for example:

~~~text
/d/service-detail/service-investigation?var-service=${__field.labels.service_name}&${__url_time_range}
~~~

If `service_name` was dropped by a query aggregation, the link may pass an empty value. Do not use `__value.raw` as a service name when it holds a raw RPS/latency numeric value.

## 20. Rollout Options: There Is No “Free” Canary for a Shared Panel

When you Save a Library panel used across multiple places, the update **propagates to all linked instances**. Thus, opening a staging dashboard, editing that same Library panel, and clicking Save cannot be called a “safe canary”: it is still a **global change**.

### Controlled Ways to Test Changes

~~~mermaid
flowchart TD
    OLD["Stable Library panel"] --> USE["Multiple production dashboards"]
    OLD --> COPY["Create separate candidate with different UID"]
    COPY --> TEST["Lab / representative dashboard"]
    TEST --> DEC{"Passed all tests?"}
    DEC -->|"No"| FIX["Fix candidate, leave stable untouched"]
    FIX --> TEST
    DEC -->|"Yes"| CHOICE{"Migration strategy"}
    CHOICE --> A["Edit stable globally, with change window"]
    CHOICE --> B["Replace dashboard-by-dashboard to candidate"]
    CHOICE --> C["Unlink exception dashboard"]
    A --> CHECK["Regression + monitoring"]
    B --> CHECK
    C --> CHECK
~~~

### Strategy A — Update in Place

Suitable if the change is backward-compatible, tested across enough dashboards, has a panel definition backup, owner approvals, and an appropriate rollout window.

### Strategy B — Candidate Version + Replace

Create a new Library panel with a distinct UID (e.g., `shared-http-errors-v2`) in a lab/managed folder; test with representative dashboards, then use **Replace library panel** on each approved dashboard. This bounds impact per dashboard during migration.

### Strategy C — Unlink Exceptions

If a single dashboard has a unique schema/variable and cannot adhere to the shared contract, use **Unlink library panel** to allow independent editing. After unlinking, the dashboard will **no longer receive future updates from the original Library panel**. Clearly document the owner accountable for the exception panel and the risk of drift.

### Never Use Option D — Save First, Check Later

An incompatible change can break multiple dashboards simultaneously before you even know all consumers. For panels used on call or across teams, this approach violates change governance principles.

## 21. Editing and Saving a Library Panel Properly

Per Grafana docs, the basic workflow:

1. Open a dashboard containing the Library panel.
2. Select **Edit**.
3. Open the Library panel editor via the panel menu.
4. Modify the needed queries/options.
5. Check results in the editor, comparing Inspector Data/Query and Data links.
6. **Save Library panel** per the action of your running version.
7. If the dashboard has other changes to persist, run Save dashboard per UI workflow.
8. Open other consuming dashboards, refresh/reload, and verify the new config.
9. Record change ID, approver, release timestamp, and test results.

Button names and editor behaviors may vary across versions. **Do not treat a preview in one dashboard as proof that all consumers are tested.** Save only updates configuration state; it does not prove queries succeed everywhere.

### Creating a New Library Panel When Needed

1. In a lab dashboard, open Edit and the panel menu.
2. Choose **More → New library panel**.
3. Give it a clearly distinct name (e.g., “Error ratio candidate v2”).
4. Choose a managed Library panel folder rather than leaving it randomly in root.
5. Create library panel and then Save the source dashboard.
6. Check the Library panels list to confirm the new UID.
7. Use **Use library panel** to place the candidate on a test dashboard.

Creating a new Library panel from a regular panel converts the source panel into a Library panel; **never accidentally convert a production panel into a candidate when you only meant to test**.

## 22. Unlink and Replace: Controlling an Exception Dashboard

### Unlink

In Grafana UI:

1. Open **Dashboards → Library panels**.
2. Select the shared panel.
3. Choose the dashboard to detach from the usage list, click **View panel in ...**.
4. Enter dashboard Edit mode.
5. Open panel menu → **More → Unlink library panel**.
6. Confirm **Yes, unlink** and Save dashboard.
7. Test editing the original Library panel in lab; the unlinked copy does not receive that change.

After Unlink, the panel on that dashboard is an **independent copy**. Do not list it as “still synced with the library” in the inventory.

### Replace

1. Create and test the new candidate Library panel.
2. Open a dashboard using the old panel.
3. Go to Edit → panel menu → **More → Replace library panel**.
4. Select the new Library panel.
5. Save dashboard.
6. Verify the new panel UID and usage lists of both Library panels.
7. Re-run queries, variables, links, and permissions on the updated dashboard.

Operations may have slightly different names in newer UI versions. Each Replace/Unlink only takes effect once the dashboard is saved and you verify the new state.

### When Not to Unlink?

If you only want to adjust colors or fix a query so all dashboards stay uniform, Unlink creates hard-to-maintain branches. Edit the shared panel in a controlled manner instead. Only Unlink for clear reasons: different schema, different owner, unique requirement, or needing to keep an old version during a migration phase.

## 23. Rollback: Do Not Confuse Dashboard History with Library Panel History

Grafana supports **Dashboard version history**, allowing comparison and restoration of saved dashboard versions. However, when a dashboard **still references the same Library panel UID**, restoring the dashboard version alone **does not guarantee** reverting a modified Library panel definition.

### Preparation Plan Before Changing

- Save the current Library panel definition via an organization-supported mechanism, e.g., permission-controlled JSON/API/IaC source.
- Record the exact Library panel UID, folder, query, and options.
- Record the list of dependent dashboards at deployment time.
- If managed via GitOps/API, create a pull request with a before/after diff and commit ID for reverting.
- Identify who has permission to restore/edit the Library panel.
- Test rollback in lab or maintain a verified runbook.

### If Immediate Rollback Is Needed

1. Confirm the incident began after the Library panel change.
2. Compare before and after query/field outputs.
3. If candidate migration: use **Replace library panel** to switch migrated dashboards back to the stable version.
4. If update in place: restore the **Library panel definition** from the previous saved copy/commit via a supported method; verify UID and references remain intact.
5. Reload all dashboards in the usage list and run smoke tests.
6. Verify real data, not just that the panel renders again.
7. Write a post-incident note and freeze further changes until root cause is found.

### Why Dashboard Restore Is Not Enough?

~~~text
Dashboard A version 10 → references Library panel X
Dashboard A version 11 → references Library panel X

Library panel X changed:
  Query old → Query new

Restore Dashboard A version 10:
  reference is still Library panel X
  X may still carry Query new
~~~

This is a dependency-reasoning model, not a complete description of API schemas across all versions. **Rollback must target the exact resource that changed.**

## 24. Post-Release Monitoring and Error Alerts

After Save, verify **functional regression**, **query regression**, and **user impact**:

| Category | What to Observe | How to Verify |
|---|---|---|
| Functional | Panel has data, right units, and right semantics | Dashboard views + Explore |
| Query | Query errors, timeouts, No data | Inspector, backend query logs/metrics |
| Performance | Query duration, returned series, volume | Inspect Stats and datasource telemetry |
| Interaction | Data links/variables, trace correlation | Click with real data point |
| Security | Viewer/Editor permissions, tenant isolation | Representative accounts/roles |
| Operational | On-call workflows, labels, and thresholds | Owner sign-off, feedback |
| Rollback readiness | Ability to restore old panel | Old definition copy and runbook |

### Signs Requiring Rollback or Pause

- An on-call dashboard displays data from the wrong environment/tenant.
- Error ratio/p95 changed semantics without user notice.
- A critical dashboard loses data or queries fail continuously.
- Links from metrics → logs/traces pass wrong identifiers.
- Backend load rises enough to impact other workloads.
- Required permission levels changed unexpectedly.

“Must-rollback” thresholds are set by the organization; data leaks or wrong permissions must take priority over purely cosmetic color changes.

## 25. Troubleshooting: Errors Appearing on Only a Few Dashboards

| Symptom | Likely Cause | Resolution |
|---|---|---|
| Panel works on Checkout yet shows No data on Payments | Variable/label schema differs | Compare contract and query inspector |
| One dashboard displays raw `${service}` | Missing `service` variable or broken interpolation | Create/map variable or use separate panel |
| Panel right in production, wrong in staging | Different datasource/labels/traffic | Check source UID and Explore |
| Error ratio multiplied by 100 twice | Query and Unit on different scales | Compare raw number with unit |
| p95 differs after edit | Wrong histogram aggregation or changed interval | Check `le`, quantile, and range |
| Clicking instance fails to open right logs | Transformation dropped field/series label | Inspector Data, fix Data link |
| Lost link to trace | Trace ID field renamed or Derived fields misconfigured | Check Loki/Tempo correlation |
| Shared on-call panel loses data when `All` selected | Bad regex/All variable handling | Check `:regex` and selectors |
| Query CPU spikes sharply | Dropped cluster filter or increased cardinality | Restore matcher/aggregation |
| Query slow only on historical dashboard | Long time range, different retention/backend | Split query window, optimize |
| Viewer cannot read | Different datasource/folder permissions | Check effective permissions |
| Panel changed unexpectedly across all dashboards | Shared Library panel was edited | Find usage list, roll back definition |
| Edited one panel yet copies stay unchanged | Panel was Duplicated/Unlinked | Verify library reference |
| Restoring dashboard history does not revert | Library panel still holds new definition | Restore Library panel, not just dashboard |
| Panel missing from Library panels list | Regular panel or lacking read permission | Verify panel type and RBAC |
| Used Replace yet still sees old version | Dashboard unsaved or stale browser state | Save and reload, cross-check usage |
| Candidate impacted production | Accidentally edited shared UID instead of new candidate | Stop rollout, roll back, and separate UID |
| Query breaks only after provisioning | UI overwritten by source of truth | Edit IaC/provisioning, test deploy |
| Alert still runs old threshold | Rule independent of panel | Check Grafana Alerting rules separately |
| Dashboard gets data only for admin | Viewer lacks permissions or wrong tenant scope | Reproduce with appropriate role |

## 26. Hands-On Lab: Changing a Library Panel Across Multiple Dashboards Safely

**Environment:** Grafana lab with at least a Prometheus datasource and a request counter metric; Loki/Tempo optional for testing Data links. Permissions to create/edit Library panels and dashboards in a lab folder. **Do not test breaking changes in production.**

### Phase A — Create the Shared Panel

1. Record the Grafana version and datasource UIDs of the practice environment.
2. Create folder `Lab Shared Panels` and distinct lab dashboards.
3. Create panel `HTTP | Error ratio` on Dashboard A.
4. Use PromQL computing ratio as `sum(errors)/sum(requests)`.
5. Create variables `environment`, `service` on Dashboard A.
6. Convert the panel into **New library panel**, give it a clear name, and save it in the lab folder.
7. Save the source dashboard and verify the Library panel appears in the list.
8. Add the Library panel to Dashboard B and Dashboard C via **Use library panel**.
9. Set Dashboard B to use single-value `service`; Dashboard C to use Multi/All.
10. Open Library panels → select the panel and record the usage list of three dashboards.

### Phase B — Create Distinct Contexts

11. Create Dashboard D with variable `application` and no `service` to simulate an incompatible contract.
12. Add the Library panel to Dashboard D.
13. Record the query/No data behavior and variable mismatch reason; do not guess.
14. Create a dashboard with an absolute incident range to test historical data.
15. Test with the Viewer role or valid read permissions and record results.
16. Build an inventory of UID, folder, owner, variables, datasource, and criticality.

### Phase C — Assess the Change

17. Propose changing `Last`/`Total` or percent unit if the panel uses transformations.
18. Predict which field schemas might change; list Data links/overrides.
19. Score Reach, Severity, Detectability using the rubric; record score and decision.
20. Save the old definition as a rollback source via a permitted lab mechanism.
21. View PromQL in Explore and hand-calculate one error ratio case.
22. Document test cases for single, multi, All, zero traffic, and absolute range.
23. Do not Save changes into the shared Library panel at this stage.

### Phase D — Candidate and Testing

24. Create a **candidate Library panel with a different UID** from the approved definition.
25. Apply the proposed query/unit/threshold changes on the candidate.
26. Use a separate lab dashboard to attach the candidate.
27. Compare before/after raw numbers via Inspect → Data/Query.
28. Run tests on Dashboard B-like (single-value).
29. Run tests on Dashboard C-like (Multi/All).
30. Run tests on Dashboard D-like (missing variable) and document incompatibility.
31. Try clicking Data links if the panel has matching labels/fields.
32. Test longer refresh/time ranges and observe query duration.

### Phase E — Controlled Rollout

33. Choose one passing dashboard and use **Replace library panel** to switch to the candidate.
34. Save the dashboard and cross-check usage lists of stable and candidate.
35. Verify dashboards still using stable retain the old definition.
36. Open the candidate dashboard with the Viewer role and verify data source access.
37. If full rollout is needed, request owner approval for the rollout plan.
38. If a specialized dashboard cannot match the shared contract, test **Unlink** in lab and record maintenance responsibility.

### Phase F — Rollback and Handover

39. Intentionally introduce a wrong unit edit on the lab candidate to observe impact.
40. Perform rollback via Replace back to stable or restore the candidate from the old definition.
41. Compare query numbers, units, and Data links after rollback.
42. Verify dashboard version history does not automatically revert another Library panel definition.
43. Record a PASS/FAIL table for all dependent dashboards.
44. Complete a change record with blast radius, owner approvals, before/after, and rollback instructions.
45. Conclude whether to update-in-place, Replace, or Unlink, and explain your choice.

### Evaluation Rubric

| Criterion | Suggested Weight | PASS Condition |
|---|---:|---|
| Inventory & blast radius | 20% | Found all usages and classified owner/criticality |
| Data/variable contracts | 20% | Clearly stated dependencies and breaking changes |
| Functional/query testing | 20% | Contexts, percent math, and Data links accurate |
| Staged rollout | 15% | Separate candidate UID, controlled Replace |
| Rollback | 15% | Old definition saved and rollback demonstrated |
| Security & performance | 10% | Viewer access, tenant scope, query cost verified |

This rubric is a lab exercise suggestion, not a Grafana-computed quality score.

## 27. Sample Change Record and Final Checklist

### Change Record

~~~text
Change ID: [ID]
Date/time + timezone: [time]
Grafana version: [version]
Library panel name / UID: [read from Grafana]
Library panel folder / owner: [folder / team]
Current definition backup: [source, commit, artifact ID]
Change summary: [precise change]
Reason and expected benefit: [ticket / incident]
Contract changes: [variables, metric labels, units, output fields, DS UID]
Usage count: [verified count]
Dependent dashboard UIDs: [list]
Critical dashboard owners: [names or teams]
Reach / Severity / Detectability: [1..5 each]
Risk score and decision: [score / rationale]
Privacy/tenant review: [PASS / FAIL / N/A]
Performance review: [baseline vs candidate]
Single/Multi/All tests: [results]
Relative/Absolute time tests: [results]
No data/zero tests: [results]
Data link and trace correlation tests: [results]
Viewer permission tests: [results]
Chosen strategy: [update in place / Replace / Unlink]
Rollout plan: [dashboard list and order]
Rollback plan: [owner, procedure, tested?]
Post-deploy verification: [date, evidence]
Status: [approved / blocked / rolled back / completed]
Open issues: [details]
~~~

### Pre-Save Checklist for a Shared Library Panel

1. **Right object:** This is a shared Library panel, not a Duplicate/Unlinked copy.
2. **Right UID:** Read Library panel UID from Grafana; do not infer from title.
3. **Reviewed usage list:** Recorded all consuming dashboards and re-checked before release.
4. **Owners engaged:** Accountable owners of every critical dashboard contacted.
5. **Clear change scope:** Query, unit, transformations, thresholds, Data links, or datasource.
6. **Variable contract:** All dashboards have matching variable names, or a migration exists.
7. **Metric/label schema:** Query executes properly against actual data sources.
8. **Output schema:** Field names/series labels still fit Data links and overrides.
9. **Accurate math:** Weighted error ratio, proper histogram p95 aggregation.
10. **Accurate units:** Percent 0–1 vs. 0–100; seconds vs. milliseconds.
11. **Multi-value/All:** Tested regex interpolation and scope.
12. **Time range:** Tested live and historical incident cases.
13. **No data:** Distinguished 0, null, missing labels, and query errors.
14. **Logs/traces:** Links and derived fields/trace IDs accurate; retention/sampling considered.
15. **Security:** Does not bypass tenant/data source permissions or expose secrets/PII.
16. **Performance:** Query cost and refresh load acceptable.
17. **Alerting:** Cross-checked separate alert rules if panel supports on-call.
18. **Safe candidate:** For breaking changes, created a separate UID and tested first.
19. **Real rollback:** Have old Library panel definition, not just dashboard history.
20. **Controlled rollout:** Update in place, Replace, or Unlink all justified.
21. **Post-deploy:** Reloaded and tested all critical dashboards, not just the source dashboard.
22. **Handover:** Recorded results, evidence, ownership, and remaining limitations.

**Remember:** A Library panel lets multiple dashboards share one definition, so every edit is a **change for all linked consumers**, not a local tweak on a single page. To assess impact, start with the usage list, check variable/datasource/field/unit contracts, analyze each dashboard's criticality, and choose a rollout strategy with rollback. When only one dashboard needs an exception, consider Replace or Unlink instead of making an unintended global change. **Saving successfully does not mean all dependent dashboards are safe.**

### Official References

- [Grafana — Manage library panels: create, add, view usages, unlink, replace and delete](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-library-panels/).
- [Grafana — Dashboard version history and restore](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-version-history/).
- [Grafana — Panel overview, Inspector and panel menu](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-overview/).
- [Grafana — Folder access control and library panel permissions](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/folder-access-control/).
- [Grafana — Role-based access control action scopes](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/access-control/custom-role-actions-scopes/).
- [Grafana — Create dashboards and use library panels](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/).
- [Grafana — Data links and field variables](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/).
- [Grafana — Variable interpolation and formatting](https://grafana.com/docs/grafana/latest/dashboards/variables/variable-syntax/).
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/).
- [Grafana — Loki log queries](https://grafana.com/docs/loki/latest/query/log_queries/).
- [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/).
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/).