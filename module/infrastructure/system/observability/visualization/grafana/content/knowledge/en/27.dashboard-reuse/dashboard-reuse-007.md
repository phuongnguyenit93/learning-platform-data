# Importing Existing Dashboards and Remapping Data Sources

## 1. Lesson Objectives

In the **Dashboard Reuse** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, Grafana helps operators build and reuse dashboards for observing metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Instead of building every panel from scratch, we can import a dashboard created by another team, from the Grafana.com library, or from an exported JSON file.

**A visually successful import does not mean the dashboard uses the right data.** A dashboard may open yet show `No data` on every panel, query production/staging by mistake, leave the `instance` variable empty, or have a trace button pointing to Tempo in another environment. The core focus of this lesson is **remapping data sources and verifying post-import behavior** so the dashboard both runs and can be interpreted accurately.

After this lesson, learners can:

1. Distinguish dashboard import, copy/Save as, library panels, and dashboard provisioning.
2. Select a template dashboard compatible with exporters, metrics, labels, plugins, and Grafana versions.
3. Import via **Grafana.com dashboard ID/URL**, upload JSON, or paste JSON.
4. Distinguish Grafana.com dashboard ID, dashboard UID, data source UID, and database ID.
5. Understand how data sources are declared by name, type, UID, placeholder, or variable inside dashboard JSON.
6. Map Prometheus, Loki, and Tempo to actual data sources without relying entirely on a default data source.
7. Audit panel queries, template variables, annotations, expressions, data links, and trace/log correlation.
8. Handle cases where import does not show a data source picker, legacy UIDs remain, plugins are missing, or metrics are absent.
9. Avoid overwriting existing dashboards, permission errors, and importing from untrusted sources.
10. Complete labs, accept via checklist, and decide when provisioning/Git Sync should replace manual imports.

> **Scope:** data source names, UIDs, labels, metrics, and values in examples are simulated. Grafana UI varies by version, Classic/V2 Resource dashboard model, and edition. Learners must verify their real environment before running; never infer that a dashboard observes production solely from its display title.

## 2. Why Does Dashboard Reuse Require Source Mapping?

Dashboards typically contain **UI and query definitions**, not the observability data itself. When importing into a new Grafana instance:

- Time series panels need to know which **Prometheus/Mimir** to send PromQL to.
- Logs panels need to know which **Loki** to send LogQL to.
- Trace panels/drilldowns need to know which **Tempo** to send TraceQL or trace IDs to.
- Template variables may pull options from a separate data source.
- Annotations, panel links, or data links may still hold links to an old system.
- Specific metric/label names may not exist in the new environment.

Without verification, the dashboard will have **the right structure yet the wrong data scope**.

### 2.1. Import and Verification Diagram

~~~mermaid
flowchart TD
    A[Template dashboard: Grafana.com or JSON] --> B[Check sources and dependencies]
    B --> C[Prepare data sources in target Grafana]
    C --> D[Import and choose folder/UID]
    D --> E[Map Prometheus / Loki / Tempo]
    E --> F[Check panels, variables, annotations]
    F --> G{Metrics/logs/traces in right scope?}
    G -->|No| H[Fix UID, queries, labels, or links]
    H --> F
    G -->|Yes| I[Test Viewer permissions and save version]
~~~

### 2.2. “Reusing” Is Not “Copying Verbatim”

| Component | Usually Reuses Well | Must Verify in Target Environment |
|---|---|---|
| Row/panel layout | Yes | Positioning, narrow screens, panel types |
| Visualization options | Usually yes | Units, thresholds, overrides, transformations |
| PromQL/LogQL/TraceQL | Only if schemas match | Metric names, labels, recording rules, retention |
| Data source references | Must be mapped | UID, type, permissions, tenant, endpoint |
| Variables | Need tuning | Queries/options, All/multi-select, defaults |
| Drilldown links | Must be verified | Dashboard UID, ds UID, trace ID, time range |
| Plugin panels | Need compatibility | Plugin installed, edition, and permissions |
| Alerting | Must not be assumed carried over | Rules, contact points, and permissions are managed separately |

An imported dashboard is a **structured starting point**, not a substitute for designing and verifying against the consuming team's requirements.

## 3. Distinguishing Reuse Approaches

| Approach | Suited For | Key Difference |
|---|---|---|
| **Import from Grafana.com** | Using community or official templates | Pick dashboard ID/URL and revision; usually requires source mapping |
| **Import JSON** | Moving templates across environments, receiving from another team | Inspect model/UID/placeholders; review JSON beforehand |
| **Save as / Copy dashboard** | Creating variants in the same instance | May retain original datasource references; needs auditing |
| **Library panel** | Reusing one panel across dashboards | Shares a panel, does not replace importing a full dashboard |
| **Dashboard provisioning** | Consistent deployment via files/IaC | JSON/YAML managed outside UI; requires a change workflow |
| **Git Sync** | Managing dashboards in a repo on supported environments | Imports/commits via repository workflow, unlike ad-hoc import |

### 3.1. Do Not Confuse JSON with Data

A dashboard JSON can contain titles, panels, queries, field options, datasource references, variables, and links. It **does not create** Prometheus metrics, Loki logs, or Tempo traces. Without compatible data sources, importing still produces an empty dashboard.

### 3.2. Do Not Confuse Dashboards with Panel Libraries

If you want one CPU panel sharing unified logic across dashboards with centralized updates, consider a **Library panel**. If you want an entire dashboard layout in another environment, importing JSON or provisioning is usually more appropriate.

### 3.3. Do Not Confuse Internal Export with Cross-Instance Export

In current Grafana, the **Export as code** screen offers **Share dashboard with another instance** to strip certain source-instance specifics. In older versions, this option may be named **Export for sharing externally**. Do not assume a plain JSON file contains all placeholders; check actual references.

## 4. Preflight: Choosing the Right Template and Checking Sources

Before importing, state why you are using the template and what prerequisites are required.

### 4.1. Questions About the Template Dashboard

1. Which question does the dashboard answer: host USE, application RED, Kubernetes, or distributed tracing?
2. Is the source an official dashboard, community dashboard, internal repo, or file sent over chat?
3. Which revision/version does the dashboard use? Pick one compatible with the target Grafana.
4. Which panel plugins, data source plugins, and exporters are required?
5. Which raw metrics, recording rules, histograms, log labels, or trace attributes do queries rely on?
6. Are there hidden variables, annotations, external links, embedded scripts, or transformations to review?
7. Are there scope/tenant specifications or security/permission requirements?

For example, a Node Exporter dashboard will show zero numbers if Prometheus is not scraping Node Exporter, even when you pick the right Prometheus data source.

### 4.2. Pre-Import Inventory Table

| Item | Source Environment (Example) | Target Environment (Lab) | What to Check |
|---|---|---|---|
| Grafana | Staging Grafana | Lab Grafana | Version and dashboard model |
| Metrics | Prometheus `prom-old` | `prom-lab` | Query API, metrics, and scrape |
| Logs | Loki `loki-old` | `loki-lab` | Tenant, labels, retention |
| Traces | Tempo `tempo-old` | `tempo-lab` | Trace ID lookup, TraceQL |
| Plugin panels | Plugin X | Not installed | Installation/compatibility policy |
| Dashboard folder | `App Monitoring` | `Training/Imported` | Permissions, edit rights |
| Dashboard UID | `checkout-observe` | Not present | Any UID collision? |
| Environment | production | lab | Never pull prod data into lab |

Name data sources clearly by purpose: `prom-lab`, `loki-lab`, `tempo-lab`. Avoid naming everything `Prometheus` across multiple tenants if operators could pick the wrong one.

### 4.3. Required Permissions

The importer must have permission to create or save dashboards in the target folder. Administrators or authorized users must configure data sources. Viewing dashboards does not equal permission to query every datasource; in Grafana Cloud/Enterprise, query permissions can be configured per source.

Do not resolve permission errors by granting Admin broadly. Grant only the permissions needed for the task and the right tenant.

### 4.4. Choosing Low-Risk Templates

Prefer templates that have:

- Clear description of data sources and exporters.
- Auditable queries and variables without obscure metric assumptions.
- Published revisions from a trusted source.
- Few non-core plugins, or pre-approved plugins only.
- Links to metric documentation and usage scope.
- No queries likely to generate unexpectedly heavy load.

## 5. Preparing Prometheus, Loki, and Tempo in Target Grafana

Add or verify data sources **before importing** so the mapping step has valid targets.

### 5.1. Prometheus

In Grafana, open **Connections → Data sources**, pick the right Prometheus, and click **Save & test** (or confirm with an admin if provisioned). In Explore, test a query returning data:

~~~promql
up
~~~

If the lab requires Node Exporter:

~~~promql
node_cpu_seconds_total
~~~

If a query returns empty, check `job`/`instance` labels and scrape targets. Do not declare the data source broken just because an application-specific metric is absent.

### 5.2. Loki

Confirm the Loki datasource connects and uses the right tenant/headers. Use Explore to locate a real stream; e.g., when lab uses label `service_name`:

~~~logql
{service_name="checkout"} |= "error"
~~~

This is an illustrative query; if the system uses `app` or `service`, adjust accordingly. Distinguish No data caused by labels/time range from connection/permission errors.

### 5.3. Tempo

Confirm the Tempo datasource can open a trace ID or run a TraceQL search against lab data:

~~~traceql
{ resource.service.name = "checkout" }
~~~

If there are no traces in the time range, the query returns empty even when the data source works. Check tenant, retention, and instrumentation.

### 5.4. Do Not Trust the Default Data Source to Auto-Fix Mapping

Marking `prom-lab` as **Default** helps Grafana prefill new queries, yet **does not guarantee** it replaces old Prometheus UIDs hardcoded inside imported JSON. Inspect every panel/query/variable directly.

### 5.5. Three-Signal Verification Matrix

| Data Source | Connection Check | Semantics Check | Dependent Path |
|---|---|---|---|
| Prometheus | `up` or real metric | Counter rate, labels, scrape interval | Exemplars → Tempo |
| Loki | LogQL returns stream | `service`/`level`/`trace_id` labels | Derived fields → Tempo |
| Tempo | TraceQL/trace ID | Resource/spans, sampling, retention | Trace to logs/metrics |

A multi-signal dashboard cannot be accepted if each panel displays data from **a different tenant**.

## 6. Importing via Grafana.com Dashboard ID or URL

Grafana.com hosts an official and community dashboard catalog at [grafana.com/grafana/dashboards](https://grafana.com/grafana/dashboards/). Choose a dashboard matching your observability goal and read its data source/plugin requirements.

### 6.1. UI Import Steps

Per current Grafana documentation:

1. In the target instance, open **Dashboards**.
2. Choose **New → Import dashboard** (menu may say Import in older versions).
3. Paste the **Grafana.com dashboard URL or ID** into the provided field.
4. Click **Load** to fetch the dashboard definition.
5. Inspect title, folder, UID, metric prefixes, and displayed options.
6. If Grafana asks to choose data sources, select **the target system's exact sources**; for multi-source dashboards, verify each selector.
7. Click **Import**.
8. Open the new dashboard and perform **data acceptance**, rather than stopping at the import success message.

Do not invent a fake numeric ID from the lesson and expect it to exist; pick a real dashboard from the catalog or use a JSON file provided in your lab.

### 6.2. Grafana.com ID Is Not Dashboard UID

For example, a catalog URL contains a numeric ID:

~~~text
https://grafana.com/grafana/dashboards/<dashboard-catalog-id>
~~~

That is the **Grafana.com catalog ID** used to locate the template. It is not the dashboard's UID inside target Grafana. After import, the target dashboard will have its own UID; the UID is used in dashboard URLs and internal references.

### 6.3. When Import Does Not Show a Source Picker

Not all JSON files contain data source placeholders prompting the import wizard to request mapping. The JSON might hardcode datasource UIDs, use a dashboard datasource variable, or rely on default/mixed sources. In that case:

- Complete import inside a test folder after ensuring no overwrite occurs.
- Open a panel → **Edit → Query** and inspect the actual data source.
- Check **Dashboard settings → Variables**, annotations, and links.
- If an old UID does not exist, replace it with the target data source UID and save.
- Consider mapping complete only once queries return **right-environment** data.

### 6.4. Without Internet Access to Grafana.com

Importing by URL/ID can fail if the environment cannot reach the Grafana.com catalog. When permitted, download JSON from a trusted source via organizational workflow, review its contents, and use **Upload JSON** instead of arbitrarily opening network access.

## 7. Importing from JSON File or Pasting JSON

### 7.1. Exporting from Source Instance

In current Grafana:

1. Open the source dashboard with export permissions.
2. Select **Export → Export as code**.
3. Choose the compatible model: **Classic** or **V2 Resource**.
4. When moving to another instance, check **Share dashboard with another instance** to strip source-instance-specific fields when supported.
5. **Download file** or **Copy to clipboard**.
6. Review contents before committing to a repo or sharing.

In older versions, export UI/options may have different names. **Classic JSON** is generally convenient for exchanging across versions/community; V2 Resource is the modern model for advanced layouts in newer releases—do not treat the two schemas as equivalent.

### 7.2. Importing JSON

1. Go to **Dashboards → New → Import dashboard**.
2. Choose **Upload JSON file** or paste JSON into the text box.
3. Click **Load** when prompted.
4. Change title/folder/UID if creating a separate test copy.
5. Select data source mappings if offered.
6. Click **Import**, then verify panels, variables, links, and permissions.

### 7.3. Before Importing Files from Untrusted Sources

Do not automatically trust JSON just because it parses cleanly. Review:

- Query expressions, regexes, ranges, steps, and potential series counts.
- Datasource types/UIDs and references to external sources.
- External URLs, data links, annotations, and template variables.
- Plugin IDs, HTML/content, and unapproved plugins.
- Dashboard UID/title collision risks and folder permissions.
- Sensitive information accidentally left in text panels, URLs, or query strings.

Standard import **does not grant extra backend query permissions**; however, an account holding broad permissions can inadvertently run expensive queries or hit the wrong tenant. Start in a lab/sandbox environment with a narrow time range.

## 8. Understanding Data Source Name, Type, and UID

This is the most critical part of source mapping. Grafana distinguishes **data source name**, **data source type**, and **data source UID**.

### 8.1. Three Distinct Properties

| Property | Example | Meaning |
|---|---|---|
| Name | `Prometheus Lab` | Display name users select; can be renamed |
| Type/plugin ID | `prometheus`, `loki`, `tempo` | Plugin type executing queries and configuring query editor |
| UID | `prom-lab` | Stable identifier of the data source within a Grafana org |

A newly created Prometheus data source in a target instance **does not automatically share the same UID** as the source instance's Prometheus. Two UIDs can differ even if their backend URLs point to the same server; two data sources of the same type can also point to completely different tenants or environments.

### 8.2. Easily Confused IDs

| Field / Concept | Illustrative Example | Do Not Confuse With |
|---|---|---|
| Grafana.com catalog ID | `12345` in catalog URL | Dashboard UID in target Grafana |
| Dashboard UID | `checkout-health-lab` | Data source UID |
| Dashboard database ID (Classic) | `id: 78` | Grafana.com ID, portable value |
| Data source UID | `prom-lab` | Dashboard UID |
| Panel ID | `id: 4` | Standalone dashboard/panel URL identity |
| Query `refId` | `A`, `B` | Data source or dashboard UID |

Dashboard UID identifies dashboards and forms stable links. Database ID in Classic JSON is internal to an instance; do not rely on it when migrating.

### 8.3. Classic JSON Can Reference Data Sources by Object

The JSON snippet below **illustrates only part of a panel**, not a full independently importable dashboard:

~~~json
{
  "id": 1,
  "title": "HTTP requests per second",
  "type": "timeseries",
  "datasource": {
    "type": "prometheus",
    "uid": "prom-source-old"
  },
  "targets": [
    {
      "refId": "A",
      "expr": "sum(rate(http_requests_total[5m]))"
    }
  ]
}
~~~

`prom-source-old` is a UID from source Grafana. If the target instance only has `prom-lab`, the panel may fail to find the data source. After import, edit the panel to reference `prom-lab`. Although both share type `prometheus`, Grafana is not supposed to guess which backend is production or lab.

Some older Classic dashboards store `datasource` as a name string or default reference, whereas V2 Resource dashboards have a different schema. Inspect the actual model rather than searching for a single fixed JSON key across all versions.

### 8.4. Datasource Input Placeholders in Reusable Exports

In **Classic dashboard JSON exported for sharing**, you may see `__inputs` describing sources to map and placeholders like `${DS_PROMETHEUS}` in panels.

Illustrative excerpt:

~~~json
{
  "__inputs": [
    {
      "name": "DS_PROMETHEUS",
      "label": "Prometheus",
      "type": "datasource",
      "pluginId": "prometheus",
      "pluginName": "Prometheus"
    }
  ],
  "panels": [
    {
      "id": 1,
      "title": "Requests",
      "type": "timeseries",
      "datasource": {
        "type": "prometheus",
        "uid": "${DS_PROMETHEUS}"
      },
      "targets": [
        {
          "refId": "A",
          "expr": "sum(rate(http_requests_total[5m]))"
        }
      ]
    }
  ]
}
~~~

The importer can render a **Prometheus** field to select the target Grafana source and replace placeholders. However, not all JSON files have `__inputs`, and not every reference is guaranteed to be rewritten. Always verify results in the panel editor and variables, especially on dashboards with **two data sources of the same type**.

### 8.5. Data Source Variables Differ from Import Inputs

A dashboard may define a **Data source** variable so viewers can switch between Prometheus backends after import:

~~~json
{
  "name": "datasource",
  "type": "datasource",
  "query": "prometheus"
}
~~~

The snippet above illustrates an entry in Classic model `templating.list`. This is a **runtime dashboard variable**, not `__inputs` in the import wizard. It lets users pick sources inside the dashboard, provided options/permissions are right and panel queries actually use that variable.

### 8.6. Variables Do Not Replace Datasource UIDs Everywhere

Even when panel A uses `$datasource`, panel B might hardcode `prom-source-old`; annotations or query variables may also reference another UID. Perform a **complete reference inventory**, not just checking the top-page data source dropdown.

## 9. Places to Audit Mapping After Import

A dashboard can hold data source references at multiple levels. Prioritized checklist:

| Location | Why Check | Sign of Wrong Mapping |
|---|---|---|
| **Panel query** | Executes PromQL/LogQL/TraceQL directly | Data source not found, query error, wrong tenant |
| **Panel with mixed data sources** | Each target can use a different type | One series has data, another errors |
| **Dashboard variables** | Dropdown values query via data source | Empty variable or unchanged on env switch |
| **Annotations** | Overlays deploy/events from separate source | Missing annotations or staging-only data |
| **Transformations** | Joins/reduces multiple queries | `No data` because A/B lack matching timestamps/labels |
| **Data links** | Navigates from metrics to logs/traces/dashboards | Links to old dashboard UID/trace backend |
| **Alert/rule references** | May be managed separately | Importing dashboard does not build full alerting workflow |
| **Text/descriptions/links** | May hold old URLs and source names | Note says production while viewing lab |
| **Panel plugins** | Rendering depends on plugin | Missing plugin or panel error |

### 9.1. Auditing Panel Queries by Source

Suppose a template dashboard has three panels:

| Panel | Target Data Source | Query / Check Method |
|---|---|---|
| HTTP 5xx % | Prometheus `prom-lab` | PromQL uses instrumented counter |
| Error log entries | Loki `loki-lab` | LogQL labels and time range contain logs |
| Trace search | Tempo `tempo-lab` | TraceQL or trace ID still retained |

Inspect each panel via **Edit → Query**. If a query returns data whose metadata belongs to another environment, it is still a **wrong mapping**.

### 9.2. Checking Dashboard Variables

In **Dashboard settings → Variables** (or your version's variable settings page), verify:

- Which Prometheus `job`/`instance` variables pull data from.
- Which actual labels `service`/`environment` variables depend on.
- Whether `datasource` variables include unauthorized sources.
- Whether current selections/defaults remain valid after import.
- Whether `All`, multi-value, and chained variables use compatible matchers.

Example Query variable using Grafana syntax to fetch values:

~~~text
label_values(up, job)
~~~

This is Grafana's Prometheus variable syntax/query mode, **not pure PromQL** to run in a metric panel. If `up` has a different label than `job` in your template, adjust the expression.

### 9.3. Checking Annotations

An imported dashboard may still pull annotations from an old source. When deployment markers vanish, responders can falsely conclude no deploy occurred during an incident. Check the annotation query's data source, tags/labels, and timing. Never treat annotations rendering in staging as proof for production.

### 9.4. Checking Mixed Datasources

A **Mixed** panel has multiple targets with individual datasources. Upon import, the panel-level selector may say `-- Mixed --` while individual targets A/B still point to old UIDs. Expand every target to verify.

### 9.5. Checking Expressions/Transformations

Example:

~~~text
Query A: total HTTP requests/s from Prometheus Lab
Query B: HTTP 5xx requests/s from Prometheus Lab
Expression C: 100 * B / A
Transformation: Reduce (Last non-null)
~~~

If A pulls from lab while B pulls from prod, the ratio may be mathematically valid yet **statistically meaningless**. After mapping, confirm A and B share the exact same scope and units, and check zero-denominator/No data cases.

## 10. Mapping Cannot Fix Metric or Label Differences

Data source mapping only changes **where queries are sent**. It does not translate metric names, labels, recording rules, log streams, or TraceQL attributes.

### 10.1. Prometheus: Different Metric Names

Source dashboard uses:

~~~promql
sum by (service) (
  rate(http_server_requests_seconds_count{
    service=~"$service"
  }[$__rate_interval])
)
~~~

Target environment may instrument a different metric:

~~~promql
sum by (service) (
  rate(http_requests_total{
    service=~"$service"
  }[$__rate_interval])
)
~~~

Two metric names are not automatically equivalent. Compare **request/response populations**, units, and labels before swapping queries. Do not perform blind text search-and-replace if semantics are unclear.

### 10.2. Counters, Gauges, and Histograms

| Query/Metric Pattern | What to Verify When Moving Environments |
|---|---|
| `rate(requests_total[5m])` | Does the counter have the same reset/scrape semantics? |
| `node_memory_MemAvailable_bytes` | Does Node Exporter/Linux emit this metric? |
| `histogram_quantile()` | Are `le` buckets or native histograms present? |
| `avg_over_time()` | Are gauge and calculation window appropriate? |
| Recording rule | Do rule name and labels exist in backend? |

Never “fix” a p95 panel by swapping a histogram query for average duration just to avoid No data. That **changes the measurement question** and requires reviewing title, units, and thresholds.

### 10.3. Label Names and Environment

Source has `namespace`, `app`, `cluster`; target has `k8s_namespace_name`, `service_name`, or other labels. Build a semantic mapping table and update variables/queries everywhere:

| Source (Simulated) | Target (Simulated) | What to Verify |
|---|---|---|
| `app` | `service` | Does one `app` value correspond to one `service`? |
| `env` | `environment` | Same `prod`/`staging` convention? |
| `pod` | `pod_name` | Are labels actually present on all metrics? |
| `http_status` | `status_code` | Numeric code or string; same value range? |

If two sources have different labels, even a right UID mapping will yield **No data** on query selectors.

### 10.4. Loki: Different Stream Label Names

LogQL from source:

~~~logql
{app="checkout", env="prod"} |= "error"
~~~

Target may use:

~~~logql
{service_name="checkout", environment="production"} |= "error"
~~~

This is not mere character replacement: inspect actual labels, log pipelines, tenants, time ranges, and retention. One request can generate many log lines; do not label a log count as an HTTP request error count.

### 10.5. Tempo: Resource Attributes May Differ

Example TraceQL:

~~~traceql
{
  resource.service.name = "checkout"
  && span:status = error
}
~~~

If instrumentation does not record span error status or service names differ, the query returns empty. Inspect a real trace in Tempo to verify resource/span attributes. Mapping a datasource UID does not backfill missing spans.

### 10.6. Time Range and Retention

The template dashboard defaults to Last 7 days; lab Tempo retains only 24 hours, or Loki has short retention. Opening the dashboard can show No data simply because the range holds no retained data. Test **Last 15 minutes/1 hour** and an absolute range with known events before modifying queries.

## 11. Checking Dashboard UID, Folder, and Overwrite Risks

### 11.1. Dashboard UID Must Be Unique per Organization

UID differs from title. Two dashboards with similar titles can sit in different folders, yet UIDs must not collide within a Grafana organization. During import, Grafana may prompt to resolve duplicate UIDs; **never choose overwrite without owner approval**.

| Goal | Recommended Practice |
|---|---|
| Create an independent lab copy | Different title and new UID; Lab/Imported folder |
| Move dashboard to new Grafana keeping deep links | May keep old UID if guaranteed collision-free |
| Update existing production dashboard | Review version/diff, backup, approval workflow |
| Create team-specific variant | Save as/copy with new UID, verify data sources |

### 11.2. Database ID Is Not a Migration Key

Classic JSON may contain `id` and `uid`. `id` is an instance-internal database identifier and should not be copied across environments as an identity promise. `uid` matters for URLs and references; decide whether to preserve or regenerate based on import goals.

### 11.3. Folders Control Discoverability and Permissions

Pick the right folder so users find the dashboard and permissions align. Placing a dashboard in `Training/Imported` does not restrict which data sources can be queried; check both dashboard/folder permissions and data source/backend permissions.

### 11.4. Backups and Recording Provenance

Before changing an existing dashboard:

- Export JSON or keep commits in a repo per organizational workflow.
- Record dashboard UID/title/folder and owner.
- Record source dashboard ID/URL, revision, and Grafana version.
- Save the source→target mapping table.
- Document acceptance checklists and query edits made.

In critical environments, use version control and reviews rather than overwriting production dashboards directly with unverified imports.

## 12. Plugins, Versions, and Dashboard Schemas

A template dashboard can depend on **panel plugins** outside core Grafana. When a plugin is missing or incompatible, the UI may report a missing plugin even though Prometheus/Loki/Tempo connect fine.

### 12.1. Checking Plugin Dependencies

| Component | Example | Handling |
|---|---|---|
| Core Time series/Stat/Table | Built into compatible Grafana | Verify version and options |
| Third-party panel plugin | Specialized visualization | Request approval, install compatible plugin, or swap to core panel |
| Data source plugin | Backend beyond Prometheus/Loki/Tempo | Map only when plugin supports the query type |
| Dashboard transformations | Join/reduce or calculations | Verify behavior across versions |
| Library panel refs | Shared panels on source instance | Verify refs or convert to regular panels if needed |
| Annotations/links | Link to other dashboards/URLs | Check UID, time range, permissions, external hosts |

Never install unverified plugins just to clear an error icon. Follow organizational plugin policy and source security reviews.

### 12.2. Classic, V1 Resource, and V2 Resource

Grafana currently has multiple JSON schema models:

- **Classic:** traditional dashboard format, widely used in the Grafana.com community.
- **V1 Resource:** Kubernetes-resource-style definition wrapping the Classic model in `spec`; appears in transitional versions.
- **V2 Resource:** newer format supporting advanced layouts and conditional rendering; structure differs from Classic.

When importing/exporting across versions, pick a model/format supported by both source and target. Never splice `panels`/`templating` from Classic into V2 Resource expecting a valid import. For Grafana v12.4 and earlier, provisioning docs advise choosing **Classic** for compatibility.

### 12.3. Version-Specific New Feature Behavior

In newer Grafana versions, dashboards can use layout/variable/conditional features unsupported on older versions. If import produces blank panels, broken layouts, or non-working field options:

1. Check Grafana versions/editions on source and target.
2. Inspect the exported JSON schema/model.
3. Check plugin and component versions.
4. Pick a compatible dashboard revision or convert under testing.
5. Never silently strip fields just to make JSON parse if doing so alters semantics.

### 12.4. Fixed Data Source UIDs and Portability

To make dashboards-as-code portable, data sources can be provisioned with consistent UIDs across environments **when the organization intentionally designs that mapping**. Even then, matching UIDs do not mean identical backends: a UID in prod points to prod, while the same UID in lab points to lab. Maintain clear inventories and permissions to avoid importing dashboards into the wrong environment.

## 13. Lab A: Importing an Existing Dashboard from the Catalog

### 13.1. Goal and Prerequisites

Learners import a template dashboard via **Grafana.com ID/URL**, map it to the lab's Prometheus, and prove panels pull lab metrics. Requires Grafana with dashboard creation rights, a working `prom-lab` Prometheus, compatible exporters, and either catalog access or an authorized downloaded JSON file.

### 13.2. Step 1 — Choose Dashboard

Open [Grafana Dashboards](https://grafana.com/grafana/dashboards/) and pick a template matching Prometheus and an available exporter. Read the dashboard description, data source requirements, plugin requirements, and revision/version. If the lab runs Node Exporter, choose a node monitoring template; if only app metrics exist, pick an appropriate RED dashboard.

### 13.3. Step 2 — Verify Target Prometheus

In Explore, select `prom-lab`:

~~~promql
up
~~~

If the dashboard targets Node Exporter, verify:

~~~promql
count by (job, instance) (
  node_cpu_seconds_total{mode="idle"}
)
~~~

Confirm matching series and labels. If the metric does not exist, note **missing dependency**; importing will not install exporters for you.

### 13.4. Step 3 — Import from ID/URL

1. Go to **Dashboards → New → Import dashboard**.
2. Paste the chosen template's URL or ID; click **Load**.
3. Give the title a `- Lab` suffix and select folder `Training/Imported`.
4. Pick a new UID to avoid overwrites.
5. If the wizard asks for a data source, choose `prom-lab`.
6. Click **Import**.

Do not enter a made-up catalog ID expecting it to load. Do not rename metric prefixes by guessing; check actual metric names first.

### 13.5. Step 4 — Inspect Panels

Open at least three representative panels: Stat, Time series, and a variable-dependent panel. For each panel:

- Does the query editor use `prom-lab`?
- Do queries use metrics and labels present in the lab?
- Does the data belong to the expected job/instance/environment?
- Are units, intervals, legends, and aggregations sensible?
- With `All`/multi-value variables, do queries widen scope excessively?

Use **Inspect → Data/Query** to verify when needed. Do not mark PASS simply because panels render numbers.

### 13.6. Step 5 — Test Variables and Save Results

Switch `instance`/`job` and confirm panels update properly. If dropdowns are empty, inspect the variable's data source and query. Record dashboard ID/revision, new UID, folder, data source mapping, and edited queries.

| Criterion | Expected Result |
|---|---|
| Import | New dashboard exists in lab folder |
| UID | Does not collide with existing dashboards |
| Data source | Every metric panel uses `prom-lab` |
| Variables | Dropdowns contain valid options |
| Visualization | Has data, accurate units, and legends |
| Evidence | Recorded real metric/job/instance names |

**Pass outcome:** proved at least three panels fetch data from target Prometheus and explained why import alone is insufficient to verify mapping.

## 14. Lab B: Importing Multi-Source JSON (Prometheus, Loki, Tempo)

The second lab uses a simulated checkout application dashboard to test mapping three signal types, variables, annotations, and investigation links.

### 14.1. Lab Model

~~~mermaid
flowchart TD
    A[Dashboard JSON from source Grafana] --> B[Import wizard in Lab Grafana]
    B --> C[PromQL: prom-lab]
    B --> D[LogQL: loki-lab]
    B --> E[TraceQL: tempo-lab]
    C --> F[Application dashboard]
    D --> F
    E --> F
    F --> G[Variables, annotations, data links]
    G --> H[Viewer acceptance]
~~~

### 14.2. Step 1 — Prepare Mapping

| Simulated Source UID | Type | Simulated Target UID | Verification |
|---|---|---|---|
| `prometheus-old` | `prometheus` | `prom-lab` | Explore returns lab metrics |
| `loki-old` | `loki` | `loki-lab` | LogQL returns checkout logs |
| `tempo-old` | `tempo` | `tempo-lab` | TraceQL/trace ID opens |

Look up real UIDs in data source settings rather than keeping simulated placeholders verbatim. Document tenant, environment, cluster, and permissions for each source.

### 14.3. Step 2 — Review JSON and Import

For Classic JSON, inspect common locations holding datasource references:

~~~text
dashboard uid / title / schemaVersion
__inputs (if present)
panels[*].datasource
panels[*].targets[*].datasource
templating.list[*].datasource
annotations.list[*].datasource
links, data links, plugin-specific settings
~~~

This is only a suggested list; newer schemas differ in structure. Upload JSON to **Import dashboard**, set a new UID/folder, and map each source if prompted. If no Tempo/Loki picker appears, check and fix them after import.

### 14.4. Step 3 — Check Queries per Source

Prometheus metrics, if lab has sample metrics/labels:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="lab",
    service="checkout"
  }[5m])
)
~~~

Loki logs:

~~~logql
{service_name="checkout", environment="lab"}
|= "timeout"
~~~

Tempo traces:

~~~traceql
{ resource.service.name = "checkout" }
~~~

The three queries return results only if the lab has corresponding data. The goal is verifying **data type, source, and scope**, not matching a hypothetical number.

### 14.5. Step 4 — Variables and Annotations

Verify `service`, `environment`, `instance`, and dependent variables. If source used `env` while target uses `environment`, update variable queries, panel selectors, descriptions, and links per your agreed mapping. For deploy annotations, check data source and time range.

### 14.6. Step 5 — Following the Metrics → Logs → Traces Path

Have a Viewer execute:

> From an HTTP 5xx spike, open logs or traces for the same service/environment/time. Confirm the evidence belongs to the same incident.

Verify links preserve time range/variables; Loki queries target the right tenant and labels; exemplars point to Tempo; trace IDs remain within retention. If no exemplar exists, try Explore trace search rather than concluding no trace exists.

### 14.7. Step 6 — Viewer Acceptance

| Source / Check | PASS When | Needs Fix When |
|---|---|---|
| Prometheus | Lab metrics and labels accurate | Points to prod or missing metrics |
| Loki | Logs match stream and time | Wrong tenant/label selector |
| Tempo | Traces match tenant/ID | Wrong UID/link, retention/sampling |
| Variables | All/multi-value work | Empty dropdown or wrong scope |
| Annotations | Deploy events match environment | Missing or staging events mixed in |
| Links | Preserve required context | Explore/Tempo opens wrong range |
| Viewer | Views within granted rights | Denied or requires Admin |

**Pass outcome:** all three data sources verified independently and Viewer completed at least one investigation flow without opening the query editor.

## 15. Provisioning and Git Sync: When Not to Import Manually?

UI import suits learning and experimentation. When an organization operates multiple environments/clusters, manual updates quickly cause **configuration drift**: each place carries different query, UID, or variable versions.

### 15.1. Provision Data Sources Before Dashboards

Grafana supports configuring data sources via YAML. **Illustrative** example without credentials:

~~~yaml
apiVersion: 1
datasources:
  - name: prom-lab
    type: prometheus
    uid: prom-lab
    access: proxy
    url: http://prometheus:9090
~~~

`http://prometheus:9090` assumes Grafana can reach that hostname over the network/container network. If Grafana runs in a container, `localhost` usually means the Grafana container itself, not Prometheus on the host.

UIDs can be pinned in provisioning. When dashboards reference `prom-lab`, environments provisioned with that same UID avoid manual mapping—provided UIDs are intentionally designed for the right backend and tenant.

### 15.2. Dashboard Provisioning Differs from Data Source Provisioning

- **Data source provisioning:** creates sources, UIDs, URLs, auth, and query settings.
- **Dashboard provisioning:** creates/updates dashboards and folders from external config sources outside the UI.

Dashboard provisioning **does not guarantee** data sources already exist, emit the right metrics, or allow queries. In automated pipelines, verify data source readiness and permissions before publishing dashboards.

### 15.3. UI Edits Can Be Overwritten

Per Grafana documentation, if `allowUiUpdates: true`, editing a provisioned dashboard via UI may save to the database; however, **when the provisioning source changes, Grafana overwrites the database dashboard**. If `allowUiUpdates: false`, users cannot save changes to provisioned dashboards in the UI.

Therefore:

1. Do not treat UI UID remapping on a provisioned dashboard as a permanent fix.
2. Put changes into the source file/repo via a review workflow.
3. Manage UID/folder carefully, watching for deploy conflicts.
4. Keep rollbacks and test the next import/deploy cycle.

### 15.4. Git Sync in Supported Versions

Grafana offers Git Sync/as-code workflows for dashboards in supported environments. According to the June 23, 2026 release announcement, starting in Grafana **v13.1**, importing JSON via UI into a Git Sync–provisioned folder can walk through selecting a repository path, branch, commit message, and workflow; feature availability depends on version/configuration.

Differences from standard import:

- Repository paths matter for file conflicts.
- Dashboard UID still must be unique within the organization.
- Changes may require review/merge before appearing.
- Never assume every instance has Git Sync or identical permissions.

### 15.5. Choosing Reuse Method by Goal

| Need | Suitable Method |
|---|---|
| Learning import and one-off template use | UI Import |
| Copying a dashboard within the same instance | Save as/Copy |
| Using one standard panel across dashboards | Library panel |
| Deploying dashboards to multiple clusters | Provisioning/IaC with clear UID mapping |
| Needing review, diff, and history | Repo + Git Sync/IaC |
| Migrating production dashboards | Export/import with backup, UID management, acceptance |

## 16. Security, Query Cost, and External Dashboard Governance

A dashboard JSON does not need executable code to pose risks: it can redirect viewers to untrusted URLs, leak internal details in text panels, or run very expensive queries on a large backend.

### 16.1. Pre-Import Review Checklist

1. **Source:** who published it, which revision, is it organization-approved?
2. **Plugins:** are there untrusted or incompatible third-party plugins?
3. **Queries:** are there broad wildcards/regexes, long time ranges, or high-cardinality groupings?
4. **Links:** do external URLs and dashboard UIDs lead somewhere unintended?
5. **Sensitive content:** do text panels, query strings, descriptions, or variable defaults expose tokens/PII?
6. **Mapping:** could someone accidentally pick production Prometheus for a lab dashboard?
7. **Overwrite:** do dashboard UID/title/folder collide with a running board?

### 16.2. Test with Narrow Time Ranges

Initially, test select panels over a short window like Last 15 minutes, expanding only after understanding cardinality and query cost. Do not enable tight auto-refresh immediately after importing heavy dashboards. If a query plugin is unapproved, stop at review; never install plugins just to “make it run”.

### 16.3. Access Data Within Authorized Permissions

A data source passing connection tests does not mean every Viewer should query it. Check folder/dashboard permissions, data source permissions, and backend tenant permissions. Never work around missing lab data by attaching a production data source to a training dashboard.

### 16.4. Do Not Confuse Import with External Sharing

Importing does not automatically expose a dashboard to the Internet. Yet once imported, a dashboard can be shared/snapshotted/exported per Grafana permissions and features. Before sharing, check tenants, data links, variables, retention, PII, and organizational policy.

### 16.5. Assign Owners and Versions

Record the accountable owner, dashboard source URL/ID/revision, Grafana version, source mappings, and plugin/metric dependencies. Without an owner, a community-imported dashboard can go stale while teams keep trusting it.

## 17. Pre-Production Acceptance of Imported Dashboards

Never define “PASS” merely as panels showing no error icon. Grade by **right source, right metric, right navigation, right permissions**.

### 17.1. Test Case Matrix

| ID | Test | Pass Condition |
|---|---|---|
| V1 | Dashboard UID and folder | Does not overwrite existing dashboard; right folder |
| V2 | Change time range | Panels update with accurate data |
| V3 | Select service/environment | Does not mix production/staging |
| V4 | Prometheus queries | Valid metrics, labels, and units |
| V5 | Loki queries | Logs match right stream, tenant, time |
| V6 | Tempo queries | Trace/TraceQL finds right data |
| V7 | Query variables | Dropdowns hold valid values |
| V8 | All/multi-value | Query scope and legends reflect selection |
| V9 | Annotations | Events match right source/time |
| V10 | Data links | Navigates to right dashboard/Explore/time |
| V11 | Mixed datasource A/B | Each target uses the right source |
| V12 | Missing metrics | No data explained, never coerced to 0 |
| V13 | Viewer permission | No Admin needed, no over-privileged access |
| V14 | Query performance | Does not create abnormal load |
| V15 | Plugins/layout | No missing plugins or unsupported panels |
| V16 | Security | No secrets/PII or unauthorized public links exposed |

If a dashboard has no Tempo, V6 can be marked **Not applicable** rather than PASS. If Tempo is expected yet unavailable, mark **Blocked**; never skip silently.

### 17.2. Testing Against a Known Event

Pick a real lab/historical event—for instance, a timestamp when `http_requests_total` spiked alongside a matching log sample. The dashboard must help viewers locate both within the **same time range and tenant**. This is far more meaningful than opening Last 24h and glancing at a few lines.

### 17.3. Comparing with Explore

If a panel and Explore disagree:

1. Verify identical data source UID.
2. Verify identical query/time range/timezone/step.
3. Check interpolated variables, selectors, and labels.
4. Check transformations, value mappings, and Stat reducers.
5. Check panel-level relative time/time shift overrides.

Do not assume a panel is broken just because a Stat uses Max while Explore plots a series. Still, Description/legends should accurately explain the reduction.

### 17.4. Acceptance via Viewer Task

A Viewer who did not perform the import should accomplish:

> Find the service experiencing an HTTP 5xx spike in the lab window, verify its request rate, and open related logs/traces without guidance from the importer.

If the Viewer must manually fix data sources per panel or cannot find links, the dashboard is not ready for operations.

### 17.5. Copyable Acceptance Report Template

~~~text
Dashboard title / UID / folder:
Source: Grafana.com ID/URL or JSON revision:
Grafana version:
Dashboard model: Classic / V1 / V2:
Owner:
Import date:

Source data sources -> destination:
Prometheus: __________ -> __________
Loki:       __________ -> __________
Tempo:      __________ -> __________

Metric/label dependencies:
Plugins:
Dashboard variables:
Annotations:
Drilldowns:
Viewer test role:
Known event / absolute time range:
Test cases PASS / FAIL / BLOCKED / N/A:
Changes applied:
Outstanding gaps and owners:
Acceptance sign-off:
~~~

Store reports per team workflow, not necessarily inside Grafana. Never put passwords, tokens, or raw customer data into reports.

## 18. Symptom-Based Troubleshooting

| Symptom | Common Cause | How to Check and Fix |
|---|---|---|
| Import wizard fails to load ID | Cannot reach Grafana.com, wrong ID, or network/permission restrictions | Verify URL/source; use approved downloaded JSON |
| Import reports invalid JSON | Syntax/model/schema mismatch or file not a dashboard | Check Classic/V2 format and version |
| Import asks for missing data source | Source not created or plugin missing | Create/provision right-type source, then map |
| Import does not ask to select source | JSON has no placeholders or hardcodes UIDs | Open panels/variables, check UIDs manually |
| Panel reports datasource not found | Old source UID still inside JSON | Re-select datasource on exact target and save |
| Panels still query production | Mapped wrong source/tenant or prod UID exists | Check UID, URL, tenant, and label scope |
| Only one of two Prometheus sources is right | Dashboard has two inputs of same type, incomplete mapping | Audit every target, variable, annotation, and plugin field |
| Prometheus panel No data | Metric/label/recording rule absent or wrong range | Explore, compare metric definitions and labels |
| Loki panel No data | Different stream label/tenant/retention | Check LogQL selector and time range |
| Tempo panel No data | No spans, different attrs, sampling/retention | TraceQL search, trace ID, and tenant |
| Selecting All yields empty results | Query uses `=` instead of regex for multi-value | Check interpolation and `=~` matcher |
| Variable dropdown empty | Variable uses old UID or bad query | Edit variable, datasource, query/options |
| Annotations disappeared | Annotation query points to old source | Fix datasource, filters, and scope |
| Data link opens wrong environment | Old dashboard/Tempo UID or variables dropped | Check link settings, time range, tenant |
| Missing plugin | Panel plugin uninstalled or incompatible | Check requirements, install approved plugin or swap core |
| UID collision/overwrite warning | Dashboard UID already exists | Change UID for lab copy, back up before migration |
| Cannot save dashboard | Insufficient permissions or provisioned dashboard | Check folder rights/`allowUiUpdates` and IaC source |
| UI edits revert back to old state | Provisioning/Git Sync overwrote them | Edit repo/primary managed source |
| Query timeout | `All` variable/cardinality/range too wide | Narrow selection, optimize query and interval |
| Dashboard shows numbers with wrong units | Different metric semantics or old formatter | Verify query, Unit, transforms, panel description |

### 18.1. Diagnostic Tree

~~~mermaid
flowchart TD
    A[Dashboard imported yet incorrect] --> B{Datasource error?}
    B -->|Yes| C[Check type, UID, plugin, and permissions]
    B -->|No| D{Query has data in Explore?}
    D -->|No| E[Metrics/labels, tenant, range, retention]
    D -->|Yes| F{Panel renders accurately?}
    F -->|No| G[Variables, transformations, reducer, Unit]
    F -->|Yes| H{Links and Viewer work?}
    H -->|No| I[Dashboard UID, Tempo/Loki, permissions, time range]
    H -->|Yes| J[Accept and version-manage]
~~~

### 18.2. Do Not “Fix” No Data with Fake Data

Never swap a metric for another unrelated metric just to show numbers. Never map No data to 0 if backends/selectors are missing. Never point a lab dashboard at a production data source to fill empty panels. Every substitution must prove **identical question and population** before being deemed equivalent.

## 19. Self-Check Exercises and Checklist

### Exercise A — Successful Import Yet No Data

**Scenario:** you import a Node Exporter dashboard, select the right Prometheus, and see an import success message, yet all panels are empty. Should you try switching to other Prometheus sources until numbers show up?

**Answer:** no. Use Explore to verify `up` and `node_cpu_seconds_total` on **the exact target source**. Check exporter/metric dependencies, `job`/`instance` labels, and time range. If Node Exporter is not being scraped yet, set up a valid data source rather than randomly picking another backend.

### Exercise B — Two Different UIDs

**Scenario:** two data sources are both Prometheus, sharing the display name “Metrics”, yet have different UIDs. What must be checked?

**Answer:** URL/backend, tenant, environment, and the actual UID referenced by panels/variables. Identical type and name do not prove identical data scope.

### Exercise C — No Mapping Picker

**Scenario:** after importing JSON, you were never prompted to pick Loki/Tempo. Can you conclude Grafana mapped them automatically?

**Answer:** no. The JSON may hardcode UIDs or use datasource variables/mixed sources. Open each panel target, variables, annotations, and links to check; fix and re-test via Explore.

### Exercise D — Meaning of Placeholders

**Scenario:** JSON has `__inputs` defining `DS_PROMETHEUS` and a panel uses `${DS_PROMETHEUS}`. What do these two elements do?

**Answer:** `__inputs` describes the data source input required at import time; the placeholder lets a supporting importer swap references for the target data source. Still verify after import that all refs were replaced properly.

### Exercise E — Node Exporter Template Missing Metric

**Scenario:** a dashboard queries `node_memory_MemAvailable_bytes`, which does not exist in lab Prometheus. Can you fix the dashboard with `process_resident_memory_bytes`?

**Answer:** not as a direct substitute. The first measures available memory on a Linux host; the second typically measures resident memory of a process—different population, units, and meaning. Re-examine dashboard design and valid sources.

### Exercise F — `All` Variable

**Scenario:** variable `service` has Multi-value enabled, and the query uses `service="$service"`. Selecting `All` causes No data. Likely cause?

**Answer:** multi-value/All interpolation can produce a string incompatible with exact matcher `=`. Check how Grafana escapes/interpolates and use regex matcher `=~` compatible with the query, without assuming every source/query shares identical syntax.

### Exercise G — Duplicate Dashboard UID

**Scenario:** importing a lab copy whose UID matches an existing production dashboard triggers an overwrite prompt. What do you do?

**Answer:** do not overwrite without approval. Pick a new UID, lab folder, back up, and review migration intent before touching production.

### Exercise H — Metrics Panel Right, Trace Wrong

**Scenario:** the Prometheus panel shows lab checkout; the exemplar opens production Tempo. Why does the dashboard fail acceptance?

**Answer:** data source mapping and correlation target are not in the same scope. Inspect the Prometheus exemplar destination, Tempo datasource UID/tenant, and trace ID; never treat cross-environment traces as evidence for lab metrics.

### Exercise I — Provisioned Dashboard Reverts to Old State

**Scenario:** you fixed a source UID in the UI, saved successfully, yet the next day the dashboard reverted to the old UID. Explain?

**Answer:** provisioning/Git Sync can resync definitions from files/repos. Changes must be updated in the managed source, reviewed, and redeployed rather than relying solely on UI edits.

### Exercise J — JSON from Newer Grafana to Older Grafana

**Scenario:** a dashboard was exported as V2 Resource with new layouts, and the target instance is older Grafana. What should you do?

**Answer:** check schema/version compatibility, export as Classic if the source supports it and goals allow, or upgrade/convert under testing. Never randomly delete new fields just to make JSON parse.

### Exercise K — Logs and Requests

**Scenario:** after import, a Loki panel shows 300 lines containing `ERROR`; the team renames its title to “300 failed requests”. Is this valid?

**Answer:** no. Log entries do not map 1:1 to requests. Use proper metrics for request error ratio/count, and state in the Description that LogQL counts logs.

### Exercise L — Multi-Source Verification

**Scenario:** Prometheus, Loki, and Tempo all return data, yet Prometheus is prod, Loki is staging, and Tempo is lab. Should this pass?

**Answer:** no. The system returns data, yet **correlation crosses different populations, tenants, and environments**; remap and re-verify.

### Completion Checklist

**Before Import**

- [ ] Identified which operational question the dashboard answers and selected right source/revision.
- [ ] Checked Grafana version/schema and plugin dependencies.
- [ ] Verified data sources, metric/log/trace schemas, and permissions.
- [ ] Reviewed JSON/links/queries and sensitive items if received externally.
- [ ] Selected lab folder, unique UID, avoiding overwrites.

**During / After Import**

- [ ] Know how to use Grafana.com ID/URL, upload JSON, or paste JSON.
- [ ] Distinguished Grafana.com ID, dashboard UID, data source UID, and database ID.
- [ ] Checked `__inputs`, placeholders, hardcoded UIDs, and dashboard datasource variables.
- [ ] Mapped each Prometheus/Loki/Tempo to exact target source and tenant.
- [ ] Audited panels, Mixed targets, variables, annotations, transformations, and links.
- [ ] Verified metric names/labels rather than randomly swapping sources on No data.
- [ ] Tested All/multi-value, time ranges, and missing-data states.
- [ ] Tested logs/traces drilldowns and trace IDs in the right environment.
- [ ] Had a Viewer complete the acceptance task.

**Handover**

- [ ] Recorded dashboard source, revision, owner, UID/folder, and version.
- [ ] Saved source→target mapping table and query edits.
- [ ] Recorded tests PASS/FAIL/BLOCKED/N/A.
- [ ] Moved critical dashboards into provisioning/IaC where appropriate.
- [ ] Never published dashboards or operational conclusions prior to verification.

## 20. Official References

### Grafana Dashboard Import, Export, and Schemas

- [Grafana — Import dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/import-dashboards/): JSON import flow, ID/URL, and datasource selection step.
- [Grafana — Share dashboards and panels / Export as code](https://grafana.com/docs/grafana/latest/visualizations/dashboards/share-dashboards-panels/): JSON export, sharing options for another instance.
- [Grafana — Dashboard JSON model](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/view-dashboard-json-model/): Classic, V1 Resource, and V2 Resource.
- [Grafana — Dashboard best practices](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/best-practices/): managing dashboard sprawl and purpose.

### Grafana Data Sources, Governance, and As-Code

- [Grafana — Data sources](https://grafana.com/docs/grafana/latest/datasources/): data source overview and configuration permissions.
- [Grafana — Configure the Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/): connections, Save & test, variables, and exemplars.
- [Grafana — Data source management](https://grafana.com/docs/grafana/latest/administration/data-source-management/): query permissions, management, and datasource governance.
- [Grafana — Provision Grafana](https://grafana.com/docs/grafana/latest/administration/provisioning/): fixed UIDs, datasource/dashboard provisioning, and overwrite risks.
- [Grafana — Git Sync](https://grafana.com/docs/grafana/latest/as-code/git-sync/use-git-sync/): managing resources from repositories.
- [Grafana — Git Sync import dashboards into synced folders (v13.1)](https://grafana.com/whats-new/2026-06-23-git-sync--import-dashboards-from-the-ui-to-simplify-adding-them-in-a-synced-folder/): workflow characteristics for importing into provisioned repos.

### Dashboard Query Sources

- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): expressions, labels, selectors, and time ranges.
- [Prometheus — Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate()`, `histogram_quantile()`, and measurements common in template dashboards.
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/): log stream selectors, filters, and metric queries.
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/): finding traces and spans in Tempo.

**Remember:** **importing a dashboard transfers display definitions, not data or guaranteed compatibility.** Verify dashboard source, schema, plugins, and dependencies; map **exact type, UID, tenant, and environment** for Prometheus, Loki, and Tempo; audit panels, variables, annotations, links, and transformations. Data source mapping does not translate metric names/labels automatically. A dashboard is ready only once a Viewer verifies right-scope data, right-context drilldowns, and zero overwrite or leak risk. For multi-environment deployments, manage mappings via provisioning/IaC and regression testing instead of long-term manual edits.