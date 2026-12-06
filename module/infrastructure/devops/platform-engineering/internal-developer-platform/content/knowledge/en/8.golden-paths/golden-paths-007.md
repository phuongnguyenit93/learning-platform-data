# Managing Versions and Support Lifecycles for Each Golden Path

## Learning Objectives

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, we design an **Internal Developer Platform (IDP)** as an **internal product**: developers self-serve service creation, resource provisioning, deployment, and operations along **golden paths**. A golden path does not end once a template generates a repository. It also encompasses contracts for the service catalog, self-service APIs, provisioning, guardrails, CI/CD, runtime, observability, and developer support.

Every one of these components changes over time. Older runtime versions reach end of maintenance; security policies require updates; APIs add capabilities; templates revise project layouts; platform teams evolve deployment mechanisms. Without clear version and support-window management, generated services risk getting stranded on legacy configurations while the platform team is stuck maintaining an untestable sprawl of old combinations indefinitely.

After this lesson, you will be able to:

1. Distinguish versioning across the **golden path**, **template**, **platform API**, **capabilities**, **runtime**, **extension contracts**, and **generated services**.
2. Design a lifecycle policy covering **preview, supported, deprecated, end of support, and retired** with explicit dates and commitments.
3. Build support and compatibility matrices per golden path, environment, runtime, and change type.
4. Communicate changes, warnings, and deprecation timelines so service teams have adequate runway to prepare.
5. Design migrations from older versions to supported ones, including verification, rollback, and handling edge-case services.
6. Maintain a service inventory and track version adoption, upgrade debt, security risk, and developer experience.
7. Write a verifiable support contract and release plan for a concrete golden path.

**Running scenario:** The IDP provides a **Java HTTP API** golden path. Its initial version used an older Java runtime and a previous-generation CI/CD setup. The platform team wants to launch a new version featuring a supported runtime, strengthened artifact policies, and unified dashboards. Meanwhile, existing services such as **orders-api**, **inventory-api**, and **billing-api** still run on earlier templates. This lesson uses hypothetical names and dates to illustrate governance workflows.

## 1. Why Does Each Golden Path Need Its Own Product Lifecycle?

A golden path is the **recommended default route** for a recurring need—such as building an HTTP API, queue worker, or batch job. It encompasses an end-to-end journey, not just a file-generation bundle.

### 1.1. Three Realities to Separate

**First, a new template does not automatically update previously generated services.** A repository scaffolded from template v1.2 keeps the code and config from creation time unless upgraded later via migration tooling or upgrade pull requests.

**Second, operational components carry independent lifecycles.** APIs evolve independently from templates; clusters, runtime images, IaC modules, database engines, pipeline runners, and telemetry collectors follow different maintenance schedules. The golden path must manage **compatible combinations** across them.

**Third, "currently running" differs from "currently supported."** A service on an older configuration can keep serving traffic smoothly past its support window. Doing so creates risks around bug fixes, security patches, recovery, and future changes. Conversely, **deprecated** usually does not mean an immediate shutdown.

Platform teams must therefore promise developers not only "here is a template to start a project," but also "which version to pick, how long it is supported, when upgrades are required, and how to upgrade safely."

### 1.2. Consequences of Lacking a Versioning Policy

| Issue | Symptom | Impact |
|---|---|---|
| Cross-service drift | Older projects use different pipelines, permissions, and manifests than new ones | Harder operations and inconsistent policy enforcement |
| Unclear support scope | Developers do not know which versions still get bug fixes | Ticket churn and responsibility disputes |
| Ad-hoc upgrades | Repos edited manually without tests or rollbacks | Higher deployment failure rates and unpredictable effort |
| Uncontrolled combinations | Runtimes, frameworks, profiles, and plugins lack a compatibility matrix | Exploding test and support costs |
| Delayed security rollouts | Security fixes exist, yet older workloads remain unpatched | Preventable exposure persists |
| Late notices | Teams hear about EOL right before launching new products | Reactive scrambling and business disruption |
| Tribal dependency | No service inventory or upgrade owners | Orphaned services nobody claims |

The solution requires **one source of truth for golden path lifecycles** and **a per-service version inventory**, not scattered footnotes across wiki pages.

## 2. Golden Path Version Is Not Identical to Template Version

A golden path typically bundles multiple products and contracts. When publishing a version, clearly explain **what that version identifies**.

### 2.1. Layers to Track

| Layer | Versioned Entity | Example | Primary Owner |
|---|---|---|---|
| **Golden path release** | Journey contract and supported capability bundle | `java-http-api` path `2.0` | Product owner / platform team |
| **Scaffolding template** | Starter code, repo layout, pipeline, initial manifests | `java-http-api-template` `3.4` | Template maintainer |
| **Platform API** | Request/response schemas, errors, auth, behavior | `services` API `v2` | Platform API team |
| **IaC / capability** | Provisioning modules, database/queue profiles | `managed-db` contract `v3` | Capability owner |
| **Runtime / base image** | Language version, container image, cluster/controller | Java LTS A; runtime profile `5` | Runtime/platform team |
| **CI/CD contract** | Pipeline interfaces, gates, artifact metadata | `delivery` contract `v2` | Delivery platform team |
| **Extension contract** | Hook/plugin APIs, schemas, timeouts, permissions | `test-hook` contract `v1` | Extension owner |
| **Policy baseline** | Security, quota, network, identity rules | Security baseline `2027.1` | Policy owner |
| **Application release** | Service business-code version | `inventory-api` `1.8.2` | Service owner |

For example, **java-http-api golden path 2.0** might recommend template `3.4`, API `v2`, CI contract `v2`, runtime profile `5`, and policy baseline `2027.1`. Components do not all need matching `2.0` version numbers.

**Golden path version** defines a **tested and committed combination**. **Application version** independently identifies business software. Never conflate the two when reporting bugs or scheduling upgrades.

### 2.2. "Created from Template" vs. "Currently Conforming to Version"

A repository generated from template `2.0` may later upgrade its pipeline, base image, and policies; its origin provenance remains template `2.0`, while current contract conformance must be assessed by **effective configuration** and live runtime state.

Conversely, a repo generated today from the newest template can be edited manually into non-compliance. Therefore, the service inventory should record **both initial provenance and live conformance evidence**.

Useful fields include:

- **createdFromTemplateId / createdFromTemplateVersion**: initial bootstrap source.
- **declaredPathId / declaredPathVersion**: path and contract version the service targets.
- **runtimeProfile / runtimeVersion**: effective execution environment.
- **deliveryContractVersion**: how artifacts are built, published, and deployed.
- **policyEvaluationVersion / lastEvaluatedAt**: policy baseline and latest evaluation timestamp.
- **migrationState**: unplanned, in progress, blocked, completed, or excepted.
- **owner / environment / criticality**: accountable team and risk impact.

Never infer all these fields from a single package manifest file. Reconcile catalog descriptors, pipelines, registries, deployments, and policy evaluation records.

### 2.3. Golden Path Versions Should Reflect Contract Changes

Platform teams may adopt **Semantic Versioning** or another release scheme. SemVer (`MAJOR.MINOR.PATCH`) helps only when you clearly define what belongs to the **public contract** and what counts as compatible.

A suggested convention:

| Bump | When Used | Illustrative Example |
|---|---|---|
| **PATCH** | Backward-compatible bug fixes without altering user-relied behavior | `2.1.0` → `2.1.1` fixes scaffolding defect |
| **MINOR** | Adds optional capability/profile whose defaults preserve old behavior | `2.1` → `2.2` adds `high-memory` profile |
| **MAJOR** | Contract-breaking change or explicit migration required | `2.x` → `3.0` updates hook schema and runtime contract |

This convention is a **design guideline**, not a rule guaranteeing every security fix is a patch or every runtime bump is major. Changing default network exposure, for instance, carries high impact even without altering API schemas. Always evaluate **actual behavioral impact and compatibility**, not file-diff size.

If a path uses **calendar-based release trains** instead of SemVer (such as `2027.03`), publish explicit compatibility tags and change severity levels. Version numbers never replace changelogs and migration guides.

## 3. Define Support Contracts Before Promising Timelines

A **support contract** is a public, verifiable commitment stating which versions are offered, how long they are supported, which conditions apply, which issues are covered, and how teams transition off older versions.

### 3.1. Minimum Contents

Each golden path's support contract should state:

1. **Scope:** path name, version, workload types, environments, runtimes, extensions, and included capabilities.
2. **Conditions:** what is fully supported vs. preview, off-ramp, exception, or out-of-scope.
3. **Lifecycle milestones:** release date, support start, deprecation date, end-of-support date, retirement date if set.
4. **Support types:** bug fixes, security maintenance, documentation, migration help, platform incidents, and explicit limits.
5. **Responsibilities:** platform team vs. development team; intake and escalation channels.
6. **Compatibility:** tested API/template/runtime/CI/policy combinations and dependency upgrade prerequisites.
7. **Change rules:** notification lead time, policy exceptions, emergency response.
8. **Evidence:** inventory views, docs, changelogs, test reports, and support channels.

Never promise **30-minute response SLAs** or **99.99% uptime** without measurement and staffing to back them up. Any concrete time commitment must state measured scope, support hours, exclusions, and reporting channels.

### 3.2. Support Comes in Distinct Forms

| Form | Platform Team Action | Boundaries |
|---|---|---|
| **Feature development** | Adds features and profiles to active versions | Older versions may receive bug fixes only |
| **Bug fixes** | Fixes template, API, provisioning, CI/CD, runtime adapter bugs in scope | Does not fix service business logic |
| **Security maintenance** | Patches platform-managed policies, base images, and components; publishes upgrade guidance | Cannot guarantee old repos auto-apply fixes |
| **Compatibility support** | Tests and publishes supported combinations | Combinations outside matrix require review/exceptions |
| **Migration assistance** | Publishes guides, validators, automated PRs, upgrade help | App owners run functional tests and release |
| **Incident support** | Handles API/runtime/telemetry incidents per support boundary | Does not assume business app on-call by default |

An organization might state version **N** gets new features while **N-1** receives critical bug fixes for a set window. Still, anchor policies to **concrete dates**; saying only "we support the two latest versions" surprises teams if releases accelerate.

### 3.3. Support Windows

A **support window** is the duration a version remains supported under its published commitment tier.

**Hypothetical** example for Java API path `2.x`:

- **General availability:** `2027-01-15`.
- **Supported (maintenance & contract support):** until `2027-10-15`.
- **Deprecated / transition window:** begins `2027-10-15` when `3.x` becomes recommended.
- **End of support (EOS):** `2028-01-15`.
- **Retirement of legacy bootstrap entry point:** no earlier than EOS, following notice and dependency checks.

These dates are **not real organizational policy**. Organizations choose windows based on criticality, upstream runtime lifecycles, and migration capacity. Always publish **specific ISO dates with timezones whenever API/access cutoffs happen by hour**, avoiding vague phrases like "next month."

## 4. Lifecycle States and Exact Meanings

To avoid confusing "deprecated" with "shut down," define explicit states per version.

| State | New Creations Allowed? | Support Commitment | Primary Action |
|---|---|---|---|
| **Experimental / Preview** | Per trial permissions and scope | Trial terms only; API may change | Gather feedback, test, publish limits |
| **Supported / GA** | Yes, within published scope | Per support contract | Operate, maintain, measure quality |
| **Maintenance / Limited support** | New creations may be restricted | Targeted critical bug/security fixes | Prepare migrations, freeze new features |
| **Deprecated** | Discouraged; may be blocked by policy | Supported through EOS per published tier | Communicate deadline and upgrade path |
| **End of support (EOS)** | Should be disabled | No routine maintenance; time-boxed exceptions possible | Migrate or manage accepted risk |
| **Retired / Removed** | No | Capability/version removed per plan | Verify zero unhandled dependents remain |

**Deprecated does not automatically mean EOS. EOS does not automatically mean live workloads get terminated.** For a template version, retirement may only halt scaffolding new repositories; for an old API endpoint, retirement may break old clients. Always specify **what changes** and **how existing workloads are affected**.

### 4.1. Illustrative Lifecycle State Machine

~~~mermaid
stateDiagram-v2
    [*] --> PREVIEW
    PREVIEW --> SUPPORTED: DoD, tests, owner, and docs met
    PREVIEW --> CANCELLED: Criteria not met
    SUPPORTED --> MAINTENANCE: Freeze new feature work
    MAINTENANCE --> DEPRECATED: Replacement and upgrade plan ready
    SUPPORTED --> DEPRECATED: Valid deprecation notice issued
    DEPRECATED --> END_OF_SUPPORT: EOS date reached
    END_OF_SUPPORT --> RETIRED: Retirement criteria verified
    END_OF_SUPPORT --> LIMITED_EXTENSION: Time-boxed exception approved
    LIMITED_EXTENSION --> END_OF_SUPPORT: Exception expired
    CANCELLED --> [*]
    RETIRED --> [*]
~~~

This diagram is a **governance template**, not a rule forcing every version through every state. When critical unpatchable vulnerabilities strike legacy runtimes, organizations may invoke emergency policies while still assessing impact, communicating clearly, and offering remediation routes.

### 4.2. Golden Path State Differs from Service State

Golden path `2.x` can be **DEPRECATED** while `inventory-api` created from `2.x` actively **serves production traffic**. The catalog should store at minimum:

- **Path lifecycle:** whether the path version is still supported or past EOS.
- **Application lifecycle:** whether the service is developing, in production, paused, or decommissioned.
- **Conformance status:** which policies and contracts the service currently satisfies.
- **Migration status:** whether upgrade is planned, in progress, completed, or blocked.

Never mark a live production service "retired" merely because its original template hit EOS; those are two separate lifecycles requiring distinct actions.

## 5. Publishing Support Matrices per Golden Path

A platform team may maintain multiple paths: Java HTTP API, Node.js HTTP API, queue worker, batch job. **Each path carries distinct risks, runtimes, and release cadences**, requiring its own matrix in a consistent format.

### 5.1. Suggested Support Matrix

| Golden Path | Path Version | Runtime / Profile | CI/CD Contract | Status | EOS Date (Example) | Upgrade Target |
|---|---|---|---|---|---|---|
| Java HTTP API | `3.0` | Runtime profile `J-3` | Delivery `v3` | Supported | TBD | Recommended path |
| Java HTTP API | `2.4` | Runtime profile `J-2` | Delivery `v2` | Deprecated | `2028-01-15` | Upgrade to `3.x` |
| Node HTTP API | `2.1` | Runtime profile `N-2` | Delivery `v2` | Supported | `2028-06-30` | Follow changelog |
| Queue worker | `1.8` | Worker profile `W-1` | Delivery `v2` | Maintenance | `2028-03-31` | Evaluate `2.x` |
| Batch job | `1.2` | Batch profile `B-1` | Delivery `v1` | Supported | TBD | Follow roadmap |

Runtime labels and dates above are **illustrative placeholders**, not external software versions. Real matrices should cite exact runtime versions, image digests, or supported version ranges linked to authoritative data sources.

### 5.2. Detailed Compatibility Matrix

Each path version binds to an operational list of compatible capabilities:

~~~yaml
# Illustrative IDP version contract, not a tool-specific schema.
path:
  id: java-http-api
  version: "3.0.0"
  lifecycle: SUPPORTED
  releasedOn: "2027-10-15"
  support:
    owner: platform-developer-experience
    policyRef: golden-path-support-policy-v2
    endOfSupport: null
  compatibility:
    platformApi: "v3"
    template: "java-api-template-4.0"
    deliveryContract: "v3"
    runtimeProfiles: ["J-3-small", "J-3-medium"]
    deploymentStrategies: ["rolling", "canary"]
    capabilities:
      - managed-database-v3
      - managed-queue-v2
    extensionContracts:
      integrationTests: "v2"
      telemetry: "v2"
  guardrails:
    mandatoryPolicyBaseline: "2027.4"
  docs:
    quickstart: "/golden-paths/java-http-api/3.0/quickstart"
    migration: "/golden-paths/java-http-api/migrate-2-to-3"
~~~

Portal and API queries should pull support metadata from **this exact single source of truth**. When EOS is not yet scheduled, state **TBD** or `null` alongside the guaranteed advance-notice policy rather than inventing a fake date.

### 5.3. Validate Combinations Rather Than Individual Pieces

Template `4.0` may work cleanly with runtime `J-3` and CI contract `v3`, yet **fail** with CI `v2` and plugin `v1`. Matrices should separate:

- **Supported:** contracted, tested combination with an owning support team.
- **Allowed with conditions:** subject to explicit constraints, checks, or scope limits.
- **Preview:** experimental without GA guarantees.
- **Unsupported:** no support commitment; requires migration or exception if genuinely needed.
- **Prohibited:** violates mandatory policy; cannot be used via personal risk acceptance.

The same version might be supported in **dev** before **production**. Never let the portal display a generic "supported" badge without environment scope.

## 6. Releasing a New Golden Path Version

New path versions must ship through verifiable product release discipline. Configurations must clear **release readiness** before becoming the developer default.

### 6.1. Proposed Release Pipeline

~~~mermaid
flowchart TD
    Need["Proposed change / path release"] --> Design["Analyze compatibility and policies"]
    Design --> Implement["Update template, API, capability, docs"]
    Implement --> Tests["Contract + policy + integration tests"]
    Tests --> E2E["Scaffold sample service, build, deploy, observe"]
    E2E --> Gate{"DoD + support readiness met?"}
    Gate -- "No" --> Fix["Fix issues and retry"]
    Fix --> Tests
    Gate -- "Yes" --> Pilot["Scoped preview / pilot"]
    Pilot --> Feedback["Evaluate telemetry, bugs, DX, support"]
    Feedback --> Release["Publish GA + version + changelog"]
    Release --> Adopt["Enable option in catalog/portal/API"]
    Adopt --> Monitor["Monitor adoption and errors"]
~~~

Required verification gates include:

- Bootstrap produces a repo with valid owner, service catalog entry, and version-matched docs.
- Tests, linting, scans, and policy gates pass; artifacts record provenance/digests.
- Provisioning provides operation IDs, idempotency, and clear error states.
- First deployment passes health/smoke checks; telemetry emits service/env/version.
- Published capabilities pass both happy-path and policy-rejection tests.
- Support matrix, support window, runbooks, and support channels are live.
- If contracts break: migration guide, affected-service discovery, and fallbacks are ready.

**"The template builds" is never enough for GA.** Test the complete promised user journey, including operability and permissions.

### 6.2. Actionable Release Notes

A useful changelog covers:

| Item | Required Details |
|---|---|
| New version | Path ID and version, GA date, applicable environments |
| Key changes | Added features, changed defaults, bugs fixed |
| Breaking changes | Exact contract/API/schema/runtime/hook changes |
| Impact on existing services | Automatic vs. migration required, runtime impact |
| Support policy | Newly deprecated versions and exact EOS dates |
| Required actions | Who upgrades, by when, following which guide |
| Tooling & help | Links to migration tools, validators, FAQs, support channel |
| Recovery | Rollback options and data/state constraints |

Writing merely "upgraded Java and improved security" is insufficient: developers need to know **which apps are affected**, **when changes are due**, and **how to verify compliance**.

### 6.3. Do Not Force Every Team to Upgrade on Minor Releases

Backward-compatible enhancements should allow running teams to remain on current contracts within their support window. Distinguish clearly:

1. **New service default:** default version for newly created services.
2. **Existing service recommendation:** recommended version for voluntary upgrades.
3. **Mandatory migration:** changes required to retain support or policy compliance.
4. **Urgent security action:** patches, mitigations, or migrations under emergency security processes.

Avoid silently shifting defaults when service creation needs reproducibility. Creation responses should record and show the **resolved path/template/runtime versions**.

## 7. Service Inventory: Knowing Exactly Who Runs Which Version

Deprecations cannot execute safely if the platform team knows only how many repos were scaffolded without knowing **which services are actually deployed, in which environments, on which contracts, and owned by whom**.

### 7.1. Data Sources and Synchronization

A reliable inventory combines:

| Source | Data | Caveats |
|---|---|---|
| **Service catalog** | Service ID, owner, contacts, criticality, repository, lifecycle | Authoritative ownership hub; audit freshness |
| **Template/scaffolder metadata** | Template ID/version at creation time | Reflects initial provenance only |
| **Repository / CI** | Pipeline contract, build tool, runtime deps, test commands | May be customized; read effective config |
| **Artifact registry** | Digest, build ID, source commit, provenance | Links running artifact to build origin |
| **Deployment system** | Service/env, digest, runtime/controller, release records | Reflects live state; critical for production |
| **Policy engine** | Baseline version, check outcomes, exception IDs | Shows current compliance status |
| **Platform API / capabilities** | Resource contract versions and provisioned infra | May require drift verification |
| **Telemetry** | Service/env/version, uptime, deployment performance | Observational signal; do not use as ownership source of truth |

Inventory records need **lastSeen/lastVerified**: missing data means **unknown**, never assumed compliant. Repos predating the IDP should carry **not managed / unknown** until onboarded or migrated.

### 7.2. Sample Service Inventory Record

~~~yaml
# Illustrative internal inventory record, not a Backstage/Kubernetes schema.
service:
  id: inventory-api
  owner: team-inventory
  lifecycle: production
  criticality: medium
  goldenPath:
    id: java-http-api
    createdFromTemplateVersion: "2.8"
    declaredPathVersion: "2.4"
    supportStatus: DEPRECATED
  effectiveContracts:
    platformApi: "v2"
    delivery: "v2"
    runtimeProfile: "J-2-medium"
    policyBaseline: "2027.4"
  deployment:
    environment: production
    artifactDigest: "sha256:EXAMPLE_DIGEST"
    lastVerifiedAt: "2027-11-01T09:00:00Z"
  migration:
    targetPathVersion: "3.0"
    status: PLANNED
    dueDate: "2028-01-15"
    blocker: null
  support:
    contact: "team-inventory"
    documentationRef: "/golden-paths/java-http-api/migrate-2-to-3"
~~~

All values are illustrative. In production platforms, **compute `supportStatus` from the path version's lifecycle policy** and scope rules rather than manual per-service entry. Migration state and owners can update via authorized workflows.

### 7.3. Questions the Inventory Must Answer

- Which production services run **java-http-api 2.x** approaching EOS?
- Which teams lack a **valid owner** or active repository link?
- Which services updated their **template** yet still run an **older runtime or pipeline**?
- Which services are blocked from migrating by policies, quotas, dependencies, or missing tests?
- Which services hold active **exceptions**, with what expiration dates and approvers?
- How many services run artifacts lacking provenance or deployment history?
- Whom must we notify about a CVE in a base image or runtime?

Without an inventory answering these questions, company-wide deprecation notices fail to trigger targeted action.

## 8. Designing an Actionable Deprecation Program

**Deprecation** is a managed transition guiding users off an older version before support ends—not merely sticking a "deprecated" badge in the portal.

### 8.1. Clarify Causes and Scope

Reasons to deprecate include:

- Underlying runtime or core libraries reach end of maintenance.
- Legacy API/extension contracts conflict with newer platform capabilities.
- New security requirements cannot be enforced safely on older architectures.
- Too many active versions inflate support costs and erode quality.
- Verified replacement capabilities satisfy the older version's use cases.

Distinguish **path version losing support**, **template closed to new services**, **API endpoint removed**, **mandatory runtime upgrade**, and **infrastructure decommissioning**. Each has different consequences. Never lump them all into "old version stops working."

### 8.2. Milestone-Driven Communication Timeline

Suppose **Java HTTP API 2.4** hits EOS on **2028-01-15**. The schedule below is strictly **illustrative**:

| Date | Signals and Activities | Expected Outcome |
|---|---|---|
| `2027-09-01` | Pre-announcement: upcoming deprecation, `3.0` preview available | Teams confirm owners and upgrade feasibility |
| `2027-10-15` | `3.0` GA; `2.4` deprecated and no longer default for new services | Version page, migration guide, support matrix show EOS date |
| `2027-11-15` | Progress check; open office hours for blocked teams | Inventory records per-service migration status |
| `2027-12-01` | Escalate to owners of unmigrated production workloads and risk owners | Migration schedule or exception request filed |
| `2028-01-08` | Final reminder; verify rollback readiness and open blockers | Zero critical services forgotten |
| `2028-01-15` | EOS per policy; handle remaining items via approved risk/exceptions | Transparent reporting of remaining unsupported scope |

Actual timelines must match **migration complexity and business cycles**, never treating sample dates as universal. If deprecation gives teams only days before EOS on a code-changing upgrade, extend the support window or offer an alternate transition path.

### 8.3. Notify the Right Owners with Clear Actions

Surface notices across:

- **Portal:** banners on golden path pages and warnings on affected catalog entries.
- **CLI/API:** lifecycle status, EOS date, and migration URL returned on queries/requests.
- **Repository/CI:** annotations on builds or automated upgrade PRs where integrated.
- **Internal channels:** targeted messages to owning teams and support channels per policy.
- **Risk reporting:** visibility for risk owners when critical services lack migration plans before deadlines.

Every notice must answer:

1. Which service is affected and which component is out of date?
2. Why is the upgrade needed and how urgent is it?
3. What is the exact deadline and what changes afterward?
4. What is the target version and where is the upgrade guide?
5. Who owns execution and who provides support?
6. If blocked, how are blockers escalated or exceptions requested?

Avoid blasting daily alerts to all users regardless of impact. Target notifications from the inventory, prioritized by criticality and live status.

### 8.4. Portal/API Behavior After Deprecation

Once deprecated, the portal can:

- Remove the version as the default choice.
- Show warnings while still allowing selection within policy bounds if temporary compatibility is needed.
- Require justification or acknowledgment when creating new repos near EOS.
- After an announced cutoff, block **new creations from the old version** while existing workloads keep running.
- Provide direct buttons to migration guides and compatibility checkers.

API restrictions must match published policy. Never hide an option in the UI while letting older CLIs silently create prohibited deprecated services.

## 9. Migration: From Legacy Repo to Running Service on a Supported Version

A **complete migration** means more than bumping a version variable. The running service must meet **updated contracts, runtimes, and policies**, pass tests, retain traceability, and gain owner sign-off.

### 9.1. Scoping the Delta

Before upgrading, build a comparison table:

| Area | Current Version | Target Version | Risk |
|---|---|---|---|
| Template structure | `2.x` | `3.x` | User-customized files |
| Java / toolchain | Profile `J-2` | Profile `J-3` | Library and bytecode compatibility |
| Pipeline | Delivery contract `v2` | `v3` | Permissions, caches, artifact metadata, test stages |
| Deployment | Old manifest/Helm profile | New runtime profile | Health checks, resources, rollout, networking |
| Platform API | `v2` | `v3` | Request/response payloads, error models, auth |
| Observability | Legacy labels/SDK | Telemetry contract `v2` | Dashboards, alerts, trace correlation |
| Security policy | Prior baseline | Current mandatory baseline | Secrets, IAM, image rules |
| Application business logic | `inventory-api` `1.8` | Team-chosen version | Regressions and data migrations |

Not every row requires changes. Use the table to isolate the **actual delta** rather than rewriting an entire repository just because the golden path major version incremented.

### 9.2. Two Common Migration Techniques

**In-place update:** apply changes to existing repos and environments via PRs/automation. Works best for reviewable incremental edits backed by tests and rollbacks.

**Parallel migration:** bootstrap a new service or target environment on the new contract and cut traffic/workloads over once ready. Helpful for major runtime/controller shifts, though it requires managing identity, data, dependencies, URLs, tracing, and temporary dual-running costs.

Hybrids work well too: update CI and runtime profiles in place while spinning up a fresh `staging` target for verification prior to production promotion.

### 9.3. Phased Upgrade Plan

~~~mermaid
flowchart TD
    Start["Inventory flags near-EOS version"] --> Analyze["Check compatibility, dependencies, blockers"]
    Analyze --> Prepare["Create PR/migration plan and needed backups"]
    Prepare --> Validate["Build, unit/contract/integration/policy tests"]
    Validate --> Stage["Deploy staging, smoke and regression"]
    Stage --> Decision{"Meets DoD and rollback plan?"}
    Decision -- "No" --> Repair["Fix issues / split into smaller steps"]
    Repair --> Validate
    Decision -- "Yes" --> Prod["Controlled production rollout"]
    Prod --> Observe["Monitor health, SLIs, telemetry"]
    Observe --> Verify{"Meets criteria?"}
    Verify -- "No" --> Recover["Halt, roll back, or execute recovery plan"]
    Verify -- "Yes" --> Update["Update inventory + conformance record"]
    Update --> Close["Complete and close migration"]
~~~

Every plan should specify:

- **Target version and required changes.**
- **Tests:** build, unit, contract, integration, policy, smoke, and business validation.
- **Data:** whether database schemas, message formats, or job state semantics change.
- **Rollout:** staging, production timing, acceptable blast radius.
- **Rollback/recovery:** safe fallback versions and irreversible thresholds.
- **Evidence:** test reports, artifact digests, deployment IDs, SLIs, verification outcomes.
- **Owners:** who authors PRs, reviews, and operates post-migration.

### 9.4. Automation Supporting Upgrades

An IDP reduces repetitive work via:

1. **Migration analyzer:** compares declared/effective contracts and flags incompatibilities.
2. **Automated pull requests:** updates pipelines, Dockerfiles, manifests, or dependencies safely where deterministic.
3. **Compatibility validator:** verifies schemas, runtime versions, extensions, policies, and build readiness.
4. **Effective configuration preview:** shows resource, network, identity, and cost deltas where data exists.
5. **Test harness:** scaffolds a reference service and validates build, deploy, smoke, and telemetry end-to-end.
6. **Progress dashboard:** tracks completion, blockers, and EOS deadlines by owner.
7. **Readiness gate:** refuses to mark migration done if live deployment still runs old contracts.

Automation never replaces business review. An automated upgrade PR may be syntactically valid yet alter library behavior, serialization, or business logic; app teams must verify functionality.

### 9.5. Rollback and Its Limits

Rolling back container images or pipelines is far easier than reverting data. Whenever migrations alter database schemas, message formats, idempotency semantics, or state, plan compatibility patterns like **expand → migrate → contract**, protocol versioning, and dual-read/dual-write validation where needed.

Never promise "one-click rollback is safe" if older code cannot parse newer data. Clearly mark the **point of no automatic return**, rollout abort triggers, and recovery decision owners.

## 10. Security Policies, Exceptions, and Urgent Cases

Support windows reflect planned schedules, yet security incidents and systemic risks can demand faster action than routine release cycles. Establish clear rules upfront.

### 10.1. Security Fixes Across Multiple Coexisting Path Versions

Three options exist depending on vulnerability nature:

- **Backport** fixes to older versions still inside their support window.
- **Mitigate** via policies, configuration, or network/permission restrictions if risk drops sufficiently.
- **Mandatory upgrade** to a newer version when legacy versions cannot be patched safely.

Choices depend on blast radius, exploitability, runtime exposure, service criticality, and rollout capacity. Never assume every CVE mandates an instant major upgrade, nor ignore CVEs merely because an old version nears EOS.

**Evidence:** image/dependency inventory, SBOM/provenance where available, affected versions, scan/policy outputs, service owner list, mitigations, and verification timestamps.

### 10.2. Post-EOS Support Exceptions

Some apps miss deadlines due to vendor dependencies, data migrations, or critical freeze windows. Where organizational policy permits, grant a **time-boxed extended/limited support exception**.

The exception record must state:

| Field | Meaning |
|---|---|
| Service / environment | Exact scoped target—never a blanket indefinite team waiver |
| Current path / contracts | Version and risk-bearing components |
| Business rationale | Why the deadline cannot be met |
| Risk and compensating controls | Risk tier and active mitigations |
| Support limitations | What the platform still helps with vs. what is unguaranteed |
| Owner / approver | Accountable team owner and policy approver |
| Expiry / review | Expiration date and mandatory re-review date |
| Migration plan | Concrete tasks, milestones, blockers, and execution owner |
| Evidence | Audits, policy results, monitoring, remediation tracking |

**Exceptions never auto-renew and cannot waive mandatory compliance rules.** For workloads barred from continuing, propose system transitions, blast-radius reductions, or feature shutdowns under risk governance.

### 10.3. When Should an EOS Date Shift?

Extending an EOS date may be warranted if:

- The replacement version misses promised contracts or migration tooling has critical bugs.
- Multiple critical production workloads hit blockers lacking reasonable workarounds.
- The platform team shifts underlying infrastructure upgrade schedules.
- Conversely, newly discovered security risks make keeping the old version untenable (accelerating EOS).

Any schedule change requires an **owner, formal approval, risk assessment, and clear communication**. Moving a deadline does not mean maintaining full feature parity; versions may transition to limited support with compensating controls.

## 11. End-to-End Example: Upgrading Java HTTP API `2.x` to `3.0`

### 11.1. Illustrative Context

Suppose the platform team oversees three applications:

| Service | Owner | Current Baseline | Environments | Status |
|---|---|---|---|---|
| **orders-api** | `team-orders` | `java-http-api 2.4`, delivery `v2` | `dev`/`staging`/`production` | Comprehensive automated tests |
| **inventory-api** | `team-inventory` | `java-http-api 2.4`, delivery `v2` | `dev`/`staging`/`production` | Uses custom integration hook `v1` |
| **billing-api** | `team-billing` | `java-http-api 2.1`, legacy runtime profile | `production` | Pending coordinated database changes |

Path **3.0** hits GA on **2027-10-15** (hypothetical) with updated runtime profiles and delivery contracts. `2.x` is deprecated and reaches EOS on **2028-01-15**.

### 11.2. Phase 1 — Impact Analysis

The platform team queries the inventory, finds the three services, identifies owners, and maps deltas:

- **orders-api:** mostly standard config; eligible for automated upgrade PR.
- **inventory-api:** custom test hook must migrate from extension contract `v1` to `v2`.
- **billing-api:** runtime and data changes carry higher risk; requires a joint plan with data engineers and coordinated release window.

Never send the same generic "bump version in YAML" email to all three. Generate tailored **migration reports** per service.

### 11.3. Phase 2 — Opening PRs and Verifying

Illustrative PR tool summary:

~~~text
Migration proposal: java-http-api 2.x -> 3.0
Service: inventory-api
Source contract: path 2.4 / template 2.8 / delivery v2
Target contract: path 3.0 / template 4.0 / delivery v3

Changed files:
  - .ci/pipeline.yml
  - Dockerfile
  - deploy/base/deployment.yaml
  - catalog-info.yaml

Blocking findings:
  - custom integrationTests hook v1 must use contract v2
  - staging smoke test not yet run

Non-blocking findings:
  - dashboard annotation format will change
  - runtime CPU profile needs re-baseline after rollout

Suggested verification:
  build -> contract test -> security policy -> staging deployment
  -> workload health -> telemetry check -> production rollout

Rollback:
  Keep last verified artifact and compatible deployment config.
  Validate database and event format compatibility separately.
~~~

This is an **example report format**, not real tool output. PRs require proper reviewers, links to migration docs, and clear explanations of behavioral changes. When app code edits are needed, bots should flag blockers rather than rewriting business code automatically.

### 11.4. Phase 3 — Controlled Promotion

`team-inventory` upgrades their hook to `v2`, runs tests, and deploys to `staging`. Once smoke, contract/integration, policy, and observability checks pass, they roll out to `production` per published strategy and permissions. Upon verification, the platform records:

~~~json
{
  "serviceId": "inventory-api",
  "environment": "production",
  "declaredPathVersion": "3.0",
  "effectiveDeliveryContract": "v3",
  "runtimeProfile": "J-3-medium",
  "deploymentId": "dep-3201",
  "artifactDigest": "sha256:EXAMPLE_DIGEST",
  "conformanceStatus": "PASS",
  "migrationState": "COMPLETED",
  "verifiedAt": "2027-12-08T12:00:00Z"
}
~~~

This JSON illustrates **required verification evidence**. Simply bumping `declaredPathVersion` to `3.0` without validating live runtime, pipeline, and health **is insufficient** to mark `COMPLETED`.

### 11.5. Phase 4 — Handling Services Unable to Upgrade on Time

Suppose `billing-api` stays blocked by data migration work. Prior to EOS, `team-billing` must:

1. Document blockers with evidence and a phased plan.
2. Complete a risk assessment, mitigations, and owner sign-off.
3. If allowed by policy, obtain a time-boxed limited-support exception.
4. Track status in the catalog and upgrade program.
5. Complete migration or retire the exception by the approved date.

Never mark `billing-api` **"upgraded"** simply to make overdue dashboards read zero. Inventory data must reflect reality to support real risk governance.

## 12. Version Discovery and Developer Experience APIs

Users should not have to decode internal database fields to get clear answers. A good portal lets developers quickly look up:

- **Which version am I running?** Effective golden path, runtime, delivery, and policies.
- **How long is it supported?**
- **Which recommended replacement exists?**
- **What changed and why?**
- **How do I upgrade, and with which tools/docs?**
- **Does my service have blockers or exceptions?**
- **Which team supports me if something breaks?**

### 12.1. Reference API Response

~~~json
{
  "pathId": "java-http-api",
  "versions": [
    {
      "version": "3.0",
      "state": "SUPPORTED",
      "releasedOn": "2027-10-15",
      "endOfSupport": null,
      "recommendedForNewServices": true,
      "supportContract": "/golden-paths/java-http-api/3.0/support"
    },
    {
      "version": "2.4",
      "state": "DEPRECATED",
      "releasedOn": "2027-01-15",
      "deprecatedOn": "2027-10-15",
      "endOfSupport": "2028-01-15",
      "recommendedForNewServices": false,
      "replacementVersion": "3.0",
      "migrationGuide": "/golden-paths/java-http-api/migrate-2-to-3"
    }
  ]
}
~~~

This is an **illustrative API**, not a pre-built schema. Apply authorization if responses expose sensitive internal details. Maintain backward compatibility or version the discovery API itself so older CLIs do not break right when teams need upgrade guidance.

### 12.2. Surfacing Status in the Catalog

A service entry might display:

~~~text
Service: inventory-api
Owner: team-inventory
Golden path: java-http-api 2.4
Lifecycle: DEPRECATED
EOS: 2028-01-15
Recommended: java-http-api 3.0
Migration: IN_PROGRESS
Last conformance check: PASS on old baseline
Action: Review migration PR and complete staging verification
Support: team-platform, migration guide
~~~

"PASS on old baseline" must be **interpreted accurately**: it proves the service passed legacy baseline rules at the last check, not `3.0` rules. If verification is missing, show **UNKNOWN** with the reason rather than a misleading green badge.

## 13. Metrics for Operating Version and Support Window Programs

Platform teams must measure both fleet health and upgrade experience—not merely release counts.

| Metric | Suggested Definition | Purpose |
|---|---|---|
| **Supported coverage** | Share of active in-scope services running supported contracts/states | Measures overall ecosystem health |
| **Version distribution** | Service counts by path ID, version, and environment | Reveals fragmentation and upcoming EOS exposure |
| **EOS exposure** | Production services on EOS / near-EOS versions by criticality | Prioritizes risk remediation |
| **Migration lead time** | PR/plan ready to verified target deployment | Improves upgrade tooling |
| **Migration success rate** | Migrations achieving conformance & health / total valid migrations | Measures upgrade path quality |
| **Rollback / incident rate** | Share of migrations failing or rolling back | Exposes weak compatibility testing |
| **Blocker aging** | Open blocker duration grouped by root cause | Guides fixes to tools/docs/contracts |
| **Exception aging** | Overdue or long-lived active exceptions | Curbs unmanaged support debt |
| **Time to notify affected owners** | Decision/advisory to confirmed delivery to right owners | Tests inventory and comms accuracy |
| **Template/docs test freshness** | Share of supported versions passing scaffold-to-deploy tests | Detects drifting promises |
| **Developer effort / satisfaction** | Time spent, tickets, and migration feedback | Tracks product quality for users |

### 13.1. Choosing the Right Denominator

When measuring supported coverage, clearly define **supported scope** and active services. Exclude decommissioned services from the denominator so they do not skew targets, yet never hide difficult live services just to polish KPIs. Segment by environment, criticality, and path rather than comparing dissimilar workloads.

### 13.2. Turning Signals into Product Improvements

- Many migrations fail at the same hook → improve adapters, guides, or hook tests.
- Teams wait days for reviews despite green PRs → streamline workflows and self-service permissions.
- Services updated templates while runtimes stayed old → verify effective configuration in inventory and strengthen upgrade tooling.
- Teams struggle to confirm upgrade completion → improve catalog pages and readiness reports.
- Preview version adoption surges alongside support tickets → delay GA, expand tests, or narrow published scope.

**The goal is not churning versions as fast as possible.** The goal is keeping services safely updatable within supported windows with minimal manual toil.

## 14. Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Using one version number for every component | Cannot tell whether template, API, or runtime broke | Version contracts individually and map path releases |
| Assuming a new template upgrades the whole fleet | Older services keep unpatched pipelines/images/policies | Track live conformance and run structured migrations |
| Marking versions deprecated without an EOS date | Developers cannot plan schedules | Publish clear timelines, support tiers, and cutoffs |
| Treating EOS as automatic workload deletion | Unprepared production outages | Separate support lifecycle from resource lifecycle |
| Sending generic company-wide emails | Affected owners miss notices in inbox noise | Target via catalog and surface in portal/CI |
| Changing defaults silently | Service creation loses reproducibility | Pin/record resolved versions, publish release notes, validate |
| Forcing major upgrades for minor changes | Unnecessary cost and risk | Classify patch/minor/major by real contract impact |
| Failing to test upgrades from older versions | Migrations break even when fresh scaffolds pass | Test upgrade and rollback paths end-to-end |
| Promising rollback for all data changes | Recovery fails mid-incident | Plan data compatibility and irreversible cutover points |
| Legacy services lacking owners | Upgrade notices reach nobody | Enforce catalog ownership and escalation |
| Granting EOS exceptions without expiration | Unsupported versions linger forever | Require review dates, risk owners, plans, and audits |
| Marking "pass" from desired manifests alone | Live runtime/pipeline drift stays hidden | Compare declared vs. effective contracts |
| Ignoring upstream dependency lifecycles | Path support window outlives underlying runtime | Align dependency schedules and replacement options |
| Counting migration PRs instead of healthy deploys | Looks complete while production remains unchanged | Base DoD on live deployment, health, and conformance |

## 15. Checklists for Releasing and Retiring Golden Path Versions

### Launching or Upgrading a Path Version

- [ ] Path ID, version, and accountable owner are assigned.
- [ ] Public contract and compatible vs. breaking change rules are published.
- [ ] Mapping across template, API, runtime, delivery, capabilities, and policy baseline is documented.
- [ ] Supported/preview/conditional matrix is tested per environment.
- [ ] Template scaffolds runnable repos with owner, CI, deploy, telemetry, and docs.
- [ ] Tests cover happy paths, negative policy gates, failure handling, and critical rollbacks.
- [ ] Changelog, support contract, support channel, and versioned docs are ready.
- [ ] Portal/API queries resolved versions and records them in inventory.
- [ ] Impact assessment and upgrade plans cover any breaking changes.
- [ ] Release gate verifies readiness before switching defaults.

### Before Deprecation and EOS

- [ ] Rationale, affected scope, support tier, and concrete dates are published.
- [ ] Supported replacement version or approved risk-mitigation path exists.
- [ ] Inventory identifies all affected services and owners on older versions.
- [ ] Migration guides, tests/validators/upgrade PRs, and recovery plans are ready.
- [ ] Targeted notifications reach owners regularly based on risk and progress.
- [ ] Portal, CLI, API, and catalog display consistent lifecycle, EOS, and replacement data.
- [ ] Exceptions carry owners, conditions, expirations, and tracking.
- [ ] High-risk production apps, data, and dependencies undergo explicit reviews.
- [ ] Representative legacy-to-target migration tests run and produce reports.
- [ ] Clear criteria govern closing new creations or retiring contracts without surprises.

### Confirming an Application Upgraded Successfully

- [ ] Service declares the target path version and valid owner.
- [ ] Pipeline, runtime, and policies pass against **effective configuration**.
- [ ] Built and deployed artifacts record full provenance, digest, and commit.
- [ ] Appropriate unit, contract, integration, policy, and smoke tests pass.
- [ ] Production deployment verified for health and telemetry (if service uses production).
- [ ] Data compatibility and rollback/recovery have been assessed.
- [ ] Catalog/inventory updated with migration state and verification timestamp.
- [ ] Obsolete permissions, resources, and CI hooks cleaned up safely.
- [ ] Runbooks and team docs reflect current runtime, tools, and links.

## 16. Practical Exercises and Self-Check Questions

### Exercise A — Building Lifecycle Policies

A hypothetical IDP supports three golden paths:

- **Java HTTP API:** many production services, relatively long runtime upgrade cycles.
- **Queue worker:** fewer services, tightly tied to queue adapters and message formats.
- **Experimental AI inference:** trial workloads with rapidly evolving APIs and runtimes.

Design **distinct support policies** for each path: preview/GA/deprecation/EOS lifecycles, support tiers per state, affected-owner discovery, migration expectations, concurrent supported versions, and security patching. Explain why one uniform support window cannot fit all three.

### Exercise B — Data-Risky Migration

A **queue-worker 1.x** golden path hits EOS in a few months. Version `2.x` alters checkpoint persistence and event schemas. A payment processing service on `1.x` strictly requires duplicate-processing prevention.

Outline:

1. Which compatibility contracts must be checked between `1.x` and `2.x`?
2. Which tests verify message ordering, retries, idempotency, and checkpoints?
3. How can parallel execution or consumer cutover reduce risk?
4. At what point does code rollback alone fail to recover data state?
5. Which fields belong in owner notifications and migration evidence reports?
6. If the service misses EOS, what must the exception record contain and who must approve?

### Exercise C — Designing Inventory and Discovery APIs

Write a sample inventory record for **notification-api**, originally scaffolded from template `1.3`, currently targeting path `2.2` with a current runtime profile, pipeline `v2`, and a time-boxed exception. Then propose:

- A query to locate services hitting EOS within the next 90 days.
- A method to verify **current effective path version** from live deployments/pipelines rather than trusting catalog declarations blindly.
- An API response returning version, state, EOS date, replacement, and migration guide.
- Criteria for marking migration `COMPLETED`.
- A dashboard view surfacing blockers and owners.

### Self-Check Questions

1. Why must golden path versions and template versions be managed separately?
2. What distinguishes `createdFromTemplateVersion` from `effectiveRuntimeVersion`?
3. Why does "deprecated" not automatically mean "end of support" or "workload shut down"?
4. Which terms belong in a path version's support contract?
5. When an upstream dependency reaches end-of-maintenance earlier than the golden path, what must the platform team evaluate?
6. Why is bumping `declaredPathVersion` alone insufficient to meet migration DoD?
7. When is backporting a security fix preferable to forcing every service onto a major upgrade?
8. What metadata is mandatory to locate all production services nearing EOS?
9. What conditions prevent post-EOS exceptions from turning into indefinite support?
10. Which metric reveals that migration tooling helps open PRs yet causes runtime failures?

**Exercise completion criteria:** policies and designs must clearly specify **versions and states**, **affected owners**, **support end dates**, **evidence-backed upgrade paths**, **bug-fix commitments**, and **risk controls when deadlines are missed**.

## Conclusion

Managing versions and support lifecycles for each golden path means managing **the long-term product promise of an Internal Developer Platform**. Beyond versioning templates, platform teams must publish supported combinations of APIs, runtimes, capabilities, CI/CD, guardrails, and observability paired with explicit lifecycle states and support windows.

Backed by live catalog and inventory data, targeted deprecation notices, tested migrations, and time-boxed exceptions, product teams stay productive through self-service without getting stranded on aging infrastructure. Strong lifecycle governance lets the platform team iterate continuously while ensuring existing services retain **safe upgrade paths, clear accountability, and sustainable operability**.
