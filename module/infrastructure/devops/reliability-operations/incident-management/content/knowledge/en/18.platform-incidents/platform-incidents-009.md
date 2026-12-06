# Handling Incidents When CI/CD Platforms or Management Systems Are Also Affected

## Learning Objectives

After completing this lesson, learners will be able to:

- Identify CI/CD, Git hosting, artifact registries, runners, secret managers, IaC state, change management, CMDB, observability, and incident tooling as critical operational dependencies.
- Distinguish incidents that break management/deployment capability from incidents that directly break production services; evaluate both impacts separately along with their interactions.
- Map dependencies from source code through artifacts, approvals, deployments, and runtime; pinpoint failure domains, shared dependencies, and bootstrap points.
- Organize Incident Command when chat, paging, ticketing, Git, dashboards, or pipelines themselves are down; maintain fallback channels and a single source of truth.
- Enforce scoped deployment freezes, protect stable production workloads, halt risky rollouts, and resolve deployments stuck in unknown states.
- Select controlled emergency change paths when CI/CD is unavailable while preserving approvals, identity, audits, artifact integrity, segregation of duties, and rollback.
- Separate pipeline availability outages from signs of supply-chain compromise, runner compromise, credential exposure, or artifact tampering.
- Recover CI/CD in a safe order: identity, source, runners, dependencies, artifacts, policies, approvals, deployments, and observability.
- Verify deployments via artifact digests/provenance, runtime state, and business transactions; avoid blind rebuilds or retries when state is unclear.
- Create runbooks, drills, communications, and blameless postmortems to strengthen response when management platforms themselves fail.

This lesson belongs to the **Platform Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capability from **detection, impact triage, Incident Command, investigation, mitigation, and recovery verification** through **emergency communications, blameless postmortems, runbook improvements, and response drills**. CI/CD and management systems are often treated as auxiliary tools, yet they form part of core operational capability: if Git, pipelines, artifacts, secrets, approvals, or paging fail together, teams can lose the ability to safely alter production even while live services still serve traffic.

> **Principle:** A green pipeline does not prove production is healthy; a red pipeline does not prove production is having an outage. When CI/CD or management systems fail, answer three separate questions: **how are user-facing services behaving, what ability remains to control/recover production, and is the software supply chain still trustworthy?** Use emergency paths only with clear authority, evidence, an assigned executor, auditing, and explicit stop criteria.

## 1. Incident Scope for CI/CD Platforms and Management Systems

### 1.1. CI/CD Is a Chain of Capabilities

CI/CD is more than a single pipeline. A deployment path typically depends on:

- Source control and Git hosting.
- Pull requests, branch protection, code reviews, and approvals.
- CI orchestration, schedulers, and pipeline metadata.
- Build runners, agents, ephemeral workers, and container runtimes.
- Dependency proxies, package managers, and external registries.
- Artifact registries, image registries, package repositories, and storage.
- Signing services, key management, provenance, and attestation.
- Secret managers, workload identities, OIDC federation, and credentials.
- Deployment controllers, GitOps reconcilers, release managers, and feature flags.
- Infrastructure as Code (IaC), state backends, locks, and provider APIs.
- Change management, ticketing, CMDB, and audit records.
- Monitoring, alerting, paging, chat, incident bridges, and documentation.

Breaking one link can block releases without hurting live requests. Conversely, a compromised credential or artifact can keep pipelines green while producing untrustworthy deployments.

### 1.2. Management Systems Extend Beyond CI/CD

Management systems may include:

- Cloud management consoles/APIs.
- Kubernetes control planes and cluster management.
- Identity providers, SSO, MFA, directories, and privileged access.
- DNS, global traffic managers, and certificate management.
- Secrets/KMS/PKI.
- CMDB, service catalogs, inventories, and access-request tools.
- Change approvals, incident management, ticketing, and knowledge bases.
- Observability control planes and alert routing.

Never lump all of these into "CI/CD is down." Specify **the exact service, lost capability, failure domain, and fallback availability**.

### 1.3. Initial Classification Questions

| Question | Examples |
| --- | --- |
| Can builds run? | Runners fail to fetch source or dependencies |
| Are artifacts trustworthy? | Image digests changed, signing service broken |
| Can changes be approved/released? | PR approvals or change system unreachable |
| Can we deploy? | GitOps controllers or deployment APIs failing |
| Can we observe production? | Dashboards/paging disrupted |
| Is production serving? | Synthetics and user SLIs remain healthy or degrading? |
| Can the management platform recover? | Bootstrap paths, identity, secrets, and backups usable? |
| Are there signs of compromise? | Strange runner behavior, leaked credentials, unverified artifacts |

## 2. Separating Management-Plane Impact from Production Impact

### 2.1. Management Plane Fails While Production Data Plane Serves

Examples:

- Git hosting unreachable while existing workloads keep serving requests.
- CI scheduler broken, unable to trigger builds; production services unchanged.
- Artifact registry down, cached images on nodes keep running.
- Change management/SSO down, operators cannot request access or approve changes.
- GitOps control plane disconnected; workloads keep running last reconciled config.
- Dashboards/paging down while services may be healthy or silently failing without visibility.

This is an **operability/recovery capability** incident. Severity depends on service criticality, outage duration, headroom, release schedules, security exposure, and ability to respond to a parallel production incident.

### 2.2. Management Plane Healthy While Production Fails

Examples:

- Pipeline deploys cleanly yet the app returns 5xx.
- GitOps reconciler works yet new manifests crash-loop.
- Kubernetes API and deployment controllers are healthy yet DB/network data paths fail.
- Change ticket approved yet the rollout exhausts capacity.
- Control dashboards stay green while business transactions fail.

A healthy control plane never lessens customer impact. Coordinate the incident by service impact.

### 2.3. Both Management Plane and Production Fail Together

Examples:

- Shared IAM/SSO failure blocks operators from logging in and workloads from refreshing tokens.
- DNS or network backbone fault breaks both Git/registries and public services.
- KMS/PKI fault blocks pipelines from fetching keys and workloads from decrypting secrets.
- Regional outage hits management APIs, runner fleets, artifact storage, and production workloads together.
- Supply-chain compromise corrupts pipelines, signing identities, and deployed workloads simultaneously.

When both layers fail together, locate shared dependencies using independent telemetry. Never assume the management plane caused the production outage solely because timestamps coincide.

### 2.4. Classification Matrix

| Production Service | CI/CD / Management | Initial Assessment |
| --- | --- | --- |
| Healthy | Healthy | Normal |
| Healthy | Failing | Degraded operability; assess recovery risk and release dependencies |
| Failing | Healthy | User-facing incident; use trustworthy management plane to mitigate |
| Failing | Failing | Compound incident; IC, backup channels, and independent observation |
| Unknown | Observability failing | Mark unknown/unobservable; never declare healthy |

## 3. Failure Types to Distinguish

### 3.1. Availability Outage

Platform unreachable or unable to execute functions:

- Git clone/fetch/push or PR API timeouts.
- Pipelines fail to schedule or queues pile up.
- Runners fail to register/claim jobs.
- Registry pulls/pushes fail.
- Secret manager fails to serve secrets.
- Deployment controllers fail to reconcile.
- Tickets/approvals/pages fail to deliver or ACK.

### 3.2. Performance Degradation

Systems still operate yet run slowly or erratically:

- Build queues and wait times grow.
- Dependency proxies lag, time out, or rate-limit.
- Artifact upload/download latency spikes.
- Approvals or API responses lag.
- GitOps reconciliation lag grows.
- Runner saturation and job retries rise.

### 3.3. Integrity Failure

Systems report success while contents/state are wrong:

- Artifact digests mismatch.
- Pipelines pull wrong dependency versions.
- IaC state becomes stale or locks misrepresent running operations.
- Deployments target wrong cluster/account/region.
- Approval metadata mismatches deployed commit/artifact.
- GitOps source revision differs from operator expectations.

### 3.4. Security Compromise

Loss of trustworthiness:

- Unauthorized runner access or unexpected code execution.
- Leaked CI tokens, deploy keys, cloud credentials, or signing keys.
- Pipeline definitions tampered with to inject malicious steps.
- Artifacts/images swapped or invalid provenance.
- Compromised dependencies/packages.
- Protected branches, approvals, or audit logs bypassed.
- Self-hosted runners sharing workspaces/caches across untrusted boundaries.

### 3.5. Management/Operational Lockout

Operations lose access or approval pathways:

- SSO/MFA/identity provider outage.
- Privileged access management fails to issue sessions.
- Change approvals or ticketing unreachable.
- Cloud consoles/APIs or Kubernetes control planes down.
- Incident bridges/chat/paging down.
- Runbooks and service catalogs live solely inside the broken system.

Availability outages, integrity failures, and compromises demand distinct responses. When integrity/security flags appear, never use availability "quick recovery" shortcuts that skip trust verification.

## 4. Supply-Chain Map from Source to Production

~~~mermaid
flowchart LR
    S["Source repository"] --> R["Review and approval"]
    R --> C["CI orchestration"]
    C --> W["Build runner"]
    W --> D["Dependencies"]
    D --> A["Artifact / image registry"]
    A --> G["Signing and provenance"]
    G --> P["Policy and release approval"]
    P --> CD["CD / GitOps controller"]
    CD --> T["Target infrastructure"]
    T --> X["Production workload"]
    X --> O["Observability and feedback"]
~~~

### 4.1. Trust Boundaries

- Developer workstation → source repository.
- Repository → CI orchestration.
- CI control plane → runners.
- Runners → dependency/package sources.
- Runners → artifact registries.
- Signing identity → artifacts/provenance.
- Release approvals → deployment controllers.
- Deployment controllers → cloud/Kubernetes targets.
- Workloads → runtime secrets/identities.
- Production → telemetry/paging.

Each boundary needs explicit identity, privileges, credential lifetimes, audits, network paths, and owners. A green pipeline run does not prove every boundary stayed secure.

### 4.2. Required Dependency Map

| Component | Function | Owner | Failure Domain | Verified Fallback? |
| --- | --- | --- | --- | --- |
| Git hosting | Source and reviews | SCM team | SaaS/region/tenant | ... |
| CI scheduler | Job orchestration | DevOps | ... | ... |
| Runner fleet | Builds/tests | Platform | ... | ... |
| Dependency proxy | Package fetching | Platform/Security | ... | ... |
| Artifact registry | Immutable artifact store | Platform | ... | ... |
| Signing service | Sign/attest | Security | ... | ... |
| Secret manager | Credentials | Security/Platform | ... | ... |
| CD/GitOps | Deploy/reconcile | Platform | ... | ... |
| IaC state | Infra ownership | Infra | ... | ... |
| Change system | Approvals/audits | Change owner | ... | ... |
| Paging/bridge | Incident coordination | SRE/IT | ... | ... |

Never mark fallback as "available" unless tested in isolated drills or evidenced tabletops.

## 5. Assessing Impact by Service and Operability

### 5.1. Customer Impact

Measure via:

- User-facing SLIs/SLOs: success rate, latency, availability.
- Critical business journeys and transactions.
- Affected tenants, regions, products, customer cohorts.
- Error budget burn and outage duration.
- Data, integrity, privacy, or security impact.

### 5.2. Operational Risk

Evaluate:

- Can current deployments still be rolled back?
- Can security fixes or critical hotfixes deploy?
- Can production scale/repair if another node/zone fails?
- Can cloud/Kubernetes/DBs be accessed via approved support paths?
- Can secrets/certificates rotate if needed?
- Can responders detect and be paged for a new production incident?
- Can artifacts be reproduced from trusted source?
- Do verified pre-built artifacts exist for urgent releases?

### 5.3. Business Timing

CI/CD outage impact shifts with timing:

- Normal hours with stable production.
- During scheduled releases/launches.
- Mid-production Sev1 needing a hotfix.
- Mid-security incident needing credential rotation or mitigations.
- When certificates/secrets near expiration.
- Around compliance windows, financial closes, or regulatory deadlines.

Do not inflate severity solely over long pipeline queues when no business/recovery risk exists. Equally, never downplay severity when unable to ship mandatory security patches before deadlines.

## 6. Deployment Freezes and Protecting Production

### 6.1. When to Freeze?

Consider freezing when:

- Source revisions, artifacts, or approvals cannot be verified.
- Deployment controllers sit in unknown states.
- Runners/signing/registries show signs of compromise.
- Change approvals/audits are down without an approved emergency path.
- Production is stable yet deployment platforms risk unguarded mutations.
- An active rollout is causing errors and blast radius must be capped.

Freezes carry explicit scope: one service, environment, region, pipeline, artifact type, or all production. The IC coordinates with release/change authority to set scope and expiration/review times.

### 6.2. Freezing Does Not Mean Ignoring Incident Response

During a freeze, still support:

- Rollbacks or mitigations if a current deployment causes an outage.
- Security responses for credential compromise.
- Certificate/secret rotations if risk requires.
- Emergency changes via approved channels.
- Critical data repairs under authority.
- Restoring observability and paging.

### 6.3. Recording Freezes Explicitly

A freeze record should capture:

- Incident/change ID and rationale.
- Explicit scope: service/environment/region/pipeline.
- Decision maker and approver.
- Start time and review/expiration checkpoint.
- Types of changes still permitted.
- Emergency path and who can grant exceptions.
- Freeze-lift criteria and post-lift checks.

Never leave freezes indefinite or let individual teams guess their boundaries.

## 7. Investigating Git Hosting and Source Control

### 7.1. Symptoms

- Git clone/fetch/push timeouts or HTTP 5xx.
- PR UI/APIs fail to load or record approvals.
- Webhooks to CI fail delivery.
- Branch protections or permission checks error.
- Audit logs lag or fail to open.
- Git provider reports SaaS/region/tenant issues.

### 7.2. Separating Client, Provider, and Identity

Check:

- Do distinct vantage points see the same failure?
- Do SSH and HTTPS behave differently?
- Are DNS, TLS, routes, and proxies healthy?
- Are SSO/tokens valid with proper scopes?
- Does provider status show an incident matching exact service/region?
- Are webhook delivery/retry queues backed up?
- Is the Git repository in read-only mode or suffering replication lag?

Never share personal access tokens, SSH private keys, or cookies in tickets/chats.

### 7.3. Evidence to Save

- Repository/project and operation type.
- UTC timestamp, client region/network.
- HTTP/SSH status/error class, request/correlation IDs.
- Provider status and webhook delivery states.
- Relevant commit SHA and branch/ref.
- Approval/audit states if readable.
- Impacted pipelines/releases.

Never switch source arbitrarily to an unmanaged mirror just because the main Git provider is down. Mirrors must enforce verified access control, provenance, and freshness.

## 8. Investigating CI Orchestration and Runner Fleets

### 8.1. CI Scheduler/Orchestrator

Inspect:

- Pipeline queue depth and oldest job age.
- Job scheduling/dispatch failures.
- Runner registrations and heartbeats.
- Concurrency quotas, rate limits, and org/project limits.
- Webhook deliveries, retries, and duplicate triggers.
- Pipeline definitions/versions and policy evaluations.
- Orchestrator database/metadata health.

### 8.2. Runners

Runners may be SaaS-hosted, self-hosted, ephemeral, or long-lived. Check:

- Runner health, version, capacity, and registration.
- Connectivity to source, dependency proxies, artifact registries, and secrets.
- Disk/workspace/cache saturation.
- Images/base images and runtimes.
- Job permissions, isolation, and trust levels.
- Job timeout/retry and cancellation behavior.
- Runner lifecycle: could a job still be running despite UI timeouts?

### 8.3. Runner Security

If compromise is suspected:

- Stop dispatching new jobs to suspected runners/cohorts per procedure.
- Isolate runners using Security/Platform-approved methods.
- Preserve logs, instance metadata, and job IDs as evidence.
- Identify every credential reachable by those runners.
- Revoke/rotate tokens by scope and dependency order.
- Inspect artifacts, caches, and workspaces for tampering.
- Never reuse suspected images/caches for new builds.

Never destroy compromised runners immediately if forensic evidence must be preserved. Isolation and preservation follow incident/security authority.

## 9. Dependencies and Package Registries

### 9.1. Availability vs. Integrity

Broken registries/proxies fail builds from missing packages. Yet stale caches or mirrors can also serve wrong packages or unexpected versions.

Distinguish:

- Registry unreachable.
- Authentication/rate-limits/quotas.
- Missing/yanked packages.
- Stale metadata.
- Digest/checksum mismatches.
- Dependency confusion or namespace collisions.
- Compromised or swapped packages.
- Lockfiles missing pinned versions/digests.

### 9.2. Safe Mitigations

- Use managed, verified dependency proxies/mirrors.
- Honor committed lockfiles and checksums.
- Never disable checksum/signature verification just to pass builds.
- Never pull packages from personal repos or random URLs.
- Never bulk-upgrade dependencies mid-incident solely to bypass registry errors.
- If using offline caches, verify digests, provenance, and cache origin.
- Log exact package versions used and build scope.

### 9.3. Build Reproducibility

Reproducible builds require pinned source revisions, toolchains, dependency versions, build configs, and deterministic environments. When main pipelines break, laptop or ad-hoc runner builds may differ in environment, lack provenance, or embed local secrets. Use alternate builders only under approved procedures with equivalent isolation and evidence.

## 10. Artifact and Image Registries

### 10.1. Failure Types

- Push/pull timeouts or 5xx.
- Quotas/storage full.
- Expired tokens/credentials.
- Unreachable manifests/indexes.
- Image tags overwritten or pointing to wrong digests.
- Cross-region replication lag.
- Garbage collection deleting rollback artifacts.
- Registry control API down while data endpoints keep serving.
- Registry data path broken while admin portal stays green.

### 10.2. Tags vs. Digests

Tags are mutable; digests uniquely identify immutable content under registry semantics. During releases/rollbacks:

- Record image/package digests, not just tags.
- Verify digests against trusted sources.
- Confirm target regions can pull exact digests.
- Check signatures/attestations/provenance per policy.
- Retain known-good rollback artifacts inside retention windows.
- Never rebuild merely to recreate a tag if the original artifact remains verifiable.

### 10.3. Artifact Replication

Artifacts may replicate cross-region. Check:

- Replication state and lag.
- Matching source/target digests.
- Preserved signatures/attestations.
- Access policies and pull credentials.
- Retention/lifecycle rules.
- Exact registry endpoints used by runners/runtimes.

Never route traffic to new workloads if target regions only show matching tags without verified digests.

## 11. Signing, Provenance, and Software Supply Chain

### 11.1. Required Evidence

Depending on platform, verify:

- Source commit SHA and protected branch state.
- Build run ID, builder identity, and runner provenance.
- Artifact digest.
- Signatures and certificate/key identities.
- Attestations covering build inputs, toolchains, and workflows.
- SBOMs and vulnerability/policy scan results.
- Approvals bound to the exact artifact digest.
- Deployment records bound to exact target/environment.

### 11.2. Signing Service Outage

When signing fails:

- Never disable signature verification to push releases through.
- Check whether valid pre-signed/attested artifacts already exist.
- Inspect signing keys/HSM/KMS status and rotations.
- Use offline/backup signing paths only under strict policy, custody, dual control, and auditing.
- Without a trusted signing path, freeze affected releases and evaluate degraded modes.

### 11.3. Signs of Compromise

- Verification failures or abnormal issuers.
- Provenance mismatching expected builders/workflows.
- Artifact digests changing outside release records.
- Workflow files altered without approvals.
- Runners spawning abnormal network/process activity.
- Keys/signing identities used from unusual locations or times.
- SBOM/dependencies diverging from approved builds.

When compromise is suspected, treat as a security incident. Restoring availability is insufficient; restore trust chains and identify every affected artifact/workload.

## 12. Secret Managers, Identity, and Credentials

### 12.1. Failure Modes

- SSO/IdP/MFA outages locking out operators.
- Broken OIDC federation between CI and clouds.
- Secret managers unreachable or throttled.
- Expired runner credentials.
- Misconfigured workload identity mappings.
- KMS key access/unwrap failures.
- Token rotations failing to reach runners/deployment controllers.
- Suspicious edits to audit/access policies.

### 12.2. Principles

- Never store long-lived credentials in repositories, build logs, or artifacts.
- Prefer short-lived tokens and workload identities.
- Scope credentials by repo/project/environment.
- Separate build identities, deploy identities, and production runtime identities.
- Maintain revoke/rotate plans and inventory owners.
- Never treat personal accounts as default production fallbacks.
- Guard, inventory, audit, and test break-glass credentials per policy.

### 12.3. When Credentials May Be Exposed

- Engage Security/IAM authorities.
- Pinpoint which tokens/keys, scopes, timeframes, and runners/jobs accessed them.
- Revoke/rotate in dependency order to avoid locking out the whole platform.
- Inspect audit logs and API usage.
- Verify old credentials are actually rejected.
- Inspect deployments, artifacts, and workloads that may have consumed exposed credentials.
- Never stop at scrubbing logs—copies may exist elsewhere.

## 13. GitOps and Deployment Controllers

### 13.1. GitOps Control Plane

GitOps controllers watch source repositories and reconcile desired state into clusters. When controllers or sources fail:

- Existing workloads keep running.
- New manifests cannot apply.
- Drift can grow.
- Secret/config/certificate rotations may stall.
- Controllers may keep retrying and build backlogs.
- Some controllers may auto-prune or apply the moment links return.

### 13.2. Checks

- Source revisions/commit SHAs.
- Controller health, reconcile status, and queues.
- Last applied revision vs desired revision.
- Sync errors, diffs, drift, and prune status.
- Target cluster/context/namespace.
- Admission/policy statuses.
- Artifact/image digests in manifests.
- Whether deployments are active or timed out.

### 13.3. When Controllers Return

Never flip on broad auto-reconciliation immediately when APIs turn green. First:

1. Compare desired state against live state.
2. Review emergency changes applied during the outage.
3. Confirm sources of truth and owners for every resource.
4. Inspect diff/prune plans.
5. Run canary or narrow-scope reconciles.
6. Monitor SLIs and audits.
7. Expand only once zero unexpected drift appears.

## 14. Infrastructure as Code and State Management

### 14.1. State Backend Outage

IaC state tracks resource ownership, dependencies, and metadata. If state backends or lock services fail:

- Never run concurrent applies.
- Never delete locks or force-unlock without verifying prior runs stopped.
- Never initialize blank state and bulk-import without a recovery plan.
- Check backups/versioning and state lineage/serials per tool.
- Check whether provider calls succeeded despite client timeouts.

### 14.2. Drift and Emergency Changes

When emergency infra changes bypass IaC:

- Log change IDs, operators, resource IDs, and timestamps.
- Capture actual live state via approved methods.
- Never run auto-apply "to sync" before updating sources of truth.
- Plan reviewed import/reconcile steps.
- Inspect plans carefully before applying.
- Protect state backups and lock semantics.

### 14.3. Provider API Timeouts

Client timeouts do not prove resource creation/updates failed. Inspect operation IDs, audit logs, and live resource states before retrying to prevent duplicate resources or repeated changes.

## 15. Change Management, Approvals, and Auditing

### 15.1. Change System Outage

When ticketing/change approvals are unreachable:

- Check for an independent emergency change procedure.
- Log requester, approver, executor, and observer.
- Record scope, rationale, risks, rollback, and timestamps.
- Store evidence in organization-approved fallback locations.
- Backfill tickets/audits per policy once tools return.

Never forge approvals or write retroactive records pretending pre-approval existed. Keep decision timestamps distinct from backfill timestamps.

### 15.2. Segregation of Duties

Whenever feasible, separate:

- Change requester.
- Approver.
- Executor.
- Verifier.

Small incidents may require combining roles; exceptions need authority approval, tight scope, and post-incident auditing. Never let one person edit pipelines, sign artifacts, self-approve, and deploy without compensating controls.

### 15.3. Minimum Audit Record

- Incident/change ID.
- Requester, approver, operator, observer.
- Source commit, artifact digest, provenance.
- Target account/cluster/region/environment.
- Timestamp and timezone.
- Commands/actions or deployment IDs.
- Outcomes, before/after SLIs, and rollback.
- Approved exceptions and risk acceptors.

## 16. Incident Command When Management Tools Also Fail

### 16.1. Roles

| Role | Responsibilities |
| --- | --- |
| **Incident Commander (IC)** | Severity, role assignment, decision log, cadence, and escalation |
| **Technical lead** | Failure model, hypotheses, and mitigation options |
| **Production service owner** | Customer impact, runtime health, degraded modes |
| **CI/CD platform lead** | Git, schedulers, runners, registries, CD/GitOps |
| **Infrastructure lead** | Cloud/Kubernetes/networking/IaC and access |
| **Security/Supply-chain lead** | Credentials, runners, signing, provenance, and compromises |
| **Data/Database lead** | Data integrity, state backends, queues, and transactions |
| **Change authority** | Emergency changes, freezes, and exceptions |
| **Communications lead** | Stakeholder/customer updates |
| **Scribe** | Timeline, evidence, approvals, and open risks |
| **Provider liaison** | SaaS/cloud status, support tickets, and escalation |

### 16.2. Independent Coordination Channels

Pre-stage:

- Incident bridges independent of primary Git/SSO/clusters where possible.
- Backup paging with primary, secondary, and no-ACK escalation.
- Securely managed contact trees accessible when SSO fails.
- Minimal runbooks mirrored in properly secured backup repositories.
- Status update channels and customer communication paths.
- Copies of dependency maps, emergency change policies, and recovery contacts.

Never embed passwords, private keys, or break-glass secrets inside unprotected runbook copies.

### 16.3. Maintaining a Single Source of Truth

If ticketing/chat/dashboards fail, the scribe maintains the decision log in an organization-approved backup channel. Every entry records timestamp, timezone, source, confidence, and owner. When tools recover, migrate records into primary systems per policy.

## 17. Severity Triage

| Condition | Impact / Risk | Suggested Response |
| --- | --- | --- |
| Staging CI broken, production independent | Reduced developer velocity | Functional owner and ticket |
| Production pipeline down, service healthy, verified rollback artifact exists | Reduced recovery capability | Incident per policy, assess release risk |
| CI/CD fails during a production Sev1 | Cannot ship hotfixes/mitigations | Open CI/CD workstream inside main incident |
| Suspected Git/registry/signing compromise | Software supply chain untrusted | Security incident, freeze related releases |
| Widespread change-approval/paging/SSO outage | Governance and response impaired | IC, backup channels, and emergency authority |
| Pipeline deploys wrong artifact causing outage | Direct customer impact | Service incident + supply-chain/deploy investigation |
| IaC state broken, unclear resource ownership | Infrastructure mutation hazard | Freeze applies, assign state recovery owner |
| Leaked credentials or unauthorized deploy key use | Security/data risk | Security escalation and revoke/rotate plan |

Base severity on customer impact, security impact, recovery risk, blast radius, and policy—never solely on pipeline downtime duration.

## 18. Initial Triage Workflow

### 18.1. Phase A — Verify Production

1. Measure user-facing SLIs/synthetics from outside the failure domain.
2. Inspect applications, databases, queues, and critical dependencies.
3. Confirm which deployments/releases are currently running or recently changed.
4. Check for rollouts/operations stuck in unknown states.
5. Mark services explicitly healthy, degraded, or unknown.

### 18.2. Phase B — Verify Management Chain

1. Are Git source/reviews/approvals reachable?
2. Are CI schedulers and job queues working?
3. Do runners show heartbeats, capacity, and trust?
4. Are dependency/package registries available with valid integrity?
5. Do artifact registry pulls/pushes and digests match?
6. Are signing/provenance/policy checks verifying?
7. Are secrets/identity/KMS issuing credentials?
8. Are CD/GitOps/deployment APIs reconciling?
9. Are IaC state/locks and cloud APIs working?
10. Are change tools, audits, monitoring, and paging working?

### 18.3. Phase C — Classify Availability, Integrity, or Security

- If purely unreachable/timeout, verify provider/network/identity.
- If states or artifacts look wrong, freeze edits and check integrity.
- If credentials/runners/signing look anomalous, open Security workstream.
- If production is impacted, prioritize service-incident mitigation.
- If management fails while production stays healthy, protect live state and ready recovery paths.

## 19. Protecting Production While CI/CD Is Unavailable

### 19.1. Preserving Serving State

- Confirm live deployments from runtime state rather than pipeline dashboards.
- Record artifact digests, release IDs, source revisions, and config versions.
- Pause automated rollouts if controller state is untrustworthy.
- Inspect autoscalers, GitOps reconciliation, and background jobs.
- Never restart/redeploy solely to test whether pipelines recovered.
- Keep monitoring and paging independent.

### 19.2. Rolling Back When Main Pipelines Are Unavailable

Prefer pre-staged, verified rollback paths:

- Known-good prior artifacts with verified digests and provenance.
- Versioned manifests/deployment descriptors.
- Independently accessible and approved platform rollback mechanisms.
- Backward-compatible database migrations or recovery plans.
- Feature flags with owners, audits, and stop conditions.
- Post-rollback synthetic/business validation.

If old artifacts cannot be verified, never deploy solely because of a `"stable"` tag. When rollback is unsafe, apply degraded modes or forward fixes under authority.

### 19.3. Deployments Stuck in Unknown States

When pipelines time out or UIs stop answering:

- Inspect deployment controller/cluster/runtime state.
- Check operation/run IDs and provider audits.
- Inspect actual running artifact digests on workloads.
- Check rollout statuses and live traffic.
- Never retry the same job/deploy before confirming whether the old run finished.
- Assign one operator to govern subsequent state.

## 20. Controlled Emergency Change Paths

### 20.1. When to Consider?

Use only when:

- Production impact or security risk demands action before primary pipelines can recover.
- Emergency change policy authority/approval is secured.
- Verified artifacts/source or tightly scoped actions exist.
- Designated operator, observer, and audit trail are active.
- Rollback/forward recovery and stop conditions exist.
- Blast radius and lower-risk alternatives have been weighed.

Never use emergency paths merely to hit routine feature release dates or bypass approvals out of convenience.

### 20.2. Minimum Controls

| Control | Requirement |
| --- | --- |
| Authority | Approved by incident/change authority |
| Identity | Named operator with valid permissions |
| Source | Identified commit/source revision |
| Artifact | Verified digest and provenance/signature where applicable |
| Review | Independent second-person review when feasible |
| Scope | Narrowest service/region/cohort meeting the goal |
| Execution | One operator, one observer, logged actions |
| Validation | Synthetics, business transactions, data, and security checks |
| Rollback | Artifact/manifest/flag or forward recovery |
| Audit | Protected temporary record backfilled per policy |

### 20.3. Manual Deployment Is Not Ad-Hoc Improvisation

Follow documented break-glass workflows if established. Otherwise, the IC requires authority to authorize exceptions while Security/Change owners define compensating controls. Never turn chat commands or personal laptop actions into standard production workflows.

### 20.4. What Not to Do

- Never disable branch protections, signature verification, admission policies, or MFA globally just "to get pipelines moving."
- Never use personal tokens or personal private keys for production deploys.
- Never build unreviewed code on unmanaged laptops and push directly to registries.
- Never pull artifacts from unverified URLs.
- Never edit live production resources directly without logging state/owner/changes.
- Never delete IaC locks or reset state before confirming prior runs stopped.
- Never copy-paste identical emergency commands across clusters/regions without verifying context.
- Never put secrets into shell history, chats, tickets, or build logs.

## 21. Alternate Builds/Releases and Reproducibility

### 21.1. When Build Services Are Unavailable

Evaluate in order:

1. Does a pre-built, signed, policy-accepted artifact exist?
2. Does it match the exact source revision/version and target environment?
3. Is it present in the target region's registry?
4. Do provenance/SBOM/signatures and digests check out?
5. Can a known-good artifact deploy for rollback?
6. If a new build is mandatory, does an isolated, managed backup builder exist?
7. Are dependencies, toolchains, and base images pinned/verified?

### 21.2. Avoid Blind Rebuilds

Rebuilding the exact same commit does not guarantee identical artifacts if dependencies/toolchains/base images lack pins or timestamps/external inputs change. Mid-incident rebuilds add variables. Prefer verified immutable artifacts; if rebuilding is unavoidable, record every input and provenance.

### 21.3. Building from Cache

Caches help during registry outages yet pose integrity risks. Inspect cache namespaces, digests, ownership, and trust boundaries. Never share caches between untrusted jobs and privileged release jobs without guaranteed isolation.

## 22. Recovering CI/CD in Safe Order

### 22.1. Never Self-Bootstrap from Broken Dependencies

If CI/CD needs CI/CD to deploy fixes to itself, maintain an independent bootstrap plan. Typical recovery order:

1. Incident bridge, identity, and operator access.
2. Auditing/logging and security visibility.
3. Source repositories and workflow definitions.
4. Signing/PKI/KMS and trust roots.
5. Artifact/dependency registries or trusted mirrors.
6. Runner fleets and isolated build environments.
7. CI orchestration and policy evaluation.
8. Secret delivery/workload identities.
9. CD/GitOps controllers and target access.
10. IaC state/locks and provider integrations.
11. Change approvals, release records, and observability.
12. Canary build/deploy, verify, and re-open releases under control.

Exact order follows your dependency graph. In compromises, trust roots and credential rotation precede all build/deploy steps.

### 22.2. Bootstrap Path

A bootstrap path needs:

- Runbooks and contact lists outside the primary platform.
- Recovery admin identities protected by MFA/dual control.
- Verified, retained bootstrap artifacts/images.
- Signing key custody and recovery procedures.
- Independent registries/mirrors if permitted by policy.
- IaC state backups and restoration instructions.
- Procedures to launch temporary runners in controlled environments.
- Audit evidence and approvers.
- Drills proving recovery works without relying on the broken CI/CD system.

Never store bootstrap credentials in repositories or unprotected plaintext files.

### 22.3. Separating Restoration from Trust Recovery

- **Restore availability:** APIs/runners/registries respond again.
- **Restore integrity:** source, workflows, artifacts, state, and deploy records align.
- **Restore trust:** credentials, signing identities, runners, dependencies, and provenance are verified.
- **Restore operations:** approvals, audits, monitoring, paging, and support coverage run.

A platform may be "up" yet still untrusted for production releases.

## 23. Recovering and Verifying Runners

### 23.1. Runner Readiness

- Runner images/base images pinned and verified.
- Versions/patches and registration tokens current.
- Job isolation and ephemeral lifecycles active.
- Minimal network egress allowlists enforced.
- Workspaces/caches scrubbed per policy.
- Workload identities/short-lived credentials properly scoped.
- Logs/audits forwarded cleanly.
- Concurrency and quotas tuned against overload.

### 23.2. Runners After Suspected Compromise

- Never reuse suspected runner images or caches.
- Rotate registration/deploy tokens by scope.
- Audit which jobs ran and which artifacts were produced.
- Check whether signing keys were exposed.
- Rebuild runners from clean signed images.
- Inspect outbound network/process telemetry.
- Re-admit runners to release pools only after Security sign-off.

## 24. Restoring Artifact and Dependency Trust

### 24.1. Artifact Recovery Checklist

- Is the artifact digest logged in the release record?
- Do signatures/attestations validate against trusted roots?
- Does provenance match expected builders/workflows/revisions?
- Are SBOM and policy scan results clean?
- Did registry replication finish with identical digests?
- Does retention still hold rollback artifacts?
- Which digests are live runtimes actually executing?
- Do caches/registries show signs of tampering?

### 24.2. Dependency Recovery

- Lockfiles and package checksums match.
- Dependency proxies/mirrors enforce proper namespaces and ACLs.
- Package metadata shows no tampering.
- Build images/toolchains remain pinned.
- External dependencies and base images verified.
- Avoid auto-upgrading all dependencies post-outage.

## 25. Recovering Deployments and GitOps

### 25.1. Post-Outage Reconciliation

Once CD/GitOps returns:

- Read desired revisions and live state.
- Reconcile emergency changes.
- Check controller backlogs and retry settings.
- Identify timed-out calls that actually finished.
- Review prune/delete plans.
- Verify artifact digests and target contexts.
- Run canary reconciles before broadening.

### 25.2. Avoiding Overlapping Deployments

If an old job might still be running, avoid launching parallel jobs. Use run IDs, deployment IDs, target revisions, and audits to verify state. When unclear, freeze that target and engage platform owners.

### 25.3. Release Gate

Re-open production releases only when:

- Source/reviews/approvals operate cleanly.
- Runner isolation and identities are verified.
- Artifact registries and signing/provenance are trusted.
- Deployment controllers and target access are steady.
- Change/audit paths work or emergency exceptions closed.
- Monitoring/paging coverage exists.
- A canary release passes criteria.
- Release authority explicitly lifts the freeze.

## 26. Observability When Observability/Control Tooling Fails

### 26.1. Missing Dashboards Do Not Mean Service Down

Dashboards, log collectors, or paging can share the broken failure domain. When they fail:

- Missing metrics do not prove zero errors.
- Missing pages do not prove zero alerts.
- Green dashboards may display stale cached data.
- Log timestamps may skew or ingest pipelines may lag.

### 26.2. Independent Observation Sources

- External synthetics across networks/regions.
- Client-side telemetry.
- Independent load balancer/provider metrics.
- Server-side database/queue metrics.
- Node/host telemetry shipped outside the failure domain.
- Provider status and support cases.
- Backup paging/bridge channels.
- Independent audit logs if architected.

### 26.3. Recording Confidence

Attach to every finding:

- Data source.
- Timestamp and timezone.
- Scope.
- Freshness/staleness.
- Confidence: confirmed, likely, unknown.
- Measurement limitations.

## 27. Case Study A: CI/CD Outage While Production Still Serves

**Hypothetical scenario:** Git hosting and CI scheduler go unreachable. Production API runs steadily with no active rollout. A critical security patch is slated to ship within hours. Training example only.

### 27.1. Illustrative Timeline

| Time ICT | Evidence | Interpretation |
| --- | --- | --- |
| **09:00** | Git clones and PR API time out | Source management path degraded |
| **09:04** | Production synthetics and client SLIs stable | No customer outage |
| **09:08** | CI queue stops adding jobs; runner heartbeats remain | Scheduler/source webhooks likely broken |
| **09:12** | Known-good rollback artifact holds verified digest and signature | Rollback path ready if needed |
| **09:18** | Provider confirms Git/CI incident | IC opens CI/CD workstream |
| **09:25** | Scoped release freeze placed on pipelines using broken source | Keep production steady |
| **09:40** | Security evaluates security-patch deadline | Assess whether emergency path is needed |
| **10:00** | CI provider gives no ETA; sandbox-verified emergency builder ready | Staged, not yet deployed |
| **10:20** | Authority approves emergency change with dual review and audit | Controlled deploy path ready |
| **10:45** | Canary release ships signed/provenance-verified artifact | Watch SLIs and security checks |
| **11:15** | Canary passes; batch rollout expands | Production stays serving |
| **12:00** | CI provider recovers; primary pipeline verified via test build | Lift freeze under approval |

### 27.2. Decisions

- Do not declare a production outage merely because Git/CI broke.
- Weigh release/security deadlines and recovery risk.
- Maintain scoped deployment freeze with review checkpoints.
- Use approved emergency paths with verified artifacts/provenance and audits.
- Validate main pipelines before resuming normal releases.

### 27.3. Lessons Learned

CI/CD outages can still be high-priority incidents before user SLIs drop. Runbooks protect response speed without sacrificing trust and approvals.

## 28. Case Study B: Runner Compromise and Untrusted Artifact Integrity

**Hypothetical scenario:** A self-hosted runner initiates unusual outbound traffic and a build artifact carries a digest differing from the release record. Pipeline UI still reports job success.

### 28.1. Symptoms

- Runner shows unexpected processes/network flows outside baseline.
- Artifact digest mismatches release manifest.
- Signing identity used from an unexpected runner.
- Multiple privileged jobs shared caches/workspaces.
- Cloud/deploy credentials potentially readable by the runner.

### 28.2. Response

1. IC opens Security/Supply-chain incident and freezes affected releases.
2. Security authority scopes and isolates the runner per procedure.
3. Preserve job logs, runner metadata, artifacts, and audit evidence.
4. Inventory tokens, keys, registries, and cloud roles reachable from the runner.
5. Revoke/rotate credentials in dependency order.
6. Audit deployed artifacts and live workload digests.
7. Inspect signing keys/provenance; if trust roots are tainted, stop trusting old signatures as proof.
8. Rebuild runners from clean images and review job isolation.
9. Re-open releases only after Security certifies trust chains and artifacts.

### 28.3. Lessons Learned

Pipeline success proves only that the orchestrator saw the job exit cleanly—not that runners, artifacts, or signing identities stayed trustworthy. When integrity is in doubt, availability recovery waits for trust recovery.

## 29. Case Study C: Change System and SSO Fail During Production Incident

**Hypothetical scenario:** A production fault needs an urgent rollback. SSO and change management are unreachable, and primary chat is down. Existing workloads partially serve.

### 29.1. Response

- Move to approved backup incident bridge and paging.
- IC assigns primary/backup, scribe, and service technical lead.
- Measure production impact using synthetics/provider metrics.
- Page emergency authority via contact tree.
- Use MFA/dual-control audited break-glass identity.
- Record requester, approver, operator, command/change ID, and timestamps in protected backup decision log.
- Execute only known-good, tightly scoped rollback with stop conditions.
- Once tools return, backfill records per policy preserving true decision timestamps.

### 29.2. Lessons Learned

An unavailable ticketing tool never removes the need for approvals/audits. Fallback paths preserve accountability and segregation of duties.

## 30. Communications During CI/CD and Management Incidents

### 30.1. Required Status Update Elements

- Incident ID and timestamp.
- Verified production service impact.
- Affected management systems: Git, CI, runners, registries, signing, secrets, CD, change, SSO, paging.
- Remaining ability to release/rollback/scale/repair.
- Freeze scope, emergency paths, and authority.
- Any security/integrity concerns.
- Ongoing work, owners, and next update time.

### 30.2. Template When CI/CD Fails While Production Is Healthy

> **[INC-EXAMPLE-940 | CI/CD platform | 09:30 ICT]** Git hosting and CI orchestration are currently unstable for several source and build operations. Production checks show no degradation in user-facing SLIs; teams are assessing our ability to deploy fixes and rollbacks if required. Affected releases are paused under a scoped freeze while Platform checks schedulers/runners and provider status. We will update once a safe build/deploy path is confirmed.

### 30.3. Template When Suspecting Supply-Chain Compromise

> **[INC-EXAMPLE-941 | Build integrity | 13:10 ICT]** The team detected anomalous baseline activity on a runner and is verifying the integrity of several artifacts. Releases on affected pipelines are paused; Security and Platform are preserving evidence, scoping credentials, and checking digests/provenance of produced artifacts. No conclusion yet on whether production workloads are affected. We will share updates as release-by-release verification completes.

Never disclose tokens, secrets, sensitive internal key fingerprints, or investigative details that increase risk.

## 31. Sample Runbook: CI/CD or Management-Plane Incident

~~~markdown
# CI/CD and management-plane incident — <service/platform>

## 1. Incident Context
- Incident ID / severity / start time (UTC):
- IC / backup / technical lead / scribe:
- Production services and user journeys:
- Git / CI / runners / registries / signing / secrets / CD:
- Change freeze scope and review checkpoint:
- Provider status / support ticket:

## 2. Production State
- External synthetics / client SLIs:
- Current release / source SHA / artifact digest:
- In-flight rollouts or operations:
- Runtime state / databases / queues:
- Rollback artifact and provenance:
- Observability limitations:

## 3. Management Chain
- Source control and approvals:
- CI scheduler / queues / webhooks:
- Runner health / isolation / credentials:
- Dependency proxies / package integrity:
- Artifact registry / digests / replication:
- Signing / provenance / policies:
- Secret manager / IAM / KMS:
- CD / GitOps / target access:
- IaC state / locks / provider operations:
- Change / audit / paging:

## 4. Security and Integrity
- Runner compromise suspected:
- Credential/key exposure:
- Artifact digests/signatures/provenance:
- Workflow/repository edits:
- Already-deployed workloads:
- Security authority and evidence owner:

## 5. Decisions and Emergency Changes
- Freeze scope / permitted exceptions:
- Emergency authority / approver:
- Requester / operator / observer:
- Source revision / artifact digest:
- Target environment / blast radius:
- Stop conditions / rollback / forward recovery:
- Temporary audit record location:

## 6. Recovery
- Identity and access restored:
- Source / runners / registries / signing trusted:
- CI build and policy test:
- CD/GitOps canary:
- Production synthetics and business transactions:
- Change/audit/paging restored:
- Freeze lift authority and timestamp:
- Open risks / owners / due dates:

## 7. Handover and Postmortem
- Current production state:
- Outstanding pipeline/deploy operations:
- Credential rotations and artifact reviews:
- Provider tickets / next update:
- IC read-back and ACK:
- Action owners, deadlines, and retests:
~~~

## 32. Pseudo-Policy for Emergency Changes and Recovery

~~~yaml
# PSEUDO-POLICY — learning illustration, not deployable config.
service_id: critical-api-production

incident_response:
  separate_production_impact_from_management_plane: true
  require_incident_commander_when_multiple_teams_or_high_impact: true
  use_independent_paging_and_bridge: true
  record_unknown_observability_as_unknown: true

release_safety:
  freeze_scope_and_review_time_required: true
  immutable_artifact_digest_required: true
  signature_and_provenance_verification_required: true
  runner_identity_and_isolation_required: true
  source_revision_and_approval_binding_required: true

emergency_change:
  require_authority_approval: true
  require_named_requester_operator_observer: true
  require_security_review_when_integrity_is_uncertain: true
  require_smallest_effective_scope: true
  require_stop_condition_and_rollback_or_forward_recovery: true
  require_temporary_audit_record: true
  prohibit_unverified_personal_credentials: true

recovery:
  verify_source_and_workflow_integrity: true
  rotate_credentials_when_exposure_is_suspected: true
  rebuild_compromised_runners_from_trusted_images: true
  verify_artifact_digest_and_provenance: true
  reconcile_gitops_and_iac_state_before_bulk_apply: true
  run_canary_before_reopening_production_release: true
  require_release_authority_to_remove_freeze: true
~~~

## 33. CI/CD and Management-System Drill Matrix

Conduct via tabletop, staging, isolated sandboxes, or approved change windows. Never intentionally break production identity, wipe artifacts, leak credentials, or run malicious runners in production. Every drill needs scope, blast radius, stop conditions, rollback, observer, and evidence.

| ID | Scenario | Pass Criteria |
| --- | --- | --- |
| **CM01** | Git hosting unavailable, production healthy | Separate management outage from customer impact |
| **CM02** | Git clone fails due to DNS/TLS client path | Separate provider, network, and identity |
| **CM03** | PR approval API down | Preserve approval gates or use emergency policy |
| **CM04** | Webhook delivery backlog | Detect delayed/duplicate job triggers |
| **CM05** | CI scheduler outage | Check queues, runner heartbeats, and build backlog |
| **CM06** | Runner fleet out of capacity | Evaluate quotas, autoscaling, and job priorities |
| **CM07** | Runner registration token expired | Rotate token by scope with audit |
| **CM08** | Suspected runner compromise | Freeze, isolate, preserve evidence, and escalate Security |
| **CM09** | Shared cache possibly tampered | Never reuse unverified release caches |
| **CM10** | Dependency proxy unreachable | Use managed mirror or hold releases |
| **CM11** | Package checksum mismatch | Halt build and check source/integrity |
| **CM12** | Package version yanked | Honor lockfile and evaluate dependency source |
| **CM13** | Artifact registry data plane fails | Check digests, replicas, and rollback readiness |
| **CM14** | Registry control API fails while pulls work | Keep workloads, assess release/recovery risk |
| **CM15** | Artifact tag overwritten | Pin digests and check release records |
| **CM16** | Cross-region registry replication lag | Never deploy unverified target artifacts |
| **CM17** | Signing service unavailable | Never bypass signature verification |
| **CM18** | Suspected signing key compromise | Security/PKI authority, key custody, and trust recovery |
| **CM19** | Provenance mismatches builder/workflow | Freeze affected releases and investigate source |
| **CM20** | SBOM/policy service outage | Grant policy exceptions only with authority |
| **CM21** | Secret manager unavailable | Check running workloads and approved fallbacks |
| **CM22** | CI-to-cloud OIDC federation fails | Never fall back to personal long-lived keys |
| **CM23** | Deploy token leaked in logs | Revoke/rotate, scope, and audit |
| **CM24** | SSO/MFA outage during Sev1 | Break-glass identity, dual control, and audit |
| **CM25** | KMS/key service fails | Separate running workloads from decrypt-dependent ops |
| **CM26** | GitOps controller unavailable | Check runtime, desired/live state, and drift |
| **CM27** | GitOps reconcile backlog post-outage | Canary reconcile, review prunes/diffs |
| **CM28** | Deployment UI times out after deploy succeeds | Check operation ID/runtime before retrying |
| **CM29** | IaC state backend unavailable | Freeze applies, preserve locks, check backups |
| **CM30** | Stale IaC lock while old run state unclear | Never force-unlock before verifying |
| **CM31** | Cloud provider API times out creating resource | Check operation/resource ID before retrying |
| **CM32** | Change approval/ticketing outage | Emergency approval records and backfill |
| **CM33** | CMDB/service catalog unavailable | Use managed backup inventory |
| **CM34** | Dashboard/logging/paging outage | External synthetics and backup bridge |
| **CM35** | CI/CD outage during production Sev1 | Split hotfix workstream and authority |
| **CM36** | CI/CD outage with deadline-bound security patch | Assess emergency builder/artifact trust |
| **CM37** | Production healthy yet rollback path lost | Assess operational risk and artifact backups |
| **CM38** | Pipeline compromise spans multiple releases | Scope by runner/job/artifact digest |
| **CM39** | CI/CD recovery depends on broken CI/CD | Use rehearsed bootstrap path |
| **CM40** | Credential rotation locks out runners/production | Dependency ordering, staged rotation, and rollback |
| **CM41** | Rollback artifact tagged yet digest unclear | Block deploy until immutable identity verified |
| **CM42** | Emergency manual change outside IaC | Log state, owner, and reconciliation plan |
| **CM43** | Git/SSO/chat fail simultaneously | Backup incident channels and contact tree |
| **CM44** | Concurrent Sev1s while primary busy | Backup ACKs, staffing allocation, and IC coverage |
| **CM45** | Lifting deployment freeze post-recovery | Full release gate, canary, approval, and audit |

### 33.1. Evidence to Preserve

- Scenario ID, environment, service, scope, and approvals.
- Production SLIs and management-plane health.
- Git commits, workflow versions, runner/job IDs.
- Artifact digests, signatures, provenance, and SBOM/policy results.
- Credential scopes, audits, and rotation evidence.
- Deployment IDs, targets, runtime digests, and operation statuses.
- Emergency change approvals, requester/operator/observer.
- Freeze scope, stop conditions, rollbacks, and outcomes.
- CI/CD recovery order, bootstrap evidence, and canaries.
- PASS/FAIL/BLOCKED, open risks, owners, deadlines, and retests.

## 34. Operational Capability Metrics

| Metric | Purpose | Limitations |
| --- | --- | --- |
| **CI/CD availability by capability** | Track source/build/sign/deploy separately | Single uptime metric hides broken links |
| **Build queue age** | Measure build wait times | Does not reflect customer impact |
| **Runner availability and isolation coverage** | Measure capacity and trust boundaries | Online runner does not prove clean |
| **Artifact pull success by region** | Measure deploy readiness | Requires digest and integrity |
| **Signature/provenance verification coverage** | Measure artifact trust | Does not prove runtime stayed unaltered |
| **Deployment operation ambiguity count** | Track timeouts/unknown states | Needs runtime/provider audit correlation |
| **Rollback artifact coverage** | Measure rollback readiness | Artifacts need digests/provenance and compatibility |
| **Emergency change audit completeness** | Measure accountability | Having records does not prove changes safe |
| **Credential rotation coverage** | Track managed credential scope | Must verify revocations and usage |
| **Management-plane recovery time** | Measure admin restoration | Differs from production recovery time |
| **Time to verified trust recovery** | Time to verify runners/artifacts/keys | Do not rely solely on service status |
| **Independent observability coverage** | Visibility when main tools fail | Sources may share failure domain |
| **Freeze duration and review compliance** | Prevent indefinite freezes | Requires scope and owners |
| **Bootstrap drill success** | Measure independent CI/CD recovery | Tabletops do not replace technical drills |
| **Postmortem action retest closure** | Measure validated improvements | Closed tickets are not evidence |

### 34.1. Report Three States Separately

- **Production service health:** are user journeys and data paths serving?
- **Management-plane operability:** can teams build, approve, deploy, scale, roll back, and repair?
- **Supply-chain trust:** are source, runners, artifacts, signing, credentials, and provenance trustworthy?

Never collapse these three into one red/green dashboard.

## 35. Blameless Postmortem

### 35.1. Investigation Questions

1. Were users affected, or only release/repair capability?
2. Which CI/CD component failed and what was its failure domain?
3. Did CI/CD and production share any dependencies?
4. Were in-flight deployments or timed-out operations verified?
5. Did the release freeze carry accurate scope and review checkpoints?
6. Were emergency paths prepared, approved, and audited?
7. Did artifacts, runners, signing, and credentials stay trustworthy?
8. Were builds reproducible with pinned dependencies?
9. How were IaC/GitOps drift detected and reconciled?
10. Were monitoring/paging/bridges independent of the failing platform?
11. Did any action bypass controls or leave untraceable state?
12. Did recovery restore integrity and trust rather than merely availability?
13. Did authority lift the release freeze with canary validation?
14. Did handovers preserve operation IDs, artifact digests, and open risks?
15. Which actions have owners, deadlines, and drill retests?

### 35.2. Sample Action Items

| Finding | Improvement | Verification |
| --- | --- | --- |
| Missing bootstrap path | Independent CI/CD recovery runbook | CM39 |
| Artifacts tracked only by tag | Pin digests and release provenance | CM15/41 |
| Runners used long-lived credentials | OIDC/short-lived identities and tight scopes | CM22/23 |
| Unknown if job deployed | Operation ID + runtime verification | CM28/31 |
| Change tool outage lacked audit path | Emergency approval records and backfill | CM32 |
| Dashboards shared failure domain | External synthetics/paging/bridges | CM34/43 |
| GitOps reconcile overwrote emergency change | Drift review and canary reconciliation | CM27/42 |
| Runners unverified post-incident | Ephemeral trusted runner images and security sign-off | CM08/38 |
| Freeze lacked review deadline | Scope/owner/expiry and freeze-lift gate | CM45 |
| Rollback artifact missing in target region | Immutable retention and replication drill | CM13/16/37 |

Postmortems describe systemic conditions and responder information at decision time. Never blame on-call engineers for being unable to use tools that were down; ask why bootstrap, audits, backup access, or approval paths lacked independence.

## 36. Synthesis Practice Exercise

### 36.1. Scenario

A production API suffers rising latency and 5xx errors after a release. Simultaneously, Git hosting and CI orchestration become unreachable; internal dashboards lag, and change-approval service plus primary chat also fail. Hypothetical facts:

- External synthetics across two regions confirm rising 5xx.
- Runtime runs release R42; prior release R41 has a verified artifact digest and signature in the registry.
- Pipeline R43 timed out; unclear whether deployment started on one cluster.
- Git provider status confirms service degradation.
- Runner fleet heartbeats look normal yet one runner generates unusual outbound traffic.
- Registry pull of R41 works; signing service is up.
- Primary SSO is down; break-glass identity sits in a backup vault under dual control.
- Database and queue metrics from independent monitoring show no integrity errors yet.
- Another security patch awaits release today.
- Primary responder ACKed; IC, App, Platform, Security, Data, and Change authority are engaged.

### 36.2. Questions

1. Is this a CI/CD incident or a production service incident?
2. Should all production deploys be frozen? What scope makes sense?
3. How do you determine which clusters received R43?
4. Can R41 roll back immediately? What evidence must be checked?
5. How does unusual outbound runner traffic alter the investigation?
6. Should that runner be used to build a hotfix?
7. With SSO down, what controls must emergency identity enforce?
8. Why shouldn't a developer's personal access token be used to deploy?
9. If rolling back R41, how must schema/database compatibility be verified?
10. Should the pending security patch ship via emergency path?
11. Who approves the emergency change, who executes, and who observes?
12. Once CI provider recovers, can R43 simply be re-run immediately?
13. What criteria allow lifting the freeze?
14. Write a status update without asserting unverified causes.
15. Pick at least five CM scenarios to retest.

### 36.3. Suggested Solution Guide

**1.** It is a production service incident because user-facing SLIs degraded, running alongside CI/CD and security workstreams. Do not split into separate incidents if they share one IC and decision timeline; track workstreams clearly.

**2.** Freeze releases/pipelines where source, artifacts, approvals, or operation states cannot be verified. Preserve an authorized emergency path for mitigations/security fixes. Independent verified changes may proceed if policy permits.

**3.** Inspect run IDs, deployment IDs, GitOps/controller state, live cluster runtime revisions, audit logs, and artifact digests. Never retry R43 before checking prior run state.

**4.** Worth considering if R41 is known-good with valid digest/signature/provenance and schema/data compatibility. Verify rollout/traffic, DB migrations, feature flags, and rollback behavior.

**5.** Open Security/Supply-chain workstream, preserve evidence, isolate runner per authority, and audit touched jobs/credentials/artifacts. Do not use the suspect runner.

**6.** No. Use verified clean runners or an approved emergency builder; check toolchains/dependencies/provenance.

**7.** MFA, dual control, scope/time-bound privileges, named operator, auditing, custody, and post-incident revoke/rotate; break-glass must strictly obey policy.

**8.** Personal tokens break identity governance, scope, expiration, auditability, and segregation of duties, and risk leaking personal credentials into logs.

**9.** Check migration backward compatibility, schema versions, pending DDL, data invariants, and rollback/forward plans with the Data owner.

**10.** Weigh severity/security deadline, artifact trust, emergency approval, peer review, canary, and audits. If builder/source cannot be trusted, never ship untrusted artifacts.

**11.** Change/DR authority approves; designated operator executes; observer/second reviewer verifies. Security authority joins if integrity/credential concerns exist.

**12.** No. Check source/workflow integrity, runner trust, dependencies, artifact digests, operation states, and targets before retrying.

**13.** Trusted Git/CI source, clean runners, working signing/provenance, verified artifact integrity, restored approval/audit paths, passing canary, and release authority lifting the freeze.

**14.** Example: "Production API is seeing elevated errors following release R42. Git hosting and CI orchestration are also degraded, slowing pipeline checks and change preparation. Teams are verifying runtime deployment state and evaluating rolling back to artifact R41; one runner exhibiting anomalous activity is under Security review. We have not concluded the runner relates to the production errors. The Incident Commander will update once deployments and mitigation plans are verified."

**15.** E.g., CM08, CM22, CM28, CM32, CM34, CM39, CM41, CM45.

### 36.4. Passing Criteria

- Identifies production impact and management-plane outage concurrently.
- Sets freeze scope, owner, review checkpoint, and explicit emergency exceptions.
- Avoids retrying deployments with unknown operation state.
- Checks artifact digests/provenance and compatibility prior to rollback.
- Handles anomalous runners under Security response.
- Enforces dual control, auditing, and expiry on break-glass.
- Maintains emergency approvals, operators, observers, canaries, and stop conditions.
- Lifts freezes only after restoring availability, integrity, and trust.

## 37. On-Call Operations Checklist

### Production and Incident

- [ ] Incident ID, severity, timestamp/timezone, primary ACK, and IC recorded.
- [ ] User-facing SLIs/synthetics checked from independent sources.
- [ ] Current release, runtime digests, and in-flight operations verified.
- [ ] CI/CD outage separated from production impact.
- [ ] Management-plane loss and recovery risks assessed.
- [ ] Freeze includes scope, owner, review/expiry checkpoint, and permitted emergency path.

### Source/Build/Release Integrity

- [ ] Git source revisions, workflow definitions, and approval states verified.
- [ ] CI scheduler, webhooks, queues, and runner health inspected.
- [ ] Runner trust/isolation, job history, caches, and credential scopes evaluated.
- [ ] Dependency locks/checksums and package sources verified.
- [ ] Artifact digests, signatures, provenance, and registry replication checked.
- [ ] Signing identities/keys and trust roots verified.
- [ ] Rollback artifacts carry verified digests and compatibility evidence.

### Identity/Change/Management

- [ ] SSO/MFA, workload identities, secret managers, and KMS checked.
- [ ] Credential exposure assessed; revoke/rotate plans have owners.
- [ ] IaC state/locks and GitOps desired/live state protected.
- [ ] Provider operation IDs inspected before retrying.
- [ ] Emergency changes include authority, requester, operator, observer, and audit.
- [ ] Break-glass enforces MFA/dual control, scope, and expiration.
- [ ] Backup incident bridge, paging, runbooks, and contact trees operational.

### Recovery and Handover

- [ ] CI/CD availability separated from integrity and trust recovery.
- [ ] Clean runners and trusted build paths verified.
- [ ] Canary builds/deploys pass before broadening.
- [ ] Production transactions, data, queues, and capacity meet criteria.
- [ ] Freezes lifted solely by release/change authority.
- [ ] Temporary audits backfilled accurately per timestamps and policy.
- [ ] Open operations, artifact digests, credential rotations, and risks have owners.
- [ ] Handover includes read-back/ACK and backups catch new alerts.
- [ ] Blameless postmortem assigns deadlines and retests.

## Summary

When CI/CD platforms or management systems are affected, teams must simultaneously manage production serving, control/recovery capability, and software supply-chain trustworthiness. Git, runners, registries, signing, secrets, GitOps, IaC, approvals, SSO, and paging can be distinct failure domains or share common dependencies. A pipeline outage does not automatically mean a production outage; pipeline success also never proves artifacts and runners remained trustworthy.

A reliable response workflow is **measure production impact independently → classify availability/integrity/security → establish Incident Command and backup channels → freeze at right scope → verify runtime, operation states, source, runners, and artifacts → choose rollback or emergency changes with authority, identity, audits, and guardrails → recover CI/CD in dependency/bootstrap order → verify source, artifacts, signing, deployments, and business transactions → lift freeze with approval → handover, postmortem, and drills**. Never sacrifice trust, data integrity, or auditing just to make pipelines run again; the goal is restoring both operational capability and confidence in every change entering production.
