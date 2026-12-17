# Tracking Change History and Restoring Versions When Needed

## 1. Objective: Dashboards Are Operational Tools That Need a Way Back

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources; using **Explore, panels, variables, transformations, signal correlation links, permissions, and provisioning** to analyze system incidents. Within the **Dashboard Reuse** chapter, this lesson focuses on **tracking dashboard change history, understanding the impact of each edit, and restoring an appropriate version when needed**.

A dashboard may be actively used on call to monitor `checkout`. After someone edits PromQL, changes the `environment` variable, modifies the p95 unit, or adds a transformation, charts suddenly show No data or alert wrong status. Without knowing **who saved which version, what changed, and where the authoritative configuration lives**, restoring can cause even further disruption.

Restoring is not simply clicking a Restore button. Responders must:
- Determine whether the failure stems from a **dashboard change** or from **datasources/telemetry**.
- Determine whether the dashboard is edited directly in the UI or **provisioned from files/Git**.
- Locate **the latest known-good version**, inspect the diff, and record the rollback rationale.
- Protect valid changes introduced afterward.
- Restore the right object, under the right permissions, in the right environment.
- Verify panel queries, variables, data links, permissions, and Loki/Tempo links after restoration.
- Record evidence and a roll-forward/roll-back path in case the restored version also has issues.

After this lesson, you can:
1. Distinguish **dashboard version history**, JSON backup/export, Git history, and audit logs.
2. Read revision metadata, compare operationally meaningful changes, and choose a restoration point.
3. Restore dashboards via the Grafana UI when history is supported and authorized.
4. Handle dashboards using **file provisioning or GitOps** where the UI is not the source of truth.
5. Keep **dashboard UID, datasource UIDs, variables, links, and panel identities** stable during reuse or rollback.
6. Assess impact and run regression checks after restoration.
7. Execute a controlled rollback workflow during an incident without losing audit trails.

> **Scope:** Button names/paths for Versions, History, Compare, Restore, Save, and Provisioning can vary by Grafana version, user permissions, and dashboard governance model. Verify in your live deployed version. For instance, never assume Grafana can automatically roll back Prometheus/Loki/Tempo backends, alert rules, or historical telemetry data.

## 2. Four Easily Confused Types of “History”

| Mechanism | What Does It Record? | Primary Purpose | What Does It Not Guarantee? |
| --- | --- | --- | --- |
| **Dashboard version history in Grafana** | Saved dashboard content revisions per Grafana's mechanism | Compare, inspect, and restore a dashboard revision | Does not back up whole datasources or systems |
| **Export dashboard JSON** | A snapshot of dashboard definition at export time | Portability, backup, or config review | Does not self-contain all datasources, plugins, secrets, and permissions |
| **Git history of dashboard-as-code** | Commits, diffs, reviews, tags of JSON/provisioning files | Source of truth, change audit, CI/CD rollback | Does not prove runtime currently reflects it |
| **Audit/activity logs** | User/system actions when supported by edition/features | Investigate who did what and when | Does not necessarily hold full JSON to restore |

A dashboard image snapshot, a shared state link, or a log reading “user edited dashboard” **does not equal** a complete restorable configuration.

**Rule:** If a dashboard is managed in Grafana DB, UI version history is usually the starting point; if provisioned from Git/files, **the repository and deployment pipeline** are usually what must be edited/rolled back. In both cases, check backups and data scope before acting.

## 3. What Identifiers and Components Does a Dashboard Have?

Before restoring, distinguish:

| Property / Component | Role | Why It Matters During Restoration |
| --- | --- | --- |
| **Dashboard UID** | Stable identifier to open dashboard via URL/API in org | Must be preserved so existing links keep working |
| **Dashboard ID** | Numeric internal identifier in one Grafana instance, may differ across envs | Never use as a portable key across dev/prod |
| **Version/revision** | Revision number of saved dashboard per Grafana mechanism | Used to compare edits |
| **Title** | Display name | Can change while UID stays fixed |
| **Folder** | Management location affecting permissions | Check separately; do not assume content restore resets all permissions |
| **Panel ID** | Identifier of a panel within a dashboard | Ties to panel links and references |
| **Datasource UID** | Reference to Prometheus/Loki/Tempo datasource | Cross-env mismatches cause panels to miss datasources |
| **Variables** | `service`/`environment`/`region`/`instance` scope | Wrong defaults or query variables easily cause No data |
| **Transformations/overrides** | How fields are joined, renamed, computed, formatted | Can make numbers look wrong even when query is right |
| **Data links/annotations** | Navigation and event markers | Restoring an old version may alter link/annotation config |

Condensed JSON structure example, **strictly to explain metadata**, not a complete dashboard file:

```json
{
  "uid": "checkout-observability",
  "title": "Checkout · Service Overview",
  "version": 18,
  "schemaVersion": 41,
  "tags": ["checkout", "observability"],
  "panels": [
    {
      "id": 1,
      "title": "HTTP 5xx ratio",
      "type": "timeseries",
      "datasource": {"type": "prometheus", "uid": "prom-prod"},
      "targets": []
    }
  ]
}
```

`version` is revision metadata, whereas `schemaVersion` typically represents the dashboard JSON schema version—**not** “the 41st good dashboard version”. Values in the JSON above are illustrative; actual `version`/`schemaVersion` are determined by Grafana and configuration.

### 3.1. Dashboard Content Differs from Dashboard Instance

The same JSON imported into two Grafana instances can have:
- Different Dashboard IDs.
- Different folders or permissions.
- Different Datasource UIDs.
- Different plugin versions and features.
- Different variable/query results due to differing data schemas.

Thus, a syntactically successful JSON rollback **does not guarantee** the dashboard behaves identically to the original environment.

## 4. When Does a Dashboard Create a Revision?

In direct UI editing workflows, changes usually become a referenceable revision only once **Saved** per Grafana's mechanism:
1. Open the dashboard in view mode.
2. Switch to edit and alter a panel, query, variable, link, or layout.
3. Preview the result.
4. Click Save dashboard / save changes if authorized.
5. Grafana saves the dashboard and may record a new version in history as supported.

Opening a dashboard, changing the time picker, selecting a variable during investigation, zooming a graph, or adjusting viewing windows usually **does not** always create a new revision. Temporary viewer session state differs from saved dashboard content. Only if a user **saves variable defaults or time range** into the dashboard does it become a content change with a revision.

Do not conclude from “I see the panel changed” that the server saved it permanently. Reload in a test session and verify History/version or saved state.

## 5. Change Management Workflow: From Proposal to Rollback

```mermaid
flowchart TD
    A["Propose dashboard edit"] --> B["Record baseline: UID, version, goal"]
    B --> C["Edit on copy/dev if possible"]
    C --> D["Test queries, variables, links, units"]
    D --> E{"Where is source of truth?"}
    E -->|Grafana-managed| F["Save with change description"]
    E -->|Git/file provisioned| G["Commit, review, deploy Git/file source"]
    F --> H["Monitor panels and feedback"]
    G --> H
    H --> I{"Regression?"}
    I -->|No| J["Keep new version, log outcome"]
    I -->|Yes| K["Compare revisions and assess impact"]
    K --> L["Restore at the right source"]
    L --> M["Reload, verify, and log incident"]
```

Dashboards used in incident operations require change management like any decision-support tool: **who changed what, why, what was tested, and how to revert**. The more teams reuse a structure, the higher the chance a small edit causes widespread impact.

## 6. Identify Grafana-Managed vs. Provisioned Before Restoring

This step is mandatory in practice.

### 6.1. Grafana-Managed Dashboard

Dashboards created/edited and saved inside Grafana via UI/API under granted permissions. For dashboards with supported version history, **Dashboard history / Versions** may let you view revisions and restore an older copy.

### 6.2. File-Provisioned Dashboard

Dashboards loaded by Grafana from files per provisioning config. Effective content can resync whenever Grafana detects file changes or reloads/restarts, depending on settings.

If provisioning sets `allowUiUpdates: false`, the UI may disallow saving edits to that dashboard. If `allowUiUpdates: true`, the UI may allow temporary saves to the database, **yet those edits are not written back to source files** and can be replaced on the next provisioning update.

Therefore, “I clicked Restore in the UI and the panel looks fine” is insufficient if files/Git still hold the broken config. Update the **provisioning source** and verify runtime after reconciliation.

### 6.3. Dashboards Managed by GitOps/Automation

A repository, CI/CD, Terraform, or operator may manage dashboards. In that case:
- Repository/configuration state is likely the authoritative source.
- Manual UI edits risk being overwritten by pipelines.
- Rollback requires reverting a commit/tag or rolling back a release, then redeploying to the right environment.
- Verify the **actual deployed version**, not just Git HEAD.

Never assume all dashboards in Grafana share the same management mechanism. If unsure what manages a dashboard, ask the owner or check authorized governance docs; never test restoring in production just to find out.

## 7. Locating Version History in the Grafana UI

For dashboards supporting history viewing:
1. Open the exact dashboard via verified URL/UID or folder.
2. Record title, UID, folder, environment, and current version if shown by the UI.
3. Open Dashboard Settings / dashboard menu / **Versions, Version history, or History** per your deployed version.
4. Inspect the revision list: timestamps, editors, and save notes if present.
5. Select the revision to inspect; read metadata and UI-shown changes.
6. Use compare/diff if available, or export available revisions and diff with an approved tool.
7. **Do not click Restore** until source of truth, scope, and revert path are confirmed.

Never claim a single button label or menu path applies to every version. Permissions, editions, and plugins can hide or restrict History.

### 7.1. If History UI Is Unavailable

Possible reasons:
- Insufficient permissions to view dashboard/version history.
- Dashboard is provisioned or managed outside the UI.
- Deployment/version does not retain history for that dashboard.
- Revision is too old and pruned from retained history.
- You opened a copy with a different UID rather than the original dashboard.
- Grafana backend connectivity or organization permissions are restricted.

Do not equate “no History” with “no rollback path”. Check backups, exports, and Git history per organizational procedure; nor should you assume Git history has everything if the dashboard was previously UI-edited.

## 8. Reading Revision Metadata: Time, Author, Description

A revision list becomes operationally useful when you know:

| Metadata | Question to Answer |
| --- | --- |
| **Revision/version number** | Is this before or after the bug appeared? |
| **Timestamp** | Does it align with when the dashboard broke? Which timezone? |
| **Author/editor** | Who performed the edit? Can we verify intent with them? |
| **Save message** | What was the edit supposed to do; was it incident-related? |
| **Diff/content** | Where do queries/variables/units/panel links actually differ? |
| **Deployment reference** | Which commit/release pushed the change to runtime? |
| **Current runtime** | Is the version on-call is viewing actually that revision? |

Timestamps and descriptions are only **correlational evidence**. A dashboard breaking right after 14:10 does not prove a 14:08 revision caused it; the datasource may have stopped ingesting at the same moment. Compare exact queries, results, and diffs.

Example good change note:

```text
2026-12-08 14:08 +07:00
Dashboard UID: checkout-observability
Change: HTTP 5xx ratio - from total ratio to per-service ratio
Reason: separate error sources between checkout and payment
Checks: request numerator/denominator; 15m and 6h; prod/staging
Rollback plan: revision 17 if panels report anomalous figures
Approver: dashboard owner / on-call lead
```

This is a logging template, not a promise that the UI saves all these fields automatically. If Grafana only supports brief Save messages, store detailed evidence in tickets/PRs per team workflow.

## 9. Comparing Revisions: Prioritize Diffs Affecting Metric Interpretation

Not all changes carry equal weight. Resizing a panel is less risky than altering a PromQL error ratio, though a layout shift could hide a critical banner.

| Changed Component | Operational Risk | Verification Needed |
| --- | --- | --- |
| **Query/PromQL/LogQL/TraceQL** | Alters numerator, denominator, scope, or unit | Run old/new in Explore over same window |
| **Datasource UID** | Points to wrong prod/staging or missing datasource | Verify datasource/tenant/permissions |
| **Dashboard variables** | Different defaults/filters cause No data or widen scope | Test single, multi, All, regex interpolation |
| **Transformations** | Join/group/Reduce alters grain or double-counts | Inspect Data before/after |
| **Field units/thresholds** | Swaps seconds/ms or percent 0–1/0–100 | Check raw values and overrides |
| **Legend/alias** | Series collide on name, hiding service labels | Check output labels, legend collisions |
| **Panel visibility/layout** | Critical panel missing on shift | Test view on standard screen |
| **Data links** | Opens wrong Loki/Tempo dashboard, drops time context | Click-test against real datasource |
| **Time range/refresh** | Masks spikes or overloads queries | Compare windows and source freshness |
| **Folder/permissions** | Viewers lose access to dashboard | Check permissions separately from content rollback |

When diffing JSON, do not count only changed lines. Changing a matcher from `environment="prod"` to `environment=~".*"` pulls non-prod data in a one-line diff. Conversely, reordered fields, JSON formatting, or `schemaVersion` bumps create huge diffs without altering panel meaning.

## 10. Choosing a Restoration Version: “Most Recent” Is Not Always “Right”

Suppose a dashboard's history is:

| Revision | Hypothetical State | Change |
| --- | --- | --- |
| 21 | Active, broken | Replaced label `http_status` with wrong schema `status_code` |
| 20 | Valid improvement | Added DB pool panel and fixed data link |
| 19 | Stable | Fixed p95 threshold to match unit |
| 18 | Older | Lacks DB pool panel |
| 17 | Oldest in example | Prior to variable standardization |

If revision 21's bug is solely a query matcher, **rolling the entire dashboard back to revision 18** wipes out improvements from 19 and 20. Options:
- Fix just that panel query and save a new revision.
- Restore revision 20 if verified good and subsequent edits need not stay.
- If rolling back further, document valid changes to re-apply via workflow.

**Version rollback does not replace diff analysis.** The goal is removing the fault with minimal collateral loss, not necessarily jumping back to the oldest copy.

### 10.1. Considerations During an Incident

During a P1, restoration speed matters. Still:
- Record current revision and rollback reason.
- Confirm the target version does not contain other known bugs.
- Coordinate with anyone currently editing the dashboard to prevent overlapping edits.
- If multiple on-call responders have the dashboard open, announce impact and restore timing.
- Have a roll-forward plan if the old version no longer fits current datasources.

## 11. Before Restoring: Record Baseline and Preserve Evidence

A safe rollback begins with a “checkpoint”:

1. Confirm dashboard UID, title, folder, and environment.
2. Record current revision and intended target revision.
3. Open the diff and summarize panels/variables that will change.
4. If authorized, **export current dashboard JSON** or save the config to managed backup.
5. Record ticket/incident link and reason for change.
6. Check whether others are actively working on the dashboard.
7. Confirm source type: UI-managed, file provisioning, GitOps, Terraform/operator.
8. Check Viewer/Editor/Admin and folder permissions.
9. Define post-restore tests: 5xx ratio, p95, RPS, `prod` variable, Loki/Tempo links.
10. Prepare a rollback of the rollback in case the restored version fails.

Exporting JSON prior to restore is not mandatory in every workflow, yet it is a smart safeguard to preserve current state when history is truncated or deep content comparison is needed. Protect exported files as they may contain queries, internal URLs, or topology info; never share outside authorized locations.

## 12. Restoring via Grafana UI: A Controlled Procedure

Use when the dashboard is managed by Grafana and the UI offers restoration.

### Step 1 — Verify Exact Dashboard

Open the dashboard from a verified UID/link. Check folder, title, datasource, and environment. Never restore a “similar-looking” dashboard in another folder just because names match.

### Step 2 — Locate Good Revision

Open History/Versions, identify the pre-fault revision, read the diff, and check changes in subsequent versions. Pay special attention to queries, variables, datasource UIDs, units, and links.

### Step 3 — Capture Baseline

Record current revision, timestamp, operator, and symptoms. Export JSON/copy if permitted. Notify stakeholders commensurate with impact.

### Step 4 — Execute UI Restore

Select the target revision and invoke Restore/Revert. Read confirmation prompts regarding change scope carefully. If the UI requires an extra save/confirm step, complete it per workflow. Avoid editing concurrently in another tab to prevent version conflicts.

### Step 5 — Reload and Verify

Reload the dashboard and open History (if available) to confirm runtime state changed. **Do not assume old history is erased**; many restore mechanisms append a new revision carrying the prior version's content. Check UID and query outputs.

### Step 6 — Test as Viewer

Open with an account/role matching on-call responders. Pick common variables and time ranges. Verify datasource read rights, data links, annotations, and layout. An Editor seeing data does not prove a Viewer sees it too.

### Step 7 — Record Outcome

Log target revision, new runtime revision (if any), diff, operator, timestamp, test results, and roll-forward conditions. Close the ticket once dashboard functionality is restored.

**Note:** If UI lacks Restore or denies action due to permissions/provisioning, never try to bypass permissions. Use the appropriate Git/file/backup path instead.

## 13. Post-Restore Verification: “Loads” Does Not Mean “Accurate”

A dashboard can load cleanly yet remain logically broken. Check across layers:

| Layer | Verification |
| --- | --- |
| **Identity** | Exact UID, title, folder, and share URL |
| **Access** | Viewer/Editor permissions on folder and datasources |
| **Datasource** | Prometheus, Loki, Tempo match right environment/tenant |
| **Metric semantics** | RPS = `rate(counter)`, error ratio has denominator, p95 has right histogram |
| **Units** | `seconds`/`ms`, percent `0–1`/`0–100`, `bytes`, `req/s` accurate |
| **Variables** | Defaults, single/multi/All, interpolation accurate |
| **Time controls** | Last 15m/6h, absolute incident window, refresh, and timezone |
| **Transformations** | Join/grain/reduce neither double-count nor drop series |
| **Links** | Dashboard links, panel links, logs-to-trace, and trace IDs work |
| **Layout** | Critical panels visible, sufficiently responsive |
| **History** | New state saved and revert path available |

For critical panels, open **Inspect → Query/Data** or Explore per UI support to view raw results. Never judge solely by colors or a single Stat number that might reflect cached/No data mappings.

## 14. Restoring a Dashboard Does Not Restore the Whole Observability Stack

Restoration scope must be clearly understood:

- Dashboard version history restores **dashboard content** (depending on mechanism).
- It **does not** restore lost metrics in Prometheus.
- It **does not** make Loki rewrite log entries past retention.
- It **does not** recreate Tempo spans dropped by sampling/export.
- It **does not** fix labels, schemas, or metric names after a new deploy.
- It **does not** guarantee restoring datasource credentials, RBAC/folder permissions, plugins, or secrets.
- It **does not** necessarily roll back separately managed alert rules, contact points, notification policies, or provisioning resources.
- It **does not** update Git/provisioning sources if the dashboard is managed externally.

If an older dashboard version queries `http_requests_total` while the new app only emits `http_server_requests_seconds_count`, restoring can cause No data. In that case, **updating queries/restoring compatible with the new schema** may beat restoring an ancient JSON verbatim.

### 14.1. Separating “Dashboard Regression” from “Telemetry Regression”

Clues to tell them apart:
- Panel errors, yet the exact same old query returns data in Explore → likely UI settings/transforms/variables.
- Both panel and Explore return No data, scrape target DOWN → data/datasource issue.
- Prometheus healthy, Grafana datasource points to staging → datasource/variable configuration.
- Logs contain trace ID yet Tempo cannot find it → sampling/retention/tenant/export, unfixable via dashboard history.
- Panel p95 jumps after threshold/unit edit → may be formatting only, still verify raw values.

**Never use restore as a substitute for pinpointing which layer failed.**

## 15. File-Provisioned Dashboards: Why UI Restores Get Overwritten?

Illustrative provider configuration in Grafana provisioning:

```yaml
apiVersion: 1

providers:
  - name: application-dashboards
    orgId: 1
    folder: "Application Observability"
    type: file
    allowUiUpdates: false
    updateIntervalSeconds: 30
    options:
      path: /etc/grafana/provisioning/dashboards/application
```

The example illustrates the concept: Grafana reads dashboard definitions from an existing path in the Grafana environment. It **does not** prescribe that every cluster uses that exact path, folder, or policy. Config files and dashboard JSON reside in a managed deployment source, not files edited ad hoc on production servers.

### 15.1. `allowUiUpdates: false`

When UI updates are disallowed, Grafana typically blocks saving edits to provisioned dashboards via UI. Proper action:
1. Locate the file/commit managing the dashboard.
2. Compare diffs and confirm the rollback point.
3. Create a PR/review per workflow.
4. Redeploy/reconcile from that source.
5. Verify runtime dashboard and datasource references.

Never look for an API workaround to bypass UI restrictions. The restriction exists to enforce **a single source of truth**.

### 15.2. `allowUiUpdates: true` Does Not Mean “Files Auto-Update”

With file provisioning, allowing UI updates lets edits save to the Grafana database. However, edits **are not written back to provisioning files**, and a subsequent file reload can overwrite UI changes. Therefore:
- Never trust a UI save as a durable rollback.
- Update the source file/Git if that source still manages the dashboard.
- Verify state after a controlled reconcile/restart.
- Clearly announce a “temporary UI hotfix” if organizational policy permits it, with a plan to sync the source.

If a dashboard keeps “changing itself back” after restoration, a provisioner/controller or CI/CD pipeline is likely reapplying desired state. Investigate the orchestration source before repeating manual edits.

## 16. Git History: Inspecting Changes Before Source Rollback

For dashboards managed as JSON in Git, key questions are:
- Which commit modified the dashboard?
- Did the diff touch queries, variables, datasources, or layout?
- Was that commit actually deployed to the failing environment?
- Are there valid later changes to preserve?

Example commands below **only illustrate reading Git history**; run in an authorized repository copy, never inside lesson files or production:

```bash
git log --oneline -- dashboards/checkout.json
git show --stat <commit-id> -- dashboards/checkout.json
git diff <good-commit> <current-commit> -- dashboards/checkout.json
```

`<commit-id>`, `<good-commit>`, and `<current-commit>` are placeholders; substitute verified commit IDs.

### 16.1. Roll Back via PR/Revert, Avoid Erasing History

In repositories using protected branches, the safest path is usually:
1. Create a fix branch from an appropriate base.
2. Revert the offending commit or patch the needed JSON section.
3. Review diffs with dashboard owner/on-call.
4. Run validation/lint/preview if pipeline supports it.
5. Merge and deploy via approved channels.
6. Confirm Grafana runtime displays the intended version.

Example Git operation to create a **reverse commit** once the offending commit is identified:

```bash
git revert <bad-commit>
```

This is illustrative syntax only; never run commands without inspecting diffs, dependencies, and branch policy. `git revert` creates a new commit undoing an earlier commit's effects, unlike `git reset --hard`, which discards working tree changes and causes problems on shared branches.

If a commit touched multiple dashboards or provisioning resources, review rollback scope. Do not revert an entire release just to fix one panel when a narrower fix exists, unless risk and urgency force a broad rollback.

### 16.2. Git History Does Not Prove Runtime Changed

CI/CD may have failed, controllers may not have synced, or the wrong branch/tag may be active. Therefore, after deploying:
- Verify dashboard UID and query contents in Grafana.
- Check deployment timestamp/source revision if the platform exposes it.
- Reload and verify query output.
- Reconcile Git revision against runtime rather than trusting a PR “Merged” badge alone.

## 17. JSON Export/Import: Backups and Restore Points Outside History

When UI/Git history is insufficient, exporting JSON helps capture configuration before changes or move dashboards across environments.

### 17.1. When Exporting

1. Pick the exact dashboard and confirm its UID.
2. Export dashboard JSON via an officially supported UI/method.
3. Record timestamp, environment, source, and current revision.
4. Store with appropriate access controls and retention.
5. Verify the file contains needed configs rather than assuming all related resources are included.
6. Never include tokens, passwords, internal secrets, or sensitive data in exports.

### 17.2. When Importing/Restoring JSON

Watch out:
- Matching **UID** can update/overwrite an existing dashboard if operation and permissions allow.
- Changing UID creates a new dashboard yet breaks old links or spawns duplicates.
- Internal `id` is not portable across instances; import flows may require omitting or setting `null` depending on format/API.
- `version` and `schemaVersion` serve distinct roles; never manually bump/decrement them to “force rollback” without understanding the contract.
- Datasource UIDs inside JSON may not exist in the target environment.
- Panel plugins, transformations, variables, and permissions may be incompatible.
- Folders and governance permissions may be configured outside dashboard JSON.

Never import JSON over production simply because version history fails to open. You can **import into a copy/sandbox first**, verify queries and links, then apply per workflow.

### 17.3. A Real Restorable Backup Must Be Verifiable

An old JSON file never test-imported is an unproven backup. Test periodically:
- Does it open on the target Grafana version?
- Do datasources have the right UID/type?
- Do variables and templating return results?
- Do panels use installed plugins?
- Are dashboard UID and folder mapping consistent?
- Can Viewers see expected data?

## 18. Dashboard APIs and Automating Version Restores

Grafana provides HTTP APIs for dashboards/versions depending on version. Organizations with automation can use APIs to:
- Read active dashboard content and version metadata.
- Diff JSON between two points.
- Store backups.
- Apply approved versions.
- Verify dashboards and log audits.

**Never hardcode REST endpoints or request bodies from legacy examples** without checking documentation for your running version. Dashboard APIs, version history, RBAC, and Git Sync/provisioning mechanisms differ across versions/editions.

A safe workflow-level script:

```text
1. GET current dashboard content/metadata by verified UID
2. Record current version + back up JSON in secure store
3. Fetch approved target revision/source commit
4. Diff and verify dashboard ownership
5. Apply change via official API or GitOps deploy
6. Read back runtime dashboard by UID
7. Verify version, panels, variables, datasource refs
8. Log audit: who, when, why, result
```

For APIs with concurrency control/version preconditions, respect them. If save rejects due to version conflict, **never force `overwrite`**; read the latest version, diff, and coordinate with the active editor. Store credentials in secret managers and never print tokens in CI logs.

## 19. Preventing Concurrent Edit Overwrites

Example:
- 14:00: Alice opens dashboard revision 20.
- 14:05: Bob fixes a data link and saves revision 21.
- 14:10: Alice edits error ratio in her stale tab and saves.
- Without version checking, Alice could accidentally overwrite Bob's data link change depending on Grafana's conflict detection.

This is a **concurrent editing** issue, not just picking an old revision.

Countermeasures:
1. Announce the dashboard area being changed to relevant stakeholders.
2. Record baseline version before editing.
3. Never ignore conflict warnings; reload or diff.
4. During incidents, designate one person to Save/restore while others review.
5. With GitOps, enforce PR reviews and branch protection.
6. After Save, read back actual content to confirm concurrent edits were not lost.
7. When rolling back an entire dashboard, check all valid edits between target and current.

**Restoring revision 18 might fix a query yet delete a data link added in revision 20.** If only one panel needs fixing, consider rolling forward with a narrower patch.

## 20. Access Permissions, Folders, and Change Accountability

Being able to read a dashboard does not mean permission to edit or restore it. Rights depend on roles, folder/dashboard permissions, and datasource/organization settings.

| Role / Situation | Recommended Action |
| --- | --- |
| Viewer sees No data | Record symptoms, UID, time; notify owner, do not edit |
| Editor with rights on one dashboard | Propose/edit per workflow; check whether restore/version rights exist |
| Dashboard owned by another team | Contact owner and check permissions before rollback |
| Provisioned dashboard | Edit Git/file source with owner instead of forcing UI edits |
| Production dashboard with many consumers | Announce impact and get approved change |
| Multi-tenant datasources | Verify RBAC/tenant; never use restore to bypass boundaries |

In some deployments, managing dashboards and viewing/restoring versions carry distinct permissions. Never assume “Editor” grants everything; verify actual permissions.

Minimum ownership details to maintain:
- Dashboard owner/team.
- Location of source of truth.
- Review/deploy/rollback workflow.
- How to report dashboard incidents.
- How to verify Viewer access.
- Who verifies metrics after restoration.

## 21. Cross-Environment Dashboard Reuse: History Does Not Travel as a Package

The **Dashboard Reuse** chapter covers not just single-instance rollbacks, but reusing dashboard templates across dev, staging, production, or multiple teams.

When copying a dashboard:
- **UID** may need pinning to keep links, or intentional changing to avoid collisions.
- **Datasource UID** must map per environment; `prom-prod` in prod rarely exists in staging.
- **Folders/permissions** must be granted per environment, not blindly cloned from JSON.
- **Variables** may need local defaults: `environment="staging"` instead of `prod`.
- **Queries** may hit different label/metric names across app versions.
- **Panel plugins** must be installed and compatible.
- **History** of the source dashboard does not automatically copy in full to the new dashboard.

Illustrative query configuration:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    service=~"${service:regex}"
  }[$__rate_interval])
)
```

This query makes sense only if `environment` and `service` labels actually exist in the datasource. When adapting a template to staging, do not merely rename the title from “Prod” to “Staging” while leaving production matchers intact; check data sources and environment variables.

### 21.1. Never Use UID as an Access Control Mechanism

Dashboard UIDs identify links/APIs, not secrets or policies. Only authorized users may read dashboards and datasources. Making UIDs hard to guess never replaces RBAC.

## 22. Distinguishing Dashboard Rollback from Alerting and Data Rollback

An incident may coincide with multiple changes:
- Panel PromQL and thresholds edited in a dashboard.
- Grafana alert rule edited.
- Notification routing policy changed.
- New app version deployed, altering metric/label schemas.
- Loki/Tempo datasource mapping or retention changed.

Restoring a dashboard usually **does not roll back all** of these changes. During investigation:
1. Identify what the dashboard version actually changed.
2. Check whether alert rules and notification policies are managed separately.
3. If alerts are linked to panels, verify how references and permissions work in your version.
4. Inspect Prometheus metric names/labels in Explore.
5. Inspect Loki log selectors and trace-ID links to Tempo.
6. Never assume a “recovered” dashboard means observability pipelines or on-call alerts are fixed.

Maintain a separate checklist for alerting rollback if operations require it; never lump both objects under one Restore button.

## 23. Case Study: Restoring Checkout Dashboard After Broken p95 and 5xx

Suppose **Checkout · Service Overview** is used in production with UID `checkout-observability`.

| Time | Revision | Change | Symptom |
| --- | ---: | --- | --- |
| 09:00 | 41 | Known good: p95 seconds, per-service 5xx ratio | Panels normal |
| 09:20 | 42 | Added data link from error panel to Loki/Tempo | Valid |
| 09:35 | 43 | Replaced `status=~"5.."` with `status="error"` | 5xx numerator blank |
| 09:38 | 44 | Changed p95 Display unit from seconds to percent | p95 displays wrong unit |
| 09:45 | — | On-call detects untrustworthy dashboard | Teams lose visibility |

This is a hypothetical scenario, not a real event.

### 23.1. Root Cause Investigation

1. Confirm Prometheus targets remain UP; request counters and histograms still emit samples.
2. Run old and new 5xx ratio queries in Explore over the same time window.
3. Verify real labels have `status="500"`/`"503"` rather than `status="error"`.
4. Inspect raw p95 metric: query returns seconds, while the new panel formats as percent.
5. Open Dashboard History and compare revision 42 against 43 and 44.
6. Check whether the dashboard is UI-managed or provisioned.
7. Confirm revision 42 still holds the newly approved data link.

### 23.2. Restoration Decision

If UI-managed and authorized, **revision 42** is a better rollback candidate than 41: it retains the valid data link while reverting the two bad changes in 43–44.

However, before Restoring:
- Export current revision 44 into managed backup if appropriate.
- Notify anyone editing the dashboard.
- Verify the diff contains no other edits between 42 and 44 that must stay.
- Read version metadata and confirm target UID.

If provisioned from Git, fix/revert the commit or source JSON so runtime matches logic equivalent to 42. Never restore in UI only to let a controller overwrite it.

### 23.3. Post-Restore Checks

**HTTP 5xx ratio panel:**

```promql
100 *
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

**p95 panel (classic histogram with buckets):**

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
```

Verify:
- 5xx numerator and denominator actually have data; No data vs. zero handled properly.
- p95 panel uses unit `seconds` or valid conversion to `milliseconds`.
- Variable `environment` selects `prod` and `service` interpolates properly.
- Data link to Loki/Tempo from revision 42 still works without pointing to the wrong tenant.
- Viewer reloading dashboard can still read it.
- New version/rollback event logged with evidence in incident ticket.

### 23.4. Lesson from Scenario

The fault was not Prometheus stopping scrapes, so rolling back datasources/collectors would target the wrong layer. Restoring revision 41 would needlessly lose the valid data link. **Pick revisions based on content diffs and impact scope**, not merely a lower version number.

## 24. Runbook for Handling Unwanted Dashboard Changes

Below is a short runbook template for operations teams.

```mermaid
flowchart TD
    A["Broken panel / No data / suspected edit"] --> B["Record UID, time range, symptoms"]
    B --> C{"Raw data right in Explore?"}
    C -->|No| D["Check datasource, scrape, labels, ingest"]
    C -->|Yes| E["Check panel query, variables, transforms, units"]
    E --> F{"Source of truth UI or Git/file?"}
    F -->|Grafana UI| G["History / compare revisions"]
    F -->|Git/file| H["Git diff / review / deploy source"]
    G --> I["Pick good version and back up current"]
    H --> I
    I --> J["Restore per permissions and process"]
    J --> K["Reload; test Viewer + Prometheus/Loki/Tempo"]
    K --> L{"Regression resolved?"}
    L -->|Yes| M["Log version, evidence, incident note"]
    L -->|No| N["Check diff, data schema, roll forward"]
```

Decision summary:
- **Raw data wrong/missing:** prioritize telemetry; dashboard restore will unlikely help.
- **UI-managed dashboard mis-edited:** inspect history/diff, restore or apply narrow fix per permissions.
- **Provisioned/GitOps:** roll back in source, deploy, verify runtime.
- **Overlapping changes:** pick path losing fewest valid improvements.
- **No permissions/no version:** escalate to owner, check backups/JSON/Git; never bypass permissions.
- **After restoring:** always verify raw values and links.

## 25. Hands-On Lab: Testing History and Restoring Dashboards in Sandbox

Run in an authorized **Grafana sandbox or copied dashboard**. Never deliberately break panels/restore a live production dashboard used on call.

### Step 1 — Prepare Dashboard

Pick a practice dashboard with at least:
- One Prometheus RPS panel.
- One 5xx ratio or p95 panel (if metrics exist).
- One `service` or `environment` variable.
- One data link to a detail dashboard/Explore if available.

Record UID, folder, owner, datasource UIDs, and current version if shown. Determine whether UI-managed or provisioned.

### Step 2 — Save Baseline

Export JSON via appropriate UI/feature and label it in a safe store, e.g., `baseline-before-practice`. Record timestamp, title, and UID. Never paste JSON into public channels if it holds internal URLs/queries.

### Step 3 — Make a Visible Yet Safe Change

In the copy:
- Rename panel title from “HTTP RPS” to “HTTP RPS · Practice”.
- Change color/legend display or add a Text panel saying `Practice change`.
- Do not modify production queries, datasource credentials, or alerting rules.

Save the dashboard with a clear description if UI supports it. Reload and confirm edits persisted.

### Step 4 — Create a Second Revision

Edit another variable or panel title/description in the sandbox dashboard. Save and record the new revision. The goal is creating two distinguishable changes without breaking measurement accuracy.

### Step 5 — Open History and Compare

If Grafana supports it:
1. Open the Versions/History list.
2. Record timestamps, authors, and revision numbers.
3. Compare the baseline against the two subsequent versions.
4. Identify which fields changed.
5. State whether changes affected queries/semantics or presentation only.

If the dashboard lacks UI history, use exported JSON or Git history per permissions and process; state the limitation instead of assuming revisions exist.

### Step 6 — Restore Target Revision

Select the version prior to the `Practice change` edit, check the diff, and execute Restore in UI if authorized. For provisioned dashboards, practice on the Git/file source in a test environment per workflow rather than forcing a UI restore.

### Step 7 — Verify Outcome

Reload and record:
- Did UID stay identical or change?
- Did panel title and description return to the intended version?
- Do variables, queries, and datasource refs remain intact?
- Can Viewers see data?
- Did History add a new revision or record a restore event per your version?

### Step 8 — Compare Data, Not Just UI

Open a key panel in Explore. Compare raw queries and displays with the restored version. If using p95, confirm histogram buckets and `seconds`/`ms` units. If using error ratio, confirm numerator and denominator share scope.

### Step 9 — Verify Linked Signals

Open a Logs panel or data link to Loki, checking `service`/`environment`/time selectors. If logs have trace IDs and Tempo permissions exist, open the matching trace. Do not assume restoring a dashboard recreates lost logs/traces.

### Step 10 — Test Unauthorized Case

In the sandbox or via permitted simulation, test History/Restore as a Viewer. Record what that role can and cannot see. Do not escalate privileges or call APIs to bypass restrictions.

### Step 11 — Evaluate Provisioning

If a file/Git-managed dashboard exists in the lab, check `allowUiUpdates` status and source of truth. Explain what happens if a UI hotfix is not written back to the source file and Grafana provisioning reloads.

### Step 12 — Write a Short Report

Include:
- Dashboard UID, source of truth, before/after versions.
- Restoration rationale and relevant diff.
- Scope of changed/lost content.
- Reconciled data from Prometheus, Loki, Tempo.
- Viewer and link tests.
- Readback/reload results.
- Next rollback path if issues recur.

## 26. Troubleshooting Table for History/Restore Failures

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| History/Versions missing | Permissions or unsupported version/deployment, managed outside UI | Identify owner and source, check Git/backups |
| Restore button disabled | Insufficient permissions or provisioned/read-only dashboard | Check RBAC/provisioning policy |
| Dashboard reverts itself after restore | Provisioning/controller/CI overwrote | Fix Git/file source and reconcile |
| Older revision number holds newer query | Wrong dashboard UID/env or history from another instance | Verify UID, folder, instance |
| Exported JSON mismatches runtime | Exported wrong dashboard, stale state, or unsaved | Reload, check current revision |
| Import creates duplicate dashboard | Unintended UID collision/change | Check UID and import choice before confirming |
| After import, Prometheus panels show No data | Datasource UID absent or labels differ | Map datasource, inspect raw query |
| After restore, Loki/Tempo links fail | Different data link/datasource UID/tenant | Check target, permissions, trace ID |
| p95 looks wrong after restore | Mismatch between query and unit/overrides | Inspect raw seconds, fix formatting |
| Error ratio shows 0 or blank | Numerator missing, wrong denominator scope, No data mapping | Compare queries and samples |
| Restore wiped out valid new panel | Chose too old a revision | Diff and restore improvements to keep |
| Save reports version conflict | Someone else edited the same dashboard | Reload, diff, coordinate, never force overwrite |
| History shows revision with unclear cause | Missing save message or schema noise diff | Compare query/variable semantics, ask owner |
| Insufficient history to roll back | Retention/cleanup/revision retention policy | Use backups/Git and verify completeness |
| Viewer cannot view after restore | Folder/datasource RBAC outside dashboard content | Check permissions at the right layer |
| Alert still firing despite fixed panel | Alert rules/policies managed independently | Inspect Alerting config separately |
| Numbers wrong after rollback | Metric schema/labels changed since old version | Update queries for current data sources |
| Dashboard loads yet transforms fail | Data shape/labels changed or old join restored | Inspect Data before/after transformations |
| Git reverted yet UI unchanged | Deploy/reconcile pipeline failed or wrong branch/tag | Verify deployed desired state vs. runtime |
| Staging/prod copy shows wrong-env data | Hardcoded environment/datasource UID | Use mappings, variables, and verify scope |
| Cannot export due to policy | Missing permissions or org restrictions | Escalate to owner; never bypass limits |
| Restoring one dashboard broke cross-dashboard links | Target UID/panel ID changed | Verify all links and references |

## 27. Pre-, During-, and Post-Restore Checklists

### 27.1. Before Restore

- [ ] Verified exact dashboard **UID**, folder, and environment.
- [ ] Know whether dashboard is **Grafana-managed** or **Git/file-provisioned**.
- [ ] Hold appropriate action permissions; do not bypass RBAC/provisioning rules.
- [ ] Recorded **current revision** and **target revision/source commit**.
- [ ] Read diff, especially queries, variables, units, transforms, data links.
- [ ] Checked for valid edits after target revision that need preserving.
- [ ] Saved checkpoint/export or backup per workflow.
- [ ] Confirmed fault lies in dashboard, not solely datasources/telemetry.
- [ ] Notified owner/on-call and coordinated concurrent edits.
- [ ] Prepared test plan and roll-forward plan.

### 27.2. During Restore

- [ ] Used restoration mechanism matching the source of truth.
- [ ] Did not edit concurrently across uncoordinated tabs/branches.
- [ ] Did not edit Grafana UI to fight a managing controller/GitOps pipeline.
- [ ] Did not erase Git history, `reset --hard` shared branches, or force-overwrite conflicts.
- [ ] Recorded exact timestamp and operator.
- [ ] Did not treat “clicked Restore” as proof of success.

### 27.3. After Restore

- [ ] Dashboard reloads and UID/share links work.
- [ ] Queries/labels/units/transformations reconciled against raw data.
- [ ] Default, single, multi, All variables work accurately.
- [ ] Prometheus/Loki/Tempo datasources/tenant mappings accurate.
- [ ] Links, annotations, and drilldowns work.
- [ ] Viewer permissions verified separately.
- [ ] History/runtime version and Git desired state reconciled.
- [ ] No valid improvements outside rollback scope lost.
- [ ] Logs/traces/alerting checked **if in incident scope**, never assuming dashboard restore fixed them automatically.
- [ ] Audit/ticket records outcome, limitations, and next steps.

## 28. Self-Assessment Questions and Guiding Answers

**Question 1 — Distinction:** How does Grafana dashboard version history differ from Git history, JSON exports, and audit logs?

**Question 2 — Identity:** Why care more about UID than numeric ID when copying/rolling back dashboards? How does `version` differ from `schemaVersion`?

**Question 3 — Source of truth:** A dashboard with `allowUiUpdates: true` was edited directly in the UI. After provisioning reloads, the edits vanish. Why?

**Question 4 — Selecting revision:** Revision 41 was stable, 42 added a valid data link, 43 broke the 5xx ratio. Which revision should be considered for restoration, and what must be checked?

**Question 5 — Scope:** Does restoring a dashboard bring back Loki logs past retention or renamed Prometheus metrics?

**Question 6 — Concurrent edits:** Two editors open a dashboard from an old revision. What prevents them from overwriting each other?

**Question 7 — GitOps:** A Git commit was reverted, yet Grafana UI still displays the broken version. What do you check?

**Question 8 — Import:** Why might a staging dashboard JSON show No data in prod even after importing cleanly?

**Question 9 — Acceptance:** After restoring, the dashboard is “green”, yet p95 units switched to percent. Can restoration be declared successful?

**Question 10 — Alerting:** If a panel is fixed yet a Grafana alert rule still alerts wrongly, should you keep restoring older dashboard versions?

### 28.1. Guiding Answers

1. Grafana history tracks saved dashboard revisions; Git tracks source commits; JSON exports are config snapshots; audit logs record actions and may lack full restorable content.
2. UID is the identifier for links and controlled portability; numeric ID is typically instance-specific. `version` is dashboard content revision; `schemaVersion` is the JSON schema version.
3. UI saves do not write back to provisioning source files; when files reapply, desired state from files overwrites DB edits.
4. Revision 42 is a good candidate as it preserves the valid data link and drops revision 43's bug, yet you must inspect the full diff and check whether any subsequent valid edits exist.
5. No. Dashboard restore covers display/query definitions; it does not restore retained data, old metric schemas, or changed instrumentation.
6. Record baselines, heed version conflicts, coordinate with owners, reload/diff before saving; use PR reviews for Git sources.
7. Check pipeline/deploy branch/tag, controller reconciliation, right instance/UID, runtime content, and datasource references.
8. Datasource UIDs, folder permissions, labels, shared tags, environment variables, plugins, or query scopes can differ; map and test real data.
9. No. Green colors do not substitute for checking raw values, units, filters, data links, and Viewer permissions.
10. Not by default. Alert rules/notification policies may be managed separately; investigate the Alerting/config layer before touching unrelated dashboards.

## 29. Summary: Restoration Requires Evidence and the Right Source of Truth

A useful change history is not just a list of revisions; it answers **who changed what, why, which version is active, and how to revert without losing good improvements**. In Grafana:
- For **Grafana-managed** dashboards, use History/Versions and compare/restore per permissions, reading back runtime afterward.
- For **provisioned/GitOps** dashboards, make changes at the source and verify deploy/reconcile; never treat UI hotfixes as durable state.
- For dashboards **reused** across environments, preserve UIDs, datasource mappings, variables, links, and permissions.
- For **metric incidents**, separate dashboard/query faults from metric/log/trace pipeline faults; restoring a dashboard cannot fix a broken datasource.
- For **rollbacks**, preserve the current revision, pick a target after reading diffs, test raw values and Viewer access, and log outcomes.

**Remember:** **version history lets you return to a configuration, yet only verification proves whether that configuration is actually accurate**. Treat dashboard restoration like a controlled production change: verify the source, save evidence, minimize scope, verify results, and retain a roll-forward path when needed.