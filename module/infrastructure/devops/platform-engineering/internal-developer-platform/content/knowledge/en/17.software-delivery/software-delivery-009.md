# Providing Version Rollback Actions with Risk and Limitation Information

A new release of <code>booking-api</code> has just rolled out to production. Within minutes, booking failure rates spike. A developer opens the Internal Developer Platform (IDP) and clicks **Rollback**. The system must answer immediately: which artifact digest are we reverting to? Which production configuration pairs with that artifact? Did the database run a migration? Is the older version still compatible with the live schema? Were any secrets rotated or revoked? Were external messages/events emitted that cannot be recalled? If rollback swaps only the image while leaving a broken config intact, will the outage stop? And if rolling back old application code corrupts new data, who bears responsibility?

**Rollback is never as simple as redeploying the previous tag.** It is a new deployment operation returning a workload to a known revision—with compatibility, data state, permissions, configuration, and runtime verified. Some changes reverse cleanly; others require a forward-fix or data restore; and some external side effects cannot "turn back the clock."

In an **Internal Developer Platform**, version rollback must be delivered as a guardrailed self-service capability: developers see the known-good revision, rollback scope, risks, limitations, preflight checks, required approvers, and observed outcomes. The platform must never promise a safe rollback without evidence.

This lesson belongs to the **Software Delivery** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. The module designs an IDP as **an internal product** helping developers self-create services, provision resources, and deploy along standard paths—combining service catalogs, templates, self-service APIs, guardrails, platform operations, and developer experience metrics. This lesson focuses on **providing version rollback actions with clear risk and limitation information**, keeping production recovery controlled and explainable.

The <code>idp.example/v1</code> resources, endpoints, policies, and example data below are illustrative architectural models, not official APIs of any specific GitOps controller, CI/CD engine, Kubernetes, or cloud provider.

> **Principle:** A rollback should only be proposed once we know **exact target artifact/config/data states**, verify compatibility with live state, and hold proper authorization. Whenever safety cannot be proven, the system must clearly state its limitations and offer responsible forward-fix or restore paths instead of a misleading "undo" button.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish rollback, roll forward, source revert, backup restore, and artifact redeploy.
2. Define the unit of rollback as a **deployment revision** spanning artifact, config, target, and related dependencies.
3. Identify known-good revisions using digests, configuration revisions, policies, approvals, and health evidence.
4. Evaluate an older application's compatibility against live database schemas, data, event/message contracts, secrets, and infrastructure.
5. Classify changes as reversible, conditionally reversible, compensatable, or irreversible.
6. Design risk and compatibility gates before executing a rollback.
7. Execute rollbacks via GitOps or Deployment APIs while preserving a single authoritative desired-state source.
8. Design APIs, state machines, authorization, approvals, audits, and idempotency for rollback operations.
9. Perform controlled rollbacks using canaries, traffic shifting, and multi-region scoping.
10. Verify post-rollback outcomes via observed digests/configs, health, SLOs, and data integrity.
11. Know when to roll back, roll forward, pause, disable features, or restore data.
12. Write runbooks, contract tests, and metrics improving recovery speed without introducing fresh risk.

## 2. Running Scenario: booking-api Fails After Release

<code>booking-api</code> belongs to <code>team-rentals</code>. The previous version ran artifact D1 with configuration P18. A new release introduced D2 and P19 to production. During canary, error rates surged alongside database connection failures.

| Component | Pre-release known-good | New revision |
| --- | --- | --- |
| Application artifact | Digest D1 | Digest D2 |
| Source/build | Commit C1 / Build B1 | Commit C2 / Build B2 |
| Runtime config | P18 | P19 |
| Database schema | S7 | Migration M8 ran |
| Secret binding | Secret version V4 | Secret version V5 |
| Feature flags | F10 | F11 |
| Release policy | Policy v4 | Policy v5 |
| Runtime observation | O41, healthy | O42, degraded |
| Traffic | 100% D1 | Canary 10% D2, 90% D1 |

Suppose rolling back D2 → D1 restores old code, yet migration M8 added a required column D1 knows nothing about. If D1 writes under old assumptions, rollback may trigger new failures or drop writes. Conversely, if P19 misconfigured connection pools, reverting only image D2 → D1 while keeping P19 will not fix the outage.

### 2.1. Questions Before Clicking Rollback

- Is D1 a verified healthy artifact digest still present in the registry?
- Is P18 compatible with the current S8 database schema?
- Was migration M8 backward-compatible, or did it include destructive steps?
- Is V5 still valid, and is D1 permitted to use that secret?
- Can feature flag F11 be turned off independently?
- Which messages/events were already emitted by D2?
- Can canary expansion stop immediately before impact spreads?
- Is approval needed from the incident commander or service owner?
- Can rollback execute per region or canary slice first?
- Afterward, how will runtime health and business SLOs be verified?

### 2.2. Not Every Incident Calls for Rollback

If P19 is broken while D2 is sound, reverting config to P18 (after compatibility checks) suffices. If the fault lies behind a feature flag, disabling the flag cuts impact without swapping images. If the schema evolved incompatibly, rolling forward may be safer. If data was corrupted, restoring/repairing data is a separate procedure.

## 3. Distinguishing Rollback from Other Recovery Actions

| Action | Goal | Primary change | Risks to evaluate |
| --- | --- | --- | --- |
| **Rollback deployment** | Re-run a prior revision | Artifact/config/rollout target | Compatibility with live data/runtime |
| **Roll forward** | Ship a new fix | New artifact and/or new config | May require build/test/release gates |
| **Revert source change** | Commit reverse code edit | Source repository | Does not alter runtime until built/deployed |
| **Restore backup** | Recover stored data/state | Database/object/storage | Data loss, RPO/RTO, consistency |
| **Disable feature** | Limit blast radius of a capability | Feature flag/config/routing | Flag cannot undo past side effects |
| **Traffic shift** | Route traffic to another revision | Routing/weights | Target revision must be healthy with capacity |
| **Redeploy same artifact** | Recover runtime with same digest | Deployment operation | Config/infra fault may persist |
| **Recreate infrastructure** | Rebuild resources/platform | IaC/runtime resources | Stateful data and identity dependencies |

### 3.1. Rollback Does Not Require Rewriting Git

If GitOps desired state sits at G2 (D2/P19), rollback creates a forward commit G3 referencing D1/P18. Never rewrite history on G2 or force-reset branches to pretend the bad release never happened.

### 3.2. Source Revert Is Not Runtime Rollback

Committing revert C3 only edits source code. CI still needs to build artifact D3, verify it, and release it. During urgent incidents, redeploying an existing safe digest D1 can be much faster than waiting for a fresh build—provided policy and compatibility permit.

### 3.3. Data Restore Is a Distinct Decision

Restoring a database backup can wipe out valid transactions committed after the snapshot. It requires business/data owner sign-off, explicit RPO analysis, and side-effect reconciliation. Never wire an "App Rollback" button to trigger automatic database restores.

## 4. Unit of Rollback: A Contextual Deployment Revision

A deployment revision is more than a version string. Model it explicitly:

~~~yaml
apiVersion: idp.example/v1
kind: DeploymentRevision
metadata:
  id: booking-production-revision-41
  tenant: org-rental
spec:
  componentRef: component:org-rental/booking-api
  environmentRef: environment:org-rental/production
  artifact:
    artifactRef: artifact:org-rental/booking-api-build-381
    digest: "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
    sourceCommit: "1a2b3c4d5e6f7081928374655647382910abcdef"
  configuration:
    revisionRef: config-revision:org-rental/booking-production-18
    gitRevision: "a7b53f0ad492c4e687fb4ec0eb8b66f2ce5324b6"
  dependencies:
    databaseSchemaRef: schema:org-rental/booking-s7
    featureFlagRevisionRef: feature-flags:org-rental/booking-prod-10
    secretBindingRevisionRef: secret-binding:org-rental/booking-prod-v4
  release:
    releaseRef: release:org-rental/booking-prod-41
    policyRevisionRef: policy:org-rental/release-prod-v4
status:
  observed:
    runtimeRevisionRef: runtime:org-rental/booking-prod-observation-41
    health: Healthy
    observedAt: "2026-11-30T17:00:00Z"
~~~

Illustrative data. Not every system can snapshot every secret or runtime dependency. When a component is unobserved, record Unknown/NotCaptured rather than guessing.

### 4.1. Known-Good Is Time-Bound Evidence

A revision healthy last week may fail compliance today due to a newly disclosed CVE, revoked secret, or advanced database schema. Known-good means **observed healthy in a past context**, never an unconditional guarantee of redeployability.

### 4.2. Preserve Immutable History

Every deployment revision, release decision, and rollback operation requires its own ID. Never overwrite an old record to swap D2 to D1; create a new revision linking <code>rollbackOf</code>/<code>supersedes</code>.

### 4.3. Artifact Identity Is a Digest

Never pick rollback targets via mutable tags like <code>previous</code>, <code>stable</code>, or <code>production</code>. Use immutable digests and confirm the registry object and signatures/provenance still pass.

## 5. What Should Roll Back—and What Should Not Roll Back Automatically

A deployment touches multiple independent lifecycles:

| Component | Rollbackable? | Conditions/limitations |
| --- | --- | --- |
| Application image | Usually yes | Digest exists, policy allows, data compatible |
| Runtime config | Usually yes | Revision valid, secrets/dependencies compatible |
| Feature flags | Usually yes | Cannot undo already-emitted side effects |
| Traffic routing | Yes | Target revision healthy with sufficient capacity |
| IAM policies | Possible, yet sensitive | Never restore credentials revoked for compromise |
| Secret versions | Conditionally | Credential still active/unrevoked; security permits |
| Database schema | Depends on migration | May be irreversible or need forward migration |
| Database data | Not automatically | Restore/repair carries RPO, consistency, and loss risks |
| Queue/event messages | Usually cannot erase emitted effects | May need replay/compensation per semantics |
| External payments/actions | Usually cannot undo directly | Requires compensation/refunds/reconciliation |
| Infrastructure resources | Resource-dependent | Stateful disks, network/IPs, identities, quotas |
| Policy revisions | Possible, separate governance | Never weaken guardrails just to run old code |
| Runtime secret mounts | Reload-dependent | Must observe actual loaded version |

### 5.1. Rollback Must Declare Its Scope

An action may be:
- **Artifact-only rollback:** keep current config, revert digest.
- **Config-only rollback:** keep current digest, revert config revision.
- **Combined rollback:** revert both digest and config to a known-good pair.
- **Traffic rollback:** shift routing back to the older pool without immediately changing desired artifacts.
- **Data restore/repair:** separate workflow, approvals, and RPO/RTO.

The IDP must display exact scope beforehand so developers are never surprised.

## 6. Classifying Changes by Reversibility

| Class | Characteristics | Examples | Appropriate action |
| --- | --- | --- | --- |
| **Reversible** | Restoring prior revision causes no data/contract loss | Code-only image swap, safe timeout tuning | Validated rollback |
| **Conditionally reversible** | Reversible only if prerequisites hold | DB expand migration, IAM binding, secret rotation | Compatibility checks/approval |
| **Compensatable** | Side effects happened, yet compensating actions exist | Payment/refund, sent notifications/events | Compensation workflow |
| **Irreversible** | Cannot practically undo | External action executed, unbacked-up data deleted | Forward-fix/restore/recovery plan |
| **Unknown** | Insufficient evidence to classify | Migration script lacks metadata | Block automated rollback, require review |

### 6.1. Reversible Does Not Mean Risk-Free

Reverting an image digest is operationally reversible, yet the older image might harbor a revoked CVE or data incompatibility. Evaluate current live state, not just operation type.

### 6.2. Never Infer Reversibility from Migration Filenames

A migration named <code>add-column</code> might be safe; one named <code>cleanup</code> might drop data. Inspect contract/migration metadata and actual changes. Without metadata, never classify a migration reversible automatically.

### 6.3. Design Reversibility Before Release

Every change should declare:
- Modified components.
- Backward/forward compatibility.
- Migration/side-effect class.
- Rollback target or forward-fix strategy.
- Data backup/restore requirements.
- Owner and approvals.
- Rollback support window.

You cannot bolt on clean rollback after dropping columns or emitting non-idempotent messages.

## 7. Risk Assessment: Surfacing Risks Before Executing Rollback

The IDP should generate a grounded **risk summary**, not just a numeric score.

### 7.1. Risk Dimensions

1. **Artifact risk:** does D1 have new CVEs, revoked signatures, unsupported architectures, or missing registry objects?
2. **Config risk:** does P18 match current policies, secret refs, and runtime dependencies?
3. **Data risk:** is the live schema compatible with older code? Is there data-loss or migration-revert risk?
4. **Side-effect risk:** which messages, payments, emails, or external calls already executed?
5. **Security risk:** does the older version reintroduce known flaws or revoked privileges?
6. **Operational risk:** are target capacity, registry mirrors, CD controllers, and rollback paths available?
7. **Blast radius:** one pod, one region, one tenant, or all of production?
8. **Recovery risk:** could rollback prolong downtime or worsen state?
9. **Evidence confidence:** is known-good evidence complete and fresh?
10. **Business risk:** in-flight transactions, data consistency, customer impact?

### 7.2. Illustrative Risk Matrix

| Risk | Low | Medium | High |
| --- | --- | --- | --- |
| Artifact | Digest present, verified, no new critical findings | Evidence needs refresh | Digest unverified or signer compromised |
| Config | Revision compatible | Some bindings need review | Secrets/IAM/network invalid |
| Data | Expand-only, backward-compatible | Migration ran, needs check | Destructive migration/data corruption |
| Side effects | Zero external writes | Events need reconciliation | Irreversible payments/external actions |
| Runtime | Known-good capacity intact | Targets shifted | Target/revision unavailable |
| Security | Current policy permits | Older version needs CVE waiver | Hard-deny/compromised artifact |
| Observability | Health/data complete | One source stale | Outcome unverifiable |

### 7.3. Risk Scores Inform Decisions Without Overriding Hard Gates

Scores can require extra approvals or canarying, yet hard denies—digest mismatches, compromised signers, missing authz, data-loss risks—must never be masked by a low average score.

### 7.4. Risk Summaries Must Report Confidence

Example:

~~~text
Rollback target: D1 + P18 → production
Artifact: verified, registry object present
Config: revision exists; secret binding V4 not currently validated
Database: schema S8; D1 compatibility UNKNOWN
External effects: 12 booking events published since D2 rollout
Security: D1 has no current critical finding; scan refreshed 10 minutes ago
Runtime capacity: old revision can be restored in one region
Decision: NEEDS_REVIEW
Primary risk: D1 may not be compatible with schema S8
~~~

Illustrative output. Concrete details tell operators what is known, what is unknown, and what to check next—far more helpful than "risk: medium."

## 8. Known-Good Revisions: Selecting the Right Recovery Target

A portal can list prior deployment revisions:

| Revision | Artifact | Config | Observed outcome | Current eligibility |
| --- | --- | --- | --- | --- |
| R41 | D1 | P18 | Healthy, 3/3 replicas | Needs compatibility recheck |
| R42 | D2 | P19 | Degraded, canary 10% | Current |
| R40 | D0 | P17 | Healthy at prior time | Artifact scan stale |
| R39 | D-1 | P16 | Failed rollout | Not recommended |

### 8.1. Do Not Blindly Pick "The Immediately Prior Version"

The immediately prior version may have failed too, or an older one may carry critical vulnerabilities. Recommend revisions **observed healthy AND currently eligible**, not merely ordered by timestamp.

### 8.2. What Belongs in a Known-Good Record?

- Component and environment.
- Artifact digest and registry location.
- Configuration revision and resolved refs.
- Known database/schema/migration level.
- Permitted feature flag/secret binding metadata.
- Release policy/approvals.
- Runtime revision, traffic scope, health evidence, and timestamps.
- Known constraints (unsupported regions, architectures, dependencies).
- Artifact retention/availability status.

### 8.3. Historical Success Does Not Guarantee Current Eligibility

Digest D1 may have been Ready before being quarantined for a CVE. Secret V4 may be revoked. Config P18 may reference a deleted endpoint. The rollback service must **re-evaluate** targets against active policies and live state.

### 8.4. When No Known-Good Target Exists

Never guess targets from mutable tags or cached node images. Offer alternative paths: pause rollout, disable feature, forward-fix, restore backup, or escalate. The portal must state clearly that **no verified revision is available for automated rollback**.

## 9. Pre-Rollback Compatibility Gates

Compatibility checks evaluate key pairings:

| Pair | Question |
| --- | --- |
| Artifact ↔ Database schema | Can older code safely read/write the live schema? |
| Artifact ↔ Event contract | Do consumers/producers understand current event versions? |
| Artifact ↔ Config | Are env vars, feature flags, and config keys compatible? |
| Artifact ↔ Secrets | Are credentials/secret versions still valid and authorized? |
| Artifact ↔ Runtime | Do base runtime, CPU architecture, OS/libs, and admission still allow it? |
| Artifact ↔ Dependencies | Are current API/queue/DB versions compatible? |
| Config ↔ Environment | Do network, IAM, quotas, endpoints, and regions still exist? |
| Data ↔ App behavior | Can older code safely process newly transformed data? |
| Rollout ↔ Traffic | Does the older revision have capacity and valid routing/ingress? |
| Security ↔ Current policy | Is the older artifact/config still permitted to run? |

### 9.1. Prepare Compatibility Matrices Upfront

Example:

~~~text
Application D1 supports:
  database schema S7, S8
  event contract v2, v3
  secret binding contract v4, v5
  runtime profile linux/amd64
  config schema P17-P19

Application D2 supports:
  database schema S8
  event contract v3
  secret binding contract v5
  runtime profile linux/amd64, linux/arm64
  config schema P19-P20
~~~

Illustrative contract. When rolling back D1 against schema S8, the matrix indicates potential compatibility, yet migration/data semantics still need verification.

### 9.2. Compatibility Evidence

Sources include:
- Automated schema compatibility checks.
- Producer/consumer contract tests.
- Migration metadata and pre/post checks.
- Artifact metadata listing supported config/API versions.
- Staging rollback rehearsals.
- Runtime capability discovery.
- Data validation/checksum/consistency checks.

Never treat a developer-supplied <code>rollbackSupported=true</code> Boolean as sufficient proof.

### 9.3. Unknown Compatibility Must Trigger Review

If it is unknown whether D1 can read S8, never auto-roll back just because D1 used to be Ready. Return <code>CompatibilityUnknown</code> and route to data/service owners for review or forward-fix.

## 10. Database Migrations: The Primary Limit on Rollback

Database schemas and data evolve independently from application artifacts. Reverting code never reverts database schemas automatically.

### 10.1. Expand → Migrate → Contract

A standard pattern preserving backward compatibility:

1. **Expand:** add nullable columns/tables/indexes so older code still runs cleanly.
2. **Deploy compatible application:** new app supports dual reading/writing.
3. **Migrate data:** backfill/dual-write/validate per plan.
4. **Switch behavior:** shift traffic/features to the new structures.
5. **Contract:** drop old fields/structures only after old consumers no longer depend on them.

Application rollback stays viable during expand; after destructive contract steps, older code often cannot run.

### 10.2. Migration Classes

| Class | Example | Rollback viability |
| --- | --- | --- |
| Additive | Add nullable column/table | Usually compatible if old code ignores it |
| Backfill | Copy/transform data | Needs idempotency and validation |
| Dual-write | Write both old/new schemas | Needs source-of-truth and consistency rules |
| Compatibility rename | Add new name, dual-read, retire old later | Reversible across phased steps |
| Destructive drop | Drop column/table | Usually unsafe to roll back app without restore |
| In-place data rewrite | Overwrite existing values | May lose prior representations |
| Index/constraint change | Add/drop index/constraint | Depends on locks, availability, data validity |

### 10.3. Down-Migration Scripts May Be Irreversible

A down migration containing <code>DROP COLUMN</code> cannot recover deleted data. Even when up migrations are idempotent, down migrations often cannot reconstruct old values. Migration documentation must state this explicitly.

### 10.4. Backup Restores Involve RPO/RTO

- **RPO:** maximum acceptable data loss window.
- **RTO:** target time to restore service.
- Backup point and transactional consistency.
- Transaction logs / point-in-time recovery where supported.
- Data written after the backup and how to reconcile it.
- Owner sign-off on data loss or duplicate records.
- Pre-traffic data validation.

Never trigger automatic production database restores merely because an app rollback is incompatible.

## 11. Events, Queues, and External Side Effects

Applications emit events, send emails, capture payments, and invoke partner APIs before errors are detected.

### 11.1. Actions That Cannot Be "Un-Sent"

- Emails/SMS already delivered.
- Captured payments.
- Webhooks delivered to partners.
- Events already processed by consumers.
- Bookings/records committed in downstream systems.
- Downloaded/synced files.
- Notifications displayed to users.

Rolling back code does not erase these actions.

### 11.2. Compensation Workflows

Reversing compensatable side effects requires business workflows:
- Issue payment refunds.
- Cancel bookings per business rules.
- Emit correction/compensating events.
- Reconcile duplicate processing.
- Flag items for manual resolution.
- Coordinate with downstream owners.

This is **compensation**, not a technical deployment rollback.

### 11.3. Queue Consumers and Replay

Reverting a consumer image to D1 does not undo processed messages. Blind replay causes duplicate side effects unless consumers are idempotent. Before replaying:
- Identify exact offsets/checkpoints.
- Verify idempotency keys.
- Bound message ranges.
- Isolate poison messages.
- Protect downstream rate/capacity.
- Record audits and owners.

### 11.4. Event Schema Compatibility

New producers may emit v3 events while older consumers only parse v2. Rolling back consumers without preserving compatibility stalls queues or drops events. Enforce contract versioning before release.

## 12. Secrets, Certificates, and Identities

Secret rotations and credential revocations often cannot revert safely.

### 12.1. Revoked Secrets Cannot Simply "Revert to Old Version"

If V4 was revoked due to a leak, rolling back to config P18 referencing V4 reopens the compromise. Security revocations remain authoritative; deployment rollbacks must never resurrect revoked credentials.

### 12.2. Certificate/Key Rotation

Older certificates may be expired or revoked. Check client/server compatibility, trust bundles, and overlap windows; older binaries might also lack support for newer cryptographic algorithms.

### 12.3. Identity Policies

IAM permissions may have tightened post-release. Never restore an old revision demanding revoked admin permissions; re-evaluate workload identities against active policy.

### 12.4. Store Only Safe Metadata

Known-good records can track secret reference/version IDs and observation timestamps without storing plaintext secrets. Confirm which version workloads actually loaded where safe observation exists.

## 13. Configuration and Infrastructure Rollbacks

### 13.1. Config-Only Rollback

If artifact D2 is healthy while config P19 broke things, reverting to P18 carries lower risk—provided you check:
- Does D2 support config schema P18?
- Are secret refs still valid?
- Did network/IAM policies change independently?
- Do feature flags trigger side effects?
- Has dynamic config propagated to all instances?

### 13.2. Infrastructure as Code

Reverting an IaC commit does not guarantee cloud resources return identically:
- Provider defaults/API versions may have shifted.
- Resources may have been replaced or destroyed.
- Static IPs, identities, or certificates may differ.
- Stateful disks/volumes follow separate data lifecycles.
- Managed external services may forbid downgrades.

Inspect plans/diffs and review carefully—especially before destructive operations.

### 13.3. Never Roll Back Platform Security Policies for an App

If current policy bans privileged containers, rolling back an old app image must never relax security policies to let it run. Fix the app/config or forward-fix to comply.

### 13.4. Resource Ownership

Resources may be owned by Terraform, GitOps, operators, or cloud APIs. Rollbacks must execute through the authoritative writer rather than direct runtime patches causing drift.

## 14. When to Roll Back vs When to Roll Forward

| Condition | Typical path | Rationale |
| --- | --- | --- |
| Code regression, known-good compatible with data/config | Roll back artifact | Restores proven behavior |
| Broken config, healthy artifact | Roll back config | Avoids unnecessary code swaps |
| Faulty feature flag, safe to toggle off | Disable feature | Fast blast-radius reduction |
| Destructive DB schema, old app incompatible | Roll forward/compatibility fix | Rollback worsens failure |
| Older artifact has critical CVE/compromised signer | Do not roll back to older artifact | Active security policy blocks it |
| Data corruption already occurred | Data repair/restore + app fix | Code rollback does not fix data |
| External payments/emails already sent | Compensation/reconciliation | Side effects cannot be un-sent |
| Target infrastructure failing | Mitigate infra/traffic | App revision may not be root cause |
| Insufficient evidence | Pause/incident review | No basis for automated rollback |
| Canary failing prior to expansion | Stop/abort canary; keep traffic on old | Contains blast radius |

### 14.1. Rollback Is One Option in Incident Response

Base decisions on:
- User impact.
- Causality confidence.
- Known-good availability.
- Compatibility/data safety.
- Security policy.
- Recovery time.
- Blast radius and stopability.
- Authorized decision owners.

### 14.2. Roll Forward Can Be Safer

If D1 cannot read schema S8 while D2 has a logic bug, shipping a hotfix D3 compatible with S8 can be safer. The IDP should present options and trade-offs rather than assuming Rollback is always safest.

### 14.3. Pause Before Deciding

During canaries, pause traffic expansion or halt rollout first. Pausing freezes blast radius for investigation without curing errors already hitting canary traffic—display traffic scope and next actions clearly.

## 15. Controlled Rollback Workflow

~~~mermaid
flowchart TD
    INCIDENT["Incident / rollback request"] --> IMPACT["Assess impact and current revision"]
    IMPACT --> TARGET["Select known-good digest + config"]
    TARGET --> COMPAT["Check data, secrets, dependencies, policy"]
    COMPAT --> SAFE{"Rollback safe and authorized?"}
    SAFE -->|"No / Unknown"| ALT["Pause / forward-fix / restore / expert review"]
    SAFE -->|"Yes"| PLAN["Create rollback plan and decision"]
    PLAN --> APPROVE["Approval / break-glass if required"]
    APPROVE --> DISPATCH["Create new deployment operation"]
    DISPATCH --> TRAFFIC["Canary / traffic shift / progressive rollback"]
    TRAFFIC --> VERIFY["Verify observed revision and SLOs"]
    VERIFY --> GOOD{"Recovery criteria met?"}
    GOOD -->|"Yes"| CLOSE["Record outcome and close"]
    GOOD -->|"No"| ESC["Stop, escalate, forward-fix, or alternate recovery"]
~~~

### 15.1. Step 1 — Establish Current State

Fetch desired/effective/observed artifact, config, runtime revision, rollout state, and traffic split—never rely solely on the latest deploy request.

### 15.2. Step 2 — Select Known-Good Target

Choose a revision with verified healthy digest/config/data context. Confirm artifact exists, mirror/pull permissions work, signatures/provenance hold, and current eligibility passes.

### 15.3. Step 3 — Evaluate Risks and Compatibility

Check DB schemas, migrations, event contracts, secret versions, IAM, networking, runtime architecture, dependencies, and security policies. Surface all Unknowns.

### 15.4. Step 4 — Choose Scope and Approval

Select artifact-only, config-only, combined, traffic-only, or compensation/restore. Confirm target regions/tenants, approvers, incident reference, and change window.

### 15.5. Step 5 — Execute Through Authoritative Writer

GitOps: open a new desired-state change/revert commit in the authoritative repo. Deployment API: submit a typed rollback intent to the backend. Never patch outside the chosen writer.

### 15.6. Step 6 — Observe and Verify

Confirm live digest/config, rollout completion, traffic routing, SLIs/SLOs, data integrity, and downstreams. Never mistake HTTP 202, Git merge, or controller sync for confirmed recovery.

### 15.7. Step 7 — Record and Learn

Log reason, risk assessment, approvals, target, operation, observed outcome, side effects, and follow-ups. Update runbooks and compatibility metadata whenever new limits surface.

## 16. Rollback Plans and Preflight Checks

Generate a rollback plan before dispatch:

~~~yaml
apiVersion: idp.example/v1
kind: RollbackPlan
metadata:
  id: booking-prod-rollback-plan-42
spec:
  componentRef: component:org-rental/booking-api
  environmentRef: environment:org-rental/production
  currentRevisionRef: deployment-revision:org-rental/booking-prod-42
  targetRevisionRef: deployment-revision:org-rental/booking-prod-41
  scope:
    artifact: true
    configuration: true
    traffic: true
    databaseRestore: false
  compatibility:
    databaseSchemaCheck: Passed
    eventContractCheck: Passed
    secretBindingCheck: NeedsReview
    currentSecurityPolicy: Passed
  risks:
    - code: SECRET_VERSION_REVOKED
      severity: High
      status: Open
      message: "Known-good revision references a credential version that is no longer active."
  decision:
    phase: NeedsReview
  rollbackStrategy:
    rolloutProfileRef: rollout-profile:org-rental/production-progressive
status:
  phase: Draft
~~~

Illustrative data. Because secret binding is NeedsReview with a High finding, the plan is ineligible for automatic dispatch.

### 16.1. Preflight Checklist

- Current observed revision matches the failing target.
- Target digest exists in registry/mirrors and passes verification.
- Target config revision still exists.
- Live database schema is compatible.
- Migration/data side effects assessed.
- Target secrets/certificates/IAM remain valid.
- Event/queue/payment compensation planned.
- Capacity/traffic routing can restore cleanly.
- Current security policy permits the target.
- Valid approval/incident authorization obtained.
- Rollback operation is idempotent with correlation.
- Monitoring/verification criteria are ready.

### 16.2. Preflight Cannot Predict Everything

Passing preflight lowers verifiable risk without guaranteeing perfection. Rollbacks still need active observation and stop conditions throughout rollout.

## 17. Surfacing Risk Summaries to Developers and Approvers

Never show only <code>Rollback available</code>. A useful summary displays:

~~~text
Rollback target: booking-api / production
Current: D2 + P19 / revision R42 / degraded
Target:  D1 + P18 / revision R41 / historically healthy

Artifact D1:
  Registry object: present
  Digest/provenance: verified
  Current security policy: eligible

Configuration P18:
  Revision: available
  Secret binding: V4 revoked
  Database compatibility: verified for schema S8

Data / side effects:
  Migration M8: additive
  Published events: 12, replay/compensation not required
  Payment side effects: none observed

Operational:
  Target capacity: available in region A
  Region B: registry mirror pending
  Rollout strategy: canary then progressive
  Expected limitation: region B rollback waits for mirror verification

Decision: BLOCKED until secret binding is replaced
Next action: create compatible config revision P18a
Owner: team-rentals + secret platform
~~~

Hypothetical example. Explicit reasoning shows users exactly why a historically healthy version cannot simply be redeployed verbatim.

### 17.1. Risks and Limitations Must Be Structured Data

Every finding should carry:
- Stable reason code.
- Severity/impact.
- Evidence/source.
- Confidence: Confirmed, Suspected, Unknown.
- Scope (artifact/config/region/data).
- Owner.
- Remediation/next action.
- Waiver/approval requirements where allowed.

### 17.2. Never Let Risk Scores Mask Blockers

When a credential is revoked, surface it clearly. An average "low risk" score must never hide a hard blocker.

## 18. Self-Service Rollback APIs

Illustrative endpoints:

~~~http
GET  /api/v1/deployments/{deploymentId}/revisions
POST /api/v1/rollback-plans
GET  /api/v1/rollback-plans/{planId}
POST /api/v1/rollback-plans/{planId}:evaluate
POST /api/v1/rollback-operations
GET  /api/v1/rollback-operations/{operationId}
POST /api/v1/rollback-operations/{operationId}:cancel
~~~

### 18.1. Creating a Rollback Plan

~~~http
POST /api/v1/rollback-plans HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: booking-prod-rollback-r42-to-r41

{
  "componentRef": "component:org-rental/booking-api",
  "environmentRef": "environment:org-rental/production",
  "currentRevisionRef": "deployment-revision:org-rental/booking-prod-42",
  "targetRevisionRef": "deployment-revision:org-rental/booking-prod-41",
  "scope": {
    "artifact": true,
    "configuration": true,
    "traffic": true,
    "databaseRestore": false
  },
  "incidentRef": "incident:org-rental/inc-2026-042"
}
~~~

### 18.2. Evaluating Before Dispatch

~~~http
POST /api/v1/rollback-plans/booking-prod-rollback-plan-42:evaluate HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~json
{
  "planRef": "rollback-plan:org-rental/booking-prod-rollback-plan-42",
  "decision": "NeedsReview",
  "checks": [
    {"name": "artifact-availability", "status": "Passed"},
    {"name": "database-compatibility", "status": "Passed"},
    {"name": "secret-binding", "status": "Failed", "reason": "SECRET_VERSION_REVOKED"},
    {"name": "current-security-policy", "status": "Passed"}
  ],
  "nextActions": [
    {
      "action": "CREATE_COMPATIBLE_CONFIG",
      "label": "Create a configuration revision using an active secret version"
    }
  ]
}
~~~

### 18.3. Dispatching Rollback

Only after the plan passes checks and required approvals:

~~~http
POST /api/v1/rollback-operations HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: booking-prod-rollback-r42-to-r41-final

{
  "rollbackPlanRef": "rollback-plan:org-rental/booking-prod-rollback-plan-42",
  "expectedCurrentRevision": "deployment-revision:org-rental/booking-prod-42",
  "approvalRef": "approval:org-rental/incident-rollback-42"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/v1/rollback-operations/rollback-op-42

{
  "operationId": "rollback-op-42",
  "phase": "Dispatching",
  "targetRevisionRef": "deployment-revision:org-rental/booking-prod-41"
}
~~~

HTTP 202 only confirms request acceptance. Monitor dispatch, rollout, and runtime verification.

### 18.4. Never Let Clients Submit Outcomes

Fields like <code>compatibilityPassed</code>, <code>riskAccepted</code>, <code>databaseSafe</code>, and <code>rollbackSucceeded</code> belong solely to authoritative systems. Clients send intents and references; backends resolve and persist decisions.

## 19. State Machine for Rollback Operations

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Assessing
    Assessing --> NeedsReview: Risk or compatibility unknown
    Assessing --> Blocked: Hard incompatibility
    Assessing --> AwaitingApproval: Approval required
    Assessing --> ReadyToDispatch: Checks passed
    NeedsReview --> Assessing: Evidence or config updated
    AwaitingApproval --> Assessing: Approval recorded and revalidated
    AwaitingApproval --> Rejected: Approval denied
    ReadyToDispatch --> Dispatching
    Dispatching --> Progressing: Backend acknowledged
    Dispatching --> Unknown: Dispatch result uncertain
    Progressing --> Verifying: Target revision observed
    Verifying --> Succeeded: Recovery criteria met
    Verifying --> Degraded: Partial recovery
    Progressing --> Failed: Execution failed
    Unknown --> Progressing: Reconciled
    Degraded --> Assessing: New recovery action
    Blocked --> [*]
    Rejected --> [*]
    Succeeded --> [*]
    Failed --> [*]
~~~

### 19.1. Key States

- **Requested:** caller requested rollback.
- **Assessing:** resolving target, compatibility, risks, and current policy.
- **NeedsReview:** Unknown/High-risk conditions require human review.
- **Blocked:** hard constraint forbids execution.
- **AwaitingApproval:** waiting for authorized approval.
- **ReadyToDispatch:** preflight passed within scope.
- **Dispatching/Progressing:** backend executing.
- **Verifying:** runtime switched revision; checking health/data.
- **Succeeded:** recovery criteria satisfied.
- **Degraded:** partial recovery with remaining issues.
- **Unknown:** backend/runtime state unverified.
- **Failed:** operation failed per contract.

### 19.2. Do Not Conflate Failed with Blocked

Blocked means policy/compatibility prevented starting; Failed means execution ran and failed. Distinguishing them identifies the proper owner and next action.

### 19.3. Cancellation Does Not Automatically Reverse State

Canceling an in-flight rollback can leave a partial rollout applied. Surface backend capabilities, current state, and next actions; if unsupported, return an explicit capability error.

## 20. GitOps Rollback: Creating a New Desired Revision

Under GitOps, rollback is typically a **new commit** pointing desired manifests back to the target artifact/config.

~~~mermaid
sequenceDiagram
    actor Owner as Service Owner
    participant IDP as IDP
    participant POL as Rollback Policy
    participant GIT as GitOps Repository
    participant CD as Reconciler
    participant RUN as Runtime
    Owner->>IDP: Request rollback R42 → R41
    IDP->>POL: Verify target and compatibility
    POL-->>IDP: Allowed + approvalRef
    IDP->>GIT: Create rollback PR/commit for D1 + P18a
    GIT->>GIT: Review/merge under emergency policy
    GIT-->>CD: New desired revision G43
    CD->>RUN: Reconcile D1 + P18a
    RUN-->>CD: Observed digest/config/health
    CD-->>IDP: Sync, rollout, and health status
    IDP-->>Owner: Rollback outcome + audit
~~~

### 20.1. Never Reset or Rewrite Git History

Revert commits or open new commits preserving the broken release, rollback decision, and target revision. Never force-push to erase evidence of what happened.

### 20.2. Verify Final Diff

Rollback PRs must pin verified digest D1 and config P18a/P18. If edited after policy evaluation, revalidate prior to merge/dispatch.

### 20.3. Emergency GitOps Path

Some organizations allow governed break-glass direct commits during incidents. Log incident ref, actor, scope, reason, and post-incident review—then synchronize desired source and ownership. Never patch the cluster outside Git only for the controller to revert it.

## 21. Deployment API Rollback

With a Deployment API backend, rollback can:
- Invoke a native rollback endpoint targeting a revision ID.
- Submit a new DeploymentIntent pinning D-old + P-old.
- Trigger a traffic shift back to the prior pool.
- Open a new operation referencing the known-good revision.

### 21.1. Check Native Semantics

A native <code>rollback</code> call might revert only the deployment spec without reverting databases, configs, or secrets. Inspect backend contracts and record exactly which components the operation changes.

### 21.2. Idempotency and Optimistic Concurrency

Requests should supply:
- <code>Idempotency-Key</code> scoped by caller/tenant/target.
- <code>expectedCurrentRevision</code> to avoid rolling back over a newer live change.
- Evaluated <code>rollbackPlanRef</code>.
- <code>approvalRef</code> when required.
- <code>incidentRef</code> and reason.
- Native operation correlation.

### 21.3. Post-Dispatch Timeouts

If the IDP drops connection after the backend accepted rollback, never blindly resend. Query by operation/correlation and mark <code>Unknown</code> until reconciled. Never promise exactly-once unless supported by the backend.

## 22. Progressive Rollback and Traffic Shifting

Not every rollback must flip 100% of traffic instantaneously. Traffic can shift gradually or restore one slice first to confirm stability.

### 22.1. Example Strategies

| Strategy | When used | Limitations |
| --- | --- | --- |
| Stop rollout | Canary still expanding | Does not cure errors on active canary slice |
| Traffic shift | Old revision still warm and healthy | Must check capacity/routing |
| Rolling rollback | Gradually replace replicas | Coexistence of two code versions |
| Blue/green switchback | Two pools active | Still requires data/schema compatibility |
| Region-by-region | Independent regions | Cross-region data/replication lag |
| Feature disable | Fault isolated behind flag | Previously emitted side effects stay |

### 22.2. Traffic Shifting Leaves Desired Artifact Unchanged

Routing can divert back to D1 while desired deployment stays D2 depending on architecture. The portal must distinguish **traffic target** from **desired workload revision** and reconcile afterward.

### 22.3. Capacity and Session State

An older pool may lack capacity if previously scaled down, or session/cache keys may have changed format. Before switchback, verify compute capacity, connection pools, cache key/schema compatibility, and routing.

### 22.4. Canary Rollback

When canary D2 fails:
1. Pause traffic expansion.
2. Drain or cut traffic off D2 per policy.
3. Confirm D1 is healthy with sufficient capacity.
4. Audit data/events emitted by D2.
5. Shift traffic and observe.
6. Then update desired state to remove D2.
7. Document outcomes and root causes.

## 23. Multi-Region and Multi-Tenant Rollbacks

Releases may span regions or tenants running different revisions and data states.

### 23.1. Do Not Roll Back Globally Over One Failing Region

Assess:
- Affected region and traffic share.
- Live digest/config per region.
- Database replication lag/consistency.
- Regional registry mirror availability.
- Regional secrets/certificates.
- Cross-region routing/failover.
- Data residency and policies.

### 23.2. Regional Rollback Records

Track target region, current/target revisions, traffic scope, and observed outcomes individually. Never mark <code>RollbackSucceeded=True</code> globally while region B still runs D2.

### 23.3. Tenant-Specific Rollouts

When specific tenants receive canaries, preserve tenant → revision mappings. Traffic shifts must respect tenant isolation, authorization, and impact summaries.

### 23.4. Dependency Consistency

Rolling back app code in region A while a global database/shared queue moved forward can break contracts. Maintain compatibility matrices and coordinated recovery plans.

## 24. Post-Rollback Verification: What Recovery Actually Means

A rollback operation succeeds only when **defined recovery criteria** are verified—not merely when the controller applies the target.

### 24.1. Post-Rollback Checks

- Observed artifact digest matches target.
- Configuration revision and effective policy match plan.
- Replica/instance rollout satisfies criteria.
- Traffic routing shifted per scope.
- Application probes/readiness pass.
- Error rates, latency, and throughput return to target.
- Business transactions succeed.
- Database integrity and migration consistency confirmed.
- Queue lag, retries, and dead-letter queues stabilize.
- External dependency/partner effects reconciled.
- No new security policy violations.
- Fresh observations cover the exact region/tenant.

### 24.2. Define Recovery Criteria Upfront

Example:

~~~yaml
recoveryCriteria:
  targetArtifactObserved: true
  targetConfigObserved: true
  rolloutComplete: true
  minimumHealthyCapacity: production-standard
  applicationHealth:
    required: true
    profileRef: health-profile:org-rental/booking-prod
  dataIntegrityCheck:
    required: true
    verificationRef: data-check:org-rental/booking-42
  observationFreshness:
    maxAgeSeconds: 60
~~~

Illustrative values; criteria and freshness must align with monitoring cadence and service SLOs rather than a one-size-fits-all number.

### 24.3. Healthy Does Not Mean Incident Closed

Traffic may recover while data repairs, reconciliations, or security follow-ups continue. Separate <code>RuntimeRecovered</code>, <code>BusinessRecovered</code>, and <code>IncidentClosed</code>.

### 24.4. Unknown After Rollback

If the CD API disconnects while runtime telemetry looks healthy, rollout status is Unknown even while app health is Healthy. Never collapse into RollbackSucceeded; reconcile sources before closing.

## 25. Error Taxonomy and Next Actions

| Reason code | Meaning | Next action |
| --- | --- | --- |
| <code>KNOWN_GOOD_NOT_FOUND</code> | No suitable target revision exists | Pick alternate target/forward-fix |
| <code>ARTIFACT_NOT_AVAILABLE</code> | Digest missing from registry | Check retention/replication |
| <code>ARTIFACT_REVOKED</code> | Artifact quarantined/revoked | Do not roll back to this artifact |
| <code>CONFIG_REVISION_MISSING</code> | Target config missing | Restore/build compatible config |
| <code>DATABASE_COMPATIBILITY_UNKNOWN</code> | Unverified if old app runs on new schema | Data owner review/test |
| <code>DATABASE_INCOMPATIBLE</code> | Schema/data incompatible | Forward-fix/restore plan |
| <code>SECRET_VERSION_REVOKED</code> | Target credential invalid | Create config using active secret |
| <code>EVENT_COMPATIBILITY_FAILED</code> | Consumer/producer mismatch | Contract/compensation plan |
| <code>EXTERNAL_SIDE_EFFECT_UNCOMPENSATED</code> | Unreconciled side effects exist | Business reconciliation |
| <code>ROLLBACK_NOT_AUTHORIZED</code> | Caller lacks permissions | Request authorized owner |
| <code>APPROVAL_REQUIRED</code> | Needs incident/change approval | Request approval |
| <code>APPROVAL_EXPIRED</code> | Decision expired | Re-evaluate/re-approve |
| <code>POLICY_DENIED</code> | Target violates current policy | Pick compliant option |
| <code>EXPECTED_REVISION_CONFLICT</code> | Current deployment shifted | Re-read and rebuild plan |
| <code>REGISTRY_PULL_DENIED</code> | Runtime cannot pull target | Fix scoped permission |
| <code>ROLLBACK_DISPATCH_UNKNOWN</code> | Unclear if backend accepted request | Correlation lookup/reconcile |
| <code>ROLLBACK_PARTIAL</code> | Only part of target reverted | Assess scope, continue/stop |
| <code>ROLLBACK_HEALTH_FAILED</code> | Target failed health gates | Stop/escalate/forward-fix |
| <code>DATA_RESTORE_REQUIRED</code> | App rollback insufficient | Data recovery workflow |
| <code>OBSERVATION_STALE</code> | No current live status | Reconcile/query sources |

### 25.1. Illustrative Error Envelope

~~~json
{
  "error": {
    "code": "DATABASE_COMPATIBILITY_UNKNOWN",
    "category": "rollback-safety",
    "message": "Cannot verify whether the older artifact is compatible with the live database schema.",
    "retryable": false,
    "currentRevisionRef": "deployment-revision:org-rental/booking-prod-42",
    "targetRevisionRef": "deployment-revision:org-rental/booking-prod-41",
    "evidenceRefs": [
      "migration:org-rental/booking-m8",
      "schema:org-rental/booking-s8"
    ],
    "nextActions": [
      {
        "action": "RUN_COMPATIBILITY_CHECK",
        "label": "Run application compatibility checks against the live schema"
      },
      {
        "action": "REQUEST_DATA_OWNER_REVIEW",
        "label": "Request data owner review of the migration"
      }
    ],
    "requestId": "req-rollback-42"
  }
}
~~~

### 25.2. Distinguish Retryable Errors

Registry timeouts can retry with backoff; compatibility failures never resolve via retries. Dispatch Unknown needs native lookups; policy Denies require authorized changes. Include <code>retryable</code>, reasons, owners, and next actions.

## 26. Retention: Preserving Enough Revisions to Recover

Rollbacks work only if artifacts, configs, and evidence remain available.

### 26.1. Dependency-Aware Retention

Retain:
- Currently running digests.
- Known-good rollback candidates within recovery windows.
- Corresponding config revisions and Git commits.
- Provenance, signatures, SBOMs, and test evidence.
- Release/approval/exception records.
- Migration metadata and recovery artifacts.
- Backups/snapshots/logs per data policy.

### 26.2. Garbage Collection Must Honor Rollback Holds

Never delete an artifact merely because tags moved away if deployments or rollback plans still reference it. GC must check:
- Active deployment references.
- Known-good holds.
- Pending rollback operations.
- Release/incident/legal retention.
- Registry replication state.
- Policy expirations.

### 26.3. Do Not Retain Everything Forever

Retention carries storage cost and privacy/compliance bounds. Set horizons by service criticality, RTO, rollback windows, audit obligations, and data classification. Once expired, the portal must state clearly that direct rollback is no longer available.

### 26.4. Recoverability Drills

Periodically test pulling older digests, resolving config revisions, restoring deployment metadata, and verifying backups. A catalog entry pointing to a GC'd blob is not real recoverability.

## 27. Authorization, Approvals, and Break-Glass

Production rollback is a sensitive operation. Separate permissions by action:

| Action | Eligible principal |
| --- | --- |
| View revisions/risk summaries | Component/environment viewer |
| Create rollback plan | Service owner/on-call |
| Run compatibility checks | Trusted platform/data adapters |
| Approve production rollback | Incident/change authority per policy |
| Dispatch rollback | Deployment authority/authorized operator |
| Restore database | Data owner/DB operator via dedicated workflow |
| Revoke/override security findings | Security authority within permitted scope |
| Close incident | Incident commander/owner |

### 27.1. Never Use One "Rollback Admin" Role for Everything

Someone authorized to deploy images should not automatically restore databases or resurrect revoked secrets. Scope by action and resource.

### 27.2. Break-Glass

During emergencies requiring rapid action:
- Require incident ID and reason.
- Bound component/environment/region/artifact/config scope.
- Enforce short TTL and auto-revocation.
- Require approval or post-incident audit per emergency policy.
- Audit all commands/decisions.
- Mandate post-incident review and remediation.
- Never bypass integrity/authorization constraints without extraordinary governance.

### 27.3. Disallow Self-Approval by Requesters

Separation of duties may require requester and approver to differ for production/data-impacting rollbacks. When small on-call teams lack a second person, emergency policy must mandate post-incident review rather than silently granting self-approval.

## 28. Auditing and Accountability

Every rollback record must answer:

- Who requested it, and under which reason/incident?
- Which current observed revision is being replaced?
- What is the target digest/config/data context?
- Which known-good evidence supported the choice?
- What compatibility checks and risk findings ran?
- Which policy version and decision applied?
- Who approved it, under what scope and expiry?
- Which backend executed it, and what is the native operation ID?
- Which traffic/regions/tenants changed?
- Did runtime, data, and SLOs recover?
- Which side effects still need compensation?
- Who closed the incident, and what follow-ups remain open?

Never overwrite release history. Record every rollback as a **new revision/operation** linked to both current and target revisions.

## 29. Incident Runbooks

### 29.1. Code Regression, Compatible Data

1. Pause rollout/canary expansion.
2. Identify failing digest D2 and known-good target D1.
3. Verify D1 remains eligible under active security policy.
4. Check config, schemas, secrets, and dependencies.
5. Approve rollback per incident policy.
6. Dispatch D1 + compatible config via GitOps/API authority.
7. Verify observed digest, rollout, and SLOs.
8. File root-cause and forward-fix follow-ups.

### 29.2. Config Regression, Healthy Image

1. Pinpoint changed fields in config P19.
2. Verify P18 compatibility with live D2.
3. Check secret refs, feature flags, and identities.
4. Create a new config revision or revert to compatible revision.
5. Apply via the authoritative writer.
6. Observe effective/observed config and business health.

### 29.3. Destructive Database Migration

1. Stop rollout expansion and assess data impact.
2. Never auto-deploy older code while compatibility is Unknown.
3. Engage data owner/DB operator.
4. Check backups/PITR, RPO/RTO, and post-migration transactions.
5. Choose forward migration/compatibility shim or approved restore.
6. Validate data integrity prior to reopening traffic.
7. Document any data loss or compensation required.

### 29.4. Security Revocation

1. Verify finding/revocation and affected scope.
2. Block rollback to revoked artifacts or credentials.
3. Disable affected features or isolate workloads if needed.
4. Select an alternate compliant known-good target or build a hotfix.
5. Replace secrets/certificates with valid credentials.
6. Log security review and updated evidence.

### 29.5. Partial Multi-Region Rollback

1. Collect revision/traffic/data status per region.
2. Identify which regions reverted vs still run D2.
3. Check cross-region replication/compatibility.
4. Decide whether to proceed, pause, or compensate per plan.
5. Never declare global rollback succeeded while regions lag.
6. Reconcile desired state and routing region by region.

## 30. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Rollback button swaps only an image tag | Mutable tags, missing config/data context | Pin digests + deployment revisions |
| Blindly reverting to immediately prior revision | Prior revision may be broken/unsafe | Known-good evidence and live eligibility |
| Assuming old code restores old data | Schemas/data do not revert automatically | Compatibility and data recovery plans |
| Auto-running down migrations | Data loss risk | Migration classes and owner approvals |
| Bundling DB restore inside app rollback | Data loss/consistency risk | Separate data restore workflows |
| Reverting to revoked secrets | Reopens security compromise | Revalidate live identity/secret policies |
| Ignoring CVEs during urgent recovery | Security exposure | Compliant alternate target/forward-fix |
| Rolling back image while keeping broken config | Outage continues | Explicit artifact/config/traffic scope |
| Calling rollback done on HTTP 202 | False recovery | Observe runtime + SLOs |
| Force-pushing Git to erase bad releases | Lost audit/history | Forward revert commits |
| Patching runtime outside GitOps | Drift/tug-of-war | Update desired source |
| Ignoring event side effects | Duplicate refunds/messages | Compensation/reconciliation |
| Blind queue replays | Duplicate business actions | Offset/idempotency/poison-message plans |
| Rolling back all regions over one failing region | Expanded blast radius | Scoped regional recovery |
| Insufficient capacity on older pool | Outage persists | Capacity checks/scaling plans |
| Deleting older artifacts immediately | Cannot recover | Dependency-aware retention |
| Skipping live security checks on known-good | Redeploys revoked artifacts | Re-evaluate against active policy |
| Single <code>rollbackSupported</code> Boolean | Hides real limitations | Structured compatibility evidence |
| Omitting Unknown states | False confidence | Explicit Unknown/NeedsReview |
| Rollback overwriting release history | Lost audit trail | New immutable operations/revisions |
| Requesters self-approving rollbacks | Breaks separation of duties | Scoped approval workflows |
| Not checking post-rollback SLOs | Stops at Ready pods while users suffer | Business-aware recovery criteria |

## 31. Contract Tests and Invariants

| Test case | Expected outcome |
| --- | --- |
| Target digest missing from registry | Blocked; never blindly falls back to node cache |
| Target signature revoked | Blocked per active policy |
| Known-good config references revoked secret | NeedsReview/Blocked |
| D1 incompatible with live schema | Blocks automated rollback |
| Additive migration passes compatibility checks | Proceeds to remaining gates |
| Destructive migration lacks restore plan | Blocked |
| Artifact D1 eligible yet P18 non-compliant | Rejects old approval |
| Caller lacks rollback permission | Denied |
| Requester self-approves when SoD forbids | Denied |
| Target revision changes between plan and dispatch | Revision conflict |
| Idempotent retry with same payload | Returns same rollback operation |
| Same key with altered payload | Conflict |
| Backend dispatch timeout | Unknown + native correlation lookup |
| GitOps rollback | Creates new desired revision without rewriting history |
| API backend rolls back image only | Portal clearly notes config/data unchanged |
| 1/3 regions unconverged | No global success |
| Canary rollback still routing new traffic | Not marked rollback complete |
| Observed digest differs from target | Verification failed/pending |
| Pods Ready while SLOs breach | RuntimeRecovered without BusinessRecovered |
| Unauthorized dev requests DB restore | Denied/routed to data owner |
| Non-idempotent queue replay | Requires explicit review/compensation plan |
| Feature flag disable | Verifies flag propagation and notes prior side effects |
| GC attempts deleting artifact with rollback hold | GC refuses deletion |
| Known-good historical health stale | Revalidated prior to rollback |
| Active security policy updated | Re-evaluates target |
| Monitoring stale | Outcome Unknown, no fake success |
| Expired/revoked approval | Blocks new dispatch |
| Partial rollout failure | Partial/Degraded state with next actions |
| Backend lacks rollback cancel | Capability error; never fakes Cancelled |
| Audit lacks current/target revisions | Contract test fails |
| Recovery criteria unmet | Operation never marked Succeeded |

### 31.1. Invariants to Preserve

- **Target identity:** rollbacks always pin digests and config revisions.
- **Compatibility:** never auto-roll back when data/schema/secret compatibility is Unknown.
- **Current policy:** older artifacts must satisfy active policy or governed exceptions.
- **Single writer:** rollbacks flow through the designated authority.
- **Audit preservation:** never erase history of incident-causing releases.
- **Idempotency:** retries create no duplicate operations.
- **Observed truth:** success requires confirmed live revisions and recovery criteria.
- **Scope correctness:** region/tenant/traffic scopes are reported accurately.
- **Data safety:** restores/compensations remain dedicated workflows.
- **Retention:** known-good dependencies are protected throughout recovery windows.

### 31.2. End-to-End Rollback Rehearsal

In staging:
1. Deploy D1/P18 and confirm health.
2. Deploy D2/P19 introducing a simulated regression.
3. Apply migration/config changes per test scenario.
4. Generate a rollback plan and inspect its risk summary.
5. Run compatibility checks, approvals, and dispatch.
6. Confirm observed digest/config/traffic.
7. Verify data integrity, event idempotency, and SLOs.
8. Test blocking rollback on secret/schema mismatches.
9. Test timeouts/retries and duplicate webhooks.
10. Record recovery times, limits, and runbook gaps.

## 32. Metrics: Measuring Recovery Capability, Not Just Rollback Speed

| Metric | Measurement | Value |
| --- | --- | --- |
| **Time to rollback plan** | Incident/request to clear target/risk plan | Diagnostic speed |
| **Preflight completion time** | Checks started to compatibility decision | Evidence integration quality |
| **Rollback decision latency** | Request to allow/block/approval | Governance efficiency |
| **Rollback dispatch time** | Approved plan to backend accepted | Execution efficiency |
| **Time to runtime recovery** | Incident to target revision observed | Technical recovery |
| **Time to business recovery** | Incident to SLO/business outcome restored | User recovery |
| **Rollback success rate** | Operations meeting recovery criteria | Reliability |
| **Rollbacks blocked by incompatibility** | Preflight blocking unsafe rollbacks | Compatibility gate value |
| **Forward-fix rate** | Incidents resolved via forward-fix vs rollback | Strategy fit |
| **Data recovery incidents** | Rollbacks causing/requiring data repair | Migration planning quality |
| **Partial rollback rate** | Operations recovering only partial scope | Multi-region/rollout resilience |
| **Known-good availability** | % of services with intact artifact/config/evidence targets | Readiness |
| **Stale known-good rate** | % of older candidates needing revalidation | Retention/governance |
| **Rollback rehearsal coverage** | % of critical services rehearsed | Recovery preparedness |
| **Post-rollback regression rate** | New incidents caused by rollbacks | Compatibility quality |
| **Developer self-service recovery rate** | % of rollbacks handled cleanly without manual intervention | IDP product value |

### 32.1. Do Not Optimize for High Rollback Rates

Frequent rollbacks signal weak release quality; zero rollbacks may mean missing known-good targets or fear of recovery. Pair release failure rates, forward-fixes, recovery times, and incident impact.

### 32.2. Measure Runtime Recovery and Business Recovery Separately

Pods may turn Ready in 2 minutes while booking success stays broken for 20 minutes. Technical recovery metrics cannot substitute for business recovery; incident dashboards should display both.

### 32.3. Rehearsals Matter More Than a "Rollback Enabled" Flag

A service asserting <code>rollbackSupported=true</code> that has never practiced restoring revisions may fail in a real outage. Track rehearsal coverage and actual outcomes.

## 33. Practice Exercise: Evaluating Rollback for booking-api

**Context:** Production runs canary D2/P19; D1/P18 was the prior healthy revision. Migration M8 ran on PostgreSQL, adding nullable columns and partially backfilling. Feature flag F11 activates the new booking flow; secret version V4 from the prior revision was revoked during credential rotation. D2 has a payment-retry bug that already sent some payment events to an external provider. Error rates are rising while D1 still handles 90% of traffic.

### 33.1. Task A — Selecting Rollback Scope

1. Determine whether to roll back artifact, config, feature flag, traffic, or a combination.
2. Evaluate whether D1 is compatible with schema S8 after M8.
3. Determine whether V4 may be reused and how to build a replacement config revision.
4. List payment side effects requiring reconciliation/compensation.
5. Confirm traffic/capacity needed for D1 to serve safely.
6. Classify which conditions are hard blocks, conditionally reversible, or need review.

### 33.2. Task B — Designing Plan and Decision

1. Create a RollbackPlan pinning D1 and a new config revision using valid secrets.
2. Define compatibility evidence needed for schema S8.
3. Produce a risk summary with confidence levels and owners.
4. Identify the required approval/incident authority.
5. If D1 proves incompatible with S8, propose a forward-fix/compatibility shim.
6. Specify target regions/traffic scope and stop conditions.

### 33.3. Task C — Execution and Verification

1. Describe the GitOps or Deployment API path creating the new revision.
2. Handle post-dispatch timeouts without creating duplicates.
3. Track digest/config/traffic and observed generation.
4. Verify booking success, payment consistency, queue lag, and SLOs.
5. Separate RuntimeRecovered from BusinessRecovered.
6. Record audit/incident closure and remediation tasks.

### 33.4. Task D — Testing and Metrics

1. Write 10 tests covering revoked secrets, schema mismatches, revoked artifacts, partial regions, and stale observations.
2. Rehearse payment event compensation/reconciliation.
3. Propose rollback rehearsals for critical services.
4. Select metrics for time-to-runtime-recovery and time-to-business-recovery.
5. Write a runbook for rollbacks blocked by incompatible migrations.

### 33.5. Reference Approach

**Artifact:** D1 was healthy yet must pass current security and compatibility revalidation. **Secrets:** V4 is revoked and must not be restored; create a new config revision referencing an active credential. **Database:** additive nullable M8 may be compatible, yet requires running schema/contract checks and inspecting backfill impact. **Features:** disable F11 immediately if it mitigates impact—while remembering disabling flags never reverses already-sent payment events.

**Payments:** use provider reconciliation/idempotency keys to identify captured/retried events and execute business compensation rather than blind replays. **Traffic:** pause D2 canary, keep D1 healthy, confirm capacity, and drain D2 cleanly. **If D1 proves incompatible with S8:** favor forward-fix or compatibility layers.

**Success criteria:** observed digest/config match, traffic stable, booking/payment consistency verified, SLOs recovered, and side effects handled or tracked with clear owners/tickets.

## 34. Self-Check Questions

**Question 1.** Is rollback simply redeploying the previous image tag?  
**Answer:** No. Digest/config/target plus compatibility and data context are required.

**Question 2.** Does reverting a source commit automatically revert production runtime?  
**Answer:** No. You must build/release/deploy or use an existing verified known-good artifact.

**Question 3.** Does rolling back an image undo database migrations?  
**Answer:** No. Migrations and data follow separate lifecycles and recovery plans.

**Question 4.** Does an artifact that used to be Healthy stay eligible forever?  
**Answer:** No. Vulnerabilities, revoked signatures, registry objects, secrets, configs, and policies change.

**Question 5.** Should rollback restore a revoked credential?  
**Answer:** No. Security revocations stand; supply a valid config/credential.

**Question 6.** When a migration is additive and backward-compatible, is app rollback viable?  
**Answer:** Potentially yes, after verifying compatibility and live data state.

**Question 7.** If schema/data compatibility is Unknown, should automated rollback proceed?  
**Answer:** No. Require human review, forward-fix, or appropriate restore.

**Question 8.** Can already-captured payments be undone by deploying an old image?  
**Answer:** No. Execute refunds/compensation/reconciliation per business processes.

**Question 9.** Does disabling a feature flag undo previously emitted events?  
**Answer:** No. It stops future behavior within flag scope without recalling side effects.

**Question 10.** Should GitOps rollback force-push to erase the broken release commit?  
**Answer:** No. Create a revert/new desired revision preserving audits.

**Question 11.** Does a Deployment API returning 202 mean rollback succeeded?  
**Answer:** No. Confirm observed target revision and recovery criteria.

**Question 12.** Is rolling back all regions whenever one region fails always right?  
**Answer:** No. Assess scope, data replication, and blast radius.

**Question 13.** Does a known-good revision require configuration?  
**Answer:** Yes. The same digest with different config behaves differently.

**Question 14.** Do HPA, traffic, and capacity affect rollbacks?  
**Answer:** Yes. Older revisions may lack warm capacity or compatible routing.

**Question 15.** Can a low risk score override a compromised signer?  
**Answer:** No. Hard security gates cannot be masked by aggregate scores.

**Question 16.** Does canceling a rollback operation automatically undo partial changes?  
**Answer:** No. Cancel and rollback are distinct; partial applies may persist.

**Question 17.** May a rollback operation overwrite deployment history?  
**Answer:** No. Create a new revision/operation linking current and target.

**Question 18.** Do Ready pods equal complete business recovery?  
**Answer:** No. Verify SLIs/SLOs, data, and business checks.

**Question 19.** If the registry GC'd the known-good digest, is a catalog link enough to roll back?  
**Answer:** No. Accessible bytes and valid evidence are required.

**Question 20.** When is forward-fix safer than rollback?  
**Answer:** When older revisions are incompatible with live data/policies or side effects make rollback riskier.

## 35. Checklist for Providing Responsible Rollbacks

- [ ] Deployment history tracks immutable revision IDs, artifact digests, and config revisions.
- [ ] Known-good records store runtime health, timestamps, scopes, and evidence.
- [ ] Active security policies are re-evaluated before rolling back.
- [ ] Artifacts exist in registries/mirrors and are pullable by runtimes.
- [ ] Config revisions and secret refs remain valid.
- [ ] Database schema/migration compatibility is verified.
- [ ] Event/message/payment/external side effects are assessed.
- [ ] Changes classify as reversible, conditionally reversible, compensatable, or irreversible.
- [ ] Rollback scope separates artifact, config, traffic, and data clearly.
- [ ] Risk summaries report severity, confidence, source, owner, and next actions.
- [ ] Unknown compatibility triggers review rather than automated rollback.
- [ ] Rollback plans capture current revision, target revision, preflight, and recovery criteria.
- [ ] Authorization/approvals/SoD apply per component, environment, and action.
- [ ] Break-glass enforces incident IDs, scopes, expiries, audits, and post-reviews.
- [ ] GitOps rollbacks create new desired revisions without rewriting history.
- [ ] Deployment API rollbacks track native operations, correlations, and idempotency.
- [ ] Concurrency guards prevent rolling back over unexpected newer revisions.
- [ ] Progressive/regional/tenant rollbacks accurately report scope and partial states.
- [ ] Post-rollback verification covers digests, configs, health, data, and SLOs.
- [ ] Runtime recovery and business recovery are measured separately.
- [ ] Retention protects artifacts, configs, and evidence across recovery windows.
- [ ] Data restores/compensations run as dedicated workflows with data/business owners.
- [ ] Runbooks and rollback rehearsals are executed for critical services.
- [ ] Contract tests cover revoked secrets, schema mismatches, staleness, partial rollouts, and timeouts.
- [ ] Metrics never incentivize fast yet unsafe rollbacks.
- [ ] STEP 4/readback completion does not equal academic QA or live production rehearsals.

## 36. Summary

**Providing version rollback actions with risk and limitation information** turns rollback into a **controlled recovery capability**, never a simplistic undo button. Reliable rollbacks pinpoint exact current revisions and known-good targets by digest and config; inspect artifacts, policies, database schemas, data, events, secrets, IAM, dependencies, capacity, and traffic; obtain risk-based approvals; execute through authoritative GitOps/Deployment APIs; and verify both runtime and business recovery.

Most critically, **rolling back code never automatically rolls back data or external side effects**. Migrations may be irreversible; revoked credentials cannot return; emitted payments/events need compensation; and active security policies still govern older artifacts. When compatibility is uncertain or targets fail current compliance, the IDP must explain those boundaries and guide teams toward forward-fix or data restore paths instead of manufacturing false confidence.

When the service catalog retains deployment history and ownership, templates capture rollback metadata pre-release, self-service APIs build risk-aware plans, guardrails block unsafe reverts, platforms retain artifacts/configs/evidence long enough, and runbooks are rehearsed, the **Internal Developer Platform becomes an internal product supporting reliable recovery**. Developers move faster precisely because they see exactly what they are reverting to, which conditions must hold, and which risks remain.
