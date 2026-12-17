# Identifying Edition-Dependent Query Saving and Query Recording Features

An engineer writes a PromQL query to calculate the HTTP 5xx rate of the `checkout` service. It runs properly in **Grafana Explore**, so the engineer wants to save it for next week. Another team wants to **reuse the same expression** across multiple dashboards. Meanwhile, the operations team wants to pre-run an expensive query on a schedule and read precomputed results so dashboards load faster.

All three goals are often loosely called "saving a query", yet their mechanisms **differ in storage location, governance, shareability, and execution timing**. In particular, UI features or terms such as *Query library*, *saved queries*, *recorded queries*, or *recording rules* depend on **edition, version, deployment model, data source, user permissions, and feature enablement state**. Never assume a menu visible in one Grafana instance exists in another.

This lesson belongs to the **Panel Queries** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. Learners design dashboards and use Explore, panels, variables, transformations, and links across metrics–logs–traces from Prometheus, Loki, Tempo, or compatible sources; they also need to understand permissions and provisioning when moving configurations into operations.

Objectives after this lesson:

1. Distinguish **saving a query in a dashboard**, **Explore query history**, **shared query libraries**, and **scheduled query recording/precomputation**.
2. Recognize how features vary across **Grafana OSS, Grafana Enterprise, Grafana Cloud**, versions, configurations, and permissions.
3. Verify your actual running environment rather than inferring features from screenshots or tutorial videos.
4. Save and verify queries via workflows **available in virtually all dashboard setups**, while knowing alternatives when query library or recording features are absent.
5. Choose the right place to manage queries: panel, library, provisioning, or **backend recording rule**; avoid confusing these with caching or alert rules.

## 1. First, what does "saving a query" actually aim to store?

A query involves at least four related yet non-interchangeable artifacts:

- **Query text/expression:** e.g., PromQL `sum(rate(http_server_requests_total[5m]))`.
- **Execution context:** data source UID, time range, dashboard variables, interval, Instant/Range mode, and permissions.
- **Display configuration:** query ref ID, panel type, transformations, units, thresholds, and links.
- **Execution results:** metric points, log lines, or traces returned at a moment in time.

You can save **configuration and expression** without saving **results**. Conversely, a recording rule emits metric series computed periodically at the backend; that creates new data with its own lifecycle and is not equivalent to saving a PromQL snippet.

Example panel query:

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production"
    }[$__rate_interval]
  )
)
```

If a dashboard defines `$service`, another panel can reference it. Yet pasting that query into a new dashboard **lacking that variable** causes the `$service` query to behave unexpectedly. Saving query text does not carry along surrounding variables, data source bindings, or permissions automatically.

### 1.1. Comparison table of mechanisms

| Mechanism | What gets saved? | When does it run? | Key caveats |
|---|---|---|---|
| **Panel query + Save dashboard** | Query, referenced data source, and panel settings inside the dashboard | Whenever the panel renders or refreshes | Does not make the query a shared object across dashboards |
| **Explore query history** | Log of previously executed queries per version capabilities/settings | Query already ran in Explore; history does not generate new results | Retention, sharing scope, and availability vary |
| **Query library / shared saved query** | Named query definition with metadata for search/reuse if supported | When invoked to query, per feature design | Sharing, editing, panel syncing, and permissions depend on deployment |
| **Recording rule in Prometheus/Mimir/compatible backend** | Expression and evaluation schedule; output written as new metric series | On the rule engine's evaluation interval | Generates physical/logical series, consumes resources, backend-dependent |
| **Recorded query in a specific product/feature** | Feature-defined scheduled capture of query outputs | Per that feature's schedule/engine | Must not be conflated with Prometheus recording rules; verify version docs |
| **Query/result cache** | Temporary cached response under cache rules | Served on cache hit; re-queried on miss | No long-term persistence and creates no named metric |
| **Alert rule** | Evaluation expression and alerting condition | On the alert evaluator schedule | Detects conditions and fires notifications; not a query-reuse store |

A word like **"record"** could refer to a *recording rule*, a product-specific *recorded query* feature, or simply logging history. Always ask "where is output written and who runs it periodically?" before selecting a mechanism.

## 2. Why check Grafana edition and version?

The name **Grafana** spans multiple deployment models:

| Deployment model | Characteristics affecting query features |
|---|---|
| **Grafana OSS** | Includes standard dashboard and data source workflows; extra capabilities depend on release and config |
| **Grafana Enterprise** | Adds licensed features depending on edition and configuration; not every Enterprise feature is enabled everywhere |
| **Grafana Cloud** | Managed service whose capabilities and limits vary by plan, region/rollout, account policy, and organization |
| **Grafana inside third-party managed platforms** | May add or restrict menus, plugins, APIs, and permissions compared to standard installs |

Beyond edition, check **version**, feature toggles, plugin versions, data source types, org/object permissions, and provisioning workflows. Docs from a newer release may display menu names or controls absent in your running environment.

Never assume:

- "I have Grafana Enterprise, so every kind of *query library* or *recorded query* must be available."
- "I see a Save button in Explore, so the query is shared with everyone."
- "No Recording rules menu in Grafana means Prometheus does not support recording rules."
- "Because an admin can use a feature, viewers share the same permissions."

**Feature existence, feature enablement, and user permission** are three separate checks.

### 2.1. Procedure to verify a feature in a live environment

1. **Document environment:** Grafana OSS/Enterprise/Cloud/managed; running version; target organization and instance.
2. **State the actual need:** reopen later, share within a team, manage as code, or precompute results.
3. **Inspect UI in context:** Explore, panel query editor, connections catalog, or admin/alerting menus per version. Do not assume menus exist from another version's guide.
4. **Cross-check docs for exact version and edition**, including license/plan requirements, feature flags, RBAC permissions, and data source support. Confirm with admins in centrally managed environments.
5. **Test with the actual target account**: can it view, create, edit, share, delete, or export objects?
6. **Test readback:** save the query, reload the page, open as the target user, and check actual results. For scheduled recording, check generated series/results in the backend too.

When building a compatibility log, record:

| Check field | Sample entry |
|---|---|
| Instance | Internal URL or instance name |
| Edition / version | From About page or admin confirmation |
| Plan/license/feature flag | Only verified details; never guess |
| User role | Viewer, Editor, Admin, or specific RBAC scope |
| Data source and UID | Prometheus/Loki/Tempo and exact UID |
| Feature name | Exact name in UI or matching version docs |
| Status | **Available / Unavailable / Unverified** |
| Evidence | UI steps, Save/readback output, permission check |
| Fallback option | Dashboard panel, config-as-code, backend rule |

Without direct evidence, mark **Unverified** rather than writing "Yes" or "No" across all editions.

## 3. Saving queries inside panels: the core baseline

This is the universal workflow: a query lives inside a **panel** configuration within a **dashboard**. The author chooses a data source, writes the query, selects a visualization, and **saves the dashboard**.

### 3.1. Example: saving PromQL into a Time series panel

Suppose Prometheus exposes `http_server_requests_total` with label `service`. To track requests/second for the chosen service:

```promql
sum(
  rate(
    http_server_requests_total{
      service=~"$service"
    }[$__rate_interval]
  )
)
```

Here:

- `$service` is a dashboard variable **that must exist beforehand**; regex matcher `=~` fits multi-select or properly configured *All* modes.
- `$__rate_interval` is a Grafana macro in Prometheus context, not raw PromQL you can paste verbatim into Prometheus's standalone UI.
- Metric and label names are illustrative; substitute verified names from your environment.
- The query returns requests/second **assuming the metric is a valid counter**. Match the panel unit accordingly.

Workflow:

1. Open a dashboard with edit rights, add a panel, and select the Prometheus data source.
2. Enter PromQL in the query editor; pick **Range** for trends over time.
3. Verify in **Query inspector/Explore** that numeric series match expected time range and variables.
4. Pick **Time series**, set unit and a clear panel title.
5. Apply panel edits if the UI provides an **Apply** step.
6. **Save dashboard**; assign title, UID, and folder per team conventions.
7. Reload the dashboard and confirm the query persists and target viewers can see it.

**Clicking Apply in the panel editor does not necessarily save the dashboard permanently.** Always run dashboard-level Save in your version.

### 3.2. What does panel configuration normally store?

In dashboard JSON, query targets commonly hold `refId`, data source reference, expression, and query options. **Conceptual snippet** (not a complete importable dashboard JSON):

```json
{
  "title": "Checkout requests per second",
  "type": "timeseries",
  "datasource": {
    "type": "prometheus",
    "uid": "prometheus-production"
  },
  "targets": [
    {
      "refId": "A",
      "expr": "sum(rate(http_server_requests_total{service=\"checkout\"}[5m]))"
    }
  ]
}
```

Key takeaways:

- **`refId`** distinguishes queries `A`, `B` inside a panel; it is not a global query identifier.
- **Data source UID** must exist or map cleanly when moving across environments.
- Dashboard JSON stores query **definitions**, not frozen metric series captured at save time.
- Copying a panel to two dashboards and editing one **must not be assumed** to update the copy. Shared synchronization exists only when explicitly supported and configured.

### 3.3. Is saving in a panel enough for every scenario?

It works well when a team reopens dashboards and queries serve specific panels. It falls short when teams need:

- Searching named queries in a central catalog independent of dashboards.
- Versioning one canonical query referenced across many places.
- Pre-running expensive queries on a schedule and storing results.
- Guaranteeing synchronized query updates across dozens of panels with code review.

Those needs call for query libraries, configuration-as-code, or recording rules **where supported by your environment**.

## 4. Explore query history is not a shared library

**Explore** lets you test PromQL, LogQL, and TraceQL before adding queries to dashboards. Some releases include query history or save actions, yet **names, storage, sharing scope, and persistence** differ widely.

Distinguish three actions:

| Action | Intended outcome | What you must verify yourself |
|---|---|---|
| **Run query in Explore** | Inspect live results for triage | Data presence, backend permissions, time range |
| **Open query history** | Recall previously executed commands (if present) | Whether history is per-user/session/org, retention, and shareability |
| **Save named query to library** | Query searchable and reusable by authorized users | Where stored, who can view/edit, how inserted into panels |

Do not treat **History** as a long-term canonical query store without confirming storage scope and retention. History helps recall ad-hoc triage commands; important operational queries belong in saved dashboard panels or team-agreed versioned repositories.

### 4.1. When Explore shows a Save button with unexpected behavior

Verify **which object** Save creates:

- A query history entry?
- A query library item?
- A snapshot/link back to Explore with query and time range?
- A new panel/dashboard generated from Explore?

Reopen the saved item, test across page reloads, and test with another user account per RBAC policies. Never assume four distinct actions behave identically simply because UI buttons share the word "Save".

## 5. Query library: finding and reusing queries

A **Query library** or equivalent feature organizes reusable, searchable query definitions within product-supported bounds. However, **availability, permissions, how queries sync into panels, and supported data sources depend on edition/version/plan**.

If your environment provides a query library, follow this learning workflow:

1. Write and run the query in Explore or a panel editor to confirm real data.
2. Locate the create/save-to-library action in your exact UI version.
3. Give it a descriptive name, e.g., `checkout / http-5xx-rate / production`; add description, unit, data source, labels, and variable notes where supported.
4. Save the query; reopen it from the library and check data source, expression, variables, time range, and permissions.
5. Insert/reuse it in another panel; edit the library query and **test whether or not changes sync**. Rely solely on observed behavior or version-matched docs.
6. Verify shared team access plus export/backup/migration paths for library entries.

### 5.1. Warning about "reuse" vs. "sync"

**Reuse** may mean only *copying query text from the library into a panel*. **Sync** means editing the library definition propagates to consumers via a defined mechanism. Not every library guarantees automatic syncing.

Before adopting a library, answer:

- Does the panel store a **live reference** to the library item or a **detached copy**?
- Does editing the library entry immediately update existing panels?
- Is there authorship/change history or rollback?
- If the query uses `$service`, how must receiving dashboards define that variable?
- Does the library support Prometheus, Loki, Tempo, and all needed query modes?
- Is there an API/export/provisioning workflow to promote library items across environments?

If any answer is unverified, mark it **feature-dependent**. Keep saved dashboard panels or versioned source control as known reliable alternatives.

### 5.2. Example: saving a Loki query

Suppose you want to reuse a checkout error log search:

```logql
{service_name="checkout"} |= "timeout"
```

A query library (if available and Loki-compatible) stores the **expression and metadata**. It **does not store log lines** you viewed, extend Loki retention, or make uningested logs appear.

To parameterize `service`, use supported variables/parameters and verify real log labels. Prometheus's `service` label does not automatically translate to Loki's `service_name`.

### 5.3. Example with Tempo

In Tempo Explore, you look up traces by ID or TraceQL, e.g.:

```traceql
{ resource.service.name = "checkout" }
```

Saving a search definition **differs** from saving discovered traces. Traces remain governed by Tempo retention, sampling, and access controls. If your version's query library does not support Tempo or that query mode, manage links, dashboards, and query docs under team conventions rather than assuming universal plugin support.

## 6. Recording rules: scheduled "query recording" is a different mechanism

A **recording rule** in Prometheus or compatible metrics backends evaluates an expression periodically and **writes results as a new metric/series**. Dashboards read that precomputed series instead of re-running heavy expressions on every refresh.

For example, many dashboards need request rate by `service` and `environment`. Instead of aggregating thousands of raw counter series per dashboard open, teams pre-aggregate via recording rules.

```mermaid
flowchart LR
    M["Raw metrics in backend"] --> E["Rule evaluator<br/>runs on interval"]
    R["Recording rule<br/>PromQL + new metric name"] --> E
    E --> W["Pre-aggregated series written"]
    W --> Q["Grafana panel query"]
    Q --> V["Time series / Stat"]
```

### 6.1. Example Prometheus recording rules

Example YAML for a **Prometheus rule file**, not a Grafana panel or data source config:

```yaml
groups:
  - name: checkout-dashboard
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_server_requests_total[5m])
          )
      - record: service:http_5xx_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_server_requests_total{status=~"5.."}[5m])
          )
```

Feasibility depends on actual metric names, labels, scrape intervals, and rule deployment processes. Rules must be **loaded into the right rule evaluator/backend**; pasting this YAML into dashboard JSON will never execute it.

Once both recording rules run and emit series, panels can query:

```promql
service:http_requests:rate5m{
  service="checkout",
  environment="production"
}
```

To compute the HTTP 5xx error ratio:

```promql
100 *
service:http_5xx_requests:rate5m{
  service="checkout",
  environment="production"
}
/
service:http_requests:rate5m{
  service="checkout",
  environment="production"
}
```

This yields percentages when metrics and labels align properly. **Caution:** the 5xx series may be absent when errors are zero, and the denominator may be absent or zero during zero traffic. Define explicit rules for `0` vs. *No data*; never blindly assert every edge case yields 0%.

### 6.2. Why rules cannot use Grafana macros

In panels you see `$__rate_interval`, `$service`, and `$__interval`. Those are Grafana variables/macros expanded per dashboard or viewer context.

Recording rules execute **independently of anyone viewing a dashboard**. The rule engine knows nothing about a user's `$service` dropdown or panel pixel width, so rules require valid PromQL with fixed windows such as `[5m]`. Rules can preserve `service` labels for **downstream panel filtering**, yet never contain dashboard template variables verbatim.

### 6.3. Trade-offs of recording rules

| Benefit | Cost or limitation |
|---|---|
| Simpler, often faster dashboard queries | Rule evaluator must execute on schedule and store new series |
| Standardizes formulas across dashboards | Updating rule logic impacts every downstream consumer |
| Cuts complex formula duplication in panels | Introduces evaluation interval and pipeline lag |
| Retains selected aggregation labels | Loses fine-grained dimensions dropped during aggregation |
| Results follow backend storage lifecycle | No automatic backfill of prior history; depends on retention and setup |

Monitor rule evaluation errors, emitted series count, cardinality, evaluation latency, and rule deployment hygiene. A brand-new recording rule typically **has zero historical data prior to activation** unless an explicit backfill process runs.

### 6.4. Recording rule management varies by system

Some organizations manage recording rules **directly in Prometheus**, via Prometheus-compatible/Mimir backends, or via Grafana-managed/ruler integrations where version and data source permit. Menu locations, APIs, permissions, and storage backends **differ across deployments**.

To verify:

1. Identify **where rules evaluate**: Prometheus, another backend, or a Grafana service.
2. Identify **where output metrics land** and which Grafana data source queries them.
3. Check permissions to create/edit rules, reload/deploy pipelines, and rule health status.
4. Query the **new series name** directly in Explore once the rule has evaluated.
5. Document cadence, output labels, retention, and rollback procedures.

If Grafana lacks a recording-rule UI in your setup, that **does not prove the backend lacks recording rules**. Rules may be managed directly in the backend pipeline via authorized workflows.

## 7. Do not conflate "recorded queries", recording rules, caching, and alerting

This area is especially prone to confusion when reading docs or screenshots from different versions.

### 7.1. "Recorded queries" as a product feature name

In certain Grafana editions/features or related products, **recorded queries** may refer to a built-in mechanism that runs queries on a schedule and stores outputs for querying later. Exact names and availability depend on edition/version and service tier.

To evaluate a feature with that name, consult docs for your **exact version, edition, and data source**, then check:

- Is the feature actually supported and enabled on this instance?
- Which query types and backends can it target?
- Where are schedules, storage targets, and retention configured?
- Does it create a new named metric or a different result artifact?
- Who can manage it, and what are its costs, quotas, and limits?

**Never import a "Recorded queries" guide from another version without verifying your instance.** If unavailable or unverified, you can still aggregate via Prometheus/backend rules or store formulas in dashboards.

### 7.2. Caching accelerates repeat queries without acting as a query catalog

Query caching (when enabled and licensed at backend/gateway/Grafana layers) returns valid cached outputs of an earlier query to speed up responses. However:

- Caching does not guarantee long-term persistence.
- Cache misses, TTL expirations, or altered parameters trigger fresh queries.
- Caching does not turn a query into a named metric series.
- Cache keys across time/tenants/labels must be configured and verified carefully.

**Faster panel load times do not prove a recording rule exists**; gains may come from caching, optimized queries, upgraded backends, or coarser step resolution.

### 7.3. Alert rules vs. recording rules

An alert rule evaluates conditions like "5xx rate exceeds 5% for the required pending period" to change alert state and fire notifications. A recording rule precomputes metric series for queries—which alert rules may subsequently consume.

Some platforms manage both rule types under adjacent menus; always inspect **rule type and output**. **Red visual thresholds on a panel** are neither alerts nor recording rules.

## 8. Pitfalls when reusing queries across dashboards

### 8.1. Missing dashboard variables

Query:

```promql
sum by (service) (
  rate(http_server_requests_total{
    service=~"$service",
    environment="$environment"
  }[$__rate_interval])
)
```

When reusing in a new dashboard, confirm `service` and `environment` exist, and check whether defaults and multi-select/*All* modes match expectations. Undefined variables or mismatched formats leave panels blank despite healthy backend data.

### 8.2. Data source UID differs across environments

A query or dashboard saved with UID `prometheus-production` imported into staging using UID `prometheus-staging` fails to resolve the data source or hits the wrong backend. Standardize UIDs/mappings and test provisioning when promoting across environments.

### 8.3. Time range and interval change outputs

A query using `rate(...[$__rate_interval])` responds to Grafana's time range and display resolution. Re-running it in Explore in Instant mode or over another span yields different numbers; never compare figures as if parameters were identical.

Inside a recording rule, fixed `[5m]` windows and fixed evaluation intervals can differ from a panel query using dynamic Grafana macros at another resolution. That **does not automatically make either wrong**, yet requires documenting windows and metric definitions.

### 8.4. Service labels differ across Prometheus, Loki, and Tempo

Prometheus may use `service`, Loki `service_name`, and Tempo `resource.service.name`. Saving a reusable query does not translate labels across data source types. For incident investigation dashboards, verify **data links, derived fields, trace IDs**, and label mappings individually.

### 8.5. Data changes after Save

Saving a query does not freeze outputs. Metrics age out or change, logs expire past retention, and traces get sampled or purged from Tempo. When operations require **preserving incident evidence**, use approved exports/reports/snapshots within retention and access policies—never treat a query library as an archival observability store.

## 9. Security, ownership, and provisioning

Queries themselves can expose internal service names, cluster topologies, labels, or log patterns. Enforce access across layers:

- **Dashboard/panel permissions:** who can view, edit, or export dashboards.
- **Data source permissions:** who can query metrics/logs/traces or edit connections, per RBAC/edition.
- **Query library/recorded query permissions:** if enabled, who creates, reads, shares, and deletes items.
- **Backend/rule evaluator permissions:** which tokens/tenants query data or write recording-rule series.
- **Provisioning/version control permissions:** who modifies dashboard/rule definitions and deploys updates.

Never embed API tokens, passwords, bearer tokens, or sensitive tenant keys inside shared queries, dashboard JSON, or lab docs. Rely on data source configs and your organization's secret management.

### 9.1. Managing queries via version control

When a library feature is absent or fails to fit review workflows, teams can keep **dashboard definitions** and **recording rule definitions** in Git/IaC repositories and deploy via provisioning or supported APIs.

What to manage:

| Artifact | Possible source of truth | Post-deploy verification |
|---|---|---|
| Panel queries | Dashboard JSON/provisioning/IaC | Dashboard loads, queries valid, data source UIDs resolve |
| Variables, panels, transformations | Dashboard definition | Variables and panels behave right after reload |
| Recording rules | Backend rule files/API or supported rule tooling | Rules evaluate cleanly, output metrics return series |
| Query library (if present) | Feature export/API if supported | Saved items, permissions, and references intact |
| Credentials | Secret store and secure config | Target roles query cleanly; zero secrets in dashboard JSON |

**Dashboard provisioning does not automatically provision query library objects.** Each artifact type has its own lifecycle and API/automation support. Verify against your running version.

## 10. Decision examples: how should you save a query?

Suppose the `checkout` ops team has three requests:

**Need A — An on-call engineer needs to revisit a LogQL query next week.**  
Check Explore Query history/saved queries in your running version. To share reliably with teammates, save a named entry in Query library if supported and test permissions; otherwise store it in a triage dashboard panel or version-controlled team docs. Do not rely on personal history assuming everyone else can see it.

**Need B — Three dashboards must use the exact same HTTP 5xx ratio formula.**  
Copying queries across panels works but risks drift. If Query library supports the query type and right sync model, consider it. Otherwise standardize dashboard/rule definitions in version control with code review, documenting metrics, labels, denominators, and windows.

**Need C — Dozens of panels run identical heavy aggregations across huge series sets.**  
Consider backend metric recording rules if you have a rule evaluator, permissions, and storage/compute budget. Verify periodic evaluations, series start timestamps, and Grafana queries reading the new metric. Caching complements this yet does not replace formula governance and series lifecycle management for long-term precomputation.

### 10.1. Quick selection matrix

| Scenario | Primary path | What to verify |
|---|---|---|
| Keep query in dashboard across reloads | **Save dashboard** containing panel query | Save rights, UID, post-reload state |
| Recall a recently run query | **Explore history**, if available | Scope, retention, accessibility |
| Share canonical named reusable queries | **Query library**, if supported | Edition/version, role, data source, sync vs. copy |
| Avoid re-running heavy metric aggregations | **Recording rule** at suitable backend | Evaluator, cost, labels, storage, evaluation lag |
| Speed up identical repeat queries | **Cache** if present and suitable | TTL, cache key, tenant isolation, freshness |
| Alert when a metric breaches threshold | **Alert rule** | Condition, evaluation, contact point, permissions |
| Deploy identical dashboards across environments | **Provisioning/IaC** | UID mapping, variables, data sources, rollback |

## 11. Troubleshooting: missing features or saved queries failing on reuse

| Symptom | Likely checks | Investigation step |
|---|---|---|
| Query library/Recorded queries missing | Unsupported edition/plan/version, disabled toggle, insufficient role | Record version/edition; check matching docs and admin |
| Viewer sees query but lacks Save button | Role/RBAC disallows create/edit | Test with authorized Editor/Admin per org policy |
| Panel query disappears after reload | Clicked Apply without Save dashboard; save failed or provisioning overwrote | Save dashboard, reload, check provisioning sync |
| Library query inserted into panel fails | Missing data source or dashboard variables, lack of permission | Check data source UID, variables, interpolated query |
| Editing library query leaves old panels unchanged | Feature copies text instead of live-linking, or needs manual update | Confirm exact reuse/sync behavior for your version |
| Recording rule created yet output metric is empty | Rule not loaded, bad expression, evaluation error, too few samples | Check rule status, logs, and query output series directly |
| Recording rule metric lacks older history | Newly enabled rule without backfill | Check rule activation timestamp and retention |
| Query history lacks older queries | Storage config, session scope, or shorter retention | Check supported history behavior and retention policy |
| Dashboard output differs from recording rule query | Differing rate windows, evaluation times, label aggregation | Compare expression and time range side by side |
| Library works with Prometheus but not other queries | Feature/plugin limitation | Check supported data sources and query modes matrix |
| Teammate cannot open shared query | Missing object, data source, or backend tenant permissions | Test as target user and audit permissions layer by layer |

Separate diagnosis into two tracks:

1. **Missing feature / insufficient permission:** check edition, version, plan, feature flags, and roles.
2. **Feature exists yet query fails:** check data source, variables, time range, type/format, backend, and Inspect output.

Granting broad admin roles or pasting credentials into queries to make a menu appear is wrong; trace the exact required permission or policy.

## 12. Hands-on exercise: distinguishing saved queries from precomputed recording

### Scenario

A team maintains the `Checkout Operations` dashboard tracking Prometheus metrics, Loki logs, and Tempo traces. Learners have edit rights to **a sandbox dashboard**; Query library and recording rule permissions may or may not be present. The exercise must **record actual observed capabilities**, never assuming features must exist.

### Part A — Saving queries at panel/dashboard level

1. In Explore, choose Prometheus and run a connectivity sanity query:

   ```promql
   vector(1)
   ```

2. If an app request counter exists, test `sum(rate(http_server_requests_total[5m]))` and verify valid data. Otherwise use `up` or another real metric present; never invent labels or series.
3. Build a Time series panel, configure the query and panel title, click **Apply** if shown, and **Save dashboard**.
4. Reload the dashboard. Confirm query, data source UID, unit, and plotted data persist.
5. In Inspect/Query inspector, compare the saved query with the actual sent query including macros/variables.

**Evidence:** dashboard UID, screenshot/query snippet, post-reload check, and test account used.

### Part B — Exploring query history and Query library

1. Open Explore and inspect **query history** or query-saving actions exposed by your current UI.
2. Record **edition, version, role**, and availability: present / absent / unverified. Perform save steps only if the feature actually exists.
3. If Query library exists, save a clearly named query, reopen it, and insert it into another panel.
4. If permitted, test editing the saved library query: does the panel sync or retain a static copy?
5. If unavailable, document the **fallback**: saved panels, dashboard version control, or reviewed internal docs.

**Evidence:** exact feature name, saved artifact (if any), readback check, and permission behavior for other users per policy.

### Part C — Identifying recording rules

1. Check whether the metrics backend runs a rule evaluator and whether your team can view rule state. Do not touch production rules unless explicitly authorized by the lab.
2. If the lab includes existing recording rules, inspect rule name, expression, evaluation interval, output labels, and query the derived metric in Explore.
3. If the lab permits creating test rules, write a simple rule matching real metrics and inspect after several evaluation intervals so samples populate.
4. Compare direct queries against recorded series over **identical metrics, labels, calculation windows, and timestamps**.
5. If unsupported in your lab, outline the backend/Prometheus workflow and mark **not executed**—never claim "created".

### Part D — Relating Loki and Tempo

1. In Loki, run a LogQL error query such as `{service_name="checkout"} |= "timeout"` if real labels match. Check how your environment supports saving the query **definition**.
2. In Tempo, if real traces exist, look up by trace ID or TraceQL; note that saving a query **does not guarantee traces survive past retention**.
3. Explain why a query returning raw log lines or a trace waterfall cannot simply become a Prometheus recording rule producing metrics by default. Deriving metrics from logs/traces requires appropriate backend pipelines or metric queries with explicit aggregation definitions.

### Self-acceptance criteria

| Code | Pass condition |
|---|---|
| **AC-01** | Explains how panel-saved queries differ from query history, query library, and recording rules |
| **AC-02** | Creates and saves at least one panel query that survives reload |
| **AC-03** | Documents edition/version/role and present/absent/unverified status of library/recorded query features |
| **AC-04** | Explains why saving a query does not freeze results or create a metric |
| **AC-05** | Distinguishes Grafana macros/variables from standalone recording rule expressions |
| **AC-06** | Explains where recording rules evaluate, write series, and get queried |
| **AC-07** | Picks appropriate storage methods for personal recall, team sharing, and heavy precomputation |
| **AC-08** | Protects credentials and verifies permissions under realistic user roles |

If a feature is unavailable due to edition or role, the corresponding criterion requires only **documenting verification and fallback**, never simulating nonexistent UI actions.

## 13. Checklist before selecting a save or record feature

- [ ] Clarified the actual goal: **reopen query, share expression, precompute data, or alert**.
- [ ] Recorded instance **edition, version, plan/license (if applicable), feature flags, and role**.
- [ ] Separated **query text/config** from **execution results** and from **metric recording rules**.
- [ ] Tested **Save dashboard → reload → verify** when saving queries in panels.
- [ ] Confirmed Query library/Recorded queries **truly exist and support target data sources** before standardizing team workflows on them.
- [ ] Clarified whether library reuse creates a **copy or synced reference**.
- [ ] Checked **dashboard variables, data source UIDs, labels, time range, and Instant/Range** at reuse sites.
- [ ] For recording rules, identified **rule evaluator, evaluation interval, output store, permissions, and resource budget**.
- [ ] Distinguished **recording rules, caches, and alert rules**.
- [ ] Established **version control/provisioning, review, rollback, and access controls**.
- [ ] Logged evidence and fallbacks whenever a feature is **absent or unverified**.

## 14. Self-check questions

1. When you save a dashboard containing a PromQL panel, are metric values "frozen" inside the dashboard?
2. Why is Explore Query history not always sufficient for sharing canonical team queries?
3. What must you verify before claiming "this Grafana instance has Query library"?
4. Does reusing a query from a library guarantee automatic syncing when the original changes?
5. How do recording rules differ from query libraries in **execution timing** and **result storage**?
6. Why can a Prometheus recording rule not use `$__rate_interval` or `$service` verbatim?
7. Can a LogQL query returning log lines immediately become a Prometheus recording rule? Why or why not?
8. Does a newly activated recording rule automatically contain last month's historical data?
9. Caching speeds up queries, yet does it replace query management and versioning?
10. If a viewer does not see a query-saving feature, how do you distinguish missing permissions from an edition lacking the feature?
11. When promoting a dashboard from staging to production, how do variables and data source UIDs affect saved queries?
12. What must you verify before reporting that a **recorded queries** feature is enabled and working?

## Key takeaways

**Saving a query in a panel** stores the query definition inside dashboard configuration. **Query history** recalls past runs where supported. **Query libraries** enable governed reuse when features, permissions, and data sources align. **Recording rules** run expressions on a backend schedule and emit new metrics; **caches** temporarily reuse results per cache policy; **alert rules** evaluate alerting conditions.

Names, menus, and prerequisites for saving/recording features **depend on edition, version, service model, configuration, and permissions**. Always verify on your live instance, capture evidence, and match the mechanism to operational goals—avoiding Grafana dashboard designs coupled to features that exist only elsewhere.
