# Evaluating Git Sync by Features and Support Conditions

## 1. Objective: Choose Git Sync by Real Capabilities, Not Just Feature Name

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources; and use **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze system incidents. Within the **Dashboards as Code** chapter, this lesson guides **evaluating Git Sync against actually supported features, deployment prerequisites, and operational limits**, and deciding whether to adopt it for your team's dashboards.

Example: a platform team manages 200 dashboards for checkout, payments, and search. They want:
- Edits made in the Grafana UI to preserve Git history.
- Production dashboards reviewed via pull requests.
- CI/CD checks on queries, links, and data source UIDs before changes land.
- Ability to restore dashboards by commit.
- Fewer dashboards living solely inside the Grafana database.

Git Sync can synchronize **dashboards and folders** between Grafana and Git, covering **Git → Grafana** and, given matching permissions/configuration, **Grafana UI → Git**. However, Git Sync **does not synchronize every Grafana resource**. Connecting a repository successfully does not automatically put data sources, alert rules, notification policies, permissions, or secrets under version control.

By the end of this lesson, learners will be able to:
1. Distinguish **Git Sync, file provisioning, dashboard JSON export, and CI/CD/API/Terraform**.
2. Check **Grafana Cloud/OSS/Enterprise, version, feature toggles, Git provider, and permissions** before selecting Git Sync.
3. Recognize bidirectional, direct commit, pull request, branch preview, polling, and webhook workflows.
4. Read provider compatibility tables, resource limits, folder depth limits, and unsupported resources.
5. Make decisions grounded in source of truth, repo security, rollback, and operational processes.
6. Plan migrations without breaking existing UIDs, links, or permissions.
7. Verify Grafana dashboards querying Prometheus/Loki/Tempo post-sync rather than trusting a "Synced" badge alone.
8. Write sandbox test checklists, negative tests, runbooks, and fallback plans if the feature is unsuitable.

> **Information currency:** Official Grafana `latest` documentation was referenced when authoring this lesson (December 8, 2026; pages currently reflect Grafana v13.3). Git Sync continues evolving under Grafana. The matrices below serve as **verification checkpoints**, not guarantees that every environment runs the exact same release or entitlements. For version-pinned systems, always check docs matching your running version and runtime feature flags.

## 2. What Is Git Sync Really?

Git Sync connects Grafana to a Git repository to manage supported resources as definition files (such as dashboard JSON) and synchronize them via Git workflows.

```mermaid
flowchart LR
    A["Grafana editor / dashboard UI"] --> B["Git Sync"]
    B --> C["Git branch or Pull Request"]
    C --> D["Review and CI checks"]
    D --> E["Merge into configured branch"]
    E --> F["Grafana syncs from repository"]
    F --> G["Dashboards and folders in Grafana"]
    H["Developer edits JSON in Git"] --> C
```

It is a **bidirectional** model within supported scope:
- Changes in **Git** sync to dashboard/folder state in Grafana.
- Changes in the **Grafana UI** can push to Git as commits or pull requests depending on integration, permissions, and branch protection.
- A repository can be the source of truth for **provisioned folders** managed by Git Sync; unmanaged dashboards can coexist outside those folders.

Git Sync does not automatically update queries when Prometheus renames a metric, recreate expired Loki logs, or export Tempo spans dropped by sampling. It manages **dashboard presentation and organization configs** within supported resource bounds.

### 2.1. Distinguishing Provisioning from Lifecycle Management

- **Provisioning:** creating/loading resources into Grafana from an external source.
- **Git Sync:** both loads resources and continuously manages their changes via a Git-synchronized lifecycle.
- **Unmanaged dashboard:** a dashboard created/edited outside synced repositories; it does not automatically gain a Git file or auto-convert when Git Sync is turned on.

Never assume all dashboards in Grafana become Git-managed simply because an admin configured a repository connection.

## 3. Comparing Git Sync with Other Dashboard-as-Code Approaches

| Approach | Config Source | Primary Change Direction | Strengths | Notable Limitations |
| --- | --- | --- | --- | --- |
| **Git Sync** | Connected Git repository | Git ↔ Grafana UI for supported resources | Git history, reviews, PRs, and workflows right in UI | Dashboards/folders only; provider/plan/version constraints |
| **Traditional file provisioning** | JSON and provider YAML on local filesystem | File → Grafana | Simple, fits images/containers/Kubernetes | UI edits don't write back; Git PRs stay outside Grafana |
| **CI/CD + Grafana API** | Git/JSON/SDK generated artifacts | Pipeline → Grafana | Full control over org validation, deploys, policies | Must build drift detection, API compatibility, rollback |
| **Terraform / GitOps controller** | IaC state/manifests in Git | Desired state → Grafana | Manages broad resources and dependencies | Must manage state/provider permissions, avoid conflicts |
| **Manual JSON export** | Exported snapshot files | Manual both ways | Handy for ad-hoc backups/migrations | No auto-sync, goes stale easily, depends on UID/data source mapping |
| **Library panels / reusable templates** | Internal Grafana reuse mechanism | Feature-dependent | UI reuse; cuts duplication | Does not make Git Sync manage standalone "panels" as separate resources |

Pick tooling by **resource lifecycle and source of truth**, not product novelty. If the organization needs Git versioning for **alert rules, contact points, data sources, and credentials** alongside dashboards, Git Sync alone is currently **insufficient**. You can combine Terraform/API/provisioning, provided ownership per resource is split cleanly so two controllers never write the same object.

## 4. Minimum Prerequisites Before Considering Deployment

Per current guidance, you need:
1. A compatible **Grafana instance**: Cloud, OSS, or Enterprise.
2. **Admin permissions in the Grafana organization/stack** to configure Git Sync repositories/connections.
3. A **Git provider/repository** supporting the chosen connection method.
4. Credentials or a GitHub App/OAuth/token scoped properly for the workflow.
5. **Network connectivity** from Grafana to the Git provider for pull/push operations.
6. If using **webhook-driven sync** or PR image previews requiring inbound callbacks, verify network reachability from the Git provider into Grafana.
7. Folder/dashboard permissions for Editors and Viewers matching the operational model.
8. Pre-planned review, rollback, backup, and repository/resource limits.

Never enable Git Sync in production before verifying versions, repository compatibility, existing resources, and recovery paths. "We have Grafana + Git" is only the starting line, not proof of safe adoption.

### 4.1. Practical Check Table

| Must Know | How to Check | What to Record |
| --- | --- | --- |
| Grafana edition/plan | About / stack admin / licensing | Cloud Free, Cloud paid, OSS, Enterprise |
| Grafana version | UI / server version | e.g., v12.4.x or v13.x |
| Provisioning Git Sync feature | Administration → General → Provisioning or config | Visible/enabled? |
| Git provider | Type and protocol | GitHub, GitLab, Bitbucket, Pure Git |
| Authentication | GitHub App, PAT, OAuth... | Scoped permissions ready? |
| Network | Egress, firewall, proxy, webhooks | Pull/push and callbacks flowing? |
| Resource count | Inventory dashboards/folders | Within tier/performance limits? |
| Existing dashboard UIDs | Authorized metadata export/check | Unmanaged UID collisions? |
| Governance | Branch protection/PR/reviews | Pre-deploy approval enforced? |
| Security | Repo ACL, token scope, audit | No unintended credential/data exposure? |

## 5. By Edition and Version: Do Not Apply 2025 Announcements to Every Year After

Git Sync appeared in early Grafana v12 docs as **experimental** and previously required feature toggles like `provisioning` and `kubernetesDashboards`. However, do not claim "Git Sync is Enterprise-only" or "GitHub-only" based on launch-era posts.

Current official documentation states:
- **Grafana Cloud:** the `provisioning` feature toggle is enabled by default.
- **Grafana OSS and Enterprise from v13:** `provisioning` is enabled by default.
- **v12.x releases:** may require enabling feature flags and conditional `repository_types`; do not assume v13 configs apply to v12.0.
- **Pure Git, GitLab, Bitbucket:** supported starting in **v12.4.x** in matching editions; check provider enablement on self-managed v12.4.
- **GitHub provider:** more broadly supported, though enhanced integrations and Cloud/Enterprise provider options still vary.

### 5.1. Version-Based Decision Matrix

| Situation | Assessment |
| --- | --- |
| Grafana OSS v11 or very old v12 | Do not assume Git Sync exists or is production-ready; check exact release notes |
| Grafana v12.0–12.3 | Verify experimental status, toggles, and provider subset; sandbox test |
| Grafana OSS/Enterprise v12.4.x | Check `provisioning` toggle and `repository_types`; provider availability differs from Cloud |
| Grafana OSS/Enterprise v13+ | `provisioning` enabled by default per docs; still requires permissions, providers, connectivity, and quotas |
| Grafana Cloud | Check Free/paid plan, limits, providers, and org rights; do not apply on-prem flags to Cloud |

**Conclusion:** "Has Git Sync" is different from "this workflow is supported and production-ready." Always record **edition + version + provider + plan/limits + feature status** when documenting an architecture decision.

## 6. Git Providers: Do Not Equate GitHub with Every Git Server

Summary from Grafana v13.3 **Usage and performance limitations**:

| Provider | Cloud | Self-Managed OSS | Self-Managed Enterprise | Notes |
| --- | --- | --- | --- | --- |
| **GitHub** | Yes | Yes | Yes | Enhanced integration via provider APIs |
| **GitHub Enterprise Server/Cloud** | Yes | Not in specialized provider table | Yes | Depends on connectivity/auth |
| **GitLab** | Yes | Not in specialized provider table | Yes | From v12.4.x |
| **Bitbucket** | Yes | Not in specialized provider table | Yes | From v12.4.x |
| **Pure Git** | Yes | Yes | Yes | From v12.4.x; Git over HTTPS Smart HTTP v2 |

If OSS needs to reach a GitLab server, evaluate **Pure Git** if that GitLab server supports the required protocol; however, **that does not mean** OSS gets native GitLab enhanced adapter features.

### 6.1. Pure Git: Strengths and Limits

Pure Git uses **Git Smart HTTP protocol v2 over HTTPS**, without provider-specific APIs:
- Syncs dashboards/folders from repositories via basic Git workflows.
- Can work with protocol-v2-compatible Git servers beyond named providers.
- **Does not support SSH transport** or protocol v0/v1.
- Lacks webhook-driven instant sync, PR comments/preview integration, or automatic provider deep links offered by enhanced adapters.
- Incompatible with Git servers offering only Git Smart HTTP v1 (Grafana specifically notes some Azure DevOps setups are incompatible).

**Verify protocol requirements before deciding.** Succeeding with `git clone` over SSH does not prove Pure Git mode will work.

## 7. Provider Authentication and Repository Permissions

Git Sync requires permissions across **two systems**:
1. Grafana controls who can configure repositories and edit dashboards.
2. The Git provider controls who/which app can read, push, open PRs, and create webhooks.

For GitHub, current docs describe Personal Access Tokens (PAT), GitHub Apps, or OAuth Apps. Exact permissions depend on method and features, though a full workflow may require:
- Contents read/write.
- Metadata read.
- Pull requests read/write.
- Webhooks read/write for webhook setup.
- Administration read to inspect branch protection where applicable.

**Do not grant overly broad tokens "just to be safe."** Grant only permissions actually required by the chosen setup mode; pull-only mode needs far less than webhook/PR mode.

Practices:
- Prefer a GitHub App or dedicated automation identity when policy permits.
- Scope tokens to a single repository/installation with bounded lifetimes.
- Never commit PATs, private keys, or OAuth secrets into dashboard JSON or repositories.
- Protect credentials in Grafana's credential store and secret managers.
- Enforce branch protection, mandatory reviews, and CI checks on production branches.
- Audit activity on both Grafana and the Git provider.

If pulls work yet pushes/PRs fail, inspect **Git credential permissions** rather than opening every role in Grafana. Conversely, if Editors lack Grafana folder/dashboard edit permissions, adding GitHub write access will not bypass Grafana's boundary.

## 8. Networking: Polling and Webhooks Are Two Distinct Paths

Per docs:
- **Pull/push:** Grafana connects **outbound** to the Git provider.
- **Webhook:** The Git provider connects **inbound** to a Grafana endpoint for rapid change notifications.
- **Image rendering / PR previews:** may require a renderer service and matching callback reachability.

Polling continues working without webhooks. Per Git Sync setup docs at the time of writing, default polling intervals are **300 seconds on Grafana Cloud** and **60 seconds on self-managed OSS/Enterprise**; these are configurable defaults, not guarantees of exact sync latency.

```mermaid
flowchart LR
    G["Grafana stack"] -->|"HTTPS pull/push"| R["Git repository"]
    R -->|"Optional webhook"| G
    G -->|"periodic poll if no webhook"| R
    V["Users"] -->|"View dashboards"| G
```

Common errors:
- Grafana egress blocked by firewall/proxy.
- Git server missing Grafana Cloud IP allowlist.
- Webhook cannot reach Grafana due to URL or inbound network policy.
- Untrusted TLS/certificates.
- Expired PAT/GitHub App.
- Wrong repository branch/path.
- Private/internal Git server disallowed by policy.
- Using **Private Data Source Connect / PrivateLink** while mistakenly thinking it routes Git Sync traffic: docs separate the Git Sync network path from data source query paths.

If no public inbound endpoint exists, **do not automatically rule out Git Sync**: polling may suffice if instant webhook updates are unnecessary. Weigh latency requirements, network security, and provider integrations first.

## 9. Currently Supported Scope: Dashboards and Folders, Not All of Grafana

Know this scope boundary well:

| Resource / Feature | Git Sync per Current Docs | How to Manage If Unsupported |
| --- | --- | --- |
| **Dashboards** | Supported | Git Sync |
| **Folders** | Supported | Git Sync |
| **Panels inside dashboard JSON** | Synced as dashboard content | Not independent panel resources |
| **Library panels / standalone panel resources** | Not listed as independently managed Git Sync resources | Verify feature; consider API/IaC |
| **Data sources** | Not supported in Git Sync | Provisioning/Terraform/API |
| **Alert rules** | Not supported in Git Sync | Alerting provisioning/API/Terraform |
| **Contact points / notification policies** | Not supported in Git Sync | Alerting provisioning/API/Terraform |
| **User/team/folder permission assignments** | Permissions do not sync via Git | Manage separately via Grafana/RBAC/IaC |
| **Secrets/backend credentials** | Not managed via dashboard Git Sync | Secret manager/IAM/backend config |

Never advertise "Git Sync synchronizes observability config end-to-end" when it only governs dashboards/folders. Dashboards can query Prometheus/Loki/Tempo, yet **data source UIDs and credentials** remain dependencies requiring separate provisioning and management.

### 9.1. Why Data Source UIDs Cannot Be Ignored

A dashboard JSON references `prom-prod`. Git Sync can push that dashboard onto a Grafana stack missing that UID, leaving panels showing No data/data source not found even though sync "succeeded."

Similarly, Loki `loki-prod` and Tempo `tempo-prod` must exist with user permissions. Dashboard variables, derived field links, trace lookups, data links, and alert panels also rely on live data schemas and permissions. **Git Sync governs dashboard configs—it does not guarantee every dependency exists at the target.**

## 10. Capacity/Quota Limits: Read Your Tier Carefully

Grafana v13.3 docs state these limits/defaults:

| Deployment | Repository Connections | Resources per Repository | Meaning |
| --- | ---: | ---: | --- |
| **Grafana Cloud Free** | 1 | 20 | Tier cap |
| **Other Grafana Cloud tiers** | 10 | 1,000 | Tier/stack cap; contact Support if higher needed |
| **Self-managed OSS** | 10 default | Unlimited by default | Configurable, yet must factor performance |
| **Self-managed Enterprise** | 10 default | Unlimited by default | Configurable, yet must factor performance |

This is a **snapshot of documented limits**, not permanent allocations. For self-managed:
- `[provisioning] max_repositories` controls connection count.
- `max_resources_per_repository = 0` typically denotes no hard cap on resource count.
- "Unlimited by default" **does not** mean the server handles infinite resources.
- Docs advise **not syncing more than roughly 1,000 resources per connection** to avoid database load and long sync times.
- On Cloud, limits follow tiers and cannot be altered via `grafana.ini`.

Example team with 240 dashboards and 20 folders:
- **Cloud Free (20 resources/repo)** cannot cover them all with one connection.
- **Cloud paid (1,000 resources/connection)** fits the count, yet still needs sync-speed, branching, ownership, and security checks.
- **Self-managed without a hard cap** can sync 260 resources, yet must benchmark in staging before production rollout.

Do not count only dashboards; **folders also count as resources** inside Git Sync.

## 11. Folder Depth and Compatibility Limits

Per current limitations docs:
- Git Sync supports **up to 4 nested folder levels** in a repository.
- Some supported resource types may have **incompatible data formats** on self-managed OSS/Enterprise; sync may block them.
- **Full-instance sync** is still documented as **experimental**.
- Migrating large resource sets can raise load or open windows before all edits export cleanly.
- Feature status can evolve across migrations/releases.

Example:
```text
root/
  teams/
    commerce/
      checkout/
        production/
          overview/
            dashboards/
```

If your structure uses deep folders, verify how levels are counted in your repository convention and version limits. Never try cheating depth limits by putting `/` inside folder names; that does not substitute for clean folder architecture.

### 11.1. "Resource Supported" Does Not Mean "Every JSON Imports"

A dashboard may be a supported kind yet use an incompatible data model/schema, missing plugins, or colliding UIDs. Before migrating:
1. Export existing resource lists and UIDs.
2. Check your Grafana version's file format.
3. Test syncing/importing one sample dashboard.
4. Inspect sync job status/errors, not just file counts in Git.
5. Verify actual created runtime dashboards/folders.

## 12. Branch Protection: Direct Commit vs. Pull Request Differ

Depending on repository and settings, a Git Sync setup can follow:
- **Direct commit:** Editors save changes and push straight to the configured branch per policy.
- **Pull request:** Changes create a branch/PR; reviewers approve and merge under branch protection, after which the configured branch syncs back.
- **Branch preview:** editors/reviewers can view unmerged versions on a branch/PR (when supported by the provider integration).
- **Git-originated change:** developers edit JSON in Git, open a PR, run CI, and merge; Grafana polls/receives webhook and syncs.

Production flow example:

```mermaid
flowchart TD
    A["Editor modifies Checkout dashboard"] --> B["Save -> branch/PR"]
    B --> C["CI: JSON/schema + policy + review"]
    C --> D{"Review approved?"}
    D -->|Yes| E["Merge protected branch"]
    D -->|No| F["Fix dashboard / PR"]
    F --> C
    E --> G["Grafana pulls + applies"]
    G --> H["Verify runtime metrics/logs/traces"]
```

**Never assume "Saved in UI" means "published to production."** With branch protection, edits may sit in a preview while others still see the configured branch. On-call responders must know whether they are viewing the production branch or a preview context.

Do not claim Pure Git delivers the same PR preview/comment UX as enhanced GitHub integration; those features rely on provider APIs.

## 13. Grafana Permissions and Git Provider Permissions Are Two Independent Systems

Git Sync requires permissions in both places:

| Role | Grafana | Git Provider |
| --- | --- | --- |
| **Provisioning Admin** | Configures repo/connection, inspects jobs and sync | Credentials/app with required permissions |
| **Folder/dashboard Editor** | Edits authorized resources | Can push/open PR via Git Sync workflow without managing repo config |
| **Viewer** | Views authorized provisioned dashboards | Not granted Git write access by default |
| **Automation/deployer** | Only tasks allowed by API/RBAC | Narrowly scoped access token/app |

Per current Git Sync permissions docs:
- **Administrators** configure repository connections, run manual pull syncs, and handle orphan resources.
- **Editors** modify dashboards/folders within granted scope; can push changes or open PRs through sync jobs.
- **Viewers** primarily view authorized resources.
- In Enterprise/Cloud with **fine-grained RBAC**, actions like `provisioning.repositories:write`, `provisioning.jobs:create`, or `dashboards:write` allow scoping permissions narrowly.

**Folder/dashboard permissions do not sync through Git.** Two Grafana instances sharing one Git repo **do not share Viewer permissions automatically**. Configure permissions on each instance separately.

### 13.1. Do Not Over-Privilege CI or Editors

- Having permission to push dashboards does not imply needing permission to create data sources or administer users.
- Having permission to edit dashboards may allow queries referencing sensitive data; data must still be protected at the data source/backend.
- An overly broad GitHub repo token expands blast radius if leaked.
- Viewers may see previews yet cannot create PRs without resource/job permissions.
- Branch protection must be enforced on the Git provider, not merely as a team handshake.

## 14. Crucial Issue When Migrating Existing Dashboards

**Never automatically import or take ownership of an unmanaged dashboard with a colliding UID.**

Per Grafana docs, Git Sync **cannot take ownership** of a resource when an unmanaged resource with the **same UID** already exists in Grafana. Migration may require import tooling, exporting JSON, committing files, or the `gcx` CLI via supported paths. Deleting old dashboards just to clear UID conflicts risks breaking folder links, references, and active responders.

Preparation workflow:
1. Inventory existing dashboards/folders and UIDs.
2. Map: current resource → Git file → owner/team → data source UIDs.
3. Confirm source of truth before and after migration.
4. Back up JSON and folder/dashboard permissions separately if needed.
5. Pilot a small subset in sandbox/staging.
6. Verify UIDs and inter-dashboard links before transferring ownership.
7. Schedule a cutover window and freeze edits if necessary.
8. Never delete a production dashboard merely because Git Sync reports a UID conflict without a recovery plan.
9. Monitor job status and keep a rollback plan.

Do not confuse "JSON file exists in Git" with "Grafana properly manages that dashboard." Cross-check UID, folder, and provisioned/runtime status.

## 15. Git Sync Is Not an In-UI Restore Button for Every Version

Per **Usage and performance limitations**, at the time of reference:
- **Restoring resources directly from the Git Sync UI is not yet supported.**
- The workaround is **restoring the dashboard in the repository** (e.g., a PR/revert commit) so Grafana syncs the restored version.
- Git history underpins review/rollback, yet production restores must still respect branch protection and runtime verification.

Example viewing history and creating a rollback PR on an authorized repo clone:

```bash
git log --oneline -- dashboards/checkout-overview.json
git diff <good-commit> <current-commit> -- dashboards/checkout-overview.json
git revert <bad-commit>
```

`<good-commit>`, `<current-commit>`, and `<bad-commit>` are placeholders, not runnable commit hashes. `git revert` creates a reviewable inverse commit; never use `git reset --hard` on shared branches as a default rollback.

After merge:
- Wait for polling/webhook and confirm the sync job succeeds.
- Reload the dashboard and compare UID/panels/variables.
- Verify PromQL/LogQL/TraceQL and data links target the right data sources.
- Check Viewer permissions and Alerting status **separately**, not assuming they followed dashboard sync.

A dashboard may be cleanly reverted in Git while Grafana still displays the old copy if sync failed, branch/path is wrong, or another controller owns it.

## 16. UI Setup Workflow in a Test Environment

At the time of referenced docs, admins navigate to **Administration → General → Provisioning** and:

1. Verify Git Sync is available on your edition/version.
2. Pick provider: GitHub, GitHub Enterprise, GitLab, Bitbucket, or Pure Git per matrix.
3. Connect using an approved credential/token/app.
4. Select **repository URL, branch, and path/subdirectory** holding resources.
5. Choose where provisioned folders appear in Grafana.
6. Review resource counts/compatibility and migration warnings.
7. Start synchronization in **sandbox or staging**.
8. Verify dashboard/folder lists and sync status.
9. Configure sync schedule, read-only, direct push, PR, or preview options if supported by the provider.
10. Test both directions live and record the final config.

### 16.1. Settings Not to Overlook

| Option | Meaning | Decision Needed |
| --- | --- | --- |
| **Branch** | Source branch watched by Grafana | Separate main/prod branch? Who merges? |
| **Path** | Repo subdirectory holding resources | Could it collide with another team's resources? |
| **Sync interval** | Automatic polling cadence | Acceptable latency vs. DB load? |
| **Read only** | Disables UI edits on resources | Does org want Git-only or bidirectional? |
| **Enable pull request option** | Enables PR workflow on Save | Mandatory review or optional? |
| **Enable push to configured branch** | Allows direct commits where valid | Conflicts with branch protection? |
| **Generate dashboard previews** | Generates PR previews/images | Renderer and external reachability ready? |

In current setup docs, **default sync intervals are stated as 300 seconds on Grafana Cloud and 60 seconds on self-managed OSS/Enterprise**. Introductory pages may mention 60 seconds generically; always rely on **the actual value in your stack's UI/config** rather than assuming an immutable default.

### 16.2. Read-Only or Bidirectional?

**Read-only** fits when:
- Developers edit JSON in Git, review PRs, and merge.
- Grafana acts purely as a data viewer and dashboard renderer.
- You want to prevent UI users from accidentally pushing production edits.

**Bidirectional** fits when:
- Teams design dashboards in Grafana's panel editor.
- Every Save should produce a commit/PR.
- Appropriate Editor/folder permissions, PR approvals, and conflict handling exist.
- Repository owners and review workflows are established.

Never enable direct pushes to a protected production branch just to skip reviews. Conversely, do not force read-only if editors legitimately build dashboards in the UI without a pipeline to export changes back to Git.

## 17. Setup via Terraform or Grafana CLI: Stronger Infrastructure Control

Grafana supports setting up Git Sync via **UI, Terraform, or as-code** using Grafana CLI `gcx` / application platform resources. With Terraform, repo connections and Git provider credentials are managed per matching schemas/versions.

Per referenced Terraform Git Sync docs, environments may require **Terraform 1.11+** and a sufficiently recent Grafana provider (docs cite `grafana/grafana >= 4.28.1`). Do not treat those numbers as permanent minimums; pin and verify provider schemas before writing plans.

Components to account for:
- Git **Connection**: identity/credentials connecting to the provider.
- Git **Repository**: URL, branch/path, sync settings, and target folder.
- Grafana **service account token**: scoped rights to create/update provisioning resources.
- Secret manager and encrypted CI state/backends.
- Grafana Cloud `stack_id` vs. self-managed `org_id` in certain workflows.

Conceptual declarative layout, **not deployable Terraform HCL**:

```text
connection:
  provider = GitHub App
  secret   = secret-manager://grafana/git-sync/checkout
repository:
  url      = github.com/example/observability-dashboards
  branch   = main
  path     = apps/checkout
  target   = folder checkout-observability
  mode     = PR-reviewed
```

If Terraform manages the Git Sync repository, do not let the same CI pipeline also import and overwrite dashboard JSON through another controller without separating ownership. Managing **one resource via multiple automation controllers** produces overwrite loops and indeterminate state.

### 17.1. When to Choose UI vs. IaC?

- **UI sandbox:** prototyping, training, verifying live capabilities.
- **Terraform/`gcx`:** repeatable rollouts across multiple environments/organizations and reviewing sync configs.
- **File provisioning:** containers/local paths when bidirectional Git Sync is unnecessary.
- **CI + API:** full control over validation/deploy pipelines or resources outside Git Sync scope.

Regardless of method, document **owners, tokens, branches, data sources, permissions, and rollbacks** in governed operational docs.

## 18. Designing Repository Structure: One Reviewable Source of Truth

Example structure for application team dashboards:

```text
observability-dashboards/
├── README.md
├── apps/
│   ├── checkout/
│   │   ├── overview.json
│   │   ├── payments-dependency.json
│   │   └── notes.md
│   ├── catalog/
│   │   └── overview.json
│   └── search/
│       └── overview.json
├── platform/
│   ├── ingress-overview.json
│   └── cluster-health.json
└── ci/
    └── validation-guide.md
```

This illustrates repo layout for learners—**not a promise that Git Sync accepts arbitrary file types** inside synced folders. Git Sync parses resources per its supported formats/conventions. Avoid putting Markdown policy docs inside the synced path if the mechanism expects resource files only; separate docs/CI from the sync path when needed.

### 18.1. Choosing How Many Repository Connections to Use

One repo per microservice gives crisp ownership yet quickly hits Cloud tier connection limits. One giant monorepo reduces connections yet increases blast radius, resource count, and sync duration.

Balanced model:
- One repo per domain/team with stable ownership.
- Subdirectories per service, where Git Sync target structure supports it.
- Separate dev/staging/prod by branch or repo/connection per policy.
- CI reviews scoped by modified paths.
- Never grant one team's token write access beyond its scope.
- Measure sync latency as repos approach performance thresholds.

**One repo per service** is not inherently better than **one repo per team**. Decide based on quotas, review ownership, sync latency, and blast radius.

## 19. Managing Dashboard UIDs and Data Source References in Git

A dashboard file can include:
- `uid`: dashboard identifier used by links/URLs.
- `title`, `tags`, `panels`.
- `templating`/variables.
- Data source refs by `type` and `uid`.
- Panel IDs, data links, transformations, and field overrides.
- Schema/version metadata depending on Grafana format.

**Abbreviated illustrative JSON—not a complete dashboard and not ready to drop into sync:**

```json
{
  "uid": "checkout-overview",
  "title": "Checkout · Overview",
  "panels": [
    {
      "id": 1,
      "type": "timeseries",
      "title": "HTTP 5xx ratio",
      "datasource": {
        "type": "prometheus",
        "uid": "prom-prod"
      },
      "targets": [
        {
          "refId": "A",
          "expr": "sum(rate(http_requests_total{service=\"checkout\",status=~\"5..\"}[5m]))"
        }
      ]
    }
  ]
}
```

The query above computes **errors/sec, not 5xx ratio**: the title intentionally plants an easy-to-spot bug to practice validation. A ratio requires dividing by total requests over the same scope and multiplying by 100. This shows why CI/PR reviews cannot stop at JSON syntax checks.

### 19.1. Scenarios to Catch Before Merging

- UID changed: dashboard links break or duplicate resources appear.
- Panel ID changed: panel links/annotations break.
- Data source UID `prom-prod` missing in staging.
- Loki/Tempo UIDs unprovisioned, breaking data links.
- Query changes `status` to `http_status` even though metrics lack that label.
- `environment` variable defaults to production inside a file synced to staging.
- UI displays ms while PromQL latency returns seconds.
- Folder permissions not yet granted on the target Grafana instance.

Git version control reveals **config diffs**; query semantic correctness and effective access require additional checks.

## 20. What Should CI Check Before PR Merge?

Design pipelines by verification depth:

| Layer | Checks | Example |
| --- | --- | --- |
| **Syntax** | JSON parsing, encoding, basic schema | No malformed JSON |
| **Structure** | UID/title, panel IDs, mandatory fields | Stable UID, no unintended duplicate panel IDs |
| **Conventions** | Naming, units, labels, variable names | Consistent `service`, `environment` |
| **Data source references** | Valid data source UIDs for target environment | Prometheus/Loki/Tempo mappings |
| **PromQL/LogQL/TraceQL** | Query syntax and logic against test data sources | Rates, 5xx denominators, histogram buckets |
| **Drilldown links** | Data links, variable interpolation, trace ID links | No prod ↔ staging leaks |
| **Security** | No tokens/secrets, sensitive URLs, public exposure | Repo scans and policy reviews |
| **Render/smoke** | Dashboard opens, panels error-free | Screenshots/renderer or browser tests |
| **Operational behavior** | Sync, permissions, rollback, Viewer access | Negative/positive controls in staging |

A minimal pipeline can run **read-only/check** commands on a repo clone:

```bash
git diff --check
git status --short
git diff -- dashboards/
```

`git diff --check` only catches whitespace issues in patches—it **does not** prove dashboards are valid. For query semantics, validate against sandbox Prometheus/Loki/Tempo, test fixtures, dashboards-as-code SDKs, or approved internal tooling. Never run unauthorized production queries solely to validate a PR.

### 20.1. What Must Smoke Tests Measure?

For a Checkout dashboard:
- RPS uses req/s units and never goes negative due to mishandled counter resets.
- Error ratio = 5xx numerator / total denominator over identical scope.
- p95 derives from histogram buckets where metrics provide buckets.
- `service`/`environment`/`region` variables interpolate accurately.
- Loki Logs panel selects streams inside the proper tenant.
- Tempo trace links pass **trace ID**, not span ID.
- Dashboard width/mobile legends do not obscure critical panels.
- Viewers have permissions to read required data sources.

Even on new dashboards, "all panels have data" is not an absolute rule: an Alerts panel may legitimately be empty when the system is healthy. Distinguish **valid No data** from query failures or permission denials.

## 21. Monitoring Git Sync: Sync Status Is Not Data Correctness

After setup, per Grafana docs, navigate to **Administration → General → Provisioning → Repositories** to inspect:
- Repository/connection status.
- Sync jobs and operation history.
- Stats, health, and pull outcomes.
- Webhook status.
- Resource and file counts.
- Auth errors, conflicts, and incompatible resources.

Every dashboard rollout should verify **three distinct states**:

| State | Question |
| --- | --- |
| **Git state** | Did the intended commit/PR merge into the right branch/path? |
| **Grafana sync state** | Did the repository pull/apply job finish without errors? |
| **Runtime dashboard state** | Do live UID/panels/queries/variables in Grafana match intended content? |

If a PR merged yet the dashboard stayed unchanged, check sync interval, webhooks, branch/path, credentials, and job errors. If the sync job succeeded yet panels show No data, inspect data source UIDs, Prometheus/Loki/Tempo data schemas, and permissions.

Never claim "Git Sync guarantees instant strong consistency" across polling, webhooks, cross-system networks, and error states.

### 21.1. Operational Metrics for Git Sync

In production, platform teams should monitor:
- Sync job success/failure rates.
- Time from merge to runtime update.
- Count of resources blocked by incompatibility/conflicts.
- Expiring Git provider connections/tokens.
- Impact on Grafana database CPU/storage.
- PR rejection counts from schema/security policies.
- Rollback frequency and root causes.

Depending on edition, you may need to build custom dashboards/logs/alerts for these metrics if Grafana exposes no dedicated built-in metrics. **Never invent internal Git Sync metric names** without observing actual metric exposition.

## 22. Security: Dashboard JSON Must Never Contain Secrets

A dashboard repository can expose:
- Hostnames and service topology.
- PromQL/LogQL containing customer identifiers.
- Data links to internal systems.
- Tenant/environment names.
- Sensitive annotations or hardcoded filters.
- URLs embedding tokens in query parameters.
- Data source UIDs and internal route names.

Rules:
1. **Never commit access tokens, passwords, or private keys** in dashboard JSON, Git credentials, screenshots, or PR comments.
2. Use Grafana/Git provider credential stores and secret managers.
3. Make repositories private when content should not be public; enforce least-privilege read/write roles.
4. Enable branch protection and reviews on protected/prod branches.
5. Treat Git Sync connection tokens as write-privileged dashboard config assets, not read-only keys.
6. Audit access to **PR previews/image rendering**; rendered dashboard images can leak production data.
7. Never substitute Git repo ACLs for Grafana folder/dashboard/data source/backend RBAC.
8. Never use dashboard variables or read-only display settings as tenant isolation.
9. Monitor change audits, token rotation, and automation accounts.
10. Verify whether dashboards synced across multiple Grafana instances carry different Viewer permissions despite sharing one Git repo.

Git Sync brings transparent history, yet it also creates a **centralized repository of sensitive operational context**. Review repo visibility and compliance before syncing production sources.

## 23. Git Sync Does Not Sync Permissions: A Major Drift Source

Per the Git Sync permissions page:
- **Folder/dashboard permissions are managed in Grafana**, not synced into Git.
- Separate Grafana instances sharing one repo **can have different permissions**.
- Dashboard/folder editing depends on the user's effective permissions.
- Admins configure Git Sync repositories/connections; Editors typically edit only resources they are permitted to change.
- Fine-grained RBAC in Enterprise/Cloud offers finer actions/scopes where entitled.

Example:
- Dev stack lets all Editors view the Checkout dashboard.
- Prod stack restricts access to Checkout and SRE teams.
- Both sync the same `checkout-overview.json` file.
- Successful Git Sync leaves prod and dev RBAC configurations untouched.

During rollout, list separate owners for **Grafana permissions**, **data source permissions**, **Git provider permissions**, and **backend tenancy**. A dashboard PR cannot restrict someone who already holds broad backend data source query access.

## 24. Multiple Environments and Multiple Grafana Stacks: "Shared Git" Is Not Enough

Common deployment topology:

```mermaid
flowchart TD
    G["Git: dashboards repo"] --> D["Staging Grafana"]
    G --> P["Production Grafana"]
    I["IaC: datasource/permissions config"] --> D
    I --> P
    D --> SD["Prometheus/Loki/Tempo staging"]
    P --> PD["Prometheus/Loki/Tempo production"]
```

For each environment, verify:
- Appropriate branch/path and ownership.
- No **two connections/controllers** own the same dashboard UID on one instance.
- Consistent data source UID mappings or verified build-time env substitution.
- Variable defaults do not leave `environment="prod"` in staging.
- Folder/dashboard permissions applied independently.
- Plugins and Grafana schemas compatible.
- Per-environment rollback branches avoid triggering unintended simultaneous updates across stacks.
- PR previews do not query sensitive production data against policy.

### 24.1. One Repo, Multiple Branches, or Multiple Repos?

No single answer fits all:
- **One repo + two branches** works for release promotion, provided merges/cherry-picks are tightly controlled.
- **One repo + subdirs** splits teams cleanly, provided Git Sync path ownership and folder depth limits hold.
- **Two repos** isolate trust boundaries cleanly, at the cost of higher connection counts and overhead.
- **Per-environment JSON generation pipeline** may be required when data source UIDs/schemas differ, requiring review of rendered outputs.

Pick the model where **who updated production and why** leaves an unambiguous audit trail.

## 25. When to Choose Git Sync vs. Another Solution

| Need | Is Git Sync Suitable? | Decision Condition |
| --- | --- | --- |
| UI dashboard edits must persist back to Git | Strong fit | Bidirectional provider, Editor roles, PR/direct-push policy |
| Review dashboards via PR before production | Good fit | Enhanced integration/branch protection or manual Git flow |
| Deploy dashboard JSON baked into container images | Not required | File provisioning is often simpler |
| Sync data sources + alert rules + users together | **Insufficient alone** | Combine with IaC/API/other provisioning |
| Older Grafana OSS lacking Git Sync | No | Upgrade or use file provisioning/CI |
| Git server supports SSH/HTTP v1 only | Pure Git incompatible | Pick supported provider or another pipeline |
| Manage 1,200 dashboards in one Cloud Free repo | No | Exceeds limits; upgrade tier or split architecture |
| Git provider webhooks cannot reach Grafana | Still viable | Use polling; accept sync lag and verify egress |
| Organization mandates reviewer sign-off | Fits when configured | PR mode, branch protection, CI gates |
| Production dashboards must be immutable | Can fit | Read-only + Git-originated deploys |
| Team wants fast dashboard prototyping | Not immediately needed | UI sandbox + JSON export |
| Migrating many unmanaged colliding-UID dashboards | Needs planning | Cannot take ownership across UID conflicts |
| Need one-click in-UI version restore | Not yet per docs | Roll back via Git PR/revert |
| Sync folder permissions across 3 stacks | Git Sync does not do this | Separate RBAC/IaC policies |

**Selection rule:** Start with "which resources must be managed?", then "who edits them?", "what reviews are required?", "do our provider/version/plan fit?", and only then "Git Sync vs. file provisioning/API?"

## 26. Case Study: Three Teams, 260 Resources, and Two Deployment Mistakes

### 26.1. Context

A hypothetical organization has:
- 240 application dashboards.
- 20 folders.
- Grafana Cloud Free used for a pilot.
- Self-managed GitLab as Git provider.
- Goal: UI edits → Git review → production; querying Prometheus/Loki/Tempo.

### 26.2. Initial Assessment

| Question | Data from Scenario | Conclusion |
| --- | --- | --- |
| Exceeds Cloud Free resource limit? | 260 resources to sync | **Yes**; Cloud Free's 20 resources/repo and 1 connection are insufficient |
| Need GitLab enhanced integration? | Wants native PR comments/previews | Check Cloud enhanced provider support and permissions |
| Does GitLab support Pure Git HTTP v2? | Unverified | Cannot pick Pure Git by provider name alone |
| Need data sources/alert rules in Git? | Yes | Git Sync does not support those directly |
| UID conflicts? | 240 existing unmanaged dashboards | Needs inventory and migration plan |
| Can roll back from Git Sync UI? | Team wants this | Per referenced docs, **not yet**; use Git revert/PR |
| Deploy straight to production? | No staging tests yet | Should not |

**Do not** declare "Git Sync fails for the entire org" just because Cloud Free is too small. It may fit well on a paid tier/revised architecture once quotas, providers, and risks are addressed.

### 26.3. Recommended Pilot Roadmap

1. Pick 5 non-sensitive dashboards + 1 folder without direct alert dependencies.
2. Select a Grafana Cloud plan accommodating resource limits.
3. Use a sandbox repo with PR protection and scoped permissions.
4. Verify GitLab connectivity (enhanced if available; Pure Git only if HTTPS v2 works).
5. Back up JSON/UIDs and inventory current unmanaged dashboards.
6. Sync/migrate a first non-colliding dashboard.
7. Test UI edit → PR, review → merge → Grafana runtime.
8. Test direct Git edit → sync and reload.
9. Test wrong data source UID, permissions, and missing metric labels.
10. Test rollback via PR/revert and measure convergence time.
11. Monitor DB/sync load before scaling up resources and connections.
12. Manage data sources, alerts, and permissions outside Git Sync via separate mechanisms.

**Case conclusion:** Git Sync can be a solid choice for dashboards/folders after adjusting plans or splitting resources, paired with Terraform/alert provisioning and review policies—provided conditions are verified before scaling.

## 27. Runbook When Git Sync Fails or Dashboards Diverge from Git

```mermaid
flowchart TD
    A["Merge PR / Save dashboard"] --> B{"Sync job OK?"}
    B -->|No| C["Check auth, branch, path, network, limits"]
    C --> D["Fix in source and rerun approved sync"]
    B -->|Yes| E{"Runtime UID and content match?"}
    E -->|No| F["Check UID conflicts, provisioning ownership, schema"]
    E -->|Yes| G{"Prometheus/Loki/Tempo panels accurate?"}
    G -->|No| H["Data source UID, labels, tenant, permissions, queries"]
    G -->|Yes| I["Log audit and close deploy"]
    D --> B
    F --> E
    H --> G
```

Priority steps when incidents occur:
1. Record **Grafana URL/stack, repository, branch, path, commit, and dashboard UID**.
2. Avoid direct edits in production UI if that could push to the wrong branch or cause overwrites.
3. Inspect **Admin → Provisioning → Repositories** and job errors.
4. Verify Git provider tokens/permissions, webhooks, and egress.
5. Check quota limits and resource compatibility.
6. On UID conflicts, pause migration and reconcile ownership.
7. If sync succeeded yet panels fail, open Explore with the right data source/schema.
8. Roll back via Git PR/revert when needed; watch apply status.
9. Re-verify Viewers and data links post-rollback.
10. Document root cause, impact, recovery time, and preventive actions.

**Never confuse sync failures with metric ingestion failures.** Git Sync cannot fix a DOWN Prometheus target, wrong Loki tenant, or sampled Tempo trace.

## 28. Sandbox Lab: Testing One Dashboard Through Git Sync

Run in a **Grafana sandbox** with Admin rights and a test Git repository. If you only hold Viewer/Editor roles, complete the read/evaluation steps and ask an admin to handle connection setup. Never use real production repos or tokens for labs.

### Step 1 — Record Conditions

Record Grafana edition/version/plan, Git provider, auth type, feature toggles, sync limits, permissions, and resource types. If unknown, write **Unknown**—never guess.

### Step 2 — Prepare Test Repository

Create a dedicated repo with protected branches or PR flow per process. Pick clear names and least-privilege access. Keep secrets and PII-laden dashboards out of the repo.

### Step 3 — Verify Provider Compatibility

If using Pure Git, verify Git HTTPS Smart HTTP v2; do not mistake SSH cloning for compatibility. If using GitHub/GitLab/Bitbucket integrations, check edition/version and required PAT/App scopes.

### Step 4 — Create Connection

Under **Administration → General → Provisioning**, pick your provider and configure repository, branch, path, and target folder. Enable read-only or PR mode suitable for sandbox. Save non-credential connection notes.

### Step 5 — Sync Sample Dashboards

Sync only 1–2 dashboards with unique UIDs, avoiding unmanaged colliding UIDs. Inspect job logs/status and confirm dashboards actually appear in Grafana rather than just checking Git filenames.

### Step 6 — Edit via Grafana UI

If mode permits, change a panel title or description in sandbox. Save and observe the commit/PR created by Git Sync. If read-only, verify UI editing is blocked as expected.

### Step 7 — Review and Merge

Check diff, CI validation, and branch protection. Merge the test PR, wait for polling/webhook, and confirm Grafana runtime shows the merged version.

### Step 8 — Edit from Git

Modify a panel description in Git, open a PR, and merge. Confirm Grafana updates from Git. Record sync delay and job status.

### Step 9 — Controlled Failure Test

In sandbox, make a UI-metadata-only change or set a dummy/nonexistent data source UID. Confirm Git Sync still syncs the config while panels report data source errors. **Never** create broken tokens/credentials in production.

### Step 10 — Verify Signals

On the sandbox dashboard with test sources:
- Prometheus request rate/error ratio display properly.
- Loki logs query the right service/environment.
- Tempo trace links open valid trace IDs if trace data exists.
- Variables and data links retain scope across syncs.

### Step 11 — Rollback

Use a PR/revert in the repository to restore the known-good version, merge, and confirm Git → Grafana applies it. Do not rely on a Restore button in Git Sync UI if unsupported by your version.

### Step 12 — Verify Permissions and Report

Test Viewer viewing the dashboard and Editor editing within scope; confirm permissions **do not follow Git**. Write a report covering edition/version/provider, limits, sync mode, commit hash, UID, tests, failures, recovery, and recommendations.

## 29. Common Troubleshooting Table

| Symptom | Likely Cause | Check / Resolution |
| --- | --- | --- |
| Git Sync missing in Grafana | Version, feature toggle, role, license, or UI | Check docs for exact version and Admin rights |
| v12.4 missing GitLab/Bitbucket | Provider types disabled or unsupported edition | Check `repository_types` and edition |
| Pure Git connection error | Git server lacks Smart HTTP v2 or offers SSH only | Verify HTTPS v2 protocol |
| Git provider returns 401/403 | Wrong PAT/App/OAuth scope or project access | Inspect connection credentials, token expiry |
| Bitbucket clone URL rejected | Used browser URL instead of HTTPS clone URL | Use official clone URL |
| Git Sync polls forever without updating | Wrong branch/path, egress, interval, job errors | Inspect repository settings/status |
| Webhook silent while polling works | Inbound URL/firewall/webhook secret misconfigured | Check webhook delivery and network |
| Previews lack images | Renderer/public callback unavailable | Check image rendering settings |
| Editor cannot save provisioned dashboard | Folder/dashboard permissions or Read-only | Check permissions/mode |
| Editor saves yet no PR appears | Push/PR setting or provider behavior | Check branch protection and job logs |
| PR merged yet dashboard stays old | Sync hasn't run, job failed, or wrong stack | Compare commit, branch, runtime UID |
| Git file exists yet Grafana creates no dashboard | Format incompatibility, folder depth, UID conflict | Inspect resource errors and ownership |
| Migration reports UID conflict | Unmanaged dashboard already holds UID | Back up, map, and run approved migration |
| No Restore in Git Sync UI | Unsupported per current docs | PR/revert in repo, verify sync |
| Folder permissions differ across dev/prod | Permissions do not sync | Manage permissions per Grafana instance |
| Dashboard synced yet Prometheus No data | Wrong data source UID or metric/label schema | Explore, data source mapping |
| Loki/Tempo link opens wrong tenant | Data link and data source target different env | Check UID, permissions, trace ID |
| Cloud Free quota exceeded | Exceeded tier connections/resources | Shrink pilot scope or upgrade plan |
| Self-managed slow with many resources | Performance limit, DB load | Split connections, benchmark |
| Two controllers overwrite constantly | Git Sync and Terraform/API share ownership | Single source of truth per resource |
| Unintended dashboard edits | Unreviewed direct pushes or broad repo write access | Branch protection, audit, PR mode |
| Rollback commit merged yet still broken | Git reverted yet runtime un-synced or other dependency | Check job + dashboard + data source |

## 30. Pre-Production Git Sync Evaluation Checklist

- [ ] I know the real **Grafana edition/plan/version**, without applying v12.0 news to v13.
- [ ] I verified Git Sync **is enabled**, including needed feature flags and `repository_types`.
- [ ] Git provider fits the supported **edition/version matrix**.
- [ ] Pure Git (if used) supports **HTTPS Smart HTTP v2**; SSH clone not assumed equivalent.
- [ ] Credentials and token scopes are least-privilege; no secrets stored in dashboard JSON.
- [ ] Egress, ingress/webhooks (if needed), TLS, and IP allowlists checked.
- [ ] I distinguish **polling** from **webhook-driven updates** and accept sync latency.
- [ ] I know Git Sync covers **dashboards/folders**, not standalone data sources or alert rules.
- [ ] Remaining resources have separate owners/IaC/provisioning.
- [ ] Connection/resource counts fit Cloud tier or self-managed limits.
- [ ] Checked the **4 nested folder levels** limit and JSON/schema compatibility.
- [ ] Existing dashboard UIDs do not collide with unmanaged resources; migration has backups and cutover.
- [ ] Explicitly chose **read-only, PR, or direct push**; production policy is unambiguous.
- [ ] Git branch protection and CI validation are enforced.
- [ ] I understand **folder/dashboard permissions do not sync via Git**.
- [ ] Both Grafana RBAC and Git provider permissions follow least privilege.
- [ ] Data source UIDs, variables, metric names/labels, plugins, and links tested in target environment.
- [ ] Tested UI → Git and Git → Grafana in the chosen mode.
- [ ] Tested Viewer, Editor, and Admin roles with real permissions.
- [ ] Checked job status/errors and runtime dashboards after merges.
- [ ] Runbooks ready for token expiry, network issues, UID conflicts, wrong branch/path, and sync failures.
- [ ] Rollback via PR/revert ready per docs, not relying on an unsupported UI restore button.
- [ ] Staging tests measured sync latency, DB load, and behavior at expected scale.
- [ ] Documented the decision to adopt or reject Git Sync alongside remaining constraints.

## 31. Self-Assessment Questions and Guiding Answers

**Question 1 — Scope:** Which resources does Git Sync currently synchronize? Does it manage data source credentials and Grafana alert rules automatically?

**Question 2 — Bidirectional:** How does Git Sync differ from traditional file provisioning regarding edits made in the Grafana UI?

**Question 3 — Versions:** Why distinguish experimental v12.0 announcements from v13 docs? What changed with the `provisioning` toggle?

**Question 4 — Providers:** Can OSS using GitLab pick the enhanced GitLab adapter like Enterprise? What protocol does Pure Git require?

**Question 5 — Quotas:** Cloud Free allows 1 repo connection and 20 resources/repo per docs snapshot. Can one connection sync 200 dashboards?

**Question 6 — Topology:** Why do Git Sync polling and webhooks require different network paths? What happens without webhooks?

**Question 7 — Git vs. Grafana rights:** An Editor can edit dashboards, yet the GitHub token lacks PR permission. Where do you fix it? Should you make the user a Grafana Admin?

**Question 8 — Migration:** Git Sync reports a dashboard UID already exists unmanaged. Why shouldn't you immediately delete the old production dashboard?

**Question 9 — Rollback:** A PR reverted a dashboard JSON and merged, yet panels still fail. Which layers must be checked?

**Question 10 — Multi-env:** Two Grafana stacks sync the same repo. Do they automatically share permissions and data source UIDs?

**Question 11 — Performance:** Why does "self-managed has no default resource cap" not mean you should sync 5,000 dashboards into one connection?

**Question 12 — Security:** If Git Sync generates PR image previews using production data, what security risks must be reviewed before enabling it?

### 31.1. Guiding Answers

1. Dashboard and folder resources; data sources, alerts, contact points, secrets, and permissions are not independently managed by Git Sync.
2. Git Sync supports bidirectional sync for managed resources so UI Saves can open Git commits/PRs; traditional file provisioning is File → Grafana, where UI edits do not write back to disk.
3. Git Sync evolved across releases. Current docs state `provisioning` is enabled by default on Cloud and v13+ OSS/Enterprise; v12.x needs toggle/provider verification.
4. Per the provider matrix, enhanced GitLab applies to Cloud/Enterprise, not OSS; OSS can use Pure Git if the Git server supports **Smart HTTP v2 over HTTPS**, not SSH/v1.
5. Not within that quota. Shrink pilot scope, upgrade tiers, or redesign topology to fit limits.
6. Pull/push is Grafana → Git egress; webhooks are Git → Grafana inbound. Without webhooks, polling works provided connectivity and credentials are valid.
7. Check Git provider credentials/App tokens, PR/webhook scopes, and branch policies. Making the user Grafana Admin will not fix missing Git permissions and over-privileges them.
8. Deleting can break UIDs/share links/ownership and disrupt active on-call dashboards. Back up, map, dry-run, and execute an approved migration plan.
9. Check Git target branch/path and commit, sync job errors, UID and runtime content, then data source UIDs, query labels/units, permissions, and live telemetry.
10. No. Permissions and data sources are separate resources/dependencies; configure/map and test per instance.
11. Default caps and processing capacity differ; docs advise roughly 1,000 resources/connection to limit DB load and sync latency, requiring benchmarking.
12. PR previews/images can expose topology, labels, customer data, or inadvertently displayed secrets; restrict repo/preview access and rendered data.

## 32. Official Grafana Docs to Consult Before Deploying

Links below point to `latest` at authoring time; for pinned v12/v13.x deployments, switch to matching version docs:

- [Introduction to Git Sync](https://grafana.com/docs/grafana/latest/as-code/git-sync/) — concepts and sync directions.
- [Before you begin](https://grafana.com/docs/grafana/latest/as-code/git-sync/git-sync-setup/set-up-before/) — prerequisites, feature toggles, networking.
- [Set up Git Sync](https://grafana.com/docs/grafana/latest/as-code/git-sync/git-sync-setup/) — UI wizard, providers, auth, branch/path, sync modes.
- [Usage and performance limitations](https://grafana.com/docs/grafana/latest/as-code/git-sync/usage-limits/) — edition/provider matrix, quotas, limits, migration, rollback.
- [Git Sync permissions and access control](https://grafana.com/docs/grafana/latest/as-code/git-sync/permissions-grafana/) — Grafana roles/RBAC and Git provider permissions.
- [Work with provisioned dashboards](https://grafana.com/docs/grafana/latest/as-code/git-sync/provisioned-dashboards/) — UI Save, previews, and managed resources.
- [Work with provisioned repositories](https://grafana.com/docs/grafana/latest/as-code/git-sync/use-git-sync/) — repository status/jobs and troubleshooting.
- [Set up Git Sync as code](https://grafana.com/docs/grafana/latest/as-code/git-sync/git-sync-setup/set-up-code/) — Grafana CLI `gcx`/resource definitions.
- [Set up Git Sync with Terraform](https://grafana.com/docs/grafana/latest/as-code/git-sync/git-sync-setup/set-up-terraform/) — Terraform provider and prerequisites.

**How to cite sources:** When recording decisions, note **the documentation review date, running Grafana version, plan, provider, and tested features**. Never use `latest` limit tables as proof for a Grafana release pinned years ago.

## 33. Summary: "Supports Git Sync" Is Only the Starting Point

Git Sync is valuable when organizations want dashboards/folders in Git while preserving a Grafana-UI-connected workflow. It shines when paired with PR reviews, branch protection, CI checks, and clear change history. Still, success depends on five layers:

1. **Product and version:** OSS/Enterprise/Cloud, release, feature toggles, license/plan.
2. **Git provider and connectivity:** GitHub/GitLab/Bitbucket/Pure Git, auth, Smart HTTP v2, polling/webhooks.
3. **Scope and limits:** dashboards/folders, connection quotas, folder depth, and resource compatibility.
4. **Governance and security:** Grafana + Git roles, secrets, repo protection, RBAC, and source of truth.
5. **Operational verification:** UIDs, data source mappings, variables, queries, links, Viewer access, sync jobs, and rollbacks.

Do not pick Git Sync merely because it "puts JSON in Git." Pick it when **bidirectional workflows, provider integrations, tier quotas, and recovery paths** truly fit team needs. If you need the entire observability stack as code or run unsupported versions, combine or substitute file provisioning, Terraform, APIs, and CI/CD under clear ownership.

**Key takeaway:** **Git Sync synchronizes supported dashboard configurations, not the entire observability system.** Sound decisions explicitly state *what syncs, which prerequisites must hold, what stays out of scope, and how dashboards are proven accurate post-sync*.
