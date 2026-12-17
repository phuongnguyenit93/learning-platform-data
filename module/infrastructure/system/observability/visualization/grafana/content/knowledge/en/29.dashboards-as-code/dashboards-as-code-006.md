# Putting Configuration into Git with Environment Variables and Proper UID Mapping

## 1. Scenario: From Dev Dashboard to Production

The SRE team builds the **Checkout Service Overview** dashboard in dev Grafana. It shows request rate, HTTP 5xx ratio, and p95 latency from Prometheus, logs from Loki, and trace links to Tempo. The team exports JSON, commits it to Git, and deploys to staging/prod. Some panels report **Data source not found**, while others still query dev Prometheus. When re-imported with a new UID, `/d/checkout-health` links in runbooks break.

The challenge goes beyond storing JSON in Git. You must manage the contract between **dashboard definition, data source identity, runtime environment, access permissions, and deployment mechanism**. A portable artifact must answer: which values vary per environment, which UIDs stay fixed, which resources are created first, who can update them, and how actual runtime results are verified.

This lesson belongs to the **Dashboards as Code** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module teaches designing Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources, using **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze incidents.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish dashboard JSON, provisioning YAML, OS environment variables, CI variables, and Grafana dashboard variables.
2. Identify what belongs in Git and what must stay out of Git.
3. Choose appropriately between file provisioning, Git Sync, Terraform/API, and Foundation SDK.
4. Understand UID/ID types for dashboards, data sources, folders, panels, and library panels.
5. Choose between shared logical UIDs and per-environment UID mapping manifests.
6. Provision Prometheus, Loki, and Tempo with consistent logical UIDs yet different URLs/credentials.
7. Avoid assuming Grafana automatically interpolates OS environment variables inside dashboard definition JSON.
8. Build CI checks for schemas, references, secrets, links, and target environments.
9. Verify cross-signal Loki ↔ Tempo and Tempo → Prometheus workflows post-deploy.
10. Detect drift and manage updates/rollbacks while keeping dashboard URLs stable.

> **Principle:** Git is the source of truth for governed definitions, yet a deployment is only complete when **target Grafana has loaded the right UIDs, queries the right data sources, displays accurate data, and enforces proper permissions**.

## 2. Three Variable Layers Easily Confused

| Type | Example | Who Interpolates? | Scope |
| --- | --- | --- | --- |
| OS environment variable | `$PROMETHEUS_URL` | Grafana provisioning engine | Values inside provisioning YAML |
| Dashboard variable | `${service:regex}` | Grafana query templating | Queries, panels, data links |
| Built-in Grafana variable | `$__rate_interval` | Grafana/Prometheus plugin | PromQL rate window |
| Build-time placeholder | `@@DS_PROM_UID@@` | Team-written CI renderer | Source template |
| Secret reference | `$PROM_PASSWORD` | Grafana provisioning/runtime | `secureJsonData` |
| Data source variable | `${datasource}` | Grafana dashboard runtime | Choosing query source per dashboard |

PromQL example that must stay untouched inside dashboard JSON:

```promql
sum(
  rate(http_requests_total{
    service=~"${service:regex}"
  }[$__rate_interval])
)
```

**Never run a blanket pass replacing every `$` string** across dashboard JSON. If a pipeline replaces `${service:regex}` or `$__rate_interval`, you will break queries even though the JSON still parses.

### 2.1. Crucial Rule of Grafana Provisioning

Per current Grafana docs, **environment variables are expanded inside values of provisioning configuration files** (such as `url: $PROMETHEUS_URL`). **They are not automatically substituted inside dashboard definition files.** This is a core takeaway of this lesson.

### 2.2. Build-Time vs. Runtime

`@@DS_PROM_UID@@` is an optional custom placeholder designed by a team for CI to render target JSON. `${service}` is a variable selected by users when opening a dashboard and interpolated by Grafana at query time. Never use the same syntax for both layers if you want to avoid confusion.

## 3. Dashboard as Code Mindset

Putting dashboards into Git is a complete workflow:

1. Build the dashboard from queries proven in Explore.
2. Export matching the active Grafana schema.
3. Normalize UIDs and strip DB-local fields that should not cross environments.
4. Define the data source contract and environment mappings.
5. Commit, open a pull request, and review semantic changes.
6. Run static validation: JSON/schema, refs, variables, secrets.
7. Deploy to staging and smoke test as a Viewer.
8. Promote the approved artifact to production.
9. Read back the definition in prod Grafana; verify queries and data links.
10. Monitor drift and preserve rollback readiness.

```mermaid
flowchart LR
  A["Explore / Dashboard UI / SDK"] --> B["Export JSON / Resource"]
  B --> C["Git PR + Review"]
  C --> D["Validate + Map UIDs"]
  D --> E{"Choose manager"}
  E --> F["File provisioning"]
  E --> G["Git Sync"]
  E --> H["Terraform / API"]
  F --> I["Target Grafana environment"]
  G --> I
  H --> I
  I --> J["Readback + Smoke test + Rollback"]
```

**Each dashboard UID should have one primary manager.** If a file provider, Git Sync, and a Terraform job manage the same UID concurrently, overwrites and inconsistent state become likely.

## 4. Choosing a Deployment Mechanism

| Mechanism | How It Works | Best Fit When | Limits to Check |
| --- | --- | --- | --- |
| **Classic file provisioning** | YAML provider points to JSON/resource directory | Self-managed, container/VM, Git + deploy | Mounts, polling, overwrite/deletion |
| **Git Sync** | Bidirectional Git repo sync with Grafana UI | PR/preview workflows, centralized dashboard management | Release/feature availability, resource scope |
| **Terraform provider** | Declarative infrastructure/resources via IaC state | Syncing dashboards, data sources, folders/permissions | Provider versions, secrets/state |
| **HTTP API** | Pipeline creates/updates dashboards | Custom automation pipelines | API schema, auth, conflicts |
| **Foundation SDK** | Typed builders generating dashboard definitions | Reusable code, compile/build-time testing | Still requires a deploy manager |
| **UI Import** | Manual JSON upload | Labs/small migrations | Easy drift or unintended UID changes |

### 4.1. Current Git Sync Scope Limits

Per current Grafana docs, **Git Sync manages dashboards and folders**. **Data sources, alerts, and library panels are not yet covered by Git Sync.** Placing `datasources.yml` next to dashboard JSON in a Git Sync repo will not make Grafana treat it as a provisioned data source.

### 4.2. Assigning Managers by Resource Type

A sensible architecture might use Git Sync for dashboards/folders, Terraform or file provisioning for Prometheus/Loki/Tempo data sources, and separate mechanisms for alerting/library panels. Document UIDs, owners, and managers clearly in the repository.

### 4.3. Version and Edition

Newer mechanisms differ across Grafana OSS, Enterprise, Cloud, and releases. Never assume an older instance supports Dashboard Schema V2, Git Sync, or all data source management features.

## 5. What Belongs in Git vs. What Stays Out of Git

**Commit after review:** dashboard JSON, secret-free provisioning YAML, UID manifests, CI validation scripts, mock test fixtures, owner/SLI/SLO docs, schema contracts, and rollback notes.

**Never commit:** bearer tokens, passwords, JWTs, API keys, client secrets, private keys, raw customer logs/trace payloads, real `.env` files, database states containing credentials, or rendered artifacts holding secrets.

### 5.1. A URL Without a Password Can Still Be Sensitive

Backend hostnames or tenant identifiers can reveal topology. Parameterize them via environment variables if policy prohibits exposure. Never hardcode auth info inside dashboard links.

### 5.2. Git History Does Not Forget Secrets

If a token is accidentally committed, revoke/rotate it immediately and audit history/clones/CI logs—never merely delete the line in a follow-up commit.

### 5.3. Meaningful Diffs Matter More Than Short Diffs

Carefully review changes to query numerators/denominators, rate windows, data source UIDs, thresholds, data links, and permissions. Strip extraneous export fields only when you understand the schema; never delete vital fields just to tidy JSON.

## 6. Distinguishing UID and ID Types

| Type | Role | How to Manage |
| --- | --- | --- |
| Dashboard `uid` | `/d/<uid>` URLs, accurate dashboard updates | Keep stable for the same logical dashboard |
| Dashboard numeric `id` | Database-local identifier | Do not hard-carry dev → prod |
| Panel numeric `id` | Distinguishes panels within Classic dashboard | Preserve when links use `panelId`/`viewPanel` |
| Data source `uid` | Referenced by panels/targets/annotations/correlations | Keep logical or map explicitly |
| Folder `uid` | Folder scope, links, and permissions | Manage during migrations |
| Library panel UID | Shared panel identity | Separate lifecycle/migration |
| Alert rule UID | Alerting resource identity | Do not confuse with dashboard UID |
| Organization `orgId` | Instance-internal scope | Verify across environments |

### 6.1. UID Differs from Display Name

A data source named **Prometheus Main** has UID `prom-main`. Panel JSON points by UID, not solely by title. Changing the title does not have to change UID, and vice versa.

### 6.2. UID Differs from Backend URL

`uid: prom-main` is Grafana's reference; `url: https://prom-prod.example.invalid` is the connection endpoint. URLs can differ across dev/staging/prod while UID stays identical, provided each instance has its own scope.

### 6.3. UID Collisions

Two dashboards sharing a UID within one Grafana scope cause conflicts or overwrites depending on method. Never reuse `checkout-health` for two distinct logical resources inside the same instance.

## 7. Strategy A: Keeping Logical UIDs Identical Across Instances

When dev, staging, and production run **independent Grafana instances**, you can share consistent logical UIDs:

| Resource | Dev UID | Staging UID | Prod UID |
| --- | --- | --- | --- |
| Prometheus | `prom-main` | `prom-main` | `prom-main` |
| Loki | `loki-main` | `loki-main` | `loki-main` |
| Tempo | `tempo-main` | `tempo-main` | `tempo-main` |
| Checkout Dashboard | `checkout-health` | `checkout-health` | `checkout-health` |

Data source endpoints differ:

| Environment | Illustrative Prometheus Endpoint |
| --- | --- |
| Dev | `http://prom-dev.internal:9090` |
| Staging | `http://prom-staging.internal:9090` |
| Prod | `https://prom-prod.internal` |

Dashboard JSON simply references `prom-main`; each instance's provisioning determines which environment that UID targets.

### 7.1. Safety Conditions

- Each scope has exactly one `prom-main` data source of type `prometheus`.
- Metric/log schemas match or queries are tested for compatibility.
- Authorization, tenant headers, and credentials fit the environment.
- Dashboard UIDs do not collide.
- Data source provisioning is verified before smoke testing.

### 7.2. When Strategy A Does Not Fit

If **one Grafana org** hosts both dev and prod Prometheus simultaneously, you cannot create two data sources with UID `prom-main` in that scope. Pick distinct UIDs or a properly permissioned data source variable.

## 8. Strategy B: Per-Environment Explicit UID Mapping

When a system already has distinct UIDs, use an explicit, version-controlled mapping.

```yaml
# Internal pipeline manifest; NOT a Grafana provisioning schema
environments:
  dev:
    prometheus: prom-dev-01
    loki: loki-dev-01
    tempo: tempo-dev-01
    folder: obs-dev
  staging:
    prometheus: prom-stg-01
    loki: loki-stg-01
    tempo: tempo-stg-01
    folder: obs-staging
  prod:
    prometheus: prom-prod-01
    loki: loki-prod-01
    tempo: tempo-prod-01
    folder: obs-prod
dashboardUid: checkout-health
```

**If dev/prod dashboards coexist in one Grafana org**, dashboard UIDs must also differ (e.g., `checkout-dev`/`checkout-prod`). On separate instances, you can keep the same `checkout-health`.

### 8.1. Where References Appear

- Panel `datasource`.
- Query target `datasource` (including Mixed).
- Annotation `datasource`.
- Datasource-type variables.
- Data links / dashboard links.
- Library panel references.
- Loki Derived fields pointing to Tempo UID.
- Tempo Trace to logs / traces to metrics pointing to Loki/Prometheus UIDs.

### 8.2. Why Not Blind Replace?

Replacing every occurrence of `prom-dev-01` in JSON might hit descriptions, queries, or URLs that are not data source references. Use a **schema-aware** transformer checking both `type` and UID; never blindly rewrite every field named `uid`.

### 8.3. Quick Comparison

Shared UIDs are simpler to maintain and emit fewer artifact variants. UID mapping helps when multiple environments share one scope or legacy sources cannot rename UIDs, yet requires strict mapping tests and post-render validation.

## 9. Reference Repository Structure

```text
grafana-as-code/
  README.md
  dashboards/
    checkout-health.json
    payment-health.json
  provisioning/
    datasources/
      datasources.yml
    dashboards/
      dashboards.yml
  environments/
    dev.example.env
    staging.example.env
    prod.example.env
  ci/
    uid-contract.yml
    validation-guide.md
  docs/
    owners.md
    rollback.md
```

This is a structural example, **not files you must create in the current task**. `*.example.env` files hold only variable names and dummy values—never real passwords or API keys.

### 9.1. Monorepo or Multi-Repo?

One repo simplifies cross-dashboard/data source review; multiple repos suit separated ownership/ACLs. Choose based on team boundaries rather than splitting mechanically.

### 9.2. Git Sync Repo vs. Classic File Provider

Git Sync selects a repo, branch, path, and supported resource formats. It will not automatically process data source provisioning YAML simply because those files sit in the same repository.

## 10. Data Source Provisioning: Fixed UIDs, URLs from Environment

In self-managed Grafana, YAML under `provisioning/datasources` supports environment variable lookup:

```yaml
apiVersion: 1

datasources:
  - name: Prometheus Main
    uid: prom-main
    type: prometheus
    access: proxy
    url: $PROMETHEUS_URL
    orgId: 1
    version: 1
    editable: false

  - name: Loki Main
    uid: loki-main
    type: loki
    access: proxy
    url: $LOKI_URL
    orgId: 1
    version: 1
    editable: false

  - name: Tempo Main
    uid: tempo-main
    type: tempo
    access: proxy
    url: $TEMPO_URL
    orgId: 1
    version: 1
    editable: false
```

The sample illustrates **UIDs and URLs**, omitting TLS, tenant headers, or credentials needed in production. `$PROMETHEUS_URL`, `$LOKI_URL`, and `$TEMPO_URL` must exist in the **Grafana process/container environment** when provisioning runs.

### 10.1. Why Declare UIDs Explicitly?

Without explicit UIDs, Grafana may auto-generate random ones; dashboard JSON from another environment will then throw `Data source not found`. Explicit logical UIDs stabilize references.

### 10.2. Data Source Version

Grafana docs recommend bumping `version` when changing data source provisioning in multi-instance Grafana setups, preventing older instances from overwriting newer configs. This differs from `version` in dashboard JSON.

### 10.3. Deployment Order

Data sources must exist and be healthy before dashboard smoke tests run. If a data source arrives late, dashboards may load with temporary query errors; verify readiness rather than blaming dashboard JSON.

## 11. Secret Injection and the `$` Trap

Example *illustrating keys only*, containing no passwords:

```yaml
apiVersion: 1
datasources:
  - name: Restricted Prometheus
    uid: prom-restricted
    type: prometheus
    url: $PROMETHEUS_URL
    basicAuth: true
    basicAuthUser: $PROM_USER
    secureJsonData:
      basicAuthPassword: $PROM_PASSWORD
```

A secret manager/runtime supplies `PROM_PASSWORD`; never commit rendered plaintext YAML. Grafana encrypts `secureJsonData` in its database, yet CI logs and Git must still remain secret-free.

### 11.1. Double Expansion on Passwords Containing `$`

Per docs, provisioning expands `${ENV_VAR}` first, then expands `$ENV_VAR`. If a secret contains a dollar sign, the braced form can trigger double expansion:

```text
PASSWORD=Pa$sw0rd

password: $PASSWORD      -> Pa$sw0rd
password: ${PASSWORD}    -> may become Pa
password: 'Pa$$sw0rd'    -> Pa$sw0rd
```

Use `$PASSWORD` as recommended by docs when env passwords hold literal `$`, or escape as `$$` when writing literal values. Never test with real secrets in CI output.

### 11.2. CI Environment Is Not Process Environment

Variables defined inside a build job are not automatically present in the Grafana container at server startup. Configure injection in Kubernetes, Docker, systemd, or your deployment tool.

### 11.3. Tenant Authorization

Data source UIDs and `$tenant` dashboard variables do not replace multi-tenant permissions in Prometheus/Loki/Tempo. Never grant overly broad data sources merely because queries currently filter with a variable.

## 12. File Dashboard Provider and Overwrite Policies

```yaml
apiVersion: 1

providers:
  - name: observability-checkout
    orgId: 1
    type: file
    folder: Observability
    folderUid: obs-shared
    disableDeletion: false
    updateIntervalSeconds: 30
    allowUiUpdates: false
    options:
      path: /var/lib/grafana/dashboards
```

This sample fits self-managed Grafana with real dashboard definitions mounted at the path. Example `folderUid` must not collide with another folder; `orgId: 1` applies only if that org exists on the target.

### 12.1. allowUiUpdates

With `allowUiUpdates: false`, users cannot save UI edits on file-provisioned dashboards. If `true`, UI edits can save to the DB, **yet whenever the source file changes, Grafana overwrites the database copy**, regardless of whether JSON `version` is lower. UI Save is not a Git commit.

### 12.2. disableDeletion

With `disableDeletion: false`, deleting a source file can remove the dashboard from the DB. With `true`, the dashboard can remain even after the source file disappears, causing orphans/drift if unmanaged. Choose policy according to backup/rollback goals.

### 12.3. updateIntervalSeconds

Current docs note values above 10 seconds use polling; 10 seconds or lower may use filesystem watching. For Kubernetes ConfigMaps/file mounts, verify how change detection behaves.

## 13. Folder UID and foldersFromFilesStructure

Classic file providers can assign a fixed folder via `folder`/`folderUid`, or derive folder names from directory hierarchy:

```yaml
apiVersion: 1
providers:
  - name: by-directory
    type: file
    updateIntervalSeconds: 30
    options:
      path: /var/lib/grafana/dashboards
      foldersFromFilesStructure: true
```

**Important:** Per docs, when enabling `foldersFromFilesStructure`, you must **omit** `folder` and `folderUid` from that provider. Folder nesting depth limits apply depending on release.

### 13.1. Folders Are Security Objects

Changing a folder can change effective ACLs. Moving a dashboard from an SRE-only folder to a shared folder can expose data even though queries stayed identical. Test with a Viewer after migrating.

### 13.2. Folders in Git Sync

Git Sync uses separate folder metadata, such as `_folder.json` with `metadata.name` acting as a stable UID; docs instruct treating that UID as immutable. Never change a folder UID just to rename its title.

## 14. Classic Dashboard JSON and Data Source References

**Illustrative snippet**, not a full export importable across every version:

```json
{
  "id": null,
  "uid": "checkout-health",
  "title": "Checkout Service Overview",
  "tags": ["checkout", "observability"],
  "schemaVersion": 41,
  "version": 1,
  "refresh": "30s",
  "time": {"from": "now-1h", "to": "now"},
  "panels": [
    {
      "id": 1,
      "title": "Checkout · request rate (5m)",
      "type": "timeseries",
      "datasource": {"type": "prometheus", "uid": "prom-main"},
      "gridPos": {"x": 0, "y": 0, "w": 12, "h": 8},
      "targets": [
        {
          "refId": "A",
          "expr": "sum(rate(http_requests_total{service=\"checkout\"}[5m]))"
        }
      ]
    }
  ]
}
```

Use an actual JSON export from the target Grafana version, complete with `fieldConfig`, `options`, `templating`, annotations/links, etc., as needed. Never treat the snippet above as a production-ready dashboard.

### 14.1. Numeric id and Stable uid

Numeric `id` is database-assigned; when moving across environments, omit it or set it to `null` per export schema. Dashboard `uid` should stay unchanged for the **same logical dashboard**, keeping URLs and bookmarks stable.

### 14.2. Panel IDs Can Affect Links

If data links pass `panelId=7` or `viewPanel=7`, do not renumber IDs arbitrarily on every build.

### 14.3. Do Not Confuse version with Git Revision

`schemaVersion` is Grafana schema metadata; `version` is dashboard metadata revision. File provisioning can overwrite the DB regardless of JSON `version`. Release tags/commit hashes must be tracked separately.

## 15. Classic v1 vs. Dashboard Schema V2

Grafana has Classic dashboard schemas and V2/dynamic dashboards:

| Component | Classic/v1 | V2 |
| --- | --- | --- |
| Panels | `panels` | `elements` |
| Layout | `gridPos` inside panels | `layout` |
| Variables | `templating` | `variables` |
| Time | `time` | `timeSettings` |
| API group | `dashboard.grafana.app/v1` | `dashboard.grafana.app/v2` |

In the new resource API, the UID used to address a dashboard via endpoints is `metadata.name`, **not** `metadata.uid`. Per docs, dynamic dashboards are file-provisioned using **Kubernetes resource format**.

### 15.1. Export the Right Schema

Recent Grafana versions let you pick Classic or V2 Resource. Docs specify Classic for Grafana 12.4 or older. Never copy legacy API payloads or Classic JSON to a V2 endpoint without converting structures.

### 15.2. Schema-Aware Transformers

A tool walking only `panels[].datasource.uid` misses V2 `spec.elements`. CI mapping tools must understand schemas or use a tested Foundation SDK/generator.

## 16. Do Not Put ENV Placeholders into Dashboard JSON Expecting Grafana to Substitute Them

Wrong example if placed directly into a dashboard definition file:

```json
{
  "datasource": {
    "type": "prometheus",
    "uid": "${PROMETHEUS_UID}"
  }
}
```

Grafana file provisioning **will not resolve** `${PROMETHEUS_UID}` to `prom-prod-01`. Without a separate build step, that remains a nonexistent literal UID.

Solutions:

1. **Preferred where possible:** keep fixed data source UID `prom-main` in dashboards, changing endpoints per environment via data source provisioning YAML.
2. **When UIDs must differ:** render source templates into complete JSON with real UIDs **before** Grafana reads the files.

### 16.1. Preserve Grafana Runtime Variables

Queries containing `${service:regex}` and `$__rate_interval` must remain untouched. Never run generic `envsubst` over dashboard JSON, as it can corrupt Grafana's `$` syntax.

### 16.2. Distinct Build Placeholders

Use tokens like `@@DS_PROM_UID@@` for CI and assert zero remaining `@@...@@` strings in the rendered artifact.

## 17. Templates and Manifests: Build-Time Mapping Example

Source template for an **internal pipeline**:

```json
{
  "uid": "@@DASHBOARD_UID@@",
  "panels": [
    {
      "id": 1,
      "datasource": {
        "type": "prometheus",
        "uid": "@@DS_PROM_UID@@"
      }
    }
  ]
}
```

Production mapping:

```yaml
# Not a Grafana provisioning schema
environment: prod
replacements:
  DASHBOARD_UID: checkout-health
  DS_PROM_UID: prom-prod-01
  DS_LOKI_UID: loki-prod-01
  DS_TEMPO_UID: tempo-prod-01
```

This snippet only illustrates the principle—not a complete dashboard. Pipelines must parse/render per exact schema and validate data source references.

### 17.1. Mandatory Assertions

- Every required placeholder has a mapping.
- Zero placeholders remain in rendered artifacts.
- Zero unintended dev UIDs appear in prod artifacts.
- `type`/`uid` pairs match target resources.
- No dashboard/folder UID collisions.
- No secrets or credential-bearing URLs.
- JSON/schema validation passes.

### 17.2. Build Caution

Never replace every key named `uid`, because UIDs identify dashboards, folders, data sources, or library resources. Operate on exact schema paths and resource types.

## 18. Data Source UID References Appear in Many Places

Do not check only panel-level `datasource`. Locations to verify include:

- Panel `datasource`.
- Query targets, Mixed source queries, and expressions.
- Annotation queries.
- Datasource-type variables.
- Transformations relying on fields/refIds/schemas.
- Library panel references.
- Loki Derived fields pointing to Tempo data source UID.
- Tempo Trace to logs pointing to Loki UID.
- Tempo Trace to metrics pointing to Prometheus UID.
- Dashboard data links referencing other dashboard UIDs and panel IDs.

Pseudocode:

```text
parse source per schema (classic or v2)
load uid mapping for target environment
for each datasource reference defined in schema:
    verify type
    look up target UID in mapping
    assert target UID exists
    update corresponding field
map dashboard/folder/link UIDs using separate table
assert no unresolved placeholders or invalid dev references remain
schema validate -> deploy -> readback -> smoke test
```

Global text replacement risks corrupting descriptions, URLs, or queries; prefer schema-aware JSON traversal with tests.

## 19. Data Source Variables Are an Alternative, Not an ACL

You can create a **Data source** variable allowing one dashboard to switch among permitted Prometheus sources. This helps when multiple clusters share identical schemas and operators actively choose targets.

However, data source variables have drawbacks:

- Easy to pick the wrong environment.
- Cannot reconcile differing label/metric schemas automatically.
- Increase query cost if selecting multiple sources.
- Do not create permission or tenant isolation.
- Unsuitable when production dashboards must lock to a strict source.

When strong auditability and error prevention are needed, fixed data source UIDs or CI-reviewed manifests are generally safer.

## 20. Dashboard URLs, Folder UIDs, and Links

Example link:

```text
https://grafana-prod.example.invalid/d/checkout-health/checkout-service
```

`checkout-health` is the dashboard UID. When dev and prod run on separate instances, reusing the same logical UID preserves URLs under each base hostname. Within one shared scope, assign distinct UIDs to avoid collisions.

### 20.1. Links Hardcoding Dev Hostnames

A data link pointing to `grafana-dev` can send production responders into a dev dashboard. Prefer Grafana-supported internal links; when absolute URLs are required, map base URLs per environment and test.

### 20.2. Folders Alter Permissions

Folder UID/title/permissions are not just menu organization. Moving a dashboard into a shared folder can widen view access; test effective Viewer and data source/backend permissions.

### 20.3. UIDs Are Not Authentication Tokens

Knowing `/d/checkout-health` grants zero access when Grafana RBAC, folder permissions, and backend authorization are properly enforced.

## 21. Signal Links Also Require a UID Contract

Cross-signal diagram:

```mermaid
flowchart LR
    A["Prometheus metrics"] --> B["Dashboard"]
    C["Loki logs"] --> B
    D["Tempo traces"] --> B
    C -->|"Derived fields: tempo UID"| D
    D -->|"Trace to logs: loki UID"| C
    D -->|"Trace to metrics: prom UID"| A
```

A working metrics dashboard **does not prove** metrics→logs→traces links work. Verify:

- Prometheus UID in panel/target queries.
- Loki UID in Logs panels and Tempo Trace to logs.
- Tempo UID in Loki Derived fields and trace links.
- Same tenant/environment across all sources.
- Trace IDs present in logs and adequate time windows.
- Viewer permissions to read target data after clicking.
- Explore/data link paths preserving service, time range, and trace ID.

You cannot fix references stored inside data source provisioning merely by mapping dashboard JSON.

## 22. Git Sync: Repository Connection and UID Control

Grafana Git Sync lets you connect a repo/branch/path to sync dashboards/folders between Git and the Grafana UI, supporting commit/PR workflows and previews depending on provider.

High-level flow:

1. Admin configures Git Sync in **Administration → General → Provisioning** if supported by the instance.
2. Select repository, branch, path, and resource sync target.
3. Create dashboards inside provisioned folders or add via Git.
4. Edit in Grafana → save to branch/PR per workflow.
5. Review and merge PR.
6. Grafana syncs source back to the dashboard UI.
7. Perform readback and smoke tests.

### 22.1. Copy vs. Migrate Differ

Per docs, **copying** a non-provisioned dashboard into Git Sync can generate a new dashboard with a different UID. **Migrating/adopting** resources can preserve UIDs yet requires a dedicated release-ownership transition. Choose carefully so runbook URLs do not break.

### 22.2. Resource Management Limits

Git Sync currently manages only dashboards/folders; data sources, alerts, and library resources need separate mechanisms. Never let another file provisioning or Terraform job write to the same dashboard UID simultaneously.

### 22.3. Folder Metadata

Git Sync can use `_folder.json` with `metadata.name` as an immutable folder UID. Directly altering this UID in Git can break mapping between the Grafana folder and repo folder; rename via supported workflows.

## 23. Multiple Managers and Drift

**Drift** is divergence between desired state in Git and running Grafana.

Situations causing drift:

- Users editing dashboards in UI without committing to source.
- Admins changing data source endpoints manually in Grafana.
- Git Sync and a file provider/Terraform both writing the same UID.
- Manually importing dashboards generating new UIDs.
- Recreating folders with different UIDs.
- Prod running different plugins/schemas than staging.
- CI deploying only JSON while omitting correlation data source configs.

Prevention: inventory owners/managers; branch protection; pre-apply UID conflict checks; post-deploy readback; report unowned resources; never auto-delete before review.

### 23.1. File Provisioning Can Overwrite UI Changes

With `allowUiUpdates: true`, UI edits save to the database, yet subsequent source file updates can overwrite them. Export edits and open a PR to persist changes.

### 23.2. Bidirectional Git Sync Still Needs Review

Syncing from UI back to Git does not replace PR approvals, branch protection, staging tests, or credential management.

## 24. CI/CD: Test Before Staging, Verify After Production

```mermaid
flowchart LR
    A["PR"] --> B["JSON/schema validation"]
    B --> C["UID mapping + env"]
    C --> D["Secret/reference checks"]
    D --> E["Staging deploy"]
    E --> F["Explore + Viewer smoke test"]
    F --> G["Review/promotion"]
    G --> H["Prod deploy"]
    H --> I["Readback + release marker"]
```

### 24.1. Static Checks

- JSON/YAML parse validly and match Classic/V2 schema.
- Dashboard UIDs unique; references mapped.
- Data source UIDs exist with matching types.
- No leftover build placeholders or dev UIDs in prod.
- Grafana variables defined.
- Panel IDs and dashboard links valid.
- No secrets or sensitive PII.
- Metrics/units/thresholds/rate windows reviewed against contracts.

### 24.2. Runtime Checks

- Open the live dashboard in staging.
- Check Panel Inspect/Explore for PromQL/LogQL.
- Test logs→trace and trace→logs if configured.
- Test `service`/`environment` variables, time ranges, and No data.
- Verify target data source endpoints/tenants with valid permissions.
- Test Viewer/restricted roles and backend permissions.
- Measure refresh latency/query budget on heavy dashboards.

### 24.3. Readback Is Critical Evidence

HTTP apply success or green CI is not enough. Post-deploy, read back dashboard resources and data sources from target Grafana; verify UIDs, links, and queries, including 401/403 permission boundaries.

## 25. Security and Principle of Least Privilege

- Never put secrets in Git/CI logs.
- Use secret managers and protected runtime variables.
- Give CI deploy identities only required permissions.
- Never use shared Admin tokens for automation.
- Keep TLS verification enabled; never disable checks just to "get numbers."
- Never treat dashboard variables or query labels as tenant ACLs.
- Configure folder/dashboard and data source/backend permissions properly.
- Review cross-environment data links and raw logs/traces.
- On credential leaks, rotate/revoke immediately and audit history.
- Do not make dashboards public merely because artifacts live in Git.

**A UID is a reference identifier, not a security barrier.** Production `prom-main` can still be over-privileged if backend credentials/permissions are misconfigured.

## 26. Schema/Query Changes Are Behavior Changes

Example error rate on an old metric:

```promql
sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
/
clamp_min(sum(rate(http_requests_total{service="checkout"}[5m])), 1e-9)
```

New metric:

```promql
sum(rate(http_server_requests_total{job="checkout",status_code=~"5.."}[5m]))
/
clamp_min(sum(rate(http_server_requests_total{job="checkout"}[5m])), 1e-9)
```

Fixing the data source UID does not guarantee both calculations are equivalent. Check numerators/denominators, label matching, rate windows, units, counter semantics, zero traffic, and SLO thresholds. If prod uses a different metric schema than dev, use recording rules or explicit dashboard variants.

## 27. Rollback: More Than Reverting One Commit

| Layer | Incident Example | Recovery Method |
| --- | --- | --- |
| Dashboard JSON | Bad change from 5m to 30m rate | Restore query/thresholds, keep UID |
| Data source | `prom-main` points to wrong URL | Restore right URL/credentials |
| Folder | Folder UID/ACL changed | Restore location and permissions |
| Correlation | Tempo points to wrong Loki UID | Restore data source settings |
| Git Sync ownership | Two managers on one UID | Release/migrate proper owner |
| Plugin/schema | V2/classic incompatibility | Pick supported format/version |

### 27.1. Preserve Dashboard UID During Content Rollback

If only a query broke, roll back content onto the **same UID** so URLs/links remain intact. Change UIDs only for new logical resources or approved collision resolution.

### 27.2. File Deletion Policies Affect Rollback

With `disableDeletion: false`, deleting source files can delete dashboards. Git reverts involving file removals/renames must account for this impact beforehand.

### 27.3. Backups and Tags

Record Git commits/release tags, back up exported resources per policy, test staging restores, and perform post-restore readbacks. If a data source secret rotated, an old rollback may no longer authenticate.

## 28. Lab A — Inventorying UIDs and Dependencies

**Objective:** distinguish identifier types and references.

1. In lab Grafana, create dashboard `Checkout Lab Overview`.
2. Add a Prometheus metrics panel and a Loki Logs panel.
3. Add a trace link to Tempo if trace data exists in the lab.
4. Export/inspect version-matched dashboard JSON.
5. Record dashboard `uid`, numeric `id`, panel IDs, data source UIDs, and folder UID.
6. List variables, annotations, dashboard links, and correlation settings.
7. Build a table: `Resource | UID | Type | Owner | Environment`.
8. Flag secrets/URLs that must not be committed.

**Passing criteria:** never confuse dashboard UID with data source UID, panel ID, or folder UID.

## 29. Lab B — Shared UIDs, Distinct URLs Across Two Instances

**Objective:** practice Strategy A.

1. Prepare two independent self-managed lab Grafana instances.
2. Provision `prom-main`, `loki-main`, `tempo-main` with identical UIDs on each instance.
3. Inject different `$PROMETHEUS_URL`, `$LOKI_URL`, `$TEMPO_URL` values per environment.
4. Provision the exact same dashboard JSON referencing data source UID `prom-main`.
5. Confirm dashboard UID `checkout-health` on both instances.
6. Use admin rights to inspect each data source's backend URL.
7. Run queries in Explore; results differ properly per environment data.
8. Simulate a missing env variable in the lab and prove preflight/runtime checks catch it.

**Passing criteria:** single source JSON without cross-querying the wrong environment backend.

## 30. Lab C — Distinguishing ENV Vars from Dashboard Variables

**Objective:** demonstrate variable interpolation boundaries.

1. In lab JSON, set data source UID to `${PROMETHEUS_UID}`.
2. Provision directly without a renderer and observe the UID remains unsubstituted.
3. Switch to fixed UID `prom-main` or placeholder `@@DS_PROM_UID@@` with a build step.
4. In PromQL, use `${service:regex}` and `$__rate_interval`.
5. Test a CI renderer using a placeholder allowlist without touching Grafana variables.
6. Verify rendered JSON contains no `@@DS_PROM_UID@@`.
7. Query with two different `service` variable values.
8. Document why running generic `envsubst` over all JSON is dangerous.

**Passing criteria:** accurately explain provisioning YAML env lookup vs. dashboard runtime interpolation.

## 31. Lab D — Mapping UIDs Between Dev and Prod

**Objective:** practice Strategy B.

1. Create manifests for dev/prod with different Prometheus/Loki/Tempo UIDs.
2. Use a template with `@@DS_PROM_UID@@`, `@@DS_LOKI_UID@@`, `@@DS_TEMPO_UID@@`.
3. Render both artifacts.
4. Parse JSON and verify every required UID mapped.
5. Intentionally put a Tempo UID into a Prometheus target so the validator catches the type mismatch.
6. Check annotations, mixed targets, links, and variables.
7. Confirm target data source UIDs exist on the destination instance.
8. Deploy to staging and verify live Explore/queries.

**Passing criteria:** wrong mappings must fail before production.

## 32. Lab E — File Provisioning and UI Overwrites

**Objective:** identify the source of truth.

1. Configure a lab provider with `allowUiUpdates: false`.
2. Provision a dashboard from a JSON directory.
3. Attempt UI edit/save and record behavior.
4. In a separate test setup, set `allowUiUpdates: true`.
5. Edit a panel via UI and save.
6. Update the Git source file and re-sync.
7. Observe the source file overwriting the database dashboard.
8. Test `disableDeletion` with a dummy dashboard and document the appropriate policy.

**Passing criteria:** never treat UI Save as a Git commit; understand file-deletion risks.

## 33. Lab F — Git Sync and Pull Requests

**Objective:** distinguish Git-managed dashboards from data source provisioning.

1. Verify the lab has Git Sync and matching permissions.
2. Connect the practice repo/branch/path.
3. Create a dashboard inside the provisioned folder.
4. Save to a branch and open a PR or commit via UI.
5. Review UID, queries, units, thresholds, and links.
6. Merge the PR and verify Grafana syncs the source.
7. Confirm data sources are not auto-created merely because dashboards reference them.
8. Compare **copy** vs. **migrate** on a non-provisioned dashboard if supported by the lab.

**Passing criteria:** understand Git Sync currently manages dashboards/folders rather than replacing all provisioning.

## 34. Lab G — Verifying Metrics, Logs, and Traces

**Objective:** validate UIDs across a cross-signal workflow.

1. Provision `prom-main`, `loki-main`, `tempo-main`.
2. Create Prometheus Time series and Loki Logs panels.
3. Configure Loki Derived fields pointing to Tempo UID.
4. Configure Tempo Trace to logs pointing to Loki UID.
5. Open a log with a trace ID, jump to Tempo, and return to Loki.
6. Test a broken UID in the lab and record symptoms.
7. Restore config and test with Viewer and the right tenant.
8. Add correlation references to the release checklist.

**Passing criteria:** metrics panels render accurately and the logs/traces investigation path works end-to-end.

## 35. Lab H — CI Release and Rollback

**Objective:** establish a safe deployment chain.

1. Open a PR changing a 5m query to 30m in the lab.
2. Assess SLI/SLO meaning and on-call impact.
3. Run schema/UID/secret checks.
4. Deploy to staging and smoke test as a Viewer.
5. Tag the release and promote to simulated prod.
6. Read back dashboard JSON/UID, data source refs, and links.
7. Simulate a mapping bug and roll back to the prior release.
8. Confirm `/d/checkout-health` URL stays stable.
9. Document the recovery runbook and owner review.

**Passing criteria:** rollback restores query/source references without generating a new UID.

## 36. Troubleshooting: Committed to Git Yet Grafana Is Still Wrong

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Data source not found | UID missing on target | Compare data source UID/type inventory |
| Prod queries dev | Wrong data source UID/URL/tenant | Inspect backend endpoint |
| JSON still holds `${PROMETHEUS_UID}` | Expected Grafana to env-substitute dashboard | Render in CI or use fixed UIDs |
| YAML `$PROMETHEUS_URL` fails | Env var absent in Grafana process | Inspect container/service env |
| Password with `$` mangled | Double expansion | Use `$ENV_VAR` or escape |
| Dashboard UID changed on import | Copy/import created a new UID | Preserve UID properly |
| Wrong dashboard overwritten | UID collision | Inventory and fix ownership |
| Viewer cannot see dashboard | Folder UID/orgId/ACL differs | Test effective permissions |
| Git Sync and file provider conflict | Two managers on one UID | Assign a single manager |
| UI changes vanish | File source overwrote DB | Commit changes to source |
| Deleting file deleted dashboard | `disableDeletion: false` | Review deletions/rollback |
| Wrong folder structure | Mixed `foldersFromFilesStructure` with `folderUid` | Remove conflicting config |
| V2 panels fail to render | Confused Classic/V2 schemas | Export matching resource schema |
| PromQL variable stripped | Generic `envsubst` | Render allowlisted placeholders only |
| CI green yet No data | Missing smoke tests | Test Explore/Panel Inspect |
| Prometheus error rate off | Metric/label semantics changed | Review query math |
| No Loki logs | Wrong label/tenant/time window | Run LogQL on target source |
| Broken Tempo link | Correlation UID unmapped | Check derived fields/trace-to-logs |
| Missing Library panel | Library resource unmigrated | Manage separately |
| Alerts missing via Git Sync | Outside Git Sync scope | Provision via alerting mechanism |
| Links point to dev | Hardcoded hostname/UID | Use internal links or env mapping |
| 403 mistaken for No data | Backend permission error | Separate auth vs. query errors |
| Rollback deleted resources | Unreviewed deletion/manager policy | Back up and restore within scope |

## 37. Pre-Merge and Pre-Deploy Checklist

1. Dashboard has a single owner, purpose, and manager?
2. Dashboard UID is stable with no collisions?
3. Numeric DB `id` is not hardcoded across environments?
4. Panel IDs preserved where links depend on them?
5. Correct Classic/V2 schema for target version?
6. Prometheus/Loki/Tempo data source UIDs listed?
7. Data source type/UID mappings complete?
8. Every target/annotation data source reference checked?
9. Tempo/Loki correlation UIDs accurate?
10. Dashboard links do not accidentally point to dev?
11. Variables / All / Multi-value tested?
12. No unresolved `@@...@@` placeholders?
13. No unrendered OS env placeholders in dashboard JSON?
14. `${service}` and `$__rate_interval` preserved intact?
15. Data source provisioning env vars injected into Grafana process?
16. Passwords with `$` handled cleanly?
17. Secrets absent from Git/CI logs/artifacts?
18. Data source `version` bumped appropriately for multi-instance setups?
19. Folder UID/orgId/permissions accurate?
20. `folderUid` not mixed with `foldersFromFilesStructure`?
21. `allowUiUpdates` and `disableDeletion` set intentionally?
22. Git Sync not expected to manage data sources/alerts/libraries?
23. No two managers concurrently editing one dashboard UID?
24. Query math/units/thresholds match SLI definitions?
25. Zero cross-tenant data leaks?
26. JSON/YAML schema validations passed?
27. Staging deploy + query smoke tests passed?
28. Viewer and restricted-user tests passed?
29. Production readback matches release?
30. Sync/query error monitoring and rollback marker active?
31. Restore runbook and policy-compliant backups ready?
32. On-call notified if queries or windows changed?

## 38. Self-Check Questions

**1. Why isn't putting JSON in Git enough for portability?** Because data source UIDs, backend URLs, plugins, variables, folders/permissions, and schemas also matter.

**2. How does dashboard UID differ from data source UID?** Dashboard UID identifies the dashboard/URL; data source UID identifies the query backend.

**3. Should you keep numeric DB IDs across environments?** Do not pin local IDs; keep dashboard UID per export schema.

**4. Does Grafana auto-substitute `${PROMETHEUS_UID}` in dashboard JSON?** No. Provisioning env lookup applies only to provisioning config values.

**5. Simple strategy for independent Grafana instances?** Shared logical data source UIDs with per-environment URLs/credentials.

**6. When is UID mapping needed?** When UIDs already differ or multiple environments share one UID scope.

**7. Why avoid generic `envsubst`?** It can corrupt `${service}`, `$__rate_interval`, and Grafana `$` expressions.

**8. Does `allowUiUpdates: true` commit to Git?** No. UI changes save to DB and can be overwritten by source files.

**9. Does Git Sync manage Prometheus/Loki/Tempo data sources?** Not within current docs scope; only dashboards/folders.

**10. Benefit of keeping dashboard UID stable?** Preserves URLs, runbooks, bookmarks, and updates the exact resource.

**11. What does Folder UID affect?** Placement, folder references, and effective permissions.

**12. How do Classic and V2 differ?** Classic has `panels`/`templating`/`time`; V2 has `elements`/`layout`/`variables`/`timeSettings`.

**13. Where does the new API take resource UID from?** `metadata.name` in the API resource, not `metadata.uid`.

**14. Why can metric panels work while trace links fail?** Correlation UIDs, trace IDs, tenants, permissions, or time ranges differ.

**15. What can deleting a dashboard file cause?** With `disableDeletion: false`, the provisioned dashboard can be deleted.

**16. Is a UID an authorization token?** No. Backends and Grafana must enforce RBAC/tenant boundaries.

**17. Why read back after deploy?** Apply success does not prove target Grafana queries, refs, or permissions work.

**18. Should rolling back a bad query change the UID?** Usually no; preserve UID and roll back content.

## 39. Official References and Version Notes

Verify against your actual Grafana release/edition:

- [Grafana — Provision Grafana](https://grafana.com/docs/grafana/latest/administration/provisioning/): data source/dashboard YAML, environment variables, UIDs, and overwrite/deletion policies.
- [Grafana — Introduction to Git Sync](https://grafana.com/docs/grafana/latest/as-code/git-sync/): scope, repositories, and sync management.
- [Grafana — Git Sync provisioned dashboards](https://grafana.com/docs/grafana/latest/as-code/git-sync/provisioned-dashboards/): PR/preview/save workflows.
- [Grafana — Add non-provisioned resources](https://grafana.com/docs/grafana/latest/as-code/git-sync/add-resources/): copy/migrate UIDs and supported resource types.
- [Grafana — Git Sync repositories](https://grafana.com/docs/grafana/latest/as-code/git-sync/use-git-sync/): folder metadata and UID stability.
- [Grafana — Set up Git Sync](https://grafana.com/docs/grafana/latest/as-code/git-sync/git-sync-setup/): providers, branches, paths, permissions.
- [Grafana — Dashboard HTTP API](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/dashboard/): v1/v2 and `metadata.name`.
- [Grafana — HTTP API overview](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/): migrating old/new APIs.
- [Grafana — Foundation SDK](https://grafana.com/docs/grafana/latest/as-code/foundation-sdk/): typed dashboard code.
- [Grafana — Data source management](https://grafana.com/docs/grafana/latest/administration/data-source-management/): data source UIDs and permissions.

UIDs, hostnames, YAML/JSON, and queries in this lesson are lab examples only. Always export and validate against your target Grafana release/edition; never copy sample configs verbatim into production.

## 40. Summary

To **put Grafana dashboard configurations into Git with proper environment variables and UID mappings**, distinguish **dashboard definitions**, **YAML provisioning**, **OS environment variables**, **Grafana dashboard variables**, and **secret management**. Across independent Grafana instances, keeping logical dashboard and data source UIDs consistent while injecting URLs/credentials through YAML provisioning is the cleanest solution. When UIDs genuinely differ, use manifests and schema-aware mapping in CI—never assume Grafana substitutes `${ENV_VAR}` inside dashboard JSON or run blind replacements that break `${service}` and `$__rate_interval`.

UID contracts also govern **folder permissions, dashboard links, Loki Derived fields, Tempo Trace to logs/metrics, library references**, and the **metrics → logs → traces** investigation path. Assign one primary manager per dashboard and remember Git Sync currently covers dashboards/folders only. A deployment is only complete once **readback confirms UIDs, queries, permissions, and links**, drift is observable, and release recovery is ready before incidents strike.
