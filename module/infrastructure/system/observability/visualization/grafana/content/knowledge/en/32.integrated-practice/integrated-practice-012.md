# Testing View Permissions, Links, Performance, and Readability

A Grafana dashboard is only on-call ready when four questions all have clear answers: **can the right people view it, do links preserve context, does the dashboard respond fast enough, and can on-call read what is happening accurately?** A fast dashboard where Viewers hit 403 is unusable. A dashboard with proper permissions whose data links open the wrong service leads to wrong decisions. A colorful chart lacking clear units, legends, or No data representation also fails on-call during an incident.

This lab belongs to the **Integrated Practice** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. Learners design Grafana dashboards to query and visualize metrics, logs, and traces from **Prometheus, Loki, Tempo**, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze incidents. This lesson brings those capabilities together into a pre-handover verification workflow for operations teams.

> **Practical goal:** a user with the right role can open the dashboard, pick the right service and time range, navigate from metrics to logs/traces, read statuses accurately, and complete the task within an acceptable timeframe.

## 1. Learning Objectives

After completing this lab, learners can:

1. Design a user/group/role matrix and verify dashboard view permissions.
2. Distinguish organization, folder, dashboard, and data source permissions.
3. Test Viewer, Editor, and additional role permissions per edition/configuration.
4. Verify dashboard links, panel links, data links, and Explore links.
5. Preserve service, environment, variable values, organization, and time range during drill-down.
6. Test links when variables hold single values, multiple values, All, or special characters.
7. Measure dashboard load time, query duration, response size, and render time.
8. Evaluate the impact of panel count, refresh interval, cardinality, and concurrent viewers.
9. Audit readability of titles, units, legends, thresholds, colors, tables, and empty states.
10. Evaluate dashboards across differing viewports and user roles.
11. Distinguish permission failures, query failures, missing data, and presentation bugs.
12. Build an end-to-end test matrix with expected results and evidence.
13. Propose verifiable fixes, run regressions, and make release decisions.

## 2. Integrated Problem: Checkout Dashboard During On-Call

Suppose the SRE team operates the Checkout service. During an incident, on-call must quickly answer:

- Did request rate drop abnormally?
- Did the HTTP 5xx ratio spike?
- Did p95 latency breach the SLO?
- Which service, environment/region/cluster is impacted?
- Where are matching error logs in Loki?
- Which traces show slow or failing requests in Tempo?
- Who can view the dashboard and data? Who can edit the dashboard?
- Do shared links open the right service and incident window?
- Is the dashboard readable on an on-call engineer's laptop screen?
- Does the dashboard stay responsive when multiple people open it simultaneously?

The sample dashboard uses these variables:

| Variable | Illustrative Values | Purpose |
|---|---|---|
| `environment` | staging, production | Separate environments |
| `region` | ap-southeast-1, ap-northeast-1 | Pick region |
| `cluster` | prod-a, prod-b | Pick cluster |
| `service` | checkout-api, checkout-worker | Pick service |
| `namespace` | checkout, payments | Pick namespace |
| `pod` | checkout-api-7c8d, checkout-api-9f3 | Instance drill-down |

Panels:
- **Traffic:** RPS per service.
- **Errors:** HTTP 5xx ratio.
- **Latency:** p95/p99 with explicit seconds or milliseconds units.
- **Availability / SLO:** target status and error budget if a metric contract exists.
- **Logs:** recent ERROR lines from Loki.
- **Traces:** links or trace lists from Tempo.
- **Deployments / annotations:** release timestamps and operational events.

Service names, labels, SLOs, and figures in this lesson are illustrative fixtures. During practice, substitute your sandbox's approved metric contract and permissions.

### 2.1. Personas to Test

| Persona | Job Role | Needs |
|---|---|---|
| **On-call Viewer** | Product on-call | View dashboard, pick variables, open links, Explore if authorized |
| **Service Editor** | Checkout owning team | Edit panels/queries in assigned folder |
| **Platform Admin** | Platform team | Manage folders, data sources, permissions, and provisioning |
| **Auditor / Read-only** | Reviewer/auditor | Read authorized content without editing |
| **Unauthorized Viewer** | Negative-test account | Verify access is denied where restricted |

Never use an Admin account to simulate Viewer experience. Test using the exact identity and organization end users actually use.

## 3. Permission Model: Testing the Right Layer

Grafana enforces multiple control layers. A "Viewer can open the dashboard" test does not prove every data source is properly protected.

### 3.1. Organization Roles

Common basic roles:
- **Viewer:** reads dashboards and data within granted permissions.
- **Editor:** creates/edits permitted dashboards and resources.
- **Admin / Organization Admin:** administers organization scope.
- **Grafana server admin:** instance-wide administrative authority spanning beyond one organization.

Effective permissions also depend on folder/dashboard permissions and edition-specific RBAC features. Never infer uniform permissions purely from role names; inspect actual roles and effective permissions.

### 3.2. Folder and Dashboard Permissions

Folders organize dashboards and assign permissions. Folder permissions can inherit down to dashboards and subfolders. Common permission levels:
- **View:** view the folder and granted resources.
- **Edit:** edit dashboards/resources within scope.
- **Admin:** manage permissions on the folder/dashboard.

Folder permissions exist in Grafana OSS, Enterprise, and Cloud. Granular RBAC and data source permission controls carry edition-specific availability; do not conflate the two feature sets.

Verify:
1. Can Viewer see the required folder and dashboard?
2. Can Viewer open the dashboard via direct URL?
3. Can Viewer edit/save the dashboard? Typically expected: no.
4. Can Service Editor edit their team's folder?
5. Can Service Editor edit another team's folder? Typically expected: no.
6. Do parent folder permission changes propagate to subfolders/dashboards as expected?
7. Do provisioned / as-code dashboards carry explicitly declared permissions?

**Provisioning note:** UI-created folders may inherit default permissions based on organization roles. As-code folders (Terraform/API/provisioning) require explicit permission declarations; never assume UI defaults apply automatically. Read actual configs and test with real accounts.

### 3.3. Datasource Permissions Are a Separate Layer

Dashboard view permission does not mean everyone can query every data source in all deployments.

- Folder/dashboard permissions govern who views/edits dashboard resources.
- Datasource query permissions, tenant identities, and Prometheus/Loki/Tempo backend permissions govern which data users can read.
- Grafana Enterprise/Cloud offer granular RBAC and data source permissions; availability and configuration vary by edition/version.
- In Grafana OSS or environments lacking granular data source permissions, evaluate default roles, proxy/access modes, and backend/tenant auth. Never assume hiding a panel secures underlying data.

A Viewer authorized for a production dashboard yet restricted from sensitive logs must be blocked at the data source/backend/tenant layer. Test direct queries in Explore if the role has Explore access, and test URL/data links.

### 3.4. Sample Permission Matrix

| Resource | On-call Viewer | Service Editor | Platform Admin |
|---|---|---|---|
| Folder `Production/Checkout` | View | Edit | Admin |
| Dashboard Checkout | View | Edit in folder | Admin |
| Production Prometheus datasource | Query if granted | Query if granted | Manage |
| Production Loki datasource | Query permitted logs only | Per team/tenant | Manage |
| Production Tempo datasource | Query permitted traces only | Per team/tenant | Manage |
| Other team dashboard folders | None | None | Per duties |
| Datasource configuration | None | None | Yes |
| Folder permissions | None | None | Yes |

This is a desired lab matrix, not Grafana's default permissions. Adapt to your edition, tenancy, and organizational policy.

### 3.5. Permission Testing Rules

- Use real accounts/roles—never impersonate merely by relabeling notes.
- Test both UI navigation and direct URLs.
- Test dashboard links, panel links, and data links.
- Test data source queries via both dashboards and Explore (where permitted).
- Verify 403 / permission denied renders explicitly rather than masquerading as No data.
- Test users from other organizations/tenants.
- Confirm denied users cannot bypass restrictions via alternative drill-down paths.
- Never elevate privileges temporarily just to force a test to PASS.

## 4. Testing Links and Preserving Investigation Context

Links turn an overview dashboard into an investigation workflow. A valid link lands on the right destination carrying all required context.

### 4.1. Distinguishing Link Types

| Link | Trigger | Expected Outcome |
|---|---|---|
| Dashboard link | Dashboard top link bar | Navigates to related dashboard carrying selected variables/time range |
| Panel link | Menu/icon beside panel title | Opens dashboard, panel, or external page |
| Data link | Data point, series, table cell, or field | Drills down scoped to clicked value |
| Explore link | Panel/field/dashboard link | Opens Explore with target data source/query/context |
| Trace link | Trace ID or correlation | Opens exact trace in Tempo |
| Log-to-trace link | Trace ID field in log | Opens matching trace when correlation is configured |

Never test one link type and assume all others work.

### 4.2. Context That Must Be Preserved

For every link, specify what must be passed:
- Destination dashboard UID/path.
- `orgId` or organization/tenant context where applicable.
- Time range `from` and `to`.
- `var-<name>` for template variables.
- Field value / series labels for data links.
- Datasource UID or data source selector for Explore links.
- Trace ID / log filters for signal drill-down.

Dashboard links offer toggles to include current time range and current template variable values. For historical incidents, prefer absolute `from`/`to` so recipients reopen the exact same window. Relative ranges drift depending on when opened.

### 4.3. Multi-Value Variables in Links

Grafana uses query parameters shaped `var-<name>=value`. When forwarding multiple values for one variable, repeat the parameter:

```text
?var-service=checkout-api&var-service=checkout-worker
```

In data links, the `queryparam` formatter emits repeated parameters for a variable:

```text
/d/checkout-detail/checkout?${var-service:queryparam}
```

When chaining multiple variables, join formatters with `&`:

```text
/d/checkout-detail/checkout?${var-environment:queryparam}&${var-service:queryparam}&${var-region:queryparam}
```

Destination dashboards must define matching variable names. If the source uses `service` while the target expects `app`, map explicitly or standardize names; never expect Grafana to guess mappings.

### 4.4. Links Preserving Time Range

Test these cases:
1. Open link while dashboard is on Last 15m.
2. Open link while dashboard is on Last 24h.
3. Pick an absolute incident window.
4. Open link immediately and reopen later.
5. Check timezones and panel relative-time overrides.
6. Confirm target panel queries execute over the passed window.

Expected results must specify whether the link preserves the current time range or intentionally resets to the target dashboard's default.

### 4.5. Data Links by Field/Series

Example: clicking a service on an errors panel to open the Logs dashboard:

```text
/d/checkout-logs/logs?var-service=${__field.labels.service}&var-environment=${__field.labels.environment}&from=${__from}&to=${__to}
```

Exact field variable syntax depends on data frame structure and visualization. Never copy an example without opening **Inspect Data** to verify actual fields/labels. If `service` or `environment` is missing from the frame, the link produces a valid URL that opens the wrong dashboard state.

### 4.6. Security and External Links

- Never embed API tokens, credentials, session IDs, or secrets in URLs.
- Keep unapproved PII/customer identifiers out of links.
- Review external link domains/targets against allowlists.
- Never trust raw values from text-box/custom variables concatenated into URLs/queries without escaping controls.
- Test data links as Viewer, not solely Editor.
- `skipUrlSync` suppresses a variable from URL query parameters, yet never replaces RBAC or backend authorization.

### 4.7. Link Test Checklist

For each link, record:

| Field | Question |
|---|---|
| Source | Which dashboard, panel, or field triggers the link? |
| Target | What are the target UID/path and organization? |
| Identity | Which user/role clicks the link? |
| Variables | Which variable names and values must pass through? |
| Time range | Relative or absolute? |
| Datasource | Does Explore/target bind the right data source? |
| Expected | Which target data/panels must appear? |
| Negative | What happens when unauthorized or when the value doesn't exist? |

## 5. Measuring and Testing Performance Under Realistic Usage

Performance means more than query duration. On-call needs to know when the dashboard becomes usable, which panels lag, and whether filtering/linking stays responsive.

### 5.1. Pre-Test Baseline

Record:
- Grafana version/edition and data source plugin versions.
- Dashboard UID/version and panel count.
- Queries per panel and variable queries.
- Time range, timezone, and variable selections.
- Refresh interval.
- User role, browser, viewport, and network path.
- Concurrent viewers or simulated workload.
- Time to first critical panel and time until all critical panels finish.

Hold these conditions constant when comparing before and after optimizations.

### 5.2. Measure Queries, Network, and Browser Separately

**Query / Inspector**
- Open Panel Inspector / Query Inspector.
- Record query duration, query count, rows/series, responses, and errors.
- Confirm variables interpolated cleanly.
- Contrast heavy panels against lightweight panels.

**Network**
- Inspect the request waterfall.
- Record TTFB, download time, response payload size, and request count.
- Identify which data source owns slow requests.

**Browser**
- Capture a Performance profile on staging.
- Inspect scripting, layout, paint, and long tasks.
- Test hovering, zooming, dropdowns, and table sorting.
- Watch memory growth across repeated refreshes.

Fast backend queries don't guarantee smooth browser rendering. Large JSON responses freeze the browser; conversely, high query durations point to data sources, queries, or backends.

### 5.3. Factors to Test

| Factor | Experiment | Risk Signal |
|---|---|---|
| Panel count | Lean dashboard vs. full dashboard | Concurrent panel queries saturate backend |
| Query count | One query/panel vs. many queries | Rising request count/concurrency |
| Refresh | Aligned to ingest interval vs. aggressive | Overly rapid refresh loads backend |
| Time range | Last 15m, 1h, 24h, 7d | Wide ranges fetch massive payloads |
| Cardinality | Service-level vs. pod/route-level | Series/rows explode |
| Multi-value | 1, 3, and many services | Query scope/series expand |
| Repeated panels | 1, 4, and 12 values | Heavy browser render/layout |
| Logs | Narrow selector vs. broad | Huge log payloads |
| Traces | Scoped service/trace ID vs. broad search | Slow trace queries/searches |
| Viewers | 1 vs. multiple concurrent viewers | Datasource concurrency/queueing |

### 5.4. Optimize at the Right Layer

- Filter labels and time ranges early.
- Aggregate series at the data source before shipping to the browser.
- Use Top-K where it fits the question, keeping in mind the backend still evaluates input expressions.
- Use recording rules for repeated expensive queries when worthwhile.
- Tune Max data points and Min interval to needed visual resolution.
- Trim unnecessary variable queries and repeated panels.
- Set refresh intervals matching operational needs and data cadence.
- Cap returned log lines and trace details.
- Reserve transformations for light presentation/joining; avoid fetching huge datasets only to filter in the browser.
- Scale Grafana/data sources only after measurements confirm that bottleneck.

### 5.5. Illustrative Lab Baseline and Targets

The figures below are **synthetic practice targets**, not universal Grafana SLOs.

| Metric | Hypothetical Baseline | Lab Target |
|---|---|---|
| Traffic panel appears | 4 s | ≤ 3 s |
| Critical dashboard panels ready | 9 s | ≤ 6 s |
| Overview panel query p95 | 2.5 s | ≤ 1.5 s |
| Series in overview panel | 1,500 | ≤ 100 |
| Returned log rows | 5,000 | ≤ 500 |
| Post-load browser interaction | Janky on hover | Smooth hover/zoom |

In production, agree on SLOs with users based on data source capacity and network conditions. Never auto-reject systems with different workloads based on example lab targets.

## 6. Readability and Accurate Data Interpretation

A readable dashboard lets users answer questions without guessing what colors, units, or empty states mean.

### 6.1. Hierarchy and Titles

- Place Traffic, Errors, Latency, and SLO at the top in on-call question order.
- Tuck detailed panels inside Rows/Tabs or drill-down dashboards.
- Panel titles must name metric, scope, and dimension, e.g., `5xx ratio — checkout-api`.
- Panel descriptions explain metric definitions, aggregations, units, and caveats.
- Avoid generic titles like `Panel 1`, `Status`, `Query A`.
- Use consistent service/environment naming across dashboards, links, and legends.

### 6.2. Units and Number Formatting

Configure accurate units:
- Request rate: requests/second (req/s).
- Error ratio: percent (%), never confusing `0.05` with `5%`.
- Latency: seconds (s) or milliseconds (ms), consistently.
- Bytes: B, KiB/MiB, or decimal units per convention.
- Duration: s/ms.
- Count: integer with appropriate precision.

Verify decimals, prefixes/suffixes, thresholds, and null handling. Never show `0.95` without clarifying whether it is a ratio, percentile, or seconds.

### 6.3. Colors and Thresholds

- Keep color semantics consistent across panels.
- Ground thresholds in real SLOs/service contracts.
- Never rely solely on red/green; include labels, icons, text, or threshold lines.
- Check both dark and light themes if supported.
- Ensure sufficient contrast against panel backgrounds.
- Avoid overwhelming series palettes that make legends hard to scan.
- Ensure color thresholds never paint No data to look healthy.

Color is not data. Keep numbers, units, labels, and status text visible so users understand without relying on color perception.

### 6.4. Legends and Tooltips

- Legends must identify which service/region/status each series represents.
- Keep aliases/label formats concise without stripping distinguishing info.
- Pick legend placement matching series count.
- Test tooltips when many series overlap at a timestamp.
- Prevent tall legends from crowding out the graph.
- Sort/order legends so critical series stand out quickly.
- Verify tooltip data links work for Viewers.

### 6.5. No Data, Null, and Zero

These states are distinct:
- **Zero:** measured data exists and actually equals `0`.
- **Null / missing:** no sample recorded at that timestamp.
- **No data:** query returned zero series/rows.
- **Query error:** data source/query failed.
- **Permission denied:** user lacks access to read data.

Never map all null/no data values to `0` if doing so misleads on-call into reading "no traffic" as "zero traffic". Configure Connect null values and No value options to match metric semantics. On event-based metrics, gaps may indicate zero events rather than healthy status.

### 6.6. Table and Logs Readability

- Show only columns serving the question.
- Sort appropriately by timestamp, severity, or latency.
- Keep key fields visible (time, service, level, message, trace ID).
- Pin identifying columns on wide tables where helpful.
- Use pagination/row limits rather than dumping thousands of rows into one panel.
- Truncate long stack traces while preserving a path to full detail.
- Display timestamps and timezones explicitly.
- Verify Viewer sorting/filtering works cleanly.
- Confirm trace ID links open matching traces.

### 6.7. Accessibility and Legibility

- Never use color as the sole signal.
- Keep fonts/legends legible at standard viewports.
- Write clear titles and descriptions free of unexplained internal jargon.
- Avoid nearly indistinguishable colors for critical states.
- Check keyboard navigation/controls per visualization/plugin capabilities.
- Avoid distracting animations or overly rapid refreshes.
- Test narrow screens, browser zoom, and real themes.

## 7. Integrated Test Scenarios and Expected Results

A test case verifies more than whether a panel renders. Specify **identity, action, context, expected data, expected permissions, performance, and readability**.

### 7.1. Comprehensive Test Matrix

| ID | Persona | Task | Condition | Expected Result |
|---|---|---|---|---|
| INT-01 | On-call Viewer | Open dashboard via folder | View granted | Sees folder and dashboard |
| INT-02 | On-call Viewer | Open direct URL | View on folder/dashboard | Opens exact dashboard |
| INT-03 | Unauthorized Viewer | Open production URL | No folder permission | Explicitly denied |
| INT-04 | On-call Viewer | Edit/save dashboard | View only | Cannot save changes |
| INT-05 | Service Editor | Edit Checkout dashboard | Edit on Checkout folder | Edits within scope cleanly |
| INT-06 | Service Editor | Edit another team's dashboard | No Edit | Denied |
| INT-07 | On-call Viewer | Query Prometheus | Datasource query allowed | Returns matching service/environment |
| INT-08 | On-call Viewer | Open sensitive logs | Lacks data source/backend access | Cannot read restricted data |
| INT-09 | On-call Viewer | Click dashboard link | Link passes variables/time | Target receives exact context |
| INT-10 | On-call Viewer | Click data link on series | Field has service/region | Drills down to right service/region |
| INT-11 | On-call Viewer | Click trace ID | Trace exists and authorized | Opens exact trace |
| INT-12 | On-call Viewer | Multi-select services | Two services | Metrics/logs filter to those two services |
| INT-13 | On-call Viewer | Open 24h dashboard | Wide range | Critical panels stay within target |
| INT-14 | On-call Viewer | Open on laptop | Narrower viewport than desktop | Key content remains unclipped |
| INT-15 | On-call Viewer | Read error panel | Thresholds/units/legend present | Value and status clearly legible |
| INT-16 | On-call Viewer | View No data | Valid query returns empty | Never shown as healthy/zero |
| INT-17 | Multiple Viewers | Open concurrently | Concurrency test | Query load and latency stay within limits |
| INT-18 | Platform Admin | Audit permissions | Provisioned folder/dashboard | Live permissions match desired state |
| INT-19 | On-call Viewer | Reopen incident URL | Absolute `from`/`to` | Reproduces exact same window |
| INT-20 | Auditor | View dashboard | Read-only | Reads cleanly without editing |

### 7.2. Deep Permission Matrix

| Test | Folder | Dashboard | Datasource | Expected |
|---|---|---|---|---|
| P-01 | View | Inherit View | Query allowed | Sees panels with data |
| P-02 | View | Inherit View | Query denied | Dashboard opens, queries explicitly blocked |
| P-03 | None | Direct URL | Query allowed | Blocked from dashboard without resource access |
| P-04 | Edit | Inherit Edit | Query allowed | Editor edits and queries cleanly |
| P-05 | Parent folder Edit | Child inherits | Query allowed | Permissions inherit accurately |
| P-06 | Parent folder View | Child inherits View | Query allowed | Child does not escalate to Edit |
| P-07 | Viewer basic role | Dashboard View | Restricted datasource (if edition supports) | Blocked from restricted source |
| P-08 | Different org | URL from other org | Datasource in current org | Cross-org access denied per policy |

Note: adapt this matrix to your Grafana edition and data source authentication model. Where granular data source permission controls exist only in specific editions, record **NOT APPLICABLE** rather than faking unsupported behavior.

### 7.3. Link Matrix

| Link ID | From | To | Context Preserved | Negative Test |
|---|---|---|---|---|
| L-01 | Checkout Dashboard | Service detail | environment, service, time range | Target missing variable |
| L-02 | 5xx Panel | Logs dashboard | service, region, from/to | Viewer lacks Loki permission |
| L-03 | Log row `trace_id` | Tempo trace | trace ID, time context | Trace expired past retention |
| L-04 | Metric series | Prometheus Explore | datasource/query/time | Datasource UID nonexistent |
| L-05 | Table service cell | Service detail | raw service value | Display label differs from raw value |
| L-06 | Multi-value selector | Target dashboard | repeated `var-service` | Target accepts single value only |
| L-07 | Incident annotation | Incident dashboard | absolute time | Relative range drifts |
| L-08 | External runbook | Wiki/ticket | approved service and incident ID | Unallowlisted URL |

### 7.4. Performance and Readability Matrix

| Test ID | Condition | Measurement | Readability Check |
|---|---|---|---|
| PERF-01 | Last 15m, 1 service | Query/render | Overview easy to scan |
| PERF-02 | Last 24h, 1 service | Query/response | Resolution sufficient for trends |
| PERF-03 | Last 7d, All services | Query/series/payload | Series count remains controlled |
| PERF-04 | 4 repeated panels | Load/render | Titles distinguish panels clearly |
| PERF-05 | 12 repeated panels | Load/render/scroll | Dashboard remains usable |
| PERF-06 | 5 concurrent viewers | Query rate/p95 | Load stays within limits |
| READ-01 | Dark theme | Contrast/legends | Status never relies solely on color |
| READ-02 | Laptop viewport | Panel/table fit | Key content unclipped |
| READ-03 | No data/zero/null | Panel state | Viewers interpret accurately |
| READ-04 | Long service names | Titles/legends | Services stay distinguishable |

### 7.5. Recording PASS / FAIL

- **PASS:** actual result matches expected result with evidence.
- **FAIL:** actual result is wrong or violates permission/performance/readability criteria.
- **BLOCKED:** missing permissions, data source, test accounts, or fixtures to run.
- **NOT TESTED:** not executed yet; never assume PASS.
- **NOT APPLICABLE:** feature absent in your recorded edition/configuration.

Never use "works on my account" as evidence for Viewer tests or tenant isolation.

## 8. Case Study: Checkout 5xx Incident

### 8.1. Scenario

At 10:15, alerts fire for rising 5xx errors in Checkout production. On-call opens the dashboard, sees elevated error ratio and high p95 latency, and needs to pivot from metrics to logs and traces to isolate root cause.

Simulated fixture:
- `environment=production`
- `region=ap-southeast-1`
- `service=checkout-api`
- Time range 10:00–10:30 UTC
- Error ratio 7%, SLO threshold 1%.
- p95 latency 2.4 s, SLO target 0.5 s.
- Logs show `ERROR: payment provider timeout`.
- Sample trace shows `checkout-api` with a failing span calling payment provider.

Figures are for lab use only, not universal operational thresholds.

### 8.2. Checking Permissions Before Investigating

1. On-call Viewer opens the Checkout folder.
2. Dashboard opens cleanly.
3. Metrics panels return data.
4. Logs link opens the Loki dashboard, yet queries fail with 403 because Viewer lacks permission on sensitive logs data source/tenant.
5. On-call does not try alternate URLs to bypass access; documents the exact permission boundary.
6. Platform Admin audits folder View permissions and data source/backend policies.
7. If the org wants On-call Viewers to read a filtered log subset, platform grants appropriate permissions or provides an approved data source/tenant view.
8. Retest as Viewer.

**Expected outcome:** dashboard permissions and data source permissions are verified independently; access denials show clearly rather than masquerading as No data.

### 8.3. Checking Links and Context

1. Click data link from service series to Logs dashboard.
2. Confirm `service`, `environment`, `region`, `from`, and `to`.
3. Confirm Logs dashboard binds the right Loki data source/tenant.
4. Click `trace_id` from a log row.
5. Confirm Tempo opens the exact trace within matching time context.
6. Copy the URL and reopen it in a new tab as Viewer.
7. Confirm the URL contains zero tokens/PII.

**Expected outcome:** on-call never has to reselect service/time range and never lands in staging or an unrelated trace.

### 8.4. Checking Performance

Measure:
- Critical dashboard panels load time.
- Prometheus query duration.
- Loki query duration/row count.
- Tempo trace lookup time.
- Network response sizes.
- Browser rendering when the logs table displays many rows.

If Logs panels pull thousands of rows, tighten time range/selectors/row limits and push heavy inspection to drill-down. If repeated panels spawn excessive queries, keep overview aggregated and repeat only across selected services.

### 8.5. Checking Readability

On-call must clearly see:
- Error ratio 7% and 1% threshold.
- p95 2.4 s and seconds unit.
- Service/environment/region in titles or visible context.
- `ERROR` logs distinct from No data.
- Clear trace link labels.
- Incident timestamps/timezone.
- Numeric values and status text—not solely red coloring.

### 8.6. Case Study Conclusion

The dashboard passes when On-call Viewer opens the right resource, queries only authorized data, drills into logs/traces preserving context, gets responses within agreed targets, and interprets 5xx/latency/No data accurately. If any layer fails, assign an owner and run a targeted regression test before release.

## 9. Integrated Practice Workflow

Overall testing flow:

```mermaid
flowchart TD
    A[Select persona and tenant] --> B{Can view dashboard?}
    B -->|No| C[Record properly scoped denial]
    B -->|Yes| D[Read dashboard and pick variables]
    D --> E[Measure queries, network, and browser]
    E --> F[Check units, thresholds, and No data]
    F --> G[Follow dashboard/data links]
    G --> H{Datasource and target authorized?}
    H -->|No| I[Check RBAC and backend policy]
    H -->|Yes| J[Correlate logs and traces]
    I --> K[Regression and release decision]
    J --> K
    C --> K
```

### Step 1 — Prepare Environment

- Sandbox/staging Grafana with version/edition recorded.
- Test Checkout folder and dashboard.
- Prometheus data source; Loki/Tempo if available.
- Test Viewer, Editor, and Admin accounts.
- Target drill-down dashboards and sample data links.
- Fixture dataset with known values/expected results.
- Recorded browser and viewport used for measurements.

Never alter permissions or refresh intervals on live production dashboards handling active incidents.

### Step 2 — Configure Permissions

1. Create/verify the Checkout folder.
2. Grant View to On-call Viewer.
3. Grant Edit to Service Editor in that folder.
4. Grant Admin only to Platform Admin.
5. Verify inheritance/subfolders.
6. Verify data source access per edition/backend policy.
7. Execute P-01 through P-08 using exact identities.
8. Save permission and query evidence.

### Step 3 — Configure Links

1. Create dashboard link to Service detail.
2. Enable include current time range and variables as needed.
3. Create data link from metric series to Logs.
4. Create trace link from log trace ID to Tempo.
5. Verify variable names/field values.
6. Test single/multi-value and absolute time ranges.
7. Open links as Viewer.
8. Execute L-01 through L-08.

### Step 4 — Establish Performance Baseline

1. Record dashboard UID/version, time range, and variable values.
2. Measure dashboard with 1 service.
3. Measure with 4 and 12 repeated panels.
4. Open Query Inspector / Panel Inspector.
5. Record query durations, series/rows, and response sizes.
6. Record Network waterfall and browser render metrics.
7. Test refresh intervals and concurrent load in sandbox.
8. Compare against defined lab targets.

### Step 5 — Audit Readability

1. Read panel titles/descriptions like a brand-new Viewer.
2. Verify units and number formatting.
3. Check thresholds against service SLOs.
4. Inspect legends, tooltips, table columns, and sorting.
5. Check zero/null/No data/query error/403 states.
6. Test dark/light themes if used.
7. Test desktop/laptop/narrow viewports and zoom.
8. Execute READ-01 through READ-04.

### Step 6 — Run Incident Scenario

1. Select production Checkout and fixture time range.
2. Confirm 5xx/latency spike.
3. Drill down to logs.
4. Open trace.
5. Record permissions, link context, and timings at every step.
6. Verify users interpret outcomes accurately.
7. Re-run with an unauthorized Viewer to verify negative cases.

### Step 7 — Fix and Regress

Fix only bugs backed by evidence. For each fix:
- Record the bug and root cause.
- Record the updated file/dashboard/panel/permission/link.
- Re-run impacted test cases.
- Re-run adjacent tests susceptible to regressions.
- Compare before/after performance and readability.
- Archive before/after outputs.

### Step 8 — Release Decision

Sign off on handover only when:
- Zero permission leaks exist.
- Links preserve environment/service/time range accurately.
- Critical panels meet agreed performance targets.
- On-call reads units/thresholds/statuses/No data clearly.
- Viewer completes the incident drill-down end-to-end.
- Test evidence is archived and approved by the owner.
- Any untested parts are explicitly marked `BLOCKED` or `NOT TESTED`.

## 10. Symptom-Based Troubleshooting

| Symptom | Possible Cause | Check First |
|---|---|---|
| Viewer gets 403 opening dashboard | Missing org/folder/dashboard permission | Check role, folder inheritance, direct URL |
| Viewer opens dashboard, panels return 403 | Datasource/backend/tenant permission | Check query permissions separately |
| Editor edits dashboards outside scope | Overly broad inheritance or org role | Audit effective permissions |
| As-code folder created yet hidden from team | Missing explicit folder permissions | Inspect actual folder permissions |
| Link opens dashboard reset to default service | Mismatched variable name or link drops variables | Check URL `var-*` and target variable names |
| Link opens wrong time range | Time range omitted or relative range drifted | Check `from`/`to` and timezone |
| Data link missing `service` | Data frame lacks expected field/label | Inspect Data |
| Trace link returns 404/No trace | Wrong trace ID, expired retention, or denied access | Check trace ID, data source, retention |
| Fast dashboard yet on-call misreads | Unclear units/thresholds/No data semantics | Review titles, units, legends, null/zero |
| Cluttered same-color series/legend | Excess cardinality or poor aliases | Aggregate, cap series, refine legends |
| Logs table overly long | Broad query pulling huge stack traces | Narrow time range, filter, paginate/limit |
| Dashboard crawls at 12 services | Repeated panels/queries multiply | Trim repeats, aggregate overview, drill down |
| Fast queries yet browser lags | Large payloads/transforms/rendering | Check Network and Performance profile |
| Refresh wipes open tooltips | Overly aggressive live refresh | Widen interval or disable live refresh |
| 24h range much slower than 15m | Series/points/range scaled up | Tune Min interval, Max data points, aggregation |
| No data renders as zero | Wrong Null/No value option semantics | Check raw response and panel options |
| Viewer lacks dashboard link target | Target dashboard lacks View permission | Test target URL under exact Viewer identity |
| Link works for Editor, fails for Viewer | Target/data source permission gap | Re-run exact test as Viewer |
| Crisp on desktop, broken on laptop | Wide fixed panels/long labels/tables | Test target viewports and layout |
| Inconsistent SLO thresholds | Copied dashboard or outdated policy | Verify SLO contract with owner |
| Only one data source fails | Plugin/config/tenant/query issue | Query that source in Explore and inspect request |

### 10.1. Separating Four Failure Classes

- **Authorization:** user lacks permission; fix policy or confirm denial is intended.
- **Query / data:** permissions exist, yet queries/labels/ranges miss expected data.
- **Performance:** queries/payloads/renders exceed targets while returning valid data.
- **Readability:** data is present and right, yet users misinterpret it.

One test case can trigger multiple classes simultaneously. Record each class separately so you fix the right layer.

## 11. Evidence Archive and Handover

For every test run, record:
- Dashboard UID, version/revision, and Grafana edition/version.
- Test ID, persona, role, organization/tenant.
- Relevant folder/dashboard/data source permissions.
- Variable values, time range, URLs, and targets.
- Query Inspector / Panel Inspector evidence.
- Network request timings / response sizes.
- Browser / viewport / theme.
- Panel/legend/table screenshots where readability fails.
- Expected result, actual result, and PASS/FAIL/BLOCKED/NOT TESTED.
- Issue owner, remediation, and regression outcome.

Never store tokens, session cookies, credentials, or PII in evidence. Redact sensitive trace/log payloads before attaching to tickets or docs.

### 11.1. Sample Test Record

| Field | Value |
|---|---|
| Test ID | INT-10 |
| Dashboard | Checkout Overview / recorded UID |
| Persona | On-call Viewer |
| Role | Viewer |
| Folder | Production/Checkout |
| Datasource | Production Prometheus |
| Variables | `environment=production`, `service=checkout-api` |
| Time range | Absolute UTC interval |
| Action | Click data link on 5xx series |
| Expected | Logs dashboard opens with matching service/time range |
| Actual | Record observed outcome |
| Evidence | Redacted URL + Query Inspector + screenshot |
| Status | PASS/FAIL/BLOCKED/NOT TESTED |
| Owner | Team responsible for fix |

## 12. Acceptance Criteria

| Code | Passing Requirement |
|---|---|
| **AC-01** | Covers Viewer, Editor, Admin, and negative-test personas |
| **AC-02** | Distinguishes organization, folder, dashboard, and data source permissions |
| **AC-03** | Folder permissions and inheritance verified |
| **AC-04** | Provisioned/as-code folders carry explicit permissions |
| **AC-05** | Edition/version caveats for RBAC/data source permissions noted |
| **AC-06** | Viewer opens dashboards cleanly within scope |
| **AC-07** | Viewer cannot edit dashboards when granted View only |
| **AC-08** | Editor edits strictly within granted scope |
| **AC-09** | Datasource/backend/tenant access tested independently |
| **AC-10** | Dashboard links preserve variables and time range |
| **AC-11** | Panel/data/Explore links tested independently |
| **AC-12** | Multi-value links forward all values cleanly |
| **AC-13** | Target dashboard variable names mapped accurately |
| **AC-14** | Trace/log links open authorized data or deny clearly |
| **AC-15** | URLs contain zero unapproved secrets/PII |
| **AC-16** | Performance baselines captured under reproducible conditions |
| **AC-17** | Query duration, response size, and browser render measured separately |
| **AC-18** | Panel count, refresh, time range, and concurrent viewers tested |
| **AC-19** | Critical panels meet lab/owner-agreed targets |
| **AC-20** | Clear units, thresholds, titles, and descriptions |
| **AC-21** | Legends, tooltips, colors, and status text support interpretation |
| **AC-22** | Zero/null/No data/query error/403 clearly distinguished |
| **AC-23** | Tables/logs show needed fields, limits, and timestamps |
| **AC-24** | Dashboard legible on target viewports and themes |
| **AC-25** | Users complete incident drill-down end-to-end per scenario |
| **AC-26** | Test matrix, expected/actual results, and evidence archived |
| **AC-27** | Regression tests re-executed after fixes |
| **AC-28** | Unexecuted steps marked BLOCKED/NOT TESTED |
| **AC-29** | Owner approves release decision |

## 13. Pre-Handover Dashboard Checklist

### Access Permissions
- [ ] Viewer/Editor/Admin tested with exact identities.
- [ ] Folder and dashboard permissions verified.
- [ ] Inheritance/subfolders verified.
- [ ] Datasource/backend/tenant permissions tested separately.
- [ ] Negative-test user denied cleanly where restricted.
- [ ] As-code/provisioning permissions verified.

### Links
- [ ] Dashboard/panel/data/Explore/trace links tested separately.
- [ ] Service/environment/region and time range preserved.
- [ ] Multi-value query parameters verified.
- [ ] Target dashboard variable mappings verified.
- [ ] Links tested under Viewer identity.
- [ ] URLs/evidence leak zero secrets/PII.

### Performance
- [ ] Baseline captured with fixed time range and variables.
- [ ] Query durations/series/rows inspected.
- [ ] Network payloads and browser rendering measured.
- [ ] Refresh interval fits operational need.
- [ ] Concurrent viewers evaluated.
- [ ] Wide ranges and repeated panels do not overload dashboard.
- [ ] Targets agreed with service owner.

### Readability
- [ ] Meaningful panel titles and descriptions.
- [ ] Accurate units and decimal precision.
- [ ] Thresholds aligned to SLO/metric contract.
- [ ] Colors paired with labels/status text.
- [ ] Legends/tooltips legible.
- [ ] Zero/null/No data/errors distinguished.
- [ ] Logs table includes needed columns and timestamps.
- [ ] Dashboard verified on target viewports and themes.

### Handover
- [ ] Incident drill-down completed as Viewer.
- [ ] Test records and evidence stored securely.
- [ ] FAIL items assigned owners and remediation plans.
- [ ] BLOCKED/NOT TESTED items documented explicitly.
- [ ] Release owner reviewed sign-off.

## 14. Self-Check Questions

1. Why doesn't dashboard View permission prove data source query access is right?
2. Which resources can folder permissions inherit down to?
3. Why must as-code folders have their permissions checked separately?
4. How do Grafana OSS and Enterprise/Cloud differ regarding granular RBAC and data source controls?
5. How do you verify a Viewer truly cannot modify a dashboard?
6. Why test direct URLs alongside UI folder navigation?
7. How do dashboard links, panel links, and data links differ?
8. When should links include the current time range?
9. Why is an absolute time range helpful when sharing historical incidents?
10. How do you pass a multi-value variable in a URL?
11. Why does the target dashboard need matching variable names?
12. Which fields/data frames do data links depend on?
13. How can a link open the right path yet show the wrong service?
14. Which details must never appear in URLs?
15. How does query duration differ from dashboard time-to-usable?
16. What do network waterfalls and browser Performance profiles help distinguish?
17. How do panel count and refresh interval impact backends?
18. Why include concurrent viewers in performance testing?
19. When should you use recording rules or backend aggregation?
20. Why must Max data points / Min interval fit the operational question?
21. Why can fast backend queries still leave the browser lagging?
22. What should a well-written panel title convey?
23. Why do units and decimal precision matter?
24. Why never use color as the sole status signal?
25. How do zero, null, No data, and query error differ?
26. Which columns should a logs table display during incidents?
27. How do you test dashboards on laptops / narrow viewports?
28. Why must Viewer be the primary persona for readability testing?
29. When is a dashboard ready for release sign-off?
30. What minimum evidence supports a PASS test record?

## 15. Key Takeaways

**Permissions must be tested layer by layer.** Folder/dashboard View governs dashboard resources; data sources, tenants, and backend authorization decide which data users actually read. Edition/version dictates available granular RBAC controls. Test using exact Viewer/Editor roles plus a negative-test user—never substitute Admin for end users.

**Links must preserve context and identity.** Dashboard links, panel links, data links, and Explore/trace links serve distinct triggers. Verify variable names, multi-values, time ranges, organizations, data sources, and target permissions. A syntactically valid URL does not guarantee accurate destination data or permissions.

**Performance must be measured from query through browser render.** Record query durations, response sizes, network waterfalls, browser rendering, panel counts, refresh rates, and concurrent viewers. Optimize queries, series, and payloads before scaling infrastructure, using targets grounded in on-call needs.

**Readability is an operational requirement.** Units, thresholds, legends, titles, No data/null/zero states, and logs tables must let on-call interpret state without guesswork. Never rely on color alone, and test on real viewports and themes.

A dashboard is ready for handover when authorized users can open it, drill down keeping context, get responsive feedback, and interpret data accurately. Any unexecuted tests must be noted explicitly—never marked PASS.

## 16. References

1. [Grafana Docs — Folder access control](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/folder-access-control/): Folder permissions, inheritance, role levels, and as-code defaults.
2. [Grafana Docs — Manage dashboard permissions](https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/): Folder/dashboard permissions and effective access.
3. [Grafana Docs — RBAC overview](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/access-control/): Basic roles, custom roles, and Enterprise/Cloud availability.
4. [Grafana Docs — Data source management](https://grafana.com/docs/grafana/latest/administration/data-source-management/): Datasource permissions, access, and edition caveats.
5. [Grafana Docs — Manage dashboard links](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-dashboard-links/): Dashboard/panel links and current time range/template variables.
6. [Grafana Docs — Configure data links and actions](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/): Data link variables, `queryparam`, and multi-value context.
7. [Grafana Docs — Dashboard URL variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard-url-variables/): URL variable names and multi-value parameters.
8. [Grafana Docs — Troubleshoot dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/troubleshoot-dashboards/): Dashboard performance, refresh, and null-data display.
9. [Grafana Docs — Troubleshoot queries](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/troubleshoot-queries/): Query inspector, responses, and query options.
10. [Grafana Docs — Panel inspector](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): Query/data inspection and stats.
11. [Grafana Docs — Create dashboards and layouts](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/): Auto grid, Custom layout, and repeat options.
12. [Grafana Docs — Dashboard groupings](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/dashboard-groupings/): Rows/Tabs and dashboard organization.
13. [Grafana Docs — Configure panel options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-panel-options/): Titles, descriptions, panel links, and options.
14. [Grafana Docs — Configure a legend](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-legend/): Legend visibility, mode, placement, and series isolation.
15. [Grafana Docs — Table visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/table/): Table headers, frozen columns, row height, and pagination.
