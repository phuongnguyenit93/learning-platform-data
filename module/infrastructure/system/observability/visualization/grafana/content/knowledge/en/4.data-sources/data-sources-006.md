# Choosing a Default Source and Managing Stable UIDs

## 1. Lesson Objectives

In the **Data Sources** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design dashboards to query metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. A Grafana setup may contain multiple data sources; choosing the wrong default source or letting UIDs change across deployments can cause dashboards and incident-investigation links to point to the wrong environment or report missing sources.

After this lesson, learners will be able to:

1. Distinguish **name**, **numeric ID**, **UID**, **type**, and the **default** flag of a data source.
2. Intentionally select a default source; understand its effect on new panels, Explore, and saved panels.
3. Establish stable UID conventions for Prometheus, Loki, and Tempo, including across redeployments or dev/staging/prod promotions.
4. Manage defaults and UIDs via the UI, YAML provisioning, and verify them through API/dashboard JSON.
5. Migrate backends, rename data sources, and resolve broken references without breaking dashboards, alert rules, or logs → traces links.

**Running example:** Grafana has three primary sources: `Prometheus Main` (metrics), `Loki Main` (logs), and `Tempo Main` (traces). Later, the operations team adds `Prometheus Canary` to test a new backend. This lesson explains why to maintain **one sensible default** and assign **each source a fixed, unique UID**.

## 2. Distinguishing Identification and Configuration Fields

A **data source** is a configuration enabling Grafana to send queries to a data storage system. In this architecture, Grafana primarily connects, queries, and visualizes; Prometheus, Loki, Tempo, or compatible backends ingest and store telemetry.

| Field | Example | Meaning | Should it be treated as a stable identifier? |
|---|---|---|---|
| `name` | `Prometheus Main` | Display name in Grafana | Not strictly: can be renamed or follow different naming across environments |
| `type` | `prometheus` | Plugin kind and query editor | Essential for querying properly, yet does not identify a specific source instance |
| `url` | `http://prometheus:9090` | Backend endpoint from Grafana's runtime | May change during upgrades, network moves, or cutovers |
| `id` | `7` | Internal numeric ID inside one Grafana instance's database | **No**: often changes upon recreation or import |
| `uid` | `metrics-main` | Identifier used by Grafana to reference a data source | **Yes**: should be fixed and intentionally managed |
| `isDefault` | `true` | Suggested default source in the organization | A selection state, not an identifier |

### 2.1. How Do Numeric ID and UID Differ?

Example of a saved source in Grafana:

~~~json
{
  "id": 7,
  "uid": "metrics-main",
  "name": "Prometheus Main",
  "type": "prometheus",
  "isDefault": true
}
~~~

This is **illustrative JSON**, not a response captured from your environment. If you spin up a fresh Grafana instance, the numeric ID might become `12` even though the data source still points to production Prometheus. When provisioning restores `uid: metrics-main`, dashboards referencing that UID still locate the right source.

A UID must be **unique within the corresponding Grafana organization**. It is not a password or access key and grants no query permissions on its own. If a user lacks Grafana or backend permissions, knowing the right UID still does not let them read data.

### 2.2. Where Does the UID Appear?

UIDs tie multiple features together:

- **Dashboard panels:** reference data sources via a structure containing `type` and `uid`.
- **Explore:** selects a specific source to run PromQL, LogQL, or TraceQL queries.
- **Grafana Alerting:** data query steps can bind to a source UID, so deleting the source breaks rule evaluation.
- **Data links and correlations:** navigation steps from metrics to traces, or Loki to Tempo, can store the target source's UID.
- **Provisioning, API, and Terraform:** recreate or synchronize exact sources across environments.

A modern panel JSON snippet typically looks like:

~~~json
{
  "datasource": {
    "type": "prometheus",
    "uid": "metrics-main"
  }
}
~~~

This is only part of a **panel's properties**, not an entire dashboard. When renaming `Prometheus Main` to `Prometheus Production` while keeping `metrics-main`, panels referencing the UID still locate the right source.

> Some older dashboards, plugins, or import flows may rely on **data source name**, a **data source variable**, or default selection. Whenever renaming or migrating environments, inspect actual references in JSON and active alert rules.

## 3. What Is the Default Data Source Used For?

The **default data source** is the source Grafana suggests initially where a starting selection is needed, such as creating a new panel or opening a fresh query editor. Within a typical organization, only **one data source is marked default**—not three separate defaults for metrics, logs, and traces.

| Source | UID | Type | Default? |
|---|---|---|---|
| Prometheus Main | `metrics-main` | Prometheus | **Yes** |
| Loki Main | `logs-main` | Loki | No |
| Tempo Main | `traces-main` | Tempo | No |
| Prometheus Canary | `metrics-canary` | Prometheus | No |

Choosing **Prometheus Main** as default makes sense if most new panels use production metrics. When analyzing logs, however, learners **still must choose Loki** in Explore; when searching traces, they must choose **Tempo**. Setting a default **does not turn** PromQL queries into LogQL or TraceQL.

### 3.1. Does Changing Default Switch Existing Panels' Backends?

Never assume that. Distinguish carefully:

1. **New panel**: Grafana may preselect the current default source; verify before saving.
2. **Freshly opened Explore**: may suggest the default, though the UI can also remember your last selection. Always check the selected data source name.
3. **Saved panel with explicit UID**: keeps querying that UID and does not switch automatically to a newly set default backend.
4. **Panels using the default source, name-based references, data source variables, or legacy formats**: behavior varies by configuration and version; test in practice.
5. **Alert rules/correlations with explicit UIDs**: do not switch just because the default changed.

**Key rule:** default affects the **initial suggestion**, while UID determines the **query target of saved objects**. Changing the default will not fix `Data source not found` caused by a missing old UID.

### 3.2. Criteria for Choosing a Default

Pick a source that:

- Fits the majority of work in the organization, is stable, and is easy to understand.
- Belongs to the right environment, especially when both production and staging exist.
- Has a working endpoint and valid query permissions for the user group.
- Is managed consistently through the UI or infrastructure as code.

**Avoid setting a canary/experimental source as production's default.** New team members might accidentally save panels with test data thinking it is production data. In multi-tenant or strict-permission organizations, default **does not replace** data source/backend authorization.

## 4. Diagram: Default and UID Govern Two Different Paths

~~~mermaid
flowchart LR
    USER[User creates new panel] --> DEFAULT[Default: Prometheus Main]
    DEFAULT --> PM[(Prometheus Main)]
    PANEL[Saved panel: uid = metrics-main] --> PM
    LOG[Logs panel: uid = logs-main] --> LK[(Loki Main)]
    TR[Traces panel: uid = traces-main] --> TP[(Tempo Main)]
~~~

If you switch default to Prometheus Canary, the **User creates new panel** arrow points to canary, while saved panels with `uid = metrics-main` remain attached to Prometheus Main. Thus changing the default does not silently alter existing dashboards that use explicit references.

## 5. Configuring via the Grafana UI

Assume Grafana and the backend already have network connectivity. In Docker Compose, Grafana in one container can reach Prometheus on the same network via `http://prometheus:9090`; `localhost:9090` inside the Grafana container normally points to **that container itself**, not the host machine.

### 5.1. Creating a Source with an Intentional UID

1. Sign in with an account authorized to create/edit data sources.
2. Open **Connections → Data sources**, and select **Add new data source** (menu names vary by version).
3. Select **Prometheus**; set **Name** to `Prometheus Main`.
4. Enter a **Prometheus server URL** reachable from the **Grafana server**. For example, `http://prometheus:9090` works only if network/DNS has a service named `prometheus`.
5. If your UI version includes a **UID** field, enter `metrics-main` at creation time. If the UI does not allow setting UID, use provisioning or the supported API to pin the UID rather than letting each environment generate random IDs.
6. Click **Save & test** and verify connection status.
7. Open **Explore**, select `Prometheus Main`, and run:

   ~~~promql
   up
   ~~~

   Results appear only when Prometheus has scraped targets. `up = 1` means the latest scrape succeeded; `up = 0` means the scrape failed. `No data` can mean no targets, wrong filter, or no samples in the time range.

**Distinguish two checks:** Save & test confirms Grafana reaches the expected API; Explore verifies actual queries return the data you need.

### 5.2. Setting the Default Source

On the `Prometheus Main` configuration page, enable **Default** (or equivalent toggle) and save. Return to the data sources list to confirm which source shows the default badge. Because this is an organization-wide setting, schedule changes appropriately with your team.

If your goal is reliable production metrics dashboards, save panels with an **explicit `metrics-main` UID**, even when Prometheus Main is already the default.

### 5.3. Verifying UID via the API

Grafana provides a Data Source API to query configuration by UID, such as:

~~~http
GET /api/datasources/uid/metrics-main
~~~

Example Bash command, assuming environment variables are pre-configured and the token holds proper permissions:

~~~bash
curl --fail-with-body --silent --show-error \
  --header "Authorization: Bearer $GRAFANA_TOKEN" \
  "$GRAFANA_URL/api/datasources/uid/metrics-main"
~~~

Never write real tokens in lessons, repositories, or screenshots. `401`/`403` usually indicates missing credentials or permissions; `404` may mean the UID does not exist in the scope accessed by the request. `GRAFANA_URL` must include the Grafana instance's exact scheme and host.

## 6. Provisioning: Pinning UIDs Across Deployments

For **self-hosted Grafana OSS/Enterprise**, data sources can be declared via YAML files in the provisioning directory, typically `/etc/grafana/provisioning/datasources/` on the Grafana server.

Example with three data sources in the **same organization**, exactly one having `isDefault: true`:

~~~yaml
apiVersion: 1

datasources:
  - name: Prometheus Main
    orgId: 1
    uid: metrics-main
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false
    version: 1

  - name: Loki Main
    orgId: 1
    uid: logs-main
    type: loki
    access: proxy
    url: http://loki:3100
    isDefault: false
    editable: false
    version: 1

  - name: Tempo Main
    orgId: 1
    uid: traces-main
    type: tempo
    access: proxy
    url: http://tempo:3200
    isDefault: false
    editable: false
    version: 1
~~~

**Explanation of each option:**

- `apiVersion: 1` is the provisioning format version, not Grafana's application version.
- `orgId: 1` illustrates an organization in a self-hosted Grafana; verify your actual system's organization ID.
- `uid` explicitly sets the identifier so dashboards and automation do not rely on auto-generated IDs.
- `isDefault: true` appears on **only one** source in this organization. Setting two sources as default in the config is a conflict that must be fixed before deployment.
- `editable: false` discourages manual edits that drift from Git; to change config, edit the managed YAML source.
- `version` can prevent an older config file on one Grafana instance from overwriting a newer config in multi-instance setups sharing a database; increment deliberately when updating.
- `access: proxy` means the Grafana server sends queries to the backend; the URL must be reachable from the server.

**This is a lab configuration.** It assumes three internal hostnames resolve and omits TLS/credentials. In production, use environment-appropriate endpoints, TLS policies, private networking, and proper secrets. Never put tokens/passwords into Git-committed YAML; use a secret manager or secure environment variable injection.

### 6.1. Short, Meaningful UID Conventions

| Data source | Suggested UID | Explanation |
|---|---|---|
| Primary metrics Prometheus | `metrics-main` | Consistent for default metrics panels |
| Primary logs Loki | `logs-main` | Easy to identify in log panels and correlations |
| Primary traces Tempo | `traces-main` | Fits logs → traces linking |
| Canary Prometheus | `metrics-canary` | Coexists in parallel with a distinct UID |

Pick short, consistent strings using ASCII letters/digits/hyphens within your Grafana version's UID constraints. **Never base UIDs on dynamic IPs, pod hostnames, deployment timestamps, or auto-incremented numeric IDs.** Also **never reuse the same UID for two data sources in one organization**, even if they share the same type.

### 6.2. Keeping the Same UID Across Environments: When Is It Right?

If dev, staging, and production run **separate instances or organizations**, the same dashboard JSON can use UID `metrics-main` across all three:

~~~text
Grafana DEV:   metrics-main -> prometheus.dev.internal
Grafana STG:   metrics-main -> prometheus.stg.internal
Grafana PROD:  metrics-main -> prometheus.prod.internal

Dashboard JSON: datasource.uid = metrics-main
~~~

Swap endpoints via per-environment config while **confirming each endpoint targets the right tenant and permissions**. Using the same UID across three organizations **does not** mean the three sources share data.

If a **single organization** needs to view both dev and production, assign **distinct UIDs**, such as `metrics-dev` and `metrics-prod`. Never create two sources with UID `metrics-main` hoping Grafana will pick the right one by name or URL.

### 6.3. Dashboard JSON Must Reference the Right UID

The snippet below illustrates the core fields of a panel:

~~~json
{
  "title": "Checkout - Overview",
  "panels": [
    {
      "id": 1,
      "title": "Scrape health",
      "type": "timeseries",
      "datasource": {
        "type": "prometheus",
        "uid": "metrics-main"
      },
      "targets": [
        { "refId": "A", "expr": "up" }
      ]
    }
  ]
}
~~~

This is only an **illustrative snippet**, omitting metadata/properties that a complete dashboard may need depending on version. On real imports, verify whether Grafana remaps data sources. **Matching names** do not guarantee **matching UIDs**.

In **Grafana Cloud**, you do not mount YAML onto the provider's server filesystem directly. To pin UIDs, use the UI, Data Source API, Terraform, or Cloud-supported provisioning tools; permissions and editability depend on stack/tier.

## 7. Practice: Renaming, Switching Default, and Observing UIDs

### Prerequisites

You need a lab Grafana containing `Prometheus Main` with UID `metrics-main` and a working data endpoint, plus a dashboard with a saved Prometheus panel. You can add `Prometheus Canary` with UID `metrics-canary` if a second test backend is available. You do not need to query production data or alter production settings for this lesson.

### Exercise A — Rename While Keeping UID

1. Record the name, UID, type, and URL of `Prometheus Main`.
2. Create a Time series panel running `up` from `metrics-main`, saving the dashboard as `Observability - Data Source Lab`.
3. If the source is UI-managed, change **Name** to `Prometheus Production` while **keeping UID `metrics-main`**. If provisioning-managed, update the name in YAML and deploy via your config workflow.
4. Reopen the panel and confirm `datasource.uid` is still `metrics-main` and the query returns expected results.

**Expected:** panels referencing the UID still point to the right source despite the new name. If legacy dashboards stored the data source by **name**, update or migrate those references.

### Exercise B — Controlled Default Switch

1. In the **lab**, if a working `Prometheus Canary` exists, set Canary as default.
2. Create a **new panel** and observe which data source Grafana preselects.
3. Open the **existing panel** storing UID `metrics-main`; verify it still uses `Prometheus Production`.
4. Set `Prometheus Production` back as default and save.

**Expected:** the default source influences initial selection, whereas panels with explicit UIDs do not silently switch backends. If a new panel fails to select the expected source, check UI version, remembered choices, and data source variable mode.

### Exercise C — Recreating an Instance via Provisioning

In an **isolated lab** with provisioning YAML, recreate the Grafana container with the same config files. If you retain the database/volume, instance config persists. If you spin up a **new instance** with an empty database while keeping the YAML, data sources are still created with their declared UIDs.

Back up any lab data you want to keep before testing; never wipe a production database/volume just to prove UID stability. If panels and data sources are provisioned together from Git, they remain far more consistent across deployments.

## 8. Migrating Endpoints Without Breaking Links

Suppose an old Prometheus needs replacement. There are two distinct cases:

1. **Swapping backend while preserving data semantics** (same metrics/labels/tenant contract): you can update the **URL of the data source while keeping UID `metrics-main` unchanged** after testing.
2. **Switching to a different dataset** (dev to production, different tenant, or incompatible schema): use a **different UID** or a separate organization so existing panels do not silently display wrong data.

Safe cutover workflow:

~~~mermaid
flowchart TD
    A[Inventory dashboards and alert rules<br/>with UID metrics-main] --> B[Verify new backend<br/>metrics, labels, auth, retention]
    B --> C[Test backend with separate canary UID]
    C --> D{Queries and permissions pass?}
    D -->|No| E[Adjust backend and retest]
    E --> C
    D -->|Yes| F[Update metrics-main URL<br/>keeping UID unchanged]
    F --> G[Test and Explore<br/>dashboards, alert rules, correlations]
    G --> H{Results pass?}
    H -->|No| I[Rollback URL and config]
    H -->|Yes| J[Document and continue monitoring]
~~~

### 8.1. Pre-Change Checklist

- **Inventory:** which dashboard JSON, variables, alert queries, data links, derived fields, correlations, provisioning, and Terraform reference which UIDs?
- **Data:** are metric names, labels, units, cardinality, retention, tenant, and permission policies equivalent on the new backend?
- **Connectivity:** can the Grafana server reach the new endpoint over actual network, TLS, and authentication?
- **Parallel testing:** use a separate `metrics-canary` UID to test old and new PromQL/charts without disturbing production dashboards.
- **Configuration:** when changing the URL of a provisioned `metrics-main` source, keep the UID, update config, and increment `version` per convention.
- **Post-verification:** Save & test, Explore, business dashboards, alert rules, least-privilege user accounts, and Loki/Tempo links.
- **Rollback:** retain tested old configuration and prepare an endpoint/credential rollback procedure, then re-run checks.

Testing only `up` or Save & test **is insufficient** to conclude the new backend is equivalent. Checkout metrics might use different `service` or `job` labels, yielding `No data` despite healthy API connectivity.

### 8.2. What If a Source Was Deleted and Recreated with a New UID?

Suppose panels store `datasource.uid = metrics-main` while the recreated source got auto-generated UID `temp-1234`. Then:

- Changing default does not fix `metrics-main` references in panels.
- Check if the old configuration can be restored with the exact UID `metrics-main`; avoid duplicate UIDs in the organization.
- If a new UID must be used, update **all** affected panels, alert rules, links/correlations, variables, and automation code.
- Check whether dashboard import prompts to remap sources; inspect panel JSON after importing.

Never edit UIDs directly in Grafana's database as a "quick fix"; use product-supported mechanisms and keep backups.

## 9. Impact on Metrics, Logs, and Traces

An incident investigation workflow typically opens a Prometheus latency dashboard, jumps to Loki logs, and follows a Tempo trace. Stable UIDs keep those links pointing to the right targets.

| Feature | UID to identify | Risk if UID changes without updating references |
|---|---|---|
| Latency and error rate panel | `metrics-main` | Panel loses source or queries wrong metrics |
| Logs panel | `logs-main` | Cannot query logs from the right environment |
| Log → trace link | `traces-main` | Clicking trace ID fails to locate Tempo |
| Metrics alert query | `metrics-main` | Rule evaluation fails or cannot query |
| Trace-to-metrics / service graph | `metrics-main` | Link to metrics breaks or hits wrong service |

Example queries in Explore:

~~~promql
sum(rate(http_requests_total{job="checkout",code=~"5.."}[5m]))
~~~

~~~logql
{service_name="checkout"} |= "ERROR"
~~~

PromQL yields results only if Prometheus has scraped the matching metric and labels; LogQL yields results only if Loki has ingested logs with matching labels. For Tempo, you need a real trace ID or supported TraceQL conditions. **Having three correct UIDs does not create data or correlations by itself**: you still need instrumentation, trace context, correlation/derived field config, and backend read access.

Data source variables in dashboards allow switching sources in the UI, though selections should be restricted appropriately and datasets verified to share semantics. **Variables are not an access control mechanism**; never rely on hiding dashboard options to protect sensitive data.

## 10. Permissions and Security Related to Default/UID

**A UID is not a credential**, and default does not expand permissions. Permissions on **folders/dashboards**, **data source** query rights, and **backend** authorization are separate layers.

- In OSS, understand organization scope, dashboard/folder permissions, and backend data protection.
- In Enterprise or Cloud plans offering them, RBAC/data source permissions can restrict who queries or edits each source, depending on license/plan and version.
- With multi-tenant backends, data source permissions do not necessarily isolate tenants **inside** the same backend; configure tenant enforcement at the source.
- Never write tokens/secrets into dashboard JSON, notes, or Git-committed provisioning files. Use secret managers/secure settings and least-privilege grants.

When testing as Admin succeeds while Viewer fails with permission errors, do not change default or UID as a workaround. Inspect RBAC, query permissions, tenant, and tokens using an account with appropriate scope.

## 11. Common Errors and Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| `Data source not found` on panel | UID stored in dashboard no longer exists | Read `datasource.uid`, compare against live sources; restore UID or update references |
| New panels auto-select Prometheus Canary | Canary accidentally set as default | Check organization default and reset to primary source |
| Changing default did not change old panel's source | Panel stores explicit UID | Usually expected behavior; inspect JSON and data source variables if any |
| Renaming source broke old dashboard | Legacy name-based reference | Inspect saved JSON; migrate to UID or update exact name |
| Save & test passes, Explore says `No data` | Not scraped/ingested yet, wrong filter, or wrong time range | Run minimal query; check targets, labels, and time window |
| Grafana reports DNS/connection error | URL only valid on host or different network | Check container/cluster DNS, endpoint, port, and TLS |
| Grafana reports `401`/`403` | Invalid token or insufficient query permissions | Check credentials, roles, and backend permissions |
| Link from Loki to Tempo broken | Wrong target UID, missing trace context, or missing permission | Inspect derived fields/correlations, trace ID, and Tempo permissions |
| Provisioning fails or state flickers | Duplicate UID/default, UI/API conflict, differing files/versions across instances | Verify one default per org, unique UIDs; synchronize YAML and versions |
| Right UID added, yet staging dashboard shows production | Endpoint/tenant mapped to wrong environment | Audit URLs, per-env configs, tokens, and actual data |

### 11.1. Ordered Inspection Chain

~~~text
Panel showing error?
  -> Read datasource.uid in panel JSON
  -> Does UID exist in the right organization/stack?
      No  -> Restore UID or remap all references
      Yes -> Check type, URL, TLS, auth, and permissions
          Wrong -> Fix source, Save & test
          Right -> Run query in Explore
              Error/No data -> Check syntax, labels, time range, ingestion
              Has data      -> Check variables, transformations, panel config
~~~

This cleanly separates **UID reference errors**, **connectivity errors**, **permission errors**, **missing-data issues**, and **visualization errors**. Changing the default only helps when the initial suggested source is wrong; it solves none of the other errors.

## 12. Exercises and Completion Criteria

### Exercise A — Choosing a Default

An organization has `metrics-main` (production Prometheus), `metrics-canary` (experimental Prometheus), `logs-main`, and `traces-main`. Most new panels serve production metrics. Which default should you pick? Why must you still select separate sources in Explore when searching logs/traces?

**Hint:** `metrics-main` is sensible if users are permitted to query it. Default does not replace selecting Loki/Tempo.

### Exercise B — Renaming and Inspecting the Dashboard

A panel stores `datasource.uid = "metrics-main"`. Rename the source from `Prometheus Main` to `Prometheus Production` while keeping the UID. Inspect the JSON and re-run the query.

**Hint:** modern UID-based panels continue referencing `metrics-main`; audit legacy dashboards that might use names.

### Exercise C — Importing a Dashboard to Production

DEV has `metrics-main`; PROD only has a data source named `Prometheus Main` with UID `prome-prod-2026`. After importing the dashboard, panels report a missing source. State two ways to resolve it.

**Hint:** (1) provision a PROD source with UID `metrics-main`, if non-conflicting and semantically equivalent; or (2) remap dashboard/alert references to the appropriate PROD UID. In both cases, check URL, tenant, and actual data.

### Exercise D — Spotting the Invalid YAML

~~~yaml
apiVersion: 1
datasources:
  - name: Prometheus Main
    orgId: 1
    uid: metrics-main
    type: prometheus
    url: http://prometheus:9090
    isDefault: true
  - name: Loki Main
    orgId: 1
    uid: logs-main
    type: loki
    url: http://loki:3100
    isDefault: true
~~~

**Hint:** the same organization has two sources with `isDefault: true`. Pick **one** default and set the other to `false`. In this example, UIDs do not collide.

### Result Checklist

- [ ] Distinguish `name`, `id`, `uid`, and `isDefault`.
- [ ] Have exactly one default source per organization and know how to verify status.
- [ ] Locate a data source's UID and match it against panel JSON.
- [ ] Know how to preserve UIDs when renaming or changing endpoints with identical data semantics.
- [ ] Know how to provision pinned UIDs and distinguish self-hosted setups from Cloud.
- [ ] Verify Loki/Tempo links and alert rules after changes.
- [ ] Identify whether an error stems from UID references, connectivity, permissions, or missing data.

## 13. Official References

- [Grafana — Manage data sources](https://grafana.com/docs/grafana/latest/datasources/).
- [Grafana — Data source provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/).
- [Grafana HTTP API — Data source API](https://grafana.com/docs/grafana/latest/developers/http_api/data_source/).
- [Grafana — Dashboard JSON model](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/view-dashboard-json-model/).
- [Grafana — Dashboard variables](https://grafana.com/docs/grafana/latest/dashboards/variables/).
- [Grafana — Grafana Alerting](https://grafana.com/docs/grafana/latest/alerting/).
- [Grafana — Data source permissions](https://grafana.com/docs/grafana/latest/administration/data-source-management/).

**Key takeaway:** **Default** answers "Which source should Grafana suggest when starting out?", whereas a **stable UID** answers "Which exact source must saved panels, alerts, and links find?" Using both mechanisms properly keeps dashboards and incident workflows consistent across renames, upgrades, and environment migrations.
