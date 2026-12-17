# Checking Version, Plugin, and Data Source Prerequisites for Each Drilldown

> **Chapter:** Explore and Drilldown  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Scope:** Verifying prerequisites for Metrics Drilldown, Logs Drilldown, and Traces Drilldown in Grafana when working with Prometheus, Loki, Tempo, or compatible sources. Connects Explore, dashboard panels, variables, transformations, data links, permissions, and provisioning so learners can move from anomalous signals to investigative evidence.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Distinguish **Drilldown apps**, **Explore**, **panel data links**, and **cross-datasource correlations** without treating them as one feature.
2. State the three minimum prerequisites for a Drilldown app to work: **compatible Grafana**, **usable app/plugin**, and **compliant data source with live data**.
3. Build separate verification checklists for **Metrics Drilldown**, **Logs Drilldown**, and **Traces Drilldown**, while recognizing Profiles Drilldown as an extension.
4. Locate Grafana version, plugin version, install/enable state, data source type, URL/backend details, and access permissions.
5. Distinguish **app missing from UI**, **app opens without data sources**, **data source connects without data**, and **advanced features unsupported by the backend**.
6. Smoke-test basic capability using PromQL, LogQL, and TraceQL in Explore before evaluating Drilldown UI behavior.
7. Document verification outcomes with clear evidence without guessing minimum version numbers across all releases.

**Central question:** “Which Grafana version, which app, which data source, and what evidence prove this Drilldown feature actually works in the current environment?”

## 2. Distinguishing four concepts before testing

The word “drilldown” is used both for **the action of drilling into data** and for **dedicated apps** in the Grafana ecosystem. Clarify which capability the user expects.

| Concept | Primary function | Notable dependencies | Example |
|---|---|---|---|
| **Explore** | Write, run, and inspect queries against a data source | Configured data source and query permissions | Run PromQL, LogQL, or TraceQL |
| **Drilldown app** | Dedicated signal-specific investigation UI | Grafana version, app/plugin, compatible data source, and data | Metrics Drilldown, Logs Drilldown, Traces Drilldown |
| **Panel data link / dashboard link** | Jump from a panel or table row to a dashboard, Explore, or contextual URL | Link config, variables, time range, target permissions | From an error panel, open Explore Loki with service and window |
| **Correlation / signal linking** | Connect metrics, logs, and traces via labels, metadata, trace IDs, or built-in mechanisms | Consistent instrumentation, data sources, and configured links | Open a Tempo trace from a log line carrying `trace_id` |

**Having Explore does not imply having Drilldown apps.** A Grafana instance may query Prometheus, Loki, and Tempo in Explore without dedicated Drilldown UIs installed. Conversely, a Drilldown app may appear in the menu yet fail to show data due to missing data sources or missing telemetry.

**Having data links does not require Drilldown apps.** Dashboard authors can configure data links pointing to Explore or another dashboard without installing Drilldown apps.

### 2.1. Diagram of investigation paths

~~~mermaid
flowchart TD
    A["Dashboard: 5xx rising"] --> B["Inspect panel and query"]
    B --> C["Explore Prometheus"]
    B --> D["Metrics Drilldown if available"]
    C --> E["Narrow time, service, region"]
    D --> E
    E --> F["Explore Loki or Logs Drilldown"]
    F --> G{"Log has valid trace_id?"}
    G -->|Yes| H["Explore Tempo or Traces Drilldown"]
    G -->|No| I["Search by service, time, and error clues"]
    H --> J["Cross-check spans, dependencies, and hypotheses"]
    I --> J
~~~

Each transition can happen manually or via configured data links/correlations. Never assume a single Drilldown app automatically wires up all links across all three signals.

## 3. Prerequisite matrix for each Drilldown

Use this as a starting checklist map. **App names, packaging, and compatibility matrices can shift across releases**, so always check the version details of the **exact installed plugin** and its corresponding release notes.

| Drilldown | Signal | Typical data source required | Version/plugin condition | Minimum smoke test |
|---|---|---|---|---|
| **Metrics Drilldown** | Metrics | Prometheus or compatible backend supported by the app version | Grafana compatible with Metrics Drilldown version; app installed/provided and enabled | Select metrics data source, find metric/labels, retrieve populated series |
| **Logs Drilldown** | Logs | Loki data source and Loki backend supporting APIs used by the app | Grafana compatible with Logs Drilldown version; app usable | Select Loki, inspect log streams over a populated window |
| **Traces Drilldown** | Traces | Tempo data source with searchable trace data | Grafana compatible with Traces Drilldown version; app works with Tempo backend | Select Tempo, search traces by service/time or open a known trace ID |
| **Profiles Drilldown** *(extension)* | Continuous profiles | Pyroscope or supported profiling source | Compatible Grafana and Profiles Drilldown plugin | Select profiling data source and locate ingested profiles |

**Core module scope:** metrics, logs, and traces with Prometheus, Loki, and Tempo. Profiles Drilldown is noted so learners do not assume every “Drilldown” app runs on those three data sources. You do not need Pyroscope installed to complete metrics–logs–traces lessons.

### 3.1. Three layers to verify independently

**Layer 1 — Grafana:** Which version/build are server and frontend running? What minimum Grafana version does the app require? Do Cloud, OSS, Enterprise, or managed policies restrict plugin installation or features?

**Layer 2 — App/plugin:** Is the app installed or bundled, enabled if required, loaded cleanly by Grafana, and accessible to the current account? Check both **plugin ID** and **plugin version** in administration settings, not just the menu label.

**Layer 3 — Data source/backend:** Does a data source of the right type exist with valid URL/auth, API support for the app's queries, sufficient permissions, and real data? Advanced modes often need newer backend capabilities than basic queries.

Passing one layer does not prove the other two pass.

## 4. Verifying versions without guessing numbers

There is no single “from Grafana version X all Drilldowns work” number valid permanently across all environments. Features may ship as app plugins, become built-in in a release, be enabled by Cloud policy, or change prerequisites in newer releases.

### 4.1. Gathering actual versions

With appropriate permissions:

1. Identify **Grafana version/build** via admin UI, system info, or official environment channels.
2. Open **Plugins / Apps** management in Grafana; exact naming and paths depend on version.
3. Locate **Metrics Drilldown**, **Logs Drilldown**, and **Traces Drilldown** individually.
4. Record **plugin ID**, **plugin version**, install/enable state, and any plugin load errors.
5. Check **compatibility / minimum Grafana version** for that exact plugin version and your target release. In managed environments, verify org-level availability and update policies.
6. Check actual backend types and versions—Prometheus, Loki, Tempo—plus required API capabilities.
7. If a plugin or backend feature is **preview/experimental**, review feature flags, configuration, or permissions documented for that version.

**Do not upgrade a plugin simply because an Update button appears** without checking Grafana/backend compatibility and testing procedures. In team setups, test on staging/lab first.

### 4.2. Read-only check for a lab Grafana instance

In a lab running Grafana locally on port 3000, a commonly useful endpoint is:

~~~powershell
curl.exe -fsS http://localhost:3000/api/health
~~~

Exact health/version fields vary by version and configuration; the endpoint may require valid access or be restricted externally. This is **one piece of evidence**, not a substitute for inspecting installed plugins or backend versions.

On deployments behind HTTPS, SSO, or a reverse proxy, use the approved internal URL and authorized access method. **Never embed real access tokens in public docs, screenshots, or shared commands.**

### 4.3. Reading plugin metadata

When opening a plugin page or manifest, prioritize recording:

| Attribute | Why it matters |
|---|---|
| **Display name + plugin ID** | Avoids confusing a Drilldown app with a data source plugin or similarly named plugin |
| **Plugin version** | Identifies the exact running release |
| **Grafana version requirement** | Confirms the plugin can load on current Grafana |
| **Dependencies / required data sources** | Identifies required source types and dependent plugins |
| **Installation/enable state** | Separates “exists in catalog” from “ready to use” |
| **Release notes / feature requirements** | Some views require stricter prerequisites than basic browsing |
| **Permissions / app visibility** | Features may be hidden due to role, organization, or configuration |

If permissions block viewing plugin details, record **UNKNOWN — administrator confirmation required**. Never guess that a plugin is missing.

## 5. Checking Metrics Drilldown

Metrics Drilldown explores metrics by browsing metric names, labels, and time-series variations. In this module, it typically pairs with **Prometheus** or a Prometheus-compatible backend supported by the app version.

### 5.1. Minimum prerequisites

| Condition | How to verify | If missing |
|---|---|---|
| Compatible Grafana version | Compare plugin and Grafana versions | App may fail to load or lack support |
| Metrics Drilldown installed/available | Check Plugins/Apps, menu, plugin ID | No dedicated Drilldown UI |
| App active and account authorized | Open app, pick data source | App may be hidden or report permission denied |
| Metrics data source type supported | Check type and selectable sources inside app | App omits the data source even if Explore queries it |
| Backend supports needed APIs | Test metric discovery, labels, queries | Cannot list/explore metrics even if simple queries run |
| Metrics exist in selected window | Explore with same data source/time range | Lists or charts appear empty |

**Note on compatible sources:** A backend supporting PromQL syntax does not automatically implement **all metric discovery, label, or metadata APIs** used by Metrics Drilldown. Verify directly against the data source selected in the app, rather than relying solely on its Prometheus type.

### 5.2. Test in Explore first

If Prometheus scrapes itself, query:

~~~promql
up{job="prometheus"}
~~~

If that job label does not exist, run:

~~~promql
up
~~~

Verify **time range**, series labels, recent samples, and data source permissions. `up=1` only proves one target scraped cleanly—not that all application services are healthy.

To test discovery and service filtering for checkout, assuming a counter exists:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="lab"}[5m])
)
~~~

Metric and label names here are **illustrative**. In real environments, pick emitted metric/label names. If Explore runs fine yet Metrics Drilldown fails to locate the metric, check **selected data source in the app**, time range, metadata APIs, filters, and backend/plugin versions in order.

### 5.3. Metrics Drilldown functional test

1. Open Metrics Drilldown from where it is installed in Grafana.
2. Pick the **exact data source** tested in Explore.
3. Choose a time range guaranteed to hold metrics.
4. Search for an existing metric name, e.g., **up** if present.
5. Verify filtering by existing labels such as job or service.
6. Open the time series and compare with Explore using the **exact same data source, query/filter, time range, and unit**.
7. If the app navigates to dashboards or Explore, check what context is preserved.

**Basic pass:** can open the app, choose the source, find a metric, and view accurate data from that source.

**Not yet proof of every feature:** advanced analysis or navigation may require metadata, exemplars, recording rules, or extra backend APIs; only mark passed after testing each required capability.

## 6. Checking Logs Drilldown

Logs Drilldown offers a dedicated UI for exploring logs. Within this module, the primary source is **Loki**. Certain app versions offer pattern, volume, field, or label analytics depending on backend support; do not treat those as guaranteed across every deployment.

### 6.1. Prerequisites and evidence

| Condition | Check | Limitations to remember |
|---|---|---|
| Compatible Grafana/plugin version | Plugin info + release requirements | App may not appear on older versions |
| Logs Drilldown installed/active | Plugins/Apps and live UI | Hidden menu does not prove uninstalled |
| Supported Loki data source | Data source type/URL/organization | Log data sources from other systems are not automatically supported by Logs Drilldown |
| Loki query API works | Explore runs LogQL cleanly | Health checks alone do not prove logs exist |
| Log streams hold data | Select populated time range and real labels | Empty results can stem from filters, retention, or ingestion |
| Advanced analytics features | Test each feature against live Loki | May depend on backend version, index/metadata, or query features |

### 6.2. Simple LogQL smoke test

Assuming log streams carry labels **service_name** and **env**:

~~~logql
{service_name="checkout", env="lab"}
~~~

If log bodies are JSON with a **level** field:

~~~logql
{service_name="checkout", env="lab"}
| json
| level="error"
~~~

These labels/fields are illustrative; verify your system's log schema. Run the query without the `level` filter first to avoid confusing **no logs** with **over-filtering**.

In Explore, check timestamps, stream labels, returned line count, and query limits. Then open Logs Drilldown, pick the same Loki data source and time range, and locate the same service and log entries.

### 6.3. Checking volume, patterns, and fields

If Logs Drilldown provides volume, patterns, or fields views:

- **Volume:** may use log aggregations to plot volume over time; distinguish **log entries** from **failed requests**.
- **Patterns:** log-template grouping may rely on Loki APIs/capabilities matching the app version.
- **Fields:** depends on data parsed/stored as labels, structured metadata, or body fields. Not every log is well-formed JSON.
- **Limits:** backends enforce max lines, time/scan caps, or timeouts. “Only seeing 1,000 lines” does not prove only 1,000 lines exist.

When advanced views are missing or erroring, test **app version, Loki backend, and API capability** separately instead of declaring Logs Drilldown completely broken.

### 6.4. Testing trace lookup to Tempo

A log containing **trace_id** only links to Tempo if:

1. The app actually emits a valid trace ID matching an ingested trace.
2. Loki/Explore extracts that field.
3. Grafana has a Tempo data source and matching link/correlation configured.
4. The viewer has permission to open the trace data source.
5. The trace remains within retention and was kept by sampling.

Even if these are missing, Logs Drilldown can still investigate logs independently. **Failing to jump to a trace from a log does not mean basic log reading is broken.**

## 7. Checking Traces Drilldown

Traces Drilldown lets you explore traces/spans by service, status, latency, and available query attributes. Within this module, the primary backend is **Tempo** via Grafana's supported data source.

### 7.1. Three conditions to keep separate

**Basic trace lookup:** requires a queryable Tempo data source, ingested trace data, accurate time range, and compatible query/attributes.

**Deep attribute investigation:** requires instrumentation emitting attributes like **service.name**, span name, status, and duration; without them, breakdown capability is limited.

**Trace-metric charts or analytics (if supported by the app):** may require TraceQL metrics, compatible backend query APIs, or external generators like metrics-generator. **Never treat advanced metric prerequisites as required simply to open a trace by ID.**

### 7.2. Testing Tempo in Explore

If you already know an ingested trace ID, look up **that exact trace ID** first. It cleanly tests source connectivity and permissions.

Use TraceQL to search traces by resource service name:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Or filter traces slower than 500 milliseconds, if your Tempo version supports that syntax:

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Results depend on live data and query window. Verify:

- Can trace ID, start time, duration, and span tree open?
- Does **resource.service.name** actually exist, or does instrumentation use a different schema?
- Do Tempo's query/search endpoints support what your Traces Drilldown version expects?
- Were traces dropped by sampling/retention, search limits, or overly tight queries?

### 7.3. Checking Traces Drilldown

1. Confirm the app appears in Plugins/Apps and is compatible with Grafana.
2. Open the app and pick the **Tempo data source** verified in Explore.
3. Select the same time range holding confirmed traces.
4. Search by known service or attribute.
5. Open a specific trace and compare trace ID and span tree against Explore.
6. If latency/errors/service-operation views exist, check whether data populates and the backend supports them.
7. If log navigation exists, test linking via trace ID, Loki data source, and permissions.

**Traces Drilldown does not generate spans on its own.** Applications must be instrumented and export via OpenTelemetry SDK/Collector or supported ingestion paths. Tempo being ready only indicates the service is up; it does not prove application traces exist.

## 8. Profiles Drilldown: know the prerequisites and keep scope clear

Some Grafana deployments also include **Profiles Drilldown**, typically paired with **Pyroscope** and profiling data.

| Question | Check |
|---|---|
| Is this module focused on profiles? | This module focuses on metrics, logs, and traces; profiles are an extension |
| Is the app installed and compatible with Grafana? | Plugins/Apps + version/requirements |
| Is a supported profiling data source present? | Check Pyroscope/compatible source |
| Are real profiles ingested? | Test query or profiling UI over a populated window |
| What if Profiles Drilldown is missing? | Does not block validating the three core apps |

Never treat Tempo as a profiling data source just because both relate to performance. **Traces** describe per-request spans; **profiles** describe resource allocation or runtime behavior via sampled stacks.

## 9. Checking permissions: app visible yet no data source selectable

Grafana permissions operate across multiple layers: organization, role, folder/dashboard, data source, plugin, and edition-specific policies.

| Symptom | Check |
|---|---|
| User A sees Drilldown, User B does not | Account, organization, app visibility, role, and permissions |
| App opens, but data source dropdown is empty | Supported data source type, current org, query permissions, or app config |
| Data source exists, yet queries return 403 | Data source auth/authorization, folder/tenant permissions, or access control rules |
| Query works as Admin, fails as Viewer | RBAC/permissions, data source permissions, and tenant rules |
| Drilldown works, yet link to Tempo fails | Tempo permissions, link URL/UID, `trace_id`, or time range |
| No permission to install plugins | Org policy; requires an admin via approved change procedures |

**Never fix permission issues by making every learner an Admin.** Separate data viewing/querying permissions from plugin administration permissions. When blocked by permissions, record **BLOCKED_BY_PERMISSION** and report concrete evidence to an administrator.

Logs and traces can contain sensitive fields. Never copy tokens, passwords, sensitive payloads, or queries holding secrets into lab reports.

## 10. Assessing in four levels instead of binary “yes/no”

Drilldown functionality can work partially. Grading verification across four levels targets fixes at the right layer:

| Level | Passing condition | Example |
|---|---|---|
| **L0 — App available** | App is installed/enabled and opens for the active account | Logs Drilldown menu opens the page |
| **L1 — Source selectable** | App sees compatible data source and basic API responds | Loki data source selected with no connection errors |
| **L2 — Data explorable** | Known metrics/logs/traces appear in the right window | Logs Drilldown shows checkout log lines |
| **L3 — Deep drill and links work** | Needed filters, breakdowns, advanced views, and navigation work | Jump from log line to matching trace and back to error context |

**Passing L2 does not automatically guarantee L3.** Cross-signal navigation across metrics–logs–traces also requires correlations/data links, consistent labels, trace IDs, aligned time ranges, and permissions. For log-only workflows, L2 may suffice; for multi-signal incident response, verify L3.

### 10.1. Status tags to use

| Status | When to use |
|---|---|
| **PASS** | Directly tested against conditions and observed expected output |
| **FAIL** | Tested with evidence showing the condition was not met |
| **BLOCKED** | Lacks permissions, environment denies access, or dependency is unready |
| **NOT_APPLICABLE** | Condition is unneeded for the current lesson or evaluated feature |
| **UNKNOWN** | Insufficient evidence; further verification needed |

Never mark PASS merely because an app exists in the catalog. Never mark FAIL for missing logs before confirming logs were actually ingested in that time range.

## 11. End-to-end verification workflow for each Drilldown

A repeatable workflow for any environment:

~~~mermaid
flowchart TD
    A["Record Grafana version and current role"] --> B{"Drilldown app compatible, installed, and enabled?"}
    B -->|No| C["Identify missing version/plugin/enable/permission"]
    B -->|Yes| D{"Compatible data source selectable?"}
    D -->|No| E["Check plugin type, org, permissions, and source config"]
    D -->|Yes| F{"Basic Explore query returns data?"}
    F -->|No| G["Check endpoint, time range, ingestion, labels, backend"]
    F -->|Yes| H{"Drilldown explores matching data?"}
    H -->|No| I["Check plugin/backend compatibility and API features"]
    H -->|Yes| J["Test needed filters, breakdowns, and data links"]
    J --> K["Save evidence + L0-L3 level"]
~~~

### 11.1. Ordered preflight

**A. Confirm environment**

Record Grafana URL, edition/deployment type if known, version/build, active organization, and user role. In Grafana Cloud or managed services, note restrictions on installing plugins or adding data sources.

**B. Inspect plugins**

Track each Drilldown app on its own row: display name, ID, version, installed/enabled state, minimum Grafana requirement for that version, and account accessibility.

**C. Inspect data sources**

Confirm type is Prometheus/Loki/Tempo or officially compatible with the app version, plus endpoint URL, auth, query status, and UID. A data source named “Production” is not proof it points to production.

**D. Inspect data in Explore**

Pick the verified data source. Run a query with real samples over a time range guaranteed to hold data. Separate **No data**, backend errors, permission denied, and uninstrumented targets.

**E. Inspect Drilldown**

Select the exact same data source and window; test finding metrics/labels, log streams, or traces. If output differs from Explore, record exact actions, queries/filters, timestamps, and responses.

**F. Inspect links**

When multi-signal investigation is required, test panel-to-Explore data links, log-to-Tempo `trace_id` jumps, and reverse links if configured. Do not treat one 404 link as an entire data source outage.

## 12. Practical verification sheet per app

Use this template in lab reports or rollout checklists. Gather actual values from the live environment.

| Field | Metrics Drilldown | Logs Drilldown | Traces Drilldown |
|---|---|---|---|
| Grafana version | Record actual version | Same Grafana | Same Grafana |
| App/plugin ID & version | From Plugins | From Plugins | From Plugins |
| App compatible with Grafana? | PASS/FAIL/UNKNOWN | PASS/FAIL/UNKNOWN | PASS/FAIL/UNKNOWN |
| App installed/enabled? | PASS/FAIL/UNKNOWN | PASS/FAIL/UNKNOWN | PASS/FAIL/UNKNOWN |
| Account authorized to open? | PASS/BLOCKED | PASS/BLOCKED | PASS/BLOCKED |
| Data source name & UID | Prometheus / real UID | Loki / real UID | Tempo / real UID |
| Backend version/capability | Query/metric metadata | LogQL/patterns/fields per feature | TraceQL/search/metrics per feature |
| Explore query used | Specific PromQL | Specific LogQL | Specific TraceQL/trace ID |
| Time range | Record tested window | Record tested window | Record tested window |
| Explore result | Series or error | Logs or error | Traces or error |
| Drilldown result | Metrics/labels populated? | Logs/filters populated? | Traces/spans populated? |
| Advanced links | If required | Opens trace? | Opens logs? |
| Achieved level | L0/L1/L2/L3 | L0/L1/L2/L3 | L0/L1/L2/L3 |
| Remaining limitations | Specify clearly | Specify clearly | Specify clearly |

**Evidence required:** screenshots or navigation notes, plugin versions, data source UIDs, query windows, queries/results, and exact errors (sensitive details redacted). Never submit a menu screenshot alone as proof that data works.

## 13. Practice lab: checking all three apps with a checkout service

### 13.1. Input conditions

Suppose the lab has:

- Working Grafana, with learners granted needed view or query permissions.
- Prometheus scraping itself; demo checkout request metrics may also exist.
- Loki and Tempo data sources configured or available to be provisioned by an admin.
- Real apps or fixtures sending logs/traces into Loki/Tempo if testing live logs/traces.
- Drilldown apps may be preinstalled, absent, or restricted in the environment; **verifying that status is part of the lab**.

**Do not assume** every app is ready. Lab grading accepts BLOCKED/NOT_APPLICABLE when backed by clear evidence and missing prerequisites.

### 13.2. Step 1 — Build an inventory

Open plugin/app management in Grafana with your current permissions. Record:

- Grafana version.
- Metrics, Logs, and Traces Drilldown: present/absent, plugin ID, plugin version, and status.
- Existing Prometheus/Loki/Tempo data sources: UID, type, and URL/backend details if viewable.
- Your role and any admin or query restrictions.

If permissions prevent viewing versions/plugins, mark **UNKNOWN/BLOCKED** and ask an administrator via approved channels. Never escalate privileges just to complete a lesson.

### 13.3. Step 2 — Test Metrics Drilldown

In Explore, run:

~~~promql
up
~~~

If series appear, pick a real existing job and note the time range. Open Metrics Drilldown, select the same data source, and search for **up**; check job/instance labels, chart, and time range.

If Metrics Drilldown is absent from the menu, record **L0 not reached** with the verified cause: missing app, disabled, version mismatch, or permissions. **Do not conclude Prometheus is broken** when Explore queries work fine.

### 13.4. Step 3 — Test Logs Drilldown

In Explore Loki, pick a stream with real logs. If your system has illustrative labels:

~~~logql
{service_name="checkout", env="lab"}
~~~

Select a time range covering a known log entry. Then open Logs Drilldown on the same data source, find that stream/service, and compare timestamps/log lines. If volume/pattern/field analytics exist, check backend support and outputs separately.

If Loki queries succeed yet Logs Drilldown misses the logs, verify **selected data source, labels, filters, and time range** before blaming the plugin.

### 13.5. Step 4 — Test Traces Drilldown

In Explore Tempo, open a known trace ID from your app/fixture; if searching, try:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Choose a time range containing traces. Open Traces Drilldown, select the same Tempo data source, and check whether traces, spans, durations, and service details load.

If Tempo opens a trace by ID yet Drilldown fails to load advanced analytics, check Traces Drilldown/Tempo versions and TraceQL/search/metrics support. **Do not assume a trace ID does not exist** simply because a secondary chart is blank.

### 13.6. Step 5 — Test signal correlations

If the lab includes a checkout dashboard, try:

1. From a 5xx metrics panel, jump to the error window in Explore or Drilldown, keeping **time range, service, and environment**.
2. Open logs in the same window to read error messages.
3. If logs contain **trace_id** and Tempo ingested the trace, follow the link/correlation to open spans.
4. Note what carried over automatically and what required manual selection.
5. Verify target permissions when crossing data sources.

If correlations are not configured, trace lookup can still be done manually; record **L2 passed, L3 not met** per lab criteria instead of reporting all of Drilldown broken.

### 13.7. Acceptance criteria

The lab passes when learners can explain, for each app:

- Which Grafana version and plugin version were checked.
- Which data source was selected and what query types/data the backend holds.
- Whether **Explore** and **Drilldown** outputs match over the same time range.
- Which capabilities are missing due to version/plugin, permissions, backend support, or telemetry.
- If a dependency is missing, the exact layer to fix and who owns it.
- How “no data” was distinguished from “feature unsupported.”

**Do not install extra apps during verification** if lab permissions or scope prohibit it; accurately verifying conditions and explaining gaps is what counts.

## 14. Diagnosing symptoms by layer

| Symptom | First layer to check | How to isolate |
|---|---|---|
| Missing Metrics Drilldown menu | Grafana/plugin/permissions | Check catalog, installed/enabled state, version requirement, org/role |
| Opening Logs Drilldown throws plugin error | Plugin/Grafana compatibility | Capture UI/plugin error, check plugin version and Grafana version |
| App opens but lists no data sources | Data source compatibility/permissions | Check type/UID, org, permissions, plugin-supported source types |
| Prometheus Explore works, Metrics Drilldown finds no metrics | Metadata API/plugin filters | Same data source/time range; check metric discovery/labels |
| Logs Drilldown empty, Loki Explore also empty | Ingestion/retention/filter/time | Verify real log stream, timestamps, agent, and query |
| Loki Explore has logs, Drilldown shows none | Filters/labels/query mode/plugin capability | Compare data source, labels, time range, advanced features |
| Tempo has trace ID, Traces Drilldown shows no results | TraceQL search/attributes/plugin version | Test trace ID, search by service/time, check search API |
| Traces Drilldown opens spans, advanced charts empty | Backend feature/telemetry | Check TraceQL metrics and required dependencies |
| Logs have `trace_id`, link won't open Tempo | Correlation/data link/permissions | Verify ID, data source UID, URL, permissions, and retention |
| Works for Admin, fails for Viewer | Permissions/RBAC/organization | Compare exact same data source, app, and role |
| Breaks after plugin upgrade | Version compatibility/caching/config | Check release notes, version requirements, logs, rollback plan |
| App runs slow over 30-day range | Query range/backend limits | Narrow range, reduce labels, check query cost, timeout, retention |

**Diagnostic principle:** state one hypothesis per layer and pick a test that can eliminate it. Never “fix” things by changing versions, data sources, and permissions all at once, or you will not know what mattered.

## 15. Scenario: Grafana queries Loki fine, yet Logs Drilldown is missing

A team successfully provisioned a Loki data source. In Explore, checkout logs appear, yet learners cannot find the Logs Drilldown app.

**Known facts:**

- Loki data source works for LogQL queries in Explore.
- Real logs exist in the tested window.
- There is no evidence yet on whether Logs Drilldown is installed, enabled, compatible, or permitted for the account.

**Proper workflow:**

1. Check **Grafana version/build** and deployment model (Cloud or self-hosted).
2. Search for **Logs Drilldown** in installed or available plugins/apps.
3. Compare **plugin version** with Grafana compatibility requirements.
4. Check whether the app is enabled and accessible to the user's role/organization.
5. Once located, open the app and choose the **exact Loki data source** verified in Explore.
6. If the basic UI works, test volume/patterns/fields separately against backend capabilities; do not treat those as prerequisites for basic log querying.

**Valid conclusion:** “Loki querying in Explore works; Logs Drilldown status is unverified due to missing plugin/permission details.” Never conclude “Loki is broken” or “Grafana does not support logs” from a missing menu entry.

### 15.1. Follow-up scenario: app opens yet checkout logs are missing

Now the app renders. Next check time range, stream labels, data source UID, query filters, tenant permissions, retention, and active ingestion. If Explore Loki shows logs over the exact same time window while the app shows none, check differences in **UI filters, backend APIs, or plugin compatibility**.

A plugin version update may fix a confirmed incompatibility, provided it is backed by release notes and testing—never as the knee-jerk first step for empty logs.

## 16. When to upgrade vs. continue using Explore?

### 16.1. Base upgrade decisions on specific capabilities

Upgrade or install a plugin when:

1. A required feature truly does not exist in the current version.
2. A compatible release is confirmed by official plugin documentation.
3. Data sources and backends support the needed APIs.
4. The team has deployment, testing, and rollback authorization/processes.
5. Post-change validation exists covering app load, data sources, queries, links, and permissions.

When handling an active incident, **Explore with direct queries** can carry the investigation while waiting for environment updates. Note that dedicated Drilldown UIs are unavailable without halting evidence-based troubleshooting.

### 16.2. Do not upgrade backends to mask config mistakes

Examples:

- Loki has logs and LogQL works, yet Logs Drilldown points to the wrong data source: fix source selection first.
- Tempo has no traces because SDKs never exported spans: upgrading plugins will not invent traces.
- Viewer is denied access to a data source: version bumps cannot replace proper RBAC grants.
- Metrics Drilldown lacks expected labels because instrumentation omits them: upgrading Grafana will not emit uncollected labels.

Effective maintenance identifies **which prerequisite is missing**, fixes it at the right layer, and re-verifies.

## 17. Common mistakes

| Mistake | Why it is wrong | Right approach |
|---|---|---|
| “Grafana has Explore, so all Drilldowns exist” | Drilldown apps have separate version/install prerequisites | Check each app |
| “Latest Grafana is always enough” | Plugins/backends still enforce compatibility and permissions | Verify all three layers |
| “Plugin is in catalog means it's enabled” | Catalog listing differs from installed/enabled state | Check Plugins/Apps and test opening the app |
| “Any Prometheus-API source runs Metrics Drilldown” | Some metadata/discovery APIs may be incomplete | Test against the specific backend |
| “Loki data source healthy means Logs Drilldown has data” | Health check does not prove logs exist | Query a log stream with real timestamps |
| “Tempo ready means traces exist” | Requires SDK/Collector ingestion and matching sampling | Look up a known trace ID |
| “No Traces Drilldown means traces can't be read” | Explore Tempo reads traces independently | Use Explore when plugins are absent |
| “Metrics Drilldown correlates logs/traces automatically” | Requires links/correlations, labels, trace IDs | Test L3 independently |
| “Missing app always means old Grafana” | Could be permissions or disabled/uninstalled state | Collect real versions and status |
| “Missing patterns/TraceQL metrics means entire app is broken” | Advanced features carry separate dependencies | Separate L0–L3 and test features individually |
| “Testing as Admin is sufficient” | Viewers may lack query permissions | Test with the target user role |
| “No data is a plugin bug” | Could be wrong time range, labels, or retention | Cross-check query in Explore |
| “Update every plugin to fix a broken link” | Link may have wrong UID, trace ID, or time range | Diagnose the link first |
| “One error log line proves a service outage” | Logs do not directly equal request failures | Cross-check metrics/traffic and traces |

## 18. Self-assessment exercises

### Exercise A — Classify the missing layer

For each scenario, identify **Grafana**, **plugin**, **datasource/backend**, **data**, **permissions**, or **linking** as the first layer to inspect:

1. Grafana Explore PromQL returns data, yet Metrics Drilldown does not appear.
2. Logs Drilldown opens and selects Loki, yet checkout logs are empty.
3. Tempo Explore opens a trace ID cleanly; Traces Drilldown reports an aggregation feature unavailable.
4. Logs contain `trace_id`, yet clicking the link fails to open Tempo.
5. Admin sees Traces Drilldown; Viewer does not.
6. Metrics Drilldown finds a metric, yet shows no helpful descriptions/metadata.

**Hints:** (1) plugin/Grafana/permissions; (2) data/filters/time range; (3) advanced feature/plugin/backend; (4) data link/correlation/UID/permissions; (5) permissions; (6) metadata API/instrumentation/compatibility.

### Exercise B — Build a compatibility matrix

Suppose a lab runs Grafana version G, Metrics plugin M, Logs plugin L, Traces plugin T, and backends Prometheus/P, Loki/K, Tempo/Q. Exact version numbers are unknown.

Build a table:

| Question | Verification source | Status before evidence |
|---|---|---|
| Does M support G? | Compatibility matrix for exact plugin version M | UNKNOWN |
| Does L support K's APIs? | App capability/release notes and live test against K | UNKNOWN |
| Does T find traces from Q? | Explore + Traces Drilldown over identical time range | UNKNOWN |
| Is the data source queryable? | Test with the learner role | UNKNOWN |
| Do L3 correlations work? | Test real trace ID/link | UNKNOWN |

**Goal:** Never invent minimum version numbers. Every PASS must rest on live environment checks, version-matched documentation, or recorded tests.

### Exercise C — Lab workflow when an app is missing

An environment has Prometheus, Loki, and Tempo in Explore, yet **lacks Logs Drilldown**.

Design a workflow to still investigate a checkout incident: use Prometheus to pinpoint error timing, Loki Explore to find logs in that window, and trace ID/Tempo Explore to inspect spans. Alongside that, list prerequisites an admin must verify to enable Logs Drilldown: Grafana version, app/plugin, compatibility, permissions, and Loki backend.

### Exercise D — Investigating empty logs/traces

Logs Drilldown passes L1 yet fails L2; Traces Drilldown likewise selects Tempo yet finds no traces.

For each side, propose three ordered checks. Never conclude “plugin broken” before verifying **time range**, **data source**, **labels/attributes**, **ingestion**, and **retention/sampling**.

### Exercise E — Verifying log-to-trace correlation

A checkout log carries field **trace_id**. Learners want clicking the log to open the matching trace.

List prerequisites and evidence: valid trace ID format, trace actually ingested by Tempo, valid Tempo data source UID, LogQL extracting the field, configured Grafana data link/correlation, sufficient time range and query permissions, and trace within retention.

**Passing criterion:** Clearly separate “Logs Drilldown can read logs” from “can correlate to traces”; both require independent verification.

## 19. Operational checklist

- [ ] Identified clearly whether the target is a **Drilldown app**, Explore, or panel data link.
- [ ] Recorded Grafana edition/deployment, version/build, and active organization.
- [ ] Each app has plugin ID, plugin version, installed/enabled state, and compatibility notes.
- [ ] Checked minimum Grafana requirement for the exact running plugin version.
- [ ] Verified account permissions to open the app and query data sources.
- [ ] Metrics Drilldown selects a compatible Prometheus source and locates a known metric.
- [ ] Logs Drilldown selects Loki and finds logs with verified timestamps.
- [ ] Traces Drilldown selects Tempo and opens a trace ID or searches real traces.
- [ ] If advanced features exist, verified matching backend API/version/metadata support.
- [ ] Compared Explore and Drilldown using identical data source UID, filters, and time range.
- [ ] Distinguished plugin bugs from No data, ingestion, sampling, retention, and query limits.
- [ ] Verified metrics → logs → traces paths separately when correlation is needed.
- [ ] Recorded L0–L3 levels, PASS/FAIL/BLOCKED/UNKNOWN statuses, and evidence for each.
- [ ] Scrubbed secrets and sensitive data from verification records.
- [ ] Performed plugin/backend installs or upgrades via admin procedures with post-change re-testing.

## 20. Key takeaways

**A working Drilldown requires three conditions simultaneously:** a compatible **Grafana** version; an available, enabled, and permitted **app/plugin**; and a **data source/backend** supplying the APIs and data the app expects. For **Metrics Drilldown**, verify Prometheus and metric discovery; for **Logs Drilldown**, verify Loki and log streams; for **Traces Drilldown**, verify Tempo, trace search, and trace IDs. Advanced features may carry additional dependencies.

Before troubleshooting, clearly distinguish: **app missing**, **no selectable source**, **source lacks data**, or **context fails to carry across signals**. Explore serves as the reliable baseline to verify data sources. Always record real versions, plugin versions, data source UIDs, time ranges, queries, and test results so compatibility conclusions remain grounded in evidence.
