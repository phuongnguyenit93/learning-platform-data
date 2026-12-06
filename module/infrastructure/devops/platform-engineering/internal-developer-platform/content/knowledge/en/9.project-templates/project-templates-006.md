# Defining Post-Creation Update Responsibilities for Projects Created from Templates

## 1. The Problem: Once a Service Is Created, Who Keeps It Compliant?

In an **Internal Developer Platform (IDP)**, project templates help developers bootstrap services along a golden path: creating the repository, application layout, pipeline, service catalog entry, deployment configuration, and observability. Once the service is created, however, the source template and the application codebase **begin separate lifecycles**.

Suppose the Checkout team creates `orders-api` from `node-http-service@2.1.0`. Three months later, the platform team releases `2.2.0` with a hardened pipeline, updated dependencies, and revised operational guides. The question is not simply "who updates the template?"—it is:

- Does the new template automatically modify the existing `orders-api` repository?
- Who is responsible for tracking security patches and deciding when to upgrade?
- Does the platform team have the authority to directly edit or deploy Checkout's code?
- Who resolves issues when a reusable workflow or shared provisioning service fails?
- When an owning team does not respond to a mandatory change, what mechanism manages organizational risk?
- When a service is retired or changes ownership, who updates the catalog and cleans up infrastructure?

An IDP operated as an **internal product** must answer these questions explicitly in a **post-creation support and maintenance contract**, not just in repository creation docs.

> Guiding principle: **product teams own the behavior and lifecycle of their services; the platform team owns shared capabilities, contracts, and operational mechanisms.** Shared boundaries require a clear single accountable owner, timelines, and escalation paths.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish one-time generated outputs from centrally managed components.
2. Map ownership across source code, workflows, dependencies, infrastructure modules, policies, catalogs, and documentation.
3. Choose how to deliver updates from templates or shared components to existing repositories.
4. Design upgrade, review, rollout, testing, rollback, and exception workflows.
5. Handle ownership transfers, end-of-support versions, urgent security patches, and service decommissioning.
6. Track update adoption and developer experience using measurable data.

## 2. Identifying Exactly What Is Being Updated

"Created from a template" spans multiple mechanisms, each behaving differently for future updates.

| Content Type | Typical Mechanism | Does Updating Source Template Change Running Copies? | Baseline Responsibility |
| --- | --- | --- | --- |
| **Generated snapshot** | Rendered and committed `src/`, `README.md`, `catalog-info.yaml` | **No** | Repo owner maintains; platform supplies updated samples and migration tools |
| **Pinned dependency** | Logging/telemetry SDK, security packages, Docker base image | **No**, until ref/lockfile updates and rebuild occurs | Package maintainer releases; app team upgrades and tests |
| **Pinned reusable CI workflow** | CI calls approved commit SHA or version | **No**, when ref is immutable | Platform maintains workflow; app team bumps ref via workflow |
| **Versioned infrastructure module** | Terraform module, Helm chart, GitOps bundle | **No**, when version is locked | Platform maintains module; resource owner reviews plan and applies |
| **Shared runtime service** | Secret manager, service discovery, policy API | **Can take effect immediately** when central backend changes | Platform manages compatibility, SLOs, canaries, and rollbacks |
| **Centrally enforced policy** | IAM, quotas, admission, repository rulesets | **Can apply across many services** per policy scope | Policy owner defines; enforcement engine and owners coordinate |
| **Repo-synced catalog data** | Entity/version/owner metadata stored in repo | **Follows designated source of truth** | Owner maintains service metadata; platform manages schema and sync |

Distinguish **updating the upstream source** from **updating what is running**. Publishing a new SDK version does not alter deployed container images. Conversely, altering the behavior of a shared secret-management API can affect live callers immediately. Update policies must start from the actual dependency mechanism rather than the word "template."

### Post-Creation Lifecycle Example

~~~mermaid
flowchart LR
    A[Template node-http-service v2.1] -->|One-time scaffold| B[Repo orders-api]
    B -->|Maintained by owner| C[Source code, tests, docs]
    B -->|Pinned version| D[Reusable CI / SDK / IaC]
    D -->|Upgrade PR| B
    B -->|Calls at runtime| E[Platform API / secret manager]
    F[Template v2.2] -->|Used for new projects| G[New repo]
    F -.->|Proposed migration| B
~~~

The dashed line indicates a **conditional upgrade proposal**. There is no built-in synchronization pulling future template changes into files already rendered into a repository.

## 3. Establishing the Ownership Contract at Service Creation

**Handoff** should not just return a Git URL. The IDP must hand off a service with explicit status, clear responsibilities, version lineage, and support contacts for future issues.

### Information That Must Be Defined at Creation

- **Service owner:** team accountable for application correctness, availability, data, and service-specific updates.
- **Platform capability owner:** team maintaining templates, reusable workflows, infrastructure modules, platform APIs, or shared telemetry packages.
- **Policy authority:** group authorized by the organization to govern security, cost, compliance standards, and exceptions.
- **Runtime/operational responder:** person or team handling service alerts under the real operating model; never infer on-call rotations purely from team names.
- **Change approver:** who approves merges and deployments for repositories and environments, especially production.
- **Support route:** support channel when issues stem from templates or platform components; escalation path when root cause is unclear.

In smaller organizations, one team may wear multiple hats. Still, the contract must specify **component-level accountability** so neither side assumes the other will handle a fix.

### Responsibility Matrix (Example RACI)

In this table, **A** = Accountable (final decision/sign-off), **R** = Responsible (executes work), **C** = Consulted, **I** = Informed. This is a **suggested model**; actual approvals must match organizational structure.

| Task | Platform Team | Service Owner | Security / Policy | Ops / SRE (if applicable) |
| --- | --- | --- | --- | --- |
| Design and release new templates | A/R | C | C | I |
| Fix generator / source template bugs | A/R | C | C when relevant | I |
| Update business code and unit tests | C | A/R | I | C |
| Release reusable CI / SDK / IaC | A/R | C | C | C |
| Review/merge dependency upgrade PRs in app repo | R creates PR / assists | A/R evaluates and merges | C if high risk | C |
| Define mandatory policies | R implements technically | C | A/R on policy decisions | C |
| Enforce policies at provisioning/admission | A/R within platform scope | I/C | A for exceptions | C |
| Update service-specific catalog metadata | C | A/R | I | C |
| Incident caused by shared component bug | A/R fixes shared component | R mitigates service impact | C | C/R per on-call model |
| Incident caused by service business logic | C | A/R | I | C/R per on-call model |
| Decision to retire/migrate service | C/R cleans provisioned resources | A on business lifecycle | C | C |

A RACI matrix needs **one clear A per decision**. Multiple parties can be R, but final decision rights should not be split without a tie-breaking process. "Platform owns the scaffolder" does not mean the platform owns every application generated by it.

### Enforcing Ownership Technically, Not Just on Paper

Ownership contracts must be reflected across the Git host, catalog, and provisioning API:

- `CODEOWNERS`, merge-permission groups, and branch protection matching the repository.
- Catalog `spec.owner` or equivalent field verified against real identity groups.
- API authorization allowing only owners or delegates to provision resources; never trust a raw `ownerTeam` string sent by callers.
- Least-privilege CI/CD accounts and secrets scoped per environment.
- Provider/admission policies blocking unauthorized actions even if repository pipelines are altered.

## 4. Sources of Truth and Lineage to Know Which Repos Need Updates

You cannot support upgrades across hundreds of repositories without knowing how each repo was created, which components it currently uses, and who owns it.

### Three Information Categories to Track

| Category | Typical Values | Authoritative Source |
| --- | --- | --- |
| **Service identity** | Service ID, owner, lifecycle, repo URL | Catalog + organizational identity/registry |
| **Creation lineage** | Template ID, template version, timestamp, operation ID | Scaffolder audit + non-sensitive metadata |
| **Current dependencies** | CI workflow, SDK, chart/module, base image versions | Actual manifests, lockfiles, digests, and inventory |

A minimal metadata file can be generated:

~~~yaml
# template.lock.yaml - illustrative internal schema, not a Backstage standard
template:
  id: node-http-service
  version: 2.1.0
  createdBy: internal-developer-platform
service:
  canonicalName: orders-api
  ownerRef: group:default/team-checkout
~~~

This file records only **what scaffolded the repo**. When an application team upgrades CI, SDKs, or IaC modules, current versions must be read from **live references** in workflows, manifests, lockfiles, or deployment systems; never treat `template.lock.yaml` as runtime state.

### Checking Metadata Consistency

After repository creation, the platform should confirm the repo URL, catalog ref, and owner match actual provider responses. Over time, periodic inventory checks can uncover:

- Catalog lists one owner while Git permissions moved to another team.
- Repo is archived or deleted while the catalog still marks it `production`.
- Workflow/SDK references an end-of-support version.
- Manifest declares a newer chart version while the cluster still runs an older release.
- Recorded template version differs from current dependency versions—**this is normal**, not an error by default.

Distinguish **configuration drift** (live state differs from desired state), **version lag** (pending component upgrade), and **intentional customization** (deliberate divergence). Each requires a different response.

## 5. Classifying Events That Trigger Update Responsibilities

Not every change carries the same urgency or owner.

| Event | Action Required | Executing Owner | Coordinating Parties |
| --- | --- | --- | --- |
| New template version released | Update template registry, changelog, migration guide | Platform | Template user groups |
| Reusable workflow bugfix | Release new version/pin, propose PRs to affected repos | Platform | Service owners verify CI |
| Telemetry SDK major upgrade | Document breaking changes, run contract tests, open cohort PRs | Platform / SDK owner | Service owners |
| App dependency CVE | Assess exposure, bump version, test, and release | Service owner | Security / platform per scope |
| Platform base image CVE | Publish patched image and rebuild instructions | Platform / image owner | Service owners rebuild/redeploy |
| New production policy | Announce deadline, assess impact, enable enforcement | Policy authority + platform | Service owners / SRE |
| Service-specific config change | Edit repo and review per team workflow | Service owner | Platform if standard-dependent |
| Shared runtime API change | Preserve compatibility and canary rollout | Platform API owner | Consumers and SRE |
| Owning team transfer | Update catalog, repo access, resources, on-call | Outgoing/incoming owners via handoff | Platform / identity |
| Service retirement | Notify dependents, drain traffic, archive, revoke resources/secrets | Service owner | Platform, Security, SRE |

Each event type needs a **trigger, priority level, policy deadline, notification channel, approver, and completion evidence**. Avoid running a nightly cron job blindly bumping every dependency without regard for production impact, API compatibility, or change authority.

## 6. Choosing How to Deliver Post-Creation Updates

Platform teams can use several distribution channels depending on the component's nature.

| Update Mechanism | Best Suited For | Pros | Cons |
| --- | --- | --- | --- |
| **Update source template only** | New services, sample docs | Zero disruption to running repos | Existing repos stay unchanged |
| **Versioned reusable component** | CI workflows, SDKs, Helm/Terraform modules | Single source, cohort-based upgrades | Requires inventory and pinned refs |
| **Automated pull requests** | Dependencies, workflow refs, standard files | Owners inspect diffs and run checks | Can conflict with custom edits |
| **Codemods / migration scripts** | API changes, layouts, field renames | Applies structured repetitive changes | Needs deep testing and review |
| **Central enforcement** | IAM, quotas, admission, repo rulesets | Enforced where resources are allocated/used | Wide blast radius; needs rollout/exceptions |
| **Runtime service rollout** | Secret, identity, policy, telemetry backends | Consumers manage zero local upgrades | Concentrated failure risk; requires SLOs & compatibility |
| **Notice + manual migration** | Complex breaking changes, bespoke services | Owners control fine details | Slow adoption and higher drift |

**Critical decision:** should an update **only propose a change**, **auto-merge within pre-approved rules**, or **enforce centrally at a control plane**? Authority must be pre-defined in organizational policy and repository permissions. Never infer from "platform owns the template" that platform has implicit permission to merge or deploy applications.

### A Simple Selection Rule

- If the change **affects application behavior**, prefer PRs so the service owner reviews, tests, and controls release.
- If the change **is a mandatory policy**, enforce at the control plane/provider with notices and an explicit exception flow.
- If the change **is in a shared runtime service**, the provider must ensure contract compatibility, canary rollouts, and rollbacks.
- If the change **only affects new project scaffolding**, release a new template version and separately decide whether to offer migration PRs to older repos.

## 7. Versioning, Compatibility Support, and Update Commitments

To avoid vague promises, every referenced component needs a **versioned support contract**.

### Details to Publish

1. **Component ID and owner:** which team releases and supports `node-ci`?
2. **Versioning scheme:** protected Git commit SHA/tag, SemVer package, module version, or API version.
3. **Compatibility matrix:** which runtimes, templates, providers, and versions are tested together.
4. **Support window:** which versions remain supported, deprecation timelines, and upgrade paths.
5. **Changelog:** behavior changes, bug fixes, security impacts, and migration steps.
6. **Rollback:** how to revert to the prior version, and whether data/infra needs separate rollback steps.
7. **Escalation:** who responds if an upgrade fails and expected support SLAs.

Illustrative **compatibility matrix**:

| Component | Current Version | Proposed Version | Upgrade Condition |
| --- | --- | --- | --- |
| Template `node-http-service` | 2.1.0 | 2.2.0 | Applies to new repos only; older repos need migration PRs if relevant |
| Workflow `node-ci` | 3.2.1 | 3.3.0 | CI passes with the repo's Node/toolchain version |
| SDK `telemetry-node` | 1.4.2 | 1.5.0 | Contract, trace/log formats, and resource usage verified |
| Terraform module `kubernetes-service` | 4.1.0 | 4.2.0 | `plan` shows no unintended resource changes; environment approval obtained |
| Platform API `provisioning/v1` | v1 | v1 (compatible) | Contract tests, canaries, timeouts/retries observed |

**SemVer** communicates compatibility intent but never replaces behavioral testing. An SDK patch can change latency or logging volume. In IaC, a minor bump can alter live resources even without input API changes; always inspect plan/diff.

### Pinning vs. Floating Latest Versions

Pinning commit SHAs or digests guarantees reproducibility at the cost of potentially missing patches. Tracking `main` or mutable tags lowers patch latency but increases blast radius. For CI, modules, and production artifacts, use **approved immutable pins paired with automated upgrade PR bots** driven by schedule or urgency. Whenever central rollouts occur, document authority, compatibility testing, and rollback plans.

## 8. Upgrade Workflow for Existing Projects

A unified workflow must connect component publishers with repository owners without relying on developers remembering to read changelogs.

~~~mermaid
sequenceDiagram
    participant P as Platform / Component owner
    participant I as Inventory / Bot
    participant O as Application owner
    participant C as Service CI / Policy
    participant D as Deployment
    P->>I: Publish version, compatibility, advisory
    I->>I: Find repos using affected version
    I->>O: Open PR with diff + upgrade guide
    O->>C: Review, run tests and policies
    C-->>O: Verification results
    O->>O: Approve merge per repo permissions
    O->>D: Deploy per release policy
    D-->>I: Record version/runtime outcome
    I-->>P: Report adoption and remaining gaps
~~~

### Step-by-Step Execution

**Step 1 — Discovery.** Triggers include new releases, security advisories, policy updates, or incidents. Inventory locates repos actually consuming the affected artifact/version rather than assuming from the original template alone.

**Step 2 — Impact triage.** Assess security severity, compatibility, urgency, environment tier, and change authority. Prioritize exposed production services using real inventory data rather than guessing from repository names.

**Step 3 — Propose changes.** Bots open PRs updating version/lockfiles or running narrowly scoped codemods. PRs should state rationale, old/new versions, diff, changelog, impact, checks run, rollback steps, and any deadline.

**Step 4 — Verification.** CI runs unit/integration, policy, security, build, and smoke checks. For SDKs, observe canary metrics/logs. For Terraform/Helm, present plan/diff to authorized approvers.

**Step 5 — Review and approval.** Service owners remain accountable for application behavior. Platform owners support contracts; Security joins for exceptions or high-risk patches. Automation auto-merges only where explicit policy and repo permissions permit.

**Step 6 — Cohort rollout.** Canary select repos or environments first while monitoring errors, latency, health, and resource usage. Never deploy all applications simultaneously merely because an upgrade PR merged.

**Step 7 — Record and close.** Inventory verifies the source version and **running runtime version** (where needed), updating PR/advisory statuses and open exceptions.

**Step 8 — Recovery on failure.** Code/CI changes can be reverted by commit and redeploying the previous artifact; database schemas or stateful IaC changes may require carefully planned roll-forward or approved recovery procedures.

### Anatomy of a Helpful Upgrade PR

~~~markdown
## Update platform-node-ci: 3.2.1 → 3.3.0

**Reason:** adds dependency audit check and fixes Node 22 caching bug.

**Scope:** updates reusable workflow revision in .github/workflows/ci.yml.

**Verification:** generated-project build, unit tests, workflow policy, and
token permission checks all passed on the PR branch.

**Impact:** no business code changes; does not trigger production deployment.

**Rollback:** revert PR to restore the previously pinned revision.

**Owner:** team-checkout; component support: platform-team.
~~~

This example represents an actionable reviewable proposal, not a live CI result from a specific repository.

## 9. Role of Automation: Proposing Updates, Detecting Drift, and Tracking Deadlines

Manual tracking breaks down as repository counts grow. An IDP can run bots or scheduled workflows to:

- Collect inventory of CI workflow, SDK, base image, chart/module, and policy schema refs.
- Flag outdated versions, matching CVEs, and end-of-support contracts.
- Open upgrade PRs automatically for eligible components without overwriting app-team customizations.
- Assign reviewers matching catalog owners and Git permissions.
- Test against representative repos or generate migration previews.
- Send deadline reminders, aggregate open items, and escalate per policy.
- Track approved exceptions with approver, rationale, and expiration date.
- Measure elapsed time from release/advisory to adoption or remediation.

### Avoiding a Stale Secondary Source of Truth

If inventory stores SDK versions in a separate database and a repository updates its lockfile before the crawler runs, the two diverge temporarily. Record **collection timestamps**, source file paths, and mark stale data as "unverified." For runtime, live deployment state—not just the main branch—is the evidence for what is running.

### Illustrative Inventory Record Schema

~~~json
{
  "catalogRef": "component:default/orders-api",
  "repository": "example-org/orders-api",
  "owner": "group:default/team-checkout",
  "template": {"id": "node-http-service", "createdWith": "2.1.0"},
  "dependencies": [
    {"id": "node-ci", "version": "3.2.1", "source": ".github/workflows/ci.yml"},
    {"id": "telemetry-node", "version": "1.4.2", "source": "package-lock.json"}
  ],
  "observedAt": "2026-12-01T09:00:00Z"
}
~~~

This schema is **illustrative and custom-designed**, not a Backstage or GitHub standard. In real implementations, Git refs may be commit SHAs requiring resolution back to releases; never record guessed versions without reliable mapping.

## 10. Responsibilities During Urgent Security Updates

Urgent patches expose every gap in an ownership contract. Suppose a base image or logging SDK has a critical vulnerability. The platform team can release a fix, **but cannot assume every repo will update and redeploy immediately**.

### Coordination Workflow

1. **Confirm scope:** identify affected components/versions, consumers, attack paths, and exposure. Security sets priority per organizational policy.
2. **Prepare fix/mitigation:** component owner publishes a patched version, workarounds, compatibility notes, and tests; temporary network/policy mitigations may apply.
3. **Identify owners and notify:** inventory links repos to accountable owners and responders, communicating policy-approved remediation deadlines.
4. **Propose tested PRs:** update dependency, workflow, or base image; rebuild and verify the vulnerable component is gone from the dependency tree and runtime artifact.
5. **Roll out and verify:** service owners deploy per environment policy; platform/security track adoption and verification results. For shared runtime services, the platform performs canary/rollback on the provider side.
6. **Escalate or grant exceptions:** if a service cannot upgrade on time, evaluate mitigations, risk sign-off, time limits, and revised deadlines; never mark "patched" merely because a PR was opened.

### "PR Opened" Is Not "Risk Mitigated"

| Evidence | Valid Claim |
| --- | --- |
| Platform published patch | Fix is available to consumers |
| Bot opened PR | Consumer received upgrade proposal |
| PR merged | Application branch contains patched version |
| CI built artifact cleanly | New artifact passed static/unit verification |
| Deployment runs patched digest/version | Target environment is running patched code |
| Scans and live checks confirm | Risk mitigated within tested scope |

During emergencies, an organization may authorize central teams to mandate changes or block deployments/traffic per policy; however, that authority, approval flow, and audit logging must be pre-defined rather than improvised from platform Git admin access.

## 11. Handling Shared Component Incidents: Overlapping Scope Without Ambiguity

A broken reusable workflow can fail hundreds of CI pipelines. A breaking platform API change can disrupt services that never touched their own source code. A template bug in a newly generated service may surface only on first run.

### Classifying Incident Sources

| Symptom | Primary Owner to Fix Root Cause | Service Owner's Action |
| --- | --- | --- |
| Newly generated service misses build file | Platform / template owner | Report bug with template/version and repro steps |
| New reusable CI workflow fails widely | Workflow owner | Pin/revert ref if permitted, report impact |
| Telemetry SDK spikes CPU across services | SDK / platform owner | Temporarily roll back SDK/deploy, monitor performance |
| Business route returns wrong data | Application owner | Investigate, fix, and deploy |
| Provisioning API or secret manager outage | Platform service owner | Mitigate per runbook, report incident |
| Catalog owner/group mismatch | Service owner + identity/catalog owner | Verify permissions and align metadata |
| New admission rule blocks valid workloads | Policy owner + platform enforcement owner | Provide manifest, impact, and exception request |

Never reflexively blame the service owner for every failure inside an app repo, nor blame the platform team for every incident mentioning "platform." **Root cause and ownership boundaries differ from whoever sees the alert first.**

### Incident Coordination Flow

~~~mermaid
flowchart TD
    A[Detect CI / runtime failure] --> B[Gather owner, version, impact]
    B --> C{Where is the root cause?}
    C -->|Business code| D[Application team resolves]
    C -->|Shared component| E[Platform component owner resolves]
    C -->|Policy/provider| F[Control plane / Security / SRE coordinate]
    D --> G[Mitigate, test, roll out]
    E --> G
    F --> G
    G --> H[Readback and confirm recovery]
    H --> I[Postmortem + update template/contract]
~~~

Incident guides should specify how to surface **template version, component versions, operation ID, commit SHA, CI run, catalog ref, and environment**. Logs must be scrubbed of secrets and sensitive data before sharing.

## 12. Drift, Intentional Customization, and Team Autonomy

After repo creation, product teams naturally adjust pipelines, app layout, timeouts, probes, or docs to fit real requirements. An update system must not treat every divergence from the latest skeleton as an error.

### Three Types of Divergence

| Type | Example | Handling |
| --- | --- | --- |
| **Accidental drift** | CI drops mandatory scan due to copying stale file | Open PR to restore and enforce at Git host/policy |
| **Supported customization** | Worker adds custom integration test job | Preserve custom edits, upgrade only targeted component |
| **Approved exception** | Specialized workload needs custom limits | Record approver, rationale, scope, and expiration |

Platform teams should design **extension points** into templates from day one: dedicated test folders, controlled flags, values schemas, extra job hooks, or plugin interfaces. That lets teams extend safely without forking entire shared workflows or modules.

### Drift Detection Does Not Mean Blind Overwriting

Automation can compare repositories against current policies and open PRs, whereas blindly overwriting local files risks wiping customizations and breaking apps. Well-designed updates should:

- Modify only files or code blocks owned under automation contracts.
- Present clear diffs, preserve history, and highlight conflicts.
- Detect manual edits and route to human review when safe merging is uncertain.
- Support explicit rejection with valid rationale or time-bound exceptions.
- Verify via real tests rather than just diffing snapshots against newer templates.

For mandatory policies, enforce at **authoritative control points** (repo settings, provider admission) rather than trusting that a YAML file inside a repo will never be edited.

## 13. Ownership Changes, Transfers, Archiving, and Service Decommissioning

Update responsibilities persist across organizational changes. When the Checkout team splits, `orders-api` may move to another team; updating the catalog is necessary but **insufficient**.

### Ownership Transfer Checklist

1. Confirm the receiving team accepts accountability for the app, data, alerts, and costs.
2. Update owner in the catalog and identity/group directory; verify entity existence.
3. Transfer repository permissions, `CODEOWNERS`, branch review rules, and CI/CD access per approved workflow.
4. Update infrastructure permissions, secret managers, registries, cloud roles, and cost attribution.
5. Update on-call rotations, dashboards, runbooks, contact routes, release schedules, and escalations.
6. Hand over upgrade backlogs, open vulnerabilities, active exceptions, and in-flight migrations.
7. Re-verify effective access and revoke legacy permissions after transition completes.

### Decommissioning a Service

Owning teams decide when to retire a service based on product need and consumer impact; platform teams assist with deregistering catalog entries, environments, and resources within their authorization scope.

| Stage | Activities | What to Verify |
| --- | --- | --- |
| `deprecated` | Warn consumers, publish migration path | Dependents identified and notified |
| Drain traffic | Update routes/DNS, monitor and keep rollback ready | No critical requests unexpectedly dropped |
| Disable CI/deploy | Revoke release permissions per policy | No unexpected deployments triggered |
| Revoke secrets/permissions | Remove credentials, service accounts, IAM roles | Does not break other services sharing access |
| Archive/delete data | Follow retention, backup, and legal rules | Explicit approvals and audit trail recorded |
| Archive repo/catalog | Update lifecycle or remove entity appropriately | Catalog and inventory no longer show active service |

Never automatically delete infrastructure merely because the catalog says `deprecated`. That field is a lifecycle signal; decommissioning requires its own workflow verifying data, dependencies, and deletion authority.

## 14. Standardizing Support Contracts with Ready-to-Use Artifacts

An IDP should tell service creators **who owns what right at handoff**. Contracts can live in the portal, documentation pages, or the generated repository's README.

### Example Support Section in README

~~~markdown
## Ownership and Support

- Service: orders-api
- Owner: group:default/team-checkout
- Repo: https://github.com/example-org/orders-api
- Source template: node-http-service@2.1.0

The application team maintains business code, tests, config, and service deployments.
The platform team maintains templates, shared CI workflows, and shared modules.

### Routine Updates
1. Watch for component upgrade PRs from the platform bot.
2. Review diffs, run tests, and inspect deployment plans if applicable.
3. Merge and release per environment permissions.
4. Verify live status and update runbooks if needed.

### Incidents
- Application bugs: follow the service owner's runbook.
- Shared component bugs: check the component's service catalog entry and platform support channel.
- Policy exceptions: use the organization's risk approval workflow.
~~~

Git URLs, versions, and team names above are examples; templates must render real data and include **searchable support channels** provided by the organization. Never fabricate emails, incident links, or on-call schedules.

### Sample Contract Spec for a Shared Component

~~~yaml
# platform-component-contract.yaml - illustrative INTERNAL schema
componentId: node-ci
ownerRef: group:default/platform-team
distribution: github-reusable-workflow
versionPolicy: pinned-commit
supportedMajor: 3
upgradeMode: pull-request
compatibility:
  nodeMajor: [20, 22]
support:
  releaseNotes: "See the component's catalog documentation"
  escalation: "Look up support info in the service catalog"
~~~

This schema is **illustrative only**, not natively recognized by GitHub, Backstage, or any specific registry. In production, organizations must define storage, schema validation, edit permissions, and synchronization with live refs.

## 15. Measuring Accountability and Update Quality

Platform teams cannot measure only **repositories created**. IDP value also depends on keeping services on the golden path safely upgraded, timely, and disruption-free.

| Metric | How to Measure | Who Should Track |
| --- | --- | --- |
| Owner coverage | % of services with valid owner and support channel | Platform + service catalog owner |
| Dependency inventory coverage | % of repos with observable component versions | Platform |
| Time to upgrade | Component release to PR merge and live deployment | Component + application owners |
| Security remediation time | Advisory to verified fix in relevant environments | Security + owners |
| Upgrade PR success rate | % of upgrade PRs passing CI/policy on first run | Platform / component owners |
| Migration backlog | Repos on end-of-support versions segmented by risk | Platform + engineering leads |
| Exception age | Active/expired exceptions and resolution time | Policy owner |
| Post-upgrade incidents | Incidents or rollbacks following component upgrades | Platform + app/SRE |
| Ownership transfer lead time | Transfer request to aligned permissions and catalog | Identity/catalog + app owners |
| Developer friction | Tickets per 100 upgrades and experience surveys | Platform product owner |

Metrics must separate **newly created repos**, **active repos**, **source versions**, and **runtime versions**. Counting an open PR as a completed upgrade inflates numbers inaccurately. Keep security dashboard visibility scoped by role to avoid exposing unnecessary vulnerability details.

### Interpreting a Scenario

If bots open PRs across 95% of repos yet only 35% merge on time, check for merge conflicts, missing reviewers, flaky CI, or difficult API changes. Focus improvements on migration tooling, compatibility contracts, release cadence, and ownership accuracy rather than spamming reminders.

If repos bump CI refs promptly yet builds break after every update, the shared workflow likely lacks consumer contract tests or breaks versioning promises. That is a platform product quality issue to fix at the source with expanded canary coverage.

## 16. Practical Scenario: Updating `orders-api` Six Months Later

**Context:** `orders-api` was created by `team-checkout` from `node-http-service@2.1.0`. The repo uses reusable workflow `node-ci@3.2.1`, telemetry SDK `1.4.2`, and Kubernetes module `4.1.0`. Platform releases template `2.2.0` alongside a new CI version. Security also issues an internal policy deadline to upgrade the base image.

### Decisions and Actions by Party

**1. Platform releases:** platform tests template `2.2.0` against fixtures, writes release notes, publishes the new version, and recognizes existing repos **are not re-rendered**. The new `node-ci` workflow carries an immutable ref and changelog.

**2. Inventory identifies targets:** bots query the catalog for owners, inspect live workflow/lockfile refs, and filter repos needing upgrades. Repos unaffected by the changed component receive no noisy PRs.

**3. Bots open scoped PRs:** one PR updates the CI workflow ref; another upgrades the base image/dependency and lockfiles. Each PR includes diffs, rationale, test results, and revert steps. If an IaC module changes, the PR attaches a reviewable plan and requires environment approval.

**4. Checkout verifies:** owners review, run CI/tests, and check service behavior impact. Deadline-bound patches follow published priority; if blocked, they request an approved exception with mitigations.

**5. Checkout deploys:** the release pipeline enforces permissions and deploys the verified image digest/version. SRE/owners monitor health, error rates, latency, and telemetry after canary rollout.

**6. Inventory closes the loop:** systems record the new Git ref and deployed version against security requirements; status closes **only after verifying affected environments run the patched artifact**, not merely when the PR merges.

**7. Rollback scenario:** if the new CI fails builds, Checkout can revert the ref and notify platform. If the new base image causes runtime issues, operations rolls back the artifact per runbook and opens a fix PR/incident while tracking the remediation deadline.

### Ownership Design Exercise

Draft a support contract for a new **background worker** template featuring queues, retries, and autoscaling, answering:

1. Who maintains message handler code vs. shared retry/backoff packages?
2. Who can alter consumer concurrency, queue policies, and secret access?
3. If a new telemetry SDK spikes CPU across 20 workers, who fixes the root cause vs. rolls back individual services?
4. If SRE mandates non-root execution for workers, should enforcement live in CI, admission, or both?
5. When a worker changes owner, which metadata, permissions, alerts, and upgrade backlogs must transfer?
6. When a queue module version reaches end of support, how does the system prove all consumers migrated?

Strong answers explicitly identify **final accountable owner**, **executor**, **source of truth**, **policy enforcement point**, **completion evidence**, and **exception path**.

### Post-Creation Contract Acceptance Checklist

- [ ] Template clearly separates one-time generated code, pinned dependencies, and shared runtime services.
- [ ] Handoff identifies service owner, component owners, support routes, and change approvers.
- [ ] Catalog and identity verify ownership; `CODEOWNERS` and repo permissions align.
- [ ] Inventory tracks template version, current component refs, and runtime versions where needed.
- [ ] Every component publishes a contract, compatibility matrix, changelog, support window, and rollback plan.
- [ ] Appropriate update mechanisms exist: template releases, PRs, module versions, policies, or runtime rollouts.
- [ ] App updates are tested, reviewed, and deployed under repo/env permissions without wiping valid customizations.
- [ ] Security updates define triage, deadlines, owners, mitigations, and remediation evidence.
- [ ] Clear intake and escalation workflows handle shared component incidents between platform and service owners.
- [ ] Safe procedures exist for owner transfers, deprecation, archiving, and resource/data cleanup.
- [ ] Metrics measure adoption, upgrade lead time, exception age, rollbacks, and developer experience.

A project template delivers lasting value when **accountability does not end at the "Create service" button**. In an IDP, the platform team continuously maintains golden paths, publishes shared capabilities, and supports controlled upgrades, while product teams own the safety, behavior, and lifecycle of their services. Clear contracts, accurate inventory, and verified update flows preserve both developer autonomy and organizational operational standards as the system scales.
