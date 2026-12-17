# Verifying Dashboards After Grafana or Plugin Upgrades

## 1. Lesson Objectives

In the **Dashboards as Code** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module, operations teams manage dashboards used to query and visualize metrics, logs, and traces from **Prometheus, Loki, Tempo**, or compatible sources. Dashboards may be authored in the UI, imported via JSON, file-provisioned, or managed via Git Sync/IaC. Whenever **Grafana core, panel plugins, data source plugins, or app plugins** are upgraded, those dashboards and incident-investigation workflows must be verified before broad rollout.

An upgrade can complete cleanly at the infrastructure layer while breaking operational usage: panels open missing series; p95 switches units; selecting `All` for `service` empties queries; transformation joins yield wrong counts; data links from metrics to Tempo lose their time range; Viewers lose access to logs; or provisioned dashboards overwrite author UI edits.

**Post-upgrade verification** goes beyond "HTTP 200" or "the dashboard rendered." We must prove dashboards still **answer operational questions accurately**, preserving metric definitions, data scopes, access permissions, and the metrics → logs → traces path.

After this lesson, learners will be able to:

1. Inventory dashboards, data sources, plugins, and versions prior to making changes.
2. Back up configurations and design rollback plans tailored to deployment methods.
3. Read release notes, breaking changes, plugin compatibility, and API/dashboard schema shifts.
4. Capture a **baseline** covering data, visuals, variables, links, permissions, and performance.
5. Design a risk-based test matrix and pick representative canary dashboards.
6. Verify PromQL, LogQL, TraceQL, and data source consistency.
7. Verify panel types, units, thresholds, transformations, Stat reducers, and dashboard layouts.
8. Verify variables, annotations, exemplars, data links, and drill-downs into Explore.
9. Verify dashboards-as-code, UIDs, provisioning, Git Sync, plugin signing, and REST APIs.
10. Evaluate Viewer permissions, tenant isolation, external sharing, and No data behaviors.
11. Build controlled automated smoke tests, retain evidence, and separate data bugs from UI bugs.
12. Make **GO / CONDITIONAL GO / NO-GO / ROLLBACK** decisions grounded in pre-agreed criteria.

> **Scope:** Grafana evolves continuously across major/minor releases and plugins carry independent lifecycles. Examples use simulated metrics, services, data source UIDs, timestamps, and endpoints. Menu names, JSON schemas, API versions, dynamic dashboard features, and permissions must be checked against **your source and target versions**. Never upgrade or roll back live environments based solely on this lesson.

## 2. Which Layers Do Upgrades Impact on a Dashboard?

A dashboard is a chain of dependencies; the UI surface is merely the final layer.

~~~mermaid
flowchart LR
    A[Viewers and permissions] --> B[Dashboard definition and layout]
    B --> C[Variables / panels / transformations]
    C --> D[Panel and data source plugins]
    D --> E[Grafana query backend / API]
    E --> F[Prometheus / Loki / Tempo]
    C --> G[Data links / annotations / exemplars]
    G --> H[Explore / other dashboards / traces]
    I[Provisioning / Git Sync / IaC] --> B
~~~

### 2.1. Common Change Categories

| Category | Example Changes | Dashboard Symptoms |
|---|---|---|
| **Grafana core** | Dashboard layout engine, React UI, query editors, field options | Deformed panels, moved menus, render errors |
| **Panel plugins** | Visualization options, renderers, field configs | Missing plugin, shifted colors/scales, broken tooltips |
| **Data source plugins** | Query models, auth, response frames | Query errors, `No data`, variables fail to populate |
| **Data backends** | Exporters, Loki/Tempo versions, metric/label schemas | Valid queries return altered series |
| **Dashboard JSON/schema** | Classic vs. Resource v1/v2, migrations/serialization | JSON diffs, UID/field/layout shifts |
| **Provisioning / Git Sync** | Folder/UID mappings, reconciliation behavior | UI edits overwritten, dashboards missing/moved |
| **Security / permissions** | Roles, data source query rights, signed-plugin policies | Viewers denied or over-privileged |
| **Infrastructure** | Reverse proxies, TLS, plugin backend networking | Plugin query timeouts, wrong link base URLs |

### 2.2. Grafana Core and Plugins Have Independent Release Schedules

A data source plugin may support Grafana version X while incompatible with version Y. A panel plugin carries its own versions and dependencies. Thus, checking only the Grafana server version never guarantees all dashboards will work.

Grafana docs advise inspecting **plugin compatibility** and changelogs before upgrading; on self-managed setups, upgrade plugins to compatible versions per docs prior to upgrading Grafana core. Still, test the **planned version combination** rather than upgrading plugins ad-hoc without change approval.

### 2.3. "No Errors" Differs from "Correct"

Three scenarios:

- Panel returns HTTP 200 yet `sum by (service)` accidentally combines staging and production.
- Stat shows `950 ms` instead of `0.95 s`; values match numerically, yet thresholds/descriptions are now wrong.
- Series render cleanly while exemplars jump to the wrong Tempo tenant.

These bugs **escape smoke tests checking page loads alone**. Always verify semantics and real user journeys.

## 3. Inventorying and Classifying Dashboards Pre-Upgrade

Do not start by opening random dashboards. First identify **which dashboards matter, what they rely on, and who owns them**.

### 3.1. Inventory Table

| Item | Fields to Record |
|---|---|
| Grafana deployment | OSS/Enterprise/Cloud, version, org/namespace, internal URL |
| Dashboard | UID, title, folder, owner, JSON model, Git commit/revision |
| Panel | Panel ID/type/plugin ID, query refs, data links, thresholds |
| Data source | Type, UID, backend/tenant, auth/permission mode |
| Dependencies | Prometheus exporters, recording rules, Loki labels, Tempo attributes |
| Variables | Name, type, data source, All/multi-value, chained dependencies |
| Provisioning | File, API, Terraform, Git Sync, owner/controller, reconcile policy |
| Consumers | Viewers/on-call, teams, permission levels |
| Criticality | Incident, SLO, capacity, reporting, or lab dashboard |
| Linked systems | Library panels, annotations, alert rules, external URLs |

### 3.2. Classifying Criticality Levels

| Tier | Example | Test Depth |
|---|---|---|
| **Critical** | On-call service RED/SLO, incident overviews, customer-impact views | Smoke + query correctness + E2E + permissions + rollback |
| **High** | Multi-signal application dashboards, trace/log drilldowns | Smoke + transforms + logs/traces + variable/role tests |
| **Medium** | Capacity dashboards, team ops | Smoke + sample queries + visual/regression |
| **Low** | Experiments, unused dashboards | Basic compatibility or mark for retirement |

Define GO gates upfront. For instance, **100% of Critical dashboards must pass mandatory tests**; never average scores across dozens of Low-tier dashboards to declare success while a Critical dashboard fails.

### 3.3. Recording Component Versions

Illustrative inventory snippet:

~~~text
Target Grafana: 13.x (example; verify actual target release)
Current Grafana: 12.x (example)
Dashboard UID: checkout-service
Definition source: Git repo / dashboards/checkout.json
JSON model: Classic
Panel plugins: timeseries(core), stat(core), vendor-panel(example)
Data sources: prom-observe-prod, loki-observe-prod, tempo-observe-prod
Variables: environment, service, route
Critical links: RED -> Loki Explore; exemplar -> Tempo
Owner: SRE Observability
~~~

Never record credentials, bearer tokens, cookies, or raw PII in inventories. Reference endpoints by source names or classified URLs inside secure internal systems.

## 4. Baseline: Measuring and Saving Evidence of the Old Version

Without **pre-upgrade** measurements, post-upgrade discrepancies are hard to separate into regressions vs. pre-existing data quirks.

### 4.1. Evidence to Archive

1. **Versions:** Grafana core, plugin IDs/versions, data source plugins, exporter versions where relevant.
2. **Dashboard definition:** JSON exported in a supported model, UID/folder, and source commit.
3. **Pre-upgrade screenshots:** key viewports captured at fixed time ranges/variables.
4. **Reference values:** request rate, HTTP error ratio, p95, CPU, memory, disk/network—with units and labels.
5. **Query requests/responses:** from Explore/Panel Inspector, with sensitive data redacted.
6. **Variables:** option lists, defaults/All/multi-select, chained behavior.
7. **Drilldowns:** URLs/states and Loki/Tempo targets, valid reference trace IDs.
8. **Permissions:** valid Viewer access and unauthorized negative tests.
9. **Performance:** dashboard/query load times, query counts, error notices, cardinality/returned row counts.
10. **Dashboards-as-code:** Git commits/manifests and sync/provisioning state.

### 4.2. Pick Repeatable Time Ranges

For historical incidents, pick an **absolute time range** still inside data retention. On live data, pre/post checks drift because traffic itself moves. In labs, use fixed synthetic metrics, logs, and traces.

**Simulated** dataset example:

~~~text
Environment: lab
Service: checkout
Range: 2026-12-08 09:00-10:00 (Asia/Ho_Chi_Minh)
Expected: p95 spikes at 09:20-09:35, HTTP 5xx rises concurrently
Logs: payment_upstream_timeout present in same window
Traces: reference trace shows slow payment client span
~~~

Do not treat these numbers as real system outputs. If your lab lacks this dataset, build an answer key from your lab's verified data.

### 4.3. Compare Semantically, Not Pixel-by-Pixel

A chart changing fonts or panel padding after a layout engine upgrade may be **acceptable** if metrics and interactions stay clear. Conversely, a chart looking pixel-identical yet querying the wrong data source UID is a severe regression.

Comparison priority:

**Right source → right data → right math → right interactions → right permissions → usable layout.**

### 4.4. Sample Baseline Table

| Panel | Source / UID | Selector & Window | Baseline | Post-Upgrade Check |
|---|---|---|---|---|
| HTTP 5xx (%) | Prometheus `prom-lab` | checkout/lab, 5m | Reference value/range | Same population and trend |
| p95 duration | Prometheus `prom-lab` | Histogram route, 5m | s or ms | Quantile/units match |
| Error logs | Loki `loki-lab` | checkout/lab, incident | Reference log event | Right stream and timestamp |
| Trace search | Tempo `tempo-lab` | service, incident | Lab trace ID | Opens right trace and spans |
| CPU Stat | Prometheus `prom-lab` | node/instance | Reduction and threshold | Unchanged unit/reducer meaning |

## 5. Backups and Rollback Planning Before Changing Anything

Grafana upgrade docs target backward compatibility, yet **do not guarantee every plugin and customization remains compatible**. Major releases can introduce breaking changes; admins must read upgrade guides for the exact upgrade path.

### 5.1. What Must Be Backed Up?

| Component | Evidence & Preparation |
|---|---|
| Grafana database | Consistent backup for SQLite/MySQL/PostgreSQL per org policy |
| Grafana configuration | Protected `grafana.ini`/env vars, secret manager refs (no secrets in course materials) |
| Dashboard definitions | Classic/V2 JSON or matching repo commits/manifests |
| Data sources / provisioning | YAML/IaC, UIDs, plugin configs, secret references |
| Plugins | Plugin IDs, versions, dependencies, trusted install sources |
| Images / containers | Pre-upgrade image tags/digests, deployment manifests |
| Access / security | RBAC, folder permissions, data source permissions, auth configs |
| Alerting / reporting | Rules, contact points/policies, configs independent of dashboards |

For SQLite-backed Grafana, backup docs stress capturing a consistent snapshot—copying a database while writes occur can corrupt backups. For PostgreSQL/MySQL, use tested backup/restore tooling.

### 5.2. Why "Just Downgrade the Image" Is Insufficient

Upgrades can alter **database schemas**, dashboard resource representations, or plugin state. Rolling back a binary onto an already-migrated database **may be unsupported**. Therefore, maintain an approved recovery plan covering database backups and redeployment paths—not just "docker pull old tag."

Never practice restores in production as a routine check. Rehearse restores inside an isolated approved environment.

### 5.3. Upgrade Sequence and Plugin Governance

Before upgrading, check every plugin's **Grafana version dependencies** in the plugin catalog and changelogs. Often, Grafana guidance advises updating plugins to compatible versions before upgrading Grafana core. Still, upgrading core and many plugins simultaneously obscures root causes on regressions.

Define an explicit **change set**:

~~~text
Upgrade change:
  Grafana core: source -> target
  Plugin A: old -> compatible version
  Plugin B: unchanged
  Data source backend: unchanged
  Dashboard definitions: unchanged in initial smoke test
Rollback trigger: any critical task FAIL / security regression / data corruption
Owner and approver: designated upfront
~~~

Where feasible, use canary/staging to isolate core, plugin, and dashboard JSON failures before wide rollout.

## 6. Reading Release Notes, Compatibility, and Dashboard Schemas

### 6.1. Compatibility Matrix

| Component | Mandatory Question | Action |
|---|---|---|
| Grafana core | Which breaking changes/deprecations exist in target version? | Read upgrade guide and release notes along upgrade path |
| Panel plugins | Supports target core, properly signed, not deprecated? | Check plugin catalog, changelogs, signatures |
| Data source plugins | Did query models/frames/auth settings change? | Test connections and queries on identical data |
| App plugins | New app pages/configs or backend dependencies? | Smoke test actively used features |
| Dashboard schemas | Do Classic and Resource v1/v2 convert cleanly? | Test opening/reading/exporting post-upgrade |
| API clients | Using legacy `/api` or `/apis`? | Pin API contracts/versions and test scripts |
| Provisioning | Did file watching/polling, UID, or reconciliation change? | Test reloads and drift |
| Security | Did permissions, plugin signing, sessions, or proxies shift? | Test roles and negative access |

### 6.2. Plugin Signing

Grafana verifies plugin signatures; plugins with **invalid, modified, or unsigned** signatures may fail to load depending on config and release policy. Cloud environments reject unsigned plugins. If a panel shows `Plugin not found` post-upgrade, check plugin installation, version dependencies, and **server logs** before swapping the panel type.

Never disable signature verification just to make panels reappear without formal security approval.

### 6.3. Classic and Dashboard Resource APIs

In current Grafana releases, dashboards appear under two main schemas:

- **Resource API `v1`:** Classic dashboard model inside `spec`, holding `panels`, `templating`, and `time`.
- **Resource API `v2`:** newer schema with `elements`, `layout`, `variables`, and `timeSettings` inside `spec`.

Grafana converts representations when read via the alternate API version, yet **conversion can fail** or yield huge JSON diffs. When testing, compare **within the same API version/schema** or normalize representations before diffing. Never claim a dashboard's meaning changed from raw JSON diffs caused solely by schema conversion.

### 6.4. `/api` vs. `/apis`

Grafana v13 docs move toward **resource APIs under `/apis`** and mark legacy `/api` endpoints deprecated. Older endpoints are not necessarily turned off overnight; do not assume migration is complete merely because old scripts still return 200. Check contracts and versions:

~~~text
New Dashboard API (v1 Classic representation):
GET /apis/dashboard.grafana.app/v1/namespaces/{namespace}/dashboards/{uid}

New Dashboard API (v2 representation):
GET /apis/dashboard.grafana.app/v2/namespaces/{namespace}/dashboards/{uid}

Legacy dashboard API (being replaced):
GET /api/dashboards/uid/{uid}
~~~

In the Resource API, the dashboard UID used in URL paths is `metadata.name` in the response, **not** the server-generated `metadata.uid`. Make sure automation reads the right field.

### 6.5. Key Areas to Check When Upgrading to Grafana v13

Grafana v13 introduces major updates to dynamic dashboard layouts and dashboards-as-code management. Per release notes, Dynamic dashboards are enabled by default in v13.0 and dashboards may convert representations when opened. Check:

- Stability and compatibility of rows, tabs, repeated panels, and specialized layouts.
- Save/Export behavior and diffs after opening older dashboards.
- Library panels and custom plugins under the updated engine.
- Git Sync/provisioning, edit permissions, and repo reconciliation.

Never assume every deployment shares identical feature toggles; inspect feature flags, edition, and the **actual running release**.

## 7. Designing a Risk-Based Test Matrix

An upgrade needs more than one test type. **Smoke** asks "does it basically load?", **regression** asks "did behavior or meaning shift?", **end-to-end** asks "can users complete tasks?", and **negative/security** asks "are unauthorized users blocked?"

### 7.1. Verification Gates

| Gate | Tests | PASS Criterion |
|---|---|---|
| **G0 — Preflight** | Backups, compatibility, owners, rollback | Evidence and approvers ready |
| **G1 — Platform health** | Grafana health, logs, plugin loading | Target runs cleanly; zero critical migration/plugin errors |
| **G2 — Dashboard smoke** | Critical dashboards open; panels/queries respond | No missing panels, query errors, or blank screens |
| **G3 — Data correctness** | PromQL/LogQL/TraceQL, variables, transforms | Accurate data source/tenant/population/units |
| **G4 — User journey** | RED → Explore Logs → Tempo trace → runbook | Preserves scope/time range; opens right sources |
| **G5 — Permissions** | Viewer/Editor, unauthorized, tenant boundaries | Valid access kept; zero unauthorized data leaks |
| **G6 — Code governance** | Provisioning, Git Sync, API/IaC, diffs | No unexpected drift/overwrites |
| **G7 — Performance** | Query latency, page load, errors/timeouts | Within team-agreed bounds |
| **G8 — Release decision** | Baseline comparison and rollback triggers | Zero blocking defects on Critical dashboards |

### 7.2. Sample Test Case Table

| ID | Category | Target | Failure Signal |
|---|---|---|---|
| T01 | Smoke | Critical dashboard UID | 404, missing dashboard, blank UI |
| T02 | Plugin | Third-party panel plugin | Fails to load, invalid signature, renderer error |
| T03 | Prometheus | Request rate and 5xx ratio | Wrong service/environment, No data, divide-by-zero |
| T04 | Prometheus | p95 histogram | Wrong quantile/unit/label grouping |
| T05 | Loki | LogQL for same incident | Wrong selector/tenant/timestamp |
| T06 | Tempo | TraceQL / trace ID | Trace link hits wrong source, missing spans |
| T07 | Variables | Single/multi/All/chained | Empty options, broken interpolation |
| T08 | Transforms | Join/calculation/reducer | Post-transform outputs shift unexpectedly |
| T09 | Layout | Rows, repeats, tabs, responsive | Panels vanish, overlap, unreadable legends |
| T10 | Links | Data links, annotations, exemplars | Drops time range/UID/tenant |
| T11 | RBAC | Viewer and unauthorized roles | False access denied or privilege escalation |
| T12 | IaC | Provisioned dashboards/Git Sync | UI state overwritten or drifts |
| T13 | Performance | Dashboard load and queries | Latency breaches baseline/timeouts |
| T14 | Alert integration | SLO/alert/dashboard links | Rules, links, or alert states altered |
| T15 | Export/Share | Internal links, JSON, reports | Exposes sensitive data or wrong recipients |

### 7.3. Set Thresholds Before Running Tests

No universal millisecond or pixel threshold fits every system. Ground criteria in **operational SLOs and baselines**:

- Critical dashboards: **100%** of mandatory query correctness, role, and drilldown tests must PASS.
- HTTP error ratio, p95, and load: tolerances must be explained by **data shifts, sampling, query steps, or formatters**, never "within 10% is fine."
- Query latency: compare across identical data sources, queries/time ranges/steps, and load conditions.
- Layout: zero obscured or truncated controls/panels needed for core tasks.
- Data source/plugin errors: never masked behind `No data → Healthy` value mappings.

If baseline references are unavailable, record **BLOCKED/NEEDS INVESTIGATION** rather than guessing PASS.

## 8. Infrastructure and Dashboard Smoke Tests on Canary

### 8.1. First Checks

1. Confirm target Grafana core version, edition, and process status.
2. Check Grafana server/app logs for migration, auth, and plugin errors.
3. Check plugin inventory: expected versions, signatures, and loaded panels/data sources.
4. Check data source connections and Prometheus/Loki/Tempo backend dependencies.
5. Open a Critical dashboard by its **old UID**; confirm URL stability.
6. Select matching environment, service, time range, and refresh.
7. Open Panel Inspector: inspect query request, errors/notices, and data.
8. Capture sanitized evidence—never dump sensitive production data into public tickets.

### 8.2. Health Endpoints Do Not Verify Dashboards

You can query Grafana's health endpoint in an authorized test environment:

~~~http
GET /api/health HTTP/1.1
Host: grafana-lab.example.invalid
~~~

The health endpoint reports Grafana service/database state within its scope. It **does not** verify PromQL results, panel rendering, variables, or Viewer access. Continue with deeper tests afterward.

### 8.3. Verify Dashboards by URL/UID

Example internal dashboard URL:

~~~text
https://grafana-lab.example.invalid/d/checkout-service/checkout-health
~~~

Check:

- UID stays unchanged where stable URLs are governed.
- Folder and permissions match baseline.
- All panels/rows exist in sensible priority order.
- No migration dialogs or "Plugin not found" errors block viewers.
- Displayed data comes from the **right lab source**, not accidentally production via UID mapping.

### 8.4. Distinguish Three Error States

| Observation | Possible Cause | Next Step |
|---|---|---|
| **Panel error** | Query/plugin/network/auth | Inspect error/query and server logs |
| **No data** | No matching series, selector, retention, sampling, missing source | Open Explore with matching data source/range |
| **Zero** | Query returns 0 | Check metric semantics and scrape/ingest health |

Never coerce No data to 0 to "pass smoke tests." If data source completeness cannot be verified, claiming system stability is invalid.

## 9. Verifying Prometheus: Metrics, Labels, and Formulas

A dashboard can keep plotting lines while querying **changed labels, new counters, or altered time ranges**. Verify against what each metric actually measures.

### 9.1. Verify Data Source and Scrapes

In **Explore**, select the approved Prometheus data source UID. Query:

~~~promql
up
~~~

Inspect `job`, `instance`, and scrape timestamps. `up=1` proves only that Prometheus scraped the target—not that the app serves requests cleanly or exports all metric families.

Example counter inventory query:

~~~promql
count by (environment, service) (
  http_requests_total
)
~~~

This works only if matching metrics/labels exist. Check whether exporter upgrades renamed a label and broke variable or panel selectors.

### 9.2. Verify Request Rate by Service

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment=~"${environment:regex}",
    service=~"${service:regex}"
  }[$__rate_interval])
)
~~~

**Checks:**

- Pick one service, then two services; check series/aggregations.
- Pick All; confirm regex matches the intended set.
- Confirm `$__rate_interval` does not create a window too short for scrape interval.
- Compare against baseline with matching query/time range/step; explain any data drift.
- Confirm unit `requests/sec`, never raw counter totals or user counts.

### 9.3. Verify HTTP 5xx Ratio

~~~promql
100 *
sum(
  rate(http_requests_total{
    environment="lab",
    service="checkout",
    status=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    environment="lab",
    service="checkout"
  }[5m])
)
~~~

Verify numerator and denominator share the same population and window. If 5xx counters emit **no series** or total traffic is 0, ratio yields No data/undefined. Never force 0 just to turn panels green.

### 9.4. Verify p95 Latency Histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(http_request_duration_seconds_bucket{
      environment="lab",
      service="checkout"
    }[5m])
  )
)
~~~

Check:

- Whether histograms use **classic buckets** or native histograms; match query to metric type.
- Classic histogram aggregations preserve `le`.
- Raw units are seconds (formatters may display milliseconds) and titles state duration.
- `route` uses route templates, not raw paths with high-cardinality IDs.
- p95 is a quantile estimate, never called an average.
- Under low traffic, values fluctuate heavily even when queries are right.

### 9.5. Never Compare Live Values Carelessly Before/After

On live systems, traffic and latencies move over time. Valid comparison method:

1. Point to **the exact same data source** while baseline and canary Grafana coexist.
2. Lock a fixed absolute time range.
3. Compare identical expressions, steps, timezones, and instant/range query modes.
4. Inspect series/label counts, units, thresholds, and legends.
5. Flag a regression only when differences cannot be explained by data or settings.

## 10. Verifying Loki: LogQL, Stream Labels, and Log Viewer

Loki and Grafana plugins can upgrade independently. Verify the **query editor**, log parsing/filtering, log rendering, and incident relevance—not merely seeing a few lines load.

### 10.1. Properly Scoped LogQL

~~~logql
{service_name="checkout", environment="lab"}
|= "payment_upstream_timeout"
~~~

Check:

- Label names/values, tenant, and timestamps match baseline.
- Log messages suffer no unexpected truncation, escaping issues, or broken highlights.
- Timestamps render in the expected timezone.
- Log severity and detected fields parse compatibly.
- Users can view surrounding log context in Explore within their permissions.

### 10.2. Log Volume Differs from Request Failures

~~~logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout", environment="lab"} |= "ERROR" [5m]
  )
)
~~~

This counts **log lines containing `ERROR` per 5-minute window**, not failed HTTP requests. Post-upgrade, if parser/filter behavior shifts, log line totals can change even when the app did not.

### 10.3. Negative Tests

- Filter matching zero entries → `No data` interpreted cleanly?
- Query range older than retention → never report "0 logs" as an absolute fact.
- Stream missing label → do viewers realize the query captures only a subset?
- Viewer lacking Loki permissions → clear access denied, never falling back to another source.
- Metric-to-Logs Explore link → tenant/service/time window preserved.

## 11. Verifying Tempo: Traces, TraceQL, and Exemplars

Traces reveal slow request dependencies. Regressions can hit trace search, waterfall renderers, span attributes, exemplar links, or data source mappings.

### 11.1. Illustrative TraceQL

~~~traceql
{
  resource.service.name = "checkout"
  && span:kind = server
}
~~~

Test queries against known lab data:

1. TraceQL returns traces within the expected absolute time range.
2. Known reference Trace IDs open directly.
3. Waterfalls display spans, parent-child hierarchies, and sensible durations.
4. Investigation attributes remain accessible per policy.
5. Links from traces back to logs/metrics preserve service, tenant, and time range.

### 11.2. Sampling and Retention

No traces found **does not prove** requests never occurred. Tempo may retain only a subset due to sampling and retention. Test against a **verified retained trace ID**, or emit synthetic traces in the lab. If a test picks an expired trace ID, classify **test data invalid** rather than blaming Grafana.

### 11.3. Exemplar Correlation

With configured Prometheus histograms/exemplars, click an exemplar to open its trace:

- Does it target the right Tempo data source UID?
- Are Trace ID and tenant valid?
- Is the time window wide enough to catch the trace?
- Are login and permissions handled properly?
- Does the UI leak raw identifiers or secrets into URLs or external links?

Missing exemplars may stem from exemplar storage, scraping, or instrumentation rather than Grafana upgrades. Separate backend coverage from UI drilldown in tests.

### 11.4. End-to-End Test: Metrics → Logs → Traces

~~~mermaid
flowchart LR
    A[RED dashboard: 5xx/p95 spike] --> B[Pick checkout / lab / incident window]
    B --> C[Loki Explore: timeout logs]
    B --> D[Tempo: reference trace]
    C --> E[Cross-check service, tenant, and time]
    D --> E
    E --> F[Evidence-based hypothesis, not guesswork]
~~~

**Passing:** Viewer identifies the service/time and opens both a relevant log event and trace within authorized scope. Do not require proving root cause from a single exemplar alone.

## 12. Verifying Panel Rendering and Readability

Only after verifying data should you evaluate **how Grafana presents it**.

### 12.1. Representative Panel Checklist

| Panel | Behavior That Must Stay Accurate |
|---|---|
| Time series | Lines/areas/bars, X/Y axes, units, legends, and tooltips |
| Stat | Last/Last non-null/Max/Mean, thresholds, value mappings |
| Table | Sorting/filtering, column order, cell links, pagination |
| Heatmap | Buckets, scales, color schemes, timezones |
| Logs | Timestamps, labels, wrap/expand/copy, context view |
| Trace/waterfall | Span hierarchy/durations, attribute search, links |
| XY/Canvas/custom panels | Plugin types, axes/rendering, response frames |
| Library panel | Reference intact, synced edits behave as designed |

### 12.2. Settings Defining Numeric Meaning

- `seconds` vs. `milliseconds`; `bytes/sec` vs. `bits/sec`.
- Percent 0–100 vs. percentunit 0–1; queries multiplying by 100 must match unit.
- Stat `Max` over 1 hour differs from current `Last`.
- Thresholds must use the exact same unit/metric scale.
- Null/no data/zero must never be conflated.
- Enabling `Stack series` can mislead readers into mistaking totals for individual series.

If query numbers are right yet any setting above is wrong, **the test still FAILS** because it skews operational decisions.

### 12.3. Responsiveness and Accessibility

Test dashboards on desktop, narrow viewports, and browser zoom; verify Critical panels are not pushed out of sight or losing controls. Check color contrast, axis labels, legends, keyboard navigation where supported, and ensuring status is not conveyed by color alone.

For newer layouts, verify **repeated panels, collapsed rows, tabs/conditional panels, and hidden panels**, not just the initial view. Never mark accessibility PASS merely because JavaScript threw no errors.

### 12.4. Pixel Diffs Are Signals, Not Absolute Standards

Screenshots shift from font rendering, timezone labels, animations, or live ticks. When visual regressions appear:

1. Check whether underlying data/series changed.
2. Check whether layout hides info or blocks tasks.
3. Inspect field overrides, thresholds, and units.
4. If only spacing changed without harming reading/navigation, classify low severity.
5. If panels vanish or convey wrong semantics, flag a severe regression.

## 13. Variables, Time Ranges, Annotations, and Links

One of the riskiest regressions is a **query returning numbers** while silently filtering the wrong service, tenant, or time window. Variables are part of the dashboard's functional contract, not cosmetic trim.

### 13.1. Variable Test Cases

| Case | How to Test | Expected Result |
|---|---|---|
| Single value | Pick `service=checkout` | All panels reflect `checkout` |
| Multi-value | Pick `checkout` and `payment` | Series/grouping reflect both cleanly |
| Include All | Pick `All` | Right option set; no accidental environment mixing |
| Chained | Change `environment`, then `service` | Service options refresh per environment |
| Data source variable | Switch among allowed test sources | Never switches to prod or unauthorized sources |
| Text box | Enter special characters/regex | Safe escaping/filtering; no privilege bypass |
| Default selection | Reload dashboard | Lands on approved default scope |
| URL parameters | Open link with `var-...` | Applies values without breaking scope |
| Empty options | Pick retired service | Displays No data/empty cleanly rather than stale values |

### 13.2. Regex Matchers and Multi-Value

Typical query supporting multi-value variables:

~~~promql
sum by (instance) (
  rate(node_network_receive_bytes_total{
    environment=~"${environment:regex}",
    instance=~"${instance:regex}"
  }[$__rate_interval])
)
~~~

Test **single, multi-value, and All**. Test values containing dots, hyphens, and regex metacharacters; regex formatters escape per Grafana mechanics, yet behavior depends on data source/query mode. Never switch `=~` to `=` without testing All behavior.

### 13.3. Time Windows and Timezones

Test:

1. Last 15 minutes and a known incident **absolute range**.
2. Dashboard/browser timezone; confirm Logs/Trace timestamps align in meaning.
3. Zoom into a p95 spike and zoom back out.
4. Panels with panel-specific `Relative time` or `Time shift`.
5. Auto-refresh and staleness when Prometheus scrapes lag.
6. Links opening target dashboards/Explore with `from`/`to` preserving exact timestamps.

In Prometheus, **dashboard time range** (e.g., 6h) differs from `rate(counter[5m])` window and from `step`/`$__interval`. Upgrades can shift query resolution or Min interval; hold those aligned when comparing outputs.

### 13.4. Annotations and Deploy Markers

Inspect annotations for:

- Annotation data source and labels/tags.
- Deploy markers matching the right environment.
- Annotation title/description/links.
- Timezone and hide/show toggle.
- Whether tags accidentally pull events from unrelated dashboards.

If deploy annotations vanish after an upgrade, responders miss correlations between deployments and errors—a functional regression, not merely "missing background styling."

### 13.5. Data Links and URL Compatibility

Test all key links:

~~~text
RED panel -> Service detail dashboard
RED exemplar -> Tempo trace
Logs panel -> Loki Explore
Trace -> related logs/metrics
Annotation -> deployment/change ticket
Dashboard overview -> runbook
~~~

For each link, check host, org/namespace, dashboard UID, data source UID, variables, time range, and recipient permissions. Never embed `api_key`, session tokens, or sensitive raw identifiers in query strings.

## 14. Transformations, Expressions, and Stat Reductions

Panels can receive valid series yet display wrong **final values** due to transformations and field options. Plugin/query upgrades can rename fields, reorder series, or alter types, silently breaking joins or reductions without raising errors.

### 14.1. Data Flow to Verify

~~~mermaid
flowchart LR
    A[Query A: errors/s] --> C[Join/align by time and labels]
    B[Query B: total/s] --> C
    C --> D[Expression: A/B * 100]
    D --> E[Reduce: Last non-null]
    E --> F[Stat: Percent 0-100 + threshold]
~~~

Inspect **each step** rather than only the final number:

- Do Query A and B hit the same data source/tenant/population?
- Do timestamps and labels align cleanly for joins?
- Does joining duplicate rows or drop data?
- Can division hit 0/NaN/Inf denominators?
- Does Reduce use `Last`, `Last non-null`, `Mean`, or `Max`?
- Does the unit match whether values were multiplied by 100?

### 14.2. Expression-Based Error Ratio Example

~~~text
A = sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
B = sum(rate(http_requests_total{service="checkout"}[5m]))
C = 100 * A / B
Stat = Last non-null of C
~~~

Post-upgrade, panels can break if query models or response labels shift so A/B stop aligning. Inspect **A, B, C** separately in Explore or Inspector; never assume C is right just because it shows a percentage.

### 14.3. Table Transformations

For Table panels using **Join by field**, **Organize fields**, **Add field from calculation**, **Sort by**, or **Filter by value**:

1. Compare row counts before/after transformations.
2. Verify join keys and timestamps; never join datasets implicitly by row index.
3. Check hidden fields and column ordering.
4. Check sorting/filtering effects on pagination and cell links.
5. Check Inspector CSV exports expose only permitted fields.
6. Verify row-level URLs/data links do not reference retired field names.

### 14.4. Value Mappings and Thresholds

A `0 → OK` value mapping hides outages if queries coerce missing data to zero. Verify four distinct states:

- True live value of 0.
- Data source returning No data.
- Query returning NaN from zero denominator.
- Data source returning error/permission denied.

Never present all four identically as "Healthy."

### 14.5. Recording Rules

If dashboards read pre-computed metrics like `job:http_requests:rate5m`, confirm rules exist with identical label populations. Upgrading Grafana alone does not alter recording rules, yet switching data sources/plugins can point to backends missing those rules.

## 15. Verifying Dashboards-as-Code, Provisioning, and APIs

This is the core of **Dashboards as Code**: upgraded versions must keep loading definitions from the **authoritative managed source**, rather than surviving only on manual UI patches.

### 15.1. Separate Three Truths to Reconcile

| Source | Contents | Post-Upgrade Check |
|---|---|---|
| **Git/IaC** | Version-controlled dashboard definition | Commit, schema, UID, review status |
| **Controller / provisioning** | How resources are applied/reconciled | Logs, sync state, folder mappings |
| **Grafana runtime** | Live dashboard served to users | API readback, panels, variables, permissions |

Comparing Git files alone is insufficient: controllers might fail to reconcile. Checking UI alone is insufficient: runtime might hold manual edits waiting to be clobbered on next reconcile.

### 15.2. Dashboard UID, Folder, and Data Source UIDs

Post-upgrade, verify:

- Dashboard UIDs stay stable so deep links survive.
- Dashboards sit in exact folders with intact role inheritance.
- Data source UIDs in panels/variables/annotations target the right Prometheus/Loki/Tempo.
- Multi-environment repos manage UIDs intentionally.
- Zero accidental duplicate dashboards with colliding UIDs.
- Matching display names across environments are not mistaken for the same backend.

Never assume a **Default** data source fixes hardcoded UIDs inside dashboards.

### 15.3. Provisioned Dashboards and `allowUiUpdates`

Classic file provisioning supports `allowUiUpdates`. When enabled, UI edits save to DB, yet **whenever provisioning files update, Grafana overwrites the DB dashboard** from disk without honoring JSON `version` as an overwrite lock. When disabled, UI edits cannot save on provisioned dashboards.

Test flow:

1. Record repo commit/UID of the dashboard.
2. Let controller/provisioning sync to **staging**.
3. Read back runtime dashboard and verify semantic fields.
4. Test permitted behavior in the test environment.
5. Update the authoritative source and confirm changes reconcile cleanly.
6. Confirm rogue UI edits do not silently become the new source of truth.

Never tweak/provision random production dashboard UIDs to test overwrites; use a dedicated canary dashboard.

### 15.4. File Watching and Update Intervals

In classic file provisioning, Grafana uses **polling** when `updateIntervalSeconds > 10` and **filesystem watching** at `<= 10`. On certain Docker bind mounts or network filesystems, watch events never reach Grafana, leaving disk changes undetected.

Test with a clearly tagged canary dashboard. If sync stalls, check controller logs, filesystem permissions, file-watcher events, and intervals; docs advise configuring polling (`> 10`) when file-watch events are unreliable.

### 15.5. Git Sync and Managed Resources

Where Git Sync is enabled, verify:

- Repo, branch, commit/revision, and permissions match.
- Dashboards map to right folders/UIDs.
- Permitted UI edits land in the right repo/commit per workflow.
- Controllers overwrite unsynced edits per ownership rules.
- No duplicate dashboards or missing resources appear post-reconcile.

**Classic file provisioning, on-prem file provisioning, Git Sync, and Terraform/kubectl** follow different rules and storage models. Verify your active manager's exact contract rather than applying classic `allowUiUpdates` assumptions everywhere.

### 15.6. Reading Dashboards via API Without Editing

Resource API v1/v2 provides GET by UID/namespace. Illustrative **read-only request, not an auto-run command**:

~~~http
GET /apis/dashboard.grafana.app/v1/namespaces/default/dashboards/checkout-service HTTP/1.1
Host: grafana-lab.example.invalid
Authorization: Bearer <SERVICE_ACCOUNT_TOKEN>
Accept: application/json
~~~

For `v1`, verify Classic fields; for `v2`, verify `elements`/`layout`/`variables`. Service accounts must hold read-only scope only. Never put real tokens into sample code, logs, or Git.

### 15.7. Compare JSON Semantically, Not Byte-for-Byte

Dashboard JSON/API diffs include server-managed or serialization-noise fields:

~~~text
Metadata resourceVersion / generation
Dashboard schemaVersion / version
Key ordering of default fields
Representation shifts between API v1 and v2
Plugin model defaults materialized on save
~~~

Compare a **semantic diff** over vital parts:

~~~text
Dashboard UID / title / folder
Panel identity, type, and plugin ID
Data source type and UID
Query expressions, ref IDs, transformations
Variables, current/default/multi/All
Field units, thresholds, value mappings
Time settings, annotations, links
Permission expectations / owner
~~~

Evaluate every diff by asking **whether it changed the dashboard's operational question or output**, rather than "500 JSON lines changed ⇒ roll back."

## 16. Permissions, Plugin Security, and Sharing Post-Upgrade

Upgrades can alter auth/session behavior, role policies, and plugin loading. These tests are **mandatory** for dashboards handling sensitive operational data.

### 16.1. Role-Based Matrix

| Role | Test Case | PASS When |
|---|---|---|
| Authorized Viewer | Opens Critical dashboard and permitted drilldowns | Reads right data without needing Admin |
| Authorized Editor | Edits test dashboard in permitted folder | Saves or shows clear manager-controlled notice |
| Unauthorized user | Visits URL of restricted folder dashboard | Denied with zero data leakage |
| Tenant-A Viewer | Selects Tenant-B variables/Explore | Blocked at backend/data source boundary |
| Test service account | Calls GET on permitted resource API | Holds zero unneeded write/delete rights |

Especially remember: **dashboard variable filters are not security controls**. If backend data sources hold broader access, users with Explore/query permissions can query outside dashboard filters.

### 16.2. Data Source Permissions

Folder/dashboard `View` rights and data source query permissions are distinct layers. Opening a dashboard does not guarantee access to query Loki or Tempo; conversely, broad data source query access exceeds dashboard boundaries. Test per edition features, RBAC, and backend tenants.

### 16.3. Plugin Signatures and Catalogs

When plugins fail to load post-upgrade:

1. Check version compatibility against target Grafana core.
2. Check server logs and signature verification status.
3. Confirm plugin installation inside the actual running instance/pod.
4. Check backend binary/platform dependencies or proxy networking.
5. Install/update plugins only from approved sources under change control.

Never allow unsigned/modified plugins merely to pass smoke tests without formal security exceptions.

### 16.4. Externally Shared Dashboards and Exports

If dashboards are shared externally, retest sharing under your edition/features post-upgrade:

- Query scopes, annotations, and time bounds.
- Whether variable-driven queries remain compatible with external sharing limits.
- Whether active public links or snapshots need revoking or re-approval.
- Whether scheduled reports/exports still reach the right recipients.
- Ensure redesigned sharing UIs did not alter public/internal criteria.

Never test public sharing with real logs/PII. Without approval, test only with non-sensitive synthetic data.

## 17. Performance, Data Source Load, and Stability

Upgrades can alter query editors/renderers, increase request fan-out, or shift caching. Even with accurate values, Critical dashboards too slow for incidents fail operational utility.

### 17.1. Metrics to Track

| Metric | Fair Comparison Method |
|---|---|
| Time-to-useful-data | Same browser/device/role, same data source and range |
| Query latency | Panel Inspector `Stats` or backend telemetry for identical queries |
| Query count | Number of query requests issued on dashboard load/reload |
| Response rows/series | Catch cardinality spikes or altered groupings |
| Frontend errors | Browser console/error notices where permitted |
| Backend timeouts | HTTP errors, retries, source health |
| Plugin memory/CPU | Monitor Grafana process/pods and plugin backends |
| Refresh stability | Stability across permitted auto-refresh intervals |

### 17.2. Never Compare Under Mismatched Load

If baseline ran during quiet hours while canary ran mid-incident, latency shifts reflect backend load. Match load conditions and run multiple samples before blaming the upgrade.

Do not invent arbitrary millisecond limits without knowing SLOs. Use existing dashboard load SLOs if defined; otherwise align baselines and targets with owners pre-rollout.

### 17.3. Cardinality and All Variables

Post-upgrade, a variable fetching extra options or altered matchers can multiply series by thousands. Inspect:

- Series counts for `service`/`instance` under All.
- `group by` clauses adding unneeded dimensions.
- `$__rate_interval`, Max data points, and Min interval.
- LogQL/TraceQL scan sizes over wide windows.
- Repeated panels multiplying queries across large variable lists.

If queries grow expensive, **narrow scopes, optimize queries/recording rules, and check data source backends**—never disable protections or elevate privileges just to keep heavy queries alive.

### 17.4. Conditional PERF Outcomes

A dashboard can **PASS semantics while FAILING performance**. Accurate charts timing out mid-incident still threaten operations. Report both statuses independently; never average away a Critical panel timeout.

## 18. Automating Smoke Tests in Dashboards-as-Code Pipelines

Avoid turning every test into manual clicking, yet never mistake **schema validation + HTTP 200 for end-to-end verification**. Automate low-risk, deterministic checks alongside targeted human reviews.

### 18.1. Automation Tiers

| Tier | Automatable | Does Not Prove |
|---|---|---|
| **Static checks** | JSON/YAML parse, schemas/versions, UIDs, plugin IDs, query refs | Backend holds matching metrics or right meaning |
| **API checks** | Grafana health, dashboard reads, authorized data source inventory | Panel rendering or user journeys |
| **Data checks** | Query Prometheus/Loki/Tempo on known fixtures | UI tooltips/legends/links work |
| **UI smoke** | Open dashboard, switch variables, inspect panel states | Operational accuracy in every incident |
| **E2E regression** | Follow RED→Loki/Tempo links, test Viewer/unauthorized | Live sampling or traffic limits |
| **Human review** | Semantic correctness, accessibility, runbook quality | Exhaustive state coverage automatically |

### 18.2. Illustrative Read-Only Shell Script for Lab Grafana

**Illustrative** script assuming `curl` and `jq`, a **read-only service account token** from a secret store, and target Grafana supporting Resource API v1:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

: "${GRAFANA_URL:?Set GRAFANA_URL for an authorized Grafana lab}"
: "${GRAFANA_TOKEN:?Provide a read-only service account token}"

NAMESPACE="default"
DASHBOARD_UID="checkout-service"

# Check Grafana process/API health. Insufficient to prove dashboard correctness.
curl --fail --silent --show-error \
  "${GRAFANA_URL}/api/health" >/dev/null

# Read-only Dashboard Resource API v1. Does not mutate dashboards.
curl --fail --silent --show-error \
  --header "Authorization: Bearer ${GRAFANA_TOKEN}" \
  --header "Accept: application/json" \
  "${GRAFANA_URL}/apis/dashboard.grafana.app/v1/namespaces/${NAMESPACE}/dashboards/${DASHBOARD_UID}" \
  | jq --exit-status \
      --arg uid "$DASHBOARD_UID" \
      '(.metadata.name == $uid) and (.spec.title | type == "string")'
~~~

Constraints:

- Run only in authorized environments with **read-only** tokens.
- Keep tokens out of repositories, shell history, and test logs.
- `NAMESPACE` depends on system org/namespace; `default` is illustrative.
- For older Grafana lacking Resource APIs, use matching endpoints—never guess URLs.
- Adjust JSON paths for `v2` rather than reusing `v1` assertions.

This checks only that **the endpoint serves the dashboard with valid UID/title types**. It skips data source queries, plugin renderers, and Viewer permissions, so it cannot serve as the sole GO gate.

### 18.3. Static Assertions on Dashboard Definitions

Pipelines can enforce:

~~~text
PASS if dashboard UID exists and is unique across managed manifests
PASS if panel type/plugin ID is on the approved allowlist
PASS if data source UID exists in the current environment inventory
PASS if query refs A/B/C contain no invalid duplicates within a panel
PASS if zero literal tokens/passwords/API keys appear
PASS if link hosts match allowlist and query strings hold no PII
PASS if JSON/schema validates against target version
WARN if dashboard version/schema shifted due to serialization
FAIL if production data source UID appears inside lab config
~~~

These static checks depend on **schema version and plugin structures**. Never blind-replace a data source UID across raw JSON; locate exact schema reference paths.

### 18.4. API-Based Data Checks

Against fixed synthetic datasets, authorized Prometheus/Loki/Tempo query APIs can assert:

- `http_requests_total` series exist inside the test window.
- Error ratio/p95 queries fall inside expected numerical bounds.
- LogQL selectors match expected streams/events.
- TraceQL or trace lookups locate retained reference traces.

Exact API paths depend on **backend versions, proxy routes, and permissions**; never hardcode one query endpoint across all organizations. With live data, numbers vary over time; compare query semantics directly against the backend.

### 18.5. Automated UI Tests Must Test Real Behavior

Staging browser E2E tests can:

1. Authenticate via approved mechanisms without hardcoded credentials.
2. Open Critical dashboard UID and wait for Critical panels to settle.
3. Select `environment=lab` and `service=checkout`.
4. Assert legends/titles and at least one scoped value/series render.
5. Follow data links to Loki/Tempo and verify target URL/state.
6. Return to dashboard and confirm filters/time ranges survive.
7. Verify unauthorized roles receive access denied.

Avoid brittle CSS class or DOM-position selectors that shift across Grafana releases. Prefer accessible labels/test IDs where supported, asserting **behavioral meaning** instead of legacy HTML layout.

### 18.6. Recording Test Evidence Safely

~~~text
Run ID:
Environment:
Grafana old -> new:
Plugin ID and old -> new:
Dashboard UID / folder:
Dashboard repo commit:
Datasources and tenant:
Absolute time range:
Test case ID:
Actual result:
Expected result:
PASS / FAIL / BLOCKED / N/A:
Evidence location (sanitized):
Change/issue ID:
Reviewer:
~~~

Keep raw PII, sessions, Grafana bearer tokens, sensitive Loki logs, and sensitive Tempo baggage out of CI artifacts. Redact retained evidence and apply retention/access controls.

## 19. Lab: Verifying Canary Grafana Post-Upgrade

This is a **lab exercise walking through an already-prepared upgrade scenario**, not instructions for upgrading production yourself. Goal: compare before vs. after, isolate regressions, and issue an evidence-backed GO/NO-GO decision.

### 19.1. Lab Prerequisites

Needed:

- **Baseline Grafana** and **Canary Grafana** running differing Grafana/plugin versions prepared by admins.
- Matching `checkout-service` dashboard on both, or both deployments reading the same Git definition.
- Lab Prometheus, Loki, Tempo data sources backed by **fixed/verified data**.
- At least one custom panel plugin if testing plugin upgrades (or substitute core panels if absent).
- Valid Viewer account, unauthorized account, and read-only test service account.
- Fixed historical absolute time range holding known events and an unexpired reference trace.
- Rollback plan owned by lab maintainers.

If lacking two live environments, pair baseline JSON/snapshots with one canary instance to verify structure, queries, and UX; mark unrunnable checks **BLOCKED**, never fabricating PASS.

### 19.2. Step 1 — Capture Baseline

On the source version:

1. Record Grafana version and plugin list/versions.
2. Export dashboard JSON in matching format; record UID/folder and commit.
3. Select `lab`/`checkout` and lock the absolute range.
4. Record request rate, 5xx ratio, p95, one log event, and one trace ID.
5. Capture screenshots of Critical panels after verifying sanitized data.
6. Test metrics→Loki and exemplar→Tempo links.
7. Record performance: query count, latencies, errors/notices.
8. Verify Viewer and unauthorized roles.

### 19.3. Step 2 — Check Canary Health and Plugin Matrix

On canary:

- Grafana version matches approved target.
- Panel/data source/app plugins match approved versions and signatures.
- Server logs show zero critical migration/plugin load errors.
- Data source health checks and test queries return valid responses.
- Dashboard UID exists with matching folder/permissions.
- IaC/source-of-truth commit matches expected revision.

**Do not immediately edit queries or dashboards upon spotting discrepancies.** Log the regression first so upgrade bugs stay separate from manual masking edits.

### 19.4. Step 3 — Verify Prometheus

Test on canary using the **exact same dataset and absolute range** as baseline:

~~~promql
sum by (service) (
  rate(http_requests_total{
    service="checkout",
    environment="lab"
  }[5m])
)
~~~

Record series count, label population, numbers, and units. Continue with 5xx ratio/p95 from Sections 9.3–9.4. For every query:

1. Same data source UID/backend and tenant?
2. Same time range and step?
3. Did UI migration alter query text?
4. Does live data still exist?
5. Did units, legends, or reducers shift?

### 19.5. Step 4 — Verify Loki and Tempo

Use LogQL/TraceQL from Sections 10–11. For the known simulated incident, Viewers must find the timestamped log and open the reference trace. If the trace ID expired past retention, mark **test data invalid** and pick a valid retained lab trace rather than blaming Tempo panels.

### 19.6. Step 5 — Verify Variables/Transformations

Test:

- `environment=lab`, `service=checkout`.
- Multi-select and All.
- `route` chained to `service`.
- Stat `Last` vs. `Max`; explain the difference.
- Table joins, sorting, and data links.
- An empty source to verify `No data`/errors remain distinct.

Never take down a live exporter just for negative testing. Use a **sandbox mock data source or empty-series dataset** without touching production sources.

### 19.7. Step 6 — Verify Layout and Plugins

Test:

1. Load overview on desktop and narrow screens.
2. Expand/switch rows, tabs, conditional panels, and repeated panels.
3. Check custom plugins if present: rendering, options, hover, and links.
4. Check units, thresholds, tooltips, color scales, and basic accessibility.
5. Diff against baseline screenshots semantically.

### 19.8. Step 7 — Verify Dashboards-as-Code

On canary:

- Verify runtime UID/title/folder/panel counts via UI or read-only API.
- Verify applied Git commit/manifest version.
- Test reconciliation on a **separate canary dashboard**, never production dashboards.
- Check data source UIDs across panels/variables/annotations.
- Verify save/revert behavior per resource manager and Editor rights.
- If API schemas shifted v1↔v2, read under matching representations before diffing.

### 19.9. Step 8 — Verify Permissions and Sharing

With a valid Viewer account, walk through:

~~~text
Open checkout lab
  -> spot HTTP 5xx spike timestamp
  -> open Loki logs in same window
  -> open linked Tempo trace
  -> return to overview without losing scope
~~~

Unauthorized accounts must be denied access to restricted dashboards or data sources. Never enable public sharing just to test links; use synthetic data and dedicated approval if sharing is explicitly in scope.

### 19.10. Step 9 — Record Results

| Case | Expected | Actual in Lab | Status |
|---|---|---|---|
| T01 Dashboard UID | Opens right UID/folder | Fill after running | PASS/FAIL |
| T02 Plugins | Loaded and validly signed | Fill after running | PASS/FAIL |
| T03–T04 Prometheus | Matching numbers and time | Fill after running | PASS/FAIL |
| T05 Loki | Matching stream/time | Fill after running | PASS/FAIL |
| T06 Tempo | Right trace ID and spans | Fill after running | PASS/FAIL |
| T07 Variables | Single/multi/All accurate | Fill after running | PASS/FAIL |
| T08 Transforms | Accurate formulas and reduces | Fill after running | PASS/FAIL |
| T09 Layout | Critical panels unobstructed | Fill after running | PASS/FAIL |
| T10 Links | Scope/time/roles preserved | Fill after running | PASS/FAIL |
| T11 Permissions | Boundaries enforced | Fill after running | PASS/FAIL |
| T12 Provisioning | Repo/runtime consistent | Fill after running | PASS/FAIL |
| T13 Performance | Within agreed budget | Fill after running | PASS/FAIL |

**Expected deliverable:** a **regression report** detailing what stayed intact, what shifted, and what remained untested, paired with a clear decision—never simply "Grafana is on the new version."

## 20. Troubleshooting: Isolating Regressions and Root Causes

Bugs surfacing around an upgrade are **not always caused by the upgrade itself**. Isolate layer by layer: server, plugins, data sources, queries, panel renderers, dashboard definitions, and permissions.

### 20.1. Symptom → Diagnostic Path Table

| Symptom | Possible Cause | Verification Step |
|---|---|---|
| Grafana UI unreachable | Server startup/DB migration/proxy/auth error | Health, logs, DB, rollback criteria |
| Dashboard UID returns 404 | Changed UID/folder/org or failed provisioning | Repo commit, runtime API, folder/roles |
| Panel shows "Plugin not found" | Plugin uninstalled, incompatible, bad signature | Plugin catalog, versions, server logs/signatures |
| Panel opens yet chart is blank | Missing backend data, altered query model/labels | Explore, data source UID, range, errors |
| Only one source's panels fail | Specific data source plugin/auth/tenant issue | Data source health, proxy/backend logs |
| Prometheus request rate differs | Altered selector/step/rate window, labels, source | Compare expressions, range, step, series counts |
| Error ratio becomes NaN | Zero denominator, missing numerator series | Check traffic, telemetry, variables, division |
| p95 jumps 1000× | Seconds↔milliseconds formatter shift | Check metric unit, query, Standard options |
| Logs display differently | Loki labels/parsers/timezones/retention | Explore with same query and range |
| Tempo cannot find trace | Sampling, retention, trace ID/tenant, bad link | Test known retained trace |
| Exemplar link opens wrong Tempo | Broken data source UID/tenant mapping | Check link config and trace destination |
| Multi-value/All returns No data | Mismatched matcher/regex interpolation | Inspect interpolated query; test 1 vs. many values |
| Variables empty | Variable query targets old data source | Variable query/data source permissions |
| Table panel drops rows | Join/transform field schema shifted | Inspect data pre- and post-transformation |
| Stat shows stale value | `Last non-null` holds sample before scrape died | Check timestamps, reducers, telemetry health |
| Threshold colors flip on identical numbers | Unit/min/max/override/value mapping changed | Check field configs and panel JSON |
| Repeated panels vanish | Variable/layout migration/conditional visibility | Check UI engine and selected variable |
| Dashboard UI edits vanish | Provisioning/Git Sync reconciled | Compare Git/controller/runtime and update policy |
| API smoke fails on v13 | Legacy routes/schemas/permissions shifted | Check `/apis` v1/v2 API contracts |
| Viewer lost Loki rights | Folder/data source/backend RBAC shifted | Role-based negative/positive tests |
| Viewer sees extra tenants | Broken data source permissions/tenant boundaries | Halt rollout; fix backend policy |
| Query time spikes | All/cardinality, caching, plugin queries, backend load | Query count, Stats, backend telemetry |
| Grafana CPU/memory spikes | Plugin backend/load, repeated queries | Compare versions, resource usage, canary traffic |
| Internal/share links open wrong time | Relative ranges/variables dropped | Lock absolute ranges and check URLs |
| Alert rules unstable | Alerting pipeline/rules/provenance independent of dashboards | Check rules/evaluations and notifications safely |

### 20.2. Decision Tree

~~~mermaid
flowchart TD
    A[Post-upgrade regression] --> B{Grafana and dashboard UID readable?}
    B -->|No| C[Server / DB migration / provisioning / auth]
    B -->|Yes| D{Panel plugin loads and renders?}
    D -->|No| E[Plugin version / signature / renderer]
    D -->|Yes| F{Query works in Explore?}
    F -->|No| G[Data source UID / tenant / query / backend]
    F -->|Yes| H{Panel and transforms accurate?}
    H -->|No| I[Field config / transform / reduce / layout]
    H -->|Yes| J{Viewers and links accurate?}
    J -->|No| K[RBAC / time range / URL / drilldown]
    J -->|Yes| L[Compare performance and baseline]
    C --> M[Triage, decide NO-GO or rollback]
    E --> M
    G --> M
    I --> M
    K --> M
    L --> N[GO if all mandatory gates pass]
~~~

### 20.3. Separating Upgrade Bugs from Live Data Bugs

Ask three questions:

1. **On the old version with identical data source and absolute range, does it fail?**
2. **On the new version querying Explore directly, do identical series/labels return?**
3. **With identical dashboard definitions and datasets, did only UI/plugins shift?**

If Explore returns no data on both versions, inspect sources/backends first. If Explore works cleanly while only canary panels misrender, focus on plugins/transforms/visualizations.

### 20.4. Capturing Safe Evidence

A solid issue ticket contains:

~~~text
Issue: OBS-GRAFANA-UPGRADE-017
Dashboard UID: checkout-service
Panel ID / plugin: 12 / timeseries
Baseline core/plugin: version pair
Canary core/plugin: version pair
Source UID / tenant: sanitized identifier
Absolute time range: known lab interval
Expected: 5xx ratio for checkout/lab, Percent(0-100)
Actual: No data only on canary when All selected
Reproduce: pick service All, inspect interpolated query
Evidence: sanitized query expression and error notice
Hypothesis: regex interpolation/variable options
Severity: P1 (per internal policy)
Next action: inspect query var and data source mapping
~~~

**Never** attach bearer tokens, raw PII, customer log payloads, or sensitive Tempo baggage to regular issue trackers.

## 21. GO/NO-GO Decisions, Rollbacks, and Post-Rollout Monitoring

### 21.1. Sample Defect Severity Rubric

| Illustrative Level | Criterion | Action |
|---|---|---|
| **P0 — Security/data** | Tenant leak, broken permissions, wrong numbers risking severe decisions | Halt rollout; trigger incident response and planned rollback |
| **P1 — Critical task FAIL** | On-call cannot view RED/SLO or loses investigation logs/traces | NO-GO; fix or roll back |
| **P2 — Major degradation** | Key dashboard slow, awkward layout yet approved workaround exists | Evaluate CONDITIONAL GO with owner/time-bound fix |
| **P3 — Minor** | Spacing, icons, tooltips with zero impact on decisions | May GO and track in backlog |

This is a **suggested** rubric, not official Grafana policy. Set severities by actual impact and internal pre-change agreements.

### 21.2. GO Criteria

- All **Critical dashboards** pass data, semantic, permission, and journey gates.
- Plugin versions/signatures are compatible; no missing plugins affect tasks.
- UIDs/folders/provisioning/Git Sync/REST APIs supporting automation stay consistent.
- No data and telemetry health remain distinct—never hidden behind value mappings.
- Canary performance fits agreed thresholds.
- Owners, rollback plans, and post-deploy monitoring exist.
- Any remaining minor discrepancies are triaged, approved, and assigned fix deadlines.

### 21.3. CONDITIONAL GO

Consider only when bugs **do not affect security, data accuracy, or core on-call tasks**, with an approved workaround, owner, and deadline—e.g., minor spacing drift on a secondary chart while RED/USE/Logs/Traces, permissions, and alerting work cleanly.

Never abuse CONDITIONAL GO to waive "untested" status on critical checks.

### 21.4. NO-GO and Rollback

When P0/P1 hits:

1. **Halt rollout** before spreading to more instances.
2. Record versions, plugin matrices, dashboard UIDs, and regression evidence.
3. Assess blast radius and alert incident/change owners.
4. Follow the **rehearsed** rollback runbook covering DB, Grafana image, plugins, and provisioning.
5. If DB migrations prevent clean binary downgrade, execute the approved **safe restore path**—never force old binaries onto migrated databases.
6. Post-rollback, rerun smoke + security/data tests on the restored system.
7. Record root-cause hypotheses, open issues, and retry plans.

An isolated plugin defect may be fixed with a **supported plugin version** without rolling back all of Grafana—pick the lowest-risk path approved by the change owner.

### 21.5. Post-Upgrade Monitoring

Post-rollout, monitor through the change window and stabilization period:

- Grafana HTTP errors, frontend exceptions, plugin errors, and data source query failures.
- Dashboard load/query latencies and backend cardinality.
- User reports of No data, access denied, or broken drilldowns.
- SLO/alert rules evaluating and notifying cleanly.
- Git Sync/provisioning remaining drift-free across reconciles.
- On-call feedback during real operational tasks.

Never declare "upgrade complete" merely when containers report Running. Close the change only once **all gates pass and monitoring shows zero critical regressions**.

### 21.6. Final Decision Record Template

~~~text
Change ID:
Grafana version: before -> after
Plugin matrix: before -> after
Canary environment / time:
Critical dashboard UIDs:
Datasources/tenant checked:
Git commit/provisioning source:
G0 preflight: PASS / FAIL / BLOCKED
G1 platform: PASS / FAIL / BLOCKED
G2 smoke: PASS / FAIL / BLOCKED
G3 correctness: PASS / FAIL / BLOCKED
G4 E2E: PASS / FAIL / BLOCKED
G5 permissions: PASS / FAIL / BLOCKED
G6 IaC: PASS / FAIL / BLOCKED
G7 performance: PASS / FAIL / BLOCKED
Open issues and risk acceptance:
Decision: GO / CONDITIONAL GO / NO-GO / ROLLBACK
Reviewer / approver:
Next review time:
Rollback owner and reference:
~~~

Archive records per internal process without embedding secrets or sensitive telemetry.

## 22. Self-Check Exercises and Checklist

### Exercise A — Health Endpoint

**Scenario:** Post-upgrade, `GET /api/health` succeeds and Grafana's login screen opens. Can dashboard regressions be marked PASS?

**Answer:** No. Health checks only confirm partial platform status; verify dashboard UIDs, plugins, accurate data, variables, transformations, links, and permissions.

### Exercise B — Missing Plugin

**Scenario:** A third-party panel plugin fails to load post-upgrade, with logs citing invalid signature. What should you do?

**Answer:** Check plugin compatibility, version, and signature; install an approved signed release; never disable signature checks arbitrarily or drop the panel without review.

### Exercise C — Valid Numbers, Wrong Environment

**Scenario:** The p95 panel shows plausible numbers, yet its data source UID points to production inside canary lab. How do you score it?

**Answer:** Severe scope/correctness FAIL. Fix data source mapping/permissions and retest—never accept merely because "numbers appeared."

### Exercise D — API v1 and v2 JSON Differ

**Scenario:** Reading the same dashboard via Resource API v1 and v2 yields a huge JSON diff. Does that prove the migration broke the dashboard?

**Answer:** No. Both schemas represent structures differently; compare within matching API schemas or semantic fields. Also check `status.conversion.failed` and UI results.

### Exercise E — Differing Live Values

**Scenario:** Request rate was 50/s pre-upgrade and 80/s post-upgrade, measured an hour apart. Did the upgrade break math?

**Answer:** Unproven. Live traffic changes. Compare across identical absolute ranges/sources, queries, steps, labels, and backend state before concluding.

### Exercise F — All Variable

**Scenario:** A query with `service="$service"` works for one service yet returns No data on `All`. How do you investigate?

**Answer:** Inspect interpolation and matchers; multi-value/All generally requires regex `=~` and proper formatting. Retest single/multi/All while ensuring no unintended tenant widening.

### Exercise G — Transformations

**Scenario:** Queries A and B are accurate, yet the Stat ratio doubled post-upgrade. Where do you look?

**Answer:** Inspect join cardinality/keys, timestamp alignment, transformation order, expressions, Stat reducers, and field overrides—not just query strings.

### Exercise H — Missing Tempo Trace

**Scenario:** A baseline trace ID is missing post-upgrade because retention expired. Should this be logged as a plugin regression?

**Answer:** Not yet. Test data became invalid. Pick a valid retained lab trace or synthetic trace and retest on the same source/tenant before concluding.

### Exercise I — Provisioning

**Scenario:** An Editor edits a dashboard in UI, saves cleanly, yet minutes later it reverts to the old copy. Why?

**Answer:** The dashboard may be managed by provisioning/Git Sync/controller reconciling from source of truth. Check the manager and update the right file/repo instead of editing runtime only.

### Exercise J — Viewer Lacks Permissions

**Scenario:** Admin opens Loki Explore cleanly; on-call Viewer gets access denied. Has the dashboard PASSED?

**Answer:** No. Must test with real target roles. Fix data source/backend permissions using least privilege without granting blanket Admin rights.

### Exercise K — Units and Reductions

**Scenario:** Stat still displays 900, yet unit flipped from milliseconds to seconds and reducer shifted from Last to Max. Is that purely cosmetic?

**Answer:** No. Units and reducers alter numeric meaning and thresholds, risking wrong operational decisions. Fix and regression-test.

### Exercise L — Database Rollback

**Scenario:** Core upgrade fails and the team wants to swap back to the old image while keeping the newly migrated database. Is that guaranteed safe?

**Answer:** No. Running an older binary against a migrated DB schema may be unsupported. Use an approved, rehearsed restore/rollback path.

### Exercise M — Plugins and Git Sync

**Scenario:** Staging runs a new panel plugin version, while production runs an older plugin and Git Sync auto-reconciles the new dashboard definition. What must happen?

**Answer:** Maintain per-environment plugin version matrices, prevent definitions from outpacing production plugin capabilities, sequence rollouts, and test rollback/reconciliation. Never assume staging pass guarantees prod pass with mismatched dependencies.

### Exercise N — Release Decision

**Scenario:** All Critical panels pass, yet one decorative panel has slight spacing drift; Viewers, permissions, links, and performance look great. Roll back everything?

**Answer:** Depends on severity/risk and change rules. CONDITIONAL GO with an issue owner/deadline may work if it genuinely affects neither tasks nor security. Never apply that exception to wrong data or over-broad permissions.

### Exercise O — No Data and Healthy

**Scenario:** Post-upgrade, Prometheus stops scraping a target; the panel paints No data green as "Healthy." How do you grade it?

**Answer:** Correctness and telemetry health FAIL. Absent data never proves service health; distinguish No data from zero and inspect targets/sources.

### Pre-Release Checklist

**Preparation**

- [ ] Inventory Critical dashboards, UIDs/folders, plugins, data sources/backends, and owners.
- [ ] Tested database/config/dashboard backups and rollback plan ready.
- [ ] Read release notes, upgrade guides, plugin changelogs, and schema/API changes.
- [ ] Captured baseline with fixed datasets/absolute ranges, query expressions, and performance.
- [ ] Finalized test cases/gates and Go/No-Go criteria.

**Staging / Canary**

- [ ] Grafana health, plugin signatures, and dependency matrix pass.
- [ ] Every Critical dashboard opens by right UID with zero missing panels.
- [ ] Prometheus: rate, error ratio, p95, labels, and units accurate.
- [ ] Loki: streams, parsers/filters, timestamps, and retention properly interpreted.
- [ ] Tempo: trace IDs, spans, exemplars, and links match right tenant.
- [ ] Single/multi/All/chained variables, time ranges, and annotations pass.
- [ ] Transformations, Stat reducers, thresholds, Tables, and layouts pass.
- [ ] IaC/Git Sync/provisioning/runtime APIs consistent with zero drift.
- [ ] Viewers and unauthorized roles verified with zero tenant data leaks.
- [ ] Performance fits approved budgets.
- [ ] Negative tests separate No data, zero, and errors.

**Handover**

- [ ] Sanitized PASS/FAIL/BLOCKED test report delivered per case.
- [ ] Issue owners and risk evaluations assigned for remaining items.
- [ ] Approved GO/NO-GO/ROLLBACK decision recorded.
- [ ] Post-deploy monitoring active for queries, plugin errors, links, RBAC, and alerting.
- [ ] Never equate "version updated" with "dashboards accepted."

## 23. Official References

### Grafana Upgrades and Backups

- [Grafana — Upgrade Grafana](https://grafana.com/docs/grafana/latest/upgrade-guide/): official upgrade paths.
- [Grafana — Upgrade strategies](https://grafana.com/docs/grafana/latest/upgrade-guide/when-to-upgrade/): upgrade strategies, plugin compatibility, and release planning.
- [Grafana — Upgrade to v13](https://grafana.com/docs/grafana/latest/upgrade-guide/upgrade-v13/): notes across Grafana v13 releases.
- [Grafana — What's new in Grafana v13](https://grafana.com/docs/grafana/latest/whatsnew/whats-new-in-v13/whats-new-in-v13-0/): dashboard layouts, Git Sync, and breaking changes.
- [Grafana — Back up Grafana](https://grafana.com/docs/grafana/latest/administration/back-up-grafana/): backing up databases, configs, and plugin artifacts.

### Plugins and Dashboards as Code

- [Grafana — Plugin management](https://grafana.com/docs/grafana/latest/administration/plugin-management/): plugin types, updates, and governance.
- [Grafana — Plugin signatures](https://grafana.com/docs/grafana/latest/administration/plugin-management/plugin-sign/): verifying signatures and unsigned/invalid states.
- [Grafana — Provision Grafana](https://grafana.com/docs/grafana/latest/administration/provisioning/): data source/dashboard provisioning, `allowUiUpdates`, watchers/polling.
- [Grafana — Managed resources](https://grafana.com/docs/grafana/latest/as-code/resources/manage-resources/): resource owners/managers and reconcile behavior.
- [Grafana — Dashboard HTTP API](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/dashboard/): Resource APIs v1/v2, dashboard UIDs, and representations.
- [Grafana — Resource history HTTP API](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/resource-history/): reading resource version history.

### Inspecting Panels and Data

- [Grafana — Panel Inspector](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): Data, Stats, Query, errors/notices, and JSON.
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-standard-options/): units, field options, thresholds.
- [Grafana — Data links](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/): passing context and linking from panels.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()`, `histogram_quantile()`.
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/): selectors, filters, metric queries.
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/): trace/span search queries.

**Key takeaway:** **a Grafana or plugin upgrade is only complete when dashboards still support live operational work.** Capture baselines, backups, and version matrices beforehand; test across layers from platform/UIDs/plugins down to queries, variables, transformations, logs/traces, permissions, and dashboards-as-code. Compare **against identical sources and time ranges**; distinguish semantic regressions from JSON/schema or pixel differences; never confuse No data with zero, health endpoints with acceptance, or Admin tests with Viewer rights. Ground GO/NO-GO/ROLLBACK decisions in evidence, recoverability, and the Critical dashboards on-call truly depends on.
