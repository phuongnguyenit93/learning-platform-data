# Distinguishing Code-Managed Resources from Direct UI Edits

During an on-call incident, an engineer notices the `Checkout 5xx error ratio` panel no longer has the proper production filter. They open **Edit**, fix the PromQL, and click Save. The dashboard works again. The next day, after a deployment, the panel reverts to the old query. On-call thinks Grafana "lost the change"; the platform team thinks the dashboard is managed in Git so nobody should edit it directly. The problem here is not chart colors or PromQL syntax—it is **who owns the dashboard's desired state**.

With **code-managed dashboards** (*dashboards as code*), desired state typically lives in Git, JSON files, Terraform, Kubernetes resources, or a configured sync mechanism. The Grafana UI is where dashboards are viewed and may allow testing/editing, yet **it is not necessarily where durable changes are stored**. With UI-managed dashboards, the saved copy inside Grafana can serve as the primary source. Both approaches are useful, but you must know the exact path changes follow to avoid losing work or accidentally overwriting production configurations.

This lesson belongs to the **Dashboards as Code** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module teaches designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources, alongside Explore, panels, variables, transformations, signal linking, permissions, and provisioning in incident investigation. The focus here is **distinguishing code-managed resources from direct UI edits**, identifying the *source of truth*, and choosing the right update workflow.

After this lesson, learners will be able to:

- Explain the difference between **desired state** in code and **running state** in Grafana.
- Recognize file provisioning, Terraform, Grafana Operator, Git-driven workflows, and dashboards edited directly via UI/API.
- Understand the role of `allowUiUpdates`, sync cycles, drift, and change-overwrite behavior.
- Distinguish **allowed to Edit**, **allowed to Save**, and **changes persisting across the next reconcile/deploy**.
- Decide when direct UI edits are acceptable and when Git/source files must be updated with review and deployment.
- Port a useful UI edit back into code cleanly, inspecting diffs and data secrets.
- Protect UIDs, data source mappings, variables, alerts, permissions, and Prometheus–Loki–Tempo links across environments.
- Investigate "dashboard reverted to an old version" with evidence instead of guesswork.
- Run a safe lab and hand over evidence of state, commits, UIDs, and verification results.

## 1. Two Places to Distinguish: Source of Truth and Runtime

### 1.1. What Is the Source of Truth?

The **source of truth** is where the team designates the authoritative configuration version. Examples:

- Dashboard JSON inside a Git repository.
- Terraform configuration defining `grafana_dashboard` and related resources.
- A Kubernetes Custom Resource managed by Grafana Operator.
- JSON files on a host/container read by Grafana file provisioning.
- The Grafana database itself, if the dashboard is created and maintained primarily through the UI.

Key point: **Git does not automatically become the source of truth** merely because an exported JSON backup sits in a repo. There must be an actual workflow or controller using that file to update the target environment. If the repo holds a stale copy while users keep editing the UI, ownership is still undefined.

### 1.2. What Is Runtime State?

**Runtime state** is the configuration and data Grafana actively uses when a user opens a dashboard. It can include:

- Dashboard JSON currently saved in Grafana.
- Dashboard `version` and `UID`.
- Folder and permissions.
- Data source references, variables, and transformations.
- Time ranges, variable selections, or panels picked **temporarily** in the browser.

These states are not all equal. For instance, picking `service=checkout` and `Last 1 hour` on the toolbar **does not change the persisted dashboard JSON**. Editing a panel and clicking Save can alter the persisted resource, while its long-term durability depends on how the dashboard is governed.

### 1.3. Desired State and Synchronization Mechanisms

```mermaid
flowchart LR
  A["Git / JSON / Terraform / Kubernetes CR"] --> B["Review and deploy"]
  B --> C["Provisioner / Provider / Controller"]
  C --> D["Running Grafana dashboard"]
  E["UI Edit / Save"] --> D
  D -. "Drift if change is not brought back to source" .-> A
  C -. "Subsequent apply/reconcile may alter runtime" .-> D
```

This is a conceptual diagram; not every workflow runs a continuous controller. File provisioning, Terraform, Git Sync, and Grafana Operator **differ** in when and how changes apply, yet all can establish code/config as the desired-state source.

### 1.4. A Fundamental Comparison Table

| Question | Primarily UI-Managed Dashboard | Code-Managed Dashboard |
| --- | --- | --- |
| Primary source | Copy saved inside Grafana | Git/file/Terraform/CR or designated source |
| Normal edit flow | Edit → Save with right permissions | Edit source → review → apply/sync |
| Versioning | Dashboard history or backup mechanisms | Commits, pull requests, versions/releases |
| Reproducibility | Relies on exports, backups, and external configs | Reproducible if source and dependencies are governed |
| On redeploy | Usually keeps DB copy unless overwritten by a tool | Configuration can be reapplied from source |
| UI role | Place to view, edit, and save | Place to view, prototype, possibly edit without guaranteed persistence |
| Common risks | Hard to review/revert changes; cross-environment drift | UI edits blocked or lost on apply; drift if workflow is unclear |

Do not treat these two columns as mutually exclusive rigid modes enforced by Grafana. Many organizations use a **hybrid workflow**: prototype via UI in dev, then export/diff and commit to source.

### 1.5. Three Questions Before Editing

Before clicking Edit on any production dashboard:

1. **Who owns this dashboard?** Which team and repo/provider?
2. **If I click Save, where is it written?** Grafana DB, a file in Git, or a branch awaiting review?
3. **What happens on the next deploy/reconcile?** Does the change survive, get overwritten, or open a review request?

If you cannot answer these yet, investigate ownership first rather than treating UI Save as a final release.

## 2. Common Dashboard Management Models

### 2.1. Creating and Editing Directly in the UI

Basic workflow:

```text
Grafana UI → Edit panel/dashboard → Save → Grafana persisted state
```

Strengths include fast feedback, convenient panel authoring, visualization tuning, and testing PromQL/LogQL/TraceQL during prototyping. Limitations are that without backups/exports/version control, reviewing, reproducing configs, and aligning staging/production depend heavily on manual work.

**Distinction:** a dashboard saved via UI can still be exported or API-managed; that alone does not make it **actively code-managed**.

### 2.2. Grafana File Provisioning

Workflow:

```text
Git → deployment copies dashboard JSON → file provider scans directory
    → Grafana loads/updates provisioned dashboard
```

Grafana reads dashboard JSON from a directory via provisioning configuration. Files represent the desired state in this model. Settings like `allowUiUpdates` control whether UI Save works, yet **UI Save never automatically writes back to the provider's JSON file**.

File provisioning works well for standardized dashboards deployed across environments, or when teams operate via deployment manifests and Git.

### 2.3. Terraform Provider for Grafana

Typical workflow:

```text
Terraform config → plan/review → apply → Grafana API/state
```

Terraform manages resources per its configuration and state. A dashboard might still be editable in the UI depending on Grafana permissions, yet a later `terraform plan/apply` can detect or remediate drift per configuration and provider behavior.

**Never claim every UI edit reverts immediately.** Terraform does not imply a continuous reconciliation loop; CI schedules, Terraform state, refreshes, lifecycle settings, and apply runs determine when updates occur.

### 2.4. Grafana Operator and Kubernetes Resources

In Kubernetes, Grafana Operator can manage dashboards/data sources via custom resources and a reconciliation loop. UI edits create **drift** relative to Kubernetes resources; the controller can reconcile runtime back to the declared spec depending on controller/version/policy.

This is a controller-driven model, distinct from manual Terraform runs and direct Grafana file provisioning.

### 2.5. Git-Backed / Git Sync Workflows

Some Grafana versions/configurations support Git integration or workflows syncing dashboards with repositories. How pull requests, branches, and UI edits behave varies by version, edition, and enabled features.

Never assume **every Grafana has Git Sync**, nor assume UI edits are always lost. Verify whether the UI writes to Git, a branch, or only runtime state; read your deployment's official runbook.

### 2.6. APIs or Scripts Are Not Automatically Controlled Code

A script calling the Grafana API to create a dashboard is **automation**, yet if source files are unreviewed/unstable and lack a repeatable redeploy process, it may simply be an automated one-off edit.

A true code-managed definition should include:

- Version-controlled configuration.
- Ownership and a review workflow.
- A repeatable deployment method.
- A way to detect whether runtime diverges from source.
- A rollback plan and dependency management.

### 2.7. Comparing Sync Cadences

| Model | When Is Runtime Updated? | Risk When Saving via UI |
| --- | --- | --- |
| UI-only | Whenever an authorized user saves | Can be hard to reproduce/review later |
| File provisioning | When provisioner detects/reads file changes per config | UI Save may be blocked; if allowed, doesn't write back and may be overwritten |
| Terraform | When apply/automation runs | Drift; next apply can restore desired config |
| Operator | Per controller reconciliation loop | Drift gets reconciled, per policy/version |
| Git Sync / Git workflow | Per sync behavior and UI Git integration | May create PR/commit; do not guess |
| Ad-hoc API | Whenever script/API is invoked | May overwrite manual work; no guaranteed source of truth |

Key point: **"the dashboard is editable in the UI" does not answer "should this dashboard be edited in the UI."**

## 3. File Provisioning: Core Example and UI Save Limits

### 3.1. Provider Declaring File Source

Suppose the SRE team keeps checkout dashboards in Git and deployment places JSON into `/var/lib/grafana/dashboards/services`. A file provisioning provider might look like:

```yaml
apiVersion: 1

providers:
  - name: application-services
    orgId: 1
    folder: Application Services
    folderUid: application-services
    type: file
    disableDeletion: false
    updateIntervalSeconds: 30
    allowUiUpdates: false
    options:
      path: /var/lib/grafana/dashboards/services
      foldersFromFilesStructure: false
```

This is an illustrative example to verify against your deployed Grafana version. The provider file sits at **the Grafana instance's provisioning path**; `options.path` is the directory **seen by the Grafana process**, not necessarily the Git path on an engineer's machine. In containers/Kubernetes, ensure files are mounted/copied properly with read permissions.

Meaning of key fields:

| Field | Meaning |
| --- | --- |
| `name` | Provisioning provider name |
| `orgId` | Target organization |
| `folder` / `folderUid` | Target folder; use stable UID where supported |
| `type: file` | Source is JSON files |
| `updateIntervalSeconds` | Interval for Grafana to check updates per version mechanics |
| `allowUiUpdates: false` | Prevents saving UI edits to provisioned dashboards under standard behavior |
| `disableDeletion: false` | Deleting a managed file from source can delete the Grafana dashboard per provisioning logic |
| `options.path` | Actual directory for reading JSON files |
| `foldersFromFilesStructure` | Derives folders from filesystem structure when enabled |

**Note:** `disableDeletion: false` can delete dashboards when files vanish. Deleting/moving source files is not a safe way to "temporarily hide" a dashboard unless you understand retention and deletion policies. During Git cleanups, review impacts on active dashboards and links using old UIDs.

### 3.2. Dashboard JSON Is the Deployed Content

Illustrative dashboard JSON fragment:

```json
{
  "uid": "checkout-health",
  "title": "Checkout Service Health",
  "tags": ["observability", "checkout", "service-health"],
  "timezone": "browser",
  "refresh": "30s",
  "time": {
    "from": "now-1h",
    "to": "now"
  },
  "panels": []
}
```

This snippet illustrates `uid`, `title`, default time, and `panels` structure; **it is not a complete dashboard JSON ready for immediate deployment**. Real dashboards need panels, targets, field configs, variables, dashboard schemas, and data source references matching your Grafana version. `panels: []` here simply means zero panels yet.

If a team adds a Prometheus panel via the UI, queries and visualization options change in Grafana's active JSON. Yet if the Git source file still holds the old version, a subsequent file provisioning update can discard that edit.

### 3.3. `allowUiUpdates: false` — UI Is Not a Write Channel

In file provisioning with `allowUiUpdates: false` (typically the default), Grafana blocks standard UI saves for provisioned dashboards. Users may inspect or test edits in the UI depending on version and permissions, yet clicking Save warns that the dashboard is provisioned or refuses to persist changes.

Resolution path:

1. Identify the JSON file owning the dashboard.
2. Edit the source file in the proper repo.
3. Review the change.
4. Deploy the file to the provider path.
5. Verify Grafana picked up the new version and panels work.

**Do not work around this by disabling provisioning or elevating Editor permissions** just to push a UI edit into production. Doing so breaks the team's configuration contract.

### 3.4. `allowUiUpdates: true` — UI Save May Succeed, Yet Does Not Persist to Source

If a provider sets:

```yaml
allowUiUpdates: true
```

authorized users can Save UI modifications to provisioned dashboards inside Grafana. However, **Grafana does not write UI edits back to the provisioning source file**. Consequently:

- After UI Save, runtime dashboard diverges from the Git/JSON file.
- A later provisioning update can overwrite UI changes.
- UI Save cannot be used as proof that a pull request or source file updated.
- Keeping changes long-term requires exporting/updating source via workflow and redeploying.

**Important:** never claim UI edits "get erased after exactly 30 seconds." When and how the provisioner reapplies depends on file changes, scan/polling behavior, versions, and deployment updates. The core risk is **two disagreeing sources**, where the managed file remains the workflow's authoritative source.

### 3.5. `disableDeletion` and `allowUiUpdates` Solve Different Problems

| Property | What Does It Control? | What Does It NOT Do? |
| --- | --- | --- |
| `allowUiUpdates` | Allows/disallows saving UI edits on provisioned dashboards | Does not sync UI edits back to Git/files |
| `disableDeletion` | Behavior when a managed dashboard file disappears from source | Does not grant Edit rights or lock data source queries |
| `updateIntervalSeconds` | Provider's file-polling/watch interval | Does not turn dashboards into a Git-integrated PR workflow |

Do not toggle a flag just because its name sounds helpful. Setting `disableDeletion: true` does not make UI edits the source of truth.

### 3.6. JSON `version` Is Not Equivalent to Git History

Grafana dashboard JSON can contain a `version` attribute and Grafana also maintains dashboard version history. This number **does not replace a commit hash** or reviewed changes. With file provisioning, Grafana can overwrite the database dashboard from disk even if JSON `version` is not higher than runtime `version`, depending on version/mechanics.

Therefore, never rely solely on dashboard `version` to guess which source wins. Inspect Git commits, mounted files, providers, and live Grafana state after applying.

### 3.7. Provider Configured, Yet File Has Not Reached the Right Directory

A very common scenario:

```text
Developer modified:
  repository/dashboards/checkout-health.json

Grafana reads:
  /var/lib/grafana/dashboards/services/checkout-health.json

Deployment step:
  did not run or mounted the wrong path
```

Having the new file in Git does not prove Grafana applied it. Verify:

- CI/CD deployed the artifact to the right environment.
- The file reached the container/host matching `options.path`.
- Grafana has read permissions on the file.
- The provider accepted valid JSON.
- UID/folder and panels match expectations post-deploy.

Never patch files directly inside a production container as a "quick fix" and forget Git: image/volume/redeploys will wipe that fix.

## 4. Distinguishing Types of UI Changes

### 4.1. View State Changes Are Not Dashboard Edits

Common user actions include:

- Selecting `environment=production` and `service=checkout`.
- Switching the time picker from Last 6 hours to Last 15 minutes.
- Expanding/collapsing rows, hovering Time series, or toggling tooltips.
- Temporarily hiding a series in the legend.
- Opening Explore from a panel to investigate.

These actions mostly affect **browser/session view state**. They do not mutate Git JSON files or persisted dashboard definitions. To share context with teammates, copy a link with `from`, `to`, and `var-*`; no PR is required.

### 4.2. Actions That Modify the Dashboard Definition

By contrast, these actions modify the resource definition:

- Editing a panel's PromQL query or data source UID.
- Adding/removing panels, changing visualizations, transformations, or field overrides.
- Creating/editing template variable defaults or query options.
- Changing dashboard title, UID, tags, or default time range.
- Changing panel data links, dashboard links, or annotations.
- Changing grid layout, repeating panels/rows, or panel descriptions.

For code-managed dashboards, these edits must enter **source** via workflow. For UI-managed dashboards, Save is the primary action, backed by auditing/versioning/backups.

### 4.3. Saving in the UI Falls into Three Cases

| Case | Observation | Conclusion |
| --- | --- | --- |
| UI-managed, authorized | Save succeeds and runtime updates | Grafana's saved copy is the live change; verify backup policies |
| File-provisioned, UI save blocked | Save disabled or shows provisioned warning | Edit source JSON/provider |
| As-code workflow allowing UI save | Save succeeds in Grafana DB or within a specific Git workflow | Verify which source updated and what happens on next sync/apply |

Never conclude "Save succeeded = change is in Git." Likewise, never conclude "Edit locked = missing Editor role"; it may stem from provisioning, folder permissions, or governance mode.

### 4.4. The UI Is Great for Prototyping Given a Safe Sandbox

Grafana UI excels at picking visualizations, checking panels, tuning legends, units, thresholds, links, and querying live data. A balanced workflow:

1. Create a **sandbox copy** in a dev folder where edits are permitted.
2. Edit and verify panels in the UI.
3. Export JSON or fetch config via authorized API.
4. Port intentional changes back into the managed source file.
5. Review diffs and redeploy via the pipeline.

Never edit production directly as a quick experiment when products/data sources are sensitive or edits could mislead on-call responders.

### 4.5. "View," "Edit," "Save," and "Own" Are Four Different Things

- **View:** permitted to view the dashboard.
- **Edit:** permitted to open edit mode per roles/features.
- **Save:** permitted to persist updates to Grafana or a connected workflow.
- **Own:** accountable for source, reviews, deployments, operations, and recovery.

An Editor may hold the first three capabilities without **owning** the Terraform source. Respect agreed ownership to avoid UI-vs-code conflicts.

## 5. How to Identify Whether a Dashboard Is Code-Managed

### 5.1. Observe the UI Without Jumping to Conclusions

Grafana may display a notice or "provisioned dashboard" warning on Edit/Save depending on version. That is a strong signal of file provisioning or a matching management mechanism. However:

- The UI does not necessarily show the repository name or commit.
- A dashboard created by Terraform via API may not display the same "provisioned" banner as file provisioning.
- Operator-managed dashboards may still permit Edit/Save while the controller enforces state.
- Folder permissions can also block Save even on non-code-managed dashboards.

Therefore, **never use a grayed-out Save button as sole proof**.

### 5.2. Ownership Verification Procedure

1. Record dashboard UID, title, folder, and Grafana instance/organization.
2. Inspect dashboard description, tags, or runbook/repo links if provided.
3. Check authorized management systems: file providers, Terraform modules/state, Operator resources, or Git integrations.
4. Identify the **exact source** and deployment pipeline; avoid vague claims like "the dashboard is in Git somewhere."
5. Check team policy: UI read-only, UI edits allowed for prototyping, or Git PR mandatory.
6. Record the owner and review/change-approval channel before modifying.

Do not scan unrelated repositories or Kubernetes clusters without authorization. In lab exercises, use **instructor-provided labs and configs**.

### 5.3. Matching by the Same UID

Dashboard UID is the stable key linking source and runtime. Titles/slugs can change and similar names abound. When locating a dashboard JSON in Git, match:

- Exact `uid`.
- Target folder/org.
- Data source UIDs.
- Panel IDs and titles.
- Variables and key links.

Two files sharing a title with different UIDs create two separate dashboards. Conversely, importing two definitions with the same UID into the same org/folder or across multiple controllers causes overwrites/conflicts depending on workflow.

### 5.4. Real Signs of Drift

Suppose Git source shows:

```promql
sum(rate(http_requests_total{service="checkout"}[5m]))
```

While the runtime panel shows:

```promql
sum(rate(http_requests_total{service="checkout",environment="production"}[5m]))
```

The queries differ, yet you cannot immediately assume **the UI copy is wrong**. Possibilities:

- On-call saved a hotfix not yet synced back to source.
- New source merged but has not deployed to this instance yet.
- Runtime belongs to an environment fed by a different source.
- The source file is an old export no longer authoritative.
- Multiple automation pipelines are managing the same UID.

Identify the authoritative source and apply timing before choosing to keep or revert.

### 5.5. Do Not Use Access Rights to "Guess" Ownership

Holding Admin rights does not authorize bypassing organizational Git review. Conversely, a Viewer unable to Save does not prove a dashboard is provisioned. **Governance** (process) and **authorization** (technical permissions) are distinct concerns.

## 6. Drift and Reconciliation: When UI Differs from Source

### 6.1. What Is Drift?

**Configuration drift** is divergence between desired state in the managed source and actual deployed runtime state. Examples:

| Property | Git Source | Runtime Grafana | Consequence |
| --- | --- | --- | --- |
| Panel A query | Only `service="checkout"` | Adds `environment="production"` | Displayed data differs |
| Data source UID | `prometheus-prod` | `prometheus-staging` | Dashboard may query wrong environment |
| Error ratio threshold | 2% | 5% | Alert colors violate policy |
| Default time | `now-1h` | `now-6h` | Different query load and visual trends |
| `service` variable | Single | Multi-value | Query interpolation may fail |
| Panel data link | Passes full `from`/`to` | Drops time range | Investigation context lost |

Not every difference is an error. Sometimes runtime holds a valid emergency fix that needs importing back into source. Drift detection aims to **spot, explain, and resolve differences deliberately**, not blindly erase them.

### 6.2. Reconciliation Brings Runtime Back to Desired State

A **reconciler** or deploy step compares/reapplies configuration, though mechanisms differ:

- **File provisioning:** Grafana reads files per provider config; when sources update, dashboards re-provision.
- **Terraform:** `plan` determines expected changes from config/state/remote; `apply` executes planned changes.
- **Grafana Operator:** controller watches custom resources and aligns Grafana to desired specs.
- **Git workflows:** pipelines, PR merges, or dedicated sync mechanisms determine when new versions apply.
- **UI-only:** no external code sync; UI edits are primary, while manual imports/backups alter state when invoked.

Never use "sync" loosely to blur a nightly job with a controller reconciling multiple times per hour.

### 6.3. Three UI Hotfix Scenarios

**Scenario A — UI Save blocked.** File-provisioned dashboard has `allowUiUpdates: false`. Engineers must edit source JSON and deploy. Produces less UI drift, though slower if CI/CD lacks an expedited hotfix path.

**Scenario B — UI Save succeeds yet source stays outdated.** Provider has `allowUiUpdates: true` or an API-managed workflow allows UI edits. Runtime changes while source remains old. Future updates/reconciles can overwrite it. Capture UI diffs into a PR per workflow.

**Scenario C — UI integrates with a Git workflow.** In deployments supporting this, Save or matching actions write changes to a branch/PR. Inspect the commit/PR and merge/sync state; never assume every user can merge or that main source updated instantly.

### 6.4. Sample Auditable Drift Report

```text
Dashboard UID: checkout-health
Grafana instance: grafana-staging
Observed panel: 5xx error ratio
Source reference: dashboards/checkout-health.json at commit abc123
Runtime query: status_code=~"5.." AND environment="production"
Source query: status_code=~"5.." (missing environment)
Difference found: 2026-12-08 10:00 UTC
Likely origin: UI hotfix (to be verified by audit/version history)
Decision: retain filtering and submit source PR
Next deployment: staging first, then production
Validation: check source and runtime match after apply
```

Timestamps, commits, and UIDs above are illustrative, not real events. Record factual evidence rather than guessing when someone changed it.

### 6.5. Drift Happens Outside Dashboard JSON Too

A dashboard can match Git JSON yet display wrong output because:

- Data source UID points to a different backend.
- Visualization plugin version changed.
- Metric names/labels changed after instrumentation updates.
- Folder permissions or RBAC changed.
- Data source tenant/organization is wrong.
- Dashboard variable queries return new options.
- Backend retention, sampling, scrape, or ingestion changed.

These are **runtime dependency drift** or data changes. Do not try fixing every incident by reverting dashboard JSON; pinpoint which layer diverged.

### 6.6. Choosing "Source Wins" vs. "UI Wins" Conditionally

If a PR is reviewed while runtime holds a newer hotfix:

1. Capture both versions before running further applies.
2. Determine why the UI hotfix was made.
3. If the hotfix is valid, bring the patch into source and expedite review per policy.
4. If the hotfix is wrong, roll back runtime via an approved deployment.
5. If evidence is incomplete, pause overwrites and notify the owner/incident commander.

Never blindly enforce "source always wins" mid-incident if it immediately reintroduces a user-facing monitoring bug; conversely, never leave UI hotfixes permanently un-synced from Git.

## 7. Standard Change Workflow for Code-Managed Dashboards

### 7.1. From Request to Commit

A repeatable workflow:

```mermaid
flowchart TD
    A["Dashboard change request"] --> B["Verify UID, owner, source, and environment"]
    B --> C["Test query/visualization in Explore or sandbox"]
    C --> D["Update dashboard JSON / Terraform / CR in source"]
    D --> E["Review diff, queries, data sources, variables, links, and secrets"]
    E --> F["CI checks syntax/schema and policies"]
    F --> G["Deploy to staging"]
    G --> H{"UI readback and data accurate?"}
    H -->|No| I["Fix source and retry"]
    I --> D
    H -->|Yes| J["Approve and deploy to production"]
    J --> K["Verify runtime, record commit/release, and links"]
```

Specific CI steps depend on the team. This workflow is an organizational model, not an automatic feature built into every Grafana setup.

### 7.2. What Must a PR Describe?

A PR modifying a checkout panel should state:

- **Goal:** fix error ratio to measure requests only for the target service and environment.
- **Impact:** dashboard UID, folder, panels, and related links.
- **Before/after:** old query, new query, screenshots, or comparative output.
- **Data:** metric name, label schema, unit, rate window, SLI semantics.
- **Sources:** Prometheus/Loki/Tempo data source UIDs.
- **Testing:** staging results, No data/zero behavior, variable All/multi-value, drilldown links.
- **Rollback:** prior commit/revision and safe apply steps.

Never submit "Update dashboard" alongside a thousand-line unexplained JSON diff.

### 7.3. Reviewing by Change Scope

| Change | Must Verify |
| --- | --- |
| PromQL `rate()` | Counter metric, reset behavior, range interval, label aggregation |
| Histogram `histogram_quantile()` | Bucket aggregation preserving `le`, units, route/service labels |
| LogQL | Stream labels, parsers, tenant, retention, cardinality |
| TraceQL | Resource vs. span attributes, time range, Tempo backend |
| Variables | Name, Include All, multi-value formatting, dependencies |
| Data source UID | Exists in staging/production, matching permissions and target backend? |
| Panel links | Target UID, `from`/`to`, `var-*`, URL encoding |
| Visualization | Units, thresholds, No data, legend, contrast, responsiveness |
| Folder/permissions | Roles, teams, ownership, no unintended data exposure |

Reviews must focus on **data meaning** and access boundaries, not just valid JSON parsing.

### 7.4. Environment-Aware Deployment

One source can serve multiple environments via:

- Stable or carefully parameterized data source UIDs.
- Separate folders/providers/organizations.
- Explicit variables and environment-specific defaults.
- Pipelines targeting staging before production.

If `prometheus-prod` is hardcoded inside a staging dashboard, decide whether that is a bug or intentional. Never let staging dashboards query production without authorization and security review.

### 7.5. Post-Deployment Verification

After deployment:

1. Open the dashboard UID on the right Grafana instance/org.
2. Confirm title, folder, panels, and queries match.
3. Compare source revision against deployed artifacts (using your org's tooling).
4. Test a non-default environment/service selection.
5. Verify time range, PromQL results, thresholds, and No data behavior.
6. Click data links to Loki/Tempo or target dashboards.
7. Test Viewer/Editor permissions per policy.
8. Log results on the PR/release record and notify the owner.

Never declare a deploy PASS simply because CI copied a file. Verify **Grafana is actually serving the new config**.

### 7.6. Rollback

Dashboards-as-code rollback usually means **checking out the last known-good source revision** and redeploying. Watch out for:

- Do not roll back dashboard JSON to queries referencing deleted metrics.
- Data source/plugin versions may have changed, making older JSON partially incompatible.
- Keep UID intact so runbooks and ticket links do not break.
- Run post-rollback checks just like post-deploy checks.
- If rollback drops a valid UI hotfix, record and patch it into source first.

Do not assume rollback means "open UI history and click Restore" in every model; Grafana UI history and Git history can be out of sync.

## 8. Porting a UI Fix Safely Back into Source

### 8.1. When Is This Needed?

An engineer may have prototyped a panel in a sandbox dashboard or, when permitted, hotfixed a dashboard with `allowUiUpdates: true`. To make changes survive future deploys, **turn the fix into a controlled source change**.

This does not mean "copy the entire new JSON and overwrite everything"—that risks clobbering concurrent edits in source.

### 8.2. Collecting Both Versions

Identify:

- **Source copy:** managed JSON/Terraform/CR at its current commit.
- **UI/runtime copy:** current dashboard post-edit, fetched via authorized export/API.
- **Baseline** (if available): revision prior to the UI edit, to separate real edits from automatic schema updates.

If multiple people edited concurrently, comparing source vs. runtime alone will not isolate a single hotfix cleanly.

### 8.3. Exporting from Grafana: Pick the Right Data Shape

Grafana offers several ways to export/share dashboard JSON, alongside legacy/new APIs by version. Some share-oriented exports emit input placeholders or wrapper metadata; file provisioning or Terraform `config_json` may require a different JSON shape.

When extracting config:

1. Record Grafana version and export method.
2. Confirm whether output is a **dashboard model** or an API response envelope.
3. Do not paste `{"dashboard": {...}, "meta": {...}}` envelopes into provider files if that format is rejected.
4. Inspect data source refs, UID, folder, and variables after export.
5. Never commit cookies, API tokens, secrets, or sensitive environment details to the repo.

### 8.4. Take Only Intentional Differences

Example:

```diff
- sum(rate(http_requests_total{service="checkout"}[5m]))
+ sum(rate(http_requests_total{service="checkout",environment="production"}[5m]))
```

Intent: scope the service metric to production. Check whether the rest of the dashboard uses an `environment` variable. If source is designed for multi-environment reuse, a better patch may be:

```promql
sum(
  rate(http_requests_total{
    service="checkout",
    environment=~"${environment:regex}"
  }[$__rate_interval])
)
```

The second query illustrates a Grafana variable; confirm the variable exists and formats properly. Never push a hardcoded production hotfix onto a shared dashboard if it breaks staging.

### 8.5. Avoid Unrelated JSON Changes

UI exports can alter numerous fields due to Grafana version, panel plugins, or JSON key sorting. When reviewing:

- Separate functional edits from schema/migration noise.
- Keep UIDs, panel IDs, and data source mappings unchanged unless explicitly intended.
- Check transformation order; reordering alters output.
- Avoid accidentally deleting annotations, permission configs, or dashboard links.
- Accept only tested changes.

If the diff is too noisy to review, reconstruct the intentional edit atop current source rather than replacing the entire file with an export.

### 8.6. Edit Source → Review → Deploy → Verify Match

Verification flow:

1. Record UID and previous source commit.
2. Patch the right source file in the owned repo.
3. Run CI JSON/schema and query checks.
4. Review and merge per process.
5. Deploy to staging, then production.
6. Read back runtime post-apply and compare against deployed source.
7. Confirm zero drift on critical fields.
8. Only then declare the hotfix integrated into code.

### 8.7. When a UI Hotfix Must Not Be Kept

Sometimes a UI edit must be **discarded**:

- Query exposes another tenant.
- Data source switched from staging to production without approval.
- Alert threshold weakened erroneously.
- Panel deleted, blinding incident detection.

Never blindly copy every UI edit back into Git. Review intent and follow data governance first.

## 9. Identity, Folders, Data Sources, and Resource Lifecycle

### 9.1. Keep Dashboard UID Stable

`uid` identifies the dashboard in Grafana; links commonly use `/d/<uid>/<slug>`. Changing UID causes:

- Runbook, incident ticket, and cross-dashboard links to break.
- Users to see a "new" dashboard instead of an update.
- Provisioning or API imports to create/affect a different resource.

Therefore, renaming a title or layout **does not justify changing UID**. Record the UID in source and check it after every deployment.

### 9.2. Folders and Organizations Define Scope Too

Two Grafana organizations can hold identical UIDs without sharing data or permissions. Likewise, moving a dashboard to a new folder changes inherited permissions. When migrating across environments or folders:

- Check org ID and provider configs.
- Check folder UID, team roles, and permission plans.
- Verify data source UIDs carry the same meaning.
- Check links and bookmarks pointing to the dashboard.

A commit changing a folder can alter **who can view data**, not just navigation paths.

### 9.3. Data Source UID Is Not a URL Endpoint

A panel can reference Prometheus via:

```json
{
  "datasource": {
    "type": "prometheus",
    "uid": "prometheus-prod"
  }
}
```

This is a **fragment** showing a panel's `datasource` field, not a complete dashboard JSON. UID `prometheus-prod` must exist on the Grafana instance and point to the right backend. Display name "Prometheus" may look identical in staging and production while UIDs or endpoints differ.

Loki and Tempo also need matching UIDs/tenants and permissions. Syntactically valid dashboard JSON still shows No data if metric/log/trace sources point to the wrong backend.

### 9.4. Grafana and Plugin Versions

Dashboard JSON may include:

- `schemaVersion` and options from specific visualization plugins.
- Panel types/transformations and field options.
- Query models emitted by data source plugins.

Running JSON on a different Grafana version can trigger migrations or unsupported features. Thus:

1. Record the Grafana/source version used for export.
2. Test import/provisioning on staging matching production's version.
3. Review JSON changes if Grafana auto-migrates schemas.
4. Avoid relying on plugins uninstalled in the target environment.

Never treat "JSON parses" as proof a dashboard renders and queries cleanly.

### 9.5. One-Source-for-Many-Environments Patterns

Two common patterns:

- **Controlled separate source files:** one production dashboard and one staging dashboard with distinct settings.
- **Parameterized template/source:** deployed with per-environment data source/folder UIDs.

In both cases, protect:

- Dashboard UID strategy.
- Data source references.
- Environment/tenant scope.
- Keeping secrets out of dashboard JSON.
- Differences in metric labels and retention.

Never copy a production dashboard straight to staging and forget to fix data source UIDs; staging could accidentally query production.

## 10. Distinguishing Dashboard as Code from Related Resources

### 10.1. Dashboard JSON Does Not Manage the Whole System

A Grafana dashboard can show the right title and panels yet remain broken because dependent resources were not deployed. Distinguish:

| Resource | Where It May Be Managed | Relationship to Dashboard |
| --- | --- | --- |
| Dashboards and panels | JSON files, Terraform, Operator, UI/API | Defines visualizations, queries, variables |
| Data sources | Provisioning YAML, Terraform, Operator, UI/API | Points to Prometheus/Loki/Tempo/backends |
| Folders and access permissions | Grafana RBAC, Terraform/API, or admin policy | Who can view/edit dashboards |
| Grafana Alerting rules | Alert rule provisioning, API, Terraform, or UI | Evaluates conditions and alerts; not created by panel thresholds |
| Contact points / policies | Alerting provisioning/Terraform/UI per env | Who receives alerts and routing rules |
| Library panels | Separate Grafana resource, UI/API, or tooling | Enables panel reuse with separate permissions/sources |
| Plugins | Grafana deployment packaging/management | Supported panel and data source types |
| Prometheus recording rules | Prometheus/ruler config | Pre-computes metrics |
| Loki/Tempo tenants and retention | Backend/gateway/collector | Determines whether logs/traces exist to query |

Do not mark "dashboards-as-code complete" if only JSON files exist while data sources, plugins, and folder permissions are still clicked manually without documentation or management workflows.

### 10.2. Alert Rules Are Not Created by Color Thresholds

In a Grafana panel, a threshold can turn red when error ratio exceeds 2%, yet that **does not automatically create a Grafana Alerting rule**. For formal alerting, create a separate rule resource specifying:

- Query and condition.
- Evaluation interval and pending period.
- NoData/Error handling.
- Rule group, labels, and annotations.
- Contact points and notification routing.
- Appropriate permissions and provisioning lifecycle.

If alert rules are also code-managed, UI edits on rules may be restricted or overwritten under their own provisioning rules. **Never assume a dashboard file provider's `allowUiUpdates` flag governs alert rules.**

### 10.3. Secrets and Credentials Stay Out of Dashboard JSON

Grafana may need credentials to query Prometheus/Loki/Tempo. Never commit:

- API tokens, bearer tokens, basic auth passwords.
- Cloud provider credentials.
- Session cookies.
- URLs containing secrets in query strings.
- Real user data or sensitive trace/log payloads.

In data source provisioning, sensitive fields must use deployment secret mechanisms—such as secret stores, environment injection, or Kubernetes Secrets per policy. Git may store **references** to secrets, never raw secret values.

### 10.4. Dashboard Permissions Differ from Data Source Permissions

A user authorized to view a dashboard might lack permission to query a data source. Conversely, folder permissions are not an absolute security boundary over backend data if a user can query that data source elsewhere.

As-code workflows must review:

1. Folder/dashboard access by team/role.
2. Data source permissions where supported by deployment.
3. Tenant isolation at backend/gateway.
4. Sharing/public access/snapshot policies.
5. Data links from Prometheus to Loki/Tempo.

Never treat UI variables like `tenant` or `environment` as authorization controls; users can modify `var-*` URL parameters. Real permissions must be enforced by the system.

### 10.5. Cross-Signal Links Can Break After Migration

Example dashboard JSON attributes:

```text
Dashboard UID: checkout-health
Prometheus UID: prometheus-prod
Loki UID: loki-prod
Tempo UID: tempo-prod
Data link target dashboard UID: route-detail
Variables: environment, service, route
```

If a data source UID changes in a new Grafana without updating references, metrics may show No data, Trace-to-logs may open the wrong Loki, and dashboard links may 404. At deploy time, verify UIDs and variable names on **both source and destination**.

### 10.6. Dashboard Changes Do Not Change Instrumentation

If Prometheus lacks `http_request_duration_seconds_bucket`, committing a new latency panel will not generate that metric. If Loki logs lack trace IDs, data links from logs to Tempo cannot correlate properly. Dashboards are the **query and visualization layer**, not a substitute for instrumentation/export pipelines.

Before approving a PR, test queries on live data or test fixtures to catch dependencies on nonexistent metrics or labels.

## 11. Scenario: UI Hotfix Succeeds, Then Gets Overwritten by Deploy

### 11.1. Illustrative Context

The Checkout team operates dashboard `checkout-health`. It is file-provisioned from Git and allows UI Save in a lab environment configured with `allowUiUpdates: true`. During an on-call shift:

1. The engineer sees the error ratio panel mixes staging and production, diluting the production error rate.
2. They add `environment="production"` in PromQL via the UI and click Save.
3. The panel shows accurate data and guides incident triage.
4. A later deployment updates JSON files from Git, where the old query still lacks the filter.
5. Grafana reapplies the source file; the UI filter disappears.

This is an intentionally illustrative scenario. Exactly when edits disappear depends on deployment timing and provisioning behavior—do not generalize "reverts every 30 seconds for sure."

### 11.2. Identifying Divergent Versions

| Component | State After UI Hotfix | State in Git |
| --- | --- | --- |
| Dashboard UID | `checkout-health` | `checkout-health` |
| Error ratio panel query | Has `environment="production"` | Missing filter |
| Link from runbook | Unchanged | Unchanged |
| Source revision | Not updated | Old commit |
| UI save permission | Allowed | N/A |
| After file provisioning update | May be replaced by Git query | Applied |

On-call should not blame Grafana for "losing saved data" without checking source files and provisioning rules first.

### 11.3. Resolving per Ownership

1. Capture dashboard UID, Grafana instance, time range, and runtime panel query.
2. Identify the designated provider and owning repo.
3. Diff deployed source JSON against the runtime query.
4. Determine whether the hotfix is semantically valid.
5. If valid, apply the fix to **source JSON**, preferring an `environment` variable over hardcoding for multi-environment dashboards.
6. Open a PR with bug description, query diff, and test output.
7. Deploy to staging, testing production/staging variables, No data, and high-error cases.
8. Deploy to production per process.
9. Confirm runtime and source match; record release/commit.

During an urgent incident, teams may follow an emergency change policy. The essential step is **capturing and reconciling UI hotfixes back to source**, never letting them become hidden runtime-only versions.

### 11.4. Illustrative Parameterized Query

Instead of hardcoding:

```promql
sum(rate(http_requests_total{
  service="checkout",
  environment="production",
  status_code=~"5.."
}[5m]))
```

a multi-environment dashboard can use:

```promql
sum(
  rate(http_requests_total{
    service=~"${service:regex}",
    environment=~"${environment:regex}",
    status_code=~"5.."
  }[$__rate_interval])
)
```

This is the **error numerator**, not a complete error ratio; include a matching denominator over the same population to display a ratio. `service` and `environment` variables must exist and handle multi-value/All interpolation compatibly. Never ship a query to production without verifying labels and units against real metrics.

### 11.5. Why Blind Rollbacks Can Be Dangerous

If on-call patched the UI because a live customer-impacting incident was underway, an automated apply of stale source can break monitoring again before the incident ends. Coordinators must know when an un-synced hotfix is live and decide whether to pause or amend the deployment.

Similarly, if a hotfix accidentally used the wrong tenant, do not copy it into Git just because "it runs." Every fix must be evaluated for data semantics and access permissions.

### 11.6. Handover Record

```text
Incident: Checkout 5xx error ratio mixed environments
Dashboard UID: checkout-health
Owner: Observability team
Runtime hotfix: add environment filter to panel query
Source of truth: dashboard JSON in reviewed repository
Impact if overwritten: production error ratio may be misleading
Source PR: required / linked in incident record
Deployment: staging verified, production pending approval
Rollback plan: return to last known-good source commit
Validation: compare query, service/environment variables and 5xx result
```

This handover template shows a record to fill with real evidence; it does not mean a real PR or deploy occurred.

## 12. Troubleshooting Managed Resources vs. UI Edits

| Symptom | Likely Cause | Verification or Fix |
| --- | --- | --- |
| UI Save blocked with provisioned banner | File provider disallows UI updates | Check `allowUiUpdates` and permissions; edit source |
| UI Save succeeded, then edit vanished | Source reapplied, Terraform/Operator reconciled, or dashboard reimported | Compare Git/file/CR/plan with runtime; check deploy events |
| Commit merged yet dashboard unchanged | Pipeline didn't run, file unmounted, or provider didn't read | Check deployment artifact and file provider status |
| Current dashboard differs from source JSON | UI hotfix, undeployed source, drift, or multiple controllers | Record UID, commit, runtime, and authoritative source |
| Terraform plan wants to replace dashboard after UI edit | Remote drift relative to Terraform config | Review plan carefully; choose retain or revert |
| Operator keeps reverting dashboard | CR reconciles desired spec, or two owners collide | Check CR/controller and eliminate duplicate UID management |
| Importing JSON creates a new dashboard | UID changed/omitted or different target org | Check UID and import semantics before applying |
| Dashboard links break after deploy | UID/folder/host changed or target deleted | Verify stable UIDs and dashboard links |
| Panel shows No data after provisioning | Wrong data source UID, missing metric/labels, tenant/permissions | Open Explore; check data source UID and query |
| Panel shows unknown plugin error | Plugin type uninstalled or version incompatible | Check plugin compatibility/deployment |
| Dashboard in Git yet never deployed | Repo is backup-only, no pipeline, or wrong path | Confirm ownership and actual sync mechanism |
| Provider config valid yet dashboard missing | Invalid JSON, wrong mount path, read permissions, wrong org/folder | Check logs, provider path, JSON, and org |
| Dashboard deleted when file removed | `disableDeletion` and file provisioning lifecycle | Check deletion policy; restore source per workflow |
| UI Save works despite team calling it "managed" | Terraform/API/Operator workflows still allow UI edits | Inspect controller/config; do not guess from Save button |
| UI reports missing permission without provisioning | Folder/dashboard permissions or RBAC | Check roles and owner; do not bypass governance |
| Query fixed yet alerts still fire on old threshold | Alert rules managed independently | Review alert rules and recording rules; distinct from panel thresholds |
| Production queries staging data source | Wrong UID mapping during promotion | Review data source UIDs and backend URLs per environment |
| Huge JSON diff after export | Schema migration, metadata shifts, or field reordering | Isolate functional diff; avoid blind whole-file replacement |
| Sandbox UI panel missing in production | Source/PR not updated or not deployed | Port diff into source and verify pipeline |
| Changing URL variable leaves source JSON unchanged | Browser session selection only; definition not saved | Distinguish session state from dashboard definition |
| Folder permissions wider than expected | Moved folders, orgs, or ACL changed post-deploy | Audit RBAC/data source policies |
| Retention expired causing empty panels | Backend data lifecycle, not JSON drift | Check time range, retention, and ingestion |

### 12.1. 10-Step Diagnostic Order

1. **Right target:** Grafana instance, org, dashboard UID/folder?
2. **Right state:** changed variable/time picker only, or Saved panel/dashboard?
3. **Right owner:** Git files, Terraform, Operator, Git workflow, API automation, or UI?
4. **Right source:** source path/revision and pipeline/deployment target?
5. **Right permissions:** UI Save blocked by provisioning or by RBAC?
6. **Right runtime state:** live queries, JSON, data source refs, and variables?
7. **Right timing:** did any sync/apply/deploy occur after the hotfix?
8. **Right data:** Prometheus/Loki/Tempo labels, tenants, and retention?
9. **Right action:** capture valid hotfix to source or roll back per policy?
10. **Right verification:** post-deploy runtime readback and ticket/PR update?

Avoid editing multiple sources simultaneously—such as tweaking the UI, patching JSON inside a container, and modifying Terraform at the same time—because you lose visibility into which change took effect.

### 12.2. Four Failure Classes to Report Separately

- **Write failure:** UI write denied or provider blocks saving.
- **Deploy failure:** Git/source changed yet artifacts never reached Grafana.
- **Reconciliation conflict:** multiple sources trying to manage the same resource.
- **Data failure:** dashboard matches source yet data source/queries return no data.

Each failure class has a different owner and fix. Never report "Grafana is broken" without pinpointing the layer.

### 12.3. Prioritize Reviewing User-Impacting Changes

A diff changing only panel coordinates typically carries lower risk than changing:

- Error ratio definitions.
- SLO/alert thresholds.
- Data sources/tenants.
- Recording rule/PromQL time ranges.
- Folder permissions or external sharing.
- Links from metrics to logs/traces.

Review these fields carefully even inside a JSON file with thousands of layout/style diff lines.

## 13. Test Matrix and Acceptance Criteria

### 13.1. Do Not Test Merely by Seeing the Dashboard Open

A dashboard can:

- Create successfully yet show no metrics.
- Run queries cleanly while querying the wrong environment.
- Show an accurate error ratio while missing alerts or proper No data behavior.
- Restore variables properly while linking to the wrong Tempo tenant.
- Update in staging while production still serves the old version.
- Succeed on UI Save while source files remain unchanged.

Therefore, verify **both sides**: runtime configuration **and** desired source.

### 13.2. State Matrix to Test

| Case | Action | Expectation |
| --- | --- | --- |
| File-provisioned `allowUiUpdates=false` | Attempt UI Save in lab | No persistent UI update outside provisioning workflow |
| File-provisioned `allowUiUpdates=true` | Save in UI, then compare source | UI/runtime updates; source file does not auto-update |
| Source file updated | Deploy/mount reviewed JSON | Grafana displays new dashboard revision |
| Source file deleted | Check `disableDeletion` policy | Deletion/retention matches config |
| Terraform-managed | Edit UI in sandbox, then run authorized `plan` | Drift detected and planned change reviewed |
| Operator-managed | Compare CR spec vs. runtime | Authoritative controller/source identified |
| Stable UID | Update title/layout | Runbook/data links still open the same dashboard |
| Data source mapping | Promote staging → production | UID/backend mapped properly; no cross-tenant querying |
| Variable change | Pick `service`/`environment`/All | Panel queries and links preserve scope |
| Metrics/Logs/Traces | Open Explore | Data sources/queries return authorized data |
| Query returns No data | Stop mock metric or pick empty range | Not falsely shown as Healthy/0 |
| Un-synced UI hotfix | Trigger controlled reconciliation in lab | Overwrite risk observed and diff captured |
| Rollback | Redeploy previous source revision | Runtime reverts cleanly; UID and permissions intact |
| Unauthorized user | Test with authorized test account | Access denied appropriately; no data leak |

Never edit production or trigger reconciliations just to "test" without change approval. Use an authorized sandbox or simulate steps.

### 13.3. Four Pieces of Evidence to Consider an As-Code Change Complete

1. **Source:** commit/PR or revision contains the reviewed change.
2. **Deployment:** job/reconcile/apply reports success in the target environment.
3. **Runtime:** UI/API readback shows updated dashboard UID/panels/queries.
4. **Data behavior:** queries, variables, links, data sources, and permissions operate accurately.

Missing any one of these four means you cannot declare "the dashboard change is live in production and safe."

### 13.4. Also Verify What Did Not Change

When updating panel query A, also verify:

- Panel B was not deleted.
- Dashboard UID stayed unchanged.
- User variable defaults were not unintentionally reset.
- Runbook links still work.
- Folder/team permissions did not widen.
- Separate alert rules or recording rules are not mistakenly assumed updated alongside the dashboard.

Negative checks catch unintended side effects from broad JSON exports.

### 13.5. Operational Quality Criteria

A code-managed dashboard meets quality standards when:

- Owner and source of truth are unambiguous.
- Every production change has a review and rollback channel.
- Source/version can be cross-checked against runtime post-deploy.
- No two uncoordinated controllers manage the same UID.
- Dependencies like data source UIDs/permissions are explicitly governed.
- Zero secrets exist in JSON/repos.
- On-call knows whether to **edit UI**, **make a sandbox copy**, or **open a PR** for each dashboard type.
- Authorized incident hotfixes are captured into source or rolled back cleanly with records.

## 14. Lab: Distinguishing Managed Resources from UI Edits

### 14.1. Prerequisites, Scope, and Expected Outcomes

Run this lab only on an editable **Grafana sandbox/dev** environment. Use two dashboards or two setups prepared by your instructor:

- **Dashboard A:** UI-managed, named `Checkout UI Lab`.
- **Dashboard B:** file-provisioned or Terraform/Operator-managed, named `Checkout Managed Lab`.

Requirements: a lab folder, a Prometheus or test data source, view access, and edit access on A. For B, learners need the path to the **lab-provided** source file or artifact; do not access out-of-scope repos. If no live provider/controller exists, use the lesson's JSON/YAML examples and mark unexecuted runtime steps **SIMULATED/NOT_VERIFIED**.

Expected outcomes:

- Identify which dashboard uses Grafana UI/DB as source of truth vs. code.
- Distinguish Edit/Save rights from surviving future deployments.
- Perform a UI change on A and a source-driven change on B.
- Understand `allowUiUpdates` and drift risks on B.
- Record UIDs, data sources, revisions, and test results.
- Never touch production or real secrets.

### Part A — Inspect Context

1. Record Grafana version and sandbox organization.
2. Record both dashboard titles and UIDs.
3. Record folder and owner of A and B.
4. Determine A's source of truth from lab setup.
5. Determine B's source of truth: file provisioning, Terraform, Operator, or another workflow.
6. Identify where B's source is version-controlled and who reviews it.
7. Record data source UIDs used by panels in A and B.
8. Confirm only test metrics/labels are used—no real credentials or customer data.

### Part B — Direct Edits on UI-Managed Dashboard A

9. Open A and record panel title and current metric/query.
10. Click Edit on an authorized panel.
11. Change display name or panel description per lab instructions.
12. If allowed, update the test environment query filter and explain its meaning.
13. Confirm unit and No data behavior.
14. Click Save in the UI.
15. Reopen the dashboard or refresh the page and verify the edit persists.
16. Record version/backup/history details and conclude A persists primarily via UI.

### Part C — Observe Managed Dashboard B

17. Open B and record UID, title, folder, and data source UID.
18. Check for managed/provisioned indicators in the UI or lab metadata.
19. Identify the provider/controller or deployment tool managing B.
20. If file-provisioned, record `allowUiUpdates` and `disableDeletion` from the provided config.
21. Only within the authorized lab, enter Edit mode to observe Save behavior; **make no production changes**.
22. If UI Save is blocked, record the message and explain why source must be edited instead.
23. If UI Save is permitted, explicitly note **this does not prove the JSON/Git file updated**.
24. Compare runtime panels/queries against the provided source; note any drift differences.

### Part D — Apply a Change Through Source

25. In lab source for B, pick a small scoped change: panel title, description, or test query filter.
26. Record before/after diff and change rationale.
27. Confirm JSON/YAML/HCL or CR matches B's tooling.
28. Confirm UID stays unchanged and no secrets exist in source.
29. Confirm data source references and variables remain valid.
30. Submit a lab PR/review or record a controlled revision per instructions.
31. Run deployment/reconcile in sandbox per granted permissions and process; if no runtime exists, mark NOT_VERIFIED.
32. Reopen B and verify runtime reflects the new source revision.

### Part E — Safe Drift Exercise

33. Use simulated data or an authorized UI Save on sandbox B to create a minor divergence from source.
34. Record which exact field differs between source and runtime.
35. If the provider allows, **only inside sandbox**, run a controlled deploy/reconcile and observe what happens after apply.
36. If running reconcile is not allowed, explain the **expected outcome per model** and mark NOT_VERIFIED rather than PASS.
37. Analyze whether to keep the UI edit or restore source based on operational intent.
38. Practice porting a valid UI change back into source via a lab diff/PR.

### Part F — Verify Data Behavior and Handover

39. Change `service`/`environment` variables and verify panel queries remain accurate.
40. Open Prometheus Explore or test data source and verify metrics/queries.
41. If Loki/Tempo exist in lab, test data links and verify data source UIDs/tenants; otherwise mark NOT_VERIFIED.
42. Test No data/null/zero or alternate time ranges so broken queries are not masked by normal colors.
43. Document a rollback plan to the known-good source revision and post-rollback UID/permission checks (execution outside sandbox optional).
44. Complete the result sheet, note blockers, and hand over to the owner/lab reviewer.

### 14.2. Result Sheet

| Item | Recorded Result |
| --- | --- |
| Grafana version / organization | … |
| Dashboard A UID / owner | … |
| Dashboard B UID / owner | … |
| A source of truth | UI / DB / other |
| B source of truth | File / Terraform / Operator / Git / other |
| B provider/controller | … |
| Source revision/commit | … |
| B `allowUiUpdates` if file-provisioned | true / false / N/A |
| B `disableDeletion` if file-provisioned | true / false / N/A |
| UI Save A | PASS / FAIL |
| UI Save B behavior documented | PASS / FAIL / NOT_VERIFIED |
| Source patch B | PASS / FAIL |
| Review / deployment | PASS / FAIL / NOT_VERIFIED |
| Runtime readback B | PASS / FAIL / NOT_VERIFIED |
| Drift case explained | PASS / FAIL |
| UI hotfix capture into source | PASS / FAIL / NOT_APPLICABLE |
| UID/data source/variables verified | PASS / FAIL |
| Query/data behavior verified | PASS / FAIL / NOT_VERIFIED |
| Rollback plan | PASS / FAIL |
| Secrets and permissions review | PASS / FAIL |
| Final result | PASS / FAIL / NOT_VERIFIED |

**Passing criteria:** learners identify the correct owner and source of truth for both dashboards; explain both blocked UI Save and permitted UI Save without source updates; perform a reviewed/source-driven change and verify runtime; distinguish drift from data source errors; and provide a rollback plan. Where environment or permissions are unavailable to run real deploys, mark **NOT_VERIFIED** rather than pretending execution.

## 15. Self-Check Questions

**1. How does source of truth differ from runtime state?**  
Source of truth is where the team defines desired configuration and formal change control. Runtime state is what Grafana actually executes. They can diverge during drift or incomplete deploys.

**2. If a dashboard has a JSON file in Git, is it definitely code-managed?**  
No. It could be an old backup/export. There must be ownership and a review/deploy/sync mechanism treating that file as desired state.

**3. Is switching the time picker from Last 6 hours to Last 15 minutes a dashboard JSON change?**  
No. That is typically browser view state shareable via URL without modifying the persisted dashboard definition.

**4. How does editing PromQL and saving a panel differ from picking a variable?**  
Editing a query changes the dashboard/panel definition; picking a variable usually only filters the current viewing session. For code-managed dashboards, query edits belong in the managed source.

**5. What does `allowUiUpdates: false` mean in file provisioning?**  
Grafana prevents saving UI edits on provisioned dashboards under standard behavior; persistent changes must go through source files/provisioning.

**6. Does `allowUiUpdates: true` automatically write UI edits back to the JSON file?**  
No. It permits saving into Grafana DB without syncing back to disk. A later provisioning update can overwrite the UI version.

**7. Does `disableDeletion: true` make UI edits persistent?**  
No. It mainly controls deletion behavior when source files vanish, not syncing UI changes back to Git.

**8. Why shouldn't you claim every UI edit reverts after 30 seconds?**  
Because apply intervals and conditions differ across file provisioning, Terraform, Operator, and Git workflows. Observe actual deployment/reconcile timing.

**9. Does Terraform automatically detect and revert drift immediately?**  
No. Detection and remediation depend on `plan`/`apply`, automation schedules, state, provider behavior, and lifecycle settings.

**10. How does Grafana Operator differ from Terraform in managing runtime?**  
Operator is a controller running continuous reconciliation against custom resources; Terraform typically applies changes when `plan`/`apply` runs per workflow.

**11. If UI Save is blocked, can you immediately conclude it is due to provisioning?**  
No. Folder/dashboard permissions or RBAC can also block Save. Check warnings, owner, providers, and roles.

**12. If UI Save succeeds, can you conclude Git was updated?**  
No. Only if an active Git-integrated workflow actually creates/merges/syncs the change or source is explicitly updated and verified.

**13. What is drift and how should it be handled?**  
Drift is divergence between source and runtime. Capture both versions, determine why it happened, then either port a valid hotfix into source or roll back runtime—never overwrite blindly.

**14. Why does dashboard UID matter when updating via code?**  
It is the stable identifier for dashboards and links. Changing UID accidentally can create duplicate dashboards or break runbook/ticket links.

**15. Why must data source UIDs be reviewed when promoting staging → production?**  
With wrong UID mappings, production dashboards can query staging backends or vice versa, even when JSON parses and panels render cleanly.

**16. Why are color thresholds on a panel not equivalent to code-managed alert rules?**  
Panel thresholds are visual styling. Alert rules are independent evaluation/notification resources with separate lifecycles and provisioning.

**17. When exporting a UI hotfix, why shouldn't you immediately overwrite the entire JSON source?**  
UI exports can introduce schema migrations, metadata noise, and overwrite concurrent source edits. Review diffs, keep UIDs/data sources/links intact, and port only intentional changes.

**18. Is "green CI" enough to prove a dashboard updated in production?**  
No. Confirm the file/artifact deployed, Grafana runtime loaded it, queries/data sources work, and permissions/links hold.

**19. A dashboard matches source yet shows No data; what should you check?**  
Check data source UID/backend, tenant, metric/label schema, scrapes, retention, time range, and permissions. Do not treat every No data as JSON drift.

**20. During an incident requiring a quick fix on a managed dashboard, what is the best action?**  
Verify owner/source and emergency-change policy; if allowed, test/apply the hotfix safely, record the runtime diff, and either port it through source/review/deploy or roll back. Never treat UI Save as the final step.

### 15.1. Short Decision Exercise

Read each scenario and state where to make the edit:

| Scenario | Recommended Action |
| --- | --- |
| Only want to view checkout over the last 15 minutes | Adjust time picker/variable or share link; no source edit needed |
| Lab UI-managed dashboard needs a legend tweak | Edit → Save; record review/backup per policy |
| Production file-provisioned dashboard needs a label matcher fix | Edit JSON source, review, and deploy |
| Terraform-managed dashboard was edited in UI by a user | Inspect drift/plan; decide whether to adopt into config or revert |
| Operator-managed dashboard keeps reverting | Check custom resource and controller ownership |
| New Grafana lacks Tempo data source | Provision/configure Tempo with proper access, not just panel colors |
| Worthwhile UI hotfix while Git still holds old version | Export/diff, open source PR, apply, and read back |
| Dashboard gets metrics yet Loki→Tempo link returns 404 | Check target UID/Trace ID/retention/tenant and data link config |

If the answer to every scenario is "edit the UI because it's fastest," you have not yet separated ownership from configuration lifecycle.

## 16. References and Version Caveats

Official sources for verifying behavior in your environment:

1. [Grafana — Provision dashboards and data sources](https://grafana.com/docs/grafana/latest/administration/provisioning/): file provisioning, provider fields like `allowUiUpdates`, `disableDeletion`, and update intervals.
2. [Grafana — Dashboards](https://grafana.com/docs/grafana/latest/dashboards/): creating, managing, and editing dashboards, import/export, and related permissions.
3. [Grafana — Dashboard JSON model](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/view-dashboard-json-model/): data structures, UIDs, panels, and JSON fields.
4. [Grafana — Manage dashboard permissions](https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/): folder/dashboard roles and view/edit rights.
5. [Grafana — Configure data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/): preserving time/variables on drill-down, and risks of changing UIDs or names.
6. [Grafana — Provision alerting resources](https://grafana.com/docs/grafana/latest/alerting/set-up/provision-alerting-resources/): alert rules/contact points/policies lifecycle separate from dashboards.
7. [Terraform Registry — Grafana dashboard resource](https://registry.terraform.io/providers/grafana/grafana/latest/docs/resources/dashboard): `grafana_dashboard`, `config_json`, and Terraform management.
8. [Grafana Operator documentation](https://grafana.github.io/grafana-operator/): dashboards as Kubernetes resources and reconciliation loops.
9. [Grafana — Observability as Code](https://grafana.com/docs/grafana/latest/as-code/observability-as-code/): code-managed observability workflows and edition/version notes.
10. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): metric/label scope for semantically reviewing dashboard queries.
11. [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/): verifying queries/log stream labels post-deploy.
12. [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/): verifying span/resource attribute filters and trace links.

**Applicability caveat:** `/latest/` documentation URLs may describe newer Grafana versions than deployed in your enterprise. UI buttons, API payloads, Git Sync, Terraform provider, Operator CRDs, and file provisioning vary across versions, editions, permissions, and deployment setups. Consult docs matching your exact version and test in staging/sandbox before applying to production. YAML/JSON files, queries, UIDs, commits, and paths in this lesson are **illustrative examples**, not verified outputs from a learner's live environment.

## Key Takeaways

**Code and UI do not always hold equal authority.** UI-managed dashboards normally persist changes inside Grafana; code-managed dashboards keep their source of truth in JSON/Git, Terraform, Kubernetes CRs, or matching workflows. In file provisioning, `allowUiUpdates: false` conventionally blocks UI Save; `allowUiUpdates: true` allows Save yet **does not write back to source files**, meaning provisioning updates can overwrite it. Terraform and Operator also have distinct drift detection/reconciliation mechanics that do not run on the same cadence. Before editing a panel, verify **owner, source, permissions, deploy mechanism, and rollback**; use the UI to prototype when permitted, bring valid edits back into source, review, deploy, and **read back runtime state**. Keep UIDs, data sources, variables, links, and permissions accurate—and never treat a successful Save button as proof that configuration is durably governed.
