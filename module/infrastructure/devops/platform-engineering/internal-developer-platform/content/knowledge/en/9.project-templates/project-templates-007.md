# Distinguishing Template Version Upgrades from Upgrading Previously Generated Projects

## 1. Two Distinct Activities in an Internal Developer Platform Lifecycle

In an **Internal Developer Platform (IDP)**, project templates form part of the golden path enabling developers to self-serve repositories, applications, pipelines, deployment configs, service catalog entries, and observability. Whenever the platform team improves a template, a recurring question arises: **do projects created earlier automatically upgrade?**

The answer depends on how each component is distributed:

- **Upgrading a template version** updates the blueprint and scaffolding tooling so future project creations receive new skeletons, defaults, and contracts.
- **Upgrading an existing generated project** modifies a specific repository or workload that already has an owner, commit history, data, dependencies, and live runtime state.
- **Upgrading a shared component** releases a reusable workflow, SDK, Terraform module, Helm chart, or platform service referenced by many projects. Its impact depends on version pinning and rollout mechanisms.

These three activities are related but **do not happen automatically together**. Specifically, a template acts as a "one-time creation blueprint" for files rendered into source code; changing the blueprint tomorrow does not rewrite source code created yesterday.

For example, on day one the Checkout team creates `orders-api` using `node-http-service@2.1.0`. Six months later, the Platform Team releases `node-http-service@2.2.0` adding dependency checks, an improved `Dockerfile`, and revised telemetry config. `orders-api` keeps its existing files, dependency versions, and workflows unless a **separate update workflow** modifies the repository or runtime components it consumes.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish source template versions, generated snapshots, shared components, and deployed artifacts.
2. Determine which changes apply only to new projects, which require migrations for older projects, and which affect runtime directly.
3. Design template lineage tracking and inventory across repositories using the golden path.
4. Choose the right upgrade strategy: PRs, codemods, dependency bumps, module updates, policy changes, or shared service rollouts.
5. Design compatibility testing, canaries, rollbacks, error handling, and responsibility boundaries.
6. Measure real upgrade progress rather than simply counting published template releases.

## 2. Four Version Layers to Distinguish

A single service in an IDP carries multiple independent versions. Storing only `templateVersion` and treating it as "the version of the whole service" leads to false conclusions.

| Layer | Example | Who Changes It? | What Does It Represent? |
| --- | --- | --- | --- |
| **Source template** | `node-http-service@2.2.0` | Platform / template owner | Blueprint and contract for future creations |
| **Generated repository** | Repo `orders-api` created from `2.1.0` | Service owner | Concrete source history, potentially customized |
| **Referenced shared components** | `node-ci@3.4.0`, SDK `1.5.0`, IaC module `4.2.0` | Component owner releases; repo owner bumps ref | Dependencies and workflows declared in repo source |
| **Live artifact/runtime** | Container image digest, release revision, cluster resource | Deployment controller and release approvers | Exact version running in an environment |

These numbers can diverge **completely legitimately**. A repo generated from template `2.1.0` may run telemetry SDK `1.7.0` even though the latest template is `2.4.0`. It may also hold commits evolving project layout well past the original skeleton.

A good inventory system never forces all versions to match one number; it records **each version with its evidence source and observation timestamp**.

### Version Dependency Diagram

~~~mermaid
flowchart LR
    T1[Template v2.1] -->|Scaffolded at t0| R1[Repo orders-api]
    T2[Template v2.2] -->|Scaffolded at t1| R2[Repo billing-api]
    T2 -.->|Open migration PR only if needed| R1
    R1 -->|References pinned revision| W1[Reusable CI v3.2]
    R2 -->|References pinned revision| W2[Reusable CI v3.4]
    R1 -->|Builds image digest D1| A1[Artifact D1]
    A1 -->|Deployed| P1[Production running D1]
    R1 -.->|Merge PR + build + deploy| A2[Artifact D2]
~~~

The arrow from a newer template to an older repo is a **conditional migration action**. No default sync propagates edits between them once data has been rendered into standalone files.

## 3. Illustrative Timeline: Before and After a Template Changes

Suppose an initial template creates Node.js apps:

| Time | Template Registry | Existing Repo `orders-api` | New Repo `billing-api` |
| --- | --- | --- | --- |
| **t0** | `node-http-service@2.1.0` active | Created with CI v3.2, SDK v1.4, Dockerfile A | Does not exist yet |
| **t1** | Releases `2.2.0` with CI v3.4, SDK v1.5, Dockerfile B | Still has CI v3.2, SDK v1.4, Dockerfile A | If created now, receives new defaults |
| **t2** | `2.2.0` remains supported | Bot opens PR bumping CI/SDK; owner reviewing | Already has CI v3.4 and SDK v1.5 |
| **t3** | No extra template release needed | PR merged, CI passes, new artifact built | Unchanged |
| **t4** | Unchanged | Production deploys new artifact and verifies | Unchanged |

At `t1`, **the template upgraded cleanly, yet zero existing projects upgraded**. At `t3`, `orders-api` updated source code; if production still runs the old image, the upgrade **is not yet live in production**. Only after `t4` is there runtime evidence of the patched artifact.

### Impact Matrix When a Template Changes

| Change in New Template | New Projects | Existing Generated Projects | What to Do to Apply to Existing Projects? |
| --- | --- | --- | --- |
| Add `.editorconfig` | Receives new default | Does not appear automatically | PR adding file if valuable |
| Fix insecure `Dockerfile` | Receives fix | Continues using local copy | PR/codemod and rebuild image |
| Update sample `README.md` | Receives new guide | Keeps existing runbook | PR updating guide while keeping custom sections |
| Upgrade SDK package | Receives new default version | Keeps old lockfile and image | Dependency PR, test, build, deploy |
| Upgrade reusable CI workflow | Receives new ref | Keeps old pinned ref | PR bumping ref; re-run CI |
| Change policy on self-service API | New requests obey new policy | Existing repo code unchanged | Define enforcement scope; handle exceptions for existing resources |
| Roll out secret manager backend | Uses new backend | May impact running clients | Compatibility tests, canaries, SLOs, platform rollback |

This matrix avoids vague claims like "fixed in the template so every service is safe." Scope is clear only when you know where a change lives and how it is enforced.

## 4. Templates Are Versioned Products, While Repositories Have Independent Lifecycles

A template needs an **owner, input/output contract, release versions, changelog, support status, and test suite**. Each generated repository also has its own owner, Git history, pull requests, dependencies, deployment environments, and release cadence.

### Three Content Categories Inside a Repo

1. **One-time initialized content:** `src/`, `test/`, `README.md`, `catalog-info.yaml`, or rendered configs. Once created, this is service code and may be customized for business needs.
2. **Versioned references:** reusable workflows, Terraform/Helm modules, SDK packages, container base images. The repo declares versions; implementations reside externally.
3. **Centrally managed integrations:** access controls, admission policies, secret managers, service catalog backends, registries, or self-service APIs. Some changes take effect centrally without touching repos.

**Ownership does not transfer wholesale with the template.** The Platform Team owns skeleton and shared component quality; Service Owners own correctness, repo updates, releases, and app operations; Security/Policy Owners own mandatory standards.

### Why You Should Never "Re-Scaffold" Directly Over Existing Repos

Suppose `orders-api` has added dozens of business modules and customized its `Dockerfile`. Running template `2.2.0` and overwriting files could wipe out business logic, alter scripts, break paths, overwrite catalog owners, and drop secret configs. Even if Git allows reverts, unintended changes may already ship.

Upgrading older repos requires **contract-aware change analysis and migration** with diffs and tests—never treat a live repository like an empty directory.

## 5. Setting a Template Versioning Policy

No single versioning convention fits every organization. **Semantic Versioning** helps if the platform team clearly defines what constitutes a breaking change.

| Change Type | Example | Treatment in Version Contract |
| --- | --- | --- |
| Minor bugfix, unchanged input/output | Fix escaping bug in README | Can be patch; still requires render tests |
| Compatible optional feature | Add supported telemetry option | Can be minor if existing rules remain intact |
| Change required parameters | Add mandatory `ownerCostCenter` | Treat as breaking change; migration or new API version |
| Significant layout change | Rename `src/`, CI scripts, build paths | Potentially major; requires release notes |
| Drop old runtime | End support for older Node version | Breaking for dependent consumers |
| Raise mandatory security baseline | Disallow public repos for internal data | Policy carries its own lifecycle and effective date |

**SemVer does not replace a support contract.** A patch can alter logging behavior or performance; a minor Terraform module bump can produce significant resource diffs. Explicitly state tested versions, end-of-support versions, and processes for incompatible changes.

### Illustrative Template Metadata

~~~yaml
# template-release.yaml - illustrative internal schema
id: node-http-service
version: 2.2.0
owner: group:default/platform-team
lifecycle: active
contract:
  apiVersion: v2
  supportedWorkloads: [http-service]
  supportedRuntimeMajors: [22, 24]
migration:
  from:
    - "2.1.x"
  guide: "catalog://templates/node-http-service/migration-2.2"
~~~

This is an **illustrative organization-defined spec**, not a standard schema for any specific scaffolder, Git provider, or service catalog. Before adoption, choose a real format, registry source, and validation mechanism.

### Do Not Mistake Version Numbers for Automatic Migration Capability

A tag `v2.2.0` identifies **one published release**. It does not contain automatic code transformations for every repository ever generated. Supporting upgrades from `2.1.x` to `2.2.0` requires a migration plan or tooling capable of inspecting consumer structure, dependency versions, and customizations.

## 6. Recording Creation Lineage and Current State

To know which older projects require action, the IDP must link **template lineage** with live inventory of repos and running resources.

### Repo Creation Lineage

After project creation, a file can record:

~~~yaml
# template.lock.yaml - non-sensitive metadata
template:
  id: node-http-service
  version: 2.1.0
  source: internal-developer-platform
service:
  name: orders-api
  ownerRef: group:default/team-checkout
~~~

This records only **origin at scaffold time**. Never overwrite `template.version` to `2.2.0` just because a package updated: the repo was still created from `2.1.0`. If tracking migrations, maintain a separate **migration history** with per-step evidence rather than rewriting creation history.

### Inventory Fields to Track

| Field | Authoritative Source | Purpose |
| --- | --- | --- |
| `catalogRef`, owner, lifecycle | Catalog / identity | Identify accountable team |
| Repo URL, branch/revision | Live Git host | Locate repo and active commit |
| Source template/version | Scaffolder audit + metadata | Identify cohorts needing migrations |
| CI workflow ref | Workflow file in repo | Know exact invoked workflow version |
| Package dependencies | Manifest + lockfile | Inspect resolved dependency tree |
| IaC module/chart ref | Approved IaC/lock files | Know desired infrastructure version |
| Image digest / release revision | Registry + deployment controller | Know actual running artifact |
| `observedAt`, source | Collector / inventory | Judge data freshness |

Inventory must separate **desired state** in Git from **observed state** at runtime. If `main` updated a dependency while production has not rolled out, reporting "fully patched" is inaccurate.

### Sample Inventory Record

~~~json
{
  "catalogRef": "component:default/orders-api",
  "owner": "group:default/team-checkout",
  "repository": "example-org/orders-api",
  "createdFromTemplate": {
    "id": "node-http-service",
    "version": "2.1.0"
  },
  "currentReferences": {
    "ciWorkflow": "node-ci@3.2.0",
    "telemetrySdk": "1.4.2",
    "infrastructureModule": "4.1.0"
  },
  "deployment": {
    "environment": "production",
    "artifactDigest": "sha256:<digest-from-provider>"
  },
  "observedAt": "2026-12-01T09:00:00Z"
}
~~~

This JSON is **illustrative**, and the digest string is a format placeholder. In production, read digests/URLs from providers and avoid claiming real state without readback. If inventory data is stale or unidentifiable, show `UNKNOWN` or "unverified" instead of guessing versions from folder names.

## 7. Releasing a New Template Version

Upgrading a template means **shipping a platform product release**. The platform team must prove the release generates working projects, preserves contracts, and meets organizational standards.

### Recommended Release Workflow

1. **Define changes:** document bugs/features/policies addressed, target users, affected files, and contract changes.
2. **Select version and compatibility:** assign patch/minor/major per internal rules, list supported runtimes/stacks, and note deprecations.
3. **Render fixtures:** generate projects across baseline inputs, boundary inputs, workload types, and supported deploy/no-deploy modes.
4. **Verify artifacts:** parse YAML/JSON and validate placeholders, catalog owners, CI workflows, permissions, and infra configs.
5. **Build/test generated projects:** clean lockfile install, lint, unit/integration tests, build, and sandbox runtime smoke tests where appropriate.
6. **Run security/policy gates:** secret scans, dependency scans, CI permissions, IaC/admission policies, and supply-chain checks.
7. **Canary new project creation:** test in sandbox Git/catalog/provisioning; verify real repos, pipelines, catalog, and links.
8. **Review and publish:** publish to template registry with changelog, owner, support info, and upgrade notes.
9. **Monitor:** track creation success, first green build rate, support tickets, and failures by template version.

~~~mermaid
flowchart LR
    A[Template PR] --> B[Render matrix]
    B --> C[Build, test, policy]
    C --> D[Sandbox creation]
    D --> E{Meets output contract?}
    E -->|No| F[Fix and re-verify]
    F --> B
    E -->|Yes| G[Publish template version]
    G --> H[New projects use new version]
    G --> I[Assess migration needs for old repos]
~~~

The final step **assesses** impact on existing repos rather than auto-upgrading them. If a release fixes a vulnerability inside a file previously copied into 200 repos, platform work is not finished just because Template CI passed.

### What Release Notes Must Answer

Good release notes for `node-http-service@2.2.0` cover: change summary, compatibility range, runtime/toolchain versions, fixed bugs, new policies, diffs in generated repos, whether existing repos are affected, which components to upgrade, test/rollback steps, and support links. Service owners can then evaluate migrations based on real impact rather than version numbers alone.

## 8. When Should Existing Projects Be Upgraded?

Not every template improvement warrants backporting to older repos. Prioritize based on **risk and benefit**, not version number gaps.

| Change | Should It Apply to Existing Repos? | Decision Criteria |
| --- | --- | --- |
| Security fix in Dockerfile or dependency | Usually yes, by severity | CVE severity, runtime exposure, available patch |
| Tighten CI permissions from broad to minimal | Usually yes | Verify jobs do not genuinely need old scopes |
| Fix critical rollback or alerting flaw | Worth evaluating | Reliability requirements and target environments |
| Update sample README intro | Optional | Do existing repos already have good docs? |
| Add new template for another language | Not applicable | No impact on existing repo needs |
| Reorganize folders for aesthetics | Usually unnecessary | Migration cost and developer disruption |
| Upgrade end-of-support runtime | Requires planned migration | Support window, dependency compatibility, security |
| Mandatory catalog schema change | Yes, within transition window | Schema validity, backward compatibility, owners |
| Add shared telemetry module | Depends on observability contract | Operational value, overhead, support timeline |

A practical prioritization uses three tiers: **mandatory for policy/security**, **recommended for reliability/support**, and **optional for DX improvements**. Each tier has different deadlines and support flows; avoid treating every minor improvement as an urgent production mandate.

### A Four-Question Decision Check

Answer four questions:

- **Is the bug or vulnerability present in existing repos/runtimes?** If not, do not open PRs solely because a newer template exists.
- **Is the changed piece a snapshot or a referenced dependency?** Snapshots need diffs/migrations; dependencies can bump refs/lockfiles.
- **Does it break existing contracts or data?** If so, plan staged migrations and deep integration testing.
- **Who holds merge/deploy authority and risk sign-off?** Mandatory patches still flow through approved, audited channels.

## 9. Approaches for Upgrading Previously Generated Projects

Pick the **smallest appropriate delivery mechanism** instead of recreating repositories.

### 9.1. Upgrading Dependencies via Pull Request

Suitable for logging SDKs, client libraries, base images, or pinned reusable workflows. Bots or platform engineers update the version/ref and lockfile, open a PR, and assign service owner reviewers. CI runs unit/integration, compatibility, and policy checks before merge.

~~~diff
- "@example/telemetry-node": "1.4.2"
+ "@example/telemetry-node": "1.5.0"
~~~

This is an illustrative `package.json` diff. Real package upgrades must update lockfiles, check transitive dependencies, and rebuild/release images; editing a manifest alone does not change production.

### 9.2. Upgrading Reusable Workflows

Repositories invoke central platform workflows via immutable refs. A PR swaps the controlled SHA/tag; remaining jobs and token scopes stay tested in the consumer repo. Cohorts can roll out gradually to limit simultaneous blast radius.

~~~yaml
# .github/workflows/ci.yml - example calling a reusable workflow
name: Service CI
on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    uses: example-org/platform-workflows/.github/workflows/node-ci.yml@0123456789abcdef0123456789abcdef01234567
    permissions:
      contents: read
~~~

The SHA above is a **dummy value illustrating syntax**; real versions must reference approved commits with proper workflow/registry sharing permissions. Publishing a new workflow version **does not automatically rewrite** the commit in this file.

### 9.3. Codemod Migrations

Used when APIs, code structures, or config keys change. Codemods should target AST/parsers whenever possible rather than repo-wide string replacement. They must be idempotent, preserve customizations, preview diffs, and flag unhandled cases.

For instance, migrating from `telemetry.init()` to a new factory alters imports and initialization—a behavioral change requiring unit/integration tests. Never label a simple regex search-and-replace as "safe across all repos."

### 9.4. Upgrading Infrastructure Modules

Terraform modules and Helm charts are versioned. PRs bump refs/chart versions and run validate, plan/diff, and policy-as-code checks; authorized owners approve resource changes. If a module change could destroy or replace a database, inspect plans carefully and enforce data protection steps.

### 9.5. Central Policy Enforcement

Mandatory rules such as resource creation rights, registry allowlists, quotas, or admission belong at the control plane/provider. Policy updates can govern older services **without editing templates**, provided rollouts classify affected services, notify owners, measure violations, and offer time-bound exceptions.

### 9.6. Upgrading Shared Runtime Platform Services

When applications call shared secret managers or service discovery APIs, the platform team deploys backend updates directly. Their duty is preserving backward compatibility, running consumer contract tests, and executing canaries/rollbacks—because individual repos cannot pin backend commits like workflow refs.

## 10. Controlled Migrations Instead of "Forcing Old Repos to Match New Templates"

A migration should clearly state **from which state to which state** and under what safety preconditions. Older repos do not need directory trees identical to the newest template.

### Classifying Differences

| Case | Example | Handling |
| --- | --- | --- |
| **Outdated dependency** | SDK runs a vulnerable version | PR bumping package + lockfile, verify runtime |
| **Missing policy** | CI lacks mandatory scan step | Update workflow and verify real enforcement |
| **Intentional customization** | App has a valid custom Dockerfile | Preserve customization; update only required parts |
| **Unsupported template generation** | Old repo runs end-of-life runtime | Propose migration aligned with support window |
| **Runtime drift** | Git has new chart, cluster runs old chart | Reconcile rollout / GitOps state |
| **Legacy metadata** | Catalog owner ref uses legacy schema | Migrate catalog with permission verification |
| **Unmanaged repo** | Repo lacks active owner or audit trail | Establish ownership before automated edits |

### Three-Way Diffing to Avoid Overwriting Customizations

Where possible, compare:

1. **Base:** file from the template version used at original creation.
2. **Current:** live file in the repo after legitimate customizations.
3. **Target:** desired content from the migration or new component.

Migration tooling can compute a **three-way diff**, keeping developer edits and flagging conflicts. For YAML, source code, or IaC, plain text diffs do not always preserve semantics; combine parsers/ASTs, schemas, and real tests where needed.

~~~mermaid
flowchart TB
    A[Inventory identifies old repo] --> B[Read base, current, target]
    B --> C{Safe automated change?}
    C -->|Yes| D[Open PR with diff + changelog]
    C -->|No| E[Flag conflict, provide manual guide]
    D --> F[Build, test, policy, migration checks]
    E --> F
    F --> G{Owner approves?}
    G -->|Yes| H[Merge and release by environment]
    G -->|No| I[Adjust, grant exception, or defer]
    H --> J[Readback runtime + close inventory]
~~~

If automation detects business files modified outside scope, it should **stop and request review**. The goal is upgrading required capabilities while respecting service owner accountability—not making every repo look identical to a fresh snapshot.

## 11. Migration Tasks Need Their Own Contract

Just like project creation, an **upgrade operation** needs an input/output contract, state tracking, and evidence. Illustrative API payload:

~~~json
{
  "operationId": "upgrade-2048",
  "target": {
    "catalogRef": "component:default/orders-api",
    "repository": "example-org/orders-api"
  },
  "change": {
    "kind": "workflow-update",
    "componentId": "node-ci",
    "from": "3.2.0",
    "to": "3.4.0"
  },
  "strategy": "pull-request",
  "status": "PR_OPEN",
  "pullRequestUrl": "https://github.com/example-org/orders-api/pull/123"
}
~~~

All values are **examples**, not live operations. States may include `DISCOVERED`, `PR_PREPARED`, `PR_OPEN`, `VALIDATING`, `MERGED`, `DEPLOYED`, `VERIFIED`, `BLOCKED`, or `FAILED`. Never report `VERIFIED` merely because a PR was opened.

### Idempotency and Evolving State Over Time

If a bot receives the same advisory twice, it must not open duplicate PRs. Idempotency keys can bind to **repo + component + targetVersion + campaignId**, checking existing open PRs and source revisions before updating. If the source repo moved forward, the bot should rebase/recompute diffs safely rather than blindly re-applying stale patches.

If PR creation fails after pushing commits to a temporary branch, retain the branch/commit and provide retry or bounded cleanup. If a PR merged but deployment failed, never mark the whole upgrade "completely failed" while ignoring merged changes; separate **source updated** from **runtime pending/failed**.

## 12. Managing Compatibility and Breaking Changes

A template release may alter input schemas, outputs, runtimes, or code structure. **Breaking changes** require explicit planning, especially when migrating existing repos.

| Change Type | Before | After | Migration Risk |
| --- | --- | --- | --- |
| Template input | Optional `deploymentTarget` | Mandatory target selection | Legacy automation creating projects may fail |
| CI scripts | `npm run verify` | `npm run lint` + `npm test` | Older repos lack split scripts |
| Node/runtime | Older Node major | Newer Node major | Native addons, builds, and production runtime |
| Telemetry package | `init()` API | `createTelemetry()` API | Application code must change |
| Catalog schema | Plain owner string | Namespaced entity reference | Metadata and permissions may disconnect |
| IaC module | Resource layout A | Resource layout B | Plan may replace stateful resources |
| Platform API | `/v1` | `/v2` | Consumers must migrate before v1 retires |
| Naming convention | Slug allowed underscores | New slugs allow only hyphens | Cannot silently rename repos/catalogs/DNS |

For breaking changes, the platform team must publish a compatibility matrix, migration guide, conversion tools where feasible, representative tests, and deprecation timelines. Application owners verify behavior and roll out per environment.

### Do Not Force Renames on Legacy Projects for New Naming Policies

An IDP may tighten naming rules so **new** projects disallow underscores. However, renaming a running `legacy_orders_api` breaks repository URLs, catalog refs, Docker images, DNS, dashboards, scripts, and consumers. Allow legacy identifiers to persist during a controlled period, using explicit, impact-assessed migration workflows only when renaming is truly justified.

### Databases and Stateful Data

If a new template switches ORMs or database migration tools, you cannot apply it to existing projects by copying files. Plan backward-compatible schema evolution, backups, staging rehearsals, rollout ordering, and realistic rollback/roll-forward paths. **Application rollbacks do not automatically roll back data.**

## 13. Testing Migrations Differs from Testing New Templates

These two workflows require separate test pipelines.

| Test Type | Template Release | Upgrading Existing Repos |
| --- | --- | --- |
| Valid input fixtures | Render new project from scratch | Identify current repo version/shape |
| Generated structure | Validate files from skeleton | Confirm patches preserve valid customizations |
| Build/test | Freshly generated repo passes | **Existing** repo passes post-migration |
| Policy/security | Sample artifacts obey standards | Upgraded repo and live resources obey standards |
| Contracts | Template input/output contract | Old/new contracts, API consumers, CI, runtime |
| Data/IaC state | Clean sandbox, empty resources | Plan against live state, protect data |
| Rollout | Canary new project creation | Canary existing repos/environments |
| Rollback | Revert to supported template version | Revert PR/deploy or roll-forward data per type |
| Ownership | Template owner reviews release | Service owner approves app impact |

A green template test suite **does not prove** migration is safe for older repos, because live repos carry divergent histories and customizations.

### Testing Migrations Against Diverse Input Repo States

Include fixtures representing:

- Freshly generated repo with zero custom code.
- Repo with valid customized README and extra CI jobs.
- Repo pinned to very old dependency versions.
- Repo where refs were already bumped manually.
- Repo missing expected files because it migrated differently earlier.
- Repo with heavily customized manifests requiring manual guidance.
- Repo managing stateful data or live infrastructure.

For codemods, test **idempotency**: running twice creates zero extra changes. Test missing files, unsupported starting versions, and safe conflict handling. For infrastructure, inspect plans/diffs and approvals; never treat clean-sandbox tests as proof that production state will remain untouched.

### BDD Example

~~~text
Given: orders-api generated from node-http-service@2.1.0
And:   repo added team-checkout's custom test:integration script
And:   CI uses node-ci@3.2.0
When:  migration runs to upgrade node-ci to 3.4.0
Then:  only the workflow ref and related config are proposed for change
And:   the app's test:integration script remains intact
And:   the pull request includes a diff and migration notes
And:   repository CI passes all mandatory checks
And:   no auto-deploy occurs if policy requires approval
~~~

## 14. Rollout, Rollback, and Upgrading Under Risk

A buggy **template release** generally impacts only new projects created while that version is active. A buggy **branch-floating shared workflow**, **central policy**, or **runtime service** has a much broader blast radius.

### Cohort Rollout Strategy

1. **Assess scope:** inventory identifies exact affected repos and runtimes.
2. **Canary:** select representative apps with cooperative owners across varied environments and dependencies.
3. **Monitor:** track CI success, runtime errors, latency, resource consumption, telemetry, and support requests.
4. **Expand:** roll out by cohort with batch limits, alerting, and stop criteria.
5. **Complete:** verify source and runtime status across the committed scope.
6. **Feedback loop:** improve migration tooling and template releases from systemic findings.

### Rollback Depends on Update Type

| Target | Typical Recovery | Key Limitations |
| --- | --- | --- |
| Template registry | Unpublish new version, revert to supported version | Does not fix repos already created from faulty version |
| CI workflow ref | Revert PR / re-pin previous ref | If security policy requires new ref, use alternative mitigations |
| SDK/package | Revert dependency and rebuild/redeploy | Data formats or side effects may be incompatible |
| Docker base image | Rebuild from verified base or roll back image digest | Do not leave vulnerable images running if alternatives exist |
| Terraform/Helm | Inspect plan/diff and state; roll back or roll forward | Cannot automatically restore deleted stateful data |
| Platform API | Roll back backend or restore compatibility path | Consumers may already rely on new capabilities |
| Central policy | Adjust rules/exceptions with approval and audit | Never relax mandatory protections without authorization |

A "rollback" is complete only after verifying **actual state** across CI, registries, deployments, or policy engines. Reverting a commit is insufficient if workloads still run an unintended artifact.

## 15. Security and Mandatory Updates

When a vulnerability surfaces in a dependency or configuration generated by older templates, the organization has two parallel tasks:

- Patch the **source template** so future creations are safe.
- Identify **all affected consumers** and roll out fixes to their repositories and runtimes.

The platform team cannot declare remediation complete after finishing only the first task. For example, a base image CVE requires building a safe base image, opening PRs/rebuilding affected services, and verifying deployments run the patched digest.

### Advisory Remediation Flow

| Stage | Evidence |
| --- | --- |
| Risk triage | Advisory, affected versions, exploit context |
| Source fix | Patched template/shared component released and tested |
| Consumer discovery | Inventory of genuinely affected repos, refs, and runtimes |
| Propose upgrades | PRs, migration tooling, or policy rollout plans |
| Source verification | PR merged and CI/artifact build succeeded |
| Runtime verification | Target environments deployed the patched component |
| Closure | Residual risk review, time-bound exceptions, and audit trail |

Deadline-driven changes require published owners, priorities, temporary mitigations, and escalation paths. Central enforcement may block deploying outdated artifacts, subject to impact controls and explicit authority. Neither an **open PR** nor a **merged PR** proves all environments run safe code.

### Supply Chain Rules During Upgrades

Pin dependencies using lockfiles, commit SHAs, or digests; fetch from approved registries; verify provenance where required. Isolate verify jobs from deploy jobs, bound token/secret scopes, and enforce policies in both CI and provider/admission layers. Migration bots must never execute arbitrary code from untrusted repositories using privileged credentials.

## 16. Responsibility Split: Who Does What?

Effective upgrades require **one accountable owner per decision**, even when multiple teams collaborate.

| Activity | Template / Platform Team | Service Owner | Security / Policy Owner | SRE / Ops (if applicable) |
| --- | --- | --- | --- | --- |
| Publish new template version | Accountable | Contributes needs / tests | Reviews relevant changes | Consulted |
| Maintain reusable CI/SDK/modules | Accountable | Tests and flags needs | Reviews policy/security | Consulted |
| Inventory consumers & propose migrations | Builds tooling, opens PRs, updates inventory | Confirms app context | Sets risk priority | Consulted |
| Merge changes into app repo | Technical assistance | Accountable per repo access | Approves exceptions if needed | Per change policy |
| Release app post-upgrade | Supports components | Accountable | Monitors compliance | Coordinates rollout/incidents |
| Set mandatory policies | Implements enforcement | Reports impact | Accountable for policy decisions | Consulted |
| Incident from template/shared component | Investigates and fixes source | Mitigates within service | Assists on security issues | Coordinates recovery |
| Stateful data / infra migration | Supplies modules/tooling & technical plan | Confirms app impact | Reviews risk | Approves operational execution |

This assignment is a suggested baseline; smaller organizations may combine roles. What matters is establishing who owns **root-cause fixes**, who holds **repository merge rights**, and who holds **environment deployment rights** before an upgrade campaign begins.

### Post-Scaffold Handoff Contract

When the IDP returns a new repo, it should publish: template ID/version used, initial component refs, service owner and support route, applicable upgrade policies, how upgrade PRs arrive, and where supported version status and exceptions live. If this lives only in template authors' heads, long-term maintenance will fail.

## 17. Surfacing Status in the Service Catalog and Developer Portal

The developer portal should help users distinguish "a newer template exists" from "this service needs action." Distinguish these statuses:

| Displayed Status | Meaning | Developer Action |
| --- | --- | --- |
| **Template updated** | Platform released a newer template for future projects | Read release notes; existing repos may not need changes |
| **Upgrade available** | Repo uses a component older than the latest supported version | Review PR/guide and schedule upgrade |
| **Upgrade recommended** | Meaningful reliability or DX benefits available | Prioritize per team backlog and support window |
| **Action required** | Policy, security, or support deadline mandates remediation | Remediate on time or request an approved exception |
| **PR pending** | Proposal opened, awaiting merge | Review CI, diffs, and ownership |
| **Source updated** | Repo merged the new version/ref | Verify build and target deployments |
| **Runtime verified** | Environments read back and confirmed running desired artifact | Close task for verified environments |
| **Unknown** | Inventory missing or stale | Refresh inventory; never assume compliance |

**Never display an "up to date" badge based solely on `template.lock.yaml`.** That reflects scaffold origin, whereas security and support posture depend on live refs and running artifacts.

A service catalog page might display:

~~~text
Service: orders-api
Owner: group:default/team-checkout
Created from: node-http-service@2.1.0
Latest template for new services: 2.2.0

CI workflow: node-ci@3.2.0
Recommended CI: node-ci@3.4.0
Upgrade: PR #123, waiting for service-owner review

Production artifact: digest D1 (observed 2026-12-01)
Security remediation: pending runtime verification

Next action:
Review CI upgrade, merge after tests, deploy and verify runtime.
~~~

All versions, PR numbers, and digests above are synthetic examples. Real portals must link to authoritative sources, show observation timestamps, and refresh as statuses evolve.

## 18. Measuring Both Lifecycles with Separate Metrics

Platform teams should measure **new project quality** separately from **existing fleet upgradeability**.

| Metric | What It Reflects | Segmentation Ideas |
| --- | --- | --- |
| Template create success rate | Ability to scaffold per contract | Template version, workload |
| Time to first green build | Are new projects immediately developable? | Runtime, CI version |
| New-template adoption | Share of new repos using latest version | Organization/team, over time |
| Consumer coverage | Share of repos with traceable component refs | Catalog owner, workload |
| Upgrade PR success rate | Do upgrade proposals pass CI cleanly? | Component/version, migration type |
| Median upgrade lead time | Release/advisory to applied upgrade | Priority, environment |
| Production remediation time | Advisory to verified safe runtime | CVE/risk class, service |
| Unsupported version count | Consumers on end-of-life versions | Component, owner, deadline |
| Post-upgrade incident rate | Do upgrades trigger failures or rollbacks? | Release cohort, runtime |
| Developer support tickets | Friction during creation vs. upgrades | Split create vs. upgrade tickets |

A new template can achieve 99% creation success while hundreds of older repos linger on vulnerable components. Both metrics matter because they measure different problems.

If upgrade bots open PRs on 95% of repos yet only 30% merge, investigate merge conflicts, CI flakiness, migration complexity, or stale ownership instead of increasing reminder frequency. If PRs merge quickly yet runtime remediation lags, fix release orchestration and deployment tracking.

## 19. Comprehensive Scenario: Upgrading Template v2.1 to v2.2 and Updating `orders-api`

**Context:** the Checkout team created `orders-api` from `node-http-service@2.1.0`. The repo uses `node-ci@3.2.0` and `@example/telemetry-node@1.4.2`; production runs image digest `D1`. Platform releases template `2.2.0` alongside CI `3.4.0`, telemetry SDK `1.5.0`, and an updated Dockerfile fixing container privilege defaults.

### Analyzing Each Change

**Step 1 — Upgrade the source template.** Platform runs fixtures, new-repo build/tests, policy checks, and sandbox tests, publishing `2.2.0` to the template registry. Future creations receive updated CI/SDK/Dockerfile defaults. **`orders-api` remains unchanged.**

**Step 2 — Inventory existing repos.** Inventory confirms `orders-api` currently declares CI `3.2.0`, SDK `1.4.2`, and the old Dockerfile. Platform never guesses production state from original template version; it inspects source and deployments.

**Step 3 — Triage risk.** A new policy forbids running containers as root in target environments, making the Dockerfile update mandatory. README styling updates are optional/recommended. SDK upgrades are recommended or mandatory depending on actual exposure.

**Step 4 — Open PRs.** Bots open a PR updating the Dockerfile and CI ref, and either separate or coordinate the SDK/lockfile PR under controlled testing. Each PR explains why, diffs, impact, plans, and revert steps.

**Step 5 — Verify on the real repo.** CI runs build/test, policy checks, container smoke tests, and telemetry compatibility. `CODEOWNERS` routes review to `team-checkout`. Where the Dockerfile has custom edits, the bot surfaces conflicts rather than overwriting with template defaults.

**Step 6 — Merge and deploy.** Checkout reviews, merges per repo rules, and releases new image `D2`; production canaries `D2` and monitors health/latency/errors. Merging the PR **is not enough** to confirm production shifted away from `D1`.

**Step 7 — Runtime readback.** Inventory verifies production runs `D2`, satisfies non-root rules, and passes checks. Only now does production remediation close.

**Step 8 — Ongoing maintenance.** `template.lock.yaml` can continue recording `2.1.0` as creation origin. Live CI/SDK/Dockerfile state is tracked via repository and deployment inventory. When `2.3.0` ships, impact analysis runs against the repo's actual live state.

### Self-Check Questions

1. Platform releases `2.2.0`, while `orders-api` still pins CI `3.2.0`. Can you report that the project upgraded templates? How should its status be described?
2. A service created from `2.1.0` independently upgraded its SDK beyond `2.2.0`'s default. Should upgrade bots inspect `templateVersion` or the live lockfile?
3. A shared CI workflow tracks `main` instead of a commit SHA. When platform edits the workflow, when are older repos impacted?
4. A PR merged a safer Dockerfile, yet production still runs the old image. To what extent is security remediation done?
5. Why might upgrading a Terraform module require plan/diff review and separate approval even when Template CI is green?
6. Who supports codemod tooling, who reviews business behavior, and who holds production deployment authority?

## 20. Practical Checklist for Platform Teams and Service Owners

### Before Releasing a New Template Version

- [ ] Template content, output contract, compatibility, and versioning are explicitly defined.
- [ ] Fixtures cover rendering, generated repo build/test, policies, and end-to-end sandboxes.
- [ ] Changelog distinguishes changes for new projects from recommendations for existing repos.
- [ ] Reusable workflows, SDKs, and charts/modules are pinned and published with clear owners.
- [ ] Security/reliability fixes have been evaluated for backporting or fleet migrations.

### When Upgrading Previously Generated Repositories

- [ ] Inventory tracks template lineage, live dependency refs, owners, and runtime status.
- [ ] Changes are classified as mandatory, recommended, or optional using explainable criteria.
- [ ] PRs/codemods preserve valid customizations and flag conflicts instead of overwriting blindly.
- [ ] Live repos pass build, test, security/policy, and integration checks after changes.
- [ ] For IaC or stateful data, plans/diffs, backups, and rollout sequencing are evaluated.
- [ ] Authorized owners review and approve; canaries and rollback/roll-forward plans exist.
- [ ] Source, artifact, and runtime statuses are tracked separately with closure evidence.
- [ ] Exceptions, deadlines, owners, and support channels live in a traceable system.

**Key takeaway:** upgrading a project template **changes how future projects are created**; upgrading an existing generated project is **a distinct migration and release effort on an owned product**. An Internal Developer Platform must support both lifecycles with transparent contracts, verified upgrade tooling, and clear developer UX. Only by accurately tracking both source and runtime state can an organization evolve its golden paths without disrupting teams operating live services.
