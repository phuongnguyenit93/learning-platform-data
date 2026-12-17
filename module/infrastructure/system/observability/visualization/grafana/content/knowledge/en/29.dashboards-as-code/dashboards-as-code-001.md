# How Dashboard as Code Controls Changes and Deployments

## Lesson Objectives

An operations team has a Grafana dashboard tracking the request rate, error ratio, and p95 latency of `checkout-api`. One member edits a panel directly in the UI to change an alert threshold, another adds an `environment` variable, and another team copies the dashboard to staging and swaps the datasource UID. After a few weeks, nobody knows which version is official, why the threshold changed, or how to restore the previous dashboard. If the Grafana server is rebuilt, the dashboard may no longer match the production environment.

**Dashboard as code (DaC)** solves this class of problems by managing **dashboard definitions as files and controlled changes**: with a source of truth, version history, review, testing, repeatable deployments, and a rollback path. It does not automatically turn a dashboard with unclear semantics into a good one; it makes configuration and the change process **readable, comparable, and reproducible**.

This lesson belongs to the **Dashboards as Code** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module. The module scope is designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, cross-signal links, permissions, and provisioning to analyze system incidents.

After this lesson, you will be able to:

1. Explain how dashboard as code differs from manually editing panels in the UI.
2. Identify the parts of a dashboard described in JSON: UID, title, panels, targets, datasource, variables, time range, transformations, thresholds, and links.
3. Distinguish `uid`, `id`, `version`, and `schemaVersion`; understand why stable identifiers matter for URLs, alerts, and cross-signal links.
4. Distinguish management approaches: file provisioning, Dashboard HTTP API, Terraform/provider, and GitOps/controller.
5. Describe the pipeline: Git → review → static checks → staging → data/permission testing → production → monitoring/rollback.
6. Design workflows that prevent drift, avoid overwriting UI edits, and avoid out-of-band direct changes to production.
7. Separate dashboard configuration from datasource credentials, tenant authorization, and secrets.
8. Perform repeatable and rollback-capable deployments for application dashboards using Prometheus, Loki, and Tempo.
9. Assess the impact of changing queries, variables, panel IDs, datasource UIDs, or Grafana versions.
10. Write a verifiable dashboard test plan and change report.

> **Principle:** Git keeps history, review keeps quality, automation keeps repeatability, and testing against a real Grafana/datasource confirms the result. **Having a JSON file in a repository is not enough to call it well-governed dashboard as code.**

---

## 1. Why Must Dashboards Be Managed as Code?

### 1.1. Problems with UI-Only Configuration

Editing a dashboard directly in the UI is fast during exploration, but if changes do not enter a managed workflow, the following easily occur:

- **Unknown author and rationale:** a threshold is changed from 500 ms to 1000 ms with no linked ticket.
- **Not reproducible:** staging Grafana differs from production in panels, variables, or datasources.
- **Overlapping edits:** two engineers save different versions of the dashboard.
- **Hard to review:** PromQL/LogQL queries change without anyone checking semantics.
- **No reliable rollback:** UI version history does not guarantee the deployed version can be reconstructed during disaster recovery.
- **Inconsistency:** each team copies a template and alters panel titles, colors, units, and links differently.
- **Drift:** the repository describes one version, while production Grafana displays another.
- **Hard to audit:** it is unclear which change caused an on-call engineer to misread status or lose links to Tempo.

### 1.2. What Is Dashboard as Code?

It is the practice of storing **dashboard definitions** in a manageable form inside a version control system—typically Grafana dashboard JSON or output rendered from a template/tool—and applying them via provisioning/API/IaC with a defined workflow.

~~~mermaid
flowchart LR
    A[Change proposer] --> B[Dashboard definition in Git]
    B --> C[Review + static checks]
    C --> D[Deploy staging]
    D --> E[Verify queries, UI, permissions]
    E --> F[Approval]
    F --> G[Deploy production]
    G --> H[Monitor and reconcile state]
    H --> I[Rollback to approved version on error]
~~~

Using a programming language is not strictly required: a controlled JSON file and a valid provisioning YAML file already constitute DaC. Conversely, a script generating JSON without review, a source of truth, or lifecycle management can still be hard to govern.

### 1.3. How Does Dashboard as Code Differ from IaC?

| Concept | Primary Target | Example |
| --- | --- | --- |
| **Dashboard as code** | Definitions of panels, queries, variables, links, layout | `checkout-overview.json` |
| **Infrastructure as code** | Infrastructure/services/permissions and platform resources | Terraform managing Grafana folders, datasources |
| **Configuration as code** | Application/runtime configuration | Grafana provisioning files |
| **GitOps** | Process that reconciles declarative state in Git to the target system | Controller/CI reconciling dashboards |
| **Observability as code** | Broader scope covering telemetry, alerts, dashboards, SLOs | Dashboards, alert rules, datasource mapping, and runbooks |

These concepts can overlap. One repository can contain Grafana dashboards, folder definitions, and Terraform IaC, but one must not assume dashboard JSON automatically guarantees datasources/alerting/RBAC.

### 1.4. What Is Controlled?

DaC helps control at least four dimensions:

1. **Content:** queries, transformations, thresholds, names, links, units.
2. **Identity:** UID/folder, panel IDs, datasource references.
3. **Process:** who reviews, which checks ran, who is authorized to deploy.
4. **Lifecycle:** versions in staging/production, migrations, rollbacks, and resource deletion.

### 1.5. Not Everything Needs to Be Frozen

During exploration, engineers can create drafts in the UI to test PromQL or Logs panels. The key is defining when a draft becomes an operational dashboard:

- **Experimental:** UI/Explore, free to iterate quickly.
- **Candidate:** exported/imported into the repository and reviewed.
- **Official:** deployed using a single chosen mechanism.
- **Emergency:** if production must be edited directly, record an incident/ticket and resynchronize with the source of truth as soon as possible per process.

Do not turn every click into a pull request, but do not leave production dashboards without an owner and history either.

---

## 2. Source of Truth and Target State Model

### 2.1. Desired State and Actual State

- **Desired state:** the dashboard JSON along with folder/provisioning config stored at an approved commit.
- **Actual state:** the dashboard and configuration that Grafana is actually using.
- **Drift:** the difference between the two states.

Example:

~~~text
Git (desired):
  Dashboard UID: checkout-overview
  p95 threshold: 500 ms
  Datasource UID: prometheus-main

Grafana production (actual):
  Dashboard UID: checkout-overview
  p95 threshold: 900 ms
  Datasource UID: prometheus-main

Conclusion:
  Drift exists on the threshold; need to identify the cause and authoritative source to fix.
~~~

### 2.2. Ownership Model

A dashboard should have:
- A service/team owner.
- A folder or dashboard group.
- A repository path.
- A stable dashboard UID.
- Per-environment datasource references.
- Reviewers for PromQL/LogQL/TraceQL changes.
- A deployment and rollback procedure.
- An operational criticality level.

Do not operate by "whoever can edit it owns it." The owner must be accountable for dashboard semantics, not merely Edit permissions.

### 2.3. Choose One Primary Write Mechanism

If the same dashboard UID is managed simultaneously by file provisioning, Terraform, and an API-calling script, contention easily arises:
- Terraform applies JSON that differs from the provisioning file.
- Grafana updates and is then overwritten by the provisioner.
- A UI save reports success but reverts on the next sync cycle.

**Engineering recommendation:** Each dashboard should have **one primary managing authority**; other systems should only read, create drafts, or trigger deployments through that pipeline.

### 2.4. Version Control Does Not Replace Testing

Git answers "who changed which line, and since when"; it does not know:
- Whether a metric exists in Prometheus.
- Whether a LogQL query has the wrong selector in Loki.
- Whether the Tempo datasource UID is valid in production.
- Whether text/threshold colors are readable in light/dark themes.
- Whether a Viewer is permitted to follow data links.

These checks must be added in the pipeline and actual acceptance steps.

---

## 3. Dashboard Definition in Grafana JSON

### 3.1. Common Components

A dashboard stored as JSON includes fields in these groups:

| Group | Role | Example |
| --- | --- | --- |
| `uid` | Stable identifier used in URLs and references | `checkout-overview` |
| `title` | Display name | `Checkout — Overview` |
| `tags` | Categorization/search | `observability`, `checkout` |
| `panels` | Panels, layout, and queries | Time series, Stat, Logs |
| `targets` | PromQL/LogQL and ref IDs | Query A/B |
| `datasource` | Datasource reference | `prometheus-main` |
| `templating` | Dashboard variables | `service`, `environment` |
| `time` / `refresh` | Default time range/auto-refresh | `now-1h`, `30s` |
| `links` | Dashboard/external/data links | Runbook, detail dashboard |
| `annotations` | Event markers/sources | Deployment timeline |
| `schemaVersion` | Schema version of the dashboard model | Depends on Grafana version |
| `version` | Revision of the dashboard inside Grafana | Integer |

Specific attributes vary by Grafana release, visualization plugins, and export format. Therefore, prefer **exporting the dashboard from the exact Grafana version being deployed**, then cleaning up unnecessary environment/local fields rather than guessing the entire schema.

### 3.2. Illustrative JSON File

~~~json
{
  "uid": "checkout-overview",
  "title": "Checkout | Service overview",
  "tags": ["observability", "checkout"],
  "timezone": "browser",
  "schemaVersion": 41,
  "version": 1,
  "refresh": "30s",
  "time": {
    "from": "now-1h",
    "to": "now"
  },
  "panels": [
    {
      "id": 1,
      "type": "timeseries",
      "title": "HTTP request rate",
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus-main"
      },
      "targets": [
        {
          "refId": "A",
          "expr": "sum(rate(http_requests_total{service_name=\"checkout-api\"}[5m]))"
        }
      ],
      "gridPos": {
        "h": 8,
        "w": 12,
        "x": 0,
        "y": 0
      }
    }
  ]
}
~~~

**Important:** This is a **structural illustrative JSON snippet**, not a guarantee of a complete dashboard compatible with every Grafana version. `schemaVersion`, panel field options, plugin options, datasource, and query model must come from an appropriate export/schema. The `http_requests_total` metric and `service_name` label assume prior instrumentation/export; adjust to actual data.

### 3.3. Distinguishing id, uid, version, and schemaVersion

- **`uid`:** stable identifier of the dashboard; used in URLs and links, and must be preserved when moving across environments to keep identity.
- **`id`:** internal numeric ID assigned by the Grafana DB; should not be treated as a portable identifier from staging to production.
- **`version`:** revision number of the dashboard in Grafana; meaningful for update/conflict control in certain API flows, not a Git commit ID.
- **`schemaVersion`:** version of the dashboard model structure, not the service version or CI pipeline version.

A Git commit can serve as the release identifier for a dashboard definition; do not confuse the commit hash with `version` or `schemaVersion` in JSON.

### 3.4. Why Does a Stable UID Matter?

If the UID changes arbitrarily:
- Bookmarks and dashboard links can break.
- Links from runbooks, alert notifications, or incident tickets must be updated.
- The dashboard may be created as a new copy instead of updating the existing one.
- Viewers may confuse two dashboards with the same title.
- Folder/provisioning state may need to be re-examined.

UIDs require naming conventions and ownership; do not generate a random UID on every CI run. Examples: `checkout-overview` or `commerce-checkout-sli`.

### 3.5. Panel IDs and Links

In dashboard JSON, panel `id` is typically used to identify a panel within the dashboard scope. If panel IDs change when regenerating JSON, direct links, bookmarks, or panel references may no longer open the intended panel.

Avoid renumbering panels without reason. When refactoring layout, check previously shared panel links and any related data links.

### 3.6. Datasource UID Is a Dependency, Not a Secret

In a panel target, `datasource.uid` can reference a Grafana datasource. UIDs should be managed by convention or controlled mapping between staging and production.

A UID is **not a password**, though it may reveal internal naming/structure. Credentials and tenant secrets must be managed separately via a secret manager/environment provisioning, never embedded in dashboard JSON.

### 3.7. A Complete Dashboard Model Goes Beyond the Sample JSON

Real operational dashboards also typically include:
- Standard options: Unit, decimals, display name.
- Field overrides, color/threshold/value mappings.
- Variables/templating queries.
- Transformations combining multiple frames.
- Annotations marking deployments/incidents.
- Dashboard/panel links to Explore, Loki, and Tempo.
- Plugin-specific options.
- Folders and permissions managed at another layer.
- No data / Query error states and rendering behavior.

After exporting, reviews must examine the **semantics** of changes, not just compare thousands of lines of JSON.

---

## 4. Ways to Implement Dashboard as Code

### 4.1. Grafana File Provisioning

Grafana has a mechanism to read provisioning configs from the filesystem, where a dashboard provider references a directory containing JSON files. This is simple and usually fits deployments with centrally managed server/container configs.

**Meaning:** JSON files are the desired state; Grafana loads/updates dashboards when provisioning runs according to the mechanism and interval of the version in use.

**What to verify:** mount paths, file read permissions, provider config, folder mapping, update interval, file deletion behavior, and UI editability.

### 4.2. Grafana HTTP API

CI or other systems can use supported APIs to create/update dashboards. This fits when:
- There is no write access to Grafana's filesystem.
- Remote deployment over the network with a managed service account/token is needed.
- Multiple organizations/environments exist.
- Deployment needs to be integrated into a centralized workflow.

API endpoints and payloads can change between Grafana versions and newer resource APIs. Do not hard-pin a legacy endpoint without verifying it against the target version. Handle authorization, optimistic locking/overwrite semantics, retries, errors, and auditing.

### 4.3. Terraform/Provider

Terraform can manage dashboards, folders, datasources, and certain permissions as declarative resources, depending on the capabilities of the Grafana provider and edition.

Advantages:
- Provides plan/review for changes.
- Can manage related dependencies.
- Integrates into the organization's IaC workflow.

Trade-offs:
- State must be protected.
- Must not simultaneously manage the exact same dashboard with a file provisioner.
- Provider version/schema may change.
- Credentials used to run Terraform must have appropriate scoped permissions.

### 4.4. GitOps and Operator/Controller

In Kubernetes, teams can use an appropriate controller/operator to read dashboard definitions from declarative resources or repositories. The controller reconciles desired state with Grafana.

Advantages:
- Fits Kubernetes/GitOps workflows.
- Enables namespace/resource-scoped permissions.
- Supports managing multiple Grafana instances depending on the controller.

However:
- Controller CRDs/schemas are a separate dependency.
- Versions and selector scopes must be managed.
- GitOps does not mean automatic query/UX testing.
- Ownership collisions with API/Terraform/file provisioning must be prevented.

### 4.5. Comparison Table

| Mechanism | Strengths | Risks / Checkpoints | Best Fit When |
| --- | --- | --- | --- |
| File provisioning | Simple, declarative, fits server/container-managed config | Mount/path, reload, UI drift, deletion | Grafana deployment manages filesystem |
| HTTP API | Flexible, called directly by CI, remote management | Token, API version, race/conflict, retry | Multiple environments or centralized pipelines |
| Terraform | IaC plan/state, dependencies with folders/datasources | State/permissions/provider drift | Terraform infrastructure already exists |
| Operator/GitOps | Automatic reconciliation, Kubernetes-native | CRD/controller/ownership conflicts | Kubernetes and GitOps platform already operating |
| Manual UI | Fast for experimentation | Hard to review, drift, and rollback | Prototypes, Explore, draft dashboards |

**No single mechanism is best for every team.** Choose based on operational permissions, infrastructure, automation level, auditability, and rollback capability. Every official dashboard should have one clear deployment ownership source.

---

## 5. File Provisioning: Turning JSON into Managed Dashboards

### 5.1. Two File Types Not to Confuse

File provisioning uses a **provider YAML file** to point to a directory containing **dashboard JSON files**:

~~~text
/etc/grafana/
├── provisioning/
│   ├── dashboards/
│   │   └── applications.yaml     # Provider: where to read JSON from?
│   └── datasources/
│       └── datasources.yaml      # Datasource config, managed separately
└── dashboards/
    └── applications/
        ├── checkout-overview.json
        └── payments-overview.json
~~~

This is an illustrative layout. Actual paths depend on the container image, package, and deployment method.

### 5.2. Dashboard Provider Example

~~~yaml
apiVersion: 1

providers:
  - name: applications
    orgId: 1
    folder: "Service dashboards"
    type: file
    disableDeletion: false
    allowUiUpdates: false
    updateIntervalSeconds: 30
    options:
      path: /etc/grafana/dashboards/applications
      foldersFromFilesStructure: false
~~~

Meaning of the options:

| Property | Operational Meaning |
| --- | --- |
| `apiVersion` | Provisioning config format version |
| `providers[].name` | Provider name |
| `orgId` | Organization to which the provider applies |
| `folder` | Folder used to store dashboards from this provider |
| `type: file` | Source is files on the filesystem |
| `disableDeletion` | Controls deletion behavior of provisioned dashboards when files disappear per provider mechanism |
| `allowUiUpdates` | Allows or blocks updating provisioned dashboards from the UI |
| `updateIntervalSeconds` | Frequency of checking file updates, subject to implementation/version behavior |
| `options.path` | Directory containing dashboard JSON files |
| `foldersFromFilesStructure` | Controls mapping folders from directory structure when enabled and properly configured |

In many configurations, `folderUid` can be used to keep folder identity stable. Check constraints when combining `folder`, `folderUid`, and `foldersFromFilesStructure` on the target Grafana version; do not set conflicting options.

### 5.3. Distinguishing UI Updates from File Source

When `allowUiUpdates: false`, the intent is to prevent users from saving changes to provisioned dashboards via the UI; to make changes, edit the source file and deploy.

If `allowUiUpdates: true` on a supporting version:
- Users can save changes in the Grafana DB.
- Those changes **are not automatically written back to JSON on the filesystem**.
- A subsequent provisioning/source update can overwrite the UI changes.
- Git and Grafana risk drifting apart.

That is why DaC should enforce a unified ownership policy rather than enabling UI edits without a synchronization workflow.

### 5.4. When a JSON File Is Deleted

With a provider that allows deletion, removing a dashboard JSON from the source can cause Grafana to delete the corresponding managed dashboard on the next sync. If `disableDeletion` is enabled, the dashboard may remain even when the source file is gone.

**Risk:** A renamed directory, broken volume mount, or incomplete pipeline copy can act like a mass deletion or create orphaned dashboards. The release process must:
- Explicitly inspect added/modified/deleted files.
- Include a deletion review step.
- Verify volume mounts and provider directories.
- Maintain Git source backups and a rollback plan.
- Set `disableDeletion` intentionally, not arbitrarily.

### 5.5. Checking Paths and File Watching

In containers:
- Provider YAML and JSON files must appear at the exact paths **inside the container**.
- The Grafana process needs read permissions.
- Filenames and JSON/YAML formats must be valid.
- When using Kubernetes ConfigMaps or bind mounts, filesystem change notifications may behave differently than expected; an appropriate polling interval reduces reliance on file-watch events.
- Check Grafana logs to confirm providers loaded and see any errors.

A file merged into the repository is **not yet deployed** if the Grafana volume, ConfigMap, or image has not received the new version.

### 5.6. Do Not Misunderstand `version` in JSON

For file provisioning, Grafana's update behavior differs from API calls using optimistic locking; in documented versions, the provider can overwrite the dashboard from the file even if `version` in JSON is lower than the DB version. Do not use dashboard `version` as an overwrite guard for file provisioning.

The source of truth must be the approved commit/config; manage conflicts through Git review and deployment ownership.

### 5.7. Verifying Provisioning After Restart

A reproducibility test:
1. Spin up staging Grafana with the same version.
2. Mount provider YAML and dashboard JSON.
3. Start Grafana.
4. Verify the folder, dashboard UID, and panels are present.
5. Verify datasource references point correctly.
6. Restart or deploy a fresh instance.
7. Ensure no duplicate UIDs are created and no dashboards are lost.
8. Check links and permissions.

The expected outcome is **same declaration + same version → equivalent dashboard**, independent of manual edits in an old DB.

---

## 6. API and Terraform: Automating Without Direct Filesystem Management

### 6.1. API Deployment Must Account for Lifecycle

A pipeline using the Grafana HTTP API must handle:
- Authentication via an appropriate service account/token.
- Permissions to create/update dashboards/folders.
- API version and request schema.
- Folder UID/ownership.
- Stable dashboard UID.
- Case where the dashboard does not exist yet.
- Case where it already exists with edits from someone else.
- Errors/timeouts/rate limits and retries.
- Post-deploy verification via API readback or UI.
- Controlled resource deletion, never deleting merely because a pipeline lookup missed it.

Example payload structure for the legacy Dashboard HTTP API, **solely to understand the model**, not a recommendation to use that endpoint regardless of version:

~~~json
{
  "dashboard": {
    "uid": "checkout-overview",
    "title": "Checkout | Service overview",
    "panels": []
  },
  "folderUid": "service-dashboards",
  "overwrite": false,
  "message": "Review checkout dashboard query and thresholds"
}
~~~

Endpoints, payload fields, and version handling must be checked against the target Grafana version. Newer API generations and resource API mechanisms may differ. Using `overwrite: false` in the illustration highlights the difference between controlled updates and forced overwrites; do not treat it as a complete solution for all conflicts. A real deploy requires a valid dashboard payload.

### 6.2. Why User Tokens Should Not Be Used in CI

If personal tokens are used:
- The pipeline depends on one person's account lifecycle.
- Tokens can expire, be revoked, or carry overly broad permissions.
- It is hard to distinguish automated deploys from user actions.
- Sharing/rotating tokens is hard to manage.

Prefer a service account or supported automation identity with least-privilege permissions, fetched from a secret manager. Never put tokens in Git, dashboard JSON, output logs, or URLs.

### 6.3. Terraform: Conceptual Example

A Terraform configuration can declare a folder and dashboard:

~~~hcl
resource "grafana_folder" "services" {
  title = "Service dashboards"
  uid   = "service-dashboards"
}

resource "grafana_dashboard" "checkout" {
  folder      = grafana_folder.services.id
  config_json = file("dashboards/checkout-overview.json")
}
~~~

This is a **conceptual** example. Path resolution, resource attributes, provider version, importing existing resources, and permission scopes must be verified before running; in real code, relative paths anchored to the Terraform module can avoid working-directory dependency.

### 6.4. Terraform Plan Does Not Replace Grafana Testing

`terraform plan` shows resource/config JSON changes, but it does not automatically know whether PromQL queries work or whether the error ratio has the right denominator. The pipeline still needs to:
- Validate JSON.
- Review query/threshold diffs.
- Deploy to staging.
- Check panels/links/variables.
- Verify permissions and datasource UIDs.
- Verify production after apply.

### 6.5. Terraform State Must Be Protected

State can contain infrastructure details, configuration parameters, and sensitive data depending on resources/providers. Store state in a backend with proper access control, encryption, and locking per policy; do not commit state files into the dashboard repository.

### 6.6. Do Not Switch Management Mechanisms Without a Migration

For example, when moving from file provisioning to Terraform:
1. Identify dashboard UIDs, folders, and current state.
2. Prepare a plan to import/adopt resources per the provider.
3. Decide when the file provider stops owning the dashboard.
4. Ensure no duplicate UIDs or accidental deletions occur.
5. Verify links, folders, and permissions.
6. Test the migration in staging.
7. Keep a rollback plan if ownership transfer fails.

---

## 7. Organizing a Dashboard-as-Code Repository

### 7.1. Reference Structure

~~~text
observability-config/
├── README.md
├── dashboards/
│   ├── applications/
│   │   ├── checkout-overview.json
│   │   ├── payment-overview.json
│   │   └── inventory-overview.json
│   └── platform/
│       ├── collector-health.json
│       └── ingestion-overview.json
├── provisioning/
│   ├── dashboards/
│   │   └── applications.yaml
│   └── datasources/
│       └── datasources.yaml
├── ci/
│   └── dashboard-checks.yaml
└── docs/
    ├── dashboard-ownership.md
    └── release-runbook.md
~~~

This is an **example of an intended deployment repository structure**, not paths of the current lesson. Learners only create or modify files when authorized in a real project.

### 7.2. Naming Files and UIDs

A useful convention:
- File: `checkout-overview.json`.
- UID: `checkout-overview`.
- Title: `Checkout | Service overview`.
- Folder: `Service dashboards`.
- Owner: `commerce-observability`.
- Tags: `checkout`, `sli`, `production` where appropriate.

Use title for display only, never as a unique key; titles can change for presentation. Keep UID stable even if the title changes.

### 7.3. Separating Definitions and Deployment Config

In Git:
- `dashboards/*.json` contains panels/queries/variables/layout.
- `provisioning/*.yaml` tells Grafana where to load and how to organize them.
- Terraform/GitOps manifests manage deployment/permissions if used.
- CI files only describe validation/deploy workflows.
- Secrets live outside the repository or are referenced via a secret mechanism.

Do not embed datasource passwords or organization admin tokens in dashboard JSON for convenience.

### 7.4. Do Not Create a Separate Dashboard for Every Environment Unnecessarily

If the same logic applies to production and staging:
- Use `environment` and `service` variables.
- Configure per-environment datasources clearly.
- Test across environments to catch metric/label mismatches.
- Only split JSON files when genuine business or infrastructure differences exist.
- Avoid hardcoding `production` inside queries of a supposedly shared dashboard.

However, using a variable to switch tenants does not replace backend isolation; sensitive environments or tenants require real authorization at the datasource/backend.

### 7.5. Versioning Dashboard Templates

If using a template or code generator:
- Pin the version of the generator and dependencies.
- Keep generated output reproducible.
- Review the resulting JSON or semantic diff.
- Do not manually edit generated JSON if the next render will overwrite your changes.
- Add tests for generated UIDs, IDs, and datasource references.
- Assign an owner for both templates and generated artifacts.

### 7.6. Minimal Metadata and Documentation

An important dashboard should document:
- Purpose and primary audience.
- Metric/log/trace sources and owners.
- SLI/SLO definitions and thresholds.
- Variables and expected label names.
- Datasource UID mapping.
- Link to runbooks/incident response.
- Deploy/rollback procedure.
- Limitations: sampling, retention, No data, eventual consistency.

Metadata can reside in a README, review template, or appropriate dashboard fields; do not add custom fields unsupported by the Grafana schema.

---

## 8. Git Review Workflow: Controlling Meaningful Changes

### 8.1. A Pull Request Is Not Just a JSON Diff

A good PR should answer:

1. Why does the dashboard need to change?
2. Which panels/queries/thresholds changed?
3. What is the operational/business difference?
4. Which datasources/labels are affected?
5. Did any UID, panel ID, or folder change?
6. Was it tested in staging and light/dark themes?
7. Are alerts/links/permissions impacted?
8. What is the rollback plan and who is the owner?

### 8.2. Categorizing Changes

| Change Type | Risk | Recommended Mandatory Checks |
| --- | --- | --- |
| Title/description | Low to medium | Readability, UID unchanged |
| Layout/gridPos | Medium | No overlapping panels, zoom/viewport |
| Unit/decimals/threshold colors | Medium | Does not mislead viewers |
| PromQL/LogQL/TraceQL | High | Semantics review and query test |
| Variable/label mapping | High | Test multi-value/All, datasource context |
| UID/panel ID/folder | High | Check URLs, bookmarks, permissions |
| Datasource UID/tenant | Very high | Scope, permissions, cross-environment data |
| Dashboard deletion/owner change | Very high | Approval, deletion/rollback plan |

Risk levels are **process design suggestions**, not mandatory Grafana standards.

### 8.3. Reviewing Queries by Meaning, Not Just Syntax

Example:

~~~promql
sum(rate(http_requests_total{service_name="checkout-api",status=~"5.."}[5m]))
~~~

If a reviewer only verifies that the query "parses," they can still miss:
- Does the metric name match instrumentation schema?
- Is `status` the HTTP status code label?
- Are service and environment filtered properly?
- What is the error ratio denominator?
- Does the rate window cover enough samples?
- Are instances dropped due to a label rename?
- Does the panel map No data to zero?

A query change can make a dashboard look nicer while misreporting service health; reviews must understand metric semantics.

### 8.4. Reviewing Thresholds and Colors

A PR changing `p95 threshold` from 500 ms to 1000 ms must document the SLO or operational policy rationale. You cannot "just change the color" if value mappings/thresholds turn an ERROR state into HEALTHY.

Test in both light and dark themes and with values below, equal to, and above the threshold.

### 8.5. Reviewing Permissions and Paths

When a PR changes folders, UIDs, data links, or datasources:
- Check who has access after deployment.
- Test with a viewer identity.
- Check that links to Explore/Loki/Tempo preserve time/service/tenant.
- Check static snapshots/reports if used.
- Update related runbooks/bookmarks when identity changes intentionally.

### 8.6. Reducing JSON Diff Noise

Grafana exports can include many UI-generated fields. To make reviews easier:
- Use consistent JSON formatting.
- Avoid gratuitous key reordering if tooling can preserve order.
- Minimize unrelated default changes.
- Use semantic diffs or summarize panels/queries/thresholds in the PR.
- Pin generator/plugin versions if JSON is generated.
- Split large changes into focused PRs.

Do not delete unfamiliar fields arbitrarily without knowing the schema of the active Grafana version.

---

## 9. CI: Checking Definitions Before Deployment

### 9.1. Validation Layers

A DaC pipeline should have multiple layers, from cheap to resource-intensive:

| Layer | Check Examples | Catches | Does Not Prove |
| --- | --- | --- | --- |
| Syntax | JSON parse, YAML parse | Malformed files | Whether queries return data |
| Structure | Basic UID/title/panels/targets/schema | Missing fields, duplicate UIDs/IDs | Whether SLO meaning is right |
| Convention | Filenames, tags, owners, datasource UIDs | Team standard violations | Whether backends are running |
| Semantic review | PromQL/LogQL, thresholds, units | Common logic mistakes | Whether all runtime data is valid |
| Integration | Provision/API into staging | Whether Grafana accepts the JSON | Whether prod RBAC matches staging |
| UI/render | Panels, variables, tooltips, links | Layout and display states | That the system will never fail later |
| Access | Viewer/Editor and datasource tenant | Wrong permissions, data exposure | That all audit/lifecycle rules hold automatically |

### 9.2. JSON Syntax Checks

Example commands illustrating a CI job with corresponding tools installed:

~~~sh
# Validate syntactic correctness of a dashboard JSON
jq empty dashboards/applications/checkout-overview.json

# Check diff for common whitespace issues
git diff --check
~~~

These commands only check specific aspects. `jq empty` **does not** confirm Grafana accepts every field or that queries return results.

### 9.3. Checking Unique UIDs and Panel IDs

An internal linter can:
1. Read the list of dashboard JSON files in the repository.
2. Verify `uid` is non-empty and unique within the managed scope.
3. Verify title/owner/tags follow conventions.
4. Check panel IDs are valid and non-duplicate within the same dashboard.
5. Check targets have `refId` and datasource mappings compliant with policy.
6. Verify dashboards removed from the repository have a review ticket.
7. Warn if a dashboard source is managed by multiple deployment mechanisms.

If a dashboard generator assigns IDs positionally, prepending a panel can shift IDs of all subsequent panels. The linter should catch unintended identity changes.

### 9.4. Checking Parameterized Queries

A dashboard using variables:

~~~promql
sum by (service_name) (
  rate(http_requests_total{
    service_name=~"$service",
    environment=~"$environment"
  }[$__rate_interval])
)
~~~

Must check:
- Do the variables exist in `templating`?
- Does each variable have a valid value source on the target datasource?
- Are Multi-value / All selections safely interpolated?
- Do label names match the exporter schema?
- Are time range and `$__rate_interval` appropriate for the panel?
- Could the query cause excessive cardinality or miscount traffic?

Metrics and labels above are illustrative; a real stack may use different metric/label conventions.

### 9.5. Do Not Use Real Secrets for Untrusted CI Tests

If pipelines run on pull requests from less-trusted sources:
- Do not expose production Grafana tokens to those jobs.
- Separate static validation from deployment jobs requiring secrets.
- Restrict who can approve deployments.
- Never print tokens, datasource secure fields, or credentials to CI logs.
- Use staging/sandbox with test data for integration tests.

A dashboard JSON is normally configuration, yet query/link changes in a PR can still require security and data-access review.

### 9.6. Rendering and Image Comparison

Screenshots in staging can be used to compare layouts after changes, provided:
- Time range and variables are fixed.
- Test data is stable.
- Browser zoom, viewport, and theme are consistent.
- Anti-aliasing differences are accounted for as potential noise.
- Pretty images do not replace query semantics checks.
- Screenshots containing sensitive data are not stored in public artifacts.

### 9.7. Minimum Checks for a Pull Request

A useful baseline check set:
- JSON parse PASS.
- Valid UID with no unintended changes.
- Query/threshold diffs understood by reviewers.
- No secrets present.
- Datasource UIDs on the approved allowlist.
- Staging smoke test executed or documented exemption reason.
- Rollback commit/tag identified.

---

## 10. CD: Deploying to Staging Then Production

### 10.1. Recommended Deployment Flow

~~~mermaid
flowchart TD
    A[Merge reviewed changes] --> B[Build artifact from commit]
    B --> C[Check JSON and policies]
    C --> D[Deploy Grafana staging]
    D --> E{Query/panel/permissions tests pass?}
    E -- No --> F[Block release and fix]
    E -- Yes --> G[Production approval]
    G --> H[Deploy the same artifact]
    H --> I[Readback UID, panels, and state]
    I --> J{Any errors?}
    J -- Yes --> K[Rollback artifact/commit per runbook]
    J -- No --> L[Record release and monitor drift]
~~~

### 10.2. Use the Same Artifact Across Environments

If staging deploys JSON A while production deploys JSON B regenerated differently, staging tests lose comparative validity. Prefer:
- Building one artifact from the approved commit.
- Substituting only clearly defined environment values.
- Attaching a checksum/commit ID to the artifact.
- Logging deployment versions.
- Rolling back to a known-good artifact when reverting.

### 10.3. Staging Must Resemble Production Where It Matters

Differences to identify upfront:
- Grafana version and panel plugin versions.
- Datasource types/UIDs.
- Metric/label schemas.
- SSO/roles/folder permissions.
- Availability of real logs/traces or test fixtures.
- Retention, sampling, and timezone.
- Renderer availability and feature flags if used by the dashboard.

Copying production data to staging is not strictly necessary. Use representative sanitized test data; supplement with properly authorized read-only verification in production.

### 10.4. Post-Deploy Smoke Tests

Minimum checks:
1. Dashboard UID appears in the right folder.
2. No duplicate created.
3. Panel titles and IDs are correct.
4. Datasource UID references exist.
5. PromQL panels show data, or No data has a valid explanation.
6. Loki/Tempo links open the right datasource/tenant when authorized as viewer.
7. Variables filter `service`/`environment` properly.
8. Thresholds/units/value mappings did not change erroneously.
9. No unexpected query errors.
10. Viewers have appropriate permissions; Editors are not over-privileged.
11. Both light and dark themes are readable for shared dashboards.
12. Release commit and rollback path are recorded.

### 10.5. Canaries for Critical Dashboards

For dashboards used in incident response:
- Deploy first to staging or a test org instance.
- Optionally use a different folder/test UID in a canary environment to avoid colliding with production dashboards.
- Have on-call engineers inspect and test real workflows.
- Record discrepancies and fix them before replacing the canonical dashboard.
- Do not migrate all dashboards to a new mechanism at once without prior testing.

### 10.6. Automation Level Should Match Risk

Manual approval is not mandatory for every single-line description fix. However, changing UIDs, datasource tenancy, SLI queries, or provisioning deletions usually carries much higher impact than renaming a title. Workflows should attach risk-based controls while preserving rollback and review capabilities.

---

## 11. Idempotency and Avoiding Unintended Duplicates

### 11.1. What Is Idempotency?

In declarative deployments: applying the same desired state multiple times should not create a new dashboard each time or needlessly mutate configurations.

Desired behavior:

~~~text
Deploy #1:
  Checkout dashboard UID "checkout-overview" is created.

Deploy #2 with same artifact:
  Dashboard with same UID is preserved; no duplicate generated.

Deploy #3 with approved query change:
  Dashboard with same UID is updated in the right folder.
~~~

### 11.2. Causes of Duplicates

- Generating a random UID on every build.
- Looking up dashboards by title instead of UID.
- Copying JSON containing an environment's internal `id` and deploying it elsewhere without understanding semantics.
- Two provisioning providers or API pipelines owning the same dashboard.
- Making a UI copy with a nearly identical name to the official dashboard.
- Changing folders or orgs without a migration plan.

### 11.3. Idempotency Does Not Mean Static Data

The dashboard definition may remain identical while:
- Prometheus receives new metrics.
- Loki retention expires old logs.
- Tempo sampling changes trace sets.
- Datasource configs or permissions are modified.
- Grafana upgrades alter visualization rendering.

Idempotency checks focus on **dashboard configuration and ownership**, not immutable backend data.

### 11.4. Be Careful with Deletions

In declarative systems, removing a resource from desired state can delete the actual resource. Therefore:
- Deletions must be reviewed.
- Report UIDs scheduled for deletion.
- Keep backups/source artifacts.
- Understand `disableDeletion` or Terraform destroy plan semantics.
- Check dependency links in runbooks and alerts.
- Consider a deprecation period before deleting critical dashboards.

---

## 12. Drift and Controlling Out-of-Band Changes

### 12.1. How Does Drift Happen?

Examples:
- On-call edits a threshold directly in production.
- An admin changes a datasource UID.
- An old CI job deploys JSON that is no longer the source of truth.
- Terraform applies over a recently provisioned change.
- Grafana is restored from an old DB backup.
- A plugin upgrade changes panel options.
- Someone makes a copy and shares an unofficial URL.

### 12.2. Byte-for-Byte Comparison Is Never Perfect

Actual JSON from the API can differ from source JSON because:
- `id` or `version` fields are assigned by the DB/runtime.
- Grafana automatically populates defaults.
- Key ordering and formatting differ.
- Schema/plugin migrations run after upgrades.
- Folder/context is returned separately by the API.
- Runtime-specific metadata is attached.

Therefore, drift detection should **normalize meaningless runtime metadata** before comparing while still checking meaningful fields like queries, thresholds, datasource UIDs, variables, panel IDs, and links.

### 12.3. Drift Handling Process

1. Detect actual differs from desired.
2. Determine whether the difference is runtime metadata or a meaningful change.
3. Identify the author and timestamp.
4. If it is a valid hotfix: open a PR to bring the change into Git.
5. If out-of-band/invalid: restore using the approved artifact.
6. Deploy to staging or assess risk level.
7. Sync production through the single owner.
8. Record an incident/change ticket if operations were affected.

### 12.4. Notes When Enabling UI Edits

UI edits may be allowed during experimentation, but rules are required:
- When are users allowed to edit?
- Must JSON be exported back into Git?
- Who reviews?
- When does file provisioning reload?
- If changes are overwritten, where can they be recovered from?

Without rules, `allowUiUpdates: true` becomes a source of unexplained drift.

### 12.5. Post-Deploy Readback

A pipeline should verify at minimum:
- Correct UID.
- Correct folder.
- Expected panel count and identities.
- Critical queries/thresholds intact.
- No provisioning errors.
- Valid datasource UIDs.
- Dashboard opens under an appropriate viewer identity.

Checking only the exit code of a file-copy job does not prove Grafana loaded the new configuration.

---

## 13. Rollback: Returning to a Verifiable State

### 13.1. Rolling Back a Dashboard Is Not Rolling Back Metrics

When a dashboard breaks due to bad new JSON, rollback usually restores the dashboard definition to a known-good version. It **does not** restore time series, log entries, or traces lost in the backend.

If the dashboard broke because a metric schema changed or a datasource disappeared, reverting JSON alone may not suffice. Investigate both the dashboard and telemetry pipeline.

### 13.2. Rollback by Mechanism

| Mechanism | Typical Rollback Method | Must Verify |
| --- | --- | --- |
| File provisioning | Restore old JSON/provider config and deploy | File path/UID, deletion, reload, readback |
| API | Resubmit approved dashboard JSON via appropriate API | Conflict/version, folder, token, readback |
| Terraform | Revert config, review plan, apply per workflow | State, destroy/recreate, permissions |
| GitOps/operator | Revert desired state, let controller reconcile | Ownership, CRDs, controller errors, and UID |

### 13.3. Illustrative Rollback Procedure

~~~text
Incident: Dashboard checkout-overview after release R2 shows p95 with wrong unit.

1. Verify datasource still has metrics and original query works.
2. Confirm diff between R1 and R2 in Standard options/Unit.
3. Assess impact: dashboard could cause wrong operational conclusions.
4. Approve rollback per runbook.
5. Redeploy R1 artifact via the mechanism owning the dashboard.
6. Check Grafana actual UID, panels, query, Unit, threshold.
7. Test as viewer in production, light/dark themes.
8. Record rollback timestamp, reason, and owner.
9. Create PR with proper fix for the next release.
~~~

### 13.4. Git Revert Does Not Automatically Deploy

A revert commit in Git only updates source. For actual state to change:
- The pipeline/CD must run and succeed.
- Containers/volumes/ConfigMaps must receive the new file if using provisioning.
- API/Terraform/controller must apply to the target.
- Grafana must reload the definition.
- Smoke tests must confirm the dashboard returned to the desired state.

### 13.5. Rollbacks Are Harder Across Schema/Plugin Upgrades

If Grafana upgraded and auto-migrated the JSON schema, an overly old file might not work cleanly on the new version. Test rollback artifacts on the current Grafana version, or perform planned migrations.

### 13.6. Rollback Must Account for Links and Permissions

If a release changed dashboard UID, folder, or datasource:
- Check bookmarks/data links.
- Check viewer/folder permissions.
- Check Tempo/Loki deep links.
- Check alert notification/runbook URLs.
- Check dashboard references in reports/postmortems.

A rollback that makes panels look right again while leaving critical links broken is not yet successful.

---

## 14. Multiple Environments: Staging and Production Must Never Be Confused

### 14.1. One Dashboard Definition, Multiple Environments

An application dashboard may share the same structure:
- Request rate.
- 5xx error ratio.
- p95/p99 latency.
- JVM/runtime health or queue lag.
- Logs panel.
- Trace links.

Yet backends may differ:
- Staging uses `prometheus-staging`, `loki-staging`, `tempo-staging`.
- Production uses `prometheus-prod`, `loki-prod`, `tempo-prod`.
- Or each Grafana instance uses identical datasource UIDs with different URLs/credentials per environment.

Choose **one stable referencing strategy** and document it clearly. Never blindly copy a staging datasource UID to production without verifying what that UID resolves to at the target.

### 14.2. Two Reference Strategies

**Strategy A — Same role-based datasource UIDs per Grafana instance:**

~~~text
Grafana staging:
  datasource UID prometheus-main -> Prometheus staging
  datasource UID loki-main       -> Loki staging
  datasource UID tempo-main      -> Tempo staging

Grafana production:
  datasource UID prometheus-main -> Prometheus production
  datasource UID loki-main       -> Loki production
  datasource UID tempo-main      -> Tempo production
~~~

Dashboard JSON keeps the same UIDs, while **each instance maintains its own datasource provisioning**. This fits well when Grafana deployments are separate and scopes/permissions are properly managed.

**Strategy B — Different UIDs, rendered/mapped per environment:**

~~~text
Dashboard template:
  datasources.prometheus = environment mapping
  datasources.loki       = environment mapping
  datasources.tempo      = environment mapping

Output staging:
  checkout-overview.json references *_staging

Output production:
  checkout-overview.json references *_prod
~~~

When generating outputs, record hashes/commits and test each result. Do not modify JSON with arbitrary string replacement without checking fields that might share substrings.

### 14.3. Variables Are Not a Guardrail Against Querying Production

A dashboard with an `$environment` variable is convenient for switching between `staging` and `production`. However, users with broad datasource query permissions can change the selector themselves. If an environment holds sensitive data, enforce permissions at the backend/datasource/tenant level.

### 14.4. Separating Datasource Config from Dashboard JSON

Conceptual example of a **datasource provisioning** file:

~~~yaml
apiVersion: 1

datasources:
  - name: Prometheus
    uid: prometheus-main
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    editable: false
~~~

This example only shows a datasource with a UID referenced by dashboards. Production endpoints, credentials, TLS, auth, and secret handling must be configured per policy and Grafana-supported provisioning mechanisms. Never commit real credentials into YAML.

### 14.5. Signs That Staging Does Not Represent Production

If staging has:
- Different metric names.
- Different `environment` label conventions.
- Different trace sampling policies.
- Unmatched Loki tenants.
- An older Grafana version.
- Fewer plugins.
- Different folder permissions.

then staging tests may pass while production fails. Document acceptable differences and add read-only smoke tests in production.

---

## 15. Security and Permissions in Dashboard as Code

### 15.1. The Repository Is Not a Place for Passwords

Dashboard JSON can contain queries, titles, links, and annotations. In many organizations, these are still internal data requiring protection. Never include:
- Grafana API tokens / service account tokens.
- Datasource passwords.
- OAuth client secrets.
- Cloud credentials.
- Database connection strings with passwords.
- Unauthorized customer payloads/PII.
- Auth headers or session cookies.

Secrets must be managed through an appropriate secret mechanism. CI/CD receives per-environment permissions following least privilege.

### 15.2. Git Merge Rights Do Not Equal Production Deploy Rights

A secure model might be:
- Developers open PRs.
- Code owners review.
- CI runs static checks without needing production secrets.
- Deployment jobs run only on protected branches/tags.
- Environment approvals apply to high-risk changes.
- Deploy service accounts carry only required permissions.
- Deploy logs/audit trails are retained per policy.

Do not use a single system-wide admin token for every step simply for convenience.

### 15.3. Folder Permissions and Datasource RBAC

Dashboard as code manages panels/queries, while:
- Folder/dashboard view/edit permissions are one layer.
- Datasource query permissions are another layer.
- Backend/tenant isolation can be yet another layer.
- Explore/log/trace access may follow different rules.

An automatically provisioned dashboard **does not automatically grant proper permissions to every viewer**. Manage permissions via the appropriate mechanism (IaC/API/admin policy) and test with a viewer account.

### 15.4. A Committed Query Can Still Expose Data

For instance, a Table panel with a LogQL query dumping full log lines. Even if the dashboard JSON is reviewed, someone with view rights and backend access might see sensitive details in logs/trace attributes.

Reviews must assess **data intent**, not only whether a query parses:
- Is PII present in labels/log bodies?
- Are other tenants mixed into the query?
- Do external links include sensitive identifiers?
- Does HTML/Markdown text contain restricted info?
- Do export/snapshot workflows bypass access protections?

### 15.5. Dashboard Variables Are Not Row-Level Authorization

`$service`, `$tenant`, or `$environment` are UI/query filters. Hiding a variable or defaulting it to `checkout-api` does not prevent users from querying other services if the datasource/backend permits it.

This is a limitation to document in the threat model of multi-team or multi-tenant dashboards.

### 15.6. API Token Rotation and Deployment Failures

A pipeline can fail after token rotation. You should:
1. Distinguish CI deploy errors from dashboard query errors.
2. Check service account scopes and expiry.
3. Use a secret manager to rotate per policy.
4. Never print tokens to logs while debugging.
5. Never substitute a highly privileged personal token.
6. Verify permissions after fixing.

### 15.7. Protecting Terraform State and CI Artifacts

- State/backends must have encryption, access control, and locking.
- Test artifacts/screenshots must not contain PII/tokens.
- Logs should avoid recording authorization request headers.
- PRs from forks/untrusted sources must not run deployments with secrets.
- Any dashboard export containing embedded data (if any) must be evaluated before saving.

---

## 16. Dashboard Code for Metrics, Logs, and Traces

### 16.1. Prometheus: Queries Are Operational Logic

A dashboard may display:

~~~promql
sum by (service_name) (
  rate(http_requests_total{
    service_name=~"$service",
    environment=~"$environment"
  }[$__rate_interval])
)
~~~

When a query is committed:
- Reviewers must know the metric/label names.
- Dashboard variables `service` and `environment` must exist.
- The SLI denominator must match when calculating error ratios.
- Alert thresholds/units must not be altered in ways that break meaning.
- Query performance/cardinality must be reasonable.
- No data differs from zero.

The metric in the example depends on instrumentation; do not assume every system exports `http_requests_total`.

### 16.2. Loki: Selectors, Log Levels, and Sensitive Data

LogQL example:

~~~logql
{service_name="checkout-api", environment="production"} |= "timeout"
~~~

When editing:
- Check actual label names/values.
- Ensure queries do not widen tenants or services unintentionally.
- Check whether logs contain sensitive raw payloads.
- Check time range, stream cardinality, and filter performance.
- Check data links to Tempo by Trace ID.

A PR that removes `|= "timeout"` can cause a panel to return huge log volumes or expose unnecessary information. That is both a business and security change, not just a technical tweak.

### 16.3. Tempo: TraceQL and Links Require Scope

Illustrative TraceQL example:

~~~traceql
{
  resource.service.name = "checkout-api"
  && resource.deployment.environment.name = "production"
}
~~~

Attributes and query syntax must be verified against the active Tempo/OTel version. When reviewing:
- Does it query the right Resource/Span scope?
- Does it filter environment/tenant accurately?
- Do sampling/retention affect conclusions?
- Do links from logs open traces using the right UID and Trace ID?
- Is the user authorized to view the trace?

### 16.4. Data Links Are Part of the Deployment Contract

If a panel's JSON contains links to a detail dashboard or Explore, changing datasource/dashboard UIDs can break navigation even while metric charts continue rendering.

In CI or staging, test at least one end-to-end flow:

~~~text
Application overview
  -> Error rate/p95 latency
  -> Loki log line
  -> Tempo Trace ID
  -> Span details or logs in the same context
~~~

Test steps must preserve service/environment and time range while respecting RBAC/tenancy.

### 16.5. Variables for Shared Dashboards

When turning a dashboard into a multi-service template:
- Use consistent variable naming conventions.
- Ensure query interpolation handles multi-value/All cleanly.
- Variable defaults must not accidentally query the whole organization.
- Panel titles/legends should reflect the selected service.
- Verify datasource references in every environment.
- Never use UI variables as an access control mechanism.

### 16.6. Transformations Must Be Reviewed Like Queries

A Table panel might join Prometheus and SQL results or multiple data frames. When JSON changes:
- Changing a join key can drop rows.
- Row filters can hide failing services.
- Replacing null with zero can turn No data into Healthy.
- Reduce methods can distort max/last values.
- Changing field unit from milliseconds to seconds leaves raw numbers unscaled unless matched.

Testing query responses alone is not enough; verify panel output **after transformations**.

### 16.7. Cross-Signal Dashboards Do Not Make Telemetry Appear

Provisioning a dashboard only sets up query/display configuration; it does not instrument apps, configure Prometheus scrapes, ingest Loki logs, or export Tempo spans. If a panel is empty:
- Verify the metric/log/trace pipeline.
- Check datasource connectivity and credentials.
- Inspect labels/Resource attributes.
- Check sampling/retention.
- Distinguish missing data from query errors.

---

## 17. Alerting, Annotations, and SLOs: What Dashboard JSON Does Not Fully Manage

### 17.1. A Dashboard Is Not a Complete Alert Rule Package

Grafana-managed alerting has separate resources and provisioning methods, depending on version/edition. Do not assume modern dashboard JSON always contains all alert rules or that importing a dashboard automatically deploys corresponding alerts.

If the goal is "observability as code," also decide on:
- Alert rules and contact points/notification policies.
- Datasources.
- Dashboard annotations.
- Folders and permissions.
- SLO definitions/rules.
- Recording rules on Prometheus-compatible backends.

These components may require separate files/APIs/Terraform/controllers.

### 17.2. Keep Threshold Meanings Consistent

If a dashboard p95 panel turns critical above 1000 ms while an alert rule fires critical above 500 ms, on-call engineers get confused. Share the same SLO definition source or review changes together.

Consistent meaning does not require every alert to equal a panel threshold: alerts have separate evaluation windows, pending periods, and missing-data policies. Document intentional differences clearly.

### 17.3. Annotations

Annotations mark deployments, config changes, alerts, or incidents. When dashboards are deployed as code:
- Annotation datasource/query definitions must be reviewed.
- Event data does not necessarily live inside dashboard JSON.
- Links to deployment/incident records must stay stable.
- When changing time ranges or dashboard UIDs, markers must still query properly.

### 17.4. No Data and Error Are Distinct States

A dashboard query returning empty must not default to green Healthy. Alert rules also handle No Data and execution Errors under separate policies. DaC needs tests for:
- Valid sample = 0.
- Empty vector / no stream.
- Datasource timeout.
- Partial targets/series.
- Stale data.

### 17.5. Managing Alerts and Dashboards with Compatible Lifecycles

If a dashboard is deleted while alert notifications or runbooks still point to the old UID:
- Links break.
- On-call responders lose the dashboard explaining the alert.
- Postmortems lose traceability.

Therefore, dashboard deletion or renaming must review dependencies between alerting and dashboards.

---

## 18. Beyond Deployment: Observing the Deployment Pipeline Itself

### 18.1. Knowing Whether Deployment Actually Succeeded

A file-write job may succeed while the dashboard fails to appear due to:
- Invalid JSON/YAML.
- Wrong mount path.
- Grafana reading a different provider.
- Wrong organization/folder.
- UID conflict.
- Insufficient API/token permissions.
- Controller error or blocked Terraform apply.
- Incompatible plugin/dashboard schema.

Log the following:
- Commit/artifact version.
- Environment/Grafana instance.
- Deployment timestamp.
- Expected number of created/updated/deleted dashboards.
- Validation results.
- Readback of actual UIDs.
- Errors and responsible owner.

### 18.2. Pipeline Metrics

A team can track:
- Deployment success/failure counts.
- Lead time from merge to production.
- Number of dashboards experiencing drift.
- Rollback count.
- Percentage of dashboards missing an owner.
- Smoke-test failure rate for dashboard links/queries.
- Unintended UID changes count.
- Age of unreviewed dashboards.

These metrics can live in the CI/release system without necessarily creating extra Grafana telemetry.

### 18.3. Distinguishing Deploy Errors from Query Errors

A pipeline can PASS while a dashboard panel returns Error because the Prometheus backend is down. Conversely, a working query on an old dashboard does not prove the new JSON deployed.

Separate:
- **Delivery health:** was the artifact applied correctly?
- **Datasource health:** is the query path working?
- **Dashboard quality:** do panels render and interpret metrics accurately?
- **User access:** can viewers actually use it?

### 18.4. Incident Response for Dashboard Code Bugs

When on-call spots a broken dashboard after a release:
1. Record the release commit and timestamp.
2. Assess whether operational decisions are impacted.
3. Compare actual vs desired state.
4. Check datasources and raw data to avoid misdiagnosis.
5. Choose rollback or hotfix via an authorized workflow.
6. Verify panels/links/permissions after fixing.
7. Document lessons learned and add a regression test.

Do not wait to fix cosmetic details if a critical panel is displaying the wrong service status.

---

## 19. Common Mistakes When Implementing Dashboard as Code

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Exporting JSON without Git review | Still lacks ownership and auditability | PRs, code owners, release tags |
| Running multiple deploy mechanisms on one UID | Mutual overwrites | One primary owner/mechanism per dashboard |
| Changing UID when renaming title | Broken links and bookmarks | Keep UID stable; title can change |
| Copying internal `id` from staging to production | Conflict risk or wrong update semantics | Use UIDs and proper export/import mechanisms |
| Allowing UI edits without syncing to Git | Drift, changes get overwritten | Define UI edit policy, export PRs, or lock edits |
| Using `disableDeletion` without knowing consequences | Orphaned dashboards or unintended deletions | Review deletions and test provider behavior |
| Committing datasource credentials | Secret exposure | Secret manager and separate datasource provisioning |
| Treating UI variables as permissions | Data scope bypass | Backend/tenant authorization |
| Testing only JSON syntax | Queries or panels still broken | Staging integration and semantic review |
| Testing only with an Admin account | Viewers hit 403/query denied | Test with viewer/tenant identities |
| Testing only in dark theme | Series/thresholds unreadable in light theme | Light/dark UI testing |
| Treating staging PASS as production PASS | Schema/UID/tenant may differ | Read-only production smoke tests |
| Reverting in Git without redeploying | Actual state remains broken | Pipeline execution + Grafana readback |
| Mixing "No data" and "0 errors" | False conclusion of healthy service | Validate missing-data semantics |
| Deleting a dashboard without checking dependencies | Broken links in alerts/runbooks | UID dependency review and deprecation |

### 19.1. Dashboard as Code Does Not Reduce Toil If the Workflow Is Too Cumbersome

If every tiny change requires a slow, painful deployment, users will revert to direct UI edits. Design a workflow that is **both safe and convenient**:
- Provide staging dashboards for rapid experimentation.
- Use generators/templates for repetitive structures.
- Provide fast linter feedback directly on PRs.
- Assign domain-specific owners and reviewers.
- Provide an emergency fix path that reconciles back to Git.
- Maintain a reliable replay/rollback pipeline.

### 19.2. "Done" Means a Verified State

A dashboard change should only be marked complete when:
- The PR is merged.
- The artifact is deployed to the target environment.
- Dashboard UID/panels/queries are read back from actual state.
- Relevant smoke tests PASS.
- Viewers can read the right data.
- The release has an owner and rollback path.

Do not equate "merged successfully" with "on-call now has a trustworthy dashboard."

---

## 20. Case Study 1 — Changing UID Breaks Incident Links

### Context

The `commerce` team uses the `checkout-overview` dashboard in runbooks and alert notifications. An engineer regenerates JSON using a generator that assigns a new UID on every build. After the release, the dashboard has the same title and panels, but links in incident tickets open the old dashboard or return errors.

### Findings

- Compare UIDs in Git before and after.
- Check the URL and dashboard UID used by Grafana.
- Check whether Grafana created a second dashboard.
- Check folders and panel IDs.

### Root Cause

Identity was generated like ephemeral data rather than a stable identifier with a lifecycle.

### Remediation

1. Lock canonical UID `checkout-overview`.
2. Fix the generator to use a fixed UID tied to dashboard identity.
3. Identify and clean up the duplicate per process, without arbitrary deletion.
4. Check dashboard links, panel links, alert URLs, and runbook references.
5. Add a CI check ensuring UID does not change without approved migration.
6. Deploy to staging then production, and read back UID.

**Lesson:** UID belongs to the dashboard compatibility contract, not decorative metadata.

---

## 21. Case Study 2 — UI Edit Overwritten by Provisioning

### Context

An on-call engineer fixes a `p95 latency` panel unit from seconds to milliseconds directly in the production UI; the UI permits saving. Minutes later, after CI reloads provisioning files, the panel reverts to the old configuration.

### Findings

- Compare actual dashboard JSON before and after sync.
- Check provider `allowUiUpdates`.
- Check CI deployment history and dashboard version history if available.
- Confirm the source file still used the old unit.

### Root Cause

Grafana DB accepted the UI edit while the source file remained unchanged; provisioning continued enforcing the old desired state.

### Remediation

1. If misinterpretation risk is high, follow emergency change policy.
2. Export the UI change into a working branch.
3. Review queries/units/thresholds and test.
4. Merge the PR into Git.
5. Redeploy from the approved source.
6. Verify the unit after provisioning sync.
7. Clarify UI edit rules and ownership for provisioned dashboards.

**Lesson:** Being able to edit in the UI does not mean you edited the source of truth.

---

## 22. Case Study 3 — Staging PASS, Production Queries Wrong Datasource

### Context

A dashboard uses datasource UID `prometheus-main`. In staging, that UID points to staging Prometheus. In production, the same UID points to a platform-services metrics backend rather than application services. The dashboard opens, yet panels are empty or show out-of-scope data.

### Findings

- Inspect datasource UID → name/type/URL in both Grafana instances.
- Compare organization and tenant settings.
- Inspect actual queried labels.
- Check dashboard variable values.
- Test the SLI using a known sample query.

### Root Cause

Identical UIDs did not guarantee identical datasource semantics; cross-environment mapping was unmanaged.

### Remediation

1. Define a functional UID contract.
2. Manage datasource provisioning per environment.
3. Add CI/staging validation for types and UIDs.
4. Add authorized production smoke tests reading sample query output.
5. Do not change shared UIDs arbitrarily if multiple dashboards depend on them.
6. Ensure permissions/tenant routing match data scope.

**Lesson:** Every datasource reference is a dependency that must be deployed and tested.

---

## 23. Case Study 4 — Valid JSON, Wrong Error Ratio

### Context

A PR updates PromQL to show error ratio. The query parses cleanly, and the Stat panel shows `0%` green after deploy. However, the denominator only counts a subset of requests because `status_code` was renamed to `status` in instrumentation.

### Findings

- Compare the query against raw metrics and labels.
- Check request counts by service/instance.
- Look for absent/missing series.
- Compare numerator and denominator populations.
- Check whether `or vector(0)` or null mapping hides empty results.

### Root Cause

CI checked only JSON syntax; there was no semantic review or query data test.

### Remediation

1. Include reviewers familiar with instrumentation.
2. Test against data fixtures or staging metrics.
3. Check No data, rate windows, and coverage.
4. Do not fall back to zero on empty queries without verification.
5. Deploy only after the error ratio has valid meaning.

**Lesson:** Dashboard as code tracks who changed a query, but it does not make the query automatically correct.

---

## 24. Case Study 5 — Terraform and File Provider Overwriting Each Other

### Context

The platform team uses file provisioning to manage `checkout-overview`. The application team adds the same UID to Terraform. One apply moves the folder; the next Grafana file sync moves it back. The dashboard alternates between right and wrong depending on sync order.

### Findings

- Trace ownership from dashboard release history.
- Inspect file provisioning provider paths.
- Inspect Terraform state/plan with authorized access.
- Compare UIDs/folders and sync timestamps.
- Review logs of both deployment mechanisms.

### Root Cause

No single managing authority existed for the dashboard.

### Remediation

1. Halt competing updates.
2. Choose one ownership mechanism.
3. Create a migration plan with rollback.
4. Properly adopt/import or remove old ownership.
5. Verify dashboard UID/folder/permissions after handoff.
6. Document the owner and deployment mechanism.

**Lesson:** Two independent desired-state sources do not make a system "more reliable"; they cause contention.

---

## 25. Case Study 6 — Mount Path Change Causes Dashboards to Disappear

### Context

After modifying a Kubernetes ConfigMap and mount path, the dashboard JSON directory watched by the provider ends up empty. The provider is configured to delete dashboards when files are missing. Several dashboards disappear from the folder.

### Findings

- Inspect the actual path inside the container.
- Inspect provider YAML and `disableDeletion`.
- Read Grafana provisioning logs.
- Compare files in the artifact vs files on the mount.
- Compare expected vs actual dashboard UIDs.

### Root Cause

A deployment environment change led Grafana to interpret dashboard files as deleted; deletion review and filesystem smoke tests were missing.

### Remediation

1. Restore mounts/paths from the good artifact.
2. Verify provider behavior before production rollout.
3. Add a guard when planned dashboard deletions spike unexpectedly.
4. Review deletions and backup/rollback plans.
5. Do not rely on `disableDeletion` alone to mask broken mounts.
6. Retest restart/reconciliation after fixing.

**Lesson:** Deletion semantics are part of DaC configuration, not an optional detail to ignore.

---

## 26. Case Study 7 — Token Leak in Shared Dashboard Configuration

### Context

A script builds an Explore link with an API token in the query string so teammates can "open it conveniently." The link is committed to JSON and shared in tickets; proxy logs record the URL.

### Risk

The token can be copied, archived, or abused beyond its scope. Revoking dashboard permissions does not erase exposed tokens from copies.

### Remediation

1. Handle as a secret exposure incident per organizational security policy.
2. Revoke/rotate the affected token.
3. Purge the token from Git/URLs and inspect history/exported artifacts.
4. Use Grafana/SSO authentication instead of tokens in links.
5. Manage CI/deploy secrets via a secret manager.
6. Add pre-merge secret scanning and URL policies.

**Lesson:** Version control makes changes traceable, but it also makes committed secrets spread widely and persist long-term.

---

## 27. Case Study 8 — Git Revert Without Actual Rollback

### Context

Release R2 introduced a bad threshold. The team opens a PR reverting to R1. The PR merges, so everyone assumes the dashboard recovered. However, a deployment job failed due to permissions; Grafana still displays the R2 threshold.

### Findings

- Git contains the revert commit.
- Deployment history shows a failure.
- Actual dashboard JSON readback still reflects R2.
- Viewers continue seeing the wrong threshold.

### Remediation

1. Distinguish merge, deployment, and actual state.
2. Fix automation permissions per policy without using personal tokens.
3. Rerun authorized deployment from the R1 artifact.
4. Read back UID/thresholds/variables/panels.
5. Test viewer identity and SLIs in staging/production.
6. Mark rollback complete only after actual state matches.

**Lesson:** Git state is not automatically Grafana state; rollbacks require verified observation.

---

## 28. Lab A — Bringing a UI Dashboard into Git and File Provisioning

**Objective:** Turn an application dashboard edited via UI into a controlled deployment in **staging**, without touching production.

### Preparation

- A staging Grafana instance where you have dashboard/provisioning permissions per policy.
- A test dashboard containing at least request rate and error ratio.
- A working test Prometheus datasource.
- A practice repository or branch you are authorized to modify.
- Access to check Grafana logs/deployment outcomes.

### Steps

1. In staging Grafana, open the test dashboard and verify queries work.
2. Export/download the dashboard JSON using your Grafana version's UI.
3. Record title, UID, panel IDs, datasource UID, variables, and folder.
4. Save the JSON to `dashboards/applications/checkout-overview.json` in the practice repository.
5. Identify environment-specific or runtime fields not meant to be carried over, such as DB `id`; modify only if you understand the import/provisioning schema.
6. Keep dashboard `uid` stable.
7. Create a provider YAML pointing to the JSON directory, using `allowUiUpdates: false` for the ownership test.
8. Mount/copy JSON and provider config to the right paths in staging Grafana per deployment instructions.
9. Check Grafana logs to confirm the provider loaded the dashboard.
10. Open the dashboard by UID and verify title/folder/panels.
11. Confirm request rate shows data or an appropriate No data message if the test environment has no traffic.
12. Edit a panel description in Git and redeploy.
13. Confirm the dashboard with the same UID updated without creating duplicates.
14. Restart staging per procedure and confirm the dashboard still reproduces cleanly.
15. Record artifact/commit, non-sensitive screenshots, and readback results.

### Acceptance Criteria

- The same JSON/provider produces a dashboard with the same UID across multiple deploys.
- No unintended duplicates exist.
- No manual UI steps are needed to restore the dashboard on a fresh staging instance.
- Datasource credentials do not appear in dashboard JSON.
- You can identify the source of truth and artifact version.

---

## 29. Lab B — Reviewing a PR Changing an SLI Query

**Objective:** See clearly how DaC controls changes, and why JSON linting is not enough.

### Problem Statement

A PR proposes changing an error ratio query from filtering `status=~"5.."` to a new label. The same PR increases the warning threshold from 1% to 3%.

### Steps

1. Read the PR description and related ticket/incident.
2. Inspect the dashboard JSON diff, especially `targets` and `thresholds`.
3. Verify actual metrics/labels in staging Prometheus.
4. Check the error count numerator and request count denominator.
5. Check interval/rate window and ensure the denominator is non-zero.
6. Verify No data is not coerced to 0% Healthy.
7. Request business justification for the 3% threshold if missing from the PR.
8. Run JSON parse/static lint in an authorized environment.
9. Deploy staging from the PR artifact.
10. Inspect Stat, Time series, units, variables, and tooltips in light/dark themes.
11. Test at least one value below and above the threshold.
12. Check README/owner and rollback plan.
13. Request changes if needed and re-review.
14. Record PR review results against the checklist.

### Acceptance Criteria

The reviewer raises **at least one semantics question** beyond valid JSON syntax, and knows how to prove whether the query/threshold is genuinely accurate.

---

## 30. Lab C — Verifying Datasource Mapping and Cross-Signal Links

**Objective:** Deploy a dashboard in staging/test production with properly mapped datasource UIDs without exposing out-of-scope data.

### Preparation

Two test environments or simulated configurations:
- Prometheus.
- Loki.
- Tempo.
- Viewer identities with per-case permissions.
- Test dataset free of secrets/PII.

### Steps

1. Document datasource UID/type/tenant per environment.
2. Confirm whether the strategy uses shared UIDs or per-environment mapping.
3. Verify dashboard JSON references UIDs matching the contract.
4. Verify `service` and `environment` variables share consistent semantics across datasources.
5. Deploy staging and check the Prometheus panel.
6. From the panel, open an authorized Loki log view.
7. From a log containing a test Trace ID, open the Tempo trace.
8. Confirm it does not point to the wrong datasource or tenant.
9. Switch `environment` to another test environment and verify data is not mixed.
10. Test with a viewer identity granted overview access without raw trace access.
11. Verify the dashboard still opens while deep links are blocked per policy when unauthorized.
12. Verify URLs contain no tokens/secrets.
13. Record the list of tested panels/links.
14. Fix mappings at the proper source if mismatches appear.
15. Retest after fixing.

### Acceptance Criteria

Links pass time/service/environment accurately, datasources query the right tenant, and dashboard filters are not conflated with authorization boundaries.

---

## 31. Lab D — Detecting Drift and Rolling Back from Git

**Objective:** Rehearse an out-of-band change scenario and prove that rollback actually happens.

**Perform only in staging/test.** Never intentionally break a production dashboard.

### Steps

1. Deploy dashboard version R1 from Git.
2. Verify UID, title, thresholds, datasource, and panel count.
3. Record commit ID and artifact R1.
4. Via the authorized process, create R2 changing a visual field or test threshold.
5. Deploy R2 and confirm actual state matches.
6. Introduce a difference in test Grafana or provider config to simulate drift.
7. Identify the difference via readback, ignoring meaningless runtime metadata.
8. Classify the drift: UI change, provisioning source conflict, or API update.
9. Decide: capture a valid change via PR or restore desired state.
10. Revert the commit or deploy artifact R1 via the mechanism owning the dashboard.
11. Ensure the pipeline actually runs and reports deploy success.
12. Read back Grafana actual state and compare against R1.
13. Open the dashboard as a test viewer and confirm queries/units/thresholds.
14. Verify dashboard/panel links are intact.
15. Record rollback timestamp, evidence, and root cause.
16. Clean up test resources per policy without deleting dashboards owned by other teams.

### Acceptance Criteria

- Distinguish desired state from actual state.
- Produce drift evidence.
- Identify rollback artifact/commit.
- Provide **post-deploy readback** confirming actual state, not just a merged revert PR.
- No duplicates created or out-of-scope datasource/permission changes.

---

## 32. Capstone Exercise — Designing a Dashboard-as-Code Pipeline

### Problem Statement

An organization has 15 Grafana dashboards managed by multiple teams. Current issues:
- Some dashboards exist only in the production UI.
- UIDs and panel IDs are unstable.
- Staging and production use different datasource UIDs.
- Signals include Prometheus metrics, Loki logs, and Tempo traces.
- Several links from alerts to dashboards broke.
- Nobody knows how to roll back when a PR introduces a bad query.
- SREs need fast prototyping, while production requires approval.

**Learner Requirements:**

1. Propose a repository layout.
2. Define owners and naming conventions.
3. Select one primary deployment mechanism per dashboard.
4. Design a PR template and CI checks.
5. Design a staging/production pipeline.
6. Specify how datasource UIDs/secrets/tenants are managed.
7. Explain how to onboard existing UI-only dashboards.
8. Describe how drift is detected.
9. Draft a rollback runbook.
10. Outline a test plan for links from metrics → logs → traces.
11. Explain how to ensure Viewers are not granted Editor access.
12. Describe the migration process when deleting or moving dashboard folders.

### Reference Architecture

~~~mermaid
flowchart TD
    UI[Dashboard prototype in staging Grafana] --> EX[Export JSON to branch]
    EX --> PR[Pull request and review]
    PR --> CI[Lint + semantic checks]
    CI --> ST[Deploy staging Grafana]
    ST --> SM[Smoke tests UI + query + permissions]
    SM --> AP[Risk-based approval]
    AP --> PD[Deploy artifact to production]
    PD --> RD[Readback UID/queries/folder]
    RD --> MO[Monitor drift and rollback path]
    MO --> GH[Git history and owner runbook]
~~~

### Grading Rubric

| Criterion | Passing Evidence |
| --- | --- |
| Source of truth | Single primary ownership mechanism, traceable Git commits |
| Reproducibility | Fresh staging instance provisioned from code |
| Identity | Stable UID/panel IDs, no duplicates created |
| Quality | Query/SLI review and actual smoke tests |
| Security | No secrets in Git, tenant/RBAC separated from variables |
| Deployment | Staging → production from controlled artifacts |
| Incident handling | Rollback path and actual state readback |
| Correlation | Prometheus/Loki/Tempo links preserve context |
| Lifecycle | Deletions/folder moves reviewed and dependencies updated |
| Operations | Owners, release logs, and drift monitoring in place |

A good solution does not have to use Terraform or an operator. It must fit the allowed infrastructure and demonstrate effective **change control + repeatable deployment**.

---

## 33. Self-Check Questions

### Question 1 — Essence

What is dashboard as code, and what types of changes does it control?

### Question 2 — Source of Truth

Why is simply exporting JSON and saving it in a folder insufficient for a reliable dashboard-as-code workflow?

### Question 3 — Git

What questions about a dashboard can Git history answer?

### Question 4 — UID

How does `uid` differ from `title`?

### Question 5 — Internal ID

Why should dashboard `id` not be treated as a stable identifier between staging and production?

### Question 6 — Version

How does `version` in dashboard JSON differ from `schemaVersion`?

### Question 7 — Panel ID

What can break if panel `id` values change?

### Question 8 — JSON Validity

Does a syntactically valid JSON file prove the dashboard will render properly?

### Question 9 — File Provisioning

What separate roles do provider YAML files and dashboard JSON files play?

### Question 10 — UI Edits

What happens when UI edits are allowed on a file-provisioned dashboard without updating Git?

### Question 11 — allowUiUpdates

What policy does `allowUiUpdates: false` typically express?

### Question 12 — Deletion

Why should `disableDeletion` and lists of deleted dashboard JSON files be reviewed?

### Question 13 — API

When using the Grafana HTTP API to deploy, what must be checked beyond a successful HTTP status?

### Question 14 — Terraform

How should Terraform state be managed? Does `terraform plan` prove an SLI query is correct?

### Question 15 — Ownership

Why should Terraform and file provisioning not simultaneously act as write authorities for the same dashboard UID?

### Question 16 — Drift

What is the difference between desired state and actual state? Give an example of drift.

### Question 17 — Idempotency

How does an idempotent pipeline behave after deploying the same dashboard twice?

### Question 18 — Environments

Can the same datasource UID be used on two different Grafana instances? Under what conditions?

### Question 19 — Variables

Do `$environment` or `$service` replace datasource/backend access permissions?

### Question 20 — Secrets

Why should datasource passwords or CI tokens never be committed inside dashboard JSON?

### Question 21 — CI

What does `jq empty` verify, and what does it not verify?

### Question 22 — Query Review

What semantics must be reviewed in a PR modifying a PromQL error ratio?

### Question 23 — Staging

Why are staging smoke tests needed even when a PR passes syntax lint?

### Question 24 — Readback

Why does a successful JSON copy job not prove production Grafana updated?

### Question 25 — Rollback

Is a Git revert sufficient to confirm a production dashboard has rolled back?

### Question 26 — Cross-Signal

Why can changing a Grafana datasource UID break links from Loki logs to Tempo traces?

### Question 27 — No Data

Should a panel returning an empty vector after deploy be considered Healthy if a value mapping renders zero?

### Question 28 — Alerting

Does dashboard JSON guarantee full deployment of Grafana-managed alert rules and notification policies?

### Question 29 — RBAC

Does provisioning a dashboard automatically grant Viewer or datasource permissions to everyone?

### Question 30 — Definition of Done

When can a dashboard-as-code change be concluded as successfully deployed?

---

## 34. Reference Answers

1. Managing dashboard definitions as versioned configuration with a deployment lifecycle; controlling queries, panels, variables, thresholds, links, UIDs, ownership, and history.
2. Because without review, validation, a deployment mechanism, readback, rollback, and an owner, the JSON file can diverge from Grafana's actual state.
3. Who edited, what changed, when, diffs between versions, and which commit corresponds to a release; Git does not automatically prove queries are right.
4. `uid` is a stable identifier for references/URLs; `title` is a display name that can change.
5. `id` is typically tied to an instance's DB; the same dashboard in another environment may get a different numeric ID.
6. `version` is the dashboard revision in Grafana; `schemaVersion` indicates the JSON/dashboard model format version.
7. Bookmarks, direct panel URLs, references, and panel-ID-based links may no longer target the right panel.
8. No. Schema compatibility, valid datasources/queries, permissions, variables, layout, and UI testing are still needed.
9. Provider YAML specifies sources/directories and sync policies; JSON describes the dashboard, panels, and queries.
10. Drift easily occurs; the next file sync or deploy can overwrite the UI edits.
11. All official changes must go through source files/review/deployment rather than being saved directly in the UI.
12. Deleting files can cause Grafana to delete dashboards or leave them orphaned depending on policy; affecting URLs and incident runbooks.
13. API version/schema, authentication, folder/UID, conflict/overwrite semantics, actual readback, query smoke tests, permissions, and retry error handling.
14. State needs a protected backend with access control, encryption/locking per policy. Plan shows resource diffs, not SLI semantics or runtime behavior.
15. Two controllers with separate desired states can overwrite each other; one owner is needed plus a migration plan if changing mechanisms.
16. Desired is approved configuration in Git/artifact; actual is what Grafana runs. For example, Git threshold is 500 ms while actual is 900 ms.
17. Two deployments of the same artifact preserve the same dashboard UID/panels without creating duplicates or making unnecessary config changes.
18. Yes, if each instance provisions that UID to point to its own environment's matching datasource role/tenant; verify backend mapping and permissions.
19. No. Variables are UX/query filters; authorization must live in Grafana/datasource/backend or tenant isolation per policy.
20. Because Git and CI artifacts/logs can be read and copied long-term; secrets must use secret managers and scoped automation identities.
21. Verifies JSON parses cleanly. Does not verify Grafana schema, PromQL/LogQL/TraceQL, thresholds, UX, datasource access, or data correctness.
22. Metric/label schema, numerator/denominator, rate window, sample coverage, service/environment scope, No data behavior, and performance.
23. Only real Grafana and datasources confirm dashboard loading, plugins/options, variable interpolation, links, and access rights.
24. Artifacts may not reach the right container path, the provider may fail to load, API/tokens may error, or Grafana may still serve the old version; actual readback is required.
25. No. The revert must be deployed via the owning mechanism, confirmed via readback, and smoke-tested.
26. Logs-to-traces/data links reference datasource UIDs, Trace IDs, and tenants; changing to a wrong UID can open the wrong source or return Access denied/No data.
27. No. An empty vector is not a zero sample; No data/Unknown must be distinguished from an actual zero value.
28. No. Alert rules/notification policies have separate lifecycles and provisioning depending on Grafana version/edition.
29. No. Folder/dashboard RBAC and datasource/backend/tenant permissions must be managed and tested separately.
30. When the PR is reviewed/merged, the artifact is deployed to the target environment, Grafana actual state is read back, panel/link/SLI/permission smoke tests pass, and a rollback path/owner exist.

---

## 35. Checklist Before Adopting Dashboard as Code

### A. Source of Truth and Ownership

- [ ] Dashboard has a clear owner/team.
- [ ] Dashboard UID is stable and follows conventions.
- [ ] JSON file has a clear repository path.
- [ ] One primary deploy mechanism exists (file, API, Terraform, or controller).
- [ ] No two desired-state sources compete for the same UID.
- [ ] Code owners/reviewers exist for critical changes.
- [ ] Dashboard purpose and SLIs are documented.
- [ ] Emergency change and Git-reconciliation guidance exists.
- [ ] UI version history is not treated as the sole source of truth.

### B. Dashboard JSON and Data Semantics

- [ ] JSON parses validly and is compatible with the target Grafana version.
- [ ] `uid` does not change outside approved migrations.
- [ ] Runtime `id` is not used as a cross-environment identifier.
- [ ] `version` and `schemaVersion` are properly understood.
- [ ] Panel IDs/links are not randomly altered.
- [ ] Panel titles, display names, and units are meaningful.
- [ ] PromQL/LogQL/TraceQL are reviewed against real data and labels.
- [ ] Error ratio, latency quantiles, and thresholds have accurate semantics.
- [ ] Variable/multi-value/All interpolation is tested.
- [ ] Transformations do not mask errors or turn nulls into misleading zeros.
- [ ] No data/Query error/Partial/Stale states have clear meanings.
- [ ] Grafana dashboard/panel links preserve proper context.
- [ ] Light/dark themes and viewports are tested for critical dashboards.

### C. File Provisioning or API/IaC

- [ ] Provider YAML has valid format and paths.
- [ ] Dashboard JSON appears at the real path inside the Grafana container/server.
- [ ] Process has read permissions on files.
- [ ] `allowUiUpdates` is set per ownership policy.
- [ ] `disableDeletion` and file-deletion impacts have been reviewed.
- [ ] Reload/polling behavior is tested per environment.
- [ ] API endpoints/payloads match target version if using API.
- [ ] API service account follows least privilege.
- [ ] Terraform/provider state is protected if using Terraform.
- [ ] Controllers/CRDs have owners and no conflicts if using GitOps.
- [ ] Redeploying the artifact does not create duplicate dashboards.

### D. Datasources and Security

- [ ] Datasource UID mappings are accurate for staging/production.
- [ ] Prometheus/Loki/Tempo datasource types are accurate.
- [ ] Environments/tenants do not mix data.
- [ ] No passwords/tokens/PII in Git dashboard JSON.
- [ ] CI secrets managed separately, absent from PR logs.
- [ ] Folder/dashboard permissions separated from datasource query access.
- [ ] Viewers tested using accounts matching real users.
- [ ] Dashboard variables not treated as data authorization.
- [ ] Log/trace panels reviewed for sensitive data.
- [ ] Links to Explore/Tempo do not pass secrets in URLs.

### E. CI/CD and Deployment Acceptance

- [ ] Syntax/format/schema/convention validation exists.
- [ ] PR describes rationale, impact, tests, and rollback plan.
- [ ] Reviewers understand query/threshold semantics.
- [ ] Artifact is built from an approved commit.
- [ ] Staging smoke tests pass.
- [ ] Production deploy uses the verified artifact and mapping.
- [ ] Deployment logs record version/environment/timestamp.
- [ ] Readback confirms UID/folder/panels/key queries.
- [ ] No unexpected missing datasources or Query errors observed.
- [ ] Links from metrics → logs → traces tested.
- [ ] Alert/runbook dependencies remain intact.
- [ ] An owner and escalation path exist for post-deploy dashboard issues.

### F. Drift, Deletion, and Rollback

- [ ] Actual state can be compared against desired state.
- [ ] Semantic JSON comparison avoids runtime metadata noise.
- [ ] UI hotfixes have a path back into Git.
- [ ] Dashboard deletion/UID renames require approval.
- [ ] A known-good artifact/version exists for recovery.
- [ ] Rollback has been rehearsed in staging.
- [ ] Git revert is paired with deployment and readback, not just merge.
- [ ] Post-rollback smoke tests exist.
- [ ] Viewer and dashboard link verification runs after rollback.
- [ ] All changes have owners, tickets, or release records where policy requires.

---

## 36. Summary and References

### 36.1. What Value Does Dashboard as Code Deliver?

In Grafana, Dashboard as Code delivers three core benefits:

**1. Change Control**
- Dashboard definitions are versioned in Git.
- Query/threshold/variable changes are reviewed for business meaning.
- UIDs, panel IDs, and dependencies are traceable.
- Out-of-band changes are caught through drift management.

**2. Repeatable Deployment**
- File provisioning, API, Terraform, or GitOps push desired state into Grafana.
- CI performs static checks before deployment.
- Staging smoke tests reduce production risk.
- Actual state readback confirms which dashboard is live.
- An artifact can be reused and rolled back systematically.

**3. Safe Operations**
- Each dashboard has an owner and a source of truth.
- Datasources, tenants, folder permissions, and secrets are managed at the proper layers.
- Metrics, logs, traces, and links continue working after changes.
- No data, query errors, and schema/permission differences are tested.
- When a dashboard breaks, the team knows which release caused it and can restore an approved version.

### 36.2. Practical Implementation Formula

~~~text
Prototype in UI/Explore
  ↓
Export or generate valid JSON
  ↓
Stabilize UID, panel IDs, datasource references
  ↓
Commit to Git + PR + reviewers
  ↓
Static/semantic/security checks
  ↓
Deploy staging Grafana
  ↓
Smoke test queries, variables, permissions, links, UI
  ↓
Risk-based approval
  ↓
Deploy production from approved artifact
  ↓
Read back actual Grafana dashboard
  ↓
Monitoring + drift check + rollback/runbook
~~~

### 36.3. What Dashboard as Code Does Not Do Automatically

- Does not collect metrics, logs, or traces.
- Does not fix semantically wrong PromQL/LogQL/TraceQL.
- Does not ensure every viewer has access or every datasource tenant is right.
- Does not scrub sensitive data from exports/snapshots.
- Does not turn a Git revert into a deployed rollback automatically.
- Does not replace alerting/datasource provisioning if those resources are managed separately.
- Does not guarantee identical JSON renders identically across different Grafana/plugin versions.

### 36.4. References

The following links are starting points for official documentation. **Verify your active Grafana version, API generation, edition, and provider version**, because schema/menu details and resource management vary across releases:

- [Grafana — Provision Grafana (dashboards and data sources)](https://grafana.com/docs/grafana/latest/administration/provisioning/)
- [Grafana — Dashboard provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/#dashboards)
- [Grafana — Dashboard JSON model](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/view-dashboard-json-model/)
- [Grafana — Dashboard HTTP API](https://grafana.com/docs/grafana/latest/developers/http_api/dashboard/)
- [Grafana — Manage dashboards](https://grafana.com/docs/grafana/latest/dashboards/manage-dashboards/)
- [Grafana — Import dashboards](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/import-dashboards/)
- [Grafana — Dashboard permissions](https://grafana.com/docs/grafana/latest/dashboards/manage-dashboards/manage-dashboard-permissions/)
- [Grafana — Roles and permissions](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/)
- [Grafana — Standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Dashboard variables](https://grafana.com/docs/grafana/latest/dashboards/variables/)
- [Grafana — Alerting provisioning](https://grafana.com/docs/grafana/latest/alerting/set-up/provision-alerting-resources/)
- [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/)
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/)
- [Grafana Terraform provider — Dashboard resource](https://registry.terraform.io/providers/grafana/grafana/latest/docs/resources/dashboard)
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)

### 36.5. Closing Message

Dashboard as code does not mean "put as much JSON in Git as possible." Its real value is a trustworthy feedback loop:

**Who proposed it? → What changed and why? → Who reviewed it? → Where was it tested? → Which version is actually deployed? → Can on-call use it? → If it breaks, what state do we revert to?**

Being able to answer that chain of questions is the sign that a Grafana dashboard has evolved from manual configuration into a manageable, reproducible, change-controlled operational asset.
