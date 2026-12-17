# Managing Data Sources and Dashboards via Provisioning

## 1. Why Manage Grafana as Code?

In the **Dashboards as Code** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design dashboards to query and visualize metrics, logs, and traces from **Prometheus**, **Loki**, **Tempo**, or compatible data sources. When a system spans multiple environments, operations teams, and Grafana instances, creating data sources and panels manually easily produces configuration drift: a dashboard points to the wrong Prometheus, a panel breaks when a data source is renamed, or a production dashboard is edited without review.

**Provisioning** allows Grafana to load configurations from files managed by the organization instead of treating UI clicks as the sole source of truth. The core scope of this lesson covers two layers:

- **Data source provisioning:** declaring connections such as Prometheus, Loki, and Tempo along with UID, URL, organization, authentication options, and editability flags.
- **Dashboard provisioning:** declaring providers that read dashboard JSON files from defined paths, place them into Grafana folders, and sync file changes according to the appropriate mechanism/interval.

Combined with Git, this workflow enables review, staging reproduction, controlled rollouts, rollbacks, and change traceability. However, provisioning defines **Grafana configuration**—it does not spin up Prometheus/Loki/Tempo, guarantee data ingestion, or automatically test PromQL/LogQL/TraceQL correctness.

**After this lesson, learners will be able to:**

1. Distinguish file provisioning from UI edits, HTTP API, Terraform, and Git Sync/Operators.
2. Prepare directory structures for data source YAML, dashboard provider YAML, and dashboard JSON.
3. Write sample configs with stable UIDs, URLs, folders, update intervals, and protection flags.
4. Reference data sources by UID in JSON to avoid depending on display names.
5. Manage credentials via environment variables/secret stores instead of committing them to Git.
6. Understand how Grafana syncs, updates, deletes, and overwrites UI changes.
7. Deploy, verify, detect drift, roll back, and investigate provisioning errors.
8. Design test checklists for multi-source Prometheus/Loki/Tempo dashboards.

> **Principle:** Git holds approved configs; Grafana reads those configs; dashboard results must be verified with live queries and real permissions. "Present in Git" does not mean "loaded cleanly by Grafana."

## 2. Dashboard Management Methods: Choosing the Right Tool

### 2.1. File Provisioning

Grafana provides **file provisioning**: placing YAML files into the provisioning directory and dashboard JSON files into the directory specified by the provider. Grafana processes provisioning configs at startup; for file-type dashboard providers, Grafana also checks dashboard JSON files for changes per `updateIntervalSeconds`.

Illustrative diagram:

~~~mermaid
flowchart LR
  A[Git repository] --> B[Code review and CI]
  B --> C[Deploy configs/volumes]
  C --> D[Grafana provisioning: datasources YAML]
  C --> E[Grafana provisioning: dashboards providers YAML]
  E --> F[Dashboard JSON directory]
  D --> G[Grafana instance]
  F --> G
  G --> H[Prometheus/Loki/Tempo data sources]
  G --> I[Dashboards seen by users]
~~~

A provider YAML file is **not** a dashboard. It tells Grafana where to locate dashboard JSON files and which folder to sync them into. Data source YAML is **not** a Prometheus server config; it declares a data source object inside Grafana.

### 2.2. Comparing Other Approaches

| Management Method | Config Source | Strengths | Considerations |
| --- | --- | --- | --- |
| ClickOps/UI | Direct edits inside Grafana | Fast prototyping | Prone to drift, hard to review or reproduce |
| File provisioning | Mounted YAML + dashboard JSON | Easy version control, suits single or multiple Grafana instances | Requires file/mount deployment; some changes need reload/restart |
| Grafana HTTP API | API client calls | Automates dynamic workflows | Requires tokens, permissions, and update/conflict logic |
| Terraform Grafana provider | HCL + Terraform state | IaC integration and dependency graph | Requires managing state and provider/version |
| Grafana Operator/Kubernetes | Kubernetes custom resources | Fits GitOps/Kubernetes | Depends on operator, CRDs, and reconciliation |
| Git Sync / related features | Git source via matching Grafana feature | Deeper Git integration where version supports it | Not equivalent to file provisioning; check availability/version |

**Do not mix two controllers for the same object without an ownership policy.** For example, managing the same dashboard UID via both file provisioning and a Terraform resource creates contention and drift.

### 2.3. Provisioning Scope in This Lesson

This lesson focuses on:

- `provisioning/datasources/*.yml`.
- `provisioning/dashboards/*.yml`.
- Dashboard JSON files placed in paths declared by providers.

Alerting provisioning, plugin provisioning, contact points, and other configs have separate lifecycles/APIs; do not assume dashboard YAML replaces Alerting provisioning.

## 3. From Git to Grafana: Structure and Lifecycle

### 3.1. A Suggested Repository Layout

~~~text
observability-config/
├── compose.yaml
├── prometheus.yml                  # Lab illustration only
└── grafana/
    ├── provisioning/
    │   ├── datasources/
    │   │   └── observability.yml
    │   └── dashboards/
    │       └── applications.yml
    └── dashboards/
        └── applications/
            ├── checkout-overview.json
            └── inventory-overview.json
~~~

When running Grafana in containers, paths inside the container must match mount targets. Common convention:

- `/etc/grafana/provisioning/datasources` for data source YAML.
- `/etc/grafana/provisioning/dashboards` for dashboard provider YAML.
- `/var/lib/grafana/dashboards/applications` for dashboard JSON (path chosen and declared in the provider).

Grafana will not read a JSON directory unless a provider points to it. A dashboard JSON existing in the repo yet unmounted or unreferenced by a provider will not appear in Grafana.

### 3.2. Three Layers That Must Match Paths

| Layer | Source | Must Verify |
| --- | --- | --- |
| Git/working copy | `grafana/provisioning/...` and `grafana/dashboards/...` | Files committed, exact casing |
| Container/host | Bind mount, ConfigMap, volume, or artifact | Files visible where Grafana runs |
| Grafana provider | `options.path` to dashboard JSON directory | Path exists and is readable |

On Linux/containers, `Applications` and `applications` are different paths. When deploying Kubernetes ConfigMaps or atomic mounts, file-watch events may behave differently from local mounts; set polling intervals deliberately.

### 3.3. What Syncs When?

- **Data source provisioning:** Grafana reads config at startup; applying later changes requires a version/config-supported provisioning reload mechanism or a controlled restart. Never assume data source YAML hot-reloads just because a volume updated.
- **Dashboard provider configuration:** Grafana reads provider YAML when provisioning loads/reloads; changing provider path/folder/flags may require reload/restart.
- **Dashboard JSON from file providers:** Grafana checks for changes per `updateIntervalSeconds` and syncs matching dashboards. This does not mean every mounted file is detected simultaneously or instantaneously.
- **Metrics/logs/traces data:** separate ingest/retention lifecycles; provisioning does not ensure data sources are returning data.

Separate two questions: **was the config loaded?** and **do the dashboard queries return valid data?** Verify each independently.

## 4. Declaring Data Source Provisioning in YAML

### 4.1. Sample File for Prometheus, Loki, and Tempo

Example `grafana/provisioning/datasources/observability.yml`:

~~~yaml
apiVersion: 1

datasources:
  - name: Prometheus / Main
    uid: prom-main
    type: prometheus
    access: proxy
    orgId: 1
    url: http://prometheus:9090
    isDefault: true
    editable: false
    version: 1
    jsonData:
      httpMethod: POST
      timeInterval: 15s

  - name: Loki / Main
    uid: loki-main
    type: loki
    access: proxy
    orgId: 1
    url: http://loki:3100
    isDefault: false
    editable: false
    version: 1

  - name: Tempo / Main
    uid: tempo-main
    type: tempo
    access: proxy
    orgId: 1
    url: http://tempo:3200
    isDefault: false
    editable: false
    version: 1
~~~

The URLs are **assumed internal service names** on a Docker/Kubernetes network; they do not exist automatically. To test them, Prometheus, Loki, and Tempo must run at those addresses or the URLs must be updated to real addresses reachable by the Grafana server.

### 4.2. Meaning of Key Fields

| Field | Meaning | Common Mistake |
| --- | --- | --- |
| `apiVersion: 1` | Provisioning format version | Confusing with Grafana/image version |
| `name` | Displayed data source name | Using display name as sole identifier in dashboards |
| `uid` | Stable data source identifier | UID changing across environments or recreates |
| `type` | Plugin/data source type | Picking wrong `prometheus`, `loki`, `tempo` |
| `access: proxy` | Grafana server sends requests to backend | Using `localhost`, pointing back at Grafana container |
| `orgId` | Target organization | Wrong org in multi-org setups |
| `url` | Backend endpoint seen from Grafana | URL reachable only from developer's laptop |
| `isDefault` | Default data source for organization | Marking multiple data sources as default |
| `editable` | Allow editing config via UI | Allowing edits leading to out-of-Git drift |
| `version` | Update ordering to reduce stale config overwrites across instances | Forgetting to bump version across multiple Grafana instances |
| `jsonData` | Non-secret plugin properties | Putting passwords in plain fields |
| `secureJsonData` | Sensitive properties protected by Grafana | Committing literal secrets to Git |

Not every data source must share the same version number. If deploying multiple Grafana instances, maintain consistent configuration versioning and ordered rollouts; `version` helps Grafana prevent older configs from overwriting newer ones in certain cases, though it does not replace deployment orchestration/locking.

### 4.3. Identify by UID, Not by Name

`Prometheus / Main` and `Metrics Production` may represent the same intended data source after a rename. Dashboard JSON referencing UID `prom-main` stays stable if admins keep the UID intact. Conversely, changing the UID breaks panels/variables/links pointing to the old UID.

Design UIDs deliberately: short, unique within a Grafana organization, and consistent between provisioning YAML and dashboard JSON. When one Grafana hosts multiple environments/tenants, consider per-environment UIDs to avoid mixing data; when each environment runs a separate Grafana instance, you can keep a consistent logical UID and vary the URL at deploy time.

### 4.4. Default Data Source and Scope

Set **only one meaningful default data source** per Grafana organization. For multi-signal dashboards, panels should specify data source UIDs explicitly so Loki/Tempo queries never accidentally hit Prometheus. Never rely on the default data source to hide missing data source UIDs in JSON.

## 5. Secrets, Authentication, and Environment Variables

### 5.1. Do Not Commit Credentials

If Prometheus requires HTTP Basic Authentication, use environment variables provided via your deployment's secret store:

~~~yaml
apiVersion: 1
datasources:
  - name: Prometheus / Protected
    uid: prom-protected
    type: prometheus
    access: proxy
    url: https://metrics.example.invalid
    basicAuth: true
    basicAuthUser: $PROM_DS_USER
    secureJsonData:
      basicAuthPassword: $PROM_DS_PASSWORD
    editable: false
~~~

`example.invalid` is an illustrative domain, not a real server. `$PROM_DS_USER` and `$PROM_DS_PASSWORD` must exist in the **Grafana process environment when provisioning runs**, not merely in the deployer's local terminal.

- Use Kubernetes Secrets, secret managers, or CI/CD secret injection.
- Never write tokens, passwords, or secret HTTP headers in plaintext YAML in Git.
- Restrict mount read permissions and Grafana organization/data source permissions.
- Never print secrets in pipeline logs, debug output, tickets, or screenshots.
- Verify the data source connection test after deploy; do not assume connectivity just because YAML is valid.

### 5.2. Environment Variables Expand at Provisioning Time

Grafana supports environment variable expansion in provisioning files; common syntax is `$VARIABLE` or `${VARIABLE}`. When values contain `$` or need nested handling, check expansion/escaping docs for your exact Grafana version, because a password containing `$` may be expanded unexpectedly. Avoid custom scripts that inject plaintext secrets into files and commit them.

Do not confuse Grafana provisioning variables with dashboard template variables like `$service` or Prometheus macros like `$__rate_interval`. They belong to **different processing stages**.

### 5.3. SecureJsonData and Real Permissions

`secureJsonData` protects how sensitive fields are stored inside Grafana; it **does not make a YAML file containing literal secrets safe**. Whenever a provisioning file is mounted, anyone with read access to the file can view literal values or placeholders. Use environment variables or secret mounts with proper permissions.

A successful data source connection test does not automatically guarantee users can query that data source. With Grafana RBAC/Enterprise/organizations and multi-tenant backends, verify Grafana data source permissions, backend credentials, and tenant boundaries.

## 6. Dashboard Provider: Mapping JSON Files into Grafana

### 6.1. YAML for Dashboard File Provisioning

Example `grafana/provisioning/dashboards/applications.yml`:

~~~yaml
apiVersion: 1

providers:
  - name: applications-from-git
    orgId: 1
    type: file
    folder: Applications
    disableDeletion: false
    updateIntervalSeconds: 30
    allowUiUpdates: false
    options:
      path: /var/lib/grafana/dashboards/applications
      foldersFromFilesStructure: false
~~~

Meaning:

- `name`: provider name identifying the sync source; must be unique within scope.
- `orgId`: target organization.
- `type: file`: reads dashboard JSON from a directory.
- `folder`: places dashboards into a Grafana folder, creating it if missing per provisioning behavior.
- `disableDeletion: false`: when a dashboard JSON is removed from the provisioned directory and Grafana syncs, the associated dashboard can be deleted from the DB. This action **must be intentional**.
- `updateIntervalSeconds: 30`: instructs Grafana to check for changes on a 30-second interval; actual latency depends on the system.
- `allowUiUpdates: false`: users should not edit Git-owned dashboards in the UI expecting permanent persistence.
- `options.path`: path **inside Grafana's runtime environment**, not an absolute path on a developer's laptop.
- `foldersFromFilesStructure: false`: organizes folders using the provider's `folder` rather than deriving folder structure from the filesystem.

### 6.2. Why Use 30-Second Polling?

Depending on Grafana version, short `updateIntervalSeconds` values may use filesystem watch events, whereas longer values use polling. In containers, Kubernetes ConfigMaps/symlinks or certain bind mounts do not always emit file-watch events reliably. Choosing 30 seconds is an **easy-to-observe lab value**, not a universal production standard; verify behavior for your deployed version and storage mount.

### 6.3. folder, folderUid, and Directory Structure

Providers typically support `folder` (display name) or `folderUid` (folder UID) depending on version/config. Never combine both assuming they are always compatible; pick the approach matching docs for your exact version. If enabling `foldersFromFilesStructure: true`, review constraints on `folder`/`folderUid` because folders will be derived from the filesystem.

Dashboards have their own UIDs, **folders can have their own UIDs**, and data sources have their own UIDs: these three UID types are not interchangeable. Placing a dashboard in a folder does not turn the folder into a data source.

### 6.4. Are UI Edits Persistent?

When dashboard JSON is managed by file provisioning, **the provisioning file remains the source of truth**. With `allowUiUpdates: true`, Grafana may allow saving edits to the database, yet **it does not write back to the JSON file**; when the file is re-provisioned, file contents can overwrite UI changes regardless of whether the JSON `version` field is higher or lower. With `allowUiUpdates: false`, maintain discipline by routing changes through Git and CI/CD.

Safe workflow: if a bug is spotted in the UI, fix the dashboard JSON in the repository, open a pull request, review, deploy, and verify—never treat clicking Save in the UI as a durable release.

## 7. Dashboard JSON: Referencing Data Sources by UID

### 7.1. Dashboard JSON and Provider YAML Are Separate Files

Dashboard JSON stores title, UID, panels, queries, field options, variables, and layout. Provider YAML only specifies how Grafana reads that JSON. A dashboard does not "automatically know" what Prometheus is if query/panel/data source references mismatch configuration.

Example `grafana/dashboards/applications/checkout-overview.json`:

~~~json
{
  "uid": "checkout-overview",
  "title": "Checkout / Overview",
  "tags": ["git-managed", "checkout"],
  "timezone": "browser",
  "schemaVersion": 40,
  "version": 1,
  "refresh": "30s",
  "time": {
    "from": "now-6h",
    "to": "now"
  },
  "templating": {
    "list": []
  },
  "panels": [
    {
      "id": 1,
      "title": "Prometheus scrape health (lab)",
      "type": "timeseries",
      "datasource": {
        "type": "prometheus",
        "uid": "prom-main"
      },
      "targets": [
        {
          "refId": "A",
          "expr": "up{job=\"prometheus\"}",
          "datasource": {
            "type": "prometheus",
            "uid": "prom-main"
          }
        }
      ],
      "gridPos": {
        "h": 8,
        "w": 24,
        "x": 0,
        "y": 0
      },
      "fieldConfig": {
        "defaults": {
          "unit": "none"
        },
        "overrides": []
      },
      "options": {
        "legend": {
          "displayMode": "list",
          "placement": "bottom"
        },
        "tooltip": {
          "mode": "single"
        }
      }
    }
  ]
}
~~~

This is a **minimal JSON for lab use**, not a guaranteed stable format across every Grafana version. `schemaVersion`, panel `options`, and data source references can change. The reliable production approach is to **create/export a dashboard from the exact target Grafana version**, place it in Git, normalize UID/data source references, and re-verify after import/provisioning.

### 7.2. Cross-Check Points

| Location in JSON | Value | Cross-Check Against |
| --- | --- | --- |
| Dashboard `uid` | `checkout-overview` | Must be unique in org, stable across syncs |
| `title` | Checkout / Overview | Display name, not a unique API key |
| `panels[].datasource.uid` | `prom-main` | `datasources[].uid` in data source YAML |
| `targets[].datasource.uid` | `prom-main` | Query target data source, avoiding wrong inheritance |
| `targets[].expr` | `up{job="prometheus"}` | Metric actually present in Prometheus |
| `time` | Last 6 hours | Initial default only; viewers can change time picker |
| `schemaVersion` | 40 in example | Valid export for deployed Grafana version |

If the data source UID in YAML is `prom-main` while JSON points to `prom-prod`, the panel may report "Data source not found" or fail to query. **Renaming `name` while keeping `uid`** is usually far less disruptive than changing a UID with many references.

### 7.3. Adding Panels for Loki or Tempo

As the dashboard grows, you can add a Logs panel using data source `loki-main` or data links to Tempo `tempo-main` once backends are configured. Never copy raw PromQL queries into a Loki data source; each data source has a different editor and query model.

Conceptual examples:

- Metrics panel: data source UID `prom-main`, PromQL `sum(rate(http_requests_total{service="checkout"}[5m]))`.
- Logs panel: data source UID `loki-main`, LogQL `{service_name="checkout"} |= "ERROR"`.
- Trace lookup: Tempo data source UID `tempo-main` used when clicking a trace ID/link; TraceQL is the query language for trace search.

Before publishing a multi-signal dashboard, inspect **every panel, target, variable query, annotation query, and data link**, as they can contain data source references outside the panel-level `datasource` field.

### 7.4. Do Not Let Database-Only Fields Dictate Identity

In imported/exported dashboard JSON, `id` can be an instance-dependent database ID. Do not use database IDs as stable keys across environments. **Dashboard UID** is the proper identifier for URLs, links, and provisioning. When exporting from UI/API, inspect and clean instance-specific fields by convention, without blindly removing fields still required by your version's schema.

## 8. Minimal Lab: Grafana + Self-Scraping Prometheus

### 8.1. Purpose and Prerequisites

This lab verifies the path **Git/files → provisioning → Prometheus data source → dashboard panel** without needing a real checkout application. The panel in section 7 queries `up{job="prometheus"}` to prove the data source works. The Loki/Tempo data sources in section 4 **will not connect** unless you deploy those two services separately; do not mark them PASS merely for being provisioned.

Command samples are practical guides, **not output executed inside this article**. Replace image tags with versions tested by your organization; never use `latest` in production.

### 8.2. Illustrative Compose File

At `observability-config/compose.yaml`:

~~~yaml
services:
  prometheus:
    image: prom/prometheus:v3.5.0
    command:
      - --config.file=/etc/prometheus/prometheus.yml
    ports:
      - "9090:9090"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro

  grafana:
    image: grafana/grafana:12.0.0
    depends_on:
      - prometheus
    ports:
      - "3000:3000"
    environment:
      GF_SECURITY_ADMIN_USER: admin
      GF_SECURITY_ADMIN_PASSWORD: ${GRAFANA_ADMIN_PASSWORD:?set-GRAFANA_ADMIN_PASSWORD}
    volumes:
      - ./grafana/provisioning:/etc/grafana/provisioning:ro
      - ./grafana/dashboards:/var/lib/grafana/dashboards:ro
~~~

Image tags here are pinned illustrative versions, not a guarantee of compatibility on every host or of being pulled/tested. Never put admin passwords in Git; `GRAFANA_ADMIN_PASSWORD` must be set in local env/secret manager. Avoid exposing these ports publicly without a reverse proxy/auth and proper policy.

### 8.3. Lab-Only Prometheus File

At `observability-config/prometheus.yml`:

~~~yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets:
          - prometheus:9090
~~~

Prometheus scrapes its own metrics endpoint; in queries, the `job` label is expected to be `prometheus`. This provides a simple metric source proving data source connectivity; do not use it as evidence that a checkout service emits telemetry.

### 8.4. Grafana Files to Place in Position

- `grafana/provisioning/datasources/observability.yml`: from section 4, or keep only the Prometheus data source for the minimal lab.
- `grafana/provisioning/dashboards/applications.yml`: from section 6.
- `grafana/dashboards/applications/checkout-overview.json`: from section 7.

**Important condition:** keeping all three Prometheus/Loki/Tempo data sources in the lab when only Prometheus is running will still create the Loki/Tempo objects in Grafana, yet their connection tests will fail. Require **Prometheus = PASS** only in the minimal lab. To test all three, deploy the matching backends and emit valid data.

### 8.5. Startup and Verification

Once all files and the local secret are in place, you can run:

~~~powershell
docker compose -f compose.yaml up -d
docker compose -f compose.yaml logs --tail 80 grafana
docker compose -f compose.yaml ps
~~~

Do not run these commands in production without reviewing Compose/ports/volumes and resource impact. To validate Compose interpolation, use Docker Compose validation mechanisms while avoiding posting secret-containing output to issues/chats.

Once containers are ready:

1. Open Grafana at `http://localhost:3000` from the Compose host.
2. Log in with the configured lab account.
3. Open Data sources and confirm `Prometheus / Main` has UID `prom-main`.
4. Verify connection to `http://prometheus:9090` from the Grafana container (do not use `localhost:9090` as server URL inside the container).
5. Open the dashboard in folder **Applications** with UID `checkout-overview`.
6. Confirm the "Prometheus scrape health (lab)" panel returns `up{job="prometheus"} = 1` after a successful scrape.
7. Check legend, time range, data source reference, and query using Query Inspector.
8. If `up` is empty or `0`, check Prometheus target status, scrape interval, network, and query labels before editing dashboard JSON.

**Lab PASS** means data source UID is right, JSON loaded cleanly, and a live Prometheus query returns data. This is **not yet a PASS for Loki/Tempo or checkout business metrics**.

### 8.6. Testing Change Sync

To confirm provisioning genuinely syncs from files:

1. Create a commit or temporary working-copy edit in the lab: change JSON `title` from "Checkout / Overview" to "Checkout / Overview — Lab".
2. Leave `uid` unchanged and keep the dashboard in the same folder/provider.
3. Wait for the `updateIntervalSeconds: 30` sync window and reload the UI if needed.
4. Confirm the title updated while query/data source UIDs stayed intact.
5. Restore the title from the Git JSON file and observe the dashboard revert after sync.

If the title does not update, inspect whether mounts reflect file changes, provider path, Grafana logs, permissions, and polling mechanics. **Never edit the dashboard in the UI and claim that proves file provisioning works.**

## 9. GitOps/CI Workflow for Dashboard Provisioning

### 9.1. Recommended Workflow

~~~mermaid
flowchart TD
  A[Propose data source/dashboard edit] --> B[Pull request]
  B --> C[Check YAML/JSON, UIDs, and secrets]
  C --> D{Validation PASS?}
  D -- No --> E[Return PR for fixes]
  D -- Yes --> F[Code review + approval]
  F --> G[Deploy staging configs]
  G --> H[Inspect provisioning logs and test panels]
  H --> I{Staging PASS?}
  I -- No --> J[Fix/revert commit, retest]
  I -- Yes --> K[Promote commit to production]
  K --> L[Verify data source health, dashboards, and permissions]
~~~

### 9.2. Static CI Checks

Before provisioning, CI can check:

- YAML parses cleanly with required `apiVersion`/keys.
- Dashboard JSON parses cleanly; no empty files or duplicate UIDs.
- Data source UIDs are unique within each organization.
- Dashboards reference provisioned data source UIDs or externally governed policies.
- Dashboards contain no developer `localhost`, credentials, tokens, or unintended staging endpoints.
- No dashboard JSON lacks `title`/`uid` or has duplicate panel `id`s within the same dashboard.
- Changes to `disableDeletion`, `prune`, or `deleteDatasources` undergo strict review.
- Versions/image tags and plugin types match staging version.

Example JSON/YAML checking tools:

~~~bash
jq -e . grafana/dashboards/applications/checkout-overview.json
yq e '.' grafana/provisioning/datasources/observability.yml
yq e '.' grafana/provisioning/dashboards/applications.yml
~~~

`jq` and `yq` are optional external tools, not Grafana requirements. These commands verify basic syntax only; **they do not prove** Grafana accepts the schema or that queries return data. Real CI should add tests matching the deployed Grafana version.

### 9.3. Staging Before Production

Minimum staging tests:

1. Start/reload Grafana with new provisioning files.
2. Check startup/provisioning logs for zero errors.
3. Data source list shows right UID/type/URL/org with credentials injected.
4. Dashboard title/UID/folder/panels appear.
5. Prometheus query returns time series; if integrating Loki/Tempo, test live queries/trace lookups.
6. Dashboard variables properly select `service`, `environment`, and `cluster`.
7. Data links/exemplars/trace-to-logs point to the right data source UID and tenant.
8. Viewer/Editor/Admin permissions match expectations; Viewers cannot edit configs.
9. If staging uses simulated metrics, compare results against known fixtures.

**Do not promote solely because CI lint is green.** Verify Grafana behavior post-provisioning and, for business dashboards, query accuracy.

## 10. Data Source References in Panels, Variables, Links, and Annotations

### 10.1. UIDs Can Appear in Many Places

Dashboard JSON rarely holds only one data source reference. Common places to check:

| Component | Purpose | Risk If UID Is Wrong |
| --- | --- | --- |
| Panel `datasource` | Panel's default source | Panel fails to query |
| Query target `datasource` | Source of a specific query | Mixed panel sends query to wrong backend |
| Query variable | Fetches options from data source | Empty variable or wrong service options |
| Annotation query | Loads events onto timeline | Release markers fail to appear |
| Data link / derived field | Jumps logs → traces/metrics | Opens wrong Tempo/Loki or wrong tenant |
| Exemplar trace link | Metric point → trace | Cannot open trace ID |
| Transformation query references | Consumes results from targets/fields | References wrong refId or misses fields |

When changing a data source UID, search every reference across organization-owned dashboards and update consistently. Never edit only `panels[0].datasource.uid` and declare the dashboard migrated.

### 10.2. Variables and Environments

A checkout dashboard may use `service`, `environment`, `cluster` variables. Live queries depend on the data source and actual metric labels. Provisioning does not automatically rename `service_name` to `service` or assign a Loki tenant to Prometheus.

PromQL example using template variables in a panel:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}"
    }[$__rate_interval]
  )
)
~~~

This example only works if the real data source has matching metrics/labels. With multi-value, choose formatting compatible with Grafana variable interpolation and Prometheus regex selectors; never reuse that exact macro blindly for Loki/Tempo/SQL without testing.

### 10.3. Do Not Depend on Default Source in Multi-Signal Dashboards

If a dashboard displays both Prometheus metrics and Loki logs, assign explicit UIDs to each target or component. `isDefault: true` only sets a fallback default; it does not turn PromQL into LogQL or switch data sources based on visualization type.

## 11. Updates, Rollback, and Idempotency

### 11.1. Stable Identifiers Are the Prerequisite

When Git updates queries/titles while keeping dashboard UID intact, provisioning updates the existing dashboard rather than creating a duplicate. If the UID changes, Grafana treats it as a separate dashboard, and the old dashboard's lifecycle depends on files/provider/deletion settings.

Practices:

- Keep dashboard UIDs stable per logical object; never use title as UID.
- Keep data source UIDs stable per logical target.
- Keep folder/provider ownership consistent.
- Never declare two JSON dashboards with the same UID in one Grafana organization.
- Never let two IaC systems simultaneously own the same UID without a reconciliation plan.

### 11.2. Rollback via Git

A configuration rollback should revert **Git-managed files** to a known-good commit/version and redeploy. For data source YAML, a reload/restart may be required; dashboard JSON file providers sync after the scan interval.

**Rolling back a dashboard query does not roll back the data source system.** If a Prometheus metric was renamed, reverting to old dashboard JSON might not make old queries work. Maintain compatibility windows between dashboards and telemetry schemas.

### 11.3. Low-Risk Change Order

If a data source UID must change:

1. Add the new data source with the new UID while keeping the old one during transition.
2. Update dashboard JSON, variables, annotations, and data links to reference the new UID.
3. Deploy to staging and verify queries and permissions.
4. Promote to production under control; monitor logs/health.
5. Delete the old data source only after confirming zero remaining references and preparing a rollback plan.

Never delete the old UID first before updating dashboards; doing so causes unnecessary outages.

## 12. Deleting Resources, Pruning, and Dashboard Loss Risks

### 12.1. disableDeletion Does Not Mean "Never Deleted"

With `disableDeletion: false` on a dashboard provider, removing a JSON file from the managed directory can cause Grafana to delete the dashboard from its database on sync. With `disableDeletion: true`, deletion on source removal is suppressed per flag semantics, yet the dashboard can become out-of-sync or orphaned.

For critical resources, review file-deletion PRs like a **migration**:

- Do users/bookmarks/alert links reference this dashboard?
- Is an export/backup needed before deletion?
- Is the UID still cited in runbooks, incident templates, or data links?
- Is there an archive/deprecation policy before deleting?

### 12.2. Data Source Deletion and Prune

Data source provisioning supports mechanisms like `deleteDatasources` or `prune` depending on version to declare deletions or clean up unprovisioned resources. These actions carry heavy impact: panels and alerts can lose their data source references.

**Illustrative** YAML snippet—**do not run on Grafana with live data without review**:

~~~yaml
apiVersion: 1
deleteDatasources:
  - name: Old Prometheus
    orgId: 1
~~~

`prune: true` can cause Grafana to delete data sources missing from the associated provisioning files per version semantics. Never enable prune blindly in environments where multiple systems manage data sources. Check behavior if a provisioning file is deleted, mis-mounted, or renamed; plan rollbacks and backups.

### 12.3. Detecting Drift

Drift is divergence between running Grafana state and desired state in Git. Sources of drift include:

- Someone editing a dashboard via UI/HTTP API.
- Manual edits to data source URL/credentials.
- ConfigMap/volume mounts failing to reflect a new commit.
- Multiple Grafana instances running mismatched configs/versions.
- Provisioning files failing to load due to parse errors or permissions.
- Another Terraform/Operator overwriting the same resource.

Compare Git commits, mounted files, Grafana logs, data source lists, and server dashboard JSON/UIDs. Never treat Git as the sole proof of live state.

## 13. Multiple Environments and Multiple Grafana Instances

### 13.1. Two Common Models

**Model A: Separate Grafana per environment.** Keep dashboard UIDs stable and share logical data source UIDs like `prom-main`, configuring separate URLs/credentials in staging vs. production. Advantage: easy JSON promotion without rewriting references.

**Model B: One Grafana for multiple environments.** Use distinct data source UIDs like `prom-staging`/`prom-production` or a single data source with explicit multi-tenancy/labels. Dashboard variables must constrain environment and tenant properly; prevent accidental cross-querying between production and staging.

Neither model is automatically safe: verify Grafana permissions, backend credentials, data source tenants, and dashboard query selectors.

### 13.2. Multiple Grafana Instances Sharing One Database

Instances sharing one Grafana database may temporarily run mismatched provisioning configs during rolling upgrades. For data source provisioning, `version` helps prevent older configs from overwriting newer ones. Still, deploy consistently; do not leave multiple instances creating/updating the same UID with conflicting configs long-term.

### 13.3. Ensure URLs Are Reachable from the Server

For server-side proxy data sources, `localhost` inside a Grafana container means **the Grafana container itself**, not the host or Prometheus container. In Compose, use service DNS like `http://prometheus:9090`; in Kubernetes, use appropriate namespace/cluster Service DNS. Check DNS/network policies/TLS/credentials per your actual architecture.

### 13.4. Mount Resources and Permissions

- Mount provisioning files read-only when Grafana does not need to write.
- Ensure the Grafana user has read permissions on directories, JSON, and YAML.
- Verify volume mounts target exact paths without an empty mount shadowing existing files.
- Never place plaintext API tokens/passwords inside dashboard JSON.
- Keep configurations reproducible across nodes; avoid manual copying onto a single instance.
- When swapping files atomically/via symlinks, verify watchers/polling and post-update logs.

## 14. When Provisioning Fails: Isolating by Layer

### 14.1. Diagnostic Table

| Symptom | Possible Cause | Check Before Fixing |
| --- | --- | --- |
| Grafana starts with no data source | YAML unmounted / not under `provisioning/datasources`, parse error, wrong org | Check container path, Grafana startup logs, YAML syntax |
| Data source exists yet fails queries | Wrong backend URL, DNS/TLS/credential error, tenant mismatch | Test server-side network, connection test, backend health |
| Data source has unexpected UID | Provisioning file uses different UID or object was created manually | Compare Grafana data source UID against YAML and JSON |
| Data source URL set to `localhost` in container | Localhost points to Grafana container | Switch to service DNS/endpoint reachable from Grafana |
| API/status 401 or 403 | Insufficient Grafana/backend credentials or permissions | Check RBAC, token scope, backend auth; never expose secrets |
| Data source using secret still fails auth | Env var absent at process startup, wrong expansion/escaping | Check secret injection and safe logs; restart/reload per version |
| Data source present, dashboard missing | Wrong provider YAML path, JSON dir unmounted | Check `options.path` and permissions |
| Dashboard imported into wrong folder | Unexpected `folder`/`folderUid` or `foldersFromFilesStructure` | Check loaded provider settings and folder UID |
| Dashboard shows "Data source not found" in panel | Data source UID in JSON differs from `datasources[].uid` | Compare every panel, target, and variable query |
| PromQL empty despite healthy data source | Missing metrics/labels/time range or scrape failure | Open Explore, query `up` and real metric, check Query Inspector |
| Logs panel returns no data | Loki not ingesting, wrong label selector, wrong tenant/token | Explore Loki, check stream labels, pipeline/retention |
| Tempo trace link fails | Wrong data source UID, trace ID, or mapping | Look up trace ID directly under right tenant and Tempo data source |
| Edited JSON yet Grafana unchanged | Mount not updated, provider not reloaded, file watch/poll inactive | Check file inside container, `updateIntervalSeconds`, and logs |
| Edited provider YAML yet dashboard uses old path | Provider config not reloaded/restarted | Perform controlled reload/restart and verify afterward |
| UI edit reverts to old value | File provisioning is source of truth | Edit JSON in Git and redeploy |
| Dashboard vanished after deploy | File deleted/UID changed or `disableDeletion: false` | Check diff, provider path, backups, deletion policy |
| Data source vanished unexpectedly | `deleteDatasources`/`prune` or competing config | Review PR, other provisioning sources, audit, rollback plan |
| Two nearly identical dashboards | UID changed or manual import occurred | Compare UID/title, find owner, pick source of truth |
| One Grafana node right, another wrong | Rolling upgrade or divergent file mounts/configs | Compare commit/config hash, Grafana version, provisioning logs per node |
| Dashboard JSON parses yet panels fail | Schema/plugin version mismatch | Re-export from target version, check Grafana logs and panel configs |
| Template variable lists wrong services | Wrong variable data source/label selector or All filter | Query Inspector; verify data source UID and scope |
| Production shows staging data | Wrong data source URL/tenant/variables | Check URL, backend identity, labels; treat as serious auth/scope issue |

### 14.2. Minimal-Modification Diagnostic Flow

~~~mermaid
flowchart TD
  A[Broken dashboard or data source] --> B{Files at exact path inside Grafana?}
  B -- No --> C[Check mount, path, permissions, and deployment artifact]
  B -- Yes --> D{Grafana logs show provisioning errors?}
  D -- Yes --> E[Fix YAML/JSON/schema/plugin and reload safely]
  D -- No --> F{Data source UID, type, URL, and org right?}
  F -- No --> G[Fix data source provisioning; verify references]
  F -- Yes --> H{Backend returns live data in Explore?}
  H -- No --> I[Check DNS, auth, tenant, scrape/ingest, and query]
  H -- Yes --> J[Check dashboard JSON panels, targets, variables, links]
  J --> K[Compare with Git commit, re-verify in staging]
  C --> K
  E --> K
  G --> K
  I --> K
~~~

### 14.3. Logs and State to Capture

For provisioning bugs, reports should include:

- Commit SHA/release of Grafana configuration.
- Grafana version, deployment instance, and namespace/organization.
- YAML/JSON file paths **inside Grafana's runtime environment**.
- Provider name, dashboard UID, data source UID, and folder.
- Relevant error messages from provisioning logs, with secrets redacted.
- Deploy time, restart/reload time, and dashboard check time.
- Test query + output from Explore/Query Inspector.
- Comparison against staging/previous commit state.

Avoid posting full environment dumps, container env output, or files containing `secureJsonData`/credentials to public issues.

## 15. As-Code Configuration Acceptance Matrix

### 15.1. Recommended Checks

| ID | Check | Expected | Classification |
| --- | --- | --- | --- |
| DAC-01 | Data sources YAML parses validly | Grafana reports no provisioning error | Mandatory |
| DAC-02 | Dashboards provider YAML parses validly | Provider reads right JSON directory | Mandatory |
| DAC-03 | Dashboard JSON parses and fits schema | Dashboard appears without error | Mandatory |
| DAC-04 | Data source UID | `prom-main`/`loki-main`/`tempo-main` per design | Mandatory when sources configured |
| DAC-05 | Dashboard UID | `checkout-overview` unchanged across updates | Mandatory |
| DAC-06 | Folder | `Applications` in right organization | Mandatory |
| DAC-07 | Live Prometheus query | `up{job="prometheus"}` returns expected in lab | Mandatory for lab |
| DAC-08 | Loki logs | Query returns data when Loki deployed | In-scope |
| DAC-09 | Tempo traces | ID lookup works when Tempo deployed | In-scope |
| DAC-10 | JSON file update | Title/query updates from Git sync cleanly | Mandatory |
| DAC-11 | UI drift | UI does not violate source-of-truth invariant | Mandatory |
| DAC-12 | Missing data source UID | Tests detect un-synced UID changes | Mandatory |
| DAC-13 | Wrong environment | Queries do not leak staging ↔ production | Mandatory |
| DAC-14 | Secret injection | No literal secrets in Git/logs | Mandatory |
| DAC-15 | Read-only viewer | No permissions to alter provisioning | Mandatory |
| DAC-16 | Commit rollback | Dashboard reverts to approved version | Mandatory |
| DAC-17 | Delete/prune review | Resource deletion approved with backup | When deleting |
| DAC-18 | Multi-instance consistency | Replicas use identical expected config | When replicated |

Never mark `DAC-08`/`DAC-09` PASS when Loki/Tempo are undeployed; mark **NOT TESTED (out of lab scope)**. Never treat Prometheus `up=1` as proof that checkout business dashboards or alerting are correct.

### 15.2. Distinguishing Static, Runtime Provisioning, and Data Validation

These three checks do not replace each other:

1. **Static validation:** YAML/JSON parsing, UID references, paths, no-secret scans, and CI rules.
2. **Runtime provisioning validation:** Grafana actually loads data sources/dashboards into the right org/folder/UID and handles updates.
3. **Data validation:** Prometheus/Loki/Tempo return data with right labels, time ranges, tenants, and query semantics.

A CI pipeline running only `jq`/`yq` proves document structure is valid—not that Grafana runs it. Conversely, seeing a dashboard in the UI does not prove Git is accurate if the dashboard was created manually.

### 15.3. Final Passing Criteria

The lab PASSES when: Prometheus data source is provisioned with the right UID; dashboard JSON appears in the right folder/UID; `up` returns live data; editing and rolling back JSON files produces predictable updates; zero provisioning errors or exposed credentials exist; and learners explicitly mark Loki/Tempo **not tested** when undeployed.

For production, add: access controls, backups, tenant isolation, high availability, audit/change approvals, compatibility checks, and business telemetry testing.

## 16. Lab A — Finding Bugs in Three Config Snippets

### 16.1. Problem Statement

A team has the following data source file:

~~~yaml
apiVersion: 1
datasources:
  - name: Prometheus / Staging
    uid: prom-staging
    type: prometheus
    access: proxy
    url: http://localhost:9090
    isDefault: true
    editable: true

  - name: Prometheus / Old
    uid: prom-old
    type: prometheus
    access: proxy
    url: http://prometheus-old:9090
    isDefault: true
~~~

Dashboard provider:

~~~yaml
apiVersion: 1
providers:
  - name: app-dashboard-files
    orgId: 1
    type: file
    folder: Applications
    disableDeletion: false
    updateIntervalSeconds: 30
    allowUiUpdates: true
    options:
      path: /var/lib/grafana/dashboards/wrong-directory
~~~

Panel target extracted from dashboard JSON:

~~~json
{
  "title": "Prometheus health",
  "type": "timeseries",
  "datasource": {
    "type": "prometheus",
    "uid": "prom-main"
  },
  "targets": [
    {
      "refId": "A",
      "expr": "up{job=\"prometheus\"}",
      "datasource": {
        "type": "prometheus",
        "uid": "prom-main"
      }
    }
  ]
}
~~~

Assume Grafana runs in a container on the same network as Prometheus at hostname `prometheus`, and the provider actually mounts dashboard JSON at `/var/lib/grafana/dashboards/applications`.

**Task:** identify at least six issues/risks; distinguish guaranteed bugs from environment-dependent risks. Propose a fix order that does not lose dashboards.

### 16.2. Solution Analysis

1. **Wrong UID:** data source provides `prom-staging` while JSON uses `prom-main`. Standardize UIDs per design.
2. **Wrong URL in container:** `http://localhost:9090` targets the Grafana container itself, not the Prometheus service; fix to a reachable service hostname.
3. **Two data sources marked default:** an organization must have only one reasonable default to avoid config conflicts.
4. **Wrong provider path:** `wrong-directory` is not the mounted folder; Grafana sees no JSON to provision.
5. **`allowUiUpdates: true`** creates false confidence that UI edits persist when files remain the source of truth; Git-owned dashboards normally use `false`.
6. **`editable: true`** on data sources increases drift risk; not a syntax error, yet requires policy and review.
7. **`disableDeletion: false`** deletes dashboards if source JSON disappears; valid choice, yet requires backup/deletion policies.
8. **`prom-old` data source** remains declared even if unused; audit references before deleting.
9. **Missing environment check:** the name "Staging" does not guarantee endpoints/metrics are truly staging; verify the target backend.
10. **JSON is only a panel snippet, not a full dashboard:** wrap it in a complete valid dashboard JSON with UID/title/panels/target scope.

**Fix order:** verify mounts/paths and backend URLs → verify data source UIDs → update dashboard references → test in staging → audit permissions and source-of-truth flags → only then clean up legacy resources. Never delete a data source before checking dependencies.

### 16.3. Critical Questions

- If JSON loads yet reports "Data source not found," check data source UID first or increase query timeout?
- If the UI allows Save and changes vanish later, is the bug in the database or in the ownership workflow?
- If a JSON file is deleted during a botched deploy, which flag determines whether the dashboard remains?
- When Docker containers are on different networks, is `http://prometheus:9090` still reachable?

**Passing criteria:** distinguish identifier/path/network errors from query errors; do not tweak credentials to fix a wrong UID; explain resource deletion risk when source files disappear.

## 17. Lab B — Safe Change Workflow and Rollback

### 17.1. Scenario

The checkout application team wants to rename their dashboard from `Checkout / Overview` to `Checkout / Service Health` and add a 5xx error ratio panel. The dashboard uses UID `checkout-overview` and Prometheus data source UID `prom-main`. The organization runs staging and production on two separate Grafana instances; Git is the source of truth.

### 17.2. Lab Steps

1. Create a branch and edit the right dashboard JSON file; keep `uid: checkout-overview`.
2. Add a Time series panel with a distinct `id` and PromQL target matching real metrics.
3. Keep data source UID `prom-main` in panel/query targets; never rename the data source just for one panel.
4. Verify Error ratio unit: raw 0–1 uses `Percent (0.0–1.0)`.
5. Run JSON/YAML validation, UID uniqueness checks, and no-secret scans.
6. Open a pull request to review queries/labels/time windows and on-call impact.
7. Deploy to staging and test the new panel against live data or known fixtures.
8. Promote the exact approved commit to production; confirm dashboard UID stays unchanged so users/bookmarks remain intact.
9. Suppose the new panel query is wrong: revert the commit and redeploy dashboard JSON; verify the panel returns to baseline.
10. Record commit, deploy time, Grafana version, data source UID, and runtime results.

### 17.3. Reference Query

Assuming metric `http_requests_total{service,code}` is a request counter and `code` has 3 digits:

~~~promql
sum(
  rate(
    http_requests_total{service="checkout", code=~"5.."}[5m]
  )
)
/
sum(
  rate(
    http_requests_total{service="checkout"}[5m]
  )
)
~~~

This query is illustrative only. If a dashboard covers multiple environments/clusters in one Prometheus data source, filter environment/cluster and keep numerator–denominator populations consistent. With zero traffic, the result may be No Data/NaN; never force it to 0% errors.

### 17.4. Expected Answers

- Dashboard and data source UIDs **do not change** when only title/queries change.
- PR has review, CI static checks, staging runtime verification, and production post-deploy verification.
- Mistakes are fixed via a new commit/revert rather than uncommitted UI edits.
- Query Inspector evidence confirms the final query and right data source.
- File-provisioned dashboard rollback does not rely on UI database `version`.
- Never claim a new panel accurately measures an SLO before confirming metric schemas and query windows.

**Passing criteria:** changes are reproducible on another Grafana instance with a rollback path that preserves UIDs/bookmarks and leaks no secrets.

## 18. Migrating Manual Dashboards to As-Code

### 18.1. Migration Plan

When an organization already has UI-created dashboards, do not delete and recreate them immediately:

1. Inventory dashboard UIDs, folders, data source references, and owners.
2. Pick one source of truth: Git file provisioning or Terraform/API/Operator, avoiding overlapping ownership.
3. Export dashboard JSON from the exact Grafana version (picking a format compatible with import/provisioning) and add it to the repository.
4. Inspect `id`/`uid`, dashboard title, panel IDs, variables, annotations, links, and required plugins.
5. Normalize data source UIDs to match data source YAML.
6. Place JSON into the directory specified by the dashboard provider.
7. Test in staging with compatible data sources; verify every panel/variable/link.
8. Transfer ownership from UI to Git during a change window; avoid simultaneous edits in both places.
9. Deploy to production and verify UIDs and bookmarks still work.
10. Monitor logs and drift across several releases; keep commits/backups for rollback.

### 18.2. Three Risky Migration Cases

- **UID changed during export/import:** old URLs and links break; keep the UID when updating the same object.
- **Data source referenced by legacy name:** imported JSON may contain references mismatched with new UIDs; verify beforehand.
- **Folders/plugins/permissions differ from staging:** dashboard loads, yet visualizations or data links behave differently; test runtime and permissions independently.

A provisioned dashboard can still depend on panel plugins and external data sources; as-code does not mean every dependency is bundled inside one JSON file.

## 19. Pre-Release Provisioning Checklist

- [ ] Problem metadata clear: Grafana environment, organization, service, owner, and Git commit.
- [ ] Single ownership mechanism chosen per dashboard/data source; Git file provisioning and Terraform do not write the same UID.
- [ ] Data source YAML valid: `apiVersion`, `uid`, `type`, `url`, `orgId` accurate.
- [ ] Prometheus, Loki, Tempo endpoints reachable from **Grafana server**, not just the browser.
- [ ] Auth/tenant headers and `secureJsonData` leak no secrets in Git/logs.
- [ ] Data source UIDs stable, with only one sensible default per organization.
- [ ] Dashboard provider YAML has right paths, `folder`/`folderUid`, organization, and file read permissions.
- [ ] `updateIntervalSeconds` fits mount type and sync mechanism.
- [ ] `allowUiUpdates` and `editable` align with Git ownership policy.
- [ ] `disableDeletion`, `deleteDatasources`, and `prune` reviewed as lifecycle decisions.
- [ ] Dashboard JSON has unique UIDs and valid title/panels/targets for the Grafana version.
- [ ] Data source UIDs across panels, query targets, variables, annotations, and links match provisioned UIDs.
- [ ] Queries verified in Explore/Query Inspector against real metrics/labels.
- [ ] No accidental mixing of staging and production data; tenant/RBAC accurate.
- [ ] CI runs static checks; PR has review and approval.
- [ ] Staging runtime provisioning and data validation PASS before production.
- [ ] Post-production deploy: Grafana logs, UID/folder, and health of every data source verified.
- [ ] Known rollback commit and post-rollback verification plan ready.
- [ ] Multi-instance consistency and config mounts verified if running multiple Grafana replicas.
- [ ] PASS/NOT TESTED claims reflect real backends; `up=1` not equated with the entire observability stack passing.
- [ ] Never run commands or modify production Grafana just because lab examples show Docker Compose commands.

**Conclusion:** Managing data sources and dashboards via file provisioning makes Grafana reproducible, reviewable, and rollback-capable from Git, but only when paths, UIDs, secrets, deletion lifecycles, and source data are controlled. Keep **data source YAML**, **dashboard provider YAML**, and **dashboard JSON** in their proper roles, keep UIDs stable, verify runtime post-deploy, and govern UI/HTTP API paths under clear ownership. **Provisioning synchronizes configuration; it does not replace live data monitoring or dashboard content testing.**

## 20. Official References

- Grafana — Provisioning: https://grafana.com/docs/grafana/latest/administration/provisioning/
- Grafana — Provisioning data sources: https://grafana.com/docs/grafana/latest/administration/provisioning/#data-sources
- Grafana — Provisioning dashboards: https://grafana.com/docs/grafana/latest/administration/provisioning/#dashboards
- Grafana — Dashboard JSON model: https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/view-dashboard-json-model/
- Grafana — Data sources: https://grafana.com/docs/grafana/latest/datasources/
- Grafana — Prometheus data source: https://grafana.com/docs/grafana/latest/datasources/prometheus/
- Grafana — Loki data source: https://grafana.com/docs/grafana/latest/datasources/loki/
- Grafana — Tempo data source: https://grafana.com/docs/grafana/latest/datasources/tempo/
- Grafana — HTTP API: https://grafana.com/docs/grafana/latest/developers/http_api/
- Grafana — Manage dashboard permissions: https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/
- Grafana — Provision alerting resources (distinct from dashboard provisioning): https://grafana.com/docs/grafana/latest/alerting/set-up/provision-alerting-resources/
- Prometheus — Querying basics: https://prometheus.io/docs/prometheus/latest/querying/basics/
- Docker — Compose documentation: https://docs.docker.com/compose/

Menu names, YAML fields, polling behavior, Grafana dashboard JSON models, provisioning reloads, and permissions can change by Grafana/plugin version. `latest` documentation URLs are reference starting points; when implementing, always cross-check **the exact running version**. All examples in this lesson are illustrative configurations, not results from a pre-tested Grafana/Prometheus/Loki/Tempo environment.
