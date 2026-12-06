# Defining Customization Levels While Preserving Platform Support Commitments

## Learning Objectives

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, we design an **Internal Developer Platform (IDP)** as an internal product enabling developers to self-serve service creation, resource provisioning, deployment, and operations along **golden paths**. This product connects the service catalog, templates, self-service APIs, guardrails, operational capabilities, and developer experience measurement.

One question determines a golden path's success: **What can development teams change while allowing the platform team to maintain commitments on quality, operability, and support?**

Locking down every decision pushes teams toward workarounds. Allowing unrestricted edits everywhere turns templates, pipelines, runtimes, and support into an untestable sprawl of configurations. Proper design **enables intentional customization backed by transparent contracts and clear responsibility boundaries**.

After this lesson, you will be able to:

1. Distinguish standard defaults, supported customization parameters, extension points, exceptions, and unsupported configurations.
2. Build a **support contract** specifying capabilities, support scope, responsibilities, internal SLOs/SLAs where applicable, versioning, and incident handling.
3. Use a **capability catalog, profiles, schemas, policies, and APIs** to expose customization tiers instead of letting users arbitrarily edit underlying infrastructure.
4. Design **extension points** that can be tested, upgraded, and retired without breaking the golden path.
5. Decide when a specialized request should become a shared feature, a time-boxed exception, or a self-managed solution.
6. Measure adoption, fragmentation, support cost, and live experience to tune customization boundaries.

**Running scenario:** The default HTTP API golden path gives **team-inventory** an **inventory-api** service with a repository, CI/CD, container environment, catalog entry, security, and observability. The team asks to resize resources, switch to a canary rollout, attach a sidecar, and bring their own deployment tool. Each request carries very different support implications.

## 1. Why Customization Level Is a Product Decision

A platform with only one rigid configuration is easy to test but fails to cover legitimate needs. Conversely, a platform letting teams freely modify every manifest, swap CI jobs, grant arbitrary permissions, and pick any runtime feels flexible at first, yet creates countless unmanageable combinations. As unmanaged variants multiply, the platform team struggles to:

- Reproduce bugs and maintain accurate troubleshooting docs.
- Guarantee delivery and software supply-chain security.
- Validate compatibility when upgrading runtimes or APIs.
- Preserve consistent service catalog schemas, logs, metrics, traces, and ownership.
- Measure capability reliability and clarify accountability.
- Forecast support workload and maintenance cost across variants.

**Customization is a platform product feature**, so each option must answer: who uses it, for what purpose, with what risk, how it is tested, who fixes failures, and when older versions reach end-of-support.

### 1.1. A "Standard Path" Does Not Mean Every Service Is Identical

Golden paths typically standardize repetitive, complex plumbing: repo creation, metadata, IAM, CI/CD, policies, deployment, and observability. Development teams retain ownership of business decisions: data models, API logic, business tests, library choices, and appropriate SLOs.

For example, the inventory team can pick a different web framework while honoring contracts for HTTP health checks, log/trace metadata, artifacts, secret references, and deployment. As long as valid integration seams exist, the platform need not inspect framework internals. If a framework demands a runtime mechanism beyond platform capabilities, the support boundary must be re-evaluated.

### 1.2. Customization vs. Exceptions

| Concept | Meaning | Example |
|---|---|---|
| **Default** | Applied automatically when user specifies nothing | Small CPU/memory profile, internal networking |
| **Supported option** | Exposed in public contract, tested, and operated | Choosing `small`/`medium`; `rolling`/`canary` where runtime supports it |
| **Extension point** | Stable interface for plugging in custom logic while keeping platform core | Adding business tests or a post-deploy step via defined interface |
| **Managed exception** | Approved divergence for valid reasons, with risk assessment and ownership | Workload needing special kernel settings during transition |
| **Unsupported** | Platform gives no operational or support guarantee under current contract | Homegrown CD pipeline replacing controllers without integration contract |
| **Prohibited by policy** | Blocked from deployment by mandatory rules | Storing plaintext secrets in repos or unauthorized admin rights |

**Unsupported does not mean prohibited.** An experimental project might be permitted to use an unsupported technology if the team owns its operations end-to-end. Conversely, a policy-prohibited configuration cannot bypass mandatory controls simply by slapping an "at your own risk" label on it.

## 2. Multi-Tier Customization Model

Tiers can be structured to satisfy requests with minimal disruption to support commitments.

| Tier | Change Type | Proposed Interface | Commitment Scope |
|---|---|---|---|
| **0 — Standard path** | Uses golden path defaults as-is | Pick template, enter owner/name | Full standard support |
| **1 — Parameterized** | Selects values from allowed lists | API schema, profiles, portal form | Full support across published combinations |
| **2 — Extension point** | Adds behavior via defined interfaces | Plugins/hooks, policy-constrained manifest overlays | Platform supports contract; team owns extension code |
| **3 — Exception** | Significant divergence with business rationale and approval | RFC/exception request, scope & expiration | Conditional support, explicitly noting excluded guarantees |
| **4 — Self-managed outside path** | Product team runs another authorized solution | Registration workflow and integration boundary where allowed | Product team owns everything outside contract |

This is an **illustrative design model**, not an official taxonomy of any IDP framework. An organization can adopt fewer tiers if appropriate. What matters is that users understand **what limits exist** and how moving tiers shifts operational responsibility.

### 2.1. Classifying Example Requests from `inventory-api`

| Request | Suggested Tier | Explanation |
|---|---|---|
| Upgrade profile from `small` to `medium` | 1 | Pre-defined and checked against quota/cost; runtime unchanged |
| Enable autoscaling within supported bounds | 1 | Covered by tested schema, policy, metrics, and caps |
| Choose `rolling` or `canary` | 1 if canary is supported | Clear rollout criteria, monitoring, and rollback |
| Add business unit/integration tests | 2 | Pipeline keeps standard gates; dev team owns tests |
| Add custom metrics and dashboards | 2 | Uses telemetry contract; controls cardinality and permissions |
| Add sidecar from approved registry | 2 or 3 | Depends on policy, resources, lifecycle, and debuggability |
| Replace entire CI/CD with custom system | 3 or 4 | Risks breaking artifact provenance, deploy history, and support |
| Disable secret scanning in production | Prohibited if mandatory policy | Cannot be solved by "choosing another setting" |
| Run workload requiring special privileged rights | 3 or prohibited | Depends on risk, environment, and whether exceptions are allowed |

Classification does not depend merely on YAML line count. A one-line wildcard permission change breaks security boundaries far more severely than adding an entire business library.

## 3. Identifying the "Immutable Core"

The platform team must clearly state the **invariants** that must hold across every supported configuration. These invariants let the service catalog, provisioning, CI/CD, security, and observability continue working together seamlessly.

### 3.1. Common Invariant Groups

**Identity and ownership**

- Every service has a unique ID, an active owning team, and operational contacts.
- Environment, version, and owner metadata stay consistent across catalog, deployments, and telemetry.
- Resources carry labels/scopes showing ownership, cost attribution, and change authorization.

**Security**

- Human and workload identities are authenticated; access follows policy.
- Zero plaintext secrets in Git, logs, or API responses.
- Manifests/deployments pass mandatory policy gates.
- Users cannot escalate privileges beyond authorized bounds merely by tweaking template parameters.

**Software delivery**

- Artifacts are unambiguously identified and traceable to builds/commits.
- Deployments bind artifact, environment, timestamp, and release outcome.
- Post-deploy health verification and incident remediation paths exist.

**Operations**

- Minimum workload-appropriate observability signals exist: logs, metrics, traces, or equivalents.
- Critical alerts and runbooks have owners.
- Mechanisms exist to detect quota risks, startup failures, configuration changes, and drift.

Exact invariants depend on technical requirements and organizational policies. Enforce them across the API, provisioning, CI, admission, and runtime. **A rule living solely inside a portal form is not a reliable safeguard**, since CLIs, direct APIs, and other automation still exist.

### 3.2. Setting Customization Boundaries with Explicit Contracts

For instance, instead of letting developers edit arbitrary Kubernetes Deployment fields, the platform API exposes bounded parameters:

~~~yaml
# Illustrative IDP-defined intent schema only.
apiVersion: platform.example/v1
kind: ServiceSpec
metadata:
  name: inventory-api
spec:
  owner: team-inventory
  template:
    id: java-http-api
    version: "2.2"
  runtime:
    profile: medium
    replicas:
      min: 2
      max: 6
  network:
    exposure: internal
  delivery:
    rollout: canary
    canaryMaxTrafficPercent: 20
  observability:
    profile: standard
    additionalMetrics: true
  extensions:
    integrationTests:
      path: tests/integration
~~~

These values express **intent**, not official APIs of Kubernetes, Backstage, or any specific IDP. The platform translates them into live infrastructure and automation. Input validation schemas should specify:

- **Data types and allowed enums:** profiles, strategies, workload types.
- **Numeric bounds:** replicas, CPU/memory, timeouts, traffic percentages.
- **Cross-field constraints:** canary allowed only when the service emits compatible signals/routing; public exposure gated by rules.
- **Environment-specific rules:** production enforces stricter criteria than `dev` where risk is higher.
- **Defaults and versioning:** identical inputs against the same contract version yield predictable behavior.
- **Error messages and exception links:** users immediately see how to fix issues.

### 3.3. APIs Should Return Effective Configuration

When a user picks the `medium` profile and `canary` rollout, the portal should preview the **effective configuration** (result after applying defaults and policies) prior to provisioning or modifying resources:

~~~json
{
  "service": "inventory-api",
  "templateVersion": "2.2",
  "requested": {
    "runtimeProfile": "medium",
    "rollout": "canary",
    "canaryMaxTrafficPercent": 20
  },
  "resolved": {
    "cpuRequest": "250m",
    "memoryRequest": "512Mi",
    "replicaMin": 2,
    "replicaMax": 6,
    "networkExposure": "internal",
    "rollout": "canary"
  },
  "policyResults": [
    {"id": "owner-valid", "result": "PASS"},
    {"id": "quota-team-inventory", "result": "PASS"},
    {"id": "canary-observability-ready", "result": "PASS"}
  ]
}
~~~

All numbers above are **illustrative assumptions to explain the contract**. In production, profiles and limits must reflect validated runtimes, quotas, and observability capacity. If a request exceeds bounds, the API must return a precise error code, valid ranges, documentation link, and exception instructions where allowed.

## 4. Bounded Customization: Exposing "Knobs" Rather Than Raw Config

### 4.1. Parameters to Expose First

Platform teams should prioritize changes that are **frequent, schema-validatable, minimally disruptive to architecture, and observable in impact**.

| Category | Examples | Accompanying Checks |
|---|---|---|
| **Capacity** | `small`/`medium`/`large`, min/max replicas | Quotas, cost, autoscaling signals, resource ceilings |
| **Release behavior** | `rolling`/`canary`, wait windows | Runtime capability, readiness tests, rollout guardrails |
| **Environment settings** | Non-secret config variables, feature flags | Schema, types, allowed values, environment rules |
| **Dependencies** | Selecting managed database/queue capabilities | Data class, quotas, permissions, backups, networking |
| **Observability** | Enabling tracing, adding custom metrics | Metadata, permissions, cost/cardinality caps |
| **Build variations** | Supported JDK versions, build profiles | Version matrix, dependency locks, build/test reports |

Exposing a small set of well-tested parameters matching real demand beats exposing hundreds of knobs nobody can safely reason about. A parameter is truly "supported" only when it has docs, validation, tests, an owner, and a versioning strategy.

### 4.2. Details Better Kept Behind Abstractions

Items like node pool names, VLAN details, underlying service account implementations, registry paths, credentials, controllers, and deployment plugins are typically **implementation details**. Developers should declare contract-backed needs: CPU requirements, exposure level, dependency type, reliability tier, and environment.

Whenever considering exposing an internal infrastructure detail, ask:

- Is this a common need or a rare edge case?
- Do users have enough context to choose safely?
- Will this value break when underlying infrastructure migrates or upgrades?
- If a user misconfigures it, how far does the platform team's support extend?

Every exposed internal detail becomes a **compatibility commitment** that is hard to revoke later. Self-service APIs should express goals rather than locking users into specific topologies or management tools.

### 4.3. Separating Capability from Implementation

Model a capability like a **managed relational database** using supported attributes (capacity, data class, backup profile, environment) rather than promising users a specific cloud service tier or controller forever.

At the same time, publish attributes that genuinely affect applications—such as wire protocol compatibility, SQL features, supported major versions, limits, and SLOs. **Never hide technical properties applications depend on**; hide only non-contract operational internals.

## 5. Extension Points: Extending Safely Without Breaking the Core

Some needs cannot be met by toggling a profile. Teams may want to run custom contract tests, attach HTTP middleware, export custom metrics, or integrate with an existing approval system. If every team edits core templates directly, every platform upgrade creates merge conflicts.

An **extension point** is a platform-controlled interface letting teams inject behavior with explicit inputs/outputs, permissions, timeouts, validation, and versioning.

### 5.1. Commonly Useful Extension Points

| Phase | Extension Point | Boundary to Protect |
|---|---|---|
| Scaffolding | Add business modules or files from an approved catalog | Preserve ownership, CI, and policy manifests |
| Build/test | Run custom test steps after platform gates | Cannot remove or bypass mandatory checks |
| Deployment | Custom health check / hook with defined interface | Timeout, permissions, exit code, preserve deployment audit |
| Runtime | Config vars, feature flags, approved-profile sidecars | Quotas, identity, networking, trusted artifact source |
| Observability | Custom metrics, trace attributes, dashboards | Data policy, cardinality, permissions, retention |
| Portal/catalog | Components displaying business metadata or links | Keep core schema and owner accountability |

The closer an extension sits to identity, privilege, networking, and production deployment, the stricter its controls must be. A pipeline hook holding production deploy credentials carries far greater risk than a hook running isolated unit tests.

### 5.2. Defining an Extension Point Contract

A solid extension point specifies:

- **Purpose:** intended use cases and explicitly unsupported actions.
- **Interface:** inputs/outputs, schema, contract version, allowed environment variables.
- **Execution order:** before/after which stage, idempotency/retry behavior.
- **Constraints:** timeout, CPU/memory, network access, permissions, secret references.
- **Outcomes:** success/failure codes, logs, artifacts, impact on pipeline status.
- **Stability:** version compatibility, deprecation, and migration rules.
- **Responsibility:** platform owns the framework/hook runner; product team owns hook code.

Example extension contract for **integration tests**:

~~~yaml
# Illustrative IDP pseudoconfiguration, not CI vendor syntax.
extension:
  id: integration-tests
  contractVersion: "1"
  execution:
    phase: after-build-before-publish
    command: "./ci/run-integration-tests.sh"
    workingDirectory: repository
    timeoutSeconds: 600
    networkProfile: isolated-test
    secretReferences: []
  results:
    passExitCode: 0
    reportPath: artifacts/integration-test-report.xml
  policy:
    maySkipRequiredSecurityStages: false
    mayRequestProductionCredentials: false
~~~

This contract must be backed by a concrete runner. The platform guarantees **when conditions hold, the runner executes the hook and collects the report per protocol**; `team-inventory` guarantees its script is meaningful, runnable, and tests business behavior.

### 5.3. Overlay Customization Does Not Mean Editing Everything

Teams may be allowed declarative overlays for select manifest fields, guarded by a **schema allowlist** or effective-state policies rather than free-form edits. For instance, allow adjusting replicas or non-sensitive environment variables while blocking audit tampering or privilege escalation.

If an overlay touches fields managed by the platform, define who remediates drift, which actor owns writes to each field, and how reconciliation works when platform controllers update. **Two controllers writing to the same field without ownership rules** create overwrite loops and hard-to-debug incidents.

## 6. Designing the Support Contract

A **support contract** is a verifiable promise regarding platform-provided capabilities and incident responsibilities. It must be far clearer than a marketing line like "we support all Java services."

Minimum contents include:

1. **Scope:** which templates, runtimes, capabilities, environments, and versions are covered.
2. **Conditions:** which configurations and extension points remain inside the golden path.
3. **Outcomes:** how provisioning success and first healthy deployment are defined.
4. **Responsibilities:** who owns business code, images, CI runners, platform APIs, runtimes, telemetry, and cross-boundary incidents.
5. **Service levels:** support channels, target response times, or internal SLOs/SLAs where committed.
6. **Exclusions:** what sits outside guarantees; policy and exception rules.
7. **Lifecycle:** version support windows, deprecation periods, migration paths, change notices.
8. **Evidence:** operation logs, policy results, deployment records, artifacts, and dashboards needed for triage.

### 6.1. Support Scope Matrix

Example publication for **java-http-api version 2.2**:

| Component | Fully Supported | Conditional | Outside Commitment |
|---|---|---|---|
| Java runtime | LTS versions listed in support matrix | Newer versions under evaluation | Custom-built runtimes outside catalog |
| Build | Standard wrapper/runners and pipeline | Integration test hook per contract | Replacing production-privileged runner with custom tools |
| Resources | `small`/`medium`/`large` profiles within quota | Approved custom profiles | Direct edits to cluster/node settings |
| Deploy | Rolling; canary when environment supports it | Bounded custom pre/post hooks | Bypassing CD integration to write directly to runtime |
| Network | Internal and policy-approved exposures | Public exposure after extra controls | Disabling mandatory access controls |
| Observability | Baseline telemetry, labels, dashboards | Custom metrics/traces matching interface | Turning off minimum required telemetry |
| Support | Template, API, provisioning, and controller bugs | Joint debugging of hook interfaces | Debugging business plugin internals outside platform |

**A matrix is valid only when tied to specific versions and environments.** If canary is not supported on a given runtime yet, do not show it in the portal as a general feature. Future items can be labeled **planned/beta**, never presented identically to **generally supported**.

### 6.2. Defining Support and SLOs at the Right Layer

Distinguish clearly between:

- **Platform API availability/SLO:** ratio of valid requests handled, control-plane uptime.
- **Provisioning reliability:** ratio of valid operations completing and provisioning latency.
- **Deployment orchestration reliability:** ability to reconcile, report accurate status, and surface errors.
- **Application reliability:** `inventory-api` SLIs/SLOs owned by `team-inventory`, depending on both business logic and platform services.

The platform commits to **capabilities it controls**; it cannot guarantee business SLOs for every customized app. When publishing internal SLOs/SLAs, define measurement scope, valid exclusions, support contacts, and verification methods. **Never arbitrarily stamp 99.9% on every capability** without data and operational backing to sustain it.

### 6.3. RACI at the Seam Between Teams

| Scenario | Platform Team | Development Team |
|---|---|---|
| Database creation API fails in orchestrator | Owns fixing automation and platform incident | Supplies operation ID and submitted request |
| Standard template generates unbuildable code | Owns fixing broken template/version | Reports defect citing exact version |
| Integration hook fails due to custom script | Checks runner and hook contract | Fixes script and business tests |
| Pipeline drops policy gate after platform upgrade | Owns platform-managed gates | Assists verifying service impact |
| API returns wrong business data while runtime is healthy | Supplies diagnostic tooling if needed | Owns fixing business logic and releasing |
| Slow requests involving both platform network and DB query | Jointly investigates across boundary using shared telemetry | Jointly investigates and optimizes app side |
| Custom sidecar pushes memory past quota | Points out limits/quota and runtime signals | Adjusts sidecar/profile or requests valid exception |

This responsibility matrix should live right inside golden path docs, catalog pages, and runbooks. When a failure's root layer is unclear, provide a **single triage entry point** rather than forcing developers to hop across teams.

## 7. Decision Process for Customization Requests

Do not turn every request into a new platform API feature, and do not dump every non-standard need onto developers. Establish a lightweight, transparent evaluation flow.

### 7.1. Six Questions Before Opening a New Option

1. **Need and impact:** what problem is the team solving, does a supported option already exist, and what is the business value?
2. **Frequency:** how many teams or workload types share this need? Is it recurring or a one-off?
3. **Boundaries:** does it violate invariants around security, ownership, artifact provenance, deployment, or observability?
4. **Verifiability:** can this choice have schema validation, negative tests, integration tests, and error visibility?
5. **Long-term cost:** who maintains, upgrades, documents, supports, and tests the new combinations across platform changes?
6. **Exit path:** can it be disabled, migrated, rolled back, or retired without stranding applications?

Common, bounded, testable needs belong in **supported options**. Complex needs fitting stable interfaces belong in **extension points**. Rare, higher-risk needs may go through **controlled exceptions**. Requests violating mandatory policies must be rejected with clear explanations.

### 7.2. Decision Flowchart

~~~mermaid
flowchart TD
    A["Receive customization request"] --> B{"Supported capability or profile exists?"}
    B -- "Yes" --> C["Use supported option and update docs if needed"]
    B -- "No" --> D{"Violates mandatory policy?"}
    D -- "Yes" --> E["Reject; cite policy and safe alternatives"]
    D -- "No" --> F{"Expressible via stable extension point?"}
    F -- "Yes" --> G["Use extension contract and test interface"]
    F -- "No" --> H{"Recurring need, broad value, supportable?"}
    H -- "Yes" --> I["Add to new capability backlog; design profile/version"]
    H -- "Not yet" --> J{"Accept exception risk with owner/timebox?"}
    J -- "Yes" --> K["Exception workflow; record support limits"]
    J -- "No" --> L["Team self-managed solution or reject if disallowed"]
~~~

This flowchart is an illustrative guide and never overrides security or infrastructure authorities. Every branch must preserve proper approvals and notify the requester.

### 7.3. Decision Record Template

To standardize reviews, each request can capture:

~~~yaml
# Proposed record format, not tied to any specific tool.
request:
  id: custom-2026-017
  service: inventory-api
  owner: team-inventory
  requestedChange: "Add audit sidecar"
  justification: "Publish structured audit events to existing internal sink"
  proposedLevel: extension
  environment: production
assessment:
  invariantsAffected:
    - workload-identity
    - resource-quota
    - telemetry-data-classification
  securityReview: required
  supportImpact: "Platform supports hook/sidecar admission; team owns audit agent"
  expectedLifetime: "Until platform audit capability is generally available"
  evidence:
    - admission-policy-pass
    - integration-test-pass
    - resource-budget-reviewed
  rollbackPlan: "Disable extension configuration and redeploy previous manifest"
decision:
  status: pending
  approver: "Assigned by organization policy"
  reviewDate: "To be set by approver"
~~~

What matters in the record are **impact, evidence, accountability, and expiration**, not YAML syntax. Handle sensitive data/secret discussions inside policy-compliant tickets; never paste credentials or customer data into records.

## 8. Testing Customization Tiers and Compatibility Matrices

Allowing multiple parameters does not mean every individually working parameter works safely in **every combination**. Canary rollouts in an environment lacking a traffic router, or tracing without version metadata, fail the contract; a small profile paired with a new sidecar can trigger OOM kills.

### 8.1. Separating "Allowed Inputs" from "Supported Combinations"

A compatibility matrix should clarify:

| Axis | Example Values | Relationships to Test |
|---|---|---|
| Template/runtime | Java LTS A/B, Node.js LTS | Build toolchains, image policies, instrumentation |
| Resource profile | `small`, `medium`, `high-memory` | Quotas, limits, runtime capacity |
| Deployment strategy | `rolling`, `canary` | Ingress/traffic control, SLIs, rollback |
| Environment | `dev`, `staging`, `production` | Permissions, policies, quotas, approvals |
| Capability | database, queue, cache | Identity, networking, data class, lifecycle |
| Extension | integration test hook, custom metrics, sidecar | Permissions, resource budget, timeouts, interface version |

Three runtimes × 3 profiles × 2 rollout strategies × 3 environments already yields 54 theoretical combinations before counting capabilities and extensions. You need not run full E2E suites on every combination per commit, yet **you must maintain a deliberate verification strategy**.

### 8.2. Layered Testing Strategy

- **Schema and policy tests:** verify valid and invalid values plus cross-field constraints with positive and negative tests.
- **Contract tests:** prove each extension point handles inputs/outputs, timeouts, error codes, and versioning.
- **Template smoke tests:** scaffold representative profiles, build, run tests, and verify catalog metadata.
- **Pairwise / risk-based combinations:** test commonly interacting pairs plus high-risk scenarios identified by analysis.
- **End-to-end reference services:** run representative configurations completely through provisioning → CI → deploy → observe.
- **Upgrade/migration tests:** confirm services created on older versions upgrade cleanly while keeping contracts and data intact.
- **Fault tests:** simulate timeouts, quota exhaustion, policy denials, hook failures, telemetry gaps, failed rollouts, and rollbacks.

**Pairwise testing** shrinks combination counts, though it cannot guarantee catching every higher-order interaction bug. Combine it with risk analysis and incident history.

### 8.3. Testing Contract for a Canary Option

Once the portal allows selecting `canary`, verify:

1. **Precondition:** target environment has a traffic router/rollout controller; app emits version metadata and reliable signals.
2. **Policy:** initial traffic cap, observation window, promotion permissions, abort triggers.
3. **Positive test:** create release, shift partial traffic, maintain healthy SLIs, promote completely.
4. **Negative test:** inject controlled faults in a test environment; verify automatic abort or rollback triggers as designed.
5. **Observability:** dashboards separate old/new versions and show deployment events.
6. **Support:** runbook clarifies who owns controller, routing, and business-logic failures.

If an environment lacks required capabilities, **never let users pick `canary` merely because an API enum includes that value**.

### 8.4. Never Let Extension Points Mask Verification Outcomes

A failed hook must never wipe out test reports or mark a pipeline falsely green. Contracts must define when hook errors block releases, whether overrides exist, and who can authorize them.

Similarly, custom code running in restricted sandboxes must run with scoped identities, audit logging, and no production credentials unless strictly justified. **Hook flexibility must carry privilege and resource bounds**; otherwise every hook becomes a policy bypass.

## 9. Version Lifecycle and Compatibility Commitments

Higher customization makes versioning even more critical. A service scaffolded on template 2.1 with extension API v1 may need to upgrade to template 3.0 a year later. Without lifecycle contracts, teams pin forever to old versions and the platform team drowns in indefinite maintenance.

### 9.1. Items to Version Independently Where Appropriate

- **Templates:** starter code, pipelines, repo structure, bootstrap defaults.
- **Platform API:** input/output schemas, errors, auth contracts.
- **Capabilities:** database/queue tiers, supported runtime versions, provisioning behavior.
- **Extension interfaces:** hook schemas, event payloads, contract versions, limits.
- **Runtimes and policies:** changes affecting deployability, privileges, networking, telemetry.
- **Documentation:** quickstarts/references/troubleshooting matched to supported versions.

Minor parameters do not each require separate version numbers, but whenever user-facing behavior can break, compatibility must remain traceable.

### 9.2. Support Windows and Lifecycle States

A published versioning policy might define:

| State | Meaning | Support Expectation |
|---|---|---|
| **Preview / experimental** | Under active trial; interface may change | Limited support, restricted to approved environments |
| **Supported** | Backed by contract, docs, tests, and owner | Incidents handled per published process |
| **Deprecated** | Still runs, scheduled to lose support | Announced deadline (when set) and migration guide |
| **End of support** | No routine fixes or upgrades committed | Must migrate to supported version or alternative |
| **Retired** | Feature removed or closed to new requests | Must handle any remaining dependents |

These are suggested states; organizations must publish exact timelines and scope. Never imply "supported" guarantees a specific response-time SLA unless explicitly committed.

### 9.3. Backward-Compatible vs. Breaking Changes

Compatible changes typically add optional fields whose defaults preserve existing behavior, or enrich logs without breaking schema consumers. Breaking changes remove fields, alter profile semantics, force hooks to emit new formats, or flip default exposure from `internal` to `public`.

For impactful changes:

1. Identify affected teams via catalog and telemetry rather than guessing.
2. Publish changelogs and migration guides.
3. Run old and new contract versions in parallel during transitions where needed.
4. Provide validators, diffs, or automated upgrade PRs when feasible.
5. Track migration progress and plan how unmigrated services are handled.
6. After verification, deprecate and retire on the published schedule.

**Upgrading a template does not automatically upgrade previously generated repos.** Platform teams must separate control-plane updates from per-service repository/workload migrations. Pushing automated edits to app files without proper review risks breaking business logic.

## 10. Controlled Exceptions and "Escape Hatches"

An escape hatch provides a route for valid needs not yet covered by a golden path. Good escape hatch design avoids both extremes: suffocating innovation or turning exceptions into rubber-stamped policy bypasses.

### 10.1. Required Details for an Exception

| Item | Example |
|---|---|
| Service, owner, environment | `inventory-api` / `team-inventory` / `production` |
| Rule or assumption overridden | Sidecar requires additional network egress |
| Technical/business rationale | Existing audit sink lacks a standard platform adapter |
| Risk and impact assessment | Extra memory, sensitive audit stream, external dependency |
| Mitigations | Resource budget, scoped rights, image scan, telemetry |
| Review date | Re-evaluate once official platform audit capability launches |
| Approver | Policy/risk owner per organizational governance |
| Support responsibility | Platform supports orchestration; team owns sidecar logic |
| Return-to-standard plan | Remove sidecar after migrating to supported capability |

An exception may **approve an alternate implementation within allowable policy bounds**. It does not silently waive statutory, security, or mandatory authorization requirements.

### 10.2. Exception States Should Be Traceable

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> TRIAGED
    TRIAGED --> REJECTED: Insufficient rationale or policy violation
    TRIAGED --> REVIEWING: Eligible for review
    REVIEWING --> APPROVED: Conditional with owner
    REVIEWING --> REJECTED
    APPROVED --> ACTIVE: Deployment conditions verified
    ACTIVE --> REVIEW_DUE: Reached review date
    REVIEW_DUE --> EXTENDED: Renewal approved
    REVIEW_DUE --> MIGRATED: Returned to golden path
    REVIEW_DUE --> EXPIRED: No longer valid
    EXTENDED --> ACTIVE
    REJECTED --> [*]
    MIGRATED --> [*]
    EXPIRED --> [*]
~~~

Approvals, scope, expirations, and owners should reside in an audited system. Developers should see active exceptions and their effect on the service's support contract right in the portal.

### 10.3. When Should an Exception Become a Standard Capability?

Recurring exceptions are product signals. If multiple teams attach the same sidecar to ship audit events, the platform team should consider building a managed audit capability with its own API, secure defaults, telemetry, and SLOs.

Before standardizing, verify:

- Is shared demand broad enough to justify investment?
- Can a clean abstraction fit, or does every team still need bespoke behavior?
- Can it be tested and operated at sustainable cost?
- Will supporting it cut tickets and risk compared to keeping exceptions?
- Is there a migration path from existing custom setups and a plan to retire the exceptions?

Never turn every exception into a new parameter simply to reduce short-term tickets: bloating public APIs creates long-term compatibility debt.

## 11. End-to-End Example: Three Requests from the Inventory Team

Assume `inventory-api` was created via the Java HTTP API golden path, runs in `dev` and `staging`, and has standard CI, policies, catalog, and dashboards. `team-inventory` submits three successive requests.

### Case A — Increasing Resources Due to Latency Spike

**Need:** during `staging` load tests, p95 latency rises because CPU nears saturation. The team wants to scale from `small` to `medium`.

**Classification:** Tier 1, supported parameter.

**Design steps:**

1. Developer updates resource profile via the portal or version-controlled declaration.
2. API validates permissions, quota, and profile values.
3. Preview displays updated CPU/memory and projected cost impact where available.
4. Provisioner/deployer reconciles desired state through a managed pipeline.
5. Runtime checks rollout/health; dashboard compares latency and CPU before/after.

**Support contract:** platform team ensures valid profiles apply cleanly and tracks quota/rollout; inventory team runs load tests and confirms the larger profile resolves the business bottleneck.

**Passing evidence:** effective configuration equals `medium`, runtime meets desired replicas within quota, deployment is healthy, and operational signals are recorded. If p95 stays high, further app/query investigation is needed—not necessarily a provisioning bug.

### Case B — Adding a Custom Integration Test

**Need:** before publishing an artifact, the team wants to verify `inventory-api` does not break downstream contracts.

**Classification:** Tier 2, extension point via test hook.

**Design steps:**

1. Team places tests at the contract-supported path.
2. Hook runner executes under scoped identity connected to test dependencies.
3. Test report and exit code attach to the pipeline and commit record.
4. If tests fail, release publishing is blocked per hook policy.
5. Runner logs distinguish interface/infra failures from business script failures.

**Support contract:** platform owns the runner, execution environment, and report publishing; inventory team owns script logic, test data, and flaky tests. Core platform security gates stay intact.

**Passing evidence:** hook receives expected inputs, finishes within timeout, publishes queryable reports, and enforces gate outcomes. A negative test intentionally exiting non-zero in a test environment must block release publishing as documented.

### Case C — Replacing the Entire Deployment Tool

**Need:** `team-inventory` wants to swap out golden path CD for a custom controller to support a specialized routing model.

**Classification:** Tier 3 or 4 depending on integration capability, potentially a new capability if recurring.

**Impact assessment:** a custom controller could break portal deployment status, drop rollout events/digests, bypass policy gates, violate IAM boundaries, and lose dashboard annotations.

**Handling steps:**

1. Clarify whether specialized routing genuinely requires a new controller or merely extends existing canary options.
2. If a supported deployment interface exists, prefer it and test the contract.
3. If swapping tools is unavoidable, file an RFC specifying scope, policies, owner, support split, SLIs, and rollback.
4. Approve only if mandatory invariants stay intact and verifiable.
5. Publish explicit support boundaries: the team operates the custom controller; the platform supports only approved integration seams.

**Passing evidence:** deployment traceability, policy enforcement, health/rollback, and access controls remain verifiable per decision; otherwise, the workload cannot carry supported golden-path status.

## 12. Measuring Customization, Support Cost, and Developer Experience

Because a golden path is an internal product, **success is not maximizing the count of knobs/options**. Track both utility and downstream cost of every option.

### 12.1. Proposed Metrics

| Metric | Suggested Definition | Usage |
|---|---|---|
| **Golden-path adoption** | Eligible new services using golden path / total eligible new services | Confirms path covers core needs |
| **Default adoption rate** | Share of services keeping each default untouched | Detects whether defaults actually fit |
| **Customization frequency** | Selection rate for each profile/extension | Shows which options earn their keep |
| **Exception rate** | Share of requests needing exceptions, categorized by reason | Reveals capability gaps |
| **Support tickets per config** | Tickets per template/runtime/profile/extension, normalized by usage | Flags high-maintenance combinations |
| **Time to first healthy deployment** | Valid request to first deployment meeting DoD | Compares default vs. customized journeys |
| **Provisioning and rollout success** | Operation/deployment success rate by profile | Pinpoints integration quality issues |
| **Upgrade lag** | Gap between supported versions and live service versions | Prioritizes migrations and deprecations |
| **Policy violations / drift** | Share of configs blocked or drifted and remediation time | Assesses guardrails and doc clarity |
| **Developer satisfaction** | Surveys on choice clarity, support boundaries, and error handling | Guides product improvements |

### 12.2. Interpreting Metrics Carefully

If 80% of teams switch from `small` to `medium` after week one, `small` may be undersized **for that segment**. Before changing the default, inspect actual workloads, cost, quotas, CPU saturation, and traffic patterns—some teams pick `medium` simply out of habit.

If turning on a custom hook triggers many tickets, classify causes: poorly documented interface, unclear timeouts, missing permissions, or buggy user scripts. Fixing the contract or diagnostics often solves the issue without deleting the feature.

If an exception recurs for the same root cause, treat it as backlog prioritization data. If only one critical team requires specialized tech, conditional support may still make business sense: product decisions are not purely volume-driven.

**Normalize cross-team comparisons for complexity and risk.** Do not label a golden path "worse" simply because heavily customized production workloads take longer than simple demo apps.

## 13. Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Forcing every service into one fixed config | Developers build shadow platforms or copy infra manually | Expose profiles aligned with common needs |
| Allowing arbitrary overrides on every manifest field | Invariants break; impossible to test or support | Use schema allowlists, policies, and extension points |
| Enforcing policies only in the portal | CLI/API callers bypass rules | Enforce at APIs and authoritative execution layers |
| Marketing preview features as supported | Users expect non-existent SLOs | Publish support tiers and limits by version |
| Blurring hook code vs. hook runner ownership | Tickets ping-pong between teams | Document clear ownership seams, logs, and reports |
| Treating "unsupported" as "prohibited" | Blocks valid use cases or unintentionally bypasses policy | Separate support scope from mandatory compliance rules |
| Turning every exception into a new API option | API bloats; combinations become untestable | Prioritize by frequency, value, and operating cost |
| Granting exceptions without expiration or owner | Non-standard risks linger indefinitely | Require review dates, owners, and return-to-standard plans |
| Leaving extension interfaces unversioned | Upgrades silently break developer plugins | Version contracts with deprecation and migration |
| Updating templates without migrating older repos | Security and tech drift widens across fleet | Provide migration PRs, version inventory, and support plans |
| Promising application-level SLOs from the platform | Misplaced blame when business logic fails | Commit only to capabilities under platform control |
| Failing to test option combinations | Production failures despite passing single-option tests | Run risk-based matrix and reference-service tests |

## 14. Process for Building a Support Contract for a New Golden Path

A platform team preparing a golden path for **background workers** can follow this sequence:

1. **Select standard need:** common queue consumer, supported runtimes, managed dependencies.
2. **Define DoD:** worker consumes and processes a test message, catalog metadata is complete, logs/metrics/queue-lag visibility exist.
3. **Document invariants:** owner, workload identity, secret references, artifact provenance, retry/dead-letter limits, observability.
4. **Pick defaults/profiles:** worker concurrency, CPU/memory, max retries, backoff, test data, `dev` TTLs.
5. **Choose supported knobs:** queue capabilities, bounded concurrency, max replicas, alert profiles.
6. **Design extension points:** custom message validation, business handlers, test hooks, contract-compliant metrics.
7. **Author support matrix:** supported environments/runtimes/versions; runner vs. handler failure ownership.
8. **Write schemas/policies:** validate pre-provisioning; enforce again in IaC/admission/CI and runtime.
9. **Test:** run a sample worker through happy paths plus quota, policy, retry, dead-letter, and dependency-outage faults.
10. **Publish docs:** quickstart, reference, effective config, troubleshooting, version, support channels.
11. **Monitor live usage:** customization rates, tickets, time to first healthy run, and feedback.
12. **Evolve the contract:** adjust defaults, versions, or capabilities based on evidence without silent changes.

Each step needs a clear owner and verification artifact rather than merely marking "designed."

## 15. Checklist for Reviewing Customization Levels and Support Commitments

### Scope and Contracts

- [ ] Golden path documents use cases, limits, environments, and supported versions.
- [ ] Defaults, supported options, extension points, exceptions, unsupported, and prohibited tiers are distinguished.
- [ ] Mandatory invariants for owner, permissions, artifacts, deployment, and telemetry are published.
- [ ] API/portal previews effective configuration and policy checks prior to creation or modification.
- [ ] Each customizable field specifies type, bounds, cross-field rules, and clear error messages.
- [ ] Support contract names owners, incident boundaries, support scope, and exclusions.
- [ ] Preview/beta items are clearly separated from supported features.
- [ ] Users know which extensions can be enabled and who maintains extension code vs. runner.
- [ ] Support channels and ticket procedures reference operation/deployment IDs.

### Enforcement and Verification

- [ ] Policies are enforced at APIs, provisioning, CI/admission, or runtime per authority.
- [ ] Positive and negative tests cover individual options and high-risk combinations.
- [ ] Extension points specify contract versions, timeouts, permissions, outputs, and logs.
- [ ] Reference services test key profiles end-to-end.
- [ ] Rollback/migration plans exist when parameters or contracts change.
- [ ] Changes trace back to owner, commit, artifact, deployment, and policy results.
- [ ] Exceptions include assessment, owner, scope, expiration, audit, and return path.
- [ ] Deprecation/end-of-support plans prevent maintaining infinite legacy versions.
- [ ] Telemetry tracks customization rates, errors, tickets, and developer experience.

## 16. Hands-On Exercises and Self-Check Questions

### Scenario A — Classifying Customizations

A default API golden path provides a managed container runtime, rolling rollouts, internal exposure, and standard telemetry. Four teams make requests:

- Team A wants to raise replicas from 2 to 4 due to traffic growth.
- Team B wants to add a custom contract test step for their application.
- Team C wants to deploy a different image via their own custom controller without emitting deployment events.
- Team D wants to store an access token directly in their repository to skip setting up a secret store.

**Tasks:** assign the appropriate customization tier for each request; identify affected invariants; describe how the platform API should respond; specify which team supports failures. For mandatory policy violations, explain the rejection and safe alternative.

### Scenario B — Designing a Worker Contract

You own a golden path for a worker reading from a queue and updating a database. Development teams request options for:

- Worker concurrency within a bounded range.
- Retry and dead-letter profiles.
- Integrating a custom message validation hook.
- Reading from a queue in a different environment.
- Disabling all logs to save money.

**Tasks:** build a table classifying supported/default/extension/exception/prohibited; write a conceptual input schema for three valid options; specify environment checks, minimum telemetry, negative tests, and platform vs. service team responsibilities.

### Scenario C — Evaluating Whether an Exception Should Become a Product Feature

Over three months, multiple teams requested the same exception for a custom audit sidecar. Some teams hit OOM errors and others reported missing traces.

**Tasks:** design an evidence-gathering process, assess shared demand, outline the support model if productized as a platform capability, explain multi-profile testing, and plan migration off legacy exceptions.

### Self-Check Questions

1. Why does an input field being accepted in YAML not automatically make it a **supported option**?
2. What is the difference between **unsupported** and **prohibited**? Give one example of each.
3. Which invariants keep a service observable and traceable even after a team customizes its pipeline?
4. When an extension hook fails, what belongs to the platform team vs. the development team?
5. Why does the number of configuration combinations grow rapidly, and what are the limits of pairwise testing?
6. What must a support contract include so cross-boundary incidents are resolved without blame-shifting?
7. When many teams override a current default, what evidence should you gather before changing it?
8. How should time-boxed exceptions be governed so they do not turn into a permanent parallel platform?

**Exercise grading criteria:** solutions must let developers self-serve supported variations, protect invariants, include tests and operational evidence, clearly state responsibilities, and address edge cases and upgrade lifecycles.

## Conclusion

An effective golden path neither locks down every developer decision nor exposes raw infrastructure for unbounded tweaking. An **IDP operated as an internal product** delivers sensible defaults, supported parameters, contracted extension points, and transparent exception workflows. Across every valid route, the service catalog, self-service APIs, templates, provisioning, guardrails, CI/CD, and observability must uphold core invariants.

Support commitments are credible only when paired with **explicit scope, ownership, versioning, automated tests, telemetry, incident procedures, and upgrade paths**. Measuring customization demand, operational quality, and developer experience tells the platform team when to open new options, when to standardize a new capability, and when to hold firm boundaries to protect product quality.
