# Communicating End-of-Support Deadlines and Providing Upgrade Paths

Within an Internal Developer Platform (IDP), templates, runtime profiles, APIs, Terraform modules, base images, cluster versions, and shared services all have lifecycles. They are created to enable developer self-service, yet over time they may need to be replaced due to vendor end-of-support, security vulnerabilities, architectural mismatch, high operational cost, or constraints on platform evolution. When a component is nearing end-of-support, the platform team must inform consuming teams what will change, when the change takes effect, and what they must do to continue operating safely.

A deprecation notice is only valuable when paired with a viable upgrade path. An announcement stating that an old version will be removed—without identifying affected consumers, the replacement version, compatibility requirements, migration instructions, verification steps, and where to get support—shifts the cost of change onto every individual team. Conversely, a clear migration path enables teams to plan, test, transition, and complete upgrades ahead of the deadline.

In DEVOPS_INTERNAL_DEVELOPER_PLATFORM, versioning and evolution capabilities must be managed as part of the platform product. The service catalog and inventory identify who is using which version; policies define support dates and conditions; the portal communicates and tracks progress; automation provides upgrade tooling; and owners remain accountable for compatibility, documentation, and support. The goal is predictable, evidence-based change that completes without unexpected disruption to dependent services.

## 1. Distinguishing Deprecation, End-of-Support, and Retirement

Lifecycle terms must carry consistent meanings. If an organization uses "deprecated," "sunset," and "end-of-life" interchangeably, consumers will not know whether an old version is still permitted to run or when it will be blocked.

| Status | Meaning | Typical behavior |
|---|---|---|
| Active / Current | Current recommended version | Receives full support and enhancements |
| Supported | Still supported, though may no longer be the default choice | Receives support and patches per policy |
| Deprecated | Replacement plan announced; no new consumers accepted | Existing consumers have a transition window |
| Maintenance-only | Receives only patches or limited support | No new features; major bugs may require upgrading |
| End-of-support (EOS) | Standard support ends | No longer guaranteed routine support or patches |
| Retired / Removed | Component removed from the platform or no longer active | Provisioning, endpoints, or runtime paths shut down per plan |

**Deprecation does not mean immediate shutdown.** It is a notice that a component will be replaced and consumers must prepare. End-of-support is the milestone when support commitments end. Retirement is the act of terminating usability or removing the component. Some systems also use the term "sunset" for shutting down an API or endpoint; this must be defined clearly in organizational policy.

### 1.1. Lifecycle Types to Manage

An IDP may announce deprecations for:
- API versions, endpoints, or event schemas.
- Project templates, golden paths, and scaffolding actions.
- Base container images, runtime profiles, or language toolchains.
- Kubernetes versions, cluster profiles, or node images.
- Terraform modules, provider versions, and infrastructure blueprints.
- Shared services, database engines, or message brokers.
- CI/CD actions, reusable workflows, or deployment interfaces.
- Secret formats, identity integrations, or authentication flows.
- Observability agents, telemetry schemas, and logging pipelines.
- Portal features, self-service APIs, or internal CLIs.

Each type upgrades differently. A template can typically be updated in a source repository; a database engine requires data migration; an API version may require consumers to change contracts; and a runtime profile may require rebuilding and redeploying workloads.

### 1.2. Do Not Confuse Deprecation with Routine Version Upgrades

A compatible minor upgrade may only require updating a dependency through standard processes. Deprecation is a lifecycle decision impacting consumers: a version or capability will lose partial support or be removed on a published date. Notices must specify whether an update is optional, recommended, or mandatory.

## 2. Goals of a Notification Policy

A strong deprecation policy achieves these goals:

1. **Predictable:** consumers know end-of-support and retirement dates in advance.
2. **Accountable:** every component has a lifecycle owner and migration contact.
3. **Targeted:** notifications reach services/teams actually using the old version.
4. **Actionable upgrade path:** provides target versions, prerequisites, migration guides, and tooling.
5. **Verifiable:** defines completion criteria and evidence.
6. **Reasonable timeframe:** timelines match complexity and risk levels.
7. **Exception mechanism:** teams with valid justifications can request controlled extensions.
8. **No residual permissions:** post-retirement, old permissions and resources are safely revoked.
9. **Measurable progress:** the platform knows which consumers have upgraded, are blocked, or have not responded.
10. **Protects production:** changes are rolled out and governed by risk, dependencies, and recovery plans.

Deprecation is not just communications work. It is a change-governance workflow with state, owners, deadlines, dependencies, and audits.

## 3. Identifying Scope and Affected Consumers

Before announcing, the platform owner must know exactly which component is changing and who uses it. A broadcast notice sent to all developers without a list of affected services rarely translates into action.

### 3.1. Inventory Sources

You can combine:
- Service catalog: service owners, teams, environments, and dependencies.
- Deployment inventory: image digests, runtimes, cluster versions, and release metadata.
- API gateway telemetry: called endpoints/versions and consumer identities.
- Package registries: modules, libraries, artifacts, and versions in use.
- Git repository metadata: template sources, workflow actions, and dependency declarations.
- Cloud/Kubernetes inventory: resource profiles, annotations, and labels.
- CI/CD telemetry: pipeline steps, action versions, and build toolchains.
- Support/incident records: consumers with exceptions or compatibility issues.
- Billing/resource inventory: resources still existing without traffic.

No single source is always complete. The service catalog describes ownership and intended relationships; telemetry reflects actual usage; deployment inventory reveals running versions. Merge them using stable service/resource identities.

### 3.2. Identifying Direct and Indirect Consumers

Direct consumers call the API or declare the version. Indirect consumers depend on it through shared services, templates, base images, or another service. For example, service A does not call the old API directly, but uses an SDK built from the old API client; or a workload uses an old base image via a template maintained by another team.

A dependency graph should represent:
- The deprecated component.
- Direct consumers.
- Transitive consumers.
- Shared dependencies.
- Environments and criticality.
- Owners and escalation contacts.
- Current versions and target versions.
- Migration status.

### 3.3. Classifying Impact Levels

| Impact level | Example | Handling approach |
|---|---|---|
| Low | Tool used only in sandbox with no active consumers | Notify and retire after a short policy-defined window |
| Medium | Template used by multiple dev/staging services | Upgrade guides, office-hour clinics, and clear deadlines |
| High | Production runtime or API with many consumers | Longer notice, migration tooling, staged rollouts, and tracking |
| Very High | Database engine, identity flow, or critical control plane | Per-consumer plans, rehearsals, rollbacks, and executive escalation if needed |

Do not assess impact solely by consumer count. A single consumer could be a business-critical service or process sensitive data.

## 4. Lifecycle Record for a Deprecation Notice

Every deprecation should have a structured record in the platform management system. This record lets the portal, policy engine, notification workflow, and dashboards share consistent data.

Recommended fields:

| Field | Purpose |
|---|---|
| Deprecation ID | Unique identifier of the notice |
| Component ID | Affected component or capability |
| Component type | API, template, runtime, module, service, etc. |
| Current version/range | Deprecated versions |
| Replacement | Replacement version or capability |
| Lifecycle owner | Accountable team/person |
| Announcement date | Date of announcement |
| Deprecation effective date | Date deprecated status begins |
| End-of-support date | Date support ends |
| Retirement date | Date component stops operating or is removed |
| Affected consumers | List of services/teams/resources |
| Migration guide | Documentation and upgrade steps |
| Automation/tool | CLI, PR bot, migration job, or script |
| Compatibility notes | Breaking changes and prerequisites |
| Support channel | Channel for questions |
| Exception policy | Extension conditions and process |
| Status | Draft, Announced, Migrating, Completed, etc. |

Dates should use ISO 8601 with explicit timezones, typically normalized to UTC in records. The portal can render them in the user's local timezone while preserving the exact same instant.

### 4.1. Example Lifecycle Record

~~~yaml
apiVersion: platform.example.internal/v1
kind: DeprecationNotice
metadata:
  id: runtime-profile-v1-retirement
  owner: platform-runtime
spec:
  component:
    id: runtime-profile
    type: runtime-profile
    deprecatedVersions:
      - "1.x"
    replacement:
      version: "2.x"
      profile: hardened-runtime-v2
  dates:
    announcedAt: "2026-12-01T00:00:00Z"
    deprecatedAt: "2027-01-15T00:00:00Z"
    endOfSupportAt: "2027-04-30T23:59:59Z"
    retirementAt: "2027-06-30T23:59:59Z"
  migration:
    guide: "docs/platform/runtime-profile-v2-migration.md"
    automation: "runtime-upgrade-assistant"
    compatibilityCheck: "runtime-profile-v2-check"
  audience:
    environments:
      - staging
      - production
  exception:
    maxExtensionDays: 60
    approver:
      - platform-runtime-owner
      - service-owner
~~~

This is an illustrative example. Organizations must define schemas, lifecycle transitions, date semantics, and authoritative storage.

## 5. Designing Timelines and Notice Periods

Notice periods must reflect real-world migration complexity. Updating a version string in a config file may take hours; migrating a database or identity provider may take multiple sprints.

### 5.1. Milestones to Distinguish

- **Announcement date:** date the plan is published.
- **Deprecation date:** date the old version stops being recommended or accepting new consumers.
- **Feature freeze date:** date new features stop landing in the old version, if applicable.
- **End-of-support date:** date standard support ends.
- **Enforcement date:** date blocking begins for certain actions such as new creates or new deploys.
- **Retirement date:** date the old endpoint, runtime, or resource is turned off.
- **Exception expiry:** date an individual consumer's extension ends.

Not every component needs every milestone. If a single date is used, state clearly what that date means and what happens afterward.

### 5.2. Reference Notice Periods

| Change type | Reference notice period |
|---|---|
| Non-production CLI/tooling | 2–4 weeks |
| Template or CI action | 4–8 weeks |
| Internal API with multiple consumers | 8–12 weeks or per contract |
| Production runtime/base image | 1–2 quarters depending on workload count |
| Database, identity, or control plane | Per dedicated migration plan, usually multi-phase |

These are planning guidelines, not mandatory standards. Organizational policy must set minimum notice periods and exception approval authority. Security emergencies may require shorter timelines, but must state reasons and impact-mitigation plans.

### 5.3. Sizing Deadlines by Complexity

Consider:
- Number of consumers and teams.
- Service criticality and SLOs.
- Breaking changes and volume of code/config modifications.
- Data migrations or stateful workloads.
- Transitive dependencies.
- Automation availability.
- Change freezes and release calendars.
- Testing, certification, or approval requirements.
- Rollback capability.
- Platform team support capacity.

Do not pick a retirement date merely because a fiscal quarter ends. Dates must reflect consumers' ability to finish migrating and the platform's capacity to support them.

## 6. Preparing Before Announcing

An announcement lacking a target version or migration path generates repetitive questions. Before publishing, the owner should prepare at least:

1. Confirm the deprecation reason and lifecycle decision.
2. Select a supported replacement.
3. Test compatibility and identify breaking changes.
4. Complete the migration guide.
5. Build tools or automation if possible.
6. Run trials with one or more pilot consumers.
7. Identify affected consumers from inventory.
8. Estimate timelines and risks per consumer.
9. Lock in announcement, EOS, and retirement dates.
10. Prepare FAQs, support channels, and escalation owners.
11. Define the exception policy.
12. Set up telemetry to track migrations.
13. Prepare rollback or recovery plans for platform-side changes.

### 6.1. Pilot Before Broad Announcement

Select consumers with representative workloads, including one simple service and one service with complex dependencies. Pilots uncover gaps in guides, scripts, and compatibility checkers.

A pilot should capture:
- Pre-migration baseline.
- Source and target versions.
- Steps taken and duration.
- Build/test/deploy outcomes.
- Incidents and workarounds.
- Rollback results.
- Developer feedback.
- Updates needed before general announcement.

Do not use a single successful pilot on a simple service as proof that every consumer can upgrade the same way.

## 7. Contents of a Deprecation Notice

A notice should help recipients answer: what is changing, am I affected, what do I need to do, when must it be done, and where do I get help.

A complete notice should include:

- Component name and ID.
- Affected version or resource scope.
- Reason for deprecation.
- Recommended replacement.
- Announcement, deprecation, EOS, and retirement dates.
- Affected consumers/teams.
- Risks of not upgrading.
- Breaking changes and prerequisites.
- Migration guide and automation tools.
- How to verify completion.
- Support and escalation contacts.
- Exception request process.
- What happens if a team cannot finish on time.

### 7.1. Example Notice

~~~text
Subject: Runtime Profile v1 will reach end of support — please migrate to v2

Component: runtime-profile
Affected versions: 1.x
Replacement: hardened-runtime-v2

Reason:
Profile v1 uses an older base image and policy set, no longer meets the security baseline,
and will stop receiving updates after End of Support.

Milestones:
- Announced: 2026-12-01
- Deprecation: 2027-01-15
- End of Support: 2027-04-30
- Retirement: 2027-06-30

Actions:
1. Check your services in the affected consumers list.
2. Run runtime-upgrade-assistant to generate a compatibility report.
3. Update the profile to hardened-runtime-v2.
4. Run build, security scan, and integration tests.
5. Deploy to staging and verify telemetry and readiness.
6. Schedule the production rollout and update the service catalog.

Support:
Platform Runtime Team — via the designated internal support channel.

If you cannot finish before the deadline:
Submit an exception request listing blockers, owner, compensating controls, and target completion date.
~~~

Notices should be generated from the lifecycle record so different channels never display inconsistent dates or target versions.

## 8. Distributing Notices by Audience

A notice is only useful if it reaches the right owner and is reinforced when needed. Multiple channels can be used:
- Portal notifications in the service catalog.
- Team-level deprecation dashboards.
- Automated pull requests or issues in consumer repositories.
- Email or internal communication channels per organizational process.
- Release notes and changelogs.
- CI warnings when builds use deprecated versions.
- Alerts to owners as EOS approaches.
- Periodic reports to platform/service owners.

### 8.1. Audience Tiering

| Audience | Information needed |
|---|---|
| Service owner | Affected consumers, deadlines, migration status, and risks |
| Developer | Upgrade steps, code/config diffs, tests, and docs |
| Platform operator | Dependencies, rollouts, retirement tasks, and monitoring |
| Security/compliance | Rationale, exposure, exceptions, and evidence |
| Engineering manager | Completion rate, blockers, and services lacking plans |
| Dependent consumer teams | Contract changes, compatibility windows, and cutover dates |

Do not notify only the person who originally created the request. Owners may have changed; the service catalog must identify current owners and backup contacts.

### 8.2. Milestone Reminders

A reference cadence:
- At announcement: send full notice and open migration tasks.
- At deprecation start: display warnings in portal/CLI.
- 60 days before EOS: send reminders to owners and managers.
- 30 days before EOS: require confirmed migration plans or exceptions.
- 14 days before retirement: final warning and dependency confirmation.
- Post-retirement: announce results, decommissioned resources, and guidance if stray consumers appear.

Adjust cadence to risk and notice period. Avoid spamming reminders with no new information; each reminder should show current status and next actions.

## 9. Surfacing Deprecation in the IDP

The portal should surface lifecycle status directly where developers select or manage components.

A deprecation page can display:
- Component and currently used version.
- Current lifecycle status.
- EOS and retirement dates.
- Affected services/teams.
- Target version and migration guide.
- Compatibility checks.
- Buttons to create migration tasks or pull requests.
- Owner and support contact.
- Exception status.
- Completion evidence.

### 9.1. Preventing New Creation from Deprecated Versions

Once a component moves to Deprecated, policy can:
- Hide the version from default selections.
- Clearly flag it if a user selects the old version.
- Block new requests unless an approved exception exists.
- Auto-select the replacement for new templates.
- Display migration warnings to existing consumers.

Distinguish new creation from maintaining existing workloads. Blocking new provisioning is usually much less risky than shutting down running workloads immediately.

### 9.2. CI/CD Feedback

CI can warn or fail based on lifecycle stage:
- Active: pass.
- Deprecated: warn with migration link.
- Maintenance-only: warn or policy gate depending on action.
- EOS: fail for new builds/deployments if policy dictates.
- Retired: reject usage or block deployments.

Policies must account for active exceptions and pipeline types. For example, rollback or forensic pipelines may need special permission to temporarily use old artifacts.

## 10. Designing Upgrade Paths

A migration path must be an executable contract, not merely a descriptive page.

Each path needs:
- Source version and target version.
- Supported source ranges.
- Prerequisites.
- Breaking changes.
- Step-by-step procedures.
- Automated transformations if available.
- Validation and acceptance criteria.
- Expected downtime or impact.
- Rollback/forward recovery.
- Required evidence to retain.
- Owner and support route.

### 10.1. Types of Migration Paths

| Type | Approach | Best suited when |
|---|---|---|
| In-place upgrade | Update version in place | Component is stateless or supports compatible upgrades |
| Rebuild and redeploy | Build new artifact then roll out | Runtime/base image/template |
| Parallel run | Run source and target side by side, compare before cutover | APIs, data pipelines, or services needing verification |
| Blue/green | Prepare target separately, shift traffic after validation | Workloads needing minimal downtime |
| Data migration | Copy/replicate data and switch write authority | Databases or stateful services |
| Adapter/compatibility layer | Use a bridge during transition | Consumers needing extra time |
| Manual migration | Team follows a custom runbook | Legacy systems or special exceptions |

### 10.2. Upgrade Paths Must Not Create Unsupported States

If a migration must step through intermediate versions, explicitly document valid steps. For example, version 1 may need to upgrade to 1.8 before moving to 2.0; never assume every version can jump directly.

Compatibility matrices should indicate:
- Valid source → target paths.
- Required runtime/tool versions.
- Schema/data migration prerequisites.
- Whether downtime is required.
- Which source version can be rolled back to.
- Limitations of mixed-version operation.

### 10.3. Upgrade Assistants

An upgrade assistant can:
1. Detect current versions from catalog/repository/runtime.
2. Read relevant configurations and dependencies.
3. Run compatibility checkers.
4. Generate blocker and warning reports.
5. Propose target versions.
6. Create patches or pull requests.
7. Run tests/builds/scans.
8. Attach results to migration tasks.
9. Track deployment and runtime verification.

The tool must clearly show which files will change, which parameters require developer decisions, and which tests could not run automatically. Do not auto-merge or auto-deploy to production solely because the assistant generated a passing patch.

## 11. Compatibility and Semantic Versioning

Semantic Versioning (SemVer) commonly formats versions as `MAJOR.MINOR.PATCH`:
- MAJOR: incompatible changes.
- MINOR: backward-compatible functionality additions.
- PATCH: backward-compatible bug fixes.

SemVer works well for libraries or APIs with stable contracts, but it is insufficient to describe every type of platform component. A cluster release, base image digest, Terraform module, or managed database engine may follow separate support rules.

### 11.1. Compatibility Contracts

Define:
- API request/response and error semantics.
- Event schemas and ordering guarantees.
- Configuration keys, defaults, and deprecated fields.
- Runtime behavior and resource limits.
- Identity/permission requirements.
- Data schemas and migration behavior.
- Network protocols and TLS requirements.
- Observability metric/log schemas.
- Supported client/agent versions.
- Rollback compatibility.

### 11.2. Contract Tests

Consumer-driven contract tests or compatibility tests verify the target version still satisfies consumer contracts. Tests should run:
- Before announcing the target version.
- Inside the upgrade assistant.
- Before production rollout.
- After cutover.
- Throughout the compatibility window.

Passing tests against mocks does not prove runtime provider compatibility. Infrastructure components require integration tests in representative environments.

### 11.3. Mixed-Version Windows

Some migrations require source and target to temporarily coexist. Bound:
- Mixed-version duration.
- Supported version pairs.
- How data/config stays synchronized.
- Routing and ownership during the hybrid period.
- Exit criteria.
- Behavior if one side fails.

Never let a compatibility bridge become a permanent component without an owner or retirement date.

## 12. Preparing and Executing Migrations

An upgrade workflow can be structured into phases.

### 12.1. Discover

- Identify consumers and owners.
- Confirm actual running versions.
- Collect dependencies and environments.
- Run compatibility checkers.
- Classify blockers, warnings, and risk levels.

### 12.2. Plan

- Choose a migration path.
- Determine dependency ordering.
- Estimate duration and downtime.
- Lock in change windows.
- Prepare rollback or recovery.
- Assign executors and approvers.
- Create migration tasks with deadlines.

### 12.3. Prepare

- Take backups or snapshots if stateful.
- Check capacity and quotas.
- Configure target environments.
- Verify secrets, identities, and networking.
- Update tests and deployment manifests.
- Notify consumer/downstream teams.

### 12.4. Upgrade

- Create patches or target artifacts.
- Run static checks, builds, and tests.
- Deploy canary or staging.
- Check health, logs, metrics, and traces.
- Expand rollout in batches.
- Update the service catalog and dependency metadata.

### 12.5. Verify

- Confirm target versions are running.
- Check SLOs and error budgets.
- Confirm security scans and policies.
- Check data/schema compatibility.
- Confirm downstream consumers.
- Save evidence and owner acceptance.

### 12.6. Close

- Mark migration tasks completed.
- Update inventory and version metadata.
- Remove unneeded compatibility bridges.
- Close related exceptions.
- Update runbooks and support records.
- Capture lessons learned.

~~~mermaid
flowchart TD
    A[Discover affected consumer] --> B[Run compatibility check]
    B --> C{Blocker found?}
    C -->|Yes| D[Resolve blocker or request exception]
    D --> B
    C -->|No| E[Plan upgrade and change window]
    E --> F[Prepare backup, target and access]
    F --> G[Upgrade in staging or canary]
    G --> H{Validation passed?}
    H -->|No| I[Rollback or forward-fix]
    I --> G
    H -->|Yes| J[Roll out to remaining consumers]
    J --> K[Verify runtime and update inventory]
    K --> L[Close migration task]
~~~

## 13. Rollback and Recovery for Upgrade Paths

Rollback must be designed before migration starts. Not every change can revert to the old version.

Determine:
- How long the source version remains supported.
- Whether data/schemas are backward-compatible.
- Whether old and new versions can run side by side.
- Whether old artifacts remain in the registry.
- Whether secrets/configs can be restored.
- Whether reverse migrations or backup restores are needed.
- The point of no return.
- Who has authority to decide on rollback.

### 13.1. When Rollback Is Feasible

For instance, a stateless service deployed with a new image can route traffic back to the old image if the database schema remains compatible. Retain artifact digests, configs, and deployment manifests from the previous release.

### 13.2. When Rollback Is Unsafe

A database migration that wrote data in a new schema may not be able to revert to the old schema. In such cases, use forward recovery, a compatibility layer, or a restore per the recovery plan. Never roll back merely because the new release has a bug if reverting would cause data loss.

### 13.3. Upgrading via Expand-Contract

For APIs or database schemas, you can:
1. Expand: add compatible fields/endpoints.
2. Deploy consumers able to understand both old and new schemas.
3. Backfill or dual-read per plan.
4. Switch producers/consumers to the new contract.
5. Confirm no old traffic or references remain.
6. Contract: remove old fields/endpoints after the compatibility window.

Criteria to contract must rely on telemetry and inventory, not merely on having sent a notice.

## 14. Tracking Migration Progress

The platform needs statuses for both individual consumers and the overall deprecation campaign.

| Status | Meaning |
|---|---|
| Notified | Owner has been notified |
| Acknowledged | Owner confirmed receipt of notice |
| Assessing | Assessing impact |
| Planned | Migration plan and execution date exist |
| In-progress | Upgrading |
| Blocked | Blocker requires resolution |
| Exception-requested | Extension requested |
| Exception-approved | Active waiver granted |
| Migrated | Switched to target version |
| Verified | Runtime/evidence confirmed |
| Closed | Migration task closed |
| Overdue | Past deadline without completion status |

### 14.1. Team-Level Dashboards

Dashboards should show:
- Total affected consumers.
- Consumers by version.
- Owners who have acknowledged.
- Consumers with migration plans.
- Those in-progress or blocked.
- Pending/approved/expired exceptions.
- Consumers migrated and verified.
- Overdue consumers.
- Days remaining until EOS and retirement.
- Top blockers and teams needing support.

Do not treat "PR merged" as migration complete. Verify that the running artifact or runtime reflects the target version.

### 14.2. Completion Evidence

Evidence can include:
- Repository manifests updated to the new version.
- Build/test results.
- Deployment ID and image digest.
- Runtime inventory confirming the target version.
- Contract test results.
- Security/policy scans.
- Service owner acceptance.
- Downstream consumer confirmation.

Evidence must link to the deprecation ID and service ID.

## 15. Exceptions and Deadline Extensions

Sometimes consumers cannot upgrade on time: a dependency does not support the target yet, a vendor lacks a compatible release, a change freeze is active, data migration is huge, or higher-priority incidents intervene. Exceptions handle these cases while preserving clear accountability.

An exception request should include:
- Deprecation ID and affected resource/service.
- Owner and team.
- Reason it cannot finish.
- Documented blockers with evidence.
- Risk assessment.
- Compensating controls.
- Migration plan and new target completion date.
- Approver.
- Expiration timestamp.

### 15.1. Extension Principles

- Grant extensions only to specific consumers.
- Require a new deadline and accountable owner.
- Require risk-mitigation controls during the extension.
- Cap the number of renewals or require higher authority for extensions.
- Never grant extensions if the old version has a severe vulnerability without strong compensating controls.
- Exceptions must auto-expire and be audited.

### 15.2. Do Not Use Exceptions Instead of Migration Plans

If multiple teams are blocked by the same dependency, platform owners must address the root cause at the platform level or coordinate with the vendor. Do not issue dozens of individual waivers for the same issue without a shared resolution plan.

## 16. Enforcement by Lifecycle Stage

Policies can escalate enforcement at published milestones.

| Stage | New creation | Existing workloads | CI/CD | Support |
|---|---|---|---|---|
| Active | Allowed | Full support | Pass | Full |
| Deprecated | Warning or block new adoption | Continue running | Warning | Full/transition |
| Maintenance-only | Block some new use cases | Conditional | Policy gate by risk | Limited |
| EOS | Block new deploys/provisions per policy | May continue temporarily with exception | Fail or require exception | Best effort/none per contract |
| Retired | Reject | Shut down per plan | Reject | Unsupported |

Enforcement must be announced upfront and applied consistently across portal, API, CLI, CI/CD, and provider adapters. Do not let the portal show a warning while the API still allows unlimited new creation.

### 16.1. Existing Workloads vs. New Adoption

A key decision is whether existing workloads may continue running after EOS. You can block new creation first, then require existing workloads to migrate by a deadline. In security emergencies, earlier isolation or disabling may be necessary.

Every action impacting production must assess blast radius, owners, dependencies, and recovery. Never auto-delete running resources simply because the retirement date arrived without a plan for data, backups, and consumers.

## 17. Ensuring Safety During Retirement

Before turning off an old component, verify:
- Zero active consumers remain, or all have approved exceptions.
- Traffic/API calls dropped to zero over an appropriate observation window.
- Zero deployment manifest or pipeline references remain.
- Zero dependent resources remain.
- Backups, data retention, and legal holds are handled.
- Old secrets, certificates, and credentials are revoked.
- DNS, routes, firewalls, and access policies are cleaned up.
- Alerts, dashboards, and runbooks are updated.
- Owner signs off on retirement.
- A recovery plan exists while artifacts or snapshots are retained.

### 17.1. Tombstones and Post-Retirement Notices

Retired APIs or packages may need a tombstone or endpoint response clearly stating that the version has been retired, along with a link to the migration guide. Do not leave clients receiving generic errors with no guidance on how to fix them.

### 17.2. Layered Cleanup

Cleanup can proceed in layers:
1. Block new adoption.
2. Block new deployments.
3. Migrate existing workloads.
4. Drain traffic and consumers.
5. Revoke credentials and access.
6. Archive data/evidence.
7. Delete runtimes/resources after approval.
8. Remove old docs from default catalog listings while keeping necessary archives.

## 18. Example: Upgrading Runtime Profile v1 to v2

A platform team maintains runtime profile v1 for container workloads. Profile v1 uses an older base image, lacks certain security controls, and will stop receiving patches after EOS. Profile v2 introduces a new base image, non-root defaults, standardized health probes, and unified telemetry.

### 18.1. Planning

Platform owner:
- Creates a deprecation record for `runtime-profile` 1.x.
- Identifies target `hardened-runtime-v2`.
- Runs inventory to locate services using v1.
- Groups by dev/staging/production and criticality.
- Pilots with two representative services.
- Announces publication, EOS, and retirement dates.
- Prepares an upgrade assistant and compatibility check.

### 18.2. Consumer Migration

Each service owner:
1. Runs the compatibility checker.
2. Checks user IDs, filesystem permissions, and startup commands.
3. Updates the runtime profile in manifests.
4. Rebuilds images and runs vulnerability scans.
5. Runs unit/integration tests.
6. Deploys to staging and checks readiness, logs, and metrics.
7. Canaries in production.
8. Monitors error rates, latency, restarts, and resource usage.
9. Rolls out across the entire service.
10. Updates the service catalog and evidence.

### 18.3. Handling Blockers

A legacy service depends on a binary requiring a library only present in the v1 image. The team submits an exception with:
- Dependency and compatibility evidence.
- Risks of continuing on v1.
- Additional network restrictions and runtime isolation.
- Owner responsible for replacing the binary.
- New migration date.

The platform owner evaluates the time-bound exception and assists the team in finding a compatible base image. If the exception expires incomplete, policy transitions status to overdue and escalates per governance.

~~~mermaid
sequenceDiagram
    participant Platform as Platform Runtime owner
    participant Catalog as Service catalog
    participant Team as Consumer team
    participant Portal as IDP portal
    participant CI as CI/CD
    participant Runtime as Production runtime

    Platform->>Catalog: Publish deprecation record for v1
    Catalog-->>Portal: Resolve affected services and owners
    Portal->>Team: Notify dates, target v2 and migration guide
    Team->>Portal: Run compatibility assessment
    Portal-->>Team: Blockers and upgrade plan
    Team->>CI: Build and test v2
    CI-->>Team: Test and scan evidence
    Team->>Runtime: Canary and rollout v2
    Runtime-->>Catalog: Report observed runtime version
    Catalog-->>Portal: Mark consumer verified
    Portal-->>Platform: Update campaign progress
~~~

## 19. Roles and Responsibilities

| Role | Responsibility |
|---|---|
| Lifecycle owner | Decides deprecation, replacement, dates, and support scope |
| Platform product owner | Prioritizes, communicates, tracks campaigns, and manages trade-offs |
| Platform engineer | Migration tooling, compatibility checkers, rollouts, and retirement |
| Service owner | Confirms impact, plans, and owns service upgrades |
| Developer | Makes code/config changes and runs tests |
| Security owner | Evaluates security rationale, risks, and exceptions |
| Data owner | Confirms migrations/retention if data is impacted |
| Approver | Approves exceptions or production changes per policy |
| Support/on-call | Assists with blockers and incidents during migration windows |

A component needs one clear lifecycle owner. If multiple teams co-manage it, designate one accountable owner for announcements, dates, and retirement decisions.

## 20. Measuring Deprecation Campaign Quality

Metrics should reflect both progress and developer experience.

| Metric | Meaning |
|---|---|
| Affected consumer coverage | Percentage of actual consumers inventoried |
| Notice delivery/acknowledgement | Percentage of owners receiving and acknowledging notices |
| Time to first migration plan | Time from announcement to having a plan |
| Migration completion rate | Percentage of consumers moved |
| Verified migration rate | Percentage of consumers verified running target version |
| Overdue consumer count | Number of consumers past deadline |
| Exception rate and age | Percentage and age of waivers |
| Upgrade failure rate | Percentage of failed migrations |
| Rollback rate | Percentage needing rollback or forward recovery |
| Mean time to migrate | Average time from start to verified |
| Support request volume | Number of support requests by blocker |
| Breaking-change defect rate | Defects caused by compatibility gaps |
| Retired component residual usage | Usage remaining after retirement |
| Developer effort | Time and effort teams spend upgrading |

A campaign with a high completion rate but frequent rollbacks or incidents is not yet successful. Monitor quality and service health post-migration.

## 21. Common Mistakes

### 21.1. Announcing a Retirement Date Before Having a Replacement

Consumers cannot plan without knowing the target version and compatibility. Finalize replacements and migration guides before broad announcements.

### 21.2. Not Knowing Who Uses the Old Version

If inventory is incomplete, teams get missed and workloads remain running post-retirement. Combine catalogs, deployment inventories, and usage telemetry.

### 21.3. Sending Only One Announcement

Owners may miss it or change roles. Use portal statuses, milestone reminders, and appropriate escalations.

### 21.4. Treating a Pull Request as Upgraded

Code changed, yet runtime may not have deployed. Verify observed versions and service health.

### 21.5. Not Providing a Tested Upgrade Path

Theoretical documentation is insufficient for complex migrations. Provide pilots, tools, compatibility checks, and rollback/recovery plans.

### 21.6. Blocking All Workloads Immediately on EOS

This can cause outages and data loss. Separate new adoption from existing workloads; enforce based on risk and planning.

### 21.7. Unlimited Extensions

Open-ended waivers prevent deprecations from ever ending. Exceptions require owners, compensating controls, and expirations.

### 21.8. Keeping Compatibility Bridges Forever

Bridges add maintenance cost and attack surface. Assign owners, telemetry, and retirement dates to bridges themselves.

### 21.9. Ignoring Transitive Dependencies

A service may still depend on an old version via an SDK, template, or shared library. Use dependency graphs and consumer-driven contract tests.

### 21.10. Failing to Update the Service Catalog

The portal will keep showing old versions or stale owners. Post-migration, update inventory and verify runtime metadata.

## 22. Roadmap to Build Deprecation Capabilities in an IDP

1. **Standardize lifecycle vocabulary:** define Active, Deprecated, EOS, Retired, and enforcement semantics.
2. **Create deprecation records:** component, version, owner, replacement, dates, migration guide, and exception policy.
3. **Build consumer inventory:** link catalogs, repositories, deployments, API telemetry, and dependency graphs.
4. **Build impact assessment:** criticality, data, environments, consumer counts, and migration complexity.
5. **Standardize notice templates:** content, audience, cadence, support routes, and actions.
6. **Build a migration path catalog:** in-place, rebuild, parallel, blue/green, data migration, and adapters.
7. **Develop upgrade assistants:** compatibility checks, patch generation, tests, and evidence.
8. **Integrate with portal/CI:** banners, warnings, policy gates, and migration statuses.
9. **Build exception workflows:** risk owners, compensating controls, approvers, and expirations.
10. **Define completion evidence:** repository, build, deploy, runtime, and owner acceptance.
11. **Pilot campaigns:** test with a component having representative consumers.
12. **Measure and improve:** coverage, completion, rollbacks, support effort, and residual usage.
13. **Retire safely:** block new adoption, drain consumers, revoke access, and clean up.

Start with a component that has solid inventory, a ready replacement, and a testable migration path. Once the first campaign completes, standardize the steps into reusable workflows for APIs, templates, runtimes, modules, and shared services.

## 23. Checklist Before Announcing Deprecation

- [ ] Clear lifecycle owner and deprecation rationale exist.
- [ ] Deprecation, EOS, enforcement, and retirement dates are distinguished.
- [ ] Replacement is supported with a defined version.
- [ ] Inventory identified both direct consumers and transitive dependencies.
- [ ] Current service owners and contacts are verified.
- [ ] Impact is classified by criticality and data.
- [ ] Migration guide includes prerequisites, steps, and validation.
- [ ] Compatibility matrix and breaking changes are published.
- [ ] Upgrade tooling has been piloted if available.
- [ ] Rollback or forward-recovery plans have been tested.
- [ ] Notice period matches migration complexity.
- [ ] Audience, channels, and reminder cadence are defined.
- [ ] Portal/CI can surface lifecycle status.
- [ ] Exception workflow has owners, approvers, and expiries.
- [ ] Completion evidence relies on runtime/inventory.
- [ ] Dashboard tracks migrations and overdue consumers.
- [ ] Retirement checklist covers credentials, data, routes, and dependency cleanup.
- [ ] Support capacity is allocated during the migration window.

## 24. Operational Principles

- Clearly distinguish Deprecated, End-of-support, and Retired.
- Every deprecation has an owner, component scope, replacement, and milestone dates.
- Discover consumers using catalogs, repositories, deployment inventories, and telemetry.
- Notify actual service owners and migration executors.
- Publish migration guides, compatibility matrices, and validation criteria alongside announcements.
- Choose notice periods based on criticality and migration complexity.
- Provide upgrade assistants or automation whenever feasible.
- Separate blocking new adoption from handling existing workloads.
- Tie approvals and exceptions to specific consumers, risks, compensating controls, and expiries.
- Track runtime versions to verify migration completion.
- Design rollback or forward recovery before modifying production.
- Retire only after handling consumers, data, credentials, and dependencies.
- Measure completion, rollbacks, support effort, and residual usage.
- Feed campaign outcomes back into improving templates, tooling, and platform contracts.

Communicating end-of-support deadlines and providing upgrade paths allows an IDP to evolve while keeping changes predictable and manageable for teams. Lifecycle records establish versions, owners, and timelines; inventory pinpoints affected consumers; notices explain rationale and required actions; migration paths supply conversion and verification steps; policies govern approvals, exceptions, and enforcement; and runtime evidence confirms upgrades are complete. When connected into a single workflow, the platform can retire legacy components responsibly, lower operational risk, and sustain a reliable self-service experience.
