# Verifying Plugin Support, Version Compatibility, and Query Capabilities

In Grafana, seeing a data source type listed in the configuration menu is only the starting point. Before putting a data source into an operational dashboard, verify that **the plugin is available and permitted**, **component versions are compatible**, and **required query operations actually work**. A data source may connect successfully yet lack support for a desired query, or a query may run in Explore yet fail alerting and provisioning requirements.

This lesson belongs to the **Data Sources** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The practical scope covers designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, cross-signal links, permissions, and provisioning during incident analysis. This lesson shows how to **verify support before designing dashboards**, avoiding late discovery of technical limitations.

After this lesson, you will be able to:

- Distinguish *plugin*, *data source instance*, *storage backend*, and *Grafana feature*.
- Build a compatibility matrix across Grafana version, plugin version, backend API, and deployment environment.
- Independently verify each capability: connectivity, Explore queries, panel rendering, variables, transformations, logs/traces correlation, and alerting.
- Analyze failures caused by missing plugins, access permissions, network connectivity, versions, query syntax, or empty data.
- Document test results so other teams can reproduce them and decide whether to adopt the data source.

## 1. Distinguishing Four Layers of a Grafana Data Source

A **data source plugin** is the integration enabling Grafana to talk to a type of data source. It can provide a query editor, data frame conversion logic, configuration UI, or a backend component. Some plugins ship built-in with Grafana; others require installation and administrator approval.

A **data source instance** is a specific configured instance of a plugin, e.g., `Prometheus-Lab` pointing to `http://prometheus:9090`. The same Prometheus plugin can back two instances `Prometheus-Lab` and `Prometheus-Prod`, each with its own UID, endpoint, permissions, and settings.

A **data backend** is the actual system executing queries and storing telemetry: Prometheus, Loki, Tempo, an API-compatible service, or another platform. It has its own version, API surface, storage behavior, and limits.

**Grafana features** consume query outputs: Explore, panels/dashboards, variables, transformations, data links, annotations, exemplars, Grafana-managed alerting, or cross-signal correlations. These features may depend on both plugin support and backend/data readiness.

```mermaid
flowchart LR
    U["User / dashboard / Explore"] --> G["Grafana: UI and server"]
    G --> P["Data source plugin: Prometheus / Loki / Tempo"]
    P --> I["Data source instance: UID, URL, permissions, auth"]
    I --> B["Backend: API, data, version"]
    B --> I
    I --> P
    P --> G
    G --> R["Panels, variables, alerts, signal links"]
```

Do not treat these layers as one: **installing a plugin** does not prove the endpoint is reachable; **Save & test passing** does not prove a specific query expression is valid; **a query returning results** does not prove the plugin supports every Grafana feature.

### Initial Example

Suppose a team wants to build a checkout incident investigation dashboard:

| Purpose | Plugin / source type | Backend | Minimum checks required |
| --- | --- | --- | --- |
| Metrics and HTTP 5xx rate | Prometheus | Prometheus or Prometheus API-compatible source | PromQL, labels, time range, units, and series output |
| Logs by service/request | Loki | Loki | LogQL, stream labels, log timestamps, log read permissions |
| Traces by request | Tempo | Tempo | Trace ID lookup, TraceQL if used, span metadata |
| Metrics → trace | Prometheus + Tempo | Metrics with exemplars, tracing pipeline | Trace ID, link config, and access to both sources |
| Logs → trace | Loki + Tempo | Logs with trace ID, stored trace data | Derived field/internal link or equivalent mechanism |

Plugin names and syntaxes above are typical cases; **exact capabilities must be confirmed against your deployed versions**.

## 2. Do Not Confuse "Plugin Exists" with "Plugin Is Usable"

When auditing a Grafana environment, check in this order.

### 2.1. Is the Plugin Available in This Instance?

In the administration or **Plugins/Connections** section (names vary by version, edition, or config), locate the **plugin ID** and plugin type. Distinguish:

- **Built-in/core plugin**: bundled with the Grafana release; does not necessarily have a separate installable package to upgrade independently.
- **Externally installed plugin**: deployed via plugin management workflows and may carry its own version.
- **Catalog plugin not yet available**: seeing a listing in a catalog does not mean the plugin is installed, permitted to load, or supported in your organization's instance.
- **Different plugin type**: panel plugins and app plugins do not automatically provide data source connections; verify it is actually a **data source plugin**.

Record the **plugin ID** as the canonical identifier. Display names can look similar across plugins and change between releases; IDs and versions are far more reliable when comparing configs.

Some deployments manage plugins via container images, config files, or platform services; a user not seeing an Install button may reflect policy/permissions rather than an absent plugin.

### 2.2. Is the Plugin Allowed to Load and Initialize?

For externally installed plugins, verify signature/trust status and your organization's plugin allowlist policy. Grafana enforces signature verification for many plugins; detailed policies and exceptions depend on the deployment. Never disable signature checks or enable unapproved plugins just to finish an exercise.

A plugin may appear in the installed list yet fail initialization due to missing files, incompatible versions, non-running backend binaries, or OS/architecture mismatches. Where operational access permits, inspect status details and relevant Grafana logs; record the actual error rather than merely reporting "doesn't work".

### 2.3. Is the Right Data Source Instance Configured?

Open **Data sources/Connections**, select the instance, and record:

| Property | Why check it |
| --- | --- |
| Name and UID | Prevents dashboards/provisioning from pointing to the wrong instance |
| Plugin type / plugin ID | Identifies the actual query driver |
| Endpoint / URL | Identifies target environment and backend |
| Authentication and TLS | Identifies required credentials/certificates |
| View/edit/query permissions | Explains why someone sees a dashboard yet queries fail |
| Query options, timeout, custom headers | Identifies limits or differences across environments |
| Management mode: UI or provisioning | Identifies the authoritative config source for changes |

Never print passwords, tokens, or sensitive headers in test reports. An internal URL valid **on the learner's machine** is not necessarily reachable from a Grafana process inside another container/cluster.

## 3. Building a Version Compatibility Matrix

Stating "Grafana supported" is too vague. Document the **exact version set** and **features needed**:

| Component | Info to record | Risk if unchecked |
| --- | --- | --- |
| Grafana | Exact version, edition, enabled/disabled feature toggles | UI or config API differs from docs |
| Data source plugin | ID, version/release, built-in vs. external status | Plugin fails to initialize or lacks features |
| Backend | Product, version, and API endpoints | Newer query operators/APIs unsupported by backend |
| Runtime infrastructure | OS/arch, network, proxies, certificates, tenant | Backend plugin crashes or cannot connect |
| Permissions / policies | Roles, folder/data source access, plugin policy | On-call user cannot query even though admin can |
| Real data | Metrics/labels, streams, trace IDs, retention, and sampling | Valid query returns none of the expected information |

### Compatibility Verification Workflow

1. **Collect current versions.** Read the Grafana version from system info permitted to your role. For plugins, record ID/version from the UI or deployment state. For backends, check operator-provided specs or authorized version APIs.
2. **Define mandatory features.** For example: "p95 and 5xx panels in PromQL", "search logs by Trace ID", "search traces via TraceQL", "Grafana-managed alert rule", "exemplar link to Tempo". Never just write "supports queries".
3. **Cross-check release docs for those exact versions.** Verify minimum Grafana version, breaking changes, deprecations, backend requirements, and edition/license constraints. Consult docs matching your deployed release rather than citing newer-version examples for an older instance.
4. **Verify on the live instance.** A documented feature can still be unusable due to permissions, config, feature toggles, or actual backend limits.
5. **Document outcomes and evidence.** For each feature, save the query, data source UID, time range, and pass/error output without secrets.

Never assume "the latest plugin version works on every older Grafana". Compatibility depends on the **specific plugin**, published requirements, and real verification. If support info for a version combination cannot be found, mark it **unverified**.

### Project Decision Matrix

| Feature needed | Team requirement | Minimum evidence | Status |
| --- | --- | --- | --- |
| Query metrics | PromQL filtering by environment and service | Query in Explore returns series with expected labels | PASS/FAIL/UNKNOWN |
| Query logs | LogQL returns exact logs in time window | Real/synthetic logs with clear provenance and valid timestamps | PASS/FAIL/UNKNOWN |
| Query traces | Open trace ID or run TraceQL | Returned trace shows expected service and spans | PASS/FAIL/UNKNOWN |
| Dashboard panel | Time series/Table displays accurate data | Values and units match source query | PASS/FAIL/UNKNOWN |
| Variables | Value lists and filters match scope | Switching service/env updates results sensibly | PASS/FAIL/UNKNOWN |
| Signal correlation | Logs/metrics jump to traces | Link opens right trace and time range | PASS/FAIL/UNKNOWN |
| Alerting | Server-side rule queries/evaluates cleanly | Lab preview/evaluation succeeds per policy | PASS/FAIL/UNKNOWN |
| Provisioning | Config redeploys reproducibly | UID/endpoint and panels stay intact after reapply | PASS/FAIL/UNKNOWN |

**UNKNOWN** is a valid and critical status. It means the feature was not tested or lacks permissions/evidence to conclude—distinct from **FAIL**, where a proper test ran and failed.

## 4. Verifying Queries: Start in Explore

**Explore** lets you test queries and inspect underlying data before adding panels to dashboards. Basic workflow:

1. Select the exact data source instance and verify name/UID; with multiple instances of the same type, never assume the preselected one matches your environment.
2. Pick a time range covering when the data was emitted. With replayed practice data, check whether timestamps are original or shifted.
3. Run a simple query with minimal labels and clear semantics before adding complexity.
4. Use the source's query editor, inspect error messages, and verify output types (time series, table, logs, trace).
5. Cross-check labels, values, units, and timestamps against expectations; record exact query and time window.
6. Expand to dashboard panels, variables, and signal links once base results are trustworthy.

Visual builders and code editors vary by plugin/version. A plugin may offer a Query Builder without Code mode features, or vice versa. **A query accepted by the backend** is stronger proof than seeing an operator in a dropdown menu.

### 4.1. Prometheus: Verifying Metric Queries

If Prometheus scrapes targets, start with PromQL:

```promql
up
```

Each `up` series reports scrape outcome for a known target in Prometheus: `1` means scrape succeeded, `0` means scrape failed. An empty query result may mean no matching targets/scope; `up = 1` **does not** prove business requests succeeded.

To filter the checkout target if present:

```promql
up{job="checkout"}
```

Assuming the system exposes counter `http_requests_total` with labels `service`, `environment`, and `code`, check request rate:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="lab"
    }[5m]
  )
)
```

This is an **illustrative metric**, not a mandatory default name. If the backend uses another metric name or OpenTelemetry maps labels differently, verify before applying. Ensure meaningful results in the selected time range with enough samples for `rate()`.

Next, test Grafana variables inside Prometheus queries:

```promql
sum(
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}"
    }[$__rate_interval]
  )
)
```

This query requires dashboard variables `service`, `environment`, and plugin support for `$__rate_interval`. The `:regex` format renders selected variable values as regexes when multi-value/All is enabled. Never paste queries containing Grafana variables directly into an external PromQL UI and blame syntax errors on the plugin.

**What to record:** backend version, data source UID, verbatim query, time range, actual labels, series/result count, unit, and success status or error message.

### 4.2. Loki: Verifying Log Queries and LogQL

Illustrative log stream query:

```logql
{service_name="checkout", environment="lab"} |= "error"
```

Selectors and keywords must match Loki's **actual labels**; logs are not guaranteed to carry `service_name` or `environment`. Empty results do not necessarily implicate the plugin: logs may lack the substring "error", use different labels, or fall outside the selected time range.

If logs are JSON with a `status` field, test another query:

```logql
{service_name="checkout", environment="lab"}
  | json
  | status >= 500
```

Verify `status` parses cleanly to the expected type and logs actually contain that field. Filtering inside JSON payloads differs from filtering stream labels; avoid turning high-cardinality fields like trace IDs into Loki stream labels just for a test.

For a time series panel counting error logs over time, use a LogQL metric query:

```logql
sum(
  count_over_time(
    {service_name="checkout", environment="lab"} |= "error" [5m]
  )
)
```

Lines containing "error" **do not equate** to HTTP 5xx rates or actual failed requests unless logging conventions are verified. Both plugin and backend must support the desired query mode. Even if logs appear in Explore, test metric queries and panels before assuming both query modes are supported.

### 4.3. Tempo: Verifying Trace Queries

Tempo and its plugin normally support opening traces by **Trace ID**; search/Query Builder/TraceQL capabilities depend on backend version and configuration.

Example TraceQL for spans of the `checkout` service when supported:

```traceql
{ resource.service.name = "checkout" }
```

To verify:

1. If you already have a Trace ID from logs or instrumentation, look up **that exact ID** first.
2. Confirm the trace contains expected spans, start time, duration, and service names.
3. Run a simple TraceQL query to verify parser/backend acceptance.
4. To filter by attributes or error status, verify supported attributes and syntax in your **actual Tempo version**.
5. Account for sampling, retention, and query permissions; a missing trace does not prove a request never occurred.

Retrieving a single Trace ID is insufficient to claim all TraceQL expressions or advanced search features work.

## 5. Checking Features Beyond Basic Queries

Basic queries returning data are necessary but not sufficient for building an incident investigation dashboard.

### Panels and Output Formats

Grafana panels consume **data frames** supplied by plugins and the query layer. Test at least one realistic panel:

- **Prometheus → Time series/Stat:** verify series carry timestamps and right units; configure units and field overrides as needed.
- **Loki → Logs:** verify timestamp fields, labels, payload text, and log rendering. For charts, test a LogQL metric query producing series.
- **Tempo → Trace view/Explore:** verify waterfall span rendering; a standard time series panel cannot render a waterfall merely by changing visualization type.

Never use transformations to mask query or source data errors. Transformations only process data Grafana received; they cannot add an API that the plugin/backend lacks.

### Variables, Query Options, and Multi-Value

Check whether the data source plugin provides the query variable type you need. Test a variable like `service`, inspect returned values, switch values, and confirm dependent panels update accurately.

For Prometheus, "label values" queries are common, though query variable UI and syntax vary by plugin/version. If multi-value or All is enabled, verify how values are escaped and interpolated into queries. **Never assume** an equality filter `=` handles multiple values; PromQL uses regex matcher `=~` when appropriate.

For Loki and Tempo, do not assume every Prometheus variable mode or syntax works unchanged. Test variable queries and dependent panels directly.

### Data Links and Metrics–Logs–Traces Correlation

Viewing metrics, logs, and traces separately **does not automatically** link them together. Checks needed:

| Desired flow | Prerequisite | Completion evidence |
| --- | --- | --- |
| Metric → trace (exemplar) | Metrics carry exemplars with trace ID; data source/panel and Tempo configured | Clicking exemplar opens exact Trace ID |
| Log → trace | Logs contain Trace ID; Loki derived field/internal link or equivalent configured | Clicking log opens exact trace |
| Trace → logs | Traces hold context to search logs; Tempo trace-to-logs configured with label mapping | Opens Explore Loki for right service and time range |
| Trace → metrics | Service/label mapping and valid metrics source configured | Opens metrics for right service/scope |
| Panel → detail dashboard | Target dashboard UID, variables, and time range passed accurately | Drill-down preserves environment/service |

For example, Prometheus may use `service="checkout"`, Loki `service_name="checkout"`, and Tempo `resource.service.name="checkout"`. They denote the same concept yet do not map automatically. When a link fails, check label mappings, queries, permissions, and data before blaming the plugin.

### Grafana-Managed Alerting

A query running in Explore **does not prove** it works as a server-evaluated alert rule. Grafana-managed alerting requires the plugin and query path to satisfy the active alerting engine's constraints; some sources/query types are incompatible or require specific backend configuration.

If your project requires alerting, check in order:

1. Does the plugin/data source support query execution in the alert evaluation context?
2. Does the query return numeric data suitable for evaluation, including series reduction and alert conditions?
3. Do permissions, credentials, timeouts, and connectivity work for the alert evaluator process?
4. Does preview/testing the rule in a **lab environment** produce explainable results?
5. Are "No data" and "Error" handling policies set according to alert goals?

Avoid treating raw log-line queries as numeric series ready for direct alert evaluation. Alerting from logs normally requires an appropriate metric query, such as counting matching log occurrences over a time window.

### Provisioning and Upgrades

A setup created in the UI may not transfer verbatim via provisioning to another environment. Check:

- The plugin is preinstalled before provisioning the data source instance.
- `type` specifies the exact **plugin ID**, and `uid` is stable and unique.
- Endpoints and credentials match the target environment; manage secrets safely rather than hardcoding them in docs.
- Dashboards reference the right UID post-deploy; links and variables keep working.
- Schema/config changes in the plugin or Grafana are reviewed before upgrades, especially query editor and plugin-specific settings.

Example **minimal provisioning structure** for Prometheus in a lab:

```yaml
apiVersion: 1
datasources:
  - name: Prometheus-Lab
    uid: prometheus-lab
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: false
    editable: false
```

This address works only as an example when DNS name `prometheus` actually resolves from Grafana's runtime. If the backend runs elsewhere, replace the endpoint. With multiple organizations or tenants, adjust config context to match the deployment. Using provisioning does not replace post-apply query testing.

## 6. Failure Analysis: Identify the Failing Layer Before Fixing

| Symptom | Possibilities to check | Priority diagnostic step |
| --- | --- | --- |
| Plugin missing from list | Not installed, restricted by edition/policy, wrong plugin type | Check catalog/install status and permissions |
| Plugin listed yet fails to load | Version, signature, backend binary, runtime OS/arch | Check plugin messages and accessible Grafana logs |
| Data source "Save & test" fails | URL, DNS, TLS, proxy, auth, tenant, backend down | Read verbatim error; test endpoint from Grafana's location |
| Save & test succeeds yet Explore is empty | Wrong time range, query, labels, retention, or uningested data | Run minimal query; inspect timestamps/labels |
| Parser errors on new syntax | Unsupported by backend/plugin, wrong query language, version mismatch with docs | Try minimal syntax and check docs for exact version |
| Admin can query yet Viewer cannot | Data source/tenant, folder, or access policy permissions | Test using the target user role |
| Explore shows results yet panel is empty | Data format, instant/range mode, overrides, transformations, time override | Compare Query inspector with Explore |
| Variable selecting All breaks query | Multi-value interpolation missing right matcher/escaping | Inspect interpolated query; test single and multiple values |
| Log has trace ID yet Tempo won't open | Wrong regex/field, data source UID, expired trace retention, permissions | Verify real ID and open directly in Tempo |
| Alert query fails while dashboard works | Server-side query capability, data shape, auth, evaluation context | Test rule in lab and inspect evaluation error |
| Dashboard renders differently after plugin upgrade | API/query editor/format/schema/default changes | Check release notes and re-run representative checks |

**Distinguish three common situations:**

- **Connection error:** Grafana cannot communicate validly with the backend; check network/auth first.
- **Syntax or capability error:** Backend or plugin rejects the query; check language, versions, and compatibility docs.
- **Valid query with no data:** Request succeeds and returns empty; check data, time range, labels, retention, ingestion, and sampling.

"No data" is an observation, not sufficient proof that either the plugin is broken or the system is healthy.

## 7. Acceptance Procedure Before Sharing a Data Source

Instead of merely marking "plugin installed", create a **short acceptance record** others can verify.

### Step A — Lock Down Environment Metadata

Record system type, Grafana version, edition, plugin ID/version, backend/version, data source UID, target environment, and authorized users/teams. Mark `UNKNOWN` if unverified rather than guessing.

### Step B — Run Baseline Queries

On the **exact data source instance** in Explore, run a minimal query followed by service/env-filtered queries as required. Record verbatim query, time range, output, errors, units, and relevant labels. If real data is unavailable, note the requirement for valid sample data.

### Step C — Test Application Features

Create one representative panel, one variable, one transformation if needed, and one critical data link. If alerting/provisioning is required, verify them independently via approved tests.

### Step D — Test with Real User Roles

Admin verification does not guarantee on-call responders share the same access. Use an appropriate Viewer/Editor role or an organization-approved permission test to verify both dashboards and backends return properly scoped data.

### Step E — Record Outcomes and Verdict

Never use a single PASS column for an entire data source. Record PASS/FAIL/UNKNOWN per capability alongside evidence and caveats. Assign readiness status:

- **Ready for defined requirements:** all mandatory features PASS; optional limitations documented.
- **Conditionally ready:** core features PASS while non-essential features remain UNKNOWN or carry accepted caveats.
- **Not ready:** a mandatory feature FAILS or lacks evidence confirming operational readiness.

### Acceptance Record Template

| Item | Information to record |
| --- | --- |
| Grafana / edition / version | … |
| Plugin ID, type, version | … |
| Data source UID / environment | … |
| Backend, version, non-sensitive endpoint | … |
| Permissions and config management mode | … |
| Connectivity test | PASS/FAIL/UNKNOWN + error |
| Explore query | PASS/FAIL/UNKNOWN + query/time range |
| Panel + transformations | PASS/FAIL/UNKNOWN + screenshot/evidence |
| Variables | PASS/FAIL/UNKNOWN + tested scope |
| Correlations / links | PASS/FAIL/UNKNOWN + sample trace/log |
| Alerting (if required) | PASS/FAIL/UNKNOWN + evaluation |
| Provisioning (if required) | PASS/FAIL/UNKNOWN + UID after reapply |
| Constraints, caveats, decision | … |

## 8. Sample Case: Tempo Looks Up Trace IDs Yet TraceQL Fails

A group of learners successfully connects a Tempo data source. In Explore, entering a Trace ID opens the multi-span waterfall for `checkout`. However, querying by `resource.service.name` returns an unsupported or syntax error.

**What is proven:** the data source and backend support retrieving the tested trace by ID under current permissions and connectivity. **What is NOT proven:** TraceQL search capability on the current Tempo version.

Next steps: record Grafana, plugin, and Tempo versions, the exact attempted query, and the actual error; consult TraceQL syntax/support for **that exact version** and verify backend config requirements. Do not assume an upgrade will definitely fix it without reading compatibility/release notes.

If the lab only requires jumping to a trace by ID from a log containing `trace_id`, the team can proceed within the proven scope while marking **TraceQL search = UNKNOWN/FAIL**. If a production dashboard requires searching traces by attributes without a prior ID, search capability is mandatory and the data source **does not meet requirements**.

The difference lies in **functional requirements**, not a blanket claim that Tempo "works" or "is broken".

## 9. Practice Exercise: Auditing Three Data Sources

### Prompt

You are tasked with evaluating data sources for a `checkout` error-detection dashboard: Prometheus for metrics, Loki for logs, and Tempo for traces. The environment may be a lab or prebuilt setup; do not assume permission to install plugins, edit secrets, or access production.

**Tasks:**

1. Build an info table per data source: plugin ID, version, UID, backend, environment, and access permissions. Mark unknowns explicitly as UNKNOWN.
2. In Explore, run **one minimal query** per type: Prometheus `up`, a Loki selector returning real logs, and a Tempo trace by ID or suitable TraceQL. Save query, time range, results, or errors.
3. Create or outline a checkout metrics panel. Confirm usable `service` and `environment` labels or equivalents.
4. Create a service filter variable; test two values if data permits. Observe the interpolated query.
5. If logs contain a Trace ID and Tempo holds the matching trace, test linking from log to trace. If IDs are missing, note required data/instrumentation additions.
6. If the lesson requires alerting or provisioning, test within lab scope and record statuses separately; never infer them from Save & test.
7. Complete the PASS/FAIL/UNKNOWN matrix and decide which features qualify for the shared dashboard.

### Completion Criteria

Another engineer reading your acceptance sheet can answer: **which plugin and backend versions are running, which queries succeeded, which features remain unverified, whether upgrades/configs/data additions are needed, and where the evidence lives**. Only when concrete answers exist for all mandatory items should you conclude "data source ready".

### Self-Check Questions

**1. Data source shows "connected". Can you immediately conclude it supports alerting?**  
No. Server-side query execution, compatible data types, and evaluation must be verified separately for the running version/plugin.

**2. Does installing the latest plugin version guarantee compatibility with your current Grafana?**  
No. Check version requirements and test against the exact deployed component stack.

**3. Why might Trace ID lookup work while TraceQL still errors?**  
Both features use different capabilities/APIs; search support depends on plugin, backend, version, and configuration. Test them separately.

**4. Does Explore returning "No data" mean the query is unsupported by the plugin?**  
No. If the query is valid yet empty, inspect labels, time range, retention, ingested data, and permissions before concluding.

**5. Can the same data source UID be used in lab and production?**  
A UID is an identifier within its respective Grafana/organization scope. Using the same UID across two isolated instances keeps dashboard references portable, provided endpoints and env configs are checked to avoid pointing at the wrong source. Never create duplicate UIDs within the same scope.

## Key Takeaways

Verifying a Grafana data source must progress through **plugin availability → compatible version set → valid endpoint and access permissions → working real queries → verified dashboard features**. Signals like a plugin appearing in a catalog, Save & test passing, or one query returning data prove only individual links in that chain. Use a PASS/FAIL/UNKNOWN matrix and preserve per-feature evidence to build reliable metrics, logs, and traces dashboards that survive upgrades and environment changes.
