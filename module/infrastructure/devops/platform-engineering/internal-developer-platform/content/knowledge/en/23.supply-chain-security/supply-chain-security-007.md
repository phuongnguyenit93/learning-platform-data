# Managing Updates, Patches, and Deprecation of Risky Components

## 1. A Component Approved Yesterday Can Become a Risk Today

A `catalog-enricher` plugin runs inside an Internal Developer Platform (IDP) to sync service owners and metadata. The current version is signed, carries provenance and an SBOM, and passed admission. Days later, a vendor discloses a critical vulnerability in one of the plugin's transitive dependencies. Another advisory announces the older plugin release is now end-of-support. Meanwhile, the new patch changes API handling and requests broader catalog write permissions.

The platform team must answer several questions at once: is the plugin actually affected? Where is it running? Have any services consumed outputs from it? Which patch resolves it? Is the new version compatible? Must the plugin be paused immediately? If we roll back, is the old version still safe? When must new installs stop, and when must it be removed from runtime?

This is a continuous lifecycle, not a one-time installation scan. **Managing updates, patches, and deprecation of risky components** demands accurate inventory, contextual risk assessment, controlled change workflows, and the ability to revoke when trust falls below acceptable levels.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, an IDP is built as **an internal product** helping developers self-create services, provision resources, and deploy via *golden paths*. The platform features a service catalog, templates, self-service APIs, guardrails, operations, and developer experience metrics. Templates, plugins, actions, base images, providers, IaC modules, and integrations can impact many teams simultaneously. Therefore, component lifecycle governance is an IDP product capability: developers need to know which components are recommended, which versions are supported, which patches to apply, and how to migrate when a component is deprecated.

**Central principle:** every update or deprecation decision must bind to an **immutable component and version identity, actual impact, deployment scope, accountable owner, remediation deadline, and post-change evidence**. You cannot manage risk merely by staring at a package name or a single CVSS score.

### Learning Outcomes

After this lesson, you will be able to:

1. Build component inventories and lineage from source/dependencies to artifacts, installations, and service consumers.
2. Ingest advisories, CVEs, vendor notices, malware signals, and trust policy changes.
3. Prioritize remediation by exploitability, exposure, privileges, data, reachability, and business impact.
4. Set remediation deadlines, patch policies, and time-bound exceptions.
5. Automate update PRs, rebuilds, evidence verification, and staged rollouts.
6. Manage compatibility, migrations, rollbacks, and unknown states.
7. Design deprecation, end-of-support, disable, revocation, and removal workflows.
8. Measure backlog age, remediation latency, coverage, and developer experience.

## 2. Scope of Components Requiring Lifecycle Governance

A "component" spans far more than direct libraries in application source code. In an IDP, a component may execute in the control plane, sit inside templates, run in CI, grant cloud privileges, or shape deployed artifacts.

| Component Type | Examples | Blast Radius |
| --- | --- | --- |
| Direct dependency | npm, Maven, PyPI packages | Directly used applications or plugins |
| Transitive dependency | Indirectly pulled libraries | Often buried deep in dependency trees |
| Base image | OS/runtime images, build images | Numerous services and runners |
| Build toolchain | Compilers, package managers, builders | Produced artifacts |
| CI action/task | Reusable workflows, pipeline actions | Every pipeline invoking the action |
| IDP plugin | Backend processors, frontend extensions | Portal/control plane and catalog data |
| Service template | Skeletons, scaffolder actions, hooks | Generated repositories and workflows |
| IaC module/provider | Terraform modules/providers, Helm charts | Cloud resources and provisioning permissions |
| Integration/connector | Git, ticketing, observability | OAuth scopes, data flows, and webhooks |
| Runtime component | Sidecars, operators, agents | Operating clusters/services |
| Policy bundle | Admission rules, OPA/Rego policies | Decisions across many workloads |
| Artifact/signing tool | Signers, attestors, registry clients | Trustworthiness of release evidence |

### Distinguishing Dependencies from Deployment Instances

A single package version can appear in multiple places:

- Inside a plugin's dependency tree.
- Bundled inside a built package.
- Packaged within an OCI image.
- Present in a runner image yet absent from the app.
- Installed inside a production IDP instance.
- Existing inside a template waiting to be scaffolded into new services.

An advisory affecting a package does not itself prove **any instance runs the vulnerable code**. Inventory and lineage are needed to link components to real artifacts and deployments.

## 3. Component Inventory Is the Foundation of Every Decision

When an alert arrives, the first question is "where are we running it?" If the catalog stores only display names/versions, platform teams miss vendored packages, old image digests, or plugins installed in another environment.

### Minimum Data Fields

| Group | Recommended Fields |
| --- | --- |
| Identity | Component ID, ecosystem/type, namespace, version |
| Immutable identity | Package digest, OCI digest, source commit, or content hash |
| Publisher | Publisher identity, registry/source, signer |
| Ownership | Maintainer/team, support contact, criticality |
| Build lineage | Source revision, build workflow, builder identity |
| Dependencies | Direct/transitive dependency graph, lockfile/SBOM reference |
| Evidence | SBOM, provenance, signatures, scan results, VEX |
| Deployment | Artifact digest, installation ID, environment, cluster/tenant |
| Runtime | Loaded version, process/image identity, last observed time |
| Consumer | Which plugins/templates/services/pipelines consume it |
| Lifecycle | Supported/deprecated/EOL/revoked/disabled |
| Policy | Risk tier, allowed environments, update channel |
| Operations | Last update, last assessment, exception expiry |

### Illustrative Inventory Sample

~~~yaml
apiVersion: idp.example.internal/v1
kind: ComponentInventoryRecord
metadata:
  componentId: idp-plugin.catalog-enricher
spec:
  ecosystem: internal-plugin
  version: "2.4.1"
  digest: "sha256:REPLACE_WITH_REAL_DIGEST"
  publisher: platform-catalog-team
  owner: team-platform
  sourceRevision: "git:REPLACE_WITH_COMMIT"
  evidence:
    sbomRef: "evidence://sbom/catalog-enricher-241"
    provenanceRef: "evidence://provenance/catalog-enricher-241"
  deployments:
    - instance: idp-primary
      environment: production
      digest: "sha256:REPLACE_WITH_REAL_DIGEST"
      state: active
  lifecycle:
    status: supported
    supportUntil: "2027-06-30"
~~~

This is a hypothetical schema. Digests, commits, and evidence URIs are placeholders. Real systems require canonical component IDs, reliable inventory sources, and runtime state refresh mechanisms.

### Inventory Must Reflect Reality

Catalog entries describe what was declared; runtime inventory describes what actually runs. Both can diverge due to unreconciled deployments, caches, manual edits, or offline agents. Persist **last observed time and confidence**, and keep `desiredVersion` distinct from `observedVersion`.

## 4. SBOMs, Dependency Graphs, and Lineage Reveal Blast Radius

SBOMs are critical inputs yet cannot answer remediation questions alone. They must connect to digests and deployment targets.

### Lineage Flow

~~~mermaid
flowchart TD
    Source["Source repository + lockfiles"] --> Build["Build workflow / builder"]
    Build --> SBOM["SBOM + provenance"]
    Build --> Artifact["Artifact digest"]
    SBOM --> Evidence["Evidence bound to digest"]
    Artifact --> Evidence
    Evidence --> Release["Release record"]
    Release --> Install["Installed component / service"]
    Install --> Runtime["Observed runtime inventory"]
    Advisory["CVE / vendor advisory / malware signal"] --> Match["Component matching"]
    Match --> Impact["Affected artifact + deployment query"]
    Runtime --> Impact
    Impact --> Owner["Owner + remediation operation"]
~~~

### Connections to Maintain

- Package URL/PURL, ecosystem, namespace, and version.
- Package or artifact hashes/digests.
- Dependency paths and lockfile revisions.
- SBOM subjects matching the active artifact.
- OCI index/manifest digests and platform architectures.
- Template versions to generated repositories/commits.
- Plugin versions to installation IDs and IDP instances.
- Base images to images/services built atop them.
- Build toolchains to artifacts emitted by builders.
- Runtime observed digests to deployment records.

### SBOM Limitations

- SBOMs may omit packages unrecognized by scanners/parsers.
- Declared versions may never enter the final artifact.
- Packages may be vendored or renamed.
- Dynamic modules may load at runtime post-build.
- Multi-architecture images have distinct index and child manifests.
- A package may carry a CVE whose vulnerable code path is never reached.
- Outdated SBOMs fail to reflect newer artifacts.

Therefore record **coverage, generation time, tool/version, and subject digest**. When SBOMs are missing or mismatched, mark status `UNKNOWN`/`INCOMPLETE`; never assume unaffected.

## 5. Risk Signals: Far More Than CVEs

Components need updates or retirement for many reasons beyond CVEs.

| Signal | Example | Initial Action |
| --- | --- | --- |
| Security advisory | CVE in dependency | Match version/range and assess exposure |
| Exploited vulnerability | Evidence of active in-the-wild exploitation | Prioritize containment/remediation |
| Vendor security notice | Maintainer flaw or workaround notice | Verify affected/fixed releases |
| Malware/compromise | Package publishing account hijacked | Isolate, revoke, investigate lineage |
| Signing key compromise | Signer or trust root leaked | Revoke trust, locate artifacts signed by key |
| End of support | Runtime/package loses vendor maintenance | Plan upgrade/replacement |
| Breaking API change | Provider/plugin API removes endpoints | Compatibility migration |
| Policy change | Crypto algorithm or license disallowed | Reassess and transition |
| Operational defect | Memory leak, data corruption, outage | Upgrade/roll back per incident |
| Maintainer abandonment | Zero releases or security responses | Evaluate fork/replacement/deprecation |
| Dependency removal | Upstream registry/package unpublished | Find replacement and preserve reproducibility |
| Internal risk discovery | Component holds privileges exceeding purpose | Narrow privileges or retire |

### Combinable Signal Sources

- Vendor/security advisories and ecosystem databases.
- OS/package distribution security feeds.
- Registry notifications and malware detections.
- Internal SCA/container/IaC scanners.
- SBOM/VEX and vulnerability management platforms.
- Runtime telemetry, EDR, admission/runtime detections.
- Maintainer release notes, support policies, and deprecation notices.
- Internal incident reports, threat intelligence, and trust-root updates.

Sources vary in trustworthiness. Store source, timestamp, confidence, and evidence references so reviewers know what backed the decision.

## 6. Normalizing Advisories Before Opening Remediation

One CVE/advisory can be reported by multiple tools, under different package names, and revised repeatedly. If every scanner opens its own ticket, teams drown in duplicates or act on stale details.

### What Advisory Records Should Capture

- Canonical advisory ID and aliases.
- Component/package identity and affected version ranges.
- Fixed versions or mitigations/workarounds.
- Severity and scoring source/version.
- Exploit status/evidence and known-exploitation flags where available.
- Attack vector, prerequisites, and impact.
- Publication/modification timestamps.
- Affected ecosystems/platforms.
- Vendor support statements.
- VEX status if available, with rationale.
- Internal triage state, owner, and next review date.

### Normalization Workflow

1. Ingest advisories from feeds/scanners/vendors.
2. Normalize package identities/PURLs and aliases.
3. Merge duplicates by advisory/component identity.
4. Preserve revision history rather than overwriting prior versions.
5. Verify affected ranges/fixed releases from trusted sources.
6. Link to SBOMs, image/package digests, and deployment inventories.
7. Assess exposure/reachability and business context.
8. Open remediation items per owner/capability.
9. Reassess whenever advisories or inventories change.

**One advisory record does not mechanically equate to one ticket per service.** One base-layer patch may fix dozens of consumers; conversely, identical package versions used differently carry distinct risks.

## 7. Present, Affected, Reachable, Exploitable, and Exposed Are Distinct States

Never equate "scanner flagged a CVE" with "service is definitely compromised." Equally, never invoke "no exploit seen yet" to dismiss a high-blast-radius flaw.

| Concept | Question |
| --- | --- |
| **Present** | Does the package/version exist inside the artifact or runtime? |
| **Affected** | Does the version/configuration fall within the vulnerable range? |
| **Reachable** | Can the vulnerable code path be invoked in this app/runtime? |
| **Exploitable** | Can exploitation prerequisites occur in this context? |
| **Exposed** | Is the attack surface reachable by an attacker/tenant/network? |
| **Impacted** | Which data, resources, services, or trust boundaries could be affected? |
| **Remediated** | Has the fixed artifact been deployed and verified? |

### Example

A parser package carries a CVE yet runs only in a build-time test tool stripped from runtime images. It still warrants updating in build environments, yet holds different priority than the same parser handling public inputs in an API reading sensitive data.

Conversely, an internal-only plugin with platform-wide catalog write permissions carries high blast radius despite lacking public endpoints. **Reachability is not merely network exposure; it includes invocation via workflows, events, or user actions.**

## 8. Prioritizing Remediation by Real-World Risk

CVSS provides a useful severity signal, not a complete work queue. Prioritization combines exploitability, exposure, privilege, data, blast radius, and remediability.

### Classification Model

| Tier | Example Conditions | Response Direction |
| --- | --- | --- |
| **Critical / Emergency** | Actively exploited, compromised signer/package, unauthenticated remote path to high privileges | Contain immediately, revoke/disable if needed, hotfix |
| **High** | Affected component exposed, major privilege/data impact, trivial exploit | Remediate rapidly under short SLA |
| **Medium** | Affected component present yet limited exposure/reachability or specific conditions required | Schedule patch and monitor |
| **Low** | Low impact, unreachable in current deployment, verified effective workaround | Fold into maintenance cycles, reassess |
| **Unknown** | Missing SBOM, digest, or version mapping | Increase observability and investigate; never assume safe |

This is a reference framework; organizations must set thresholds, SLAs, and escalations per threat model.

### Factors to Weigh

- Is active exploitation occurring?
- Is the attack vector remote/local, authenticated/unauthenticated?
- Does the component expose public endpoints or webhooks?
- Does it hold secret-read, catalog-write, deploy, or IAM rights?
- Which data classes are accessible?
- Are tenant boundaries isolated or on a shared control plane?
- Are mitigations genuinely enforced?
- Does a fixed version, workaround, or safe replacement exist?
- Does updating introduce breaking changes or migration risk?
- Do many services/runners depend on the same component?

### Never Let Composite Scores Mask Mandatory Conditions

A confirmed compromised component may require immediate revocation even if an automated tool assigns a low score. Policies need **override conditions** for signer compromise, confirmed malware, active exploitation, or credential exfiltration.

## 9. Calculating Remediation Deadlines and Handling Time

A useful policy defines deadlines from verified signal to completed remediation by risk tier.

### Illustrative SLA Example

| Risk Tier | Acknowledge/Triage | Mitigation Target | Fixed Deployment Target |
| --- | --- | --- | --- |
| Critical | Within on-call hours | Immediately upon confirmation; containment first | Emergency change path, ASAP |
| High | Within 1 business day | 1–2 days if exposure reduction needed | Within 7 days or per internal policy |
| Medium | Within 5 business days | When suitable workaround exists | Within 30 days or maintenance window |
| Low | Within review cycle | As planned | Within 90 days or lifecycle target |
| Unknown | Verify promptly per criticality | Gather missing evidence | Never close solely for missing data |

Numbers are policy-design examples only; tailor to industry, regulations, release velocity, and criticality. **Triage, mitigation, and fixed deployment are three distinct milestones.**

### Track Time Using Explicit Timestamps

- `detectedAt`: signal ingested by the system.
- `validatedAt`: affected status confirmed.
- `acknowledgedAt`: owner accepts responsibility.
- `mitigatedAt`: exposure reduced via verified controls.
- `fixedReleasedAt`: patch released.
- `fixedDeployedAt`: fixed digest running on targets.
- `verifiedAt`: post-deployment checks passed.
- `closedAt`: risk item closed with evidence.

Never stop the clock at PR creation or code merge. The real target is **the fixed build actually running across affected targets**.

## 10. Deciding: Patch, Upgrade, Mitigate, Replace, or Disable?

Patches are not always one-line bumps. Components may need major upgrades, package swaps, privilege reductions, or retirement.

| Option | When Appropriate | What Must Be Verified |
| --- | --- | --- |
| **Patch** | Compatible fixed release exists | Fixed version, digest, regressions |
| **Upgrade** | Minor/major jump required for support | Breaking changes, migrations, API compatibility |
| **Mitigate** | No patch yet or immediate deploy impossible | Whether control genuinely blocks exploit path |
| **Replace** | Abandoned component or unacceptable risk | Replacement, data migration, ownership |
| **Fork/maintain** | Exceptional justification and sufficient capacity | Maintainer, security response, build/release burden |
| **Disable** | Feature can pause safely | Consumer impact, fallbacks, residual side effects |
| **Revoke/remove** | Publisher/artifact compromised or trust revoked | Runtime cleanup, token revocation, lineage/incident |

### Decision Records

Every choice needs an owner, rationale, evidence, affected scope, deadline, residual risk, and review date. When mitigating instead of patching, document **which condition is blocked**, how tests prove it, and when mitigation expires.

## 11. Distinguishing Version, Digest, and Channel During Updates

A version string like `2.4.1` helps humans, yet does not uniquely identify executable bytes. Registry tags can move, or the same version can be republished violating contracts.

### Identification Rules

- Versions express release semantics and compatibility.
- Digests identify exact bytes.
- Publisher/signature/provenance establish origin and build path.
- Channels denote stability tiers like stable, preview, or long-term support.
- Deployment records store both desired version and observed digest.
- Update approvals bind to digests/plans, not version text alone.

### SemVer Is Not a Security Guarantee

Patch versions per SemVer aim for compatibility, yet do not guarantee zero behavioral breaks or unaltered permissions. A patch can still pull new dependencies. Conversely, a major upgrade may be the only supported route to security fixes.

**Security updates must not auto-approve solely because the version number looks like a patch.** Verify release evidence, dependency diffs, permission deltas, and contract tests appropriately.

## 12. Updating Direct and Transitive Dependencies

Direct packages bump in manifests; transitive packages may require bumping parent dependencies, applying overrides, or awaiting maintainer releases.

### Resolution Steps

1. Trace dependency paths via SBOMs/lockfiles.
2. Identify which direct package pulls the vulnerable transitive dependency.
3. Check fixed versions and compatibility ranges.
4. Prefer upgrading supported parent dependencies.
5. Use temporary overrides/resolutions only where ecosystems support them and tests prove safety.
6. Pin exact versions/integrity hashes per policy.
7. Regenerate lockfiles via governed toolchains.
8. Rebuild artifacts from identified source revisions.
9. Emit a new SBOM and verify the vulnerable version is absent from outputs.
10. Track other consumers still holding the older package.

### Do Not Edit Package Manifests Alone

Manifests may request a new version while lockfiles retain the old one, or final images copy stale binaries from caches. Post-patch, verify the **resolved dependency tree and final artifact**, not merely source diffs.

### Risks of Dependency Overrides

Overriding transitive dependencies can break parent package API assumptions. Record rationale, owner, expiration, and a removal plan once parent packages release official fixes.

## 13. Updating Base Images and Runtime Images

One base image can underpin hundreds of services. Patching an OS package in the base image does not automatically update previously built service images.

### Update Flow

- Identify base image digests and all consuming images/services.
- Review vendor releases, package changes, and support windows.
- Build the new base image using verified toolchains/sources.
- Scan package inventories, configs, and image layers.
- Emit fresh provenance/SBOMs bound to the final digest.
- Run compatibility, startup, health, performance, and security tests.
- Publish the new digest to approved channels.
- Roll out in waves prioritized by service criticality.
- Monitor observed runtime digests.
- Locate and handle stale images still deployed or retained in registries per retention policy.

### Multi-Architecture

OCI index digests point to multiple child manifests. Inventory must capture actual runtime platforms (amd64/arm64, etc.) and verify scans/evidence for the exact child image. Never declare all deployments patched solely because an index tag updated.

## 14. Updating IDP Plugins, Templates, and Actions

Plugins and templates typically affect far more consumers than a single service.

### Plugins

- Inventory all IDP instances and runtime modes.
- Verify API compatibility and permission manifest deltas.
- Verify new digests/signatures/provenance.
- Run contract/integration tests against supported host versions.
- Deploy to staging/canary; monitor errors and API calls.
- Roll out per instance/team where architecture supports.
- Revoke old tokens/grants if permissions shrink or components are revoked.

### Templates

- Locate services scaffolded from older template versions.
- Distinguish **template updates** from **migrating generated code**.
- Provide reviewed migration guides, PR generators, or codemods.
- Test generated outputs against both fresh fixtures and fixtures from prior versions.
- Never assume editing a catalog template updates already-created repositories.
- Maintain lineage from template digest → generated repository/commit.

### CI Actions/Reusable Workflows

- Pin actions by immutable commit/digest where platforms support it.
- Inspect effective job permissions, secrets, and runner contexts.
- Roll out updates across consumers per inventory.
- Verify live workflow runs post-rollout; merging a PR does not guarantee every pipeline executed the new version.

## 15. Updating IaC Modules, Providers, and Policy Bundles

IaC/providers create resources and permissions. Patching them demands inspecting **plans and side effects**, not merely package diffs.

### Terraform/Providers/Modules

- Pin provider/module versions and sources.
- Review changelogs, security fixes, and migration notes.
- Isolate state/workspaces by tenant/environment.
- Run fmt/validate/static policies and plans.
- Review resource replacements, IAM changes, network exposures, and destructive actions.
- Bind approvals to plan files/hashes and state versions.
- Apply inside isolated privileged executors.
- Verify actual resource states and drift post-apply.

### Policy Bundles

A policy update can block valid releases or inadvertently widen permissions if rules have bugs. Require:

- Versioned, reviewed, signed policy bundles.
- Unit tests for allow/deny/boundary cases.
- Shadow evaluation or dry-runs before enforcement where suitable.
- Canaries by resource class/environment.
- Monitoring false-deny/false-allow signals.
- Controlled policy rollbacks, never restoring known-dangerous rules when an incident requires blocking.
- Recording policy versions inside admission/operation records.

## 16. Automated Updates: Open PRs Automatically, Never Grant Privileges Automatically

Bots can monitor dependencies and open PRs when new releases land. Automation speeds detection, yet must not turn every update into unreviewed production deployment.

### Suggested Pipeline

~~~mermaid
flowchart TD
    Feed["Advisory / registry / update feed"] --> Match["Match inventory + dependency graph"]
    Match --> Triage["Risk + ownership + deadline"]
    Triage --> Bot["Update proposal / PR"]
    Bot --> CI["Build / test / SCA / policy"]
    CI --> Evidence["New digest + SBOM + provenance"]
    Evidence --> Review["Review / approval by risk tier"]
    Review --> Stage["Staging / canary rollout"]
    Stage --> Verify["Observed digest + health + policy"]
    Verify --> Prod["Progressive production rollout"]
    Verify --> Hold["Hold / rollback / remediation"]
~~~

### What Bots May Do

- Open PRs bumping dependencies/versions.
- Refresh lockfiles using pinned toolchains.
- Attach advisories, dependency diffs, and test outputs.
- Link affected consumers and remediation deadlines.
- Trigger CI to produce new evidence.
- Request human reviewers when permissions, APIs, or risk tiers change.

### What Bots Must Never Decide Alone

- Never widen permissions to make tests pass.
- Never bypass required checks or approvals.
- Never alter policies to silence blockers.
- Never swap sources/digests after evidence generation.
- Never deploy to production when policy requires human approval.
- Never close risk items solely upon PR merge.

## 17. Update Channels and Policies by Stability Tier

Some components need rapid updates; others demand longer verification. Channels set expectations without serving as excuses to delay critical security fixes.

| Channel | Purpose | Suggested Policy |
| --- | --- | --- |
| Preview/experimental | Test new APIs or components | Prohibited in production; explicit owner |
| Early adopter | Opt-in consumer group | Canaries and early feedback |
| Stable | Default for services/teams | Mandatory compatibility and security checks |
| Long-term support | Extended support window | Security patches backported per policy |
| Deprecated | Discouraged for new consumers | Migration deadline and replacement |
| Blocked/revoked | Disallowed by trust policy | Disable/revoke and incident workflow |

### Security Overrides

If a `stable` component faces active exploitation or signer compromise, the `stable` channel does not shield it from emergency blocking. Risk policies must be able to **push emergency updates/disables faster than normal cadences**, with auditing and incident tracking.

## 18. Compatibility Contracts Prior to Rollout

An update can patch a CVE while breaking plugin APIs, template variables, database schemas, or generated workflows.

### Compatibility Dimensions

- IDP host/plugin API versions.
- Runtime/language versions.
- Dependency peer constraints.
- Template schemas and generated-file contracts.
- Service catalog entity schemas.
- API/CLI request/response schemas.
- Provider/IaC state compatibility.
- Database migration/rollback semantics.
- Permission manifests/effective scopes.
- OS/architecture/base images.
- CI runners/toolchains.
- Integration OAuth/webhook behaviors.

### Test Matrix

| Test | Question |
| --- | --- |
| Unit/contract | Do APIs and domain behavior stay intact? |
| Integration | Does the plugin connect cleanly to host/providers? |
| Generated-output | Does the template produce valid repos/workflows? |
| Migration | Do existing data/states transition cleanly? |
| Permission regression | Did scopes expand unexpectedly? |
| Security regression | Is the CVE/exploit path genuinely eliminated? |
| Performance | Did latency/memory/throughput degrade? |
| Failure/recovery | Do retries, rollbacks, and partial failures behave safely? |
| Compatibility | Do supported consumer versions keep running? |
| Observability | Do logs/metrics/health signals stay accurate? |

**Passing tests do not replace policy approvals.** Conversely, approvals do not replace behavioral testing.

## 19. Database/Schema Migrations and Non-Trivial Rollbacks

An update may introduce backward-incompatible database schema changes. If you roll out the new plugin and later roll back to the old binary, the old binary may fail to read the altered schema.

### Expand-Contract Pattern

1. **Expand:** add fields/tables/indexes compatible with the older version.
2. Deploy new code able to read both old and new schemas.
3. **Migrate:** backfill/transform data in controlled batches.
4. Verify completeness and integrity.
5. Switch consumers onto the new schema.
6. **Contract:** drop legacy fields only after zero old consumers remain.
7. Maintain tested backup/restore strategies.

### Before Running Migrations

- Confirm data owners and maintenance windows.
- Plan locks, impacts, storage space, and duration.
- Verify backups/restores.
- Ensure idempotency and resume behavior.
- Define stop conditions and rollback/forward-fix strategies.
- Obtain approvals matching criticality.
- Audit migration versions and affected records.

For destructive migrations, rollback may not mean `downgrade`. You may need **forward fixes or backup restores**, communicated clearly to owners.

## 20. Staged Rollouts and Canaries

Updates passing CI can still fail under real traffic, production data, or live configurations. Progressive rollouts contain blast radius.

### Suggested Waves

- **Lab/test:** fixtures and synthetic workloads.
- **Internal staging:** platform team exercises first.
- **Canary:** a representative instance/service/tenant.
- **Early adopters:** consenting consumer cohort.
- **Broad rollout:** expanding wave by wave.
- **Completion:** confirm entire target inventory transitioned or carries valid exceptions.

### Guardrails

- Choose canaries with representative traffic/configurations.
- Define health thresholds prior to rollout.
- Monitor error rates, latency, crashes/restarts, permission denials, and provider failures.
- Halt automatically on threshold breaches.
- Never advance waves while inventory/observed digests remain unknown.
- Verify side effects and data migrations.
- Keep rollback/forward-fix paths and on-call owners ready.
- Record rollout decisions, timestamps, and digests per wave.

**Canary success on one plugin instance does not prove compatibility across all tenants/environments.** Select waves matching risk profiles and consumer diversity.

## 21. Rollbacks Must Weigh Compatibility Alongside Security Status

Rolling back is often the reflex when a canary fails. Yet the prior version might be the very release carrying the vulnerability being patched. A technically clean rollback can **reintroduce security exposure**.

### Before Rolling Back

- Is the target version affected by current advisories?
- Is that digest still permitted under trust/revocation policies?
- Were any signing keys, dependencies, or publishers compromised?
- Are schema/data migrations backward-compatible?
- Must permissions granted in the newer version be revoked upon reverting?
- Must feature flags/mitigations remain active?
- Can a forward-fix replace rolling back?
- Should the component be temporarily disabled with a fallback instead?

### Decision Matrix

| Situation | Response |
| --- | --- |
| New release regressed; old release still safe | Controlled rollback, recording digest and scope |
| New release regressed; old release still vulnerable | Disable/mitigate, forward-fix or hotfix |
| Old release revoked/compromised | Never roll back to that build |
| Backward-incompatible migration | Forward fix or tested restore |
| Outcome unclear | Hold rollout, investigate; never guess |
| Only one consumer fails | Roll back wave/canary if scopes isolate cleanly |

### A Rollback Is a New Deployment

Pin the target digest, revalidate current policy, verify permission scopes, and audit the operation. Never issue tag-based or targetless rollback commands. If the older version is blocked, systems must block rolling back to it too.

## 22. Deprecation, End-of-Support, and End-of-Life Are Not Identical

Components pass through deprecation before support stops or execution is blocked. Explicit states tell developers and automation precisely what to do.

| State | Meaning | Suggested IDP Behavior |
| --- | --- | --- |
| **Supported** | Maintained with security updates | Usable per policy |
| **Maintenance-only** | Primarily receives bug/security fixes | New adoption discouraged |
| **Deprecated** | Discouraged for new consumers | Warn, hide from default catalog, recommend replacement |
| **End-of-support (EOS)** | Maintainer/platform stops committing support | Migration deadline, governed exceptions |
| **End-of-life (EOL)** | Lifecycle ended | Block new installs; schedule disable/removal |
| **Blocked** | Policy forbids installing or activating | Admission denies |
| **Revoked** | Trust withdrawn due to compromise or severe cause | Disable/revoke grants, incident response |
| **Removed** | Gone from catalog/runtime post-cleanup | Retain historical records and audits |

**Deprecated does not automatically mean immediate removal.** Yet it must trigger clear notices, owners, migration plans, and deadlines. For compromised components, skip standard deprecation cycles.

## 23. Time-Bound Deprecation Lifecycles with Accountable Owners

An announcement stating "support will end soon" without dates, owners, and migration paths gives consumers no way to act.

### What Deprecation Notices Need

- Affected component ID and versions/channels.
- Announcement date and freeze date for new consumers.
- End-of-support and end-of-life dates.
- Rationale: security, compatibility, maintainer status, cost, or product direction.
- Consumer/inventory scope.
- Recommended replacement and compatibility mapping.
- Migration guides, tooling/codemods where available.
- Support contacts and escalation paths.
- Exception terms, expiration, and approvers.
- Enforcement past deadline: block new installs, disable, revoke, or remove.

### Illustrative Lifecycle Timeline

~~~mermaid
flowchart LR
    Supported["SUPPORTED"] --> Notice["DEPRECATION ANNOUNCED"]
    Notice --> Freeze["NO NEW CONSUMERS"]
    Freeze --> Migration["MIGRATION WINDOW"]
    Migration --> EOS["END OF SUPPORT"]
    EOS --> EOL["END OF LIFE"]
    EOL --> Block["BLOCK / DISABLE"]
    Block --> Remove["REMOVE FROM RUNTIME"]
    Remove --> Archive["ARCHIVE INVENTORY + AUDIT"]
~~~

Timelines must adapt to risk/criticality and migration complexity. In security emergencies, states can jump directly from `SUPPORTED` to `BLOCKED`/`REVOKED`.

## 24. Migration Plans for Existing Consumers

Retiring a plugin/template is not deleting a catalog entry. Consumers may rely on its APIs, schemas, workflows, permissions, or generated data.

### Migration Steps

1. Query inventory for consumers, environments, and owners.
2. Classify consumers: active, dormant, unknown, and unmanaged.
3. Choose replacements or redesign needed capabilities.
4. Compare API/schema/permission/data contracts.
5. Publish migration guides and test fixtures.
6. Provide time-bound compatibility adapters where justified.
7. Open PRs/codemods across managed repositories.
8. Transition consumers in waves while checking health/behavior.
9. Confirm zero remaining runtime loads or active grants on the old component.
10. Disable/remove and archive evidence.

### Template Migration Differs from Service Migration

- **Templates:** update catalog templates and open migration PRs for already-generated repos.
- **Plugins:** swap installations/runtimes, API bindings, and permissions.
- **CI actions:** update workflow references across every repository.
- **Base images:** rebuild consumer images; updating base tags alone does nothing.
- **IaC modules:** migrate state/configs and check provider drift.
- **Integrations:** migrate OAuth/webhooks, data mappings, and token ownership.

Missing lineage hides consumers. Treat **unknown/unmanaged consumers** as needing investigation, never as zero.

## 25. Blocking New Installs, Disabling, Revoking, and Removing Are Separate Actions

Decommissioning has multiple levels. Pick the right level to reduce risk without corrupting data or erasing forensic trails.

| Action | Effect | What It Does Not Solve Alone |
| --- | --- | --- |
| **Hide/deprecate** | Discouraged or omitted from default catalog | Direct API/CLI installs may still work |
| **Block new installs** | Admission denies new consumers | Existing running instances stay active |
| **Disable activation** | Stops invoking/starting component | Existing processes/tokens/side effects may persist |
| **Revoke grants** | Withdraws issued access privileges | Binaries may remain on hosts |
| **Quarantine** | Isolates runtime/network/traffic | Still requires investigating and cleaning touched resources |
| **Remove/uninstall** | Strips component from runtime/packages | Does not undo written data or external side effects |
| **Revoke publisher/artifact trust** | Rejects artifacts/signatures under trust policy | Still requires locating all consumers already trusting it |

### Possible Order During an Incident

1. Block installs/upgrades from the suspect source.
2. Pause activation or isolate runtime.
3. Revoke related tokens/grants/OAuth credentials.
4. Trace installations and resource effects via lineage.
5. Preserve evidence.
6. Remove/rebuild per runbook.
7. Confirm zero lingering processes, grants, or new consumers.

Not every incident warrants immediate uninstallation. If removing a component destroys data or forensic traces, quarantine and preserve evidence first.

## 26. Revocation: Withdrawing Trust and Active Privileges

Revocation applies to signers, publishers, artifact digests, plugin installations, OAuth tokens, workload identities, or permission grants.

### Distinguishing Scopes

- **Signer revocation:** distrust signatures from a compromised key/identity after specified timestamps/conditions.
- **Artifact revocation:** block exact digests or release ranges.
- **Publisher suspension:** pause accepting new releases from a publisher.
- **Component block:** block components/versions in IDP policy.
- **Installation disable:** halt a specific instance.
- **Credential revoke:** invalidate tokens/keys/sessions.
- **Grant revoke:** block further operations/actions in scope.

### Required Revocation Record Fields

- Subject (key, publisher, digest, component, installation, grant).
- Reason/evidence and incident/advisory reference.
- Effective timestamp and scope.
- Policy decision and authorized actor.
- Affected artifacts/installations/consumers.
- Required actions and completion evidence.
- Reinstatement conditions if applicable.
- Historical audit preserved across state changes.

**Enforce revocations at every trust consumption point**, including registry admission, plugin loaders, runners, deployment gates, and brokers. Updating a catalog badge alone stops nothing at runtime.

## 27. Emergency Patches and Incident Change Paths

During active exploitation or component compromise, normal change cycles are too slow. Maintain a pre-designed, audited, bounded emergency path.

### Emergency Workflow

1. Incident commander confirms the signal and sets containment level.
2. Block new installs/releases for the risky component/source.
3. Query inventory/lineage to locate every consumer.
4. Select containment: disable features, isolate networks, revoke grants, or remove.
5. Verify fixed versions/workarounds from trusted origins.
6. Build/rebuild fresh artifacts from verified sources/lockfiles/toolchains.
7. Generate fresh SBOMs, provenance, signatures, and scan evidence.
8. Run minimum security/regression checks per emergency policy.
9. Roll out to canaries/critical targets with on-call owners; document rationale and compensating controls if normal tests are expedited.
10. Monitor health, exploit signals, and observed digests.
11. Expand rollout once criteria hold.
12. Reconcile exceptions and conduct post-incident review.

### Never Skip Identity and Digest Checks

Emergencies do not justify running a binary from a chat link or unpinned tag. Absent a trustworthy fixed release, **containment is the primary control** until a verifiable artifact is built.

## 28. Temporary Mitigations Need Proof and Expiration Dates

Mitigations buy time before patches exist, yet easily turn into permanent hacks.

### Mitigation Examples

- Disable a vulnerable endpoint or feature.
- Restrict network exposure/egress.
- Disable plugin hooks triggering vulnerable paths.
- Downgrade write privileges to read or route via brokers.
- Block specific input types/formats.
- Pin transitive dependencies to fixed builds if compatible.
- Shift traffic temporarily to alternate implementations.

### Mitigation Record Contents

- Vulnerability/advisory and affected component.
- Exact exploit path blocked.
- Altered configuration/feature flag/network rule.
- Method verifying enforcement is active.
- Regression/negative tests proving the attack path is blocked.
- Owner and environment/consumer scope.
- Start time, expiry, and next review.
- Conditions for removing the mitigation.
- Residual risk and escalation upon expiry.

Mitigation is not "fixed." Risk items transition to remediated only once fixed artifacts deploy and verify; if residual risk is accepted, track it separately as exception/mitigated.

## 29. Narrow-Scoped Exceptions with Owners and Expiry

Some consumers cannot upgrade immediately due to incompatible vendor APIs or migration windows. Exceptions can make sense when governed as explicit risk decisions.

### Illustrative Exception Record

~~~yaml
exceptionId: SEC-EX-7207
component:
  id: idp-plugin.catalog-enricher
  digest: "sha256:REPLACE_WITH_REAL_DIGEST"
advisory: "CVE-EXAMPLE-2026"
scope:
  environment: staging
  installations: ["idp-staging"]
reason: "Consumer migration requires a tested host API upgrade"
mitigations:
  - "Plugin feature disabled for untrusted catalog sources"
  - "Egress restricted to approved internal API"
owner: team-platform
approval:
  reviewerRole: authorized-security-reviewer
  decisionRef: review-7207
validUntil: "2026-12-15T00:00:00Z"
status: APPROVED
~~~

Hypothetical example only, not a real exception.

### Exception Rules

- Bind to exact component digest/version, advisory, and consumer scope.
- Never apply org-wide wildcards when one installation needs it.
- Include rationale, mitigations, residual risk, and owner.
- Approved by authorized roles; requesters never self-approve.
- Explicit expiry and pre-expiry reminders/escalations.
- Reassess when advisories, exploit statuses, policies, or inventories shift.
- Disallow exceptions for revoked signers/artifacts where policy forbids.
- Never auto-renew merely because migration slipped.
- Upon expiry, block/mitigate per policy or require a fresh review.

## 30. Post-Remediation Evidence: Proving Fixes Reached Runtime

Merging a PR or publishing an image is only halfway. Evidence must prove **the exact fixed digest deployed and was observed on targets**.

### Recommended Evidence Bundle

- Advisory and triage decision.
- Affected component/dependency path.
- New source revision and lockfile.
- Build workflow identity and provenance.
- New SBOM bound to final artifact digest.
- Scan results and rationale-backed VEX/assessments.
- Signature and publisher verification.
- Test/compatibility outcomes.
- Plan/approval/rollout records.
- Desired version/digest and observed runtime digest.
- Health/functional verification.
- Exception/mitigation status if any remain.
- Timestamps and owner sign-off per policy.

### Never Close on One System's Status Alone

- PR merged: source changed.
- Artifact published: new binary exists.
- Deployment requested: rollout initiated.
- Deployment succeeded: controller reported completion.
- Runtime observed: inventory confirmed new digest.
- Verified: security/health checks confirmed expected state.

Close remediation only once risk policy completion criteria pass. If some consumers remain offline or unobserved, hold status at partial/unknown and keep tracking.

## 31. Lifecycle Ownership and RACI

Alerts without owners rot in backlogs. Owners lacking privileges or capacity cannot finish remediation either.

| Role | Responsibilities |
| --- | --- |
| Component maintainer | Releases patches, changelogs, compatibility, and support |
| Publisher/build owner | Source/build integrity, provenance, signing, and releases |
| IDP platform owner | Inventory, catalog states, rollouts, and consumer UX |
| Security/vulnerability owner | Advisory triage, risk policies, deadlines, and exceptions |
| Service owner | Impact assessment, testing, and consumer deployment |
| Runtime/operations | Canaries, health, rollbacks, disabling, and cleanup |
| IAM/secret owner | Revoking/rotating credentials and grants |
| Integration/vendor owner | OAuth/webhook migrations, vendor notices, and offboarding |
| Incident commander | Emergency decisions, scope, and communications |
| Audit/compliance | Evidence retention, traceability, and policy conformance |

### Ownership Rules

- Every component has an accountable maintainer/team.
- Every deployment/service has a remediation owner.
- Shared dependencies/base images have platform owners coordinating consumers.
- When owners disappear, the catalog flags orphan status and escalates.
- Ownership handovers update support contacts, approval roles, and inventories.

## 32. Developer Experience: Update Notices Must Be Actionable

IDPs should never show just "version outdated." Developers need to know why to update, which deadline applies, and what supported actions exist.

### Notification Contents

- Current component/service/version/digest in use.
- Recommended release and verified fixed version/digest.
- Risk tier and why affected.
- Deadline/maintenance window.
- Compatibility/migration notes.
- Ready-to-run PR or migration action.
- Owner/support channel.
- Rollout status and evidence.
- Exception/mitigation path when genuinely needed.

### Self-Service Experiences

- Catalog surfaces supported/deprecated/EOL/blocked statuses.
- Dependency dashboards group findings by owner and service.
- One-click update PR generation with diffs and test results.
- Migration guides/codemods for template/API shifts.
- Per-environment operation statuses.
- Reason codes when updates block on compatibility or policy.
- Warnings ahead of exception expirations.
- Guided disable/revoke workflows with confirmations and proper auth.

**Good notifications cut coordination overhead for developers.** They never auto-escalate privileges or hide required reviews.

## 33. Metrics for Patching, Updates, and Deprecation

Avoid counting closed CVEs alone. Measure inventory accuracy, time to fixed deployments, and lingering affected consumers.

| Metric | Suggested Definition | Meaning |
| --- | --- | --- |
| Inventory coverage | % of runtimes/artifacts with component identity/digest and owner | Do we know what we run? |
| SBOM coverage/freshness | % of artifacts with digest-bound, current SBOMs | Do we have data to match advisories? |
| Time to triage | Validated advisory to risk/owner decision | Are detection and classification fast? |
| Time to mitigate | Verified advisory to reduced exposure | Is containment timely? |
| Time to fixed deployment | Advisory to observed fixed digest | Do patches reach runtime? |
| SLA compliance | % of remediations finished within risk-tier deadlines | Are backlogs under control? |
| Vulnerable runtime count | Running instances holding affected digests | Remaining exposure |
| Aged vulnerability backlog | Past-due findings by owner/risk | Accumulating risk debt |
| Patch adoption rate | % of consumers on fixed supported releases | Do updates reach consumers? |
| Rollout failure rate | % of update waves halted/rolled back | Compatibility/reliability signal |
| Rollback-to-vulnerable events | Reversions to affected digests | Security regressions |
| Exception age/expiry | Age and expiration compliance of exceptions | Is temporary risk turning permanent? |
| Deprecated consumer count | Consumers still running deprecated/EOL components | Migration progress |
| Revocation propagation lag | From revoke to every enforcement point | Containment speed |
| Orphan component count | Components lacking owners/support | Who handles alerts? |
| Developer remediation effort | Time/steps to update consumers | Do golden paths reduce toil? |

### Reading Metrics in Context

- Rising vulnerability counts may reflect better inventory, not worse posture.
- Short time-to-close from closing tickets at PR merge while runtime lags is a bad metric.
- High patch adoption using unverified digests remains insufficient.
- Frequent exceptions can reflect compatibility debt or unrealistic SLAs.
- High rollback rates can point to missing tests, unrepresentative canaries, or poor update quality.
- Never use metrics to blame individuals; use them to improve capabilities, ownership, and workflows.

## 34. Runbooks for New Advisories

### Upon Receiving an Advisory

1. Create/update the canonical advisory record.
2. Match PURLs/package identities and affected ranges.
3. Locate SBOMs, digests, images, plugins, and runtime consumers.
4. Verify fixed versions, workarounds, and vendor statements.
5. Evaluate active exploitation, exposure, privileges, and data impact.
6. Assign risk tier, owner, and deadline.
7. Open remediation operations/PRs or incidents.
8. Track mitigations and fixed deployments.
9. Re-scan/reconcile inventories.
10. Close only on sufficient evidence; keep unknown/partial when unverified consumers remain.

### Upon Discovering a Compromise

1. Block involved publishers/artifacts/install paths.
2. Isolate runtimes/disable activations per incident decision.
3. Revoke signers/trust/credentials/grants as needed.
4. Locate all artifacts/installations derived from that trust chain.
5. Preserve evidence and audits.
6. Identify resource/data side effects.
7. Rebuild from clean sources/toolchains or swap components.
8. Roll out fixed replacements and verify.
9. Handle generated repo/template consumers and lingering tokens.
10. Conduct post-incident review and add tests/policies.

## 35. Scenario A: CVE in a Transitive Dependency of a Production Plugin

**Context:** `catalog-enricher` runs in production IDP. A scanner reports a CVE in a parser dependency. The plugin ingests catalog metadata from many repos, holds entity write rights, and runs inside a worker.

### Investigation

- Does the SBOM subject match the running plugin digest?
- Is the dependency direct or transitive? Which exact version runs?
- Do external inputs reach the parsing code path?
- Does the plugin serve all tenants or one scope?
- Are there fixed releases and compatibility notes?
- Can the parser feature be disabled or sources temporarily restricted?

### Remediation Path

1. Verify advisory and affected range.
2. Query all installations/digests/consumers.
3. Prioritize by input exposure and catalog write privileges.
4. Open an update PR bumping parent dependency/lockfile.
5. Rebuild plugin, scan final bundle, emit new SBOM.
6. Run malformed-input regression, contract, and permission tests.
7. Canary in staging with representative data.
8. Roll out to production in waves.
9. Verify observed digests and parser error telemetry.
10. Close advisory only when zero affected runtimes remain or valid exceptions are approved.

Absent a fixed release, restrict input sources or disable the parser feature while proving mitigation blocks the exploit path and setting an expiry.

## 36. Scenario B: EOL Base Image Still Used by Many Services

**Context:** the platform runtime base image reached end-of-support. Several services still pin old digests due to native libraries and legacy toolchains.

### Challenges

- Updating base image tags does not replace deployed service images.
- Some services lack active owners.
- Native dependencies may break on newer OSes.
- Old OS packages cannot be patched indefinitely once vendors stop security fixes.

### Plan

1. Inventory base image digests and all derived images.
2. Group consumers by runtime/native dependencies.
3. Announce EOS/EOL timelines and owners.
4. Build replacement base images; test toolchains/native ABIs.
5. Open migration PRs for actively managed services.
6. Escalate orphan services to decide archive/disable/transfer ownership.
7. Roll out in waves checking startup/health/performance.
8. Verify new runtime digests.
9. Block new builds on the EOL base image and govern cache/registry refs per retention.
10. Remove the legacy base image only after consumer/inventory handling completes.

## 37. Scenario C: New Patch Fixes CVE Yet Demands Broader Privileges

**Context:** a new `deployment-inspector` release patches a CVE, yet its manifest adds `cluster.resources.write` and switches runtime from isolated worker to same-process.

### Assessment

- Patched code reduces CVE risk while privilege deltas widen blast radius.
- Runtime mode changes the trust boundary.
- Verify whether the new feature genuinely needs write permissions.
- Old approvals cannot authorize new permissions/runtimes.

### Remediation Path

1. Verify digest/provenance and the security fix.
2. Review source/dependency diffs.
3. Compute effective permission deltas.
4. Ask maintainers for justification; prefer splitting read-only capabilities from write actions.
5. Keep isolated runtimes unless same-process is strictly required.
6. Run security/compatibility tests and canaries.
7. If scope cannot shrink, require risk-tier review/approval.
8. If policy forbids it, block the upgrade and apply alternate mitigations.
9. Never leave vulnerable components indefinitely; escalate to build replacements.

## 38. Scenario D: Component Revoked After Installation

**Context:** a registry announces an action's publisher was compromised. Multiple pipelines invoked that action inside release workflows.

### Response

- Block the publisher/digest in registry admission and CI policies.
- Trace pipeline runs, repositories, and release artifacts descending from the action.
- Check whether the action could read secrets or write artifacts.
- Revoke potentially exposed tokens/credentials.
- Rebuild artifacts via verified workflows/actions.
- Review signatures/provenance of affected releases.
- Locate deployed artifacts and services.
- Never roll back to artifacts signed along the compromised trust chain.
- Disable the action across all workflows/runner pools.
- Preserve evidence, incident timelines, and owners.
- Notify consumers with verified scopes and concrete next steps.

When complete consumer discovery fails, document the coverage gap and keep tracing; never declare safety simply because the registry blocked new downloads.

## 39. Acceptance Tests for Update and Deprecation Lifecycles

| Scenario | Expected Outcome |
| --- | --- |
| Duplicate advisory aliases across feeds | Merged record preserving sources/timestamps/history |
| SBOM mismatches runtime digest | Marked UNKNOWN; remediation stays open |
| Affected package exists only in build tools | Scoped accurately to build exposure |
| Transitive dependency fixed in parent release | Lockfile updated and final artifact rebuilt |
| Base image tag updated | Derived images located and rolled out separately |
| Plugin permission delta expands | Fresh review required; old approvals never reused |
| Incompatible plugin API | Canary halts and migration requested |
| New template released | Old generated repositories remain inventoried |
| CI action revoked | Admission/runners block and trace pipeline consumers |
| Signer compromised | Trust policy revokes and traces all related artifacts |
| Active exploitation | Emergency containment overrides normal cadence |
| No fixed release yet | Evidence-backed mitigation with owner and expiry |
| Update bot opens PR | Never auto-bypasses approvals or deploys to production |
| PR merged | Remediation stays open until runtime updates |
| Canary error threshold exceeded | Rollout halts and logs operation record |
| Rollback to vulnerable digest | Blocked by policy or requires incident exception if allowed |
| Irreversible schema migration | Forward-fix/restore plan reviewed prior to rollout |
| Exception expires | Reassessed/blocked/escalated; never auto-renewed |
| Component deprecated | Catalog warns and surfaces migration path |
| Component EOL | New installs blocked; existing consumers get deadlines |
| Component revoked | Grants/tokens revoked; runtimes isolated/disabled |
| Plugin disabled | Processes, grants, and side effects verified |
| Package removed | Historical inventory/audit retained |
| Consumer lacks owner | Escalated as orphan, never silently skipped |
| Runtime agent offline | Marked stale/unknown instead of assumed patched |
| Multi-arch image updated | Child manifests/runtime platforms verified |
| Staging exception used for production | Scope check rejects |
| Policy update causes false denies | Shadowed/canaried and rolled back per policy |
| Fixed digest deployed | Confirmed by runtime inventory and health evidence |
| Some consumers unobserved | Risk item stays partial/unknown, never fully closed |

### Given–When–Then

**Given** a new advisory matches a dependency in a production plugin, **when** the inventory query runs, **then** the system returns artifact digests, installations, environments, owners, and observation timestamps for triage.

**Given** a bot opens a dependency bump PR, **when** CI finishes, **then** fresh evidence binds to the final digest; the risk item remains open until the fixed digest deploys and verifies.

**Given** a plugin update expands permissions and alters runtime mode, **when** an upgrade is proposed, **then** permission deltas and trust-boundary changes trigger policy-mandated review/approval.

**Given** an EOL base image still used by a service at an older digest, **when** the deprecation deadline arrives, **then** the service owner enters remediation/exception workflows; the old image is never treated as updated solely because a new tag exists.

**Given** a signer is compromised, **when** trust roots revoke, **then** admission and runtime enforcement block related artifacts while inventory locates affected installations/releases.

**Given** a canary rollback targets an older version affected by an active advisory, **when** rollback is requested, **then** policy denies it or requires a scoped, audited emergency decision.

**Given** an exception expires, **when** lifecycle re-evaluation runs, **then** the component is blocked/mitigated or re-reviewed rather than silently continuing on the expired exception.

## 40. Checklist for Managing Updates and Deprecation

- [ ] Component inventories span sources, SBOMs, registries, templates, plugins, runners, and runtimes.
- [ ] Every record includes immutable digest, publisher, owner, and observed timestamp.
- [ ] Lineage links dependencies/templates/base images to artifacts, installations, and consumers.
- [ ] SBOMs record subject digest, tool/version, generation time, and coverage.
- [ ] Advisories are normalized, deduplicated, and preserve revision history.
- [ ] Affected/reachable/exploitable/exposed states are kept distinct.
- [ ] Risk tiers weigh exploitability, exposure, privileges, data, and blast radius.
- [ ] Overrides exist for active exploitation, malware, and signer compromise.
- [ ] SLAs separate triage, mitigation, fixed release, and fixed deployment.
- [ ] Decisions distinguish patch, upgrade, mitigate, replace, disable, and revoke.
- [ ] Updates pin digests and verify publishers/provenance/signatures.
- [ ] Lockfiles and final artifacts are verified post-rebuild.
- [ ] Base image updates locate derived images and runtime consumers.
- [ ] Plugin/template/action updates trace installations and generated repositories.
- [ ] IaC/provider/policy updates have plans, permission diffs, and proper approvals.
- [ ] Bots create proposals/PRs only; they never bypass policies.
- [ ] Compatibility, migration, and security regression tests run prior to rollout.
- [ ] Database migrations maintain backup/restore, expand-contract, and forward-fix plans.
- [ ] Canaries/waves enforce health thresholds, stop conditions, and on-call owners.
- [ ] Rollbacks check the security posture of target digests.
- [ ] Desired digests reconcile against observed runtime digests.
- [ ] Deprecation/EOS/EOL carry timelines, owners, replacements, and migration guides.
- [ ] New installs block on schedule per lifecycle policies.
- [ ] Disable/revoke/remove carry distinct semantics and audits.
- [ ] Revocations enforce across registries, admission, runtimes, runners, and brokers.
- [ ] Emergency paths include containment, rebuild evidence, and incident owners.
- [ ] Mitigations carry tests, owners, expirations, and residual risks.
- [ ] Exceptions have narrow scopes, reviewers, expirations, and re-evaluation.
- [ ] Remediations close only after fixed digests deploy and verify.
- [ ] Unknown/offline/orphan consumers stay marked partial/unknown.
- [ ] Inventory and audits retain history after component removal.
- [ ] Runbooks exist for advisories, compromises, EOL, and rollbacks.
- [ ] Metrics track inventory coverage, time-to-fixed-deployment, backlogs, and revocation lag.
- [ ] Developers receive migration PRs, reason codes, deadlines, and support paths.

## 41. Conclusion

**Managing updates, patches, and deprecation of risky components** is a continuous lifecycle inside an Internal Developer Platform. A component verified cleanly at release can turn vulnerable through new advisories, dependency compromises, end-of-support, permission shifts, or trust-root revocations. Consequently, an IDP must track which components run where, for whom, and at which exact digests, linking advisories cleanly to artifacts and consumers.

For **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, remediation runs from triage to **fixed artifacts actually deployed and observed**. Update bots, lockfiles, SBOMs, provenance, compatibility tests, canaries, rollout waves, and audits form a verifiable workflow. Deprecation/EOL requires timelines and migration paths; disable/revoke/remove need clear semantics; rollbacks must verify the security posture of prior builds; exceptions need scopes, owners, and expirations.

When inventory and ownership are solid, developers receive update PRs, see deadlines, execute migrations, and track rollouts inside their golden paths. Platform teams can contain compromises rapidly, avoid rolling back to untrusted releases, and prove remediation through observed digests. **Controlled updates, planned retirements, and enforceable revocations** let IDPs sustain both self-service velocity and supply chain trust.
