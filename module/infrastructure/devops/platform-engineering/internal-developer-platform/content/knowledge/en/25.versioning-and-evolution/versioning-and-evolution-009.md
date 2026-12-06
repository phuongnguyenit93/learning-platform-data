# Managing Customization Paths to Prevent Each Team from Becoming a Separate Product Branch

An organization has many teams with different needs. The payments team needs an extra approval step before provisioning a database; the analytics team wants a template with Spark and object storage; the mobile team wants a custom pipeline; a regulated group needs longer audit retention; and another group wants to alter the portal UI and naming conventions. Initially, the platform team satisfies each request by copying templates, adding custom code branches, or editing workflows directly for one team. After a few quarters, the IDP accumulates dozens of variants: nearly identical templates differing by a few lines, plugins calling unversioned internal APIs, ownerless policy overrides, and every upgrade requiring manual fixes across every branch.

The problem is not that teams have different needs. The problem is implementing differences where no contract and no lifecycle exist. When every request spawns another fork, the platform gradually fragments into separate products: new features fail to reach all teams, bugs must be patched repeatedly, security baselines drift, and the platform team loses the ability to predict release impacts.

Managing customization means designing intentional extension mechanisms so the IDP fulfills valid requirements while preserving a single product core, a unified set of contracts, and an operable evolution path. Variations should be expressed through schema-backed configuration, template composition, scoped policies, supported plugins/API extensions, or workflow hooks. Forking should be an exception with clear justification, an owner, visible costs, and a plan to return to the standard path.

Within **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, the IDP helps developers self-create services, provision resources, and deploy via standardized paths. Common customization touchpoints include the service catalog, golden paths, templates, resource profiles, approvals, policies, pipelines, portal, provider adapters, secret integrations, and observability. This lesson covers classifying needs, designing extension points, managing configs and templates, building plugin/API contracts, controlling tenant overlays, version compatibility, customization budgets, governance, deprecation, and migrating off forks.

Models, schemas, and thresholds in this lesson are examples. Organizations must adapt them to their architecture, criticality, compliance needs, tenant count, and operational capacity. An extension is considered supported only when it has an owner, contract, versioning policy, tests, telemetry, documentation, and a support path.

## 1. Why Customization Sprawl Makes an IDP Hard to Evolve

An individual tweak may look reasonable, yet the accumulation of unmanaged modifications produces product fragmentation.

### 1.1. Signs of Customization Sprawl

- Numerous near-duplicate template copies.
- Teams maintaining forks of the portal, CLI, or workflow engine.
- A template needing custom patches on every platform release.
- Plugins calling private APIs or querying internal databases directly.
- Policy exceptions existing indefinitely.
- Multiple status semantics for the exact same capability.
- Field names, labels, and resource defaults varying across teams.
- No visibility into which extensions are used or who owns them.
- Platform releases delayed due to incompatibilities with a forgotten fork.
- Bug fixes applied inconsistently.
- Teams able to deploy new extensions without compatibility tests.
- Security baselines silently altered via local overrides.

### 1.2. Hidden Costs

| Cost | Manifestation |
|---|---|
| Upgrade cost | Having to merge and test every fork |
| Support cost | On-call engineers must understand numerous variants |
| Security cost | Inconsistent baselines and policies |
| Reliability cost | Broken extensions disrupt shared workflows |
| Product cost | New features cannot roll out uniformly |
| Knowledge cost | Logic trapped in individual or team scripts |
| Testing cost | Version × tenant × plugin matrix explodes |
| Exit cost | No clear path back to standard Golden Paths |

With $N$ forks where each release requires separate testing and merging, maintenance costs scale with both the number of branches and their divergence—not just lines of code.

### 1.3. Not Every Difference Is a Problem

Some differences are necessary:
- Different regions/providers.
- Different compliance policies.
- Workload-specific resource profiles.
- Risk-based approvals.
- Team ownership and naming conventions.
- Differing lifecycles and retention policies.

The goal is bringing these variations into a supported, governed model.

## 2. Classify Customization Needs Before Choosing a Solution

Never start by asking "Can we fork it?" Classify the requirement by level of intervention.

| Type | Description | Example | Risk level |
|---|---|---|---|
| Configuration | Selecting values within an existing schema | Region, size, quota profile | Low if validated |
| Composition | Combining standard components | Template combining API + database + dashboard | Low to medium |
| Policy variation | Adjusting rules within controlled scope | Production approval rule | Medium |
| Extension/plugin | Adding behavior via a public contract | Custom validation hook | Medium to high |
| Adapter/integration | Connecting another provider or system | Internal artifact registry | High; requires contract |
| Fork | Splitting codebase or logic from main releases | Custom portal | Very high |

### 2.1. Configuration

Use when differences are simply anticipated values or selections. Configurations should have:
- Schemas and types.
- Defaults.
- Validation.
- Scopes.
- Owners.
- Versions.
- Audits.
- Protection against disabling mandatory guardrails.

### 2.2. Composition

Use when a need can be met by assembling standard capabilities. For instance, an API service template combining a repository, pipeline, database profile, and dashboard. Composition reuses building blocks without changing core behavior.

### 2.3. Extension

Use when behavior is needed that the platform does not yet provide, provided it runs through a pre-designed contract—such as a hook validating metadata before a request is accepted.

### 2.4. Fork

A fork creates an independent behavioral or codebase branch. It may be warranted when:
- Regulatory or isolation requirements exist that the core cannot meet in a reasonable timeframe.
- A capability requires major architectural changes incompatible with existing extension contracts.
- A team is piloting a product direction not yet accepted into the core.

Forks must be treated as independent products with dedicated owners and costs—not casual workarounds for routine requests.

## 3. Design Principle: One Core, Many Contracted Extensions

An IDP needs a core responsible for behaviors requiring strict consistency:
- Identity and authorization enforcement.
- Tenant isolation.
- Workflow state machines and idempotency.
- Auditing and correlation.
- Policy enforcement points.
- Resource ownership/ledgers.
- API compatibility.
- Observability conventions.
- Upgrade and lifecycle management.

Extensions can add behavior within published boundaries. They must never bypass security boundaries, introduce a second writer for the same resource, or directly mutate core state stores.

~~~mermaid
flowchart TB
    U["Developer / Team"] --> P["IDP Portal / API"]
    P --> C["Platform Core"]
    C --> I["Identity and policy enforcement"]
    C --> W["Workflow and resource ledger"]
    C --> A["Audit and observability"]
    C --> X["Supported extension contracts"]
    X --> T["Template composition"]
    X --> H["Validation / workflow hooks"]
    X --> D["Provider and system adapters"]
    X --> G["Team configuration overlays"]
    T --> R["Approved resource profiles"]
    H --> C
    D --> E["External systems/providers"]
    G --> C
~~~

### 3.1. Extension Boundaries

Every extension must declare:
- Input/output contract.
- Capabilities and scope.
- Required permissions.
- Timeout/deadlines.
- Retry/idempotency semantics.
- Version compatibility.
- Error mappings.
- Data classification.
- Resource side effects.
- Telemetry.
- Owner/support contact.
- Deprecation policy.

### 3.2. Never Expose Internal Implementation as a Public Contract

Discourage extensions from:
- Querying internal database tables directly.
- Calling private endpoints lacking compatibility guarantees.
- Importing internal portal packages.
- Patching workflow state directly.
- Reading secret stores with shared admin privileges.
- Relying on unpublished internal queue/topic names.

Internal implementations can change in minor releases. Extensions must use published, versioned APIs, schemas, and events.

## 4. Building a Customization Catalog

A platform product should publish a catalog of supported extension points so developers do not have to ask platform engineers every time they need variation.

### 4.1. Extension Catalog Entry

An entry can include:
- Extension ID and display name.
- Category/capability.
- Purpose and supported use cases.
- Owner.
- Contract/API version.
- Supported platform versions.
- Required permissions.
- Data access scope.
- Resource side effects.
- Availability/criticality.
- Test status.
- Documentation.
- Support/SLO.
- Deprecation status.

### 4.2. Extension Registry Schema

~~~yaml
extension:
  id: team-metadata-validator
  category: request-validation
  owner: platform-governance
  contractVersion: v1
  compatiblePlatform:
    min: 3.4.0
    maxExclusive: 5.0.0
  entrypoint: https://extensions.internal/metadata/validate
  timeoutMs: 1500
  permissions:
    - catalog.metadata.read
  sideEffects: none
  dataClassification: internal
  criticality: non-blocking
  lifecycle:
    state: supported
    reviewAt: "2027-03-01"
  telemetry:
    required: true
~~~

This is a pseudo-schema. The registry must be validated and signed/approved under the organization's trust model.

### 4.3. Discovery and Self-Service

Developers should easily discover:
- Which extensions exist.
- Which extension fits which task.
- Input schemas and examples.
- Compatibility ranges.
- Permissions required.
- Owners and support.
- Costs or quotas if applicable.
- How to test in a sandbox.
- How to disable or remove.

## 5. Configuration Over Forks

If variation is purely data, use configuration rather than forking code.

### 5.1. Configuration Schema

A well-designed configuration has:
- Types and validation.
- Allowed values.
- Safe defaults.
- Descriptions.
- Owners.
- Versions.
- Deprecation metadata.
- Policy constraints.
- Migration rules.

~~~yaml
serviceProfile:
  schemaVersion: 2
  name: payments-api
  owner: team-payments
  environment: production
  resources:
    database:
      class: managed-postgresql
      sizeProfile: high-availability
      backupPolicy: regulated
    deployment:
      replicas: 3
      availabilityZoneSpread: true
  controls:
    approvalProfile: production-change
    auditRetention: regulated
~~~

### 5.2. Scope and Precedence

Configuration can sit at multiple scopes:
- Platform defaults.
- Organization.
- Business unit.
- Team.
- Service.
- Environment.

Never leave precedence implicit. An example rule:
1. Platform mandatory constraints always apply.
2. Organization policies can tighten constraints.
3. Team configs pick values within allowed sets.
4. Service configs override permitted fields.
5. Runtime secrets/identities are managed by dedicated systems.

Never allow a team to override a platform deny or turn off mandatory auditing using lower-level configuration.

### 5.3. Config Resolution Must Be Explainable

When a value resolves, users and operators should see:
- Effective value.
- Configuration source.
- Precedence rules.
- Applied policy constraints.
- Version/commit.
- Last updated timestamp.
- Reason any override was rejected.

This simplifies debugging config drift and avoids "magic defaults."

## 6. Composition and Template Reuse

Templates are one of the easiest places for forks to breed. Many teams start by copying a standard template and editing it for themselves.

### 6.1. Prefer Composition

Instead of copying entire templates:
- Use reusable modules/components.
- Declare resource profiles.
- Select pipeline stages.
- Attach optional capabilities.
- Bind policy bundles.
- Add documentation/metadata.
- Select approved plugins/hooks.

For example, a service template can compose:
- Runtime skeleton.
- CI pipeline.
- Deployment profile.
- Database capability.
- Secret bindings.
- Observability defaults.
- Ownership metadata.

### 6.2. Limit Deep Inheritance

Deep inheritance creates hard-to-trace dependencies: template C inherits from B, B from A, with each layer overriding fields. When A changes, predicting how C breaks becomes difficult.

Prefer:
- Explicit composition.
- Small interfaces.
- Version pinning.
- Explicit overrides.
- Dependency graphs.
- Rendered output inspection.

### 6.3. Template Overlays

Overlays can add metadata or team defaults, within bounds:
- Override only permitted fields.
- Never alter security baselines.
- Never arbitrarily alter owner/tenant identities.
- Never execute arbitrary scripts with platform credentials.
- Pass schema validation.
- Support diffs and approvals when required.
- Pass compatibility tests.

### 6.4. Composition Example

~~~yaml
template:
  id: http-service
  version: 4.2.0
  components:
    - ref: runtime/node-service@3.1.0
    - ref: pipeline/standard-ci@2.4.0
    - ref: deployment/kubernetes-service@5.0.0
    - ref: observability/golden-signals@2.2.0
  optional:
    - id: managed-postgresql
      profiles: [standard, high-availability]
    - id: async-worker
      profiles: [worker]
  constraints:
    required:
      - service-owner
      - security-baseline
      - audit-metadata
~~~

Compositions must pin versions or use ranges under explicit policy. Never silently pull `latest` components in production builds.

## 7. Designing Safe Plugins and Hooks

Plugins can add validation, enrichment, provisioning adapters, or notifications. Because they are powerful extension points, they require strict boundaries.

### 7.1. Hook Types

| Hook | When it runs | Example |
| --- | --- | --- |
| Validate | Before accepting requests | Validate metadata |
| Enrich | Augments data | Attach cost center |
| Approve | Inside approval flows | Route to approver |
| Provision adapter | When creating resources | Call provider API |
| Post-provision | After resources become ready | Register observability |
| Notify | On state changes | Emit events to team systems |
| Cleanup | Upon resource retirement | Remove registered dependencies |

### 7.2. Synchronous vs. Asynchronous Hooks

Synchronous hooks fit only short, bounded logic whose output is required before continuing. They need tight timeouts and explicit failure semantics.

Asynchronous hooks fit long-running or non-critical tasks. They require operation IDs, idempotency, retries, statuses, DLQs, and reconciliation.

Never put an unstable webhook on the synchronous critical path if it can block all service creation requests.

### 7.3. Plugin Manifest

~~~yaml
plugin:
  id: cost-center-enrichment
  version: 1.3.0
  contract: request-enrichment/v2
  owner: finops-platform
  permissions:
    - request.metadata.read
    - request.metadata.write:costCenter
  network:
    destinations:
      - finops.internal
  timeoutMs: 800
  failureMode: non-blocking
  idempotency:
    required: true
  data:
    reads:
      - serviceId
      - ownerTeam
    writes:
      - costCenter
~~~

This manifest is illustrative. The platform must enforce permissions at runtime rather than blindly trusting self-declared manifest fields.

### 7.4. Sandboxing and Resource Limits

- Runtime/process isolation.
- CPU/memory limits.
- Network egress allowlists.
- Zero ambient credentials.
- Scoped tokens.
- Secret references instead of secret exports.
- Timeouts/deadlines.
- Concurrency limits.
- Audited invocations.
- Signed artifacts.
- Vulnerability scanning.
- Kill switch / disable toggle.
- Version pinning.

### 7.5. Failure Semantics

Every hook must choose:
- Fail closed: block request if the hook fails.
- Fail open: proceed with existing data.
- Defer: transition workflow to pending.
- Manual review: `NEEDS_ATTENTION`.

Choices depend on hook type. Security policy validation generally fails closed; dashboard enrichment can fail open. Never apply one uniform behavior everywhere.

## 8. Controlled Policy Variations

Policies are where teams often demand differences. Distinguish mandatory policies, policy profiles, and exceptions.

### 8.1. Policy Layers

- Platform baseline: mandatory for all tenants.
- Organization policy: organizational requirements.
- Environment policy: varies across dev/staging/production.
- Workload profile: varies by data/risk classification.
- Team preference: selects strictly from allowed options.
- Exception: waiver with owner, rationale, approval, and expiration.

### 8.2. Never Let Customizations Lower Mandatory Guardrails

Examples:
- Teams can choose longer retention, never shorter than minimum.
- Teams can choose regions within the allowlist.
- Teams can add extra approvals.
- Teams cannot disable mandatory encryption or auditing.
- Teams cannot widen network egress beyond policy.
- Teams cannot omit owner metadata.

### 8.3. Policy Decision Traces

Every evaluation should log:
- Policy bundle/version.
- Input attributes.
- Applicable scope.
- Allow/deny/obligations.
- Exception references.
- Reason codes.
- Evaluation timestamp.
- Evaluator version.

When configs or policies shift, you must be able to explain why the same request produced a different outcome.

## 9. Tenant Overlays and Bounded Variants

Some differences require per-team/tenant settings. Without bounding dimensions, variant combinations multiply rapidly.

### 9.1. Bounded Variant Dimensions

Select a small set of supported dimensions:
- Environment class.
- Data classification.
- Runtime family.
- Region/provider.
- Compliance profile.
- Resource size profile.
- Approval profile.

Do not create a dedicated variant for every team if differences are just naming conventions or minor parameters.

### 9.2. Calculating Variant Combinatorics

Suppose you have:
- 3 environment profiles.
- 2 data classifications.
- 4 runtime families.
- 3 regions.

The theoretical combinations equal 72. Not every combination needs support. Use compatibility constraints to permit only tested combinations.

### 9.3. Variant Registry

A variant needs:
- Stable ID.
- Purpose.
- Allowed dimensions.
- Compatibility matrix.
- Owner.
- Test coverage.
- Default status.
- Deprecation date.
- Migration path.

Avoid naming variants after teams when reusable capability profiles will do.

## 10. Versioning Extension Contracts

Extensions can deploy independently from the core. Contract versions must stay explicit.

### 10.1. Contract Compatibility

Manage separately:
- Platform API version.
- Extension contract version.
- Plugin artifact version.
- Schema version.
- Event version.
- Provider adapter version.
- Template version.
- Policy bundle version.

Never collapse everything into one version number if components have separate lifecycles.

### 10.2. Semantic Versioning and Contract Changes

A common convention:
- Patch: compatible bug fix, unchanged contract.
- Minor: backward-compatible capability addition.
- Major: breaking contract change.

Yet SemVer alone is insufficient. Explicitly define required/optional field rules, enum evolution, error semantics, ordering, and permission changes.

### 10.3. Compatibility Matrix

~~~yaml
compatibility:
  platform:
    version: 4.6.0
  extensions:
    - id: cost-center-enrichment
      contract: request-enrichment/v2
      version: 1.3.0
      status: compatible
    - id: team-metadata-validator
      contract: request-validation/v1
      version: 2.0.0
      status: compatible
  templates:
    - id: http-service
      version: 4.2.0
      status: supported
  policyBundles:
    - id: platform-baseline
      version: 12
      status: active
~~~

Compatibility is established via automated tests and policies—not merely manifest declarations.

### 10.4. Contract Tests

Provider/extension owners must test:
- Valid requests.
- Invalid requests.
- Missing optional fields.
- Unknown enums.
- Timeouts.
- Retries.
- Duplicate events.
- Permission denials.
- Schema evolution.
- Idempotency.
- Error mappings.
- Data redaction.

## 11. Customization Budgets and Product Economics

Every customization creates ongoing maintenance costs. Make those costs visible before accepting it.

### 11.1. Customization Budget

Score proposals across:
- Runtime coupling.
- Security impact.
- Upgrade effort.
- Operational burden.
- Test matrix growth.
- Number of owners/dependencies.
- Support criticality.
- Divergence from standard paths.

An illustrative scale: 1 is low, 5 is high.

| Dimension | Score | Question |
| --- | --- | --- |
| Core coupling | 1–5 | Does it depend on internal APIs/state? |
| Upgrade burden | 1–5 | How much work is required per platform release? |
| Runtime risk | 1–5 | Does extension failure block workflows? |
| Security risk | 1–5 | Does it read/write sensitive data? |
| Test complexity | 1–5 | How many version/config combinations does it add? |
| Ownership clarity | 1–5 | Are owner and on-call clearly defined? |

Never use scores mechanically for approval. Security-critical extensions need deep review even if their total score is low.

### 11.2. Cost of Ownership

Estimate:
- Build cost.
- Per-release test/upgrade cost.
- Runtime hosting.
- On-call/support.
- Security reviews.
- Documentation.
- Migration/exit cost.

Compare against building a shared standard capability. If multiple teams request the same extension, that signals it should move into the core.

### 11.3. Customization Debt Register

Track:
- ID and owner.
- Rationale/business value.
- Type (config/composition/extension/fork).
- Supported contract.
- Compatibility.
- Last tested platform version.
- Known limitations.
- Upgrade effort.
- Review date.
- Sunset/migration plan.

## 12. Governance: Deciding on Customization Requests

A lightweight intake process classifies requests without turning every tweak into a review board bottleneck.

### 12.1. Decision Questions

1. Can the need be solved with existing configuration?
2. Is there a reusable component/template/policy profile?
3. Is the need common across multiple teams?
4. Would adding an extension point create long-term value?
5. Does it impact security boundaries or resource ownership?
6. Can it run off the critical path?
7. Does it have a contract and testable acceptance criteria?
8. Who owns and supports it?
9. What are the upgrade/retirement costs?
10. Can it migrate back to the standard path later?

### 12.2. Decision Flow

~~~mermaid
flowchart TD
    A["Customization request"] --> B{"Is difference only config?"}
    B -->|Yes| C["Schema-backed configuration"]
    B -->|No| D{"Can standard capabilities be composed?"}
    D -->|Yes| E["Template / profile composition"]
    D -->|No| F{"Is there a suitable extension contract?"}
    F -->|Yes| G["Supported extension/plugin"]
    F -->|No| H{"Is there strong business/security justification to fork?"}
    H -->|Yes| I["Time-bound fork with owner and exit plan"]
    H -->|No| J["Decline or add to product roadmap"]
~~~

### 12.3. ADRs for Major Decisions

An Architecture Decision Record should capture:
- Context/problem.
- Options considered.
- Decision.
- Contract and boundaries.
- Security/reliability implications.
- Ownership.
- Compatibility/version plan.
- Cost of ownership.
- Exit/deprecation strategy.

Do not write long ADRs for minor config fields; use ADRs for new extension points, forks, or changes to core boundaries.

## 13. Ownership and Support Model

An ownerless extension is an operational risk.

### 13.1. Responsibilities

| Area | Owner |
| --- | --- |
| Core contracts | Platform product/engineering |
| Extension implementation | Extension owner team |
| Plugin runtime/sandbox | Platform runtime team |
| Policy baseline | Security/platform governance |
| Tenant configs | Tenant/team owner |
| Template components | Component owner |
| Compatibility tests | Core + extension owner |
| Incident response | Owner by failure domain |
| Deprecation | Contract owner + consumer owners |

### 13.2. Support Requirements

Every production extension requires:
- Primary/fallback owners.
- Support channel / on-call expectations.
- SLO or criticality tier.
- Runbook.
- Dashboards/alerts.
- Dependency list.
- Security contact.
- Disable/rollback mechanism.
- Release notes.

Never allow extensions without support paths onto synchronous critical paths.

## 14. Testing Strategy for Customizations

Tests must prove not only that an extension works on its own, but also that it does not break the core or other tenants.

### 14.1. Test Layers

- Schema validation for configs/manifests.
- Unit tests for extension logic.
- Contract tests between core and extensions.
- Compatibility tests across platform versions.
- Integration tests against provider sandboxes.
- Tenant isolation tests.
- Security tests for permissions/networking.
- Failure injection for timeouts/errors.
- Upgrade tests from prior versions.
- End-to-end tests for golden paths.
- Performance/concurrency tests if on critical paths.

### 14.2. Compatibility Test Matrix

Do not test unsupported combinations endlessly. Build an intentional matrix covering:
- Supported platform versions.
- Extension versions.
- Template versions.
- Policy bundle versions.
- API/event schemas.
- Tenant config profiles.

Combinations outside the matrix must be rejected or flagged unsupported rather than running best-effort in production.

### 14.3. Testing Extension Failure Isolation

Test:
- Extension timeouts.
- Extension 500/429 responses.
- Invalid responses.
- Duplicate callbacks.
- Slow responses.
- Network unavailability.
- Expired credentials.
- Revoked extension versions.
- Plugin memory/CPU limits.
- Circuit breakers/disabling.
- Retries without duplicate side effects.

Confirm unrelated workflows stay healthy and developers receive actionable statuses.

## 15. Security and Trust Model for Customizations

Customizations expand privileges and attack surfaces. Define who can publish, invoke, configure, and disable extensions.

### 15.1. Trust Levels

Classify extensions into tiers:
- **Platform-managed:** released and operated by the platform team.
- **Organization-approved:** built by a team, reviewed by security/platform.
- **Team-scoped:** runs only within approved tenants/teams.
- **Experimental:** sandbox only, zero production credentials.
- **Deprecated/revoked:** blocked from new activation.

### 15.2. Least Privilege

- Plugins receive only strictly needed permissions.
- Tokens scoped by tenant/capability.
- Network egress allowlists.
- Zero shared admin credentials.
- Scoped, expiring secret references.
- Artifact signing/provenance.
- Audited invocations and config edits.
- CPU/memory/concurrency quotas.
- Dependency/supply-chain reviews.

### 15.3. Tenant Isolation

An extension running for team A must never:
- Read team B's catalog metadata without permission.
- Use another team's provider credentials.
- Write resources into another tenant.
- Leak secrets into logs/telemetry.
- Use cache keys lacking tenant scope.

Test isolation across API, storage, cache, and event layers.

## 16. How Feature Flags, Variants, and Customizations Differ

Three concepts are frequently conflated:

- **Feature flag:** toggles a capability during rollout or under conditions.
- **Variant/profile:** selects among supported configurations.
- **Customization/extension:** adds behavior or contract-specific integrations.

Feature flags should not turn into permanent configuration systems. Every flag needs an owner, purpose, rollout state, and removal date. Variants need compatibility matrices. Extensions need contracts and lifecycles.

### 16.1. Flag Debt

Track:
- Flag owner.
- Creation date.
- Default.
- Cohort targeting.
- Dependencies.
- Expiry/removal date.
- Test coverage.
- Rollback behavior.

Delete flags once rollouts finish and behavior stabilizes. Never retain dual branches in the core indefinitely.

## 17. Upgrading and Migrating Extensions

Platform releases must identify which extensions are impacted.

### 17.1. Upgrade Flow

1. Publish platform release candidate.
2. Generate compatibility report.
3. Run contract tests.
4. Run extension integration tests.
5. Identify unsupported consumers.
6. Notify owners.
7. Upgrade in staging.
8. Canary selected tenants.
9. Observe failures/latency.
10. Roll out or roll back.
11. Remove deprecated compatibility paths when safe.

### 17.2. Migration Adapters

When old contracts change, temporary adapters can help:
- Map old request schemas to new ones.
- Translate status/error semantics.
- Preserve idempotency/correlation.
- Emit deprecation telemetry.
- Enforce sunset dates.

Adapters must have owners and removal criteria. Never allow adapters to become permanent compatibility layers.

### 17.3. Breaking Changes

Breaking changes require:
- Major contract versions.
- Migration guides.
- Consumer inventories.
- Deprecation windows.
- Automated detection.
- Test fixtures.
- Rollback plans.
- Final removal approvals.

Never alter enum/status meanings within the same version without a migration path.

## 18. Deprecation and Retirement Lifecycle

Extensions, templates, or config options need explicit lifecycles:
- Draft.
- Experimental.
- Supported.
- Deprecated.
- Disabled for new use.
- Sunset scheduled.
- Retired.

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> EXPERIMENTAL
    EXPERIMENTAL --> SUPPORTED
    SUPPORTED --> DEPRECATED
    DEPRECATED --> DISABLED_FOR_NEW_USE
    DISABLED_FOR_NEW_USE --> SUNSET_SCHEDULED
    SUNSET_SCHEDULED --> RETIRED
    EXPERIMENTAL --> REJECTED
    DEPRECATED --> SUPPORTED: Approved extension of support
~~~

### 18.1. Deprecation Notices

Notices need:
- Extension/template/config ID.
- Current version.
- Rationale.
- Affected consumers.
- Replacement.
- Migration guide.
- Deadlines.
- Support contacts.
- Exception paths.

### 18.2. Retiring an Extension Safely

Before disabling:
- Verify usage telemetry.
- List all consumers.
- Migrate/disable dependent templates.
- Drain in-flight invocations.
- Revoke credentials.
- Remove webhooks/subscriptions.
- Preserve audits/history.
- Confirm zero active workflows depend on it.
- Verify rollback/restore options.

## 19. Observability for the Customization Ecosystem

Platform teams need visibility into which extensions run and what impact they have.

Track:
- Active extensions by version.
- Consumers/tenants.
- Invocation counts.
- Success/failure/timeout rates.
- p95/p99 latency.
- Retry/circuit states.
- Resource side effects.
- Permission denials.
- Compatibility test statuses.
- Deprecated version usage.
- Upgrade lag.
- Support incidents.
- Customization debt / ownership gaps.

### 19.1. Correlation

Every invocation should tag:
- Request/workflow ID.
- Extension ID/version.
- Contract version.
- Tenant scope.
- Platform version.
- Policy version.
- Outcome/reason.
- Duration.

Never put tenant names, secrets, or arbitrary inputs into metric labels.

### 19.2. Detecting Extensions as Bottlenecks

If extension latency climbs:
- Separate extension latency from core workflow latency.
- Enforce isolated timeouts and circuit breakers.
- Identify which workflows are critical.
- Check concurrency/queue saturation.
- Temporarily disable or route to manual review per policy.
- Prevent slow extensions from starving shared worker slots.

## 20. Developer Experience and Discoverability

Customization helps only if developers can find which capabilities are already supported.

The portal/catalog should clarify:
- Standard options.
- Supported profiles.
- Extensions/plugins.
- Experimental capabilities.
- Unsupported requests.
- Exception processes.

### 20.1. Discourage Forks Through Documentation

Documentation should guide developers in order:
1. Choose a standard profile.
2. Use the config schema.
3. Compose components.
4. Use the extension catalog.
5. Request a new extension point.
6. Propose a fork only with a clear business case.

Provide clear examples, migration guides, and owner contacts. If developers have to read source code to figure out how to customize, the contracts are not clear enough.

### 20.2. Errors and Validation

When configs/extensions are incompatible, report:
- Which field/contract is invalid.
- Which versions are supported.
- Suggested replacements.
- Owner/support path.
- How to validate in a sandbox.

Never return a bare "unsupported customization" error.

## 21. When Is a Fork Actually Justified?

Forking is not banned outright, but it requires a business case, boundaries, and an exit strategy.

### 21.1. Acceptance Conditions

- Distinct requirement carries lasting value.
- Cannot be met via config/composition/extension within a reasonable timeframe.
- Has an owner and funding.
- Passed security/reliability review.
- Has a test/upgrade strategy.
- Has explicit compatibility boundaries.
- Has a migration/merge/retirement plan.
- Does not weaken tenant isolation or auditing.
- Has a sunset/review date.

### 21.2. Fork Agreement

An agreement should document:
- Fork repository and maintainer.
- Upstream base version.
- Patches and rationale.
- Upstream sync cadence.
- Security patch SLA.
- Supported platform compatibility.
- Test ownership.
- Incident responsibility.
- Exit criteria.
- Sunset/review date.

### 21.3. Forks Must Never Bypass Core Safety Boundaries

Even when forking the portal or templates, forks must still use platform-managed identity, authorization, auditing, workflow idempotency, and resource ownership contracts. Never build bypasses simply because a fork is "just for one team."

## 22. Migrating Forks Back to Standard Paths

A fork can be converged back using these steps:
1. Inventory patches and custom behaviors.
2. Classify into config, composition, extension candidates, and obsolete logic.
3. Identify which behaviors genuinely need to remain.
4. Build config schemas / extension contracts.
5. Implement on the standard path.
6. Run parallel validation/shadow runs.
7. Compare outputs and side effects.
8. Migrate tenant/team configurations.
9. Disable fork writers.
10. Verify workflow/resource ownership.
11. Retire fork deployments and credentials.
12. Archive source/audits per policy.

Never delete a fork before proving the standard path reproduces all required behaviors.

## 23. Runbook: Evaluating New Customization Requests

1. Document the business problem and user journey.
2. Identify capability and team/tenant scope.
3. Check existing standard configs/profiles.
4. Check component/template composition.
5. Look for supported extension/plugin contracts.
6. Assess security, data, and side-effect impact.
7. Estimate upgrade, testing, and support costs.
8. Assign owner and support model.
9. Choose config, composition, extension, fork, or decline.
10. Write acceptance criteria and compatibility tests.
11. Update the extension/customization registry.
12. Set a review/deprecation date.

## 24. Runbook: Handling Broken Extensions After a Platform Upgrade

1. Identify platform, extension, and contract versions.
2. Locate invocation failures/latency by request ID.
3. Identify affected tenants/capabilities.
4. Check for breaking schema/status/permission changes.
5. Temporarily disable the extension or switch behavior per its approved failure mode.
6. Never bypass core policy/security enforcement.
7. Reconcile in-flight side effects and `UNKNOWN` operations.
8. Roll back the extension version or apply a compatibility adapter.
9. Run contract/integration tests.
10. Canary on a tenant and watch latency/errors.
11. Notify extension owners/consumers.
12. Update the compatibility matrix and incident record.

## 25. Testing Customizations and Compatibility

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| Config schema | Wrong field type / unknown value | Clear validation failure |
| Precedence | Team overrides platform mandatory value | Rejected |
| Template composition | Incompatible component versions | Build/validation fails pre-release |
| Deep inheritance | Overly deep dependency chain | Policy warns or rejects |
| Plugin contract | Missing required field | Contract test fails |
| Plugin timeout | Hook exceeds deadline | Configured failure mode triggers; core never hangs |
| Plugin 429/5xx | Extension unavailable | Retry budgets / circuit breakers engage |
| Idempotency | Duplicate callback | Zero duplicate side effects |
| Tenant isolation | Team A plugin reads tenant B | Authorization denied |
| Secret handling | Plugin logs credentials | Redaction/security test fails |
| Network egress | Plugin calls destination outside allowlist | Blocked at runtime |
| Version compatibility | Extension unsupported on platform release | Prevented from enabling |
| Breaking change | New major contract | Requires consumer inventory/migration |
| Deprecated extension | New tenant attempts to enable | Blocked or requires exception |
| Flag cleanup | Flag finished rollout | Removal test passes |
| Fork upgrade | Upstream security patch | Patch merged/tested or exception logged |
| Extension disable | In-flight invocation | State safely dispositioned |
| Resource ownership | Fork and core mutate concurrently | Conflict detected |
| Observability | Extension latency spikes | Right owner alerted; core isolation holds |
| Recovery | Plugin state unavailable | Workflow transitions to safe state |
| Migration | Fork moves to extension | Equivalent outputs/postconditions |
| Retirement | Zero consumers remain on extension | Credentials/webhooks revoked |

### 25.1. Release Acceptance

A customization can release only when:
- Contracts/schemas are versioned.
- Owner/support path is clear.
- Security review passed.
- Compatibility matrix has test coverage.
- Failure semantics are defined.
- Telemetry/alerts are active.
- Documentation/migration guides are complete.
- Disable/rollback paths are verified.

## 26. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Forking templates for every team | Many near-identical copies | Composition and profiles |
| Schemaless configurations | Arbitrary overrides, hard to validate | Typed/versioned schemas |
| Overly deep inheritance | Hard to understand and upgrade | Composition, explicit dependencies |
| Plugins calling private APIs | Upgrades break easily | Public versioned contracts |
| Plugins holding admin credentials | Expanded blast radius | Scoped identities / least privilege |
| Synchronous hooks without timeouts | Workflows hang | Bounded timeouts or async hooks |
| Extensions failing open by default | Security bypasses | Risk-based failure modes |
| Extensions failing closed everywhere | One broken plugin halts whole platform | Classify criticality |
| Arbitrary policy overrides | Inconsistent guardrails | Mandatory baselines + scoped exceptions |
| Immortal feature flags | Branch complexity | Owners/expirations/removal |
| Ownerless extensions | Unhandled incidents | Registry/ownership gates |
| Missing compatibility matrices | Platform releases break consumers | Contract tests |
| Testing extensions in isolation only | Misses cross-tenant impact | Integration/isolation tests |
| Not measuring extension latency | Hidden bottlenecks | Per-extension telemetry |
| Forks without upstream syncs | Security/feature drift | Fork agreements |
| Importing unsigned plugins | Supply-chain risk | Signed artifacts/provenance |
| Missing deprecation windows | Consumers break abruptly | Lifecycles and migration notices |
| Ignoring in-flight work on disable | Orphaned workflows | Safe disposition |
| Customizing naming in code | Core fragmentation | Config mapping |
| Missing exit strategies | Forks live forever | Sunset/review dates |

## 27. Customization Management Checklist

Before accepting or releasing a customization, confirm:

1. **Problem:** are user/business needs and task outcomes clear?
2. **Classification:** config, composition, policy, extension, adapter, or fork?
3. **Reuse:** did you check existing capabilities/profiles?
4. **Core boundary:** are core safety/identity/workflow/auditing preserved?
5. **Contract:** input/output, schema, errors, timeouts, idempotency, and versions defined?
6. **Scope:** tenant/team/environment/resource scope clear?
7. **Configuration:** types/defaults/validation/precedence/audits in place?
8. **Templates:** composition, dependency pinning, and output reproducibility verified?
9. **Plugins:** permissions, sandbox, networking, resource limits, and signatures enforced?
10. **Policy:** mandatory baselines, variations, and exception expirations clear?
11. **Compatibility:** platform/extension/template/policy matrix populated?
12. **Testing:** contract, integration, isolation, failure, upgrade, and E2E tests present?
13. **Security:** least privilege, secret handling, supply chain, and auditing verified?
14. **Ownership:** primary/fallback owners, on-call, and support established?
15. **Observability:** invocation, latency, failure, version, and consumer telemetry tracked?
16. **Cost:** build, upgrade, support, test matrix, and exit costs estimated?
17. **Lifecycle:** experimental/supported/deprecated/retired statuses tracked?
18. **Migration:** adapters, rollouts, rollbacks, and fork exit plans ready?
19. **Documentation:** discovery, examples, troubleshooting, and migration guides available?
20. **Review:** review dates, sunset dates, and acceptance evidence recorded?

### Hands-On Exercise: Consolidating Multi-Team Template and Workflow Variants

An IDP serves 40 development teams:
- 12 teams forked the HTTP service template.
- 8 teams have custom deployment pipelines.
- 6 teams added custom metadata validation scripts.
- 5 teams hold unexpired production policy exceptions.
- Several plugins call private APIs using shared service credentials.
- The platform core is preparing for a major version upgrade.
- Template forks differ across owner fields, database profiles, and observability setups.
- The platform team wants to retain a shared golden path without breaking valid requirements.

Design:

**A — Customization inventory:** classify every difference into config, composition, policy variation, extension, adapter, or fork; record owners and costs.

**B — Target architecture:** define core invariants and supported extension points for validation, templates, provisioning, approvals, notifications, and observability.

**C — Config model:** design schema/scope/precedence for team owners, resource profiles, regions, naming, and compliance; guarantee mandatory baselines cannot be overridden.

**D — Template composition:** convert the 12 forks into reusable components/profiles; pin dependency versions and test rendered outputs.

**E — Plugin model:** write manifests/contracts for the metadata validator; specify permissions, timeouts, failure modes, sandboxing, signatures, and telemetry.

**F — Policy governance:** distinguish baselines, profiles, and exceptions; assign owners, approvals, review dates, and expirations.

**G — Compatibility:** build a matrix across platform major versions × extension contracts × templates × policies; define breaking-change/deprecation windows.

**H — Cost/ownership:** compute customization budgets, support models, upgrade efforts, and fork agreements where forks remain necessary.

**I — Migration:** execute inventory, shadow/compare, canarying, config migration, disabling fork writers, resource reconciliation, and credential retirement.

**J — Validation:** design at least 20 tests covering config precedence, plugin timeouts, tenant isolation, private API rejection, contract breaks, extension disabling, template composition, policy overrides, fork upgrades, and retirement.

Deliverables should include a customization catalog, core/extension architecture, config schema, template composition model, plugin manifest, policy layering, compatibility matrix, customization debt register, governance decision flow, migration plan, test matrix, and deprecation runbook. Success is achieved when teams still fulfill valid requirements while **the platform core upgrades consistently, extensions have clear contracts/owners, security baselines remain intact, and no new forks are created just to tweak configuration values**.

**Good customization expands choice without cloning the product.** When an IDP has clear core invariants, schema-backed configurations, composable templates, versioned extension contracts, scoped policies, and owners/lifecycles for every extension, the platform can serve diverse teams while maintaining a unified evolution path.
