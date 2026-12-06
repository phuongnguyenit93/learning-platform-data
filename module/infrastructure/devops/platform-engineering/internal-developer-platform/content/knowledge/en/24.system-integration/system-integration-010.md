# Managing Plugins by Lifecycle and Explicit Support Responsibilities

## Objectives and Context

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, an Internal Developer Platform (IDP) is an **internal product** enabling developers to create services, provision resources, and deploy via standard golden paths. Service catalogs, templates, self-service APIs, and integrated workflows let developers interact with surrounding systems without stitching individual tools together manually. Plugins are one way to extend those capabilities: connecting the IDP to CI/CD, cloud, observability, incident management, secrets, ticketing, cost management, security scanning, or other enterprise systems.

A plugin can start small as a minor connector yet quickly become critical to the production path. If a plugin stops working, changes APIs, alters permissions, or loses vendor support, developers may be unable to create services, deploy, receive alerts, or retrieve audit evidence. Conversely, an over-privileged, ownerless, unsupported, or unpatched plugin can become a security and operational weak spot across the entire IDP.

The topic **"Managing Plugins by Lifecycle and Explicit Support Responsibilities"** belongs to the **System Integration** chapter. This lesson focuses on managing plugins as capabilities with defined lifecycles and service commitments: evaluation, approval, onboarding, configuration, permissioning, operations, upgrades, incident handling, deprecation, and offboarding.

After this lesson, you will be able to:

1. Distinguish plugins, connectors, adapters, extensions, webhook integrations, and provider-managed services.
2. Identify plugin owners, platform owners, service consumer owners, security owners, and vendor/support owners.
3. Build a lifecycle with technical, security, data, support, and cost gates.
4. Define contracts for APIs, versioning, compatibility, availability, rate limits, and error behavior.
5. Manage identities, scopes, secrets, webhook signing, data flows, and network boundaries.
6. Design support tiers, escalation paths, incident handoffs, SLAs/SLOs, and support hours.
7. Plan version upgrades, compatibility testing, deprecation, and migrations.
8. Manage plugin inventories, health, telemetry, audits, and ownership histories.
9. Design state machines/APIs for install, update, suspend, revoke, and uninstall.
10. Measure adoption, reliability, support burden, security posture, and developer experience.

**End-to-end scenario:** An IDP integrates an observability system plugin to auto-create dashboards, alerts, and service links. Multiple service teams use the plugin. After a vendor API and OAuth scope change, dashboard provisioning breaks; several teams have no idea who owns fixing it. This lesson designs the lifecycle and support contract so such incidents are detected, routed, and resolved cleanly.

Plugin names, vendors, APIs, roles, versions, and SLAs in this lesson are **design examples** and should be tailored to your actual integrated systems.

## 1. A Plugin Is a Capability with an Owner and Boundaries

### 1.1. What Does a Plugin Do in an IDP?

A plugin can:
- Connect external systems via APIs or events.
- Provide new actions inside self-service workflows.
- Enrich service catalog metadata.
- Sync resource, deployment, cost, or incident states.
- Provision resources in target systems.
- Surface data or deep links in the developer portal.
- Receive webhooks/events and trigger workflows.
- Enforce policies or verify state from external systems.

A plugin may be platform-team code, a vendor package, an installed connector, or an adapter running in an org-managed runtime. Regardless of deployment form, it still needs lifecycle, ownership, permissions, compatibility, and support.

### 1.2. Distinguishing Concepts

| Component | Role | Example |
|---|---|---|
| **Plugin** | Packaged capability extending the IDP | Dashboard provisioning plugin |
| **Connector** | Connects and authenticates to a target system | OAuth connector to a Git provider |
| **Adapter** | Translates contracts between two APIs/models | Adapter translating IDP action to cloud API |
| **Extension** | Adds UI, actions, or metadata | Service detail tab in the portal |
| **Webhook integration** | Exchanges events via HTTP callbacks | Receiving deploy events |
| **Provider** | System executing capabilities or holding resources | Cloud, CI/CD, observability provider |
| **Workflow** | Orchestrates multi-step actions and states | Creating service, repo, pipeline, and dashboard |

These pieces may live inside a single package. Defining them clarifies which piece is versioned, deployed, monitored, and supported.

### 1.3. A Plugin Does Not Own Every System It Touches

An observability plugin may create dashboards, yet:
- The service team owns dashboard contents and goals.
- The platform team owns the plugin runtime and integration contract.
- The observability team owns the backend, retention, and query availability.
- The security team owns OAuth scopes, data access, and audit policies.
- The vendor is accountable per its product/support contract.

Never conflate the plugin owner with the owner of the target system or the data the plugin accesses.

### 1.4. Plugins Need Stable Lifecycle Identities

Every plugin requires a stable identity:
- Plugin ID and display name.
- Publisher/provider.
- Version and release channel.
- Runtime/deployment model.
- Supported IDP/API versions.
- Owner and support tier.
- Permissions/scopes.
- Data classification and data flows.
- Enabled environments/tenants.
- Lifecycle state.
- Contract, documentation, and evidence references.

Display names can change; plugin IDs and version lineages must stay stable for auditing and migration.

## 2. Classifying Plugins and Risk Tiers

### 2.1. Classification by Capability

| Group | Function | Common Risks |
|---|---|---|
| Catalog enrichment | Sync metadata, owners, dependencies | Wrong or stale data |
| Source control | Repositories, branches, CODEOWNERS | Source disclosure, write access |
| CI/CD | Build, test, deploy, rollback | Production changes and supply chain |
| Cloud provisioning | Create compute, networks, databases | Cost, privilege, and data exposure |
| Observability | Dashboards, metrics, logs, alerts | Sensitive telemetry and availability |
| Incident management | Paging, incidents, escalation | Missed alerts or exposed incident data |
| Secrets/identity | Credentials, certificates, access | Privilege escalation and secret leakage |
| Security/compliance | Scans, policies, evidence | False assurance or bypasses |
| Cost/FinOps | Usage, budgets, chargeback | Financial data and wrong allocations |
| Ticketing/approval | Requests, reviews, change records | Approval integrity and workflow outages |

### 2.2. Classification by Permissions and Side Effects

A plugin may be:
- Read-only: queries state only.
- Write metadata: updates catalog or tickets.
- Provisioning: creates resources.
- Production-mutating: deploys, scales, routes, or updates policies.
- Privileged: manages IAM, secrets, networks, or data.
- Event receiver: accepts webhooks and triggers actions.

Risk depends on both permissions and target. Read-only access to production logs can still be sensitive; a plugin creating dev resources carries lower risk than one granting IAM admin.

### 2.3. Risk Tiers Driving Approval Gates

| Tier | Characteristics | Minimum Gates |
|---|---|---|
| Tier 0 — Informational | Low-sensitivity public/internal metadata | Owner, source, and basic validation |
| Tier 1 — Read integration | Reads internal data | Data scope, auth, audits, rate limits |
| Tier 2 — Write integration | Writes non-critical metadata/tickets/configs | Contract tests, least privilege, rollback |
| Tier 3 — Provisioning | Creates cloud/runtime resources | Security, quota, cost, ownership, approvals |
| Tier 4 — Privileged | IAM, secrets, networking, production control | Independent security review, strong audit, JIT, provider guardrails |

Tiers are reference classifications; tailor them to your threat model and data classification. When a plugin combines multiple capabilities, classify by **its highest privilege and side effect**.

### 2.4. Shared Plugins vs. Per-Service Plugins

- **Shared plugin:** single deployment serving many teams; requires tenant isolation, quotas, fairness, and blast-radius controls.
- **Per-service plugin:** installed or configured per service; easier scoping yet risks version drift.
- **Central connector with delegated scopes:** centralized credentials with permissions scoped per service/team.
- **Customer-managed runtime:** plugin runs in the consumer's environment; operational accountability shifts accordingly.

Each model must specify who owns runtime, configs, credentials, upgrades, and support.

## 3. End-to-End Lifecycle

### 3.1. Stages

~~~mermaid
flowchart TD
    Discover["Discover / propose"] --> Assess["Technical, security and support assessment"]
    Assess --> Approve["Approve ownership and risk"]
    Approve --> Onboard["Install and configure"]
    Onboard --> Validate["Contract, permission and operational tests"]
    Validate --> Publish["Enable for target teams"]
    Publish --> Operate["Monitor, support and patch"]
    Operate --> Upgrade["Upgrade / compatibility management"]
    Upgrade --> Operate
    Operate --> Deprecate["Deprecate and migration notice"]
    Deprecate --> Offboard["Revoke, migrate and uninstall"]
    Offboard --> Archive["Archive evidence and close lifecycle"]
~~~

Not every plugin requires manual approval at every stage. Still, every stage needs an owner, entry criteria, exit criteria, and recorded evidence.

### 3.2. Discovery and Proposal

A plugin request should document:
- Capability needed and developer pain point solved.
- Consumer teams and expected adoption.
- Plugin/provider, publisher, and deployment model.
- Target systems, data flows, and permissions.
- Alternatives considered and selection rationale.
- Risk tier, criticality, and failure impact.
- Costs, licensing, and vendor dependencies.
- Owner, support model, and lifecycle expectations.

Never install a plugin merely because it sits in a marketplace. Know what problem it solves and who owns it once the pilot ends.

### 3.3. Assessment and Approval

Review:
- API/SDK contracts and compatibility.
- Authentication, authorization, and secret storage.
- Data classification, residency, and retention.
- Network egress/inbound webhook exposure.
- Supply chain, package signing, and vulnerability posture.
- Rate limits, retries, timeouts, and idempotency.
- Observability, health checks, and auditing.
- Support hours, escalation, and incident obligations.
- Cost/licensing and exit strategies.

Risk tier dictates required reviewers. A public metadata reader might use lightweight review; a production IAM writer demands independent security/platform approval.

### 3.4. Onboard, Validate, and Enable

Before enabling:
1. Verify publisher/source and artifact integrity.
2. Issue isolated, least-privilege credentials.
3. Configure endpoints, networking, and webhooks.
4. Verify tenant/resource boundaries.
5. Run contract and negative tests.
6. Verify logs/metrics/traces and audits.
7. Rehearse provider timeouts/rate limits.
8. Test support contacts/escalation routes.
9. Pilot with a small cohort.
10. Publish only once exit criteria pass.

Never use a production-wide rollout in place of onboarding validation.

### 3.5. Operate, Upgrade, and Retire

In operations:
- Monitor plugin health and dependency health separately.
- Periodically review permissions, secrets, owners, and usage.
- Patch vulnerabilities and maintain API compatibility.
- Manage release channels and rollbacks.
- Issue deprecation and migration notices.
- Revoke grants, webhooks, and data access during offboarding.
- Archive evidence and lifecycle history.

Unused plugins can still retain active tokens, webhooks, or scheduled jobs; low usage does not mean uninstalling is automatically safe.

## 4. Ownership and RACI for Plugins

### 4.1. Roles

| Role | Responsibilities |
|---|---|
| Plugin product owner | Capability, roadmap, adoption, and lifecycle decisions |
| Plugin maintainer | Code/configs, releases, compatibility, and bug fixes |
| IDP platform owner | Runtime, portal integration, workflow contracts, and shared ops |
| Provider owner | Target API/service, availability, quotas, and provider incidents |
| Service consumer owner | Service configs, data scopes, and use-case acceptance |
| Security/IAM owner | Scopes, identities, secrets, reviews, and revocations |
| Data owner | Classification, retention, data access, and residency |
| Vendor manager/procurement | Contracts, licensing, support entitlements, and exits |
| Support coordinator | Intake, triage, escalation, and communications |

One team may wear multiple hats, provided an explicit accountable owner is named for each responsibility.

### 4.2. Sample RACI

| Activity | Plugin Owner | Platform | Security | Provider/Vendor | Consumer |
|---|---|---|---|---|---|
| Capability roadmap | A/R | C | C | C | C |
| Runtime operations | R | A/R | C | C | I |
| Permission review | R | C | A/R | C | C |
| Provider outage | C | C | I | A/R | I |
| Plugin release | A/R | R | C | C | I |
| Service-specific config | C | C | C | I | A/R |
| Consumer incident | C | C | C | C | A/R |
| Offboarding | A/R | R | R | C | C |

R = Responsible, A = Accountable, C = Consulted, I = Informed. Tailor the matrix to real contracts and ownership; never leave an activity without an A.

### 4.3. Ownership Must Tie to Escalation

The plugin catalog should list:
- Primary owner and backup.
- Technical maintainer/on-call.
- Business/product owner.
- Security contact.
- Provider/vendor support route.
- Support tier and support hours.
- Critical dependencies.
- Runbooks and incident channels.
- End-of-life/renewal dates.

When an owner leaves a team, require ownership transfer. Never leave an individual who departed the organization listed as package publisher or owner.

### 4.4. Consumers Do Not Bear Provider Failures on Behalf of Plugin Owners

Consumers are responsible for accurate configs and context, whereas plugin owners/platforms must:
- Maintain adapter compatibility.
- Track provider API changes.
- Manage shared credentials/runtimes.
- Publish known issues and maintenance windows.
- Coordinate escalation when multiple consumers are impacted.

Providers remain accountable per their service agreements. Clearly distinguish consumer config bugs, plugin code bugs, platform runtime failures, and provider outages.

## 5. Support Models and Incident Accountability

### 5.1. Support Tiers

| Tier | Support Level | Example Commitment |
|---|---|---|
| Community/best effort | No guaranteed on-call | Issue tracker, docs, no guaranteed response |
| Standard internal | Business-hours support | Triaged per business day |
| Production supported | On-call and escalation | Severity-based response targets |
| Critical platform dependency | 24x7 or matched to service criticality | Incident command, vendor escalation, recovery plan |

These are model archetypes, not default SLAs. Response times, restore targets, and coverage windows must match service criticality.

### 5.2. Support Contracts Must Answer Specific Questions

- Who receives the initial ticket?
- Who triages plugin bugs vs. provider outages?
- Who is authorized to inspect logs and data?
- Who holds authority to restart/rollback/disable the plugin?
- What are support hours, timezones, and holiday coverages?
- What are severity definitions and response/restore targets?
- Who opens and tracks vendor support cases?
- Who notifies consumers during outages?
- Who authorizes failovers or disabling integrations?
- Who owns post-incident reviews and corrective actions?

### 5.3. Severity and Escalation

| Severity | Example Impact | Coordinating Owner |
|---|---|---|
| SEV1 | Plugin breaks provisioning/deployments broadly or leaks data | Platform incident commander |
| SEV2 | Multiple teams lose key capabilities with limited workarounds | Plugin owner + platform on-call |
| SEV3 | Single cohort/service impacted; workaround available | Plugin support owner |
| SEV4 | Minor defects, docs, or feature requests | Maintainer/backlog |

Base severity on impact, blast radius, and urgency—not simply the plugin's name.

### 5.4. Handoffs Across Multi-System Failures

Example: dashboard creation fails:
1. Consumer confirms service ID, action, and timestamp.
2. Plugin owner checks plugin health, request logs, and adapter errors.
3. Platform owner checks workflow/runtime/networking.
4. Provider owner checks API availability, quotas, and auth changes.
5. Security/IAM checks token scopes/expiry if authorization failed.
6. One incident coordinator maintains the timeline and next actions.
7. When handing off across teams, the current ticket owner holds ownership until the receiving team acknowledges.

Never bounce tickets back and forth saying "not my system." Record evidence, hypotheses, next owner, and response ETA on every handoff.

### 5.5. SLAs, SLOs, and Error Budgets

Distinguish:
- **SLA:** binding commitment to consumers/vendors/customers with consequences.
- **SLO:** internal reliability target.
- **SLI:** measured indicator.
- **Support response target:** time to begin triage.
- **Restore target:** target time to recover capability.

A plugin can boast high process uptime while still failing support needs if tickets sit unassigned. Measure both technical availability and time-to-acknowledge, time-to-triage, and time-to-restore.

## 6. Technical Contracts and Compatibility

### 6.1. API Contracts

Document:
- Endpoints/base URLs and auth schemes.
- Request/response schemas.
- Error codes and retryability.
- Timeouts/deadlines.
- Pagination/filtering.
- Rate limits/quotas.
- Idempotency semantics.
- Webhook event schemas/signatures.
- API versioning/deprecation policies.
- Backward compatibility expectations.

Never treat HTTP 200 as complete if the provider returns an unfinished asynchronous operation. Plugins must track operation state and verify postconditions.

### 6.2. Plugin Contracts with the IDP

The IDP must know:
- Plugin manifest and metadata.
- Supported action IDs and versions.
- Input/output schemas.
- Permission declarations.
- Data access purposes.
- Required secrets/configurations.
- Health/readiness contracts.
- Telemetry and audit events.
- Support owners and escalation paths.
- Upgrade/uninstall hooks.

Plugins must never self-register new capabilities or widen permissions without review.

### 6.3. Compatibility Matrices

| Component | Compatibility to Track |
|---|---|
| IDP core/API | Min/max supported versions |
| Plugin runtime/SDK | Runtime ABI/SDK versions |
| Provider API | Supported API versions |
| Auth provider | OAuth/OIDC scopes, token formats |
| Event schemas | Producer/consumer schema versions |
| Database/configs | Migration and rollback compatibility |
| OS/container base | Supported images/runtimes |
| Other plugins | Dependency and conflict constraints |

Test compatibility across all supported combinations, not merely the latest version of each component.

### 6.4. Contract Tests

Test:
- Schema conformance.
- Authentication/authorization behavior.
- Error mapping and retries.
- Idempotency.
- Rate-limit handling.
- Webhook signature/replay protection.
- Timeouts and partial successes.
- API deprecation behavior.
- Tenant isolation.
- Audit event completeness.

Keep representative fixtures for provider sandboxes and all still-supported versions.

### 6.5. Backward Compatibility and Breaking Changes

Providers may:
- Drop fields or change types.
- Alter pagination or rate limits.
- Change OAuth scopes.
- Rename webhook events.
- Shift error semantics.
- Increase latency or alter async behavior.

Plugin owners must monitor release notes, sandbox tests, and contract changes. Breaking changes need migration plans, consumer notices, and rollback strategies.

## 7. Security, Identity, and Data Governance

### 7.1. Plugin Permission Manifests

A plugin should declare:
- API scopes.
- Resource types/actions.
- Read/write/admin boundaries.
- Target environments/tenants.
- Data categories.
- Network destinations.
- Webhook permissions.
- Secret references.
- Retention and logging requirements.

Permission manifests inform reviews; providers/IAM must still enforce effective privileges at runtime.

### 7.2. Credential Isolation

- Separate credentials per plugin or tenant where appropriate.
- Never use developer personal access tokens.
- Prefer workload identities and short-lived tokens.
- Scope by action and target.
- Store secrets in a secret manager.
- Never log tokens or authorization headers.
- Rotate/revoke on owner, scope, or provider changes.
- Audit active sessions and cached credentials.

Shared plugins need strict tenant isolation and credential mappings so one consumer can never reach another consumer's data.

### 7.3. Webhook Security

- Verify signatures and timestamps.
- Prevent replays using nonces/event IDs.
- Allowlist endpoints/destinations where needed.
- Cap payload sizes and content types.
- Validate schemas and event sources.
- Enforce idempotent event processing.
- Never execute arbitrary commands from webhook payloads.
- Rotate signing secrets with timed overlap windows.

### 7.4. Data Handling

Define:
- What data the plugin reads/writes.
- Data controller/processor roles if applicable.
- Classification and residency.
- Retention, deletion, and export.
- Vendors/subprocessors.
- Masking/redaction.
- Access audits.
- Cross-tenant boundaries.

Never ship full service metadata, logs, or customer payloads to a vendor if the plugin needs only a few attributes.

### 7.5. Supply-Chain and Runtime Security

- Verify publisher/artifact signatures.
- Maintain SBOMs and dependency inventories.
- Run vulnerability scans.
- Pin immutable artifact digests.
- Review install scripts/permissions.
- Run in sandboxed/isolated runtimes.
- Restrict egress.
- Enforce resource limits.
- Require signed release provenance.
- Maintain patching and disclosure workflows.

Highly privileged plugins are code running inside the IDP's trust boundary. Evaluate code/packages and runtime privileges proportionally to their blast radius.

## 8. Configuration, Tenancy, and Operational Boundaries

### 8.1. Separate Configuration from Code

Configurations typically include:
- Provider endpoints and regions.
- Tenant/project mappings.
- Feature flags.
- Rate limits.
- Timeouts/retries.
- Resource naming conventions.
- Default labels/tags.
- Data handling modes.
- Support routes.
- Credential references.

Never store raw secrets inside plugin manifests or config repos without approved encryption/secret management.

### 8.2. Config Schemas and Validation

Every config field needs:
- Type, required/optional status, and defaults.
- Allowed values/ranges.
- Sensitivity classification.
- Source of truth.
- Update semantics.
- Restart/reload behavior.
- Validation rules and error messages.
- Backward compatibility.

Validate configs before applying. A config edit altering a tenant ID or endpoint could route data across boundaries.

### 8.3. Multi-Tenant Isolation

Shared plugins must enforce:
- Verified tenant context on every request.
- Server-side tenant filtering on all data queries.
- Zero shared credential leaks across scopes.
- Per-tenant rate limits/fairness.
- Logs/metrics free of cross-tenant data leakage.
- Tenant-dimensioned cache keys.
- Webhooks bound to verified tenants/resources.
- Mandatory cross-tenant negative tests.

Never trust a client-supplied tenant ID without validating mappings and authorization.

### 8.4. Failure Isolation and Blast Radius

- Dedicated bulkheads/worker pools for critical plugins.
- Circuit breakers when providers fail.
- Bounded queues with dead-letter handling.
- Rate limits preventing noisy neighbors from exhausting capacity.
- Budgeted timeouts.
- Jittered/backed-off retries—never retry storms.
- Scoped feature flags/kill switches.
- Explicit degraded-mode semantics.

One failing plugin must never hang the entire developer portal or unrelated self-service actions.

### 8.5. Runtime Ownership

Explicitly assign who handles:
- Deploying/scaling plugin runtimes.
- Rotating runtime secrets.
- Patching base images/dependencies.
- Monitoring queues/workers/latency.
- Backing up configs/state.
- Responding to runtime incidents.
- Upgrading SDKs/APIs.
- Uninstalling and cleaning up resources.

A vendor may supply the package, yet the platform team owns runtime operations if deployed inside the organization's clusters.

## 9. Observability and Plugin Operations

### 9.1. Plugins Need Dedicated SLIs

Do not monitor only IDP core health. Every plugin needs capability-level SLIs:
- Endpoint/action availability.
- Verified operation success rates.
- Latency per action and provider.
- Queue age/backlog if async.
- Provider error/rate-limit rates.
- Auth/authz failure rates.
- Webhook delivery and processing success.
- Config validation failures.
- Time to recover after outages.
- Version spread and outdated instances.

A plugin process can return HTTP 200 smoothly while every real action fails because a provider API or permission changed.

### 9.2. Separate Plugin Health from Provider Health

Example for dashboard provisioning:
- Plugin process health: worker/API alive.
- Connector health: tokens still valid.
- Provider health: observability API responsive.
- Capability health: dashboard create/update succeeds.
- Consumer health: service teams access dashboards in the right tenant.

Aggregate dashboards should break down each layer for rapid triage. Never mark a plugin healthy solely because its process answers HTTP 200.

### 9.3. Telemetry Needs Correlation

Every operation should attach:
- Plugin ID/version.
- Action ID/version.
- Service/tenant ID.
- Initiating actor and execution principal.
- Provider request ID.
- Workflow/operation ID.
- Policy/permission context reference.
- Latency, status, and error category.

Never log tokens, secrets, raw customer payloads, or sensitive queries. Enforce redaction and access controls on logs and traces.

### 9.4. Impact-Based Alerting

Actionable alerts:
- Capability success rate drops below SLO.
- Tokens/scopes nearing expiry or revoked.
- Provider API errors/rate limits spiking.
- Webhook backlogs or signature failures.
- Plugin running unsupported versions.
- Config drift or tenant mapping mismatches.
- Missing plugin owner/on-call rotation.
- Vulnerabilities past remediation deadlines.

Do not page SEV1 for every transient retryable error. Weigh severity, affected tenants, criticality, and workarounds.

### 9.5. Health Checks and Synthetic Transactions

Health checks should cover:
- Liveness: process can run.
- Readiness: plugin ready to accept traffic.
- Dependency checks: connector/provider reachable, where safe.
- Synthetic transactions: safe, non-destructive actions inside sandboxes.
- Permission checks: tokens hold expected scopes without over-accessing data.

Never run synthetic create/delete checks in production without isolated test resources, automated cleanup, and rate limits.

## 10. Versioning, Releases, and Upgrades

### 10.1. Semantic Versioning and Release Channels

Use:
- MAJOR: breaking API/config/permission/runtime changes.
- MINOR: backward-compatible capability additions.
- PATCH: bug fixes/security patches preserving contracts.

Release channels:
- Experimental: limited users, no production guarantees.
- Preview: pilot cohort and feedback.
- Stable: full support commitment.
- LTS: only when warranted by demand and maintenance capacity.

SemVer helps only when plugins uphold compatibility contracts. If permissions or data behavior shift, document the impact even if SemVer didn't bump major.

### 10.2. Compatibility Policies

Publish:
- Supported IDP core/API versions.
- Supported provider API versions.
- Minimum supported plugin version.
- Runtime/SDK compatibility.
- Configuration schema migrations.
- Event schema compatibility.
- End-of-support dates.
- Security patching commitments.

Never leave plugins running indefinitely on provider API versions past vendor sunset.

### 10.3. Upgrade Workflows

1. Review release notes and provider/API changes.
2. Check security advisories and dependency vulnerabilities.
3. Run unit/contract/integration tests.
4. Inspect permission deltas and data-flow deltas.
5. Test migrations in a sandbox.
6. Canary by cohort/tenant.
7. Monitor SLIs/error budgets and provider responses.
8. Expand rollout through gates.
9. Verify audits/telemetry.
10. Keep rollback artifacts/configs or a forward-fix plan ready.

If an upgrade expands OAuth scopes, never auto-grant added scopes without re-review.

### 10.4. Database/Config Migrations

For stateful plugins:
- Version all migrations.
- Back up before potentially destructive changes.
- Support forward/backward compatibility per rollout strategy.
- Never let old and new plugin versions write incompatible schemas simultaneously.
- Maintain rollback/repair procedures.
- Verify migrations before expanding rollouts.

### 10.5. Rollbacks and Hotfixes

Before rolling back, verify:
- Does the provider API still accept the old version?
- Are tokens/scopes compatible?
- Are data/config migrations backward-readable?
- Can webhooks still be decoded?
- Does a security vulnerability prohibit rolling back?
- Have irreversible side effects already occurred?

When rollback is unsafe, apply a forward fix or disable the affected capability by scope. Hotfixes still require owners, artifact provenance, and audits.

## 11. Deprecation, Offboarding, and Uninstall

### 11.1. Deprecation Triggers

- Provider API/version approaching sunset.
- Plugin loses owners or maintainers.
- Capability replaced by another plugin.
- Vendor contract/licensing expires.
- Unremediable security risk.
- Low adoption paired with high maintenance cost.
- IDP core drops legacy APIs/SDKs.
- Plugin fails to meet support commitments.

### 11.2. Deprecation Notices

Notices should list:
- Affected plugin ID and versions.
- Rationale and risks.
- Replacement plugin/capability.
- Impacted consumer teams/tenants.
- Migration guides and compatibility mappings.
- Timeline: announced, deprecated, read-only, disabled, end-of-support.
- Support/escalation contacts.
- Exception process and sunset dates.

Never shut off a plugin immediately upon announcing deprecation if consumers need migration time, except during security emergencies.

### 11.3. Offboarding Checklist

- Inventory consumers, workflows, resources, and webhook subscriptions.
- Migrate consumers to replacements or disable capabilities.
- Block new installations/configurations.
- Drain active operations and queues.
- Revoke OAuth grants, API tokens, and service identities.
- Remove webhook endpoints/subscriptions.
- Delete secrets/configs and rotate shared credentials if needed.
- Uninstall runtimes/packages.
- Clean up plugin-specific resources; retain shared resources.
- Close vendor contracts/licenses.
- Archive logs, audits, SBOMs, and lifecycle histories per retention.
- Remove catalog capabilities or mark tombstones.
- Verify zero lingering access, jobs, billing, or orphaned resources.

### 11.4. Uninstall Must Have Clear Semantics

Separate the steps:
- Disable new invocations.
- Suspend event intake.
- Drain in-flight work.
- Revoke provider credentials.
- Remove runtime deployments.
- Handle plugin-created resources.
- Remove catalog registrations.
- Archive evidence.

Never assume uninstalling a package deletes dashboards, cloud resources, or data created by the plugin. Resource disposition must follow the target system's owners and policies.

### 11.5. Security Emergency Deactivation

Upon discovering plugin compromise:
- Disable invocations/ingress or isolate the runtime.
- Revoke compromised credentials and webhook secrets.
- Block affected artifacts/versions at admission/runtime.
- Preserve forensic logs and evidence.
- Identify provider resources/actions executed.
- Notify impacted owners and the security incident commander.
- Switch critical capabilities to fallback/manual workflows.
- Re-enable only after remediation and security sign-off.

Never wipe the plugin immediately if forensics or supply-chain investigation needs evidence.

## 12. Plugin Registry, Manifests, and Lifecycle APIs

### 12.1. Sample Manifest

~~~yaml
apiVersion: platform.example/v1
kind: Plugin
metadata:
  id: observability-dashboard
  displayName: Observability Dashboard Provisioner
  publisher: platform-integrations
spec:
  version: 2.4.1
  releaseChannel: stable
  riskTier: 2
  supportedIdpApi:
    minimum: 3.2
    maximum: 3.x
  capabilities:
    - dashboard.create
    - dashboard.update
    - alert.link
  permissions:
    - resource: dashboard
      actions: [read, create, update]
      scope: service-tenant
  data:
    categories: [service-metadata, operational-metrics]
    residency: internal-region
    retention: provider-policy
  runtime:
    model: shared-worker
    owner: team-platform-integrations
  support:
    tier: production-supported
    primary: platform-integrations-oncall
    providerEscalation: observability-support
  lifecycle:
    state: stable
    reviewDate: "2027-06-01"
~~~

A manifest is only a declaration. The backend registry must validate publishers, schemas, signatures, ownership, permission grants, and provider configurations.

### 12.2. Registry Metadata

The registry should store:
- Plugin ID, publisher, artifact digest, and signature.
- Installed version/release channel.
- Supported API/runtime compatibility matrix.
- Risk tier and permission manifest.
- Enabled tenants/environments.
- Owner/support contacts.
- Health/SLOs/usage.
- Dependencies/conflicts.
- Last review/upgrade dates.
- Deprecation/end-of-support dates.
- Lifecycle state and audit history.

### 12.3. Lifecycle State Machine

~~~mermaid
stateDiagram-v2
    [*] --> PROPOSED
    PROPOSED --> ASSESSING: owner and scope resolved
    ASSESSING --> REJECTED: risk or support unacceptable
    ASSESSING --> APPROVED: reviews passed
    APPROVED --> INSTALLING: artifact and config validated
    INSTALLING --> VALIDATING: permissions and contracts checked
    VALIDATING --> ENABLED: pilot gates pass
    VALIDATING --> INSTALL_FAILED: validation fails
    INSTALL_FAILED --> INSTALLING: remediation
    ENABLED --> DEGRADED: SLO or dependency breach
    DEGRADED --> ENABLED: recovery verified
    ENABLED --> UPGRADING: approved release
    UPGRADING --> ENABLED: canary and verification pass
    UPGRADING --> DEGRADED: rollback or remediation
    ENABLED --> DEPRECATED: sunset approved
    DEPRECATED --> OFFBOARDING: consumers migrated
    OFFBOARDING --> REVOKING: invocations drained
    REVOKING --> UNINSTALLING: credentials revoked
    UNINSTALLING --> ARCHIVED: resources and evidence resolved
    ARCHIVED --> [*]
    ENABLED --> SUSPENDED: security/emergency action
    SUSPENDED --> ENABLED: security reapproval
    SUSPENDED --> OFFBOARDING: permanent removal
~~~

`DEGRADED`, `SUSPENDED`, and `DEPRECATED` carry distinct meanings. `DEGRADED` can still serve requests; `SUSPENDED` blocks invocations; `DEPRECATED` halts new onboarding while keeping support during the migration window.

### 12.4. Sample API

~~~http
POST /platform/v1/plugins/observability-dashboard/install
Content-Type: application/json

{
  "version": "2.4.1",
  "releaseChannel": "stable",
  "targetTenants": ["team-commerce"],
  "environment": "production"
}

HTTP/1.1 202 Accepted
Location: /platform/v1/plugin-operations/PLG-204
~~~

Tracking:

~~~http
GET /platform/v1/plugin-operations/PLG-204
~~~

Responses should carry states, validation outcomes, permission grants, provider operation references, health statuses, blockers, and support owners—never credentials or raw secret values.

### 12.5. Orchestration and Idempotency

Installing, upgrading, or offboarding a plugin may touch multiple providers. Workflows require:
- Durable operation state.
- Idempotency keys.
- Per-step operation IDs.
- Provider-state reconciliation before retries.
- Approval/permission revalidation.
- Timeouts, backoff, and circuit breakers.
- Compensation for reversible grant/config edits.
- Manual gates for privilege expansion and data deletion.
- Explicit owners/deadlines for partial states.

HTTP 202 means only that the workflow was accepted. Mark `ENABLED` only once validation and postconditions pass.

## 13. Vendor Management, Licensing, and Exit Strategies

### 13.1. Vendor Due Diligence

Evaluate:
- Company/product support track record.
- Security posture and vulnerability disclosure.
- Data processing/subprocessors.
- Data residency/retention/deletion.
- Incident notification commitments.
- API deprecation/change policies.
- Support hours, severity responses, and escalation.
- Backup/restore and continuity.
- Contract terms, renewals, and price changes.
- Exportability and portability.

For open-source plugins, replace vendor due diligence with maintainer/community health, licensing, release cadence, security advisories, and internal fork/maintenance feasibility.

### 13.2. Licensing and Cost Models

Identify:
- Per-seat, per-tenant, per-request, or usage-based pricing.
- Sandbox vs. production licensing.
- Overage and rate-limit fees.
- Support tier charges.
- Data retention/egress fees.
- Renewal dates and cancellation notice windows.
- Shared plugin chargeback/allocation.

Never let a plugin auto-enable usage-billed features without quota/budget guardrails.

### 13.3. Contracts and Service Responsibilities

Commercial contracts or internal service agreements should specify:
- Product functionality and support scope.
- Availability/maintenance windows.
- Security incident notification windows.
- API compatibility/deprecation notices.
- Data processing/retention/deletion.
- Subcontractors.
- Escalation and response commitments.
- Evidence/audit cooperation.
- Termination, data export, and transition support.

### 13.4. Exit Strategy Before Installation

Before enabling a plugin for production, define:
- Export formats for configs, state, and data.
- Replacement plugin/adapter or manual fallback.
- How to transition webhook/event consumers.
- How to revoke credentials and vendor grants.
- Which resources the plugin creates and who owns them.
- How to uninstall without breaking IDP core state.
- Transition timelines and support owners.

Exit strategies are not end-of-life paperwork; they shape architecture and coupling from day one.

## 14. Case Study A — Observability Plugin Changes API and OAuth Scopes

### 14.1. Scenario

The `observability-dashboard` plugin serves 40 service teams. The provider announces API v1 sunset in 60 days and splits OAuth scope `dashboard.write` into `dashboard.create` and `dashboard.update`. Some dashboard creation calls begin failing with 403 after a token rotation.

### 14.2. Triage and Ownership

1. Platform on-call receives an alert for dropping capability success rate.
2. Plugin owner isolates errors to provider auth/API rather than IDP core.
3. Security/IAM owner reviews the new scopes and validates minimum permissions.
4. Provider support confirms sunset timelines and behavior.
5. Consumer inventory identifies 40 teams, versions, and dashboard actions.
6. Incident coordinator opens a shared tracking issue, holding ownership until every workstream acknowledges.

### 14.3. Upgrade Plan

1. Update the adapter and permission manifest.
2. Review scope expansion/renaming against least privilege.
3. Run contract tests against the provider sandbox.
4. Test tenant isolation, create/update, and failure behaviors.
5. Publish a preview release to a small cohort.
6. Grant new scopes with approval; refuse admin scopes as workarounds.
7. Canary per tenant while watching 403s/successes/latency.
8. Roll out to stable and monitor SLOs.
9. Revoke legacy scopes/tokens once consumers migrate.
10. Document provider/API versions, permission changes, and release evidence.

### 14.4. Support Handoff

- Plugin owner owns adapters and releases.
- IAM/security owns scope reviews.
- Provider support handles API contract/provider-side defects.
- Service teams confirm dashboard use cases and data scopes.
- Platform on-call coordinates the incident and communications.

### 14.5. Definition of Done

- All production tenants run supported plugin/API versions.
- New scopes are minimal and approved.
- Dashboard create/update success rates meet SLOs.
- Legacy tokens/permissions are revoked.
- Zero consumers remain on API v1.
- Known issues, runbooks, and support contacts are updated.
- Postmortem actions carry owners and deadlines.

## 15. Failure Modes and Recovery

### 15.1. Scenario Table

| Failure | Consequence | Response |
|---|---|---|
| Ownerless plugin | Incidents go unowned | Require accountable owner prior to enable |
| Sudden vendor API sunset | Actions break | Version matrix, adapter fallback, escalation |
| OAuth scopes changed | 401/403 or privilege widening | Reassess scopes, rotate, and test |
| Shared token expired | Multi-tenant outage | Expiry alerts, renewal runbooks |
| Webhook replay | Duplicate actions | Signatures, timestamps, nonces/idempotency |
| Wrong tenant mapping | Cross-tenant data leaks | Fail closed, isolate, audit, investigate |
| Provider rate limits | Queue backlogs | Backoff/jitter, quotas, circuit breakers |
| Breaking plugin config/schema update | Runtime/config failures | Canaries, migrations, rollback plans |
| Plugin vulnerability | IDP compromise | Suspend/isolate, revoke, preserve evidence |
| Plugin runtime crash | Capability unavailable | Health alerts, restart/rollback, fallbacks |
| Support ticket handoff gap | Prolonged outages | Named coordinator and acknowledged handoffs |
| Vendor support unavailable | Delayed recovery | Internal runbooks and alternate paths |
| Uninstall misses webhooks | Events keep hitting endpoints | Offboarding inventory and verification |
| Credential revocation times out | Access lingers | `REVOCATION_PENDING` and provider reconcile |
| Shared plugin noisy neighbor | Sibling tenants degraded | Quotas, bulkheads, fairness |
| Plugin creates orphaned resources | Cost/security exposure | Ownership tags and cleanup jobs |
| Missed license renewal | Capability locked | Renewal owners and calendar alerts |
| Audits lack provider IDs | Untraceable actions | Correlation IDs and provider-native evidence |

### 15.2. Partial States Must Be Visible

- **`INSTALL_VALIDATION_PENDING`:** package installed, not yet enabled.
- **`PERMISSION_REVIEW_PENDING`:** awaiting review/grants.
- **`PROVIDER_DEGRADED`:** provider failing while plugin process stays healthy.
- **`UPGRADE_BLOCKED`:** compatibility/security gate failed.
- **`SUSPENDED_SECURITY`:** invocations locked due to security incident.
- **`DEPRECATION_PENDING`:** consumers migrating.
- **`REVOCATION_PENDING`:** provider has not yet confirmed token/scope revocation.
- **`OFFBOARDING_PARTIAL`:** runtime removed yet resources/webhooks remain.
- **`SUPPORT_OWNER_MISSING`:** missing primary/backup support owner.

Never collapse everything into `ENABLED` or `DISABLED`. States must clearly indicate which capabilities work, which tenants are impacted, and who owns the next step.

### 15.3. Provider Outages and Degraded Modes

During provider outages:
- Determine which capabilities can serve cached/read-only data vs. fail fast.
- Never queue unbounded write operations.
- Preserve idempotency and event ordering.
- Enforce dead-letter/replay policies.
- Notify consumer teams with workarounds.
- Honor provider `Retry-After`/rate limits.
- Track recovery and reconcile pending operations.

Degraded modes must be designed upfront. Never auto-fall back to broader credentials or ship data to unapproved systems.

## 16. Testing Plugin Lifecycles and Support Models

### 16.1. Test Matrix

| Layer | Positive Test | Negative / Failure Test |
|---|---|---|
| Ownership | Primary/backup/support owners exist | Owner leaves team; escalation dead-end |
| Manifest | Valid schema, signature, and publisher | Unknown permissions/unsigned artifacts |
| Compatibility | Supported IDP/provider matrix passes | Unsupported APIs/SDKs |
| Auth | Least-privilege scopes succeed | Over-scoped/shared tokens |
| Tenant isolation | Data scoped accurately per tenant | Cross-tenant selector/cache leaks |
| Webhooks | Valid signatures and event schemas | Replayed/forged payloads |
| API contract | Errors/retries/idempotency accurate | Timeouts/429s/partial successes |
| Runtime | Health/readiness/SLOs met | Crashes/noisy neighbors |
| Upgrades | Canaries and rollbacks pass | Breaking migrations |
| Support | Escalation reaches right team | Tickets bouncing without owners |
| Deprecation | Consumers receive notices | Uninventoried consumers |
| Offboarding | Credential/webhook/resource cleanup passes | Lingering tokens/jobs/resources |
| Audit | Provider IDs and actor correlation captured | Secrets in logs/missing evidence |
| Licensing | Entitlements accurate | Unexpected renewals/overages |
| Recovery | Fallbacks and restores tested | Vendor outage lacking workarounds |

### 16.2. Critical Negative Tests

1. Manifest requests unapproved scopes → reject install.
2. Invalid publisher signature → refuse to load package.
3. Plugin asks for wildcard admin scope for a read-only capability → security gate fails.
4. Consumer submits a tenant ID differing from tenant mapping → deny.
5. Invalid webhook signature or stale timestamp → reject.
6. Provider returns 429 → back off without retry storms.
7. Provider times out after create → reconcile operation before retrying.
8. API v1 sunset → version gate blocks new enablement.
9. Plugin upgrade adds permissions → mandates fresh review.
10. Plugin process green while synthetic capability test fails → report degraded.
11. Primary support owner leaves team → support readiness check fails.
12. Ticket escalation lacks receiving owner → block closing handoff.
13. Uninstalled yet webhook subscription remains → offboarding marked incomplete.
14. Token revocation pending → plugin stays out of `ARCHIVED`.
15. Shared runtime Tenant A drains Tenant B's quota → isolation/fairness test fails.
16. Config edit shifts provider endpoint outside allowlist → deny.
17. Plugin logs authorization headers → security test fails.
18. License expires mid-operation → state and consumer messaging remain accurate.
19. Rolling back to older version incompatible with new schema → block rollback, require forward fix.
20. Vendor support ticket closes while internal incident lacks verification → keep incident open.

### 16.3. End-to-End Lifecycle Rehearsal

~~~text
1. Propose plugin with capability, owner, provider, and risk tier.
2. Review manifest, data flows, scopes, and support contract.
3. Verify publisher/artifact signatures and dependencies.
4. Install in sandbox, configure tenants and secret references.
5. Run contract, negative, webhook, and isolation tests.
6. Pilot with one cohort; monitor SLIs and support intake.
7. Promote to stable upon approval.
8. Simulate provider API/scope change; run upgrade canary.
9. Simulate provider outage and incident escalation.
10. Deprecate plugin; migrate consumers to replacement.
11. Revoke grants/webhooks and uninstall runtime.
12. Verify resources, costs, evidence, and archive lifecycle.
~~~

Run rehearsals against provider sandboxes, synthetic data, and revocable credentials. Never rehearse on plugins holding privileged production scopes without change approval.

## 17. Measuring Lifecycle Health and Developer Experience

### 17.1. KPIs

| Metric | Meaning |
|---|---|
| **Plugin adoption** | Active teams/tenants using the plugin |
| **Capability success rate** | Share of plugin actions completed and verified |
| **Plugin availability** | Capability availability against SLO |
| **Provider dependency availability** | Independent availability of the underlying provider |
| **Time to onboard** | Time from proposal to stable enablement |
| **Time to support acknowledgement** | Time until someone owns an issue |
| **Time to restore** | Time to recover capability |
| **Version currency** | Share of instances running supported versions |
| **Permission review freshness** | Share of grants with valid, non-overdue reviews |
| **Support ownership coverage** | Share of plugins with primary/backup owners and escalation |
| **Deprecation completion** | Consumers migrated ahead of sunset |
| **Offboarding completeness** | Verified credential/webhook/resource cleanups |
| **Plugin-caused incident rate** | Incidents originating from plugin/provider integrations |
| **Developer effort** | Time/tickets required to achieve capability |

### 17.2. Metric Definitions

~~~text
capability_success_rate =
  plugin_operations_verified_success
  / plugin_operations_started

support_ownership_coverage =
  enabled_plugins_with_primary_backup_and_escalation
  / all_enabled_plugins

supported_version_rate =
  active_instances_on_supported_versions
  / all_active_plugin_instances

offboarding_completeness =
  offboarded_plugins_with_all_required_revocations_verified
  / plugins_entering_offboarding

time_to_restore =
  capability_recovery_verified_at
  - incident_detected_at
~~~

Break down by risk tier, provider, plugin version, tenant count, and criticality. Do not classify provider outages as plugin code defects when root causes differ, yet still measure end-to-end capability availability as experienced by consumers.

### 17.3. Hypothetical Scorecard Example

An IDP runs 12 plugins:
- 9 have primary and backup support owners.
- 2 have only a single maintainer.
- 1 lacks a clear owner.
- 10 run supported versions.
- 1 plugin has an overdue permission review.
- 2 plugins are deprecated, with 3 unmigrated consumers remaining.
- 1 offboarding plugin still holds an unrevoked webhook subscription.

Do not treat 75% owner coverage as acceptable for critical plugins; an ownerless plugin and an unrevoked webhook carry distinct urgencies. Dashboards need drill-downs by risk tier and capability impact.

### 17.4. Measuring Developer Experience

Ask consumers:
- Can you find the right plugin and understand its permissions?
- Are onboarding owners and support routes clear?
- When errors occur, do you know which team owns the ticket?
- Do error messages explain next steps clearly?
- Do upgrades/deprecations offer enough lead time and migration guides?
- Do you ever have to manage credentials manually or build workarounds?

A widely used plugin that generates heavy ticket load or resists offboarding may still be an unhealthy product capability.

## 18. Anti-Patterns and Design Principles

| Anti-Pattern | Risk | Better Approach |
|---|---|---|
| Installing ownerless plugins | No accountability during incidents | Enforce owner/support gate before enable |
| Relying solely on vendor support | Internal runtime/configs go unowned | Shared responsibility matrix |
| One admin credential for all tenants | Huge blast radius/cross-tenant leaks | Scoped identities per capability/tenant |
| Monitoring process health only | Capability/provider failures go unseen | End-to-end synthetic SLIs |
| Lacking compatibility matrices | Surprise upgrades break production | Contract tests/version support |
| Auto-upgrading all prod plugins | Breaking changes spread everywhere | Release channels/canaries |
| Skipping permission delta reviews | Upgrades quietly widen privileges | Permission diff approvals |
| Bouncing tickets across teams | Unowned prolonged incidents | Coordinators and acknowledged handoffs |
| No defined support hours | Mismatched expectations during incidents | Published support tiers |
| Ignoring vendor API announcements | Integrations break at sunset | Provider change watches and compatibility tests |
| Shared plugins lacking tenant isolation | Data leaks/noisy neighbors | Tenant contexts, quotas, and tests |
| Unverified inbound webhooks | Forged/replayed events | Signatures, timestamps, nonces |
| Logging sensitive tokens/payloads | Credential/data leaks | Redaction and access controls |
| Missing exit strategies | Vendor lock-in | Export, replacement, and offboarding plans |
| Uninstalling package only | Tokens/webhooks/resources linger | Full offboarding workflows |
| Deprecating without consumer lists | Teams get blindsided | Usage inventories and notices |
| No backup support owner | PTO halts incident response | Primary/backup and escalation paths |
| Closing incidents on vendor ticket close | Capability remains unverified | Internal postcondition verification |
| Omitting provider operation IDs from audits | Untraceable actions | Correlation IDs and provider-native evidence |
| Leaving EOL plugins enabled | Security/compatibility debt | Enforce end-of-support policies |

Core rule: **enable plugins only with explicit owners, permission scopes, compatibility contracts, and support paths; offboard only once consumers, grants, webhooks, and resources are verified resolved**.

## 19. Roadmap for Governing Plugins in an IDP

### Phase 1 — Plugin Inventory and Ownership

1. Inventory existing plugins/connectors/extensions.
2. Document publishers, versions, runtimes, consumers, and provider dependencies.
3. Assign primary/backup owners, support tiers, and escalations.
4. Classify risk tiers, permissions, and data flows.
5. Flag ownerless, unsupported, or unused plugins.
6. Pick pilot plugins by criticality.

**Output:** plugin registry with owners, support tiers, and lifecycle states.

### Phase 2 — Contracts and Security Baseline

1. Standardize plugin manifests/API contracts.
2. Define permission manifests and secret handling.
3. Define compatibility matrices and release policies.
4. Build contract/security/tenant-isolation tests.
5. Define SLOs, support hours, and severities.
6. Establish vendor/exit requirements.

**Output:** clear onboarding gates before any plugin enables.

### Phase 3 — Lifecycle Workflows

1. Implement propose/assess/approve/install/validate/enable states.
2. Add provider adapters and durable operation records.
3. Integrate permission grants, audits, and health checks.
4. Build upgrade/canary/rollback workflows.
5. Build deprecation/offboarding/revocation workflows.
6. Add idempotency, retries, and residual resource reconciliation.

**Output:** end-to-end operable plugin lifecycles.

### Phase 4 — Support Operations

1. Publish support tiers, on-call rotations, and escalation matrices.
2. Establish incident routing and handoff acknowledgments.
3. Write runbooks for auth, APIs, provider outages, and upgrades.
4. Drill support ownership during vendor/provider failures.
5. Track time-to-acknowledge and time-to-restore.
6. Review plugin owners and support coverage regularly.

**Output:** verifiable support path for every production plugin.

### Phase 5 — Continuous Governance

1. Periodically review permissions, versions, and owners.
2. Track end-of-support, contract renewals, and deprecations.
3. Sweep unused plugins and orphaned resources.
4. Measure adoption, capability SLIs, support load, and cost.
5. Keep marketplace/catalog metadata fresh.
6. Feed lessons learned into plugin templates and onboarding.

**Output:** a plugin ecosystem governed like a lifecycle-managed product catalog.

### 19.1. Roles and Responsibilities

| Role | Responsibilities |
|---|---|
| Plugin product owner | Capabilities, roadmap, lifecycle, and adoption |
| Plugin maintainer | Code, releases, compatibility, and fixes |
| IDP platform owner | Runtime, integration framework, and workflows |
| Provider owner/vendor | Provider service, APIs, support, and incidents |
| Security/IAM | Permission reviews, secrets, identities, and revocation |
| Data owner | Data classification, access, retention, and residency |
| Service consumer owner | Service configs, use cases, and consumer validation |
| Support coordinator | Intake, triage, escalation, and handoffs |
| Procurement/vendor manager | Contracts, licenses, renewals, and exits |

## 20. Checklists and Practical Exercises

### 20.1. Pre-Production Plugin Enablement Checklist

**Ownership and Support**
- [ ] Plugin ID, publisher, and artifact source verified.
- [ ] Primary/backup owners and maintainers assigned.
- [ ] Provider owner and escalation contacts identified.
- [ ] Support tier, hours, severities, and response targets published.
- [ ] Runbooks and incident handoffs have confirmed owners.

**Contracts and Compatibility**
- [ ] Plugin manifest/API schemas valid.
- [ ] Supported IDP/provider/runtime versions documented.
- [ ] Contract, error/retry, and idempotency tests pass.
- [ ] Release channels and upgrade/rollback strategies clear.
- [ ] Provider deprecation/change policies tracked.

**Security and Data**
- [ ] Permission manifest and risk tier reviewed.
- [ ] Credentials least-privilege, owned, and rotatable.
- [ ] Webhook signatures/replay protection enabled.
- [ ] Tenant isolation/data flows/residency/retention verified.
- [ ] Artifact signatures/SBOM/vulnerability scans pass.
- [ ] Logs exclude secrets and unnecessary payloads.

**Operations and Lifecycle**
- [ ] Capability SLIs, health checks, and alerts active.
- [ ] Provider vs. plugin failures clearly separated.
- [ ] Quotas/rate limits/circuit breakers/degraded modes defined.
- [ ] Upgrades/canaries/rollbacks tested.
- [ ] Deprecation/offboarding/credential revocation runbooks ready.
- [ ] Licensing/costs/renewals/exit strategies have owners.
- [ ] Registry state, audits, and support histories persisted.

### 20.2. Exercise A — Evaluating an Observability Plugin

A plugin needs to read service metadata, create dashboards, and write alert rules in a shared observability system.

Tasks:
1. Classify its risk tier and capabilities.
2. Draft a permission manifest and data flow.
3. Assign plugin/platform/provider/consumer owners.
4. Define support tier, SLOs, and escalation.
5. Design contract tests and tenant isolation tests.
6. Define criteria to promote to stable.

**Passing criteria:** explicit owners, support paths, and permission scopes prior to production enablement.

### 20.3. Exercise B — Provider Changes APIs and Scopes

A provider sunsets API v1 in 60 days and alters OAuth scopes. The plugin currently serves 40 consumers.

Tasks:
- Identify owners for compatibility, IAM, and provider incidents.
- Build a version/consumer inventory.
- Design contract tests and canary rollout.
- Evaluate permission deltas.
- Draft migration notices and support escalation.
- Define criteria to revoke old scopes.

### 20.4. Exercise C — Plugin Loses Its Maintainer

A provisioning plugin serves 15 teams when its maintainer leaves the company; the vendor no longer supports the installed package.

Tasks:
1. Assign an interim owner and assess risk tier.
2. Inventory permissions, secrets, versions, and created resources.
3. Decide whether to freeze new installs, fork, replace, or deprecate.
4. Design transitional support coverage.
5. Define audits/evidence and exit criteria.

### 20.5. Exercise D — Spoofed Webhook Incident

A plugin accepts unverified webhooks and generates tickets/deploy events directly from payloads.

Tasks:
- Identify trust boundaries and blast radius.
- Disable or isolate event intake by scope.
- Rotate signing secrets/credentials if needed.
- Add signatures, timestamps, nonces, and idempotency.
- Trace triggered actions and preserve forensic evidence.
- Define re-enablement criteria.

### 20.6. Exercise E — Offboarding a Plugin

An older plugin has been replaced, yet tokens, a webhook subscription, and two plugin-created cloud resources still linger.

Tasks:
1. Inventory consumers, grants, webhooks, and resources.
2. Migrate consumers and drain pending operations.
3. Revoke credentials and verify provider state.
4. Determine resource owners/disposition.
5. Uninstall the runtime and archive evidence.
6. Define what conditions must hold before marking `ARCHIVED`.

### Self-Check Questions

1. How does a plugin differ from a connector and an adapter?
2. Why does a plugin need a stable lifecycle identity?
3. Who owns runtime operations when a vendor supplies the package?
4. What factors determine risk tiers?
5. How do plugin support tiers differ from SLAs/SLOs?
6. What details must a support handoff include?
7. Why does capability success rate differ from process uptime?
8. What role does a permission manifest play?
9. How must shared plugins enforce tenant isolation?
10. How should webhooks prevent replays?
11. Which components belong in a version compatibility matrix?
12. Why must permission deltas be reviewed during upgrades?
13. When are canaries and rollbacks needed?
14. How does deprecation differ from uninstalling?
15. Which access types must offboarding revoke?
16. Why doesn't uninstalling a package guarantee deletion of plugin-created resources?
17. During plugin compromise, why preserve evidence?
18. Does HTTP 202 mean a plugin is already `ENABLED`?
19. Which metric measures support ownership coverage?
20. At which stage should exit strategies be defined?

**Completion criteria:** ability to explain the chain **plugin proposal → ownership/risk assessment → contract/security approval → install/configure → validate/enable → operate/support → upgrade/deprecate → revoke/offboard → archive and lifecycle review**.

## Conclusion

**Managing plugins by lifecycle and explicit support responsibilities** lets an IDP expand capabilities while maintaining stability, security, and supportability. Production plugins require clear identities, owners, permission manifests, compatibility contracts, support tiers, and exit strategies prior to enablement. In operations, separate plugin runtimes, provider dependencies, and consumer configurations for accurate triage; support handoffs require clear owners, evidence, and next actions.

Upgrades require compatibility tests, permission reviews, canaries, and rollback/forward-fix plans. Deprecations need consumer inventories and migration windows; offboarding must drain operations, revoke grants/webhooks, remove runtimes, resolve resources/licenses, and archive audits. When plugins fail, visible states and support ownership must immediately show which capabilities are degraded and who owns the next step.

The goal is ensuring **every plugin operates as a governed capability with a lifecycle, an accountable owner, clear support commitments, and a safe exit path**.
