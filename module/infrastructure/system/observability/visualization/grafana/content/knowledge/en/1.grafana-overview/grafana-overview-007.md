# Determining Available Features by Version, Edition, and Active Plugins

## 1. Context and Objectives

In an observability system, operations teams commonly use Grafana to view metrics from Prometheus, logs from Loki, traces from Tempo, and correlate signals during incident analysis. Yet following the exact same guide can show different menus across two environments: one environment has scheduled reporting while another does not; one dashboard renders a specialized panel while another warns of a missing plugin; an admin account sees configuration menus that a Viewer account does not.

The reason is not necessarily a Grafana bug. **Whether a feature is usable depends simultaneously on the server version, deployment model/edition and entitlements, plugins, configuration, data sources, and the operator's permissions.** Therefore, before designing dashboards, configuring Explore, or rolling out a documented capability, you must verify the actual state of the target environment.

After this lesson, learners will be able to:

1. Distinguish Grafana version, edition/deployment method, entitlements, and plugin versions.
2. Gather evidence to determine whether a feature is supported, enabled, or blocked.
3. Verify each dependency layer across metrics, logs, traces, panels, variables, transformations, alerting, and signal links.
4. Build a compatibility matrix and accurately describe why a feature does not appear or fails to work.

## 2. Understanding the Layers That Determine Features

### 2.1. Running Grafana Version

Grafana Server versions typically follow **major.minor.patch**, such as **11.4.2** in an illustrative example. When comparing two environments, record all three numbers and, if available, the build/commit metadata. The version determines the UI, API surface, built-in features, plugin compatibility bounds, and configuration syntax.

- **Major:** may introduce breaking changes in UI, APIs, or configuration behavior.
- **Minor:** may add new capabilities or refine existing features.
- **Patch:** primarily delivers bug fixes, security patches, and compatibility updates; can still alter user-visible behavior.
- **Prerelease or custom builds:** record exact identifiers so you do not compare them inaccurately against stable releases.

**Note:** A browser version, plugin version, or container image tag sitting in a registry does not prove which Grafana Server version is actually serving users. In multi-replica clusters, tie your checks to the exact environment and timestamp.

### 2.2. Edition, Deployment Method, and Entitlements

Three common setups are **Grafana OSS** (open-source, self-managed), **Grafana Enterprise** (self-managed build extensible via commercial license), and **Grafana Cloud** (managed service whose capabilities depend on plan tier). These product contexts must be separated when reading documentation.

| Context | What to Verify | Impact on Feature Determination |
|---|---|---|
| Grafana OSS, self-managed | Server version, installed plugins, deployed configuration | Core OSS features or compatible plugins can be used within assigned permissions. |
| Grafana Enterprise, self-managed | Server version, **license status**, entitlements, plugins | Running the Enterprise binary does not automatically unlock all paid features. |
| Grafana Cloud | Stack/instance, current plan and entitlements, stack admin permissions | Some capabilities are platform-managed, restrict custom plugins, or depend on the service tier. |

**Edition** describes the product family; **license/plan** grants entitlements to licensed capabilities; **deployment** (self-managed vs. Cloud) determines who controls installation and server operations. Never infer feature availability solely from "Enterprise", "Cloud", or UI logos. Commercial entitlements can change over time, so cross-check documentation at the relevant point in time alongside your organization's subscription details.

For example, if documentation mentions reporting or fine-grained data source permissions, verify the version, entitlement, and user permission requirements for **that specific capability**. Never assume all Grafana Enterprise setups or all Grafana Cloud tiers ship identical settings.

### 2.3. Plugins, Data Sources, and Integrations Are Separate Concepts

Grafana uses the following common plugin types:

| Plugin Type | Role | Usage Example |
|---|---|---|
| **Data source plugin** | Connects to a data backend and provides querying capabilities | Querying Prometheus, Loki, Tempo, or compatible sources. |
| **Panel plugin** | Renders data using a specific visualization | A specialized third-party visualization panel. |
| **App plugin** | Bundles an application experience, pages, or integrated workflows | An integrated UI experience for an external system inside Grafana. |

Some data sources and panels are **bundled** with Grafana; others must be installed separately. A plugin may appear in a list yet remain unusable because it is disabled, version-incompatible, fails signature verification, lacks configuration, lacks permissions, or cannot reach the backend.

Crucially, **data source plugin ≠ data source instance**. Having the Loki plugin available does not mean your org has configured a Loki data source, and having a data source named "Loki" does not prove Loki is receiving logs or answering queries. Likewise, the Tempo plugin only provides the query interface; trace search also depends on Tempo itself, ingested traces, and access configuration.

### 2.4. Other Conditions to Check

Beyond the three main layers, a feature may require:

- **Configuration or feature toggles:** a capability is supported in the version yet disabled, or its toggle name/mechanism changed between releases.
- **Access permissions:** Viewer, Editor, Admin, and granular permissions restrict visible or executable actions; permissions may apply per organization, folder, dashboard, data source, or other resource.
- **Backend dependencies:** Prometheus, Loki, and Tempo versions and capabilities; endpoints; authentication; network reachability; actual data; labels; and trace IDs.
- **Deployment context:** provisioning files, plugin allow/unsigned policies, dev/staging/prod differences, and rollout status.
- **UI/browser differences:** menu locations and labels can shift after upgrades even when the underlying feature remains intact.

Actual availability can be modeled as:

> Actual usability = supported version ∧ edition/plan allows ∧ plugin compatible & loaded ∧ valid config & data source ∧ user authorized ∧ verification test succeeds.

This is a **verification model**, not something you can deduce purely by glancing at a plugin catalog.

## 3. Evidence-Based Workflow to Verify Feature Support

### Step 1 — Define the Exact Capability Under Test

Avoid vague questions like "Does Grafana support traces?". State the concrete action and success criteria:

- "Can an Editor user search traces for the checkout service in Explore and open individual span details?"
- "Can a Time series panel render a metric from Prometheus and link to a matching trace by trace ID?"
- "Can an Admin configure a data source via provisioning and see it working after restart?"
- "Can a Viewer user view a shared dashboard without edit permissions?"

Each statement demands different evidence. A doc page showing a screenshot is not proof that your current instance supports the action.

### Step 2 — Collect the Version from the Running System

Prefer checking version metadata in the Grafana UI (typically under **Help/About** or administration info pages; exact paths vary by version). When permitted and API access is available, query the health endpoint:

~~~bash
curl --silent --show-error https://grafana.example.net/api/health
~~~

Illustrative response (sample values for reading practice only):

~~~json
{
  "database": "ok",
  "version": "11.4.2",
  "commit": "example-commit"
}
~~~

The **version** and **commit** fields pinpoint the exact release. **`database: ok`** only shows that the component checked by the health endpoint is reachable; it **does not prove** Prometheus, Loki, Tempo, or plugins are working.

In self-managed environments, admins can also check the running container image, package, or system service. Even so, the **version returned by the live Grafana Server handling requests** is stronger evidence than an intended deploy tag. With multiple replicas, check across replicas if an incomplete rollout is suspected.

### Step 3 — Verify Active Edition and Entitlements

For self-managed setups, inspect the distribution type, license/administration pages (if authorized), operations docs, and license validity. For Grafana Cloud, inspect stack details, plan tier, and entitlements in the Cloud portal.

Record three distinct facts:

1. **What product is running?** e.g., self-managed Grafana OSS.
2. **What is licensed/entitled?** e.g., a feature requires a license or Cloud tier not present in this environment.
3. **Who can perform the action?** e.g., an Editor can edit dashboards inside an authorized folder, yet cannot manage plugins.

If you lack permission to view license/plan details, record **"Unverified"** rather than guessing from whether a menu item appears or is hidden.

### Step 4 — Inspect Plugin State Step by Step

In the UI, inspect plugin management and connection settings as permitted by your version and role. In self-managed environments, admins can also run the CLI installed alongside Grafana:

~~~bash
grafana cli plugins ls
~~~

This checks plugins where the CLI runs; it **does not** prove that plugins loaded successfully across every Grafana Server replica or match the exact environment you are hitting in the browser. Older deployments may use a different CLI binary name. Grafana Cloud generally does not allow running local server CLI commands.

With API access, inspect plugins and data sources via Grafana HTTP API endpoints:

~~~bash
# Run within an appropriately authorized session.
curl --silent --show-error \
  --header "Authorization: Bearer $GRAFANA_TOKEN" \
  https://grafana.example.net/api/plugins

curl --silent --show-error \
  --header "Authorization: Bearer $GRAFANA_TOKEN" \
  https://grafana.example.net/api/datasources
~~~

**Never paste tokens or full internal API responses into public reports.** API calls can return **401** for missing/invalid auth and **403** when authenticated but lacking permission. Responses also depend on organization context, service account roles, and scopes.

For **each relevant plugin**, check all of the following:

| Check | Question to Answer |
|---|---|
| Plugin ID and type | Is it the exact data source/panel/app plugin required by the feature? |
| Plugin version | Is it compatible with the running Grafana Server version? |
| Installation source | Built-in/bundled, installed from catalog, or private internal plugin? |
| Load status | Has the server discovered, enabled, and loaded it without signature or startup errors? |
| Configuration | Are the data source, URL, auth, and backend/app settings configured? |
| Usage rights | Does the feature/plugin require a specific license/tier or permission? |
| Verification | Does a real test query or panel actually work? |

**Installed → Loaded → Configured → Authorized → Working** are separate states. Verify them in order rather than concluding "supported" merely because a plugin appears in the catalog.

### Step 5 — Cross-Check Version-Matched Documentation

For the capability under investigation, open official docs for the **matching version or release branch** and verify:

- Which version introduced the feature, and whether it was renamed, replaced, or deprecated?
- What are the edition, license, Cloud tier, and role requirements?
- What minimum/maximum plugin version, backend support, or signature policy is required?
- Does it require enabling a config setting, feature toggle, or external integration?
- Are there notes regarding Prometheus/Loki/Tempo versions, query languages, or provisioning syntax?

The **`latest`** segment in documentation URLs can always point to a newer release than the one you run; never cite `latest` docs to claim an older version supports a feature. Prefer release notes, versioned docs, plugin compatibility pages, and vendor edition/plan guides. If docs and UI diverge, record evidence and check version-specific changelogs before concluding.

### Step 6 — Run a Minimal Test Under Target Role and Environment

A feature is **verified working** only when the target user persona executes the real workflow. For instance: open Explore, choose the target data source, run the expected query, see results, and open a metrics → traces link across a window with sample data.

Record outcomes using clear statuses:

| Evaluation Status | Meaning |
|---|---|
| **SUPPORTED** | Docs and compatibility rules indicate the feature is supported; not necessarily configured yet. |
| **AVAILABLE** | Feature is present and baseline prerequisites look met; full end-to-end flow not yet verified. |
| **VERIFIED** | End-to-end workflow tested successfully using the target account and real data source. |
| **BLOCKED** | A concrete blocker was found, such as missing permissions, version mismatch, license, or endpoint issue. |
| **UNKNOWN** | Insufficient evidence; explicitly list what information is still missing. |

Never equate **SUPPORTED** with **VERIFIED** when reporting dashboard readiness.

## 4. Decision Flow When a Feature Is Missing or Failing

~~~mermaid
flowchart TD
    A[Define the specific action to test] --> B{Right instance and version?}
    B -- Unclear --> B1[Collect version and environment info]
    B -- Yes --> C{Supported by version per docs?}
    C -- No --> C1[Mark BLOCKED: version]
    C -- Yes --> D{Allowed by edition, license, or plan?}
    D -- No --> D1[Mark BLOCKED: entitlement]
    D -- Yes --> E{Required plugin compatible and loaded?}
    E -- No --> E1[Inspect plugin and load errors]
    E -- Yes --> F{Sufficient permissions and config?}
    F -- No --> F1[Inspect role, toggles, and provisioning]
    F -- Yes --> G{Data source and test action succeed?}
    G -- No --> G1[Inspect query, backend, network, and data]
    G -- Yes --> H[VERIFIED: record evidence]
~~~

This flowchart shows a diagnostic sequence. Not every feature needs a standalone plugin; for core features, verify the built-in component at the plugin step and proceed to subsequent checks.

## 5. Applying This to Metrics, Logs, Traces, and Dashboards

### 5.1. Metrics with Prometheus

For metrics, distinguish **having the Prometheus data source plugin** from **being connected to Prometheus**. In Explore, select the Prometheus data source and run a minimal query:

~~~promql
up
~~~

If valid samples return, test an actual service metric. The illustrative query below only returns data if the system emits **http_requests_total** with matching labels:

~~~promql
sum by (status) (rate(http_requests_total{job="api"}[5m]))
~~~

If the table or chart is empty, check time range, labels, scrape targets, and query permissions before assuming the plugin lacks support. For dashboards, verify panel creation, time series support, query editor behavior, and save rights in the target folder.

### 5.2. Logs with Loki

In Explore, select the Loki data source and run a stream selector matching existing labels. For example, if **service_name** actually exists:

~~~logql
{service_name="checkout"} |= "error"
~~~

An empty result may stem from label naming, time range, uningested logs, Loki permissions, or connection settings. Never conclude "Grafana lacks log support" just because a sample query returns zero lines.

To jump from a log line to a trace, verify the full dependency chain: logs contain a trace ID → field link/derived fields or correlation rule is configured → target Tempo source is valid → Tempo holds that trace → user has access rights. **Having Loki and Tempo plugins present** is only the start of the chain.

### 5.3. Traces with Tempo

For traces, pick the Tempo data source and check search/query features supported by your **current Grafana and Tempo versions**. This TraceQL query searches spans for the checkout service when that attribute is recorded:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Beyond running the query, confirm you can open trace details, inspect the span timeline, and pivot to logs or metrics if required by design. If traces are missing, inspect trace ingestion, service naming, retention, time range, and query permissions. Search UI behavior can vary across Grafana/Tempo releases.

### 5.4. Linking Metrics → Logs → Traces

Cross-signal navigation results from **multiple aligned configurations**, not a single "enable observability" switch. Common prerequisites:

| Flow | What to Verify | Common Failure Cause |
|---|---|---|
| Metrics → traces | Metrics carry exemplars/trace IDs when needed; Prometheus and Tempo links are configured | Metrics have values but no exemplars or trace IDs. |
| Logs → traces | Logs contain trace IDs; link/derived field points to the right Tempo data source | Trace ID sits in a different field than the extraction regex/pattern expects. |
| Traces → logs | Tempo/Grafana has trace-to-logs link targeting Loki with label/field mapping | Service name or time window mismatches between traces and logs. |
| Dashboard → Explore | Data source, time range, variables, and permissions carry over cleanly | User lacks permission to query the destination data source. |

Always test with **a known existing trace and log**, recording sanitized or synthetic trace IDs in reports. A link that renders nicely yet opens a blank page does not constitute a successful verification.

### 5.5. Panels, Variables, and Transformations

Core visualizations depend on Grafana version and dashboard edit rights; specialized panels also depend on panel plugins. Check:

- **Panel:** does the panel type appear in the editor; are settings and input data shapes compatible?
- **Variables:** are the variable type/query and syntax supported by the data source; do preview values populate; does the viewer have query rights?
- **Transformations:** does the transformation exist in this version and in the expected order; do input frames have the needed fields and types?
- **Provisioning:** is the config file syntactically valid, mounted/loaded into the active instance, and visible after reload/restart; which config source owns the resource?

Minimal data source provisioning example (self-managed illustration; hostname works only if Grafana reaches it on the same network):

~~~yaml
apiVersion: 1
datasources:
  - name: Prometheus
    uid: prometheus-main
    type: prometheus
    url: http://prometheus:9090
    isDefault: true
~~~

A valid file alone does not prove provisioning worked. Confirm the data source appears in the **right instance/organization**, passes connection checks, and runs real queries. With Git/Helm-managed configs, also confirm the rollout completed.

### 5.6. Alerting, Reporting, and Access Control

When evaluating alerting, reporting, or administrative capabilities, also check account permissions and **feature-specific** commercial requirements. For instance, a data source might work in Explore yet not satisfy requirements for a specific alert evaluation method; or a user can view dashboards without permission to create alerts or reports. For edition/plan-gated features, **you cannot bypass missing entitlements by installing regular plugins**.

## 6. Compatibility Matrix and Recommended Report Format

The table below shows **hypothetical scenarios illustrating documentation style**, not statements about a specific Grafana release or commercial tier:

| Environment | Capability Under Test | Evidence Collected | Conclusion |
|---|---|---|---|
| Dev / Grafana OSS | Explore querying Prometheus | Server version recorded; data source query **up** returns results | **VERIFIED** for this query |
| Staging / Grafana OSS | Panel plugin X | Plugin docs require a newer Grafana version than running server | **BLOCKED: compatibility** |
| Prod / Grafana Enterprise | Feature requiring a license | Plugin listed in catalog, license status not yet verified | **UNKNOWN** |
| Grafana Cloud stack A | Pivot logs → traces | Loki and Tempo both queryable; link opens a known trace | **VERIFIED** for test workflow |

Maintain a **feature record** per requirement in a location shared with the ops team:

~~~text
Feature: [specific action name]
Environment / URL / organization: [...]
Check timestamp: [...]
Grafana Server version / commit: [...]
Deployment / edition: [...]
License or Cloud plan (if applicable): [verified / unverified]
Plugin ID / type / version / status: [...]
Data source UID / type / connection status: [...]
Backend and version (if relevant): [...]
Test account role / permissions: [...]
Relevant feature toggles / config: [...]
Reference docs and version branch: [...]
Minimal test / outcome: [...]
Conclusion: SUPPORTED | AVAILABLE | VERIFIED | BLOCKED | UNKNOWN
Blocker or missing evidence: [...]
~~~

Never put tokens, passwords, customer data, or full sensitive API responses into the record. If marked BLOCKED, state the **blocking layer** and concrete remediation, such as upgrading Grafana, installing a compatible plugin, granting permissions, fixing data source config, or correcting the query.

## 7. Lab: Investigating Four Common Scenarios

### Scenario A — Plugin Is Installed, Yet Logs Cannot Be Viewed

A Grafana instance lists Loki among installed plugins. A learner opens Explore, picks the Loki data source, and every query fails with a connection error.

**Task:** identify what evidence to collect before concluding Grafana does not support logs.

**Solution approach:** record server version, plugin status, and data source state; verify URL, auth, permissions, network reachability, and data source error logs; test a query with valid labels. A connection error indicates a data source/backend or permission problem; seeing the plugin does not confirm the feature is operational.

### Scenario B — Documentation Shows a Button That the Current Account Cannot See

Two staff members open the same dashboard. An Admin sees a management action, while a Viewer does not. Both access the exact same instance and version.

**Task:** distinguish whether the cause is version, edition, or role.

**Solution approach:** since instance and version match, compare user roles, folder/dashboard/data source permissions, and org policies first. Still verify the feature's documented requirements; a menu hidden by permissions differs from a feature absent in the release.

### Scenario C — Imported Dashboard Reports a Missing Panel

Dashboard JSON exported from staging is imported into production. One panel is replaced by an unavailable-plugin notice.

**Task:** propose an ordered diagnostic sequence.

**Solution approach:** grab the referenced panel plugin ID; check whether the plugin is installed and loaded in production; compare plugin version against Grafana version; inspect signature/policy/license rules if applicable; check whether the panel appears in the editor; finally test with real data. Do not replace the panel with another type before confirming whether the original plugin can be restored.

### Scenario D — Log-to-Trace Link Opens an Empty Page

Loki Explore shows a trace ID and a clickable link, yet clicking through to Tempo finds no trace.

**Task:** isolate whether the problem lies in Grafana or the data pipeline.

**Solution approach:** search the trace ID directly in Tempo using the target account; confirm the trace was ingested and has not expired past retention; inspect data source UID, URL, ID formatting, and forwarded time range; compare derived field/correlation regex against actual log formatting. If Tempo lacks the trace, fix the pipeline or retention first; if the trace exists, fix the link configuration.

## 8. Misconceptions to Avoid

1. **"A newer version always includes every feature."** Version is just one layer alongside edition, entitlements, toggles, permissions, plugins, and backends.
2. **"Appearing in the plugin catalog means it is installed and working."** The catalog only reflects discoverability/installability, not load and runtime status.
3. **"Having the Prometheus/Loki/Tempo plugin means data is ready."** You still need a valid data source instance and actual ingested telemetry.
4. **"If Admin can run it, Viewer can run it too."** Permissions can be scoped separately per capability, folder, dashboard, and data source.
5. **"No menu item means the version does not support it."** Menus may have moved or been renamed, the user may lack permission, or a setting may be disabled.
6. **"Latest docs match every Grafana installation."** Always check the matching version branch and plugin compatibility matrix.
7. **"An empty query proves the feature is broken."** Query syntax, labels, time range, and backend state can all produce empty results.

## 9. Pre-Rollout Checklist Before Deploying Dashboards or Integrations

For **a specific Grafana capability**, verify:

- Have **instance**, environment, timestamp, and **Grafana Server version** been accurately recorded?
- Have edition/Cloud plan and license been verified where required?
- Have plugin ID, type, version, and compatibility been confirmed?
- Is the data source created in the target organization and returning successful queries?
- Have configs, feature toggles, permissions, and backend dependencies been checked?
- Was the action tested under **the real target user role** with recorded evidence?
- Is the conclusion clearly marked SUPPORTED, AVAILABLE, VERIFIED, BLOCKED, or UNKNOWN, noting any unverified pieces?

Mark a capability **VERIFIED** only after it passes real-world testing. This discipline ensures Grafana dashboards, Explore, variables, transformations, metrics/logs/traces links, permissions, and provisioning align with the live environment and reduces breakage when promoting dashboards from dev to staging and production.

### Official References for Point-in-Time Verification

- Grafana documentation and version selector: https://grafana.com/docs/grafana/latest/
- Plugin catalog and per-plugin compatibility requirements: https://grafana.com/grafana/plugins/
- Grafana Cloud guide, plans, and stacks: https://grafana.com/docs/grafana-cloud/
- Grafana HTTP API and access control: https://grafana.com/docs/grafana/latest/developers/http_api/

These links are for **lookup and supplementary verification**; content, UI paths, plan capabilities, and supported versions evolve over time. When making deployment decisions, record the exact documentation page and version branch referenced.
