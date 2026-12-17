# Distinguishing Link Sharing, Snapshots, and JSON Configuration Exports

A Grafana dashboard can be **shared via a link**, **captured as a snapshot**, or **exported as JSON configuration**. All three actions look similar in that they help others access a dashboard, yet they differ fundamentally in **the data sent, live freshness, access permissions, information exposure, and reusability**.

For example, the on-call team is investigating an error spike on the `checkout` service:
- Send an **internal link** so authorized colleagues open the dashboard and query the latest data.
- Send a **snapshot** so recipients view a captured state at the moment of the incident; a snapshot may be publicly accessible via URL and contains the exact captured metrics.
- **Export JSON** to hand off the dashboard definition to another Grafana instance or manage it via Git/provisioning; JSON describes panels, queries, variables, and transformations, not the full history of measured metrics.

This lesson belongs to the **Sharing and Access Control** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. Learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources; using **Explore, panels, variables, transformations, signal linking, access control, and provisioning** to investigate system incidents. This content focuses on choosing the right sharing format and protecting observability data.

> **Core Principle:** Sharing a **link** sends *an entry point to a running dashboard*; sharing a **snapshot** publishes *a captured view of observed data*; exporting **JSON** transfers *a blueprint to rebuild the dashboard*. Never treat these three formats as interchangeable merely because they all live under "Share/Export".

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the differences between an internal link, a snapshot, and dashboard JSON.
2. Choose the appropriate format for incident collaboration, status reporting, and configuration migration.
3. Distinguish **internal link**, **externally shared dashboard**, and **snapshot**.
4. Determine how authentication, folder/dashboard permissions, and datasource permissions affect someone opening a link.
5. Understand that an internal link opens a **live** dashboard whose results can change with time range, variables, and queries.
6. Understand that a snapshot retains **data captured at a point in time** and does not continue querying Prometheus/Loki/Tempo.
7. Understand that a snapshot strips queries and panel links yet **can still expose values, labels, and displayed text**.
8. Export Dashboard as code using the Classic or V2 Resource model when supported by the version.
9. Explain why JSON contains configuration/queries but **does not grant permissions or include backend metrics/logs/traces**.
10. Import JSON into another Grafana instance while reviewing datasource UIDs, variables, folders, dashboard UID, and plugin compatibility.
11. Use export/import and provisioning with a source of truth to avoid accidental dashboard overwrites.
12. Check for sensitive data before snapshotting/exporting or sharing outside the organization.
13. Use a Viewer role to verify link opening and datasource querying rather than assuming a link grants permissions.
14. Diagnose 403, 404, No data, expired snapshots, and JSON import missing-datasource errors.
15. Follow safe sharing procedures and acceptance criteria.

## 2. Quick Comparison of the Three Methods

| Criterion | Internal link | Snapshot | Dashboard JSON export |
|---|---|---|---|
| Purpose | Let authorized users view the dashboard together | Share a captured state | Transfer/store the dashboard **definition** |
| Returned data | Dashboard queries backend on open/refresh | Displayed data recorded at creation time | Panel, query, variable, and layout configuration |
| Live updates? | **Yes**, per query, range, and refresh | **No**, does not query new data automatically | **Not** a data artifact; queries again after import |
| Audience | Authenticated users with matching permissions | Anyone with the snapshot link if published link-accessible | File recipient, though Grafana is needed to import/run |
| Needs dashboard/datasource permissions? | Yes, per RBAC and config | Usually not required to view a published snapshot | May be required when importing/running on target instance |
| Contains PromQL/LogQL/TraceQL queries? | Yes in dashboard config when opened with permissions | Grafana attempts to strip queries and panel links from the capture | **May contain** full queries, labels, and datasource references |
| Carries historical metrics? | Not in the URL; dashboard queries backend data | **Contains captured data**, not the whole backend | **No**; it is a definition, not a data warehouse export |
| Main risks | Recipient lacks permissions; wrong link/time range; sensitive live data | Directly exposing sensitive values/labels to anyone with the URL | Exposing queries, system structure, URLs/labels/metadata; overwrites on import |
| Expiration management? | Session/permissions and access depend on system | Has expiration options when creating snapshot | No automatic TTL; file persists until deleted |
| Interactive? | Yes, depending on role and configuration | Can interact with captured data within snapshot limits, no live queries | Only after importing and binding compatible datasources |
| Suitable for migration/GitOps | Not suitable | Not suitable | **Suitable**, if schema/version handled properly |
| Sharing with outsiders lacking accounts | Not via standard internal mechanisms | Possible, but requires data and policy approval | Not a mechanism for granting live data access |

**Key distinction:** A snapshot often looks like a working dashboard, yet its underlying dataset is fixed. JSON can contain extensive design details without any measured values from an incident. An internal link can open the exact same dashboard with newer data than what the sender originally saw.

### 2.1. Three-Recipient Example

| Recipient | Need | Appropriate method |
|---|---|---|
| On-call teammate | View current HTTP 5xx errors, change filters, open Explore | Internal link with appropriate Viewer/Editor permissions |
| External party approved to view **approved evidence** | See metric state in the incident window without querying backends | Snapshot with expiration and reviewed content |
| Platform team migrating dashboard from staging to production | Rebuild panels, variables, and datasource bindings | JSON export/import or provisioning |
| Security reviewer | Audit queries/labels/permissions and source of truth | Inspected JSON over a protected internal channel |
| Partner needing controlled live data | View an approved dashboard without an internal account | Consider a dedicated externally shared dashboard (not confusing internal link/snapshot), under specific policy |

## 3. Sharing Model: Where Does the Data Live?

```mermaid
flowchart TD
    A["Current Grafana dashboard"] --> B["Share internally: URL"]
    A --> C["Share snapshot: captured view/data"]
    A --> D["Export as code: JSON/YAML definition"]
    B --> E["Recipient logs in / has permissions"]
    E --> F["Grafana queries Prometheus/Loki/Tempo on open"]
    C --> G["Anyone with snapshot URL views captured data"]
    D --> H["Import / Git / Provisioning"]
    H --> I["Target Grafana + datasources/plugins/permissions"]
    I --> J["Queries backends connected at target"]
```

The model shows three distinct artifacts:
- **Internal URL:** points to a dashboard/panel on a Grafana instance; carries neither permissions nor datasets.
- **Snapshot:** a copy holding displayed data, typically a published resource with its own URL and lifespan.
- **Configuration JSON:** a document describing how Grafana builds the dashboard and queries sources; requires a runtime environment to recreate the experience.

When explaining to newcomers, an effective check question is: **"After sending, can the recipient see new data points generated 10 minutes later?"** With an internal link (and active source/refresh), usually yes. With a snapshot, no. With a standalone JSON file, no; an imported dashboard can query new data once properly configured.

## 4. Internal Link Sharing

### 4.1. Steps in the Grafana UI

In newer Grafana versions, the general workflow:

1. Open the dashboard to share.
2. **Save** any pending edits before generating the link.
3. Select **Share → Share internally** on the toolbar (or Share link depending on version).
4. Check **Lock time range**: convert the current relative range to an absolute range if colleagues should inspect the exact incident period.
5. Optionally toggle **Shorten link**.
6. Choose theme if supported by the UI.
7. Copy the link and send it through an approved internal channel.
8. Test-open with a Viewer-privileged account to verify.

Do not grant Editor to recipients if they only need to view. If they need to edit the dashboard, administrators must evaluate folder/dashboard permissions separately.

### 4.2. A Link Is a URL, Not an Access Permit

Illustrative URL example:

```text
https://grafana.example.invalid/d/checkout-red/checkout?orgId=1&from=1733396400000&to=1733400000000&var-environment=production&var-service=checkout
```

This is a **URL template**; the `example.invalid` domain is unreachable. Actual dashboard UID, slug, organization, variables, timestamps, and URL depend on the instance. Never use illustrative timestamps to investigate a real incident.

Recipients typically must:
- Have network/SSO reachability to the Grafana instance.
- Log in if the instance requires authentication.
- Have dashboard/folder View permission and datasource query permission under the actual RBAC model.
- Belong to the right organization/tenant when multi-tenancy is used.

If permissions are missing, they may see 403, dashboard not found, or panel No data. **Sending a link grants no new permissions.**

### 4.3. Relative Time Differs from Absolute Time

A link can store the time range in two ways:
- **Relative:** `from=now-1h` and `to=now`, showing the most recent hour each time the recipient opens it.
- **Absolute:** `from`/`to` as concrete timestamps (typically epoch milliseconds), letting recipients see the exact same incident window even days later.

For instance, if you send a link at 10:00 with relative `Last 1 hour`, a recipient opening it at 15:00 will likely see 14:00–15:00, not 09:00–10:00. For incident analysis needing reproducible evidence, enable Lock time range or pass absolute timestamps.

The time range in a URL does not freeze **underlying data**: if metrics/logs/traces are backfilled, downsampled, or expire retention, results for the same time range may change.

### 4.4. Variables Carried with the Link

A dashboard may use:
- `var-service=checkout`
- `var-environment=production`
- `var-region=ap-southeast-1`

When copying the link, confirm the recipient receives the intended variable values rather than dashboard defaults. For multi-value variables, Grafana uses specific URL conventions for passing multiple values; verify the URL generated by the actual UI instead of assembling unencoded strings by hand.

Never place tokens, passwords, request bodies, trace IDs containing sensitive data, or personal information in URLs; URLs can appear in browser history, proxy logs, and chat tools.

### 4.5. Linking a Single Panel Instead of the Whole Dashboard

If you only need to highlight an abnormal p95 latency:
1. Open the panel's action menu.
2. Select **Share link** or **Share internally** depending on version.
3. Choose whether to lock the time range.
4. Copy the panel link.
5. Verify the recipient has access to the corresponding dashboard and datasource.

A panel link typically directs the recipient to the panel in dashboard context without creating a new data export resource. If immutable evidence is required, an internal panel link still does not replace a snapshot.

### 4.6. When Should You Use a Link?

Choose a link when **live collaboration** is needed:
- On-call engineers jointly watching rising HTTP 5xx errors.
- Analysts wanting to change service/route filters.
- Colleagues needing to open Explore to inspect PromQL/LogQL/TraceQL.
- Checking fresh data or pivoting metrics → logs → traces.

Before sharing, confirm **recipient permissions**, **time range**, **variables**, **dashboard is Saved**, **source still has retention**, and **visible information does not exceed what the recipient is authorized to see**.

## 5. Externally Shared Dashboards Are Neither Internal Links Nor Snapshots

Grafana also supports **Share externally** (previously often called **Public dashboards**), depending on version, edition, permissions, and enabled features. This provides a mechanism to **share a read-only dashboard outside the organization** under dedicated settings.

Distinguish clearly:
- **Internal link:** requires view permissions inside the Grafana instance; sending the link does not allow outsiders to access it.
- **Snapshot:** data is captured and fixed; does not query live backends.
- **Externally shared dashboard:** anyone with the external URL can view the shared dashboard, and the backend can still execute the dashboard's **saved queries** under the sharing mechanism; this is not a snapshot.
- **JSON export:** dashboard definition for importing, not a live access channel.

### 5.1. Risks of Sharing Externally

Externally shared dashboards can:
- Expose data to anyone possessing the URL.
- Allow recipients to change the time range if enabled; data from older/newer periods may be exposed.
- Increase backend query load from views/refreshes.
- Contain annotations or labels with details that should not be shared.
- Prevent running arbitrary queries via the public view, yet **queries saved in the dashboard still access live data**.

Do not enable Share externally on a production dashboard containing internal labels, log lines, sensitive service names, or user data simply because a recipient lacks an account. Review content, datasource policies, owner approval, pause/revoke capability, and usage monitoring.

### 5.2. Permission to Enable Share Externally

The ability to create an external share does not belong to every Viewer/Editor by default. Depending on Grafana configuration and RBAC, appropriate roles/permissions are needed (such as admin rights or public dashboard management permissions). For sharing with **specific people**, feature availability and status vary across Cloud/Enterprise and versions. Check what is available in your running UI/docs before instructing recipients.

**Rule:** Do not use "Share link" loosely when the goal involves internal or external data; explicitly specify **internal, external, or snapshot**.

## 6. Snapshot: Captured View with Data, Not Live

### 6.1. What Does a Snapshot Actually Contain?

A dashboard/panel snapshot carries **the data displayed** at creation time and retains limited viewing/interaction capabilities over that data. It does not keep querying Prometheus/Loki/Tempo to self-update. Grafana attempts to **strip queries and panel links** from snapshots to reduce exposure of sensitive configuration.

However, a snapshot **is not an anonymized or unconditionally safe artifact**. It can still contain:
- Metric values, spike timestamps, series names, and labels such as service/cluster/pod.
- Legends, tables, and displayed fields.
- Text panels, annotations, or titles with internal details, depending on captured content.
- Clues to system topology and operational patterns inferred from visible data.

Anyone with the snapshot URL can view the published data without needing permissions on the original dashboard. Thus a snapshot can **strip queries while still leaking real data**.

### 6.2. A Snapshot Is Not a PNG Screenshot

| Term | Characteristics |
|---|---|
| Grafana Snapshot | Captured data and panel state, allowing limited interaction inside the snapshot |
| Screenshot/PNG | Raster image, no underlying interactive data frames |
| PDF/report | Rendered document/report; feature availability varies by edition |
| Internal link | Opens live dashboard under access controls |
| Dashboard JSON | Importable/provisionable configuration, not a data snapshot |

If the requirement is **immutable evidence** for an incident, a snapshot may fit better than a link; if the requirement is sequentially inspecting newly arriving log lines and traces, a snapshot is unsuitable.

### 6.3. Creating a Snapshot via UI

Typical workflow:
1. Open the dashboard to capture.
2. Save edits needed in the shared copy.
3. Select the exact **absolute** time range and variables.
4. Check panels, legends/tables/text for sensitive data.
5. Select **Share → Share snapshot**.
6. Give a descriptive snapshot name without leaking secrets.
7. Select an appropriate **Expiration**, such as one hour, one day, one week, or never if policy allows.
8. Choose to publish to the local instance or an external snapshot service if available and permitted.
9. Copy the link, verify it appropriately, and send over an approved channel.
10. Record owner, purpose, and how to delete/revoke when no longer needed.

Some environments (notably Grafana Cloud) may disable publishing to `snapshots.raintank.io` by default; plugins/custom panels may not support publishing to external snapshot services. If the UI lacks the button, check edition, permissions, and configuration rather than assuming every deployment behaves identically.

### 6.4. Expiration and Deleting Snapshots

Expiration is the **lifespan of the snapshot copy**, not the TTL of the underlying Prometheus/Loki/Tempo data. A saved snapshot can keep showing captured data after the original backend data ages out of retention, until the snapshot expires or is deleted.

In Grafana, snapshots can be managed under **Dashboards → Snapshots** depending on version, where you can verify the exact URL and delete copies no longer needed. If data was copied/screenshotted by someone before deletion, revoking/deleting **cannot recall copies outside the system**.

### 6.5. Pre-Publication Safeguards

Before taking a snapshot:
- Narrow the time range to the exact incident window, avoiding exposing an entire month/quarter.
- Restrict service/tenant/region and remove unrelated panels.
- Inspect legend labels, log messages, trace attributes, Text panels, and annotations.
- Test on synthetic/sandbox data in lab exercises.
- Verify whether the recipient truly needs the data capture or just a redacted report.
- Do not choose `Never` unless required and approved.
- Keep a record of where it was published, expiry, and responsible owner.

**Never publish public snapshots of raw production logs/traces containing PII, tokens, session identifiers, or sensitive content.**

## 7. Exporting Dashboard Configuration as JSON

### 7.1. JSON Is a "Dashboard Recipe," Not a "Data Capture"

Grafana represents dashboards using a configuration model. A JSON export can describe:
- `title`, `uid`, dashboard tags, timezone, and metadata attributes.
- Panels: position, size, visualization type, field options, thresholds, and overrides.
- Targets/queries: PromQL, LogQL, TraceQL, or datasource-specific queries.
- Datasource references: name/UID/type depending on schema.
- Variables/templating and default values.
- Transformations, annotations, data links, dashboard links, and refresh settings.

A JSON file **does not copy Prometheus TSDB, Loki logs, or Tempo traces**. After importing, the target Grafana must have compatible datasources and query permissions for panels to show numbers.

A JSON export can still reveal sensitive operational details despite lacking raw metrics: internal routes, service names, queries, clusters/namespaces, label value lists, URLs in data links, and hardcoded values in Text panels/variables. **Never assume JSON export automatically strips all secrets; always review the file.**

### 7.2. Export as Code in Newer Grafana Versions

General steps:
1. Open the desired dashboard.
2. Save edits you want included in the export file.
3. On the toolbar, select **Export → Export as code** (or the JSON model/Export path for your version).
4. Choose **Model**: `Classic` or `V2 Resource` if supported by the UI.
5. With `V2 Resource`, `JSON` or `YAML` formats may be available.
6. If moving to another Grafana instance, consider enabling **Share dashboard with another instance** to strip instance-specific details per UI behavior.
7. Download the file or Copy to clipboard.
8. Store it appropriately, run a security review, and document version/schema/datasource assumptions.

Not every Grafana version has these exact buttons/options. Older versions call this **Export JSON** under Dashboard settings or JSON Model. Rely on your live UI and actual version documentation.

### 7.3. Classic vs. V2 Resource Differences

| Model | Characteristics | When to choose |
|---|---|---|
| **Classic** | Traditional dashboard JSON, typically containing `panels`, `templating`, `schemaVersion` | Compatibility with older tools/Grafana or community sharing needing Classic |
| **V2 Resource** | Newer resource model with Kubernetes-style structure, supporting newer features/layouts | When instance/toolchain supports it and the project adopts modern dashboard-as-code |
| **V1 Resource** | Kubernetes-style wrapper around Classic model, present in certain APIs/versions | When integrating with systems enforcing matching API/schema constraints |

Schemas **cannot be treated as interchangeable JSON shapes**. Do not arbitrarily delete fields to "translate" V2 to Classic or vice versa. For migrations/GitOps tooling, choose the model matching your team's Grafana version, API, and provisioning workflow.

### 7.4. Classic JSON Skeleton Example

Minimal example to recognize structure, **not a complete production file**:

```json
{
  "id": null,
  "uid": "checkout-red",
  "title": "Checkout RED",
  "schemaVersion": 40,
  "version": 1,
  "panels": [
    {
      "id": 1,
      "type": "timeseries",
      "title": "HTTP requests per second",
      "datasource": {
        "type": "prometheus",
        "uid": "prom-main"
      },
      "targets": [
        {
          "refId": "A",
          "expr": "sum(rate(http_server_requests_total{service=\"checkout\"}[5m]))"
        }
      ],
      "gridPos": {
        "x": 0,
        "y": 0,
        "w": 12,
        "h": 8
      }
    }
  ],
  "templating": {
    "list": []
  }
}
```

Key things to read:
- `uid` is the dashboard identifier used in URLs; if preserved on a target instance that already has a dashboard with the same UID, assess update/overwrite risks.
- `datasource.uid` references a source on the target instance; `prom-main` is illustrative only and does not create a Prometheus datasource.
- `targets[].expr` holds the query: the export **reveals** what Grafana queries.
- `panels` and `gridPos` describe panel type and layout, not actual time series.
- `id` is an internal numeric ID field in Classic; import conventions may require handling it.
- `schemaVersion` is schema version metadata; it does not guarantee newer features run on older Grafana versions.

Do not copy this skeleton and expect an import to preserve full panel options across versions. The reliable approach is exporting from an actual Grafana instance, reviewing the exported file, and test-importing into the target environment.

### 7.5. Structural V2 Resource Example

The V2 model differs from Classic and can include Kubernetes-style fields:

```json
{
  "apiVersion": "dashboard.grafana.app/v2",
  "kind": "Dashboard",
  "metadata": {
    "name": "checkout-red"
  },
  "spec": {
    "title": "Checkout RED"
  }
}
```

This example **illustrates structural intent** and is not claimed to be a complete, valid V2 manifest for import. Exact `apiVersion` and full `spec` structure must come from schemas/docs and Export as code output from your actual Grafana version.

### 7.6. "Export JSON" Differs from "Export CSV / Raw Data"

If the recipient needs **numbers**:
- Use data export in the panel/Inspect Data (CSV or supported formats), backend API/queries, reports, or snapshots per policy.
- Dashboard JSON export contains configuration only.
- CSV/metric extracts are actual data and may be sensitive; check permissions and purpose.

Never send dashboard JSON claiming it holds incident latency numbers; when imported into a Grafana instance not connected to Prometheus, panels will show No data.

## 8. Importing JSON into Another Grafana Instance

### 8.1. Dashboard Import Steps

In the target Grafana instance:
1. Ensure you have permission to create/import dashboards in the target folder.
2. Open **Dashboards → New → Import dashboard** (UI wording varies by version).
3. Upload the JSON file or paste JSON.
4. Wait for Grafana to parse the file and display title, UID, and inputs/datasource references.
5. Choose **folder**, title/UID if needed; map corresponding datasources when prompted by the UI.
6. Check for UID collisions with existing dashboards.
7. Import into a test environment first if the dashboard is critical.
8. Open the new dashboard and inspect panels and query results.
9. Verify variables, transformations, annotations, data links, permissions, and refresh.
10. Save/reload and confirm the final result.

Importing does not automatically create source query permissions or recreate datasource configurations, credentials, plugins, and recording rules referenced by the file. If missing, configure them separately per authorized procedure.

### 8.2. Datasource Name, Type, and UID

A dashboard may reference:
- Prometheus datasource UID `prom-main` for metrics.
- Loki datasource UID `loki-logs` for logs.
- Tempo datasource UID `tempo-traces` for traces.

On the target Grafana, these UIDs might be `prom-prod-2`, `logs-main`, or `tracing-main`. When importing:
- Map datasources by **type, purpose, tenant, and environment**, not just similar names.
- Test queries in each panel type.
- Check correlations/linking across metrics, logs, and traces.
- Do not bind a production dashboard to a staging datasource just to make No data go away.
- Document mappings in handoff notes or provisioning configs.

### 8.3. Variables, Transforms, and Plugins

JSON may import cleanly while panels still error or misbehave if:
- Variable queries rely on labels absent from the target backend.
- Custom datasource plugins are missing or differ in version.
- Transformations reference outdated field names.
- PromQL/LogQL/TraceQL use metric/field names that do not exist.
- Data links point to dashboard UIDs or external domains from the source instance.
- Layout/visualization options are unsupported in the target version.

A technically successful import **does not mean the dashboard is numerically valid**. Test with the same service/time range against the target environment's backend.

### 8.4. UIDs and Overwrite Risk

`uid` keeps dashboard URLs stable across deployments when intentionally preserved. However, importing into an instance where the same UID exists can trigger conflicts, confirmation prompts, or overwrites depending on workflow. Rules:
- **Updating a managed dashboard:** preserve UID per source of truth, review diffs, and follow a release process.
- **Creating a test copy:** change UID/name/folder accordingly so you never accidentally overwrite a production dashboard.
- **Migrating instances:** ensure the UID does not collide with another dashboard or plan the replacement explicitly.

Do not rely solely on `title` to identify a dashboard. Two dashboards can share the same title, whereas the UID is the critical identifier in URLs and APIs.

## 9. JSON Export and Provisioning / GitOps

Sharing JSON is the first step toward a repeatable **dashboard-as-code** workflow.

### 9.1. Source of Truth

A safe workflow:
1. Export the dashboard from test Grafana or edit the managed source.
2. Review JSON: panels, queries, secrets, default variables, links, UID/schema.
3. Commit to the appropriate repository with versioning and a pull request.
4. Have it reviewed by the dashboard owner and data source owner.
5. Deploy via provisioning/Terraform/API/Git Sync per organization standards.
6. Verify on the target Grafana with the right datasources, permissions, and time range.
7. Run post-deploy readback checks rather than trusting pipeline exit codes alone.

Do not treat a JSON file pasted in chat as the source of truth if the dashboard is managed through a repository.

### 9.2. Provisioned Dashboards and UI Edits

With provisioning files:
- Dashboards are built from file/source definitions.
- If `allowUiUpdates` is disabled, the UI may block saving edits.
- If `allowUiUpdates` is enabled, UI edits save to the Grafana database, yet **do not write back automatically** to the provisioning source.
- On the next source file change, Grafana may overwrite the UI-edited copy.

Therefore, an ad-hoc imported dashboard and a provisioned production source-of-truth dashboard have different lifecycles. Always bring changes back to the true source before releasing.

### 9.3. Do Not Confuse Export with a Full Backup

Dashboard JSON **does not replace** a full Grafana backup:
- Does not back up datasource credentials, `secureJsonData`, or org/permission policies.
- Does not back up all alerting contact points, service accounts, Teams, plugin binaries, or database config.
- Does not contain Prometheus/Loki/Tempo historical data.
- Does not guarantee matching retention/tenant/backends at the destination.

For disaster recovery, you need multi-component backup/provisioning plans, not just a JSON file.

### 9.4. Managing Differences Between Classic and V2

Within a workflow, document:
- Source and target Grafana versions.
- Exported schema/model.
- Whether tools/APIs accept Classic or V2.
- Minimum required plugins.
- Datasource mapping.
- UID retention/change rules.
- Tolerance for UI/layout differences after import.

Do not reformat a file just to make it look "prettier" if the deployment pipeline does not support that format.

## 10. Permissions: Having a Link Does Not Guarantee Having Data

### 10.1. Roles and Control Layers

For internal links, permissions can live at multiple layers:

| Layer | Control example | Question to check |
|---|---|---|
| Authentication | SSO/local login | Has the recipient logged into the right organization? |
| Organization role | Viewer, Editor, Admin | What does their current role permit? |
| Folder permissions | Inherited View/Edit/Admin | Do they have permission to view the folder holding the dashboard? |
| Dashboard permissions | Specific grants if supported/configured | Are there additional restrictions or grants? |
| Datasource permissions | Source query permissions in Cloud/Enterprise/RBAC setups | Can the recipient query Prometheus/Loki/Tempo? |
| Backend tenancy | Headers/tenants/service accounts | Do queries reach the right tenant/environment? |
| Network/access policy | VPN, IP allowlist, proxy | Is the link reachable from the recipient's network? |

In many setups, Viewers can **view dashboards** and query datasources yet **do not have permission to edit or open Explore** by default. Do not write instructions telling "Viewers to open Explore" without verifying roles/permissions; nor grant Editor just to view a dashboard.

### 10.2. Folder Inheritance

Folder permissions generally cascade down to dashboards and subfolders. A higher inherited permission cannot necessarily be downgraded via a narrower specific permission. Therefore, to restrict sharing on a dashboard:
- Check role, folder, and dashboard permissions together.
- Test with a real user having the exact target permissions.
- For sensitive data, place dashboards in appropriately bounded folders from the outset.

Do not move a dashboard from a controlled folder to an open folder simply because a shared link returned 403.

### 10.3. Dashboard View Rights Differ from Raw Data Rights

A Viewer might look at a summary panel without automatically having arbitrary query rights across sensitive datasources. Exact permission models depend on Grafana edition and backend integration. Never use dashboard sharing to bypass datasource permissions/tenant boundaries.

If logs contain PII or traces carry sensitive span attributes:
- Audit datasource query access.
- Restrict panel scope.
- Use transformations/filters for presentation, but **do not treat them as a data-access security boundary**.
- Enforce permissions at the datasource/backend per platform capabilities.

### 10.4. 403 Permissions vs. Panel No Data

When a recipient opens a link:
- If the dashboard returns 403: check folder/dashboard access and organization.
- If the dashboard opens but panels query-error: check datasource permissions/tenant and query errors.
- If the dashboard is not found: check UID, host, organization, and whether it was deleted/moved.
- If the viewer sees empty results while the creator sees data: compare time range, variables, permissions/query scope, and tenancy.

Do not mistake a query permission error for "no metrics exist."

## 11. Checking for Sensitive Data Before Sharing

### 11.1. Sensitive Data and Metadata

In observability, sensitive information goes beyond passwords:
- Service/cluster/host names, namespaces, and internal routes.
- Call-graph structures, dependencies, and deployment topology.
- Error messages, SQL statements, stack traces, and customer identifiers.
- Log messages/trace attributes with PII, tokens, or URLs containing access parameters.
- Incident details, error budgets, SLOs, and system capacity.
- Query labels/regexes or dashboard notes revealing security architecture.

A **snapshot** mainly exposes captured data; **JSON** mainly exposes configuration/queries and static text; an **internal link** exposes whatever data authorized users can query over time.

### 11.2. Format-Specific Review Checklist

| Format | What to review before sending |
|---|---|
| Internal link | Recipient, folder/datasource permissions, service/tenant/time range, channel |
| Snapshot | Displayed values/labels, raw logs/traces, publish location, expiry, revoke path |
| JSON | Query literals, datasource references, hardcoded URLs, variables/defaults, UID, Text panels |
| External shared dashboard | Public read-only live data, viewing window, annotation exposure, query load, revoke |
| CSV/PDF/PNG | Rendered/exported data, fields, personal info, storage location, and retention |

Never label something "secured" merely because a Grafana snapshot strips queries. If recipients can see customer IDs inside log lines or series labels, data has still been shared.

### 11.3. Redaction Must Happen Before Publication

For sensitive datasets:
- Use a sandbox dashboard or pre-anonymized source.
- Remove unnecessary panels/fields/labels.
- Inspect legends, tooltips, table rows, annotations, and Text panels.
- Avoid trace/log exemplars linking to confidential IDs.
- If exporting JSON, run a static data and query-literal review per internal procedure.
- Send only through approved channels, applying least privilege and retention policies.

Do not create a production snapshot hoping later deletion will recall already downloaded/copied copies.

## 12. Time Ranges, Variables, and Evidence Reproducibility

### 12.1. Three Definitions of "Same Dashboard"

There are at least three interpretations:
- **Same configuration:** identical JSON.
- **Same path:** link to the same UID/panel, though runtime data may differ.
- **Same captured state:** a snapshot fixing results at creation time.

During incident reviews, specify which kind the recipient is viewing.

### 12.2. Making Links More Reproducible

When sending an internal link for investigation:
1. Choose an **absolute time range** instead of relative if comparing the same window.
2. Note the timezone or use UTC in records.
3. Select the exact service/environment/region/route.
4. Save dashboard edits before copying.
5. Test-open as a Viewer.
6. Note that data can be backfilled or expire retention.

A link with an absolute range **does not guarantee data will not change**. It only locks the query's time boundaries.

### 12.3. Snapshots Can "Freeze" Data

A snapshot can preserve a dataset for an incident summary even if backend queries change later. However, actual immutability depends on how the snapshot was published, expiry, management/deletion, and whether components snapshotted accurately. For strictly governed evidence retention, maintain dedicated archiving/evidence policies; do not treat a public snapshot link as a complete audit archive.

### 12.4. JSON Reproduces Design, Not Data

Git history of JSON shows how dashboard queries/panels changed. It does not prove p95 at 10:05 was actually 1.2 seconds. To preserve metric evidence, use data archiving or reports with proper time ranges, sources, and provenance.

## 13. Choosing the Right Sharing Method by Goal

Before clicking Share, ask **"What does the recipient need to do with the dashboard?"**

```mermaid
flowchart TD
    A["Need to share dashboard"] --> B{"Need live data?"}
    B -->|Yes| C{"Does recipient have internal permissions?"}
    C -->|Yes| D["Internal link + time range + variables"]
    C -->|No| E{"Is external live access approved?"}
    E -->|Yes| F["Externally shared dashboard"]
    E -->|No| G["Do not publish; request access / choose approved data"]
    B -->|No| H{"Need to rebuild the dashboard?"}
    H -->|Yes| I["Export as code: JSON/V2 YAML"]
    H -->|No| J{"Need a capture containing data?"}
    J -->|Yes| K["Reviewed snapshot + expiry"]
    J -->|No| L["Reviewed report/image"]
```

| Need | Choose | Do not substitute with |
|---|---|---|
| Colleague jointly investigating live 5xx errors | Authorized internal link | Old snapshot |
| Wanting to alter queries/service and open Explore | Internal link + proper RBAC | Snapshot |
| Needing state at incident time for review | Approved snapshot | Relative-time internal link |
| Migrating dashboard between two instances | Export JSON/import | Snapshot |
| Reviewing queries/layout in Git | JSON/as-code | Short link |
| Outsider needing approved read-only live view | Externally shared dashboard if supported | Internal link without permissions |
| Backing up months of metrics/logs/traces | Separate data backups/exports | Dashboard JSON |
| Data still sensitive and unreviewed | Do not share publicly yet | Snapshot or external live |

## 14. Specifics When Sharing Metrics, Logs, and Traces

### 14.1. Prometheus Metrics

A RED dashboard might include RPS, error percentage, and p95 latency:

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      service="checkout",
      environment="production"
    }[5m]
  )
)
```

- **Link:** lets authorized users view and query data for the matching time range.
- **Snapshot:** freezes displayed values/series labels in the capture window.
- **JSON:** contains PromQL and panel layout, no sample history.

Even metrics-only queries can expose service names, environments, and naming conventions. Review query literals when sending JSON externally.

### 14.2. Loki Logs

```logql
{service_name="checkout", environment="production"}
| json
| level="ERROR"
```

- Internal links are only safe when recipients have permission to view that data in the right tenant.
- A Logs panel snapshot can retain rendered log messages/fields, potentially containing customer IDs, URLs, or stack traces.
- JSON holds LogQL, selectors, variables, links, and Text panels—not the whole log store.

If an error must be shared with a partner, prefer a sanitized, approved report/log excerpt rather than snapshotting a whole Logs dashboard by default.

### 14.3. Tempo Traces

```traceql
{ resource.service.name = "checkout" && span:status = error }
```

- Internal links can allow opening traces, span details, and correlations when recipients have permissions.
- Snapshots hold fixed displayed data; do not promise all trace drill-downs/live queries continue working.
- JSON can contain TraceQL, datasource UIDs, and data-link templates, without trace storage.

Trace IDs, SQL statements, exception details, and span attributes can be sensitive. Never put specific traces or tokens into public URLs.

### 14.4. Data Links and Correlations

Prometheus exemplars can open Tempo traces, Loki log lines can carry trace IDs, Tempo spans can link back to Loki logs, and dashboard links can carry `var-service`. These interactions:
- Work on **internal links** when permissions and configuration are right.
- **Are not guaranteed** in snapshots because Grafana strips panel links and does not query live.
- Can break after **JSON import** if datasource UIDs, dashboard UIDs, domains, or plugins differ.

Test every link in the target Grafana; do not merely verify panels look like the source.

## 15. Pre-Send Review Workflow

### 15.1. General Steps

1. State goal, recipient, and environment (internal/external).
2. Save edited dashboard.
3. Choose time range, timezone, service, environment, and tenant.
4. Review metric legends, logs, trace attributes, annotations, and Text panels.
5. Select internal link, snapshot, external share, or JSON as needed.
6. Verify permissions or publish target; if snapshot, set expiry/owner.
7. Test-open with an equivalently privileged account.
8. Record test notes and delivery channel.
9. Send via an authorized channel.
10. Define the revocation/deletion or update plan.

### 15.2. Internal Link Notice Template

```text
Dashboard: Checkout RED / production
Purpose: check HTTP 5xx errors and p95 latency
Scope: service=checkout, environment=production
Time: <UTC start> — <UTC end>
Link: <internal-dashboard-url>
Recipients: <authorized team>

Note: requires dashboard/datasource permissions. Link opens live dashboard;
data for the same time range may change due to backfill/retention.
```

Replace bracketed fields with verified details; this is a template, not a valid URL.

### 15.3. Safe Snapshot Sheet

```text
Snapshot: Checkout incident — latency
Time and timezone: <absolute range>
Publish target: <local or approved snapshot service>
Expiration: <specific duration>
Data removed: <sensitive labels/fields/panels>
Approver: <owner>
Recipients: <group>
Link: <snapshot-url>

Note: data is frozen; does not reflect current status.
```

### 15.4. JSON Handoff Sheet

```text
Artifact: checkout-red.dashboard.json
Model: Classic / V2 Resource
Source/target Grafana: <versions>
UID: <uid>
UID strategy: preserve to update / change to copy
Datasources: Prometheus=<map>, Loki=<map>, Tempo=<map>
Plugins: <requirements>
Variables/links to update: <list>
Secret/PII review: <status>
Import test: <PASS/FAIL/NOT TESTED>
Owner and source-of-truth: <repo/team>
```

Never write PASS without actually importing or testing with a Viewer.

## 16. Post-Share Behavior Verification

### 16.1. Internal Link via Viewer

1. Use a Viewer test account with folder/dashboard permissions matching the recipient.
2. Open the exact link in a separate login session and the right organization.
3. Compare title, absolute time range, and variables.
4. Check that panels query cleanly without 403/No data from missing permissions.
5. Check links/correlations the Viewer is permitted to open.
6. Separately record if the Viewer lacks Explore permissions; do not grant Editor arbitrarily.
7. If no test account exists, mark NOT TESTED.

Testing with Admin does not prove a Viewer can open it.

### 16.2. Snapshot on a Sandbox Dataset

1. Use only approved lab dashboards/datasets.
2. Record metric values and time range before capturing.
3. Create a snapshot with short expiry and record the publish target.
4. If policy allows, test access from an unauthenticated session to see publication scope.
5. Compare labels, values, text, and stripping of queries/panel links.
6. Change source dashboard data; refresh snapshot and confirm it does not auto-update.
7. Delete the snapshot after the lab and check the path per environment.
8. Explicitly note that deletion does not recall downloaded/screenshotted copies.

Do not publish production snapshots externally for testing.

### 16.3. JSON Round-Trip

1. Export JSON from a sandbox dashboard.
2. Open the file and review UID, queries, datasource refs, variables, and URLs.
3. Check for secrets/PII before sending.
4. Import into test Grafana/sandbox folder, changing UID if needed to avoid collisions.
5. Map datasources and plugin requirements accurately.
6. Compare panel types, positions, transformations, options, and query results.
7. Verify Loki/Tempo links, annotations, and variables.
8. Save/reload.
9. If provisioned, feed changes back to the source of truth and run readback checks.
10. Record PASS/FAIL/NOT TESTED for each step.

**A successful import does not mean the dashboard shows right numbers.**

### 16.4. When the Source Dashboard Changes After Sharing

Suppose at 10:00 the dashboard has 5 panels; at 11:00 someone adds a sixth panel and clicks Save:
- **Internal link:** when reopened, usually displays the new 6-panel configuration.
- **Snapshot created at 10:00:** remains based on the 5 captured panels.
- **JSON exported at 10:00:** remains the 5-panel configuration until a new export is produced.
- **Imported JSON:** does not auto-sync with the source dashboard without a separate update/provisioning pipeline.

This is a simple way to illustrate three completely different lifecycles.

## 17. Troubleshooting Unexpected Sharing Behavior

| Symptom | Common cause | Remediation |
|---|---|---|
| Internal link returns 403 | Missing folder/dashboard permission or wrong org | Check effective permissions as Viewer |
| Dashboard link returns 404 | Wrong host/UID, dashboard moved/deleted | Open source dashboard, copy fresh link |
| Link accessible yet panels show no data | Datasource query permissions, tenant, or filters | Check Query inspector/source permissions |
| Recipient sees different numbers than sender | Relative time, variables, timezone, or backfill | Use absolute range, compare URL/filters |
| Shortened link fails to open | Short URL expired/different instance | Use verified direct link |
| Trace/log link fails to open | Datasource/correlation permissions or retention | Check Tempo/Loki rights, trace ID |
| Snapshot does not update on refresh | Capture holds fixed data | Create a new snapshot if approved |
| Snapshot expired | Expiration reached | Recreate after review, do not default to Never |
| No snapshot publish option | Permissions, Cloud config, or plugin/custom panel | Check deployment/version |
| Snapshot lost panel links | Queries and panel links are stripped from captures | Use internal link if drill-down is needed |
| Snapshot exposed sensitive labels | Rendered data not reviewed | Revoke/delete, notify owner per policy |
| External share increases query load | Many viewers/live refreshes | Evaluate caching/rate limits and permissions |
| JSON imported yet dashboard is blank | Datasource UID/type/tenant mismatch | Map sources, test queries at destination |
| JSON import reports missing plugin | Custom panel/datasource absent | Check plugin compatibility |
| JSON prompts to change UID | Dashboard UID already exists | Change UID for copies, review replacements |
| Old dashboard overwritten on import | UID collision or overwrite workflow | Check backups/source of truth, restore under control |
| Panels missing/layout changed | Classic/V2 schema or version difference | Check export model and target support |
| Variable options empty | Metric labels/queries differ on target backend | Preview values and align metric contract |
| Data links point to source instance | Hardcoded URL left in JSON | Review links, update domain/UID |
| Provisioning overwrites UI edits | File source re-deployed | Edit source of truth, redeploy |
| Viewer cannot open Explore | Role lacks Explore permissions | Use dashboards/runbooks and authorized owners |
| Recipient thinks JSON contains metrics | Confusing definition with measured data | Explain JSON requires import + datasources |
| Panel link opens wrong time | Relative range, panel override, or bad URL | Check from–to and timezone |

### 17.1. Investigating 403 Errors in Order

1. Determine whether it is an **internal link** or **external link**.
2. Check URL host, org, UID, and logged-in user.
3. Inspect roles and effective folder/dashboard permissions.
4. If the dashboard opens yet queries fail, check datasource permissions/tenant.
5. Check network/VPN/SSO session.
6. Never grant broad Admin rights just to "test quickly."
7. Document the verified cause and fix per least privilege.

### 17.2. Investigating Empty JSON Imports

1. Confirm the right file/model was imported.
2. Open panel Edit and inspect datasource type/UID.
3. Run PromQL/LogQL/TraceQL in the target environment with appropriate permissions.
4. Check metric names, labels, tenant, and retention.
5. Check variables, transformations, and plugin versions.
6. Update mappings in the source of truth.
7. Save/reload and verify with Viewer.

Do not conclude JSON is broken merely because the target Prometheus lacks the exact same metric names as the source.

### 17.3. If a Snapshot Was Sent by Mistake

1. Stop sharing the link and assess exposed data/labels.
2. Revoke/delete the snapshot at the publish host if possible.
3. Notify the owner/security team per approved procedure.
4. Identify channels and reach of URL distribution and likelihood of copies.
5. If sharing is still needed, create a sanitized dashboard/dataset and re-review.
6. Update checklists/expiry policies and log the incident per policy.

Deleting a snapshot restricts future access; **it does not guarantee recall of already copied data**.

## 18. Case Study: One Dashboard for Three Tasks

Suppose the Checkout RED dashboard has:

| Metric | Value at 10:30 UTC |
|---|---:|
| Request rate | 210 req/s |
| HTTP 5xx ratio | 3.8% |
| p95 latency | 1.6 s |
| Top route | POST /checkout |
| Datasources | Prometheus, Loki, Tempo |

**The data above is synthetic**, not taken from a real system.

### 18.1. Scenario A — SRE Team Needs Live Investigation

The on-call engineer sends an **internal link** after:
- Saving the dashboard.
- Selecting the absolute range 10:00–10:30 UTC on the investigation date.
- Selecting service=checkout, environment=production.
- Verifying Viewers have folder and Prometheus datasource permissions.
- Preserving links to Loki/Tempo for authorized users to open details.

Recipients can adjust the time range to view new data and investigate why p95 rose. If they reopen it the next day, the same absolute range still points to the old window, though underlying data may have changed due to backfill/retention.

### 18.2. Scenario B — Approved Incident Illustration Needed

The receiving party does not need live queries, only a captured status snapshot. The team creates a **snapshot** on a dashboard stripped of raw log lines and sensitive trace attributes, picks a short expiry, and records the owner.

Recipients with the URL see metrics captured at 10:30 without gaining permissions to run new investigation queries. When traffic improves at 11:00, the snapshot retains the captured numbers, so the message must state the timestamp clearly.

### 18.3. Scenario C — Platform Team Wants to Reuse the Dashboard

The team exports **dashboard JSON**, reviews queries/UID/links, commits it to a repository, and imports it into staging Grafana. Panels render without metrics because the datasource UID does not exist; the team maps to target Prometheus and verifies metric naming. Once bound properly, panels query **staging** metrics rather than numbers captured during the production incident.

### 18.4. Summary of the Three Cases

- **Internal link:** live data collaboration, governed by permissions.
- **Snapshot:** evidence of captured data, requiring review and expiry.
- **JSON:** configuration reuse and deployment workflow, requiring datasource/permission mapping.

No single format is "universally best" for every purpose.

## 19. Lab Exercise: Safe Dashboard Sharing and Handoff

### 19.1. Lab Prerequisites

Requires a **Grafana sandbox/test** environment, a test dashboard, a Prometheus datasource (Loki/Tempo if available), and appropriate permissions for each step. This lab does not require publishing production data publicly or changing production permissions.

If the environment disallows creating snapshots, importing dashboards, or testing as a Viewer, record **NOT TESTED**; do not self-enable unapproved features.

### Part A — Audit Permissions and Dashboard

1. Open the test dashboard and record UID/title/folder.
2. Identify which datasources are used.
3. Inspect service, environment, region, and route variables.
4. Confirm the dashboard is Saved.
5. Record the role of your current account and a Viewer test account if available.
6. View folder permissions within your granted scope; do not alter roles yourself.
7. Distinguish dashboard permissions from datasource permissions.

### Part B — Share an Internal Link

1. Select an absolute range containing data.
2. Select test service/environment.
3. Open Share internally and observe Lock time range/Shorten link.
4. Copy the direct/internal link.
5. Open it with the Viewer test account.
6. Compare title, selected variables, and time.
7. Verify panels return data and links open when permitted.
8. If Viewer gets 403, note role/folder scope to investigate; do not grant Admin casually.
9. Reopen later to observe relative vs. absolute range differences.

### Part C — Snapshot on Authorized Data Only

1. Choose a dashboard containing only synthetic or approved metric values/labels.
2. Record the current time range and a few values.
3. Inspect Text panels, annotations, legends, and tables.
4. Choose Share snapshot if enabled and permitted.
5. Select a short expiry and an authorized publish target.
6. Open the snapshot and record what remains vs. what was stripped.
7. Compare against the source dashboard after test data changes.
8. Confirm the snapshot does not run live queries.
9. Delete the snapshot after the lab per policy.
10. Do not test with production logs/traces containing personal information.

### Part D — JSON Export and Import Round-Trip

1. Open Export as code.
2. Choose Classic or V2 per support and goal; record your choice.
3. Download allowed JSON/YAML.
4. Review fields: UID, panels, queries, datasource refs, variables, links.
5. Verify no literal secrets/PII are present.
6. Import into a test folder/test instance using the matching model.
7. Change UID if creating a copy to avoid affecting the original dashboard.
8. Map Prometheus/Loki/Tempo datasource references.
9. Open every panel and inspect queries, transformations, thresholds, and data links.
10. Save/reload, compare with pre-export configuration, and note differences.

### Part E — Permissions and Data Sources

1. Test the internal link with a user who has folder permissions and one who does not.
2. Distinguish 403 on the dashboard from query errors on the datasource.
3. Test at least one data link opening Loki or Tempo if available in the lab.
4. Determine whether Viewers have Explore access under actual policy.
5. Note that owner approval is required when a user lacks permissions.
6. Do not alter production RBAC to complete the lab.

### Part F — Scenario Decisions

Given three requests:
- "SRE wants to inspect ongoing errors and select routes."
- "Audit team is approved to view the state at incident time, no live data needed."
- "Another team wants to rebuild the panels and queries in their environment."

For each request, record **method**, **recipient**, **transferred data**, **risks**, **required permissions**, **verification**, and **revocation/update path**. Appropriate answers are typically internal link, approved snapshot, and JSON export/import respectively.

## 20. Acceptance Criteria

| Code | Pass condition |
|---|---|
| **AC-01** | Accurately explains internal link, snapshot, and dashboard JSON |
| **AC-02** | Distinguishes live queries, captured data, and dashboard definitions |
| **AC-03** | Knows JSON export does not contain historical metrics/logs/traces |
| **AC-04** | Does not confuse internal links with externally shared dashboards |
| **AC-05** | Distinguishes folder/dashboard access from datasource query permissions |
| **AC-06** | Understands internal links do not automatically grant permissions |
| **AC-07** | Shares accurate absolute time ranges and selected variables |
| **AC-08** | Explains relative time yields different data when opened later |
| **AC-09** | Verifies internal links as Viewer, not only Admin |
| **AC-10** | Knows snapshots are typically accessible to anyone with the published link |
| **AC-11** | Understands snapshots do not continue querying backends for new data |
| **AC-12** | Knows snapshots strip queries/links yet can still expose data/labels |
| **AC-13** | Sets publish target, expiry, owner, and revocation workflow for snapshots |
| **AC-14** | Does not create public snapshots of sensitive production data in lab |
| **AC-15** | Selects Classic or V2 Resource matching actual target/toolchain |
| **AC-16** | Reads UID, queries, datasource refs, variables, and links in JSON |
| **AC-17** | Handles UID collisions and overwrite risks during import |
| **AC-18** | Maps Prometheus/Loki/Tempo datasources on target Grafana |
| **AC-19** | Inspects panel queries, plugins, transformations, and links after import |
| **AC-20** | Knows JSON export does not back up credentials, data storage, or permissions |
| **AC-21** | Understands provisioning sources can overwrite UI edits |
| **AC-22** | Distinguishes View permissions from Edit/Admin permissions |
| **AC-23** | Audits for secrets/PII/metadata prior to sharing |
| **AC-24** | Diagnoses 403, 404, No data, expired snapshots, and JSON import errors |
| **AC-25** | Clearly records PASS/FAIL/NOT TESTED for permitted lab steps |

## 21. Safe Sharing Checklists

### 21.1. Internal Link

- [ ] Dashboard is Saved before copying link.
- [ ] Recipient, organization, and tenant are verified.
- [ ] Folder/dashboard and datasource permissions are appropriate.
- [ ] Time range is locked to absolute if comparing a historical incident.
- [ ] Service/environment/region/route variables are properly selected.
- [ ] URL contains no credentials, tokens, or PII.
- [ ] Link tested with Viewer or marked NOT TESTED.
- [ ] Recipient understands the dashboard still queries live data.

### 21.2. Snapshot

- [ ] Snapshot is truly needed, not just a workaround for missing recipient permissions.
- [ ] Dataset/panels reviewed for logs, traces, labels, and text.
- [ ] No secrets, PII, or unauthorized topology exposed.
- [ ] Publish destination is approved.
- [ ] Appropriate expiration set and owner recorded.
- [ ] Confirmed snapshot does not continue querying live backends.
- [ ] Deletion/revocation plan exists, understanding copy-recall limitations.
- [ ] Sensitive production data not used for lab exercises.

### 21.3. JSON Export/Import

- [ ] Classic/V2 chosen appropriately for version and tooling.
- [ ] Reviewed query literals, default variables, Text panel content, and URLs.
- [ ] Contains no credentials/PII or unauthorized metadata.
- [ ] UID intentionally preserved or changed.
- [ ] Datasource UID/type/tenant mapping table prepared.
- [ ] Plugins, transformations, and data links are compatible.
- [ ] Import test/readback passed or marked NOT TESTED.
- [ ] Permissions on target folders/datasources verified.
- [ ] File stored in an authorized repository/channel.
- [ ] Source of truth and provisioning verified after deployment.

## 22. Self-Check Questions

1. How does sending an internal link differ from granting View permissions?
2. Does an internal link carry queried metric values inside it?
3. Why must you Save the dashboard before sharing?
4. How does Lock time range change the recipient's experience?
5. How does relative time `now-1h` differ from absolute time when opened the next day?
6. Why can the exact same URL show different data after a backfill?
7. How do folder permissions and dashboard permissions relate?
8. Do Viewers have Edit/Explore permissions by default?
9. How does datasource query permission differ from dashboard View?
10. How does an externally shared live dashboard differ from an internal link?
11. How does an externally shared dashboard differ from a snapshot?
12. Does a snapshot contain PromQL/LogQL/TraceQL queries?
13. Why does a snapshot still pose leakage risks even after stripping queries?
14. Who can view a published snapshot once they have the URL?
15. How does snapshot expiry differ from Prometheus/Loki/Tempo retention?
16. Why does deleting a snapshot not guarantee revoking prior copies?
17. When should you send a snapshot instead of an edited image/report?
18. What kind of artifact does Export as code produce?
19. Does JSON contain historical data from Tempo?
20. What metadata and query literals can JSON expose?
21. How does Classic dashboard JSON differ from V2 Resource?
22. Why can a JSON import succeed while panels still show No data?
23. How do datasource UID and dashboard UID differ in role?
24. What is the risk of a colliding dashboard UID during import?
25. Why should you test-import in a sandbox/test environment first?
26. Why can UI changes on a provisioned dashboard be lost?
27. Do data links to Loki/Tempo always work after migration?
28. Why must Logs/Traces panels be reviewed before creating a snapshot?
29. Which layer should you inspect first when an internal link returns 403?
30. Should broad Admin rights be granted merely to fix a broken link? Why?
31. Which method should an SRE choose to inspect live checkout errors?
32. What should a partner choose if they only need an approved status during an incident window?
33. What should a platform team receive to reuse queries/layout?
34. What information should a JSON handoff sheet contain?
35. What proves a JSON import was actually tested rather than merely "clicked Import"?

## 23. Summary

**One dashboard, three different artifacts.**

- **Internal link:** sends a path to a **live** dashboard, governed by authentication, folder/dashboard/datasource permissions, time range, and variables. Does not grant permissions.
- **Snapshot:** shares **captured data**, no live updates. Even though Grafana strips queries and panel links, values, legends, labels, and Text/annotations can still leak details. Must be reviewed, given an expiry, and assigned an owner.
- **JSON export:** sends **configuration** including panels, queries, variables, and links for importing/provisioning. Contains no historical metrics/logs/traces and creates no datasource permissions.

**Externally shared dashboard** is a fourth case to distinguish: a live read-only view outside the organization governed by permissions and deployment policy, neither an internal link nor a snapshot.

During incidents, prefer internal links with absolute time ranges for authorized users; use approved snapshots for fixed state evidence; use JSON/as-code for dashboard migrations and GitOps. Every choice requires protecting data and verifying that recipients actually see only what they are authorized to see.

## Official References

- [Grafana Docs — Share dashboards and panels](https://grafana.com/docs/grafana/latest/visualizations/dashboards/share-dashboards-panels/): Internal links, snapshots, Export as code, panel links.
- [Grafana Docs — Externally shared dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/share-dashboards-panels/shared-dashboards/): Live external share, read-only mode, pause/revoke management.
- [Grafana Docs — Import dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/import-dashboards/): Upload JSON, choose folder/UID, datasource mapping.
- [Grafana Docs — Dashboard JSON model](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/view-dashboard-json-model/): Classic, V1 Resource, and V2 Resource models.
- [Grafana Docs — Provision Grafana](https://grafana.com/docs/grafana/latest/administration/provisioning/): Dashboard/source provisioning and warning on overwritten UI edits.
- [Grafana Docs — Folder access control](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/folder-access-control/): Folder permissions, inheritance, View/Edit/Admin.
- [Grafana Docs — Manage dashboard permissions](https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/): Dashboard/folder authorization.
- [Grafana Docs — Roles and permissions](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/): Roles and RBAC.
- [Grafana Docs — Data source management](https://grafana.com/docs/grafana/latest/administration/data-source-management/): Datasource query permissions.
- [Grafana Docs — Dashboard settings](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/modify-dashboard-settings/): Metadata, links, and JSON model.
- [Grafana Labs — Redesigned dashboard sharing](https://grafana.com/whats-new/2024-09-25-redesigned-sharing-experience-in-dashboards/): Why Share/Export menus differ by Grafana version.
