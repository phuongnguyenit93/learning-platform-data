# Packaging Dashboards as Code and Deploying Across Environments

A dashboard working cleanly in DEV Grafana is not automatically ready to copy verbatim into STAGE or PROD. It might reference a data source UID existing only in DEV, target an uncreated folder, depend on an uninstalled visualization plugin, reference an undeployed Library panel, or filter labels found only in sample data. Exporting JSON and importing blindly without auditing dependencies often leaves panels throwing errors or displaying data from the wrong environment.

This lab belongs to the **Integrated Practice** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module teaches how to design Grafana dashboards to query and visualize **metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources**; learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents. This lesson guides you through packaging a dashboard as a reviewable Git artifact, preparing data source/folder/plugin dependencies, promoting safely across environments, and verifying after every promotion.

> **Final outcome:** A version-controlled dashboard artifact in a repository with a stable UID, accurate data source references, zero secrets, proper provisioning configuration, and controlled promotion across DEV → STAGE → PROD. Post-deploy, learners verify panels, variables, permissions, and metrics/logs/traces links, and can roll back to a prior version if checks fail.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish UI-edited dashboards from version-controlled Git dashboard artifacts.
2. Export dashboards in formats matching your Grafana version and dashboard model.
3. Distinguish numeric dashboard ID, dashboard UID, panel ID, query RefId, data source UID, and folder UID.
4. Locate every data source reference inside panels, targets, variables, annotations, and links.
5. Understand import inputs (`__inputs`) and distinguish them from runtime dashboard variables.
6. Separate dashboard configuration from data source configuration and secrets.
7. Provision Prometheus, Loki, and Tempo data sources with stable UIDs.
8. Configure dashboard file providers or deploy via an appropriate Grafana HTTP API.
9. Manage folder, Library panel, plugin, and alerting dependencies.
10. Parameterize DEV, STAGE, and PROD differences while keeping dashboard logic consistent.
11. Use Git to review diffs, tag releases, and roll back.
12. Design CI validation, deployment ordering, and smoke tests.
13. Detect drift when dashboards are edited directly in the UI.
14. Resolve UID mismatches, missing plugins, folder permissions, secret leaks, and provisioning overwrites.
15. Complete a reproducible artifact promotion lab from DEV to STAGE.

## 2. Big Picture: Dashboard as Code

Dashboard as code treats dashboards as configuration artifacts exported as JSON or resource manifests, tracked in Git for history and peer review, structurally validated prior to deploy, referencing data sources/folders by stable identifiers, deployed via file provisioning or APIs, verified post-deploy, and rolled back via prior artifact versions.

~~~mermaid
flowchart TD
    A["Grafana DEV<br/>Author dashboard"] --> B["Export dashboard artifact"]
    B --> C["Review JSON + dependencies"]
    C --> D["Git commit / pull request"]
    D --> E["CI validation"]
    E --> F["Provision datasources / folders / plugins"]
    F --> G["Deploy dashboard to STAGE"]
    G --> H["Smoke tests: query / panels / permissions"]
    H --> I{"All checks pass?"}
    I -->|No| R["Rollback previous artifact"]
    I -->|Yes| J["Approval / release"]
    J --> K["Deploy dashboard to PROD"]
    K --> L["Production verification"]
~~~

### 2.1. Artifacts Do Not Contain Telemetry Data

Dashboard JSON stores configuration: title, UID, panels, layout, queries, data source references, variables, annotations, links, time settings, field options, thresholds, and visualization settings.

JSON **never packages metric samples, log lines, or trace spans**. Telemetry stays in Prometheus/Loki/Tempo or compatible backends.

### 2.2. Dependencies Are Managed Separately

| Component | Typical Management Location |
|---|---|
| Dashboard | Dashboard JSON / dashboard resource |
| Datasource | Datasource provisioning / API |
| Secret | Secret manager / environment / secure store |
| Folder | Grafana folder resource / provider config |
| Library panel | Library panel resource |
| Plugin | Grafana image/package/plugin management |
| Alert rules | Alerting provisioning / API |
| Contact points / policies | Alerting provisioning / API |
| Backend telemetry | Prometheus/Loki/Tempo deployments and retention |

Never assume one dashboard JSON bundles all dependencies.

## 3. Lab Conventions and Environments

This lab uses three illustrative environments:

| Environment | Purpose | Illustrative Grafana URL | Datasource UID |
|---|---|---|---|
| DEV | Author and test dashboards | https://grafana-dev.example.invalid | prometheus-main, loki-main, tempo-main |
| STAGE | Pre-production testing | https://grafana-stage.example.invalid | Reuse identical UIDs if standardized |
| PROD | Operational use | https://grafana.example.invalid | Reuse identical UIDs if standardized |

`example.invalid` domains are placeholders; substitute your assigned endpoints. Never access or write real data against placeholder domains.

### 3.1. Why Keep Datasource UIDs Identical Across Environments?

If the DEV dashboard references data source UID `prometheus-main`, keeping that same UID in STAGE and PROD lets the exact same artifact work everywhere while each environment swaps its backend URL and credentials in data source config.

### 3.2. When UIDs Differ

Some organizations assign different UIDs across Grafana instances. In that case, use a reviewed build/release step to map UIDs per environment or an import workflow with explicit mapping. Never guess UIDs from display names during deployment.

### 3.3. Separating Configuration and Sensitive Data

- Backend URLs vary per environment.
- Tokens/passwords/certificates must never be committed to Git.
- Dashboards hold no data source secrets.
- CI uses dedicated least-privilege deployment tokens stored in a secret store.
- Never copy production credentials into DEV just to "make a dashboard run".

## 4. Distinguishing Identifiers Before Exporting

| Identifier | Scope | Meaning |
|---|---|---|
| **Dashboard numeric ID** | Single Grafana instance | Internal server-assigned ID; can vary across instances |
| **Dashboard UID** | Dashboard | Stable identifier used in URLs/APIs; preserve across promotions |
| **Panel ID** | Single dashboard | Panel identifier within the dashboard |
| **Query RefId** | Targets inside a panel | Query target reference like A, B, C |
| **Datasource UID** | Datasource in instance | UID referenced by dashboards to bind data sources |
| **Folder UID** | Folder | Folder identifier; distinct from dashboard UID |
| **Library panel UID** | Library panel | Reference to a shared Library panel resource |

### 4.1. Numeric ID Is Not Dashboard UID

A dashboard can have numeric ID `42` in DEV and a different numeric ID in STAGE. Keep UID—such as `checkout-service`—identical so URLs and APIs target the same logical resource across environments.

### 4.2. Panel ID Is Not RefId

Panel ID identifies the panel. RefId identifies one query target inside it. Mixed panels hold multiple RefIds and multiple data source references.

### 4.3. Datasource UID Is Not Datasource Name

Display names can change or collide; UID is the reference saved inside the dashboard. Always verify both data source type and UID before deploying.

## 5. Step 1 — Standardize the Dashboard in DEV

Before exporting, audit the DEV dashboard:

1. Title clearly describes purpose.
2. UID follows organizational naming standards.
3. Dashboard sits in the right folder.
4. Panels include titles and descriptions.
5. Queries contain no hardcoded endpoints or tokens.
6. Datasource references point to agreed UIDs.
7. Variables have sensible defaults.
8. Time range and refresh fit operational goals.
9. Links do not hardcode DEV URLs when promoted.
10. Thresholds and units are meaningful.
11. Library panel dependencies are listed.
12. Related alert rules are documented separately.

### 5.1. Remove Test Data References

If a dashboard uses TestData DB or mock metrics, label it clearly as a lab. Never export a mock dashboard as production-ready without replacing queries and descriptions.

### 5.2. Use Environment Variables Where Appropriate

A dashboard variable like `$environment` filters telemetry environment labels:

~~~promql
sum by (service) (
  rate(http_requests_total{
    env="$environment"
  }[$__rate_interval])
)
~~~

This is a runtime query variable. It **does not swap data source URLs, data source UIDs, or secrets**.

### 5.3. Check Both Panel-Level and Target-Level Datasources

Dashboards can assign data sources at panel level or per query target. In Mixed panels, each RefId can point to a different source. Inspect all targets rather than looking only at the panel header selector.

## 6. Step 2 — Export the Dashboard Artifact

Grafana offers different export modes depending on version and dashboard model—commonly Export dashboard JSON, Download JSON/file, Export for sharing externally, or Export as code/resource representation in newer versions.

### 6.1. UI Steps

1. Open the DEV dashboard to package.
2. Confirm you have view/export permissions.
3. Open **Share** or **Dashboard settings** depending on version.
4. Select **Export**.
5. Choose the format matching your goal: code-managed artifact vs. external sharing/import file.
6. If using external sharing export, carefully review generated inputs and data source mappings.
7. Download the file.
8. Name the file by UID or purpose, e.g., `checkout-service.json`.
9. Open the file and verify title/UID/panels before committing.

Not all export modes generate identical JSON. Save the model supported by your target Grafana instance.

### 6.2. Export for Sharing vs. Provisioning Artifacts

An import-wizard export can include metadata prompting an importer to pick data sources manually. Provisioned artifacts require data source references to resolve automatically in target instances. **UI import mapping and runtime provisioning are distinct workflows.**

### 6.3. Record Artifact Provenance

Record the exporting Grafana version, dashboard UID/title, export timestamp, data source UIDs/types, plugin dependencies, owner, and related commit/release.

## 7. Step 3 — Read and Normalize Dashboard JSON

Classic dashboard JSON typically includes `uid`, `title`, `schemaVersion`, `version`, `panels`, `time`, `timepicker`, and data source references. Newer dashboard resource models may use different schemas.

### 7.1. Illustrative Fragment

The snippet below illustrates only a partial Classic dashboard model:

~~~json
{
  "id": null,
  "uid": "checkout-service",
  "title": "Checkout Service",
  "schemaVersion": 39,
  "version": 1,
  "panels": [
    {
      "id": 1,
      "type": "timeseries",
      "title": "Request rate",
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus-main"
      },
      "targets": [
        {
          "refId": "A",
          "expr": "sum by (service) (rate(http_requests_total{service=\"checkout\"}[5m]))"
        }
      ]
    }
  ]
}
~~~

### 7.2. Common Field Meanings

- **id:** numeric dashboard ID; set to `null` or omit in import/provisioning artifacts per workflow.
- **uid:** stable dashboard identity.
- **title:** human-readable display name.
- **schemaVersion:** dashboard schema version; not the Grafana release version.
- **version:** server-managed revision number incremented on updates.
- **panels:** panel and query configurations.
- **datasource:** data source reference; can appear on panels and targets.
- **refId:** query target identifier inside a panel.

### 7.3. Never Bump `schemaVersion` Manually

Never replace `schemaVersion` with the Grafana release number or increment it arbitrarily. Grafana handles migrations internally by model/version; edit only when documented workflows explicitly instruct it.

### 7.4. Never Delete Fields Just Because You Don't Recognize Them

Before stripping `id`, `version`, `iteration`, `links`, or metadata, confirm your artifact format and import/provisioning path. Deleting needed fields can break configs or migrations.

## 8. Step 4 — Audit Datasource References

Broken data source references are among the most common deployment failures.

### 8.1. Check Every Location Holding Datasource References

Inspect panel-level data sources, target-level data sources, Mixed panel targets, query variables, annotation queries, dashboard-level data source settings if present, Library panel dependencies, and data source links/derived fields.

### 8.2. Mapping Table

| DEV Reference | Desired STAGE/PROD Reference | Verification |
|---|---|---|
| Prometheus UID `prometheus-main` | Same UID | Type and URL match environment |
| Loki UID `loki-main` | Same UID | Tenant/endpoint accurate |
| Tempo UID `tempo-main` | Same UID | Trace endpoint and auth accurate |
| TestData UID | Never use in production | Replace with real telemetry source |

### 8.3. Datasource Name Does Not Substitute for UID

Two environments can both have a data source named "Prometheus" with different UIDs. Dashboards bound to the old UID will not resolve automatically just because display names match.

### 8.4. Build Explicit Mappings When UIDs Differ

If UIDs cannot be standardized across instances, maintain a reviewed environment mapping file and generate artifacts cleanly. Example:

~~~yaml
environments:
  dev:
    prometheus_uid: prom-dev
    loki_uid: loki-dev
    tempo_uid: tempo-dev
  stage:
    prometheus_uid: prom-stage
    loki_uid: loki-stage
    tempo_uid: tempo-stage
  prod:
    prometheus_uid: prom-prod
    loki_uid: loki-prod
    tempo_uid: tempo-prod
~~~

This is an illustrative mapping config, not native Grafana provisioning syntax. CI/CD must translate mappings into valid model references prior to deployment.

## 9. Step 5 — Distinguish `__inputs` from Dashboard Variables

### 9.1. Import Inputs

An export created for the import wizard can embed `__inputs` prompting the importer to choose data sources/values. Conceptual example:

~~~json
{
  "__inputs": [
    {
      "name": "DS_PROMETHEUS",
      "type": "datasource",
      "pluginId": "prometheus",
      "label": "Prometheus"
    }
  ]
}
~~~

This metadata serves the interactive UI import wizard. Never treat it as a runtime variable selectable after provisioning.

### 9.2. Dashboard Variables

Variables like `service`, `environment`, or `cluster` let viewers filter queries dynamically at view time.

### 9.3. Comparison

| Aspect | `__inputs` | Dashboard Variable |
|---|---|---|
| Purpose | Mapping during import/sharing | Filtering/controlling queries while viewing |
| Timing | Import workflow | Runtime/dashboard interaction |
| Swaps datasource UID on provisioning? | Not automatically | Not automatically |
| Replaces secret managers? | No | No |
| Example | Pick data source on import | Filter `service=checkout` |

### 9.4. With File Provisioning

When using dashboard file providers, do not expect an interactive wizard to prompt for `__inputs` mappings. Data source references must resolve directly inside the target instance. Standardize UIDs or build mapped artifacts before deploying.

## 10. Step 6 — Separate Datasource Provisioning from Dashboards

Data sources are independent dependencies that must be ready before dashboards load.

### 10.1. Datasource Provisioning Example

Illustrative `provisioning/datasources/metrics.yaml`:

~~~yaml
apiVersion: 1
datasources:
  - name: Prometheus
    uid: prometheus-main
    type: prometheus
    access: proxy
    url: $PROMETHEUS_URL
    isDefault: true
    editable: false
    jsonData:
      timeInterval: 15s
~~~

### 10.2. Field Meanings

- `apiVersion`: provisioning file schema version.
- `name`: display name.
- `uid`: identifier referenced by dashboards.
- `type`: data source plugin type.
- `access`: how Grafana connects (e.g., `proxy`).
- `url`: environment-specific endpoint.
- `isDefault`: whether this is the default data source.
- `editable`: whether UI edits are permitted.
- `jsonData`: non-secret configuration settings.

Exact settings depend on plugin and Grafana version. Never copy this verbatim if your data source requires auth, TLS, or custom headers.

### 10.3. Loki and Tempo

Additional sources can be provisioned alongside:

~~~yaml
apiVersion: 1
datasources:
  - name: Loki
    uid: loki-main
    type: loki
    access: proxy
    url: $LOKI_URL
    editable: false
  - name: Tempo
    uid: tempo-main
    type: tempo
    access: proxy
    url: $TEMPO_URL
    editable: false
~~~

Each plugin defines its own `jsonData`/auth options. Check plugin docs and data source health prior to dashboard deployment.

### 10.4. Secrets

Store credentials in a secret manager or approved secret/environment injection mechanism. Conceptual example:

~~~yaml
secureJsonData:
  httpHeaderValue1: $PROMETHEUS_BEARER_TOKEN
~~~

Use only when the corresponding custom header is configured in `jsonData`, and verify environment variable substitution syntax for your Grafana version. Never commit real token values to Git.

### 10.5. Secure Fields Do Not Read Back as Plaintext

Grafana does not return stored secrets in plaintext via data source API responses; metadata only indicates secure fields are set. Secret lifecycles must be managed outside dashboard artifacts.

## 11. Step 7 — Configure Folders and Permissions

Dashboards can provision cleanly yet land in the wrong folder or remain inaccessible to viewers.

### 11.1. Folder Dependency

- Create folders before deploying if required by your workflow.
- Use stable folder UIDs where supported by APIs.
- With file providers, folders are set by provider configs or directory layouts per configuration.
- Verify the target organization/namespace.

### 11.2. Dashboard Provider Example

Illustrative `provisioning/dashboards/provider.yaml`:

~~~yaml
apiVersion: 1
providers:
  - name: platform-dashboards
    orgId: 1
    folder: Services
    type: file
    disableDeletion: false
    editable: false
    updateIntervalSeconds: 30
    options:
      path: /var/lib/grafana/dashboards/platform
~~~

Illustrative file provisioning configuration. The `path` must exist and be readable by the Grafana process. Folder and organization names must match the target instance.

### 11.3. Viewer Permissions

Test folder permissions, dashboard permissions, data source permissions per edition/config, backend tenant/query permissions, and data links/Explore access. Admin access never proves Viewers can see all panels.

## 12. Step 8 — Check Plugin and Library Panel Dependencies

### 12.1. Visualization Plugins

Dashboards may rely on non-built-in panel plugins. Record plugin IDs, required/tested versions, data source plugin dependencies, target Grafana compatibility, and plugin option migrations.

### 12.2. Library Panels

Library panels are standalone resources; dashboard JSON often stores only a Library panel UID reference. During deployment:
1. Provision/create the Library panel first.
2. Keep its UID consistent.
3. Deploy dashboards referencing it.
4. Verify panels resolve cleanly.

### 12.3. Other Dependencies

Alert rules, contact points, notification policies, recording rules, and linked drill-down dashboards may need separate deployment. List them in a release manifest rather than assuming dashboard JSON bundles them.

## 13. Step 9 — Repository Organization

Illustrative repository layout:

~~~text
observability/
  grafana/
    dashboards/
      services/
        checkout-service.json
        payment-service.json
    provisioning/
      datasources/
        metrics.yaml
        logs-traces.yaml
      dashboards/
        provider.yaml
    environments/
      dev.yaml
      stage.yaml
      prod.yaml
    manifests/
      dashboard-dependencies.yaml
    README.md
~~~

Actual structure follows organizational conventions. This illustrates a deployment repo layout, not a mandate to create new files during the lab.

### 13.1. Separate Artifacts from Environment Settings

- `dashboards/`: dashboard logic, queries, and visualizations.
- `provisioning/datasources/`: data source definitions.
- `environments/`: secret-free endpoint/UID mappings.
- `manifests/`: dependencies, versions, owners.
- Secret values: stored outside the repository.

### 13.2. Example Dependency Manifest

~~~yaml
dashboard:
  uid: checkout-service
  file: dashboards/services/checkout-service.json
  folder: Services
  owner: observability-team
  datasources:
    - prometheus-main
    - loki-main
    - tempo-main
  plugins:
    - grafana-piechart-panel
  libraryPanels:
    - service-health-summary
~~~

This manifest is internal pipeline documentation, not a native Grafana schema.

## 14. Step 10 — Review Artifacts Before Committing

JSON review checklist:

1. Is UID stable and compliant with conventions?
2. Are title and description clear?
3. Are any TestData references left behind?
4. Are all data source UIDs/types listed in the dependency manifest?
5. Are panel-level and target-level refs covered?
6. Do variables and annotations point to valid data sources?
7. Do links contain hardcoded DEV URLs?
8. Are any tokens, passwords, cookies, or header secrets embedded?
9. Are plugin and Library panel dependencies listed?
10. Are target folder and permissions defined?
11. Do queries reference labels/schemas existing in target environments?
12. Are any panels blank or accidentally hidden by transforms?
13. Are time range and refresh sensible?
14. Does the dashboard model/version match target Grafana?
15. Does JSON parse cleanly and does the diff contain only intentional edits?

### 14.1. Secret Scanning

Scan artifacts for sensitive keys/values using organizational scanners. Keys like `password`, `token`, `authorization`, and `apiKey` are helpful search heuristics, though not exhaustive. Never print secret values into CI logs.

### 14.2. JSON Syntax Validation

Example using `jq`:

~~~bash
jq empty dashboards/services/checkout-service.json
~~~

This only verifies JSON syntax. It does not prove Grafana schema validity, plugins, or queries work.

### 14.3. Diff Review

Use `git diff` to check query edits, data source UID shifts, deleted panels, threshold/unit updates, variable default changes, UID/title edits, and noisy export metadata. Never blindly merge massive formatter diffs without understanding them.

## 15. Step 11 — Commit and Version Control

Descriptive commits explain dashboard intent, e.g.:

~~~text
feat(grafana): add checkout service dashboard
fix(grafana): correct Loki datasource reference
chore(grafana): align datasource UID across environments
~~~

### 15.1. Pull Request Review

PRs should note what problem the dashboard solves, dashboard UID/title/folder, data source/plugin dependencies, added/modified panels and queries, redacted screenshots where helpful, executed smoke tests, risk/rollback notes, and owner.

### 15.2. Never Commit Secrets

Never commit Grafana API tokens, data source tokens, client secrets, private keys, or cookies. If a secret leaks into Git, rotate/revoke it per incident procedures; deleting the file in a follow-up commit does not purge it from Git history.

### 15.3. Tag Releases

Once STAGE passes tests, tag the release commit so everyone knows the exact artifact promoted. PROD must deploy that exact tested artifact—never re-export from DEV after STAGE passes.

## 16. Step 12 — Choosing a Deployment Method

| Method | Best When | Notes |
|---|---|---|
| **File provisioning** | Dashboards managed as files deployed alongside Grafana config/containers | Requires volume mounts, provider config, and dependency order |
| **HTTP API** | Pipelines push updates to a running Grafana instance | Requires least-privilege service account token and matching API/model |
| **UI import** | Lab / one-off migrations or manual mapping | Poor fit for repeatable automated promotions |

### 16.1. File Provisioning

Grafana reads dashboard files per provider settings, polling on configured intervals. Provisioned dashboards are treated as managed artifacts; UI edits may be blocked or overwritten depending on `editable`/provider settings.

### 16.2. HTTP API

Dashboard APIs let you fetch dashboards by UID, create/update them, specify target folders, and manage overwrites/version conflicts. Endpoints and payloads differ between Classic dashboard APIs and newer dashboard resource APIs. Follow API docs matching your instance's version/model; never send Classic JSON to endpoints expecting another resource schema.

### 16.3. UI Import

UI import prompts for data source mappings, folder, and title—useful when manual input mapping is desired. In CI/CD, generate artifacts whose references resolve automatically rather than relying on manual clicks.

## 17. Step 13 — Deploying via File Provisioning

### 17.1. Preparation

On STAGE:
1. Verify Grafana version.
2. Verify required plugins are installed.
3. Provision folders/permissions per workflow.
4. Provision data sources with expected UIDs.
5. Health-check data sources.
6. Mount dashboard artifacts at the provider's readable path.
7. Verify file ownership and read permissions.

### 17.2. Deployment Order

~~~mermaid
flowchart TD
    P["Grafana instance ready"] --> V["Validate Grafana/plugin versions"]
    V --> F["Create folders and permissions"]
    F --> D["Provision datasources"]
    D --> H["Health-check datasources"]
    H --> L["Provision Library panels"]
    L --> A["Load dashboard files"]
    A --> T["Smoke-test panels and variables"]
~~~

Exact sequencing depends on deployment tooling and providers. The core principle: dashboard references must resolve when dashboards load and viewers open panels.

### 17.3. Provider Path

`options.path` must be mounted into the Grafana container/host. In Kubernetes, verify ConfigMap/volume mounts and file permissions. A file existing on a CI runner does not mean the Grafana pod can read it.

### 17.4. Updates and Deletions

Provider options like `disableDeletion`, `allowUiUpdates`, and `updateIntervalSeconds` govern lifecycle behavior. Understand version-specific semantics before enabling auto-deletion or UI edits. Never test deletion policies on production folders without a rollback plan.

## 18. Step 14 — Deploying via HTTP API

Conceptual Classic dashboard API example:

~~~bash
curl -sS \
  -H "Authorization: Bearer $GRAFANA_API_TOKEN" \
  "$GRAFANA_URL/api/dashboards/uid/checkout-service"
~~~

Fetches a dashboard by UID; responses typically wrap the dashboard object and metadata. Keep API tokens strictly inside CI secret stores—never commit them.

### 18.1. Updating Dashboards

With Classic APIs, pipelines typically post the dashboard object alongside folder/overwrite metadata to the dashboard API endpoint matching your version. Pseudocode:

~~~json
{
  "dashboard": {
    "id": null,
    "uid": "checkout-service",
    "title": "Checkout Service",
    "panels": []
  },
  "folderUid": "services-folder",
  "overwrite": true,
  "message": "Deploy checkout-service release"
}
~~~

This is an abbreviated conceptual payload, **not a complete dashboard**. Consult your instance's API docs for exact routes and payload schemas.

### 18.2. Tokens and Permissions

CI service accounts need only permission to create/update dashboards in the target folder and approved dependency operations. Never grant instance-wide admin tokens when narrow scoped permissions suffice.

### 18.3. Conflicts and Retries

If a dashboard's server version changed between export and deploy, APIs may return conflicts or require explicit overwrite. Pipelines should fetch current state, inspect version/UID, halt on unexpected drift for review, or proceed strictly per approved policy. Never retry blindly with `overwrite: true`.

## 19. Step 15 — Environment-Specific Datasource Config

Keep the dashboard artifact identical whenever possible; vary endpoints and auth inside data source provisioning.

| Parameter | DEV | STAGE | PROD |
|---|---|---|---|
| Prometheus URL | DEV endpoint | STAGE endpoint | PROD endpoint |
| Loki URL | DEV endpoint | STAGE endpoint | PROD endpoint |
| Tempo URL | DEV endpoint | STAGE endpoint | PROD endpoint |
| Datasource UID | prometheus-main | prometheus-main | prometheus-main |
| Credentials | DEV secret | STAGE secret | PROD secret |
| Tenant | DEV tenant | STAGE tenant | PROD tenant |

### 19.1. Identical UID, Different Endpoint

Shared UIDs mean dashboards need zero reference rewrites across environments. Endpoints and credentials belong to each instance's data source configuration.

### 19.2. Divergent UIDs, Generated Artifacts

When UIDs cannot match, pipelines must rewrite references via reviewed mappings. Never run blind global `sed` replacements, which can corrupt titles, descriptions, query literals, or variable names.

### 19.3. Tenant Is Not a Free-Form Variable

Tenants typically enforce security boundaries. Configure only tenants granted to that service account/instance. Never let dashboard variables pick unauthorized tenants.

## 20. Step 16 — CI Validation

Pipelines can enforce:

1. JSON syntax validation.
2. Repository-wide dashboard UID uniqueness check.
3. Datasource UID/type reference check.
4. Plugin dependency check.
5. Secret scanning.
6. Version-matched dashboard model/schema validation.
7. Query linting/smoke testing against a lab backend if available.
8. Test-import into a disposable Grafana container matching target version.
9. API fetch/readback confirming persistence.
10. Diffing deployed artifact against source artifact.

### 20.1. JSON Syntax Is Not Semantic Validation

Passing `jq` only confirms valid JSON syntax. It never guarantees data sources exist, queries match backend schemas, plugins are installed, variables populate, folders/permissions work, or data frames fit visualizations.

### 20.2. Disposable Grafana

Running an ephemeral Grafana container matching target version/plugins catches schema/model issues prior to STAGE deployment. Pair with mock/lab data sources to test live queries.

### 20.3. Prevent CI from Overwriting Production Unexpectedly

Separate validation pipelines from deployment pipelines. Pull requests from untrusted forks or unreviewed branches must never receive production secrets or deployment permissions.

## 21. Step 17 — Post-Deploy Smoke Tests

| Check | How to Verify | Expected Result |
|---|---|---|
| Dashboard UID | Open URL / GET API | Exact expected UID |
| Title/folder | UI / API | Right folder and title |
| Datasource references | Panel editor / JSON | UID/type resolve cleanly |
| Prometheus panels | Query inspector | Zero query errors, valid data |
| Loki panels | Explore / Logs panel | Accurate labels/time range |
| Tempo panels/links | TraceQL / trace ID | Opens sample trace |
| Variables | Dropdown / preview | Populates expected options |
| Transformations | Inspect Data | Fields/rows intact |
| Viewer access | Test account | Sees authorized panels cleanly |
| Refresh/time range | UI | Matches configuration |
| Browser render | Dashboard UI | Zero plugin errors |

### 21.1. Test Individual Sources Before Correlation

Verify each data source standalone first, then verify metrics → logs → traces links. A working Prometheus panel never proves Loki or Tempo links work.

### 21.2. Never Rely Solely on No Data as a Smoke Test

No data can mask broken endpoints, wrong time ranges, or mismatched tenants. Smoke test against a known metric/log/trace fixture with verified query permissions.

## 22. Step 18 — Promotion DEV → STAGE → PROD

~~~mermaid
flowchart LR
    D["DEV<br/>Author + export"] --> G["Git<br/>Review + CI"]
    G --> S["STAGE<br/>Deploy exact artifact"]
    S --> Q{"Smoke tests pass?"}
    Q -->|No| B["Rollback STAGE"]
    Q -->|Yes| A["Release approval"]
    A --> P["PROD<br/>Deploy same artifact"]
    P --> V["Verify production"]
~~~

### 22.1. Never Re-Export Mid-Promotion

The exact artifact tested in STAGE must be promoted to PROD. Re-exporting from DEV after STAGE passes risks shipping untested changes.

### 22.2. Configs Differ, Dashboard Logic Stays Intact

Datasource URLs/secrets/tenants vary per environment. Dashboard UID, query intent, panel layout, and variable semantics should stay consistent unless explicitly modified.

### 22.3. Pre-PROD Gates

Require passing CI validation, passing STAGE smoke tests, clean security/secret scan, owner review, tracked release artifact checksum/commit tag, and a ready rollback artifact.

### 22.4. Deployment Timing

Deploy within approved release windows. Avoid modifying dashboards mid-incident unless you have verified the dashboard is not on-call's active diagnostic tool.

## 23. Step 19 — Rollback

Dashboard rollback typically redeploys the previous artifact version. It does not automatically roll back separately deployed data sources or backend changes.

### 23.1. Procedure

1. Identify the broken dashboard UID.
2. Record the current commit/release.
3. Locate the last known-good artifact.
4. Confirm data source/plugin dependencies still exist.
5. Redeploy the previous artifact to the exact folder/UID.
6. Open the dashboard and run smoke tests.
7. Verify Viewer permissions.
8. Document rollback reason and impacted release.

### 23.2. Never Roll Back Blindly

If the new release introduced a new data source UID or Library panel dependency, verify the older dashboard still resolves properly. Never delete a data source just because a dashboard rolled back.

### 23.3. Roll Back Datasources Separately

If data source config also broke, roll back provisioning/secret versions via owners. Never reintroduce revoked tokens.

## 24. Step 20 — Drift and Source of Truth

Drift occurs when live Grafana configuration diverges from Git artifacts.

### 24.1. Causes

- Users edit dashboards directly in the UI.
- Provisioning files get edited manually outside Git.
- Unmanaged scripts call Dashboard APIs.
- Datasource UID/URLs get edited directly.
- One environment receives an uncommitted hotfix.

### 24.2. Detection

Export live dashboards and diff against Git artifacts; query API by UID and compare models; monitor version/update timestamps; check provider sync/provisioning logs; audit data source UIDs/configs via API or instance admin.

### 24.3. UI Edit Policies

For file-provisioned dashboards, UI editability depends on provider settings and Grafana version. With `editable: false`, UI edits are blocked. If UI updates are allowed, clarify whether edits write back or get overwritten by the provider. **Git/repository should be explicitly established as the source of truth.**

### 24.4. Emergency Hotfixes

If a UI hotfix is unavoidable:
1. Record UID, diff, and justification.
2. Test the change.
3. Export the updated artifact immediately.
4. Commit to Git.
5. Re-align pipelines to the source of truth.
6. Verify other environments stay synchronized.

## 25. Step 21 — Handling Dashboard Models and Grafana Versions

Grafana supports evolving dashboard models/resource versions. Classic JSON, V1 Resource, and V2 Resource artifacts do not necessarily share root fields or API endpoints.

### 25.1. Before Migrating

- Identify the exported dashboard model.
- Check source and target Grafana versions.
- Read migration/compatibility notes.
- Verify plugins support the newer model.
- Use APIs/exporters matching that model.
- Test-import in a disposable instance first.

### 25.2. `schemaVersion`

In Classic dashboard JSON, `schemaVersion` tracks dashboard schema version—not Grafana release version. Never bump `schemaVersion` arbitrarily to force imports.

### 25.3. API Versions

Classic dashboard APIs and resource APIs differ in routes, payloads, namespaces, and semantics. Never send Classic payloads to resource endpoints if instance docs require resource schemas.

## 26. Step 22 — Managing Alerting and Related Resources

Dashboards deploy into broader observability stacks where alerting resources follow separate lifecycles.

| Resource | Embedded in Dashboard JSON? | Where Managed |
|---|---|---|
| Dashboard panels/queries | Usually inside dashboard model | Dashboard artifact |
| Datasource config | Not complete secret config | Datasource provisioning / API |
| Alert rules | Not inside dashboard model by default | Alerting provisioning / API |
| Contact points | No | Alerting provisioning / API |
| Notification policies | No | Alerting provisioning / API |
| Recording rules | Belong to Prometheus/Mimir/backend | Rule config / backend deployment |
| Library panels | Separate resource | Library panel provisioning / API |
| Plugins | No | Grafana image / plugin management |

If panels link to alert rules or query recording rules, document dependencies and deploy in dependency order.

## 27. Step 23 — Deployment Security

### 27.1. Secrets

- Never commit tokens/passwords/private keys.
- Never embed secrets in dashboard JSON or variable defaults.
- Use approved secret managers or environment injection.
- Rotate/revoke exposed tokens immediately.
- Never print secrets in CI logs.

### 27.2. API Service Accounts

- Use dedicated service accounts for pipelines.
- Scope permissions strictly to target folders/resources.
- Separate tokens across DEV/STAGE/PROD.
- Enforce expiry/rotation policies.
- Never share tokens between pipelines and human users.

### 27.3. Least Privilege

CI needs only dashboard deploy access inside target folders and approved dependency actions—not instance-wide admin privileges when admin tasks aren't required.

### 27.4. Logs and Traces Data

Dashboard JSON stores queries and labels, while panel descriptions/links can accidentally expose internal details. Never commit sample queries containing PII, tenant secrets, or sensitive internal URLs.

## 28. Practice Exercise A — Export and Review Dashboard

**Objective:** Produce a reviewable artifact from a DEV dashboard.

1. Open your lab dashboard from an earlier lesson or an assigned demo dashboard.
2. Confirm dashboard UID and title.
3. Verify data source references.
4. Open Export and pick the artifact-friendly format.
5. Save the JSON file into your lab repository working copy.
6. Verify JSON parses cleanly with a validator.
7. Locate `uid`, `title`, `panels`, `datasource`, and `targets`.
8. Confirm zero tokens/passwords appear.
9. Record Grafana version and plugin dependencies.
10. Generate a diff and explain changes.

**Passing criteria:** An identifiable dashboard artifact with verified UID, data source dependencies, and zero secrets.

## 29. Practice Exercise B — Standardize Datasource UIDs

**Objective:** Make the dashboard artifact reusable across environments.

1. List data source types/UIDs in DEV.
2. List data source types/UIDs in STAGE (using provided details).
3. Identify matching vs. divergent UIDs.
4. Where feasible, propose standardizing UIDs via data source provisioning.
5. Otherwise, build a mapping manifest.
6. Inspect both panel-level and target-level data source refs.
7. Inspect variables/annotations.
8. Generate the mapped lab artifact.
9. Open on STAGE and verify data sources resolve cleanly.
10. Never alter production endpoints/secrets during practice.

**Passing criteria:** Explains clearly how data source references resolve across environments.

## 30. Practice Exercise C — Provision Dashboard to STAGE

**Objective:** Deploy via file provider or API in an authorized lab.

1. Verify STAGE Grafana version and plugin dependencies.
2. Create folder `Services` or your assigned folder.
3. Provision Prometheus/Loki/Tempo data sources per lab config.
4. Verify data source health.
5. Place dashboard JSON in provider path or push via provided API.
6. Confirm dashboard UID.
7. Open dashboard from its folder.
8. Inspect every panel.
9. Test using a Viewer role.
10. Archive smoke test results.

**Passing criteria:** Dashboard deployed in STAGE with all dependencies resolved in that environment.

## 31. Practice Exercise D — CI Validation and Promotion

**Objective:** Design a repeatable pipeline.

1. Store dashboard artifact in Git.
2. Open a PR with clear title/description.
3. Add JSON syntax validation.
4. Add secret scanning.
5. Add data source UID/reference validation.
6. Verify plugin dependencies.
7. Test-import into disposable Grafana of matching version if available.
8. Deploy the exact commit/artifact to STAGE.
9. Run smoke tests.
10. Tag the release.
11. Obtain approval per policy.
12. Promote that exact artifact to PROD.
13. Never re-export from DEV mid-promotion.
14. Record checksum/commit for auditability.

**Passing criteria:** Traces exactly which artifact was tested, which was deployed, and post-deploy verification evidence.

## 32. Practice Exercise E — Drift and Rollback

**Objective:** Detect UI edits outside the source of truth.

1. Fetch the dashboard artifact from Git.
2. Fetch the live dashboard by UID from lab Grafana.
3. Compare JSON/diff.
4. Identify edits originating from the UI.
5. If intentional, export and commit them.
6. If unintended, redeploy the approved Git artifact.
7. Re-check panels/variables post-rollback.
8. Record before/after releases.
9. Confirm data source dependencies were not accidentally deleted.
10. Document rules preventing recurring drift.

**Passing criteria:** Restores dashboard to a versioned artifact without breaking data sources or linked resources.

## 33. Troubleshooting Packaging and Deployment

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Dashboard imports, data source missing | UID/type absent | Provision data source first or map artifact |
| Datasource name matches, query fails | Different UID | Inspect UID in panel/target |
| Dashboard opens, panels No data | Different endpoint/tenant/labels/time range | Test data source and query in Explore |
| Dashboard hits wrong environment | Wrong data source URL mapping | Check environment provisioning |
| `__inputs` ignored on provision | Import metadata ≠ runtime config | Resolve data source UID before deploy |
| Library panel missing | Library resource undeployed | Provision Library panel before dashboard |
| Visualization not found | Missing plugin or version mismatch | Install/align plugin per manifest |
| Dashboard in wrong folder | Wrong provider/folder mapping | Check folder name/UID/org |
| Viewer cannot see it | Folder/dashboard/data source permissions | Test role and policies |
| UI edit gets overwritten | File provider / source of truth | Commit hotfix or deploy proper artifact |
| API returns conflict | Unexpected version mismatch | Fetch live version, review, resolve conflict |
| API returns 401/403 | Wrong CI token or permissions | Inspect service account scope |
| CI JSON passes, deploy fails | Invalid schema/query/dependency | Test-import into sandbox Grafana and smoke test |
| DEV passes, STAGE fails | Different plugins/versions/data/schemas | Compare environment manifests |
| STAGE passes, PROD fails | Different endpoint/tenant/permissions/capacity | Check prod-specific data source config |
| Secret scanner alerts | Secret leaked into artifact | Revoke/rotate and purge from history per policy |
| Dashboard UID changes post-import | Export/import created new identity | Preserve exact UID and verify URLs |
| Numeric dashboard ID differs | Instance assigns sequential IDs | Never key cross-env mappings on numeric ID |
| Folder not created | Wrong provider/API order or permissions | Create folder first and check permissions |
| Mixed panel fails on one query | One target UID/ref wrong | Inspect each RefId |
| Annotations missing | Broken annotation data source/query mapping | Check annotation config |
| Variable empty in STAGE | Different labels/schema/permissions | Check variable data source and preview values |
| API update duplicates dashboard | Unstable UID or wrong create semantics | GET by UID and follow update API |
| Provisioning ignores file updates | Wrong provider path/watch interval/permissions | Check mounts, file paths, and logs |
| File provider cannot read file | Wrong owner/mount/permissions | Inspect inside Grafana container |
| Rollback leaves broken panels | New dependency deleted/changed | Check data source/plugin/library compatibility |

### 33.1. Investigation Order When Deployed Dashboard Fails to Run

1. Verify dashboard UID/title/folder.
2. Verify Grafana model/version.
3. Verify plugin dependencies.
4. Verify data source UID/type.
5. Check data source health and environment endpoint.
6. Test individual queries in Explore.
7. Check variables/annotations.
8. Check Library panels/links.
9. Check Viewer permissions.
10. Check provisioning/API logs and drift.

## 34. Submission and Evaluation Criteria

Learners submit exported dashboard JSON/resource artifact, dashboard UID/title, DEV/STAGE data source dependency mapping, plugin/folder/library dependency manifest, JSON/secret scan evidence, deployment method description, smoke test results, commit/tag/release reference, rollback plan, and one simulated error with resolution.

| Criterion | Points |
|---|---:|
| Exports proper artifact/model preserving UID | 10 |
| Distinguishes dashboard UID / numeric ID / panel ID / datasource UID | 10 |
| Audits and maps datasource references cleanly | 15 |
| Zero secrets in Git or dashboard JSON | 10 |
| Folder/plugin/library dependencies managed | 10 |
| Deployment ordering and provisioning/API accurate | 15 |
| CI validation and smoke tests | 10 |
| Promotes exact tested artifact | 10 |
| Explains drift and rollback clearly | 5 |
| Clear release and owner documentation | 5 |
| **Total** | **100** |

### 34.1. Proficiency Levels

- **90–100:** Reproducible artifact, clear UID/dependencies, STAGE smoke tests pass, rollback actionable.
- **75–89:** Deploys cleanly yet misses minor dependency/test/documentation items.
- **60–74:** Exports/imports manually without proving safe promotion.
- **Below 60:** Works only manually in DEV or fails to verify data source references.

## 35. Dashboard Release Checklist

- [ ] Stable dashboard UID.
- [ ] Clear title, description, and folder.
- [ ] Artifact matches target dashboard model/API.
- [ ] Numeric ID never used as a cross-environment key.
- [ ] Datasource type/UID audited across all panels/targets.
- [ ] Variables and annotations point to valid data sources.
- [ ] `__inputs` not confused with runtime variables.
- [ ] Datasource provisioning separated from dashboards.
- [ ] Per-environment endpoints managed cleanly.
- [ ] Secrets stored in approved secret manager / secure env store.
- [ ] Zero tokens/passwords/cookies in JSON/Git/CI logs.
- [ ] Folder UID/name/org verified.
- [ ] Plugin IDs/versions documented.
- [ ] Library panels provisioned.
- [ ] Alerting/recording rule dependencies tracked separately.
- [ ] JSON parsing and model validation pass.
- [ ] Secret scan passes.
- [ ] Git diff peer-reviewed.
- [ ] CI uses least-privilege service account token.
- [ ] Datasources provisioned and health-checked before dashboards.
- [ ] Dashboard deployed into exact folder/UID.
- [ ] Prometheus, Loki, and Tempo smoke-tested independently.
- [ ] Variables, links, and annotations tested.
- [ ] Viewer role tested.
- [ ] Exact STAGE-tested artifact promoted to PROD.
- [ ] Release tag/commit/checksum recorded.
- [ ] Rollback artifact and dependency plan ready.
- [ ] Source of truth and UI edit policy published.
- [ ] Drift checked post-hotfix.
- [ ] No sample data mistaken for production telemetry.

## 36. Self-Check Questions

**Question 1.** What does dashboard as code provide over saving dashboards solely in the UI?

**Question 2.** Does dashboard JSON bundle metric/log/trace samples?

**Question 3.** How does numeric dashboard ID differ from UID?

**Question 4.** What are Panel ID and query RefId used for?

**Question 5.** Why doesn't data source name replace data source UID?

**Question 6.** How do `__inputs` differ from dashboard variables?

**Question 7.** Why doesn't file provisioning launch an interactive import wizard to map `__inputs`?

**Question 8.** Why provision data sources before dashboards?

**Question 9.** Why does sharing identical data source UIDs across environments simplify promotion?

**Question 10.** If data source UIDs differ, where must mapping happen?

**Question 11.** Is `schemaVersion` the same as the Grafana version?

**Question 12.** Why avoid deleting JSON fields simply because you don't understand them?

**Question 13.** Where should data source secrets be stored?

**Question 14.** Do Library panels require separate deployment?

**Question 15.** How do plugin versions impact dashboard artifacts?

**Question 16.** How do file provisioning and HTTP API deployment differ?

**Question 17.** Why isn't passing CI JSON syntax parsing sufficient?

**Question 18.** What should post-deploy smoke tests verify?

**Question 19.** Why promote the exact artifact tested in STAGE to PROD?

**Question 20.** How do UI edits on provisioned dashboards cause drift?

**Question 21.** How do you roll back a dashboard without accidentally deleting a data source?

**Question 22.** Are alert rules and contact points automatically embedded in dashboard JSON?

**Question 23.** Why test using a Viewer role?

**Question 24.** When an API returns a conflict, why avoid blind overwrites?

**Question 25.** What evidence proves a dashboard was packaged and deployed properly?

### Suggested Answers

1. Version control, peer review, CI validation, controlled promotion, and reproducible rollback.
2. No; it stores only configuration and query references.
3. Numeric ID is instance-local and may vary; UID is the stable cross-environment dashboard identity.
4. Panel ID identifies the panel; RefId identifies a query target within it.
5. Dashboards bind by UID reference rather than resolving solely by display name.
6. `__inputs` serve import-time mapping; variables control queries interactively at view time.
7. File providers load artifacts directly without running an interactive UI wizard.
8. Panels need resolvable data source references on load.
9. Dashboard artifacts need zero data source UID rewrites across environments.
10. Inside a reviewed, controlled artifact build/mapping step.
11. No; it denotes the dashboard schema model version.
12. You risk stripping metadata, settings, or migration fields needed by Grafana.
13. An approved secret manager or secure environment injection mechanism.
14. Yes, because Library panels are standalone resources.
15. Missing or mismatched plugin versions can break panels or query options.
16. File providers read artifacts from the filesystem; APIs push directly into a running instance.
17. JSON syntax checks never verify schema compatibility, queries, plugins, data sources, or permissions.
18. UID/folder, data sources, panels, variables, logs/traces, permissions, and browser console errors.
19. Ensures PROD runs the exact artifact verified during testing.
20. UI state diverges from Git; file providers may block edits or overwrite them on sync.
21. Redeploy the prior artifact by UID while ensuring dependencies remain intact.
22. Not by default; manage them separately via alerting provisioning/APIs.
23. Admins hold broader privileges than Viewers; actual viewer experience may differ.
24. Blind overwrites can clobber unreviewed edits from someone else.
25. Artifact/commit/tag, data source mapping, CI outputs, smoke tests, Viewer checks, and rollback references.

## 37. Official References

1. **Grafana — Export and import dashboards:** https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/export-dashboards/ — UI export/import workflows.
2. **Grafana — Dashboard JSON model:** https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/view-dashboard-json-model/ — dashboard model structure.
3. **Grafana — Provision dashboards:** https://grafana.com/docs/grafana/latest/administration/provisioning/ — managing dashboards and data sources via provisioning files.
4. **Grafana — Provisioning data sources:** https://grafana.com/docs/grafana/latest/administration/provisioning/#data-sources — declaring data sources and settings.
5. **Grafana — Dashboard HTTP API:** https://grafana.com/docs/grafana/latest/developers/http_api/dashboard/ — dashboard API operations.
6. **Grafana — Data source HTTP API:** https://grafana.com/docs/grafana/latest/developers/http_api/data_source/ — data source API management.
7. **Grafana — Folders and permissions:** https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/ — resource access controls.
8. **Grafana — Library panels:** https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-library-panels/ — managing reusable panels.
9. **Grafana — Alerting provisioning:** https://grafana.com/docs/grafana/latest/alerting/set-up/provision-alerting-resources/ — managing alerting resources separately.
10. **Grafana — Prometheus datasource:** https://grafana.com/docs/grafana/latest/datasources/prometheus/ — querying and configuring Prometheus.
11. **Grafana Loki — LogQL:** https://grafana.com/docs/loki/latest/query/ — querying logs.
12. **Grafana Tempo — TraceQL:** https://grafana.com/docs/tempo/latest/traceql/ — querying traces.

Menu names, API routes, dashboard models, and provisioning behavior vary by Grafana version/edition. Cross-check docs matching the actual running versions across DEV/STAGE/PROD before deploying.

## 38. Key Takeaways

**A dashboard artifact is only one piece of a deployable system.** JSON holds dashboard layout, panels, and data source references; data source endpoints/secrets, folders, permissions, plugins, Library panels, and alerting resources follow independent lifecycles. An artifact can parse cleanly as JSON and still break if dependencies are missing or UIDs fail to resolve.

**Keep identities stable and decouple environments from dashboard logic.** Preserve dashboard UIDs across promotions and standardize data source UIDs wherever possible. Varying endpoints and credentials belong in per-environment data source provisioning and secret stores. Where UIDs diverge, rely on reviewed build-time mappings. `__inputs` serve UI import wizards, while dashboard variables govern runtime query filtering.

**Promote the exact artifact you tested.** Export from DEV, review and commit to Git, run CI, provision dependencies, deploy to STAGE, smoke-test every signal and role, and promote that identical artifact to PROD. Record release tags, checksums, owners, and rollback plans. When UI hotfixes happen, reconcile them back into the source of truth to prevent drift. A well-packaged dashboard is **reproducible, dependency-explicit, secret-free, environment-accurate, and safely reversible**.
