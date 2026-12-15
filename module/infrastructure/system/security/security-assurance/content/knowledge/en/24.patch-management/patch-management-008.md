# Patch Rollback: Controlled Recovery After a Security Update

## 1. Why Is Patch Rollback a Security Capability?

An operations team just deployed a patch fixing a critical vulnerability in a payroll service. Minutes later, error rates surge and several payroll export transactions hang. Keeping the patch threatens availability objectives; reverting to the previous version risks reintroducing the known vulnerability. If the patch also altered data structures, reverting to the old binary could corrupt new records or miscalculate pay amounts. At that moment, "pressing the rollback button" is insufficient for a safe decision.

**Patch rollback** is the process of **transitioning one or more components from an updated version/configuration back to a previously approved state or compatible recovery state** when a patch causes failures, misses acceptance criteria, or creates unacceptable risk. The process must protect **confidentiality, integrity, and availability**, prevent data loss, bound downtime, and fully document decisions and verification trails.

A sound rollback must answer three questions simultaneously:

1. **Do we actually need to revert?** Based on incident thresholds, risks, security incidents, and alternatives like rolling forward, disabling features, or isolating flows.
2. **What reverts and how?** Just the application binary, or also configurations, database schemas, message contracts, IAM, routing, secrets, or infrastructure?
3. **How do we know it is safe?** Use health checks, data verification, security controls, actual running versions, telemetry, and evidence to confirm recovery without introducing new risks.

In the **Patch management** chapter of **SECURITY_SECURITY_ASSURANCE**, rollback is not merely an operational emergency rescue tool. It is an **evidence-evaluable security control** tied to risk assessment, security requirements, change control, pre-deployment testing, audit trails, finding remediation, and continuous security assurance across development and operations.

### Learning Outcomes

After this lesson, learners can:

- Distinguish rollback, restore, failover, redeploying an old version, roll-forward, and compensating mitigations.
- Identify prerequisites for safe rollbacks: baselines, artifacts, dependencies, data compatibility, and execution authority.
- Design rollback strategies for applications, containers, configurations, OSes, firmware, databases, and cloud infrastructure.
- Establish trigger criteria, approvers, RTO/RPO, and risk-aligned stop conditions.
- Author runbooks, test canaries/blue-green, rehearse drills, inject failures, and recover stateful services.
- Control the risk of **reintroducing vulnerabilities** when reverting to unpatched versions.
- Collect evidence from decision → action → outcome → retest → residual risk.
- Report rollbacks honestly: what recovered, which scope remains risky, and who is accountable.

> Durations, metric thresholds, commands, and templates in this lesson are **illustrative**. Each organization must tailor them to asset criticality, business requirements, architecture, policies, contracts, and applicable obligations. Never test restores, delete data, or downgrade production outside authorized scope.

## 2. Distinguishing Commonly Confused Concepts

| Concept | Meaning | Example | What Must Be Checked |
| --- | --- | --- | --- |
| **Patch** | Change fixing a defect, vulnerability, or quality/security issue. | Updating a library, OS package, or binary. | Version, scope, provenance, and fix target. |
| **Rollback** | Returning component state to a predefined prior baseline. | Switching deployment from image B back to image A. | Is A still compatible and security-acceptable? |
| **Roll forward** | Fixing further with a new change instead of reverting. | Deploying image C fixing B's regression while keeping the CVE patch. | Has the new change passed mandatory minimal tests? |
| **Restore** | Recovering data/state from a copy, snapshot, or backup. | Restoring database from a pre-incident backup. | Recovery point, data loss, integrity, permissions, RPO. |
| **Failover** | Shifting service to another instance/zone/site. | Routing traffic to a standby region. | Are data/permissions/versions equivalent at the target site? |
| **Redeploy** | Redeploying an artifact. | Redeploying an image with the same digest. | Not a rollback if deploying the same faulty build. |
| **Feature flag off** | Disabling a modified feature path or behavior. | Temporarily turning off new exports while keeping the hotfix. | Does it block all access paths or merely hide UI? |
| **Containment** | Limiting impact, usually temporarily. | Blocking an endpoint or isolating a workload. | Business impact and bypass paths. |
| **Compensating control** | Interim control offsetting risk before root remediation. | Adding authorization checks, rate limits, or network policies. | Are effectiveness and expiry proven? |
| **Backout plan** | Plan to withdraw changes when deployment fails. | Runbook shifting routing, images, configs, and checks. | Does it have owners, triggers, deadlines, and rehearsals? |

**Application rollback does not equal database rollback.** Even after reverting to an old image, transactions written by the new build often persist; this is usually desirable to avoid data loss, provided the old binary can safely read and write that data.

### 2.1. Separating Three Dimensions of Success

- **Service restoration:** users can complete critical workflows within acceptable thresholds.
- **Data correctness:** zero lost or corrupted transactions, no duplicates, intact integrity.
- **Security posture:** permissions, logging, isolation, patch exposure, and detection still satisfy approved risk limits.

A rollback may look "green" on CPU and HTTP 200 while **failing security** if the old version leaks tenant data or drops auditing. Conversely, restoring data safely is unacceptable if it reopens an actively exploited vulnerability without mitigations.

## 3. Objectives and Boundaries of Patch Rollback

### 3.1. Control Objectives

| Objective | Assessment Question | Expected Evidence |
| --- | --- | --- |
| **Availability** | Did critical services recover within approved timeframes/conditions? | Timelines, SLIs/SLOs, synthetic transactions, incident records. |
| **Integrity** | Were pre/mid/post-rollback transactions accurate with no loss/duplication? | Reconciliations, checksums, transaction/job refs, tests. |
| **Confidentiality** | Did the old version open unauthorized access paths? | Authorization tests, effective IAM, vulnerability assessments. |
| **Reproducibility** | Are exact before/after artifacts, configs, and schemas known? | Versions/digests, signed artifacts/provenance, change IDs. |
| **Controlled execution** | Did only authorized actors follow approved workflows? | Approvals, privileged sessions, deployment/audit logs. |
| **Bounded failure** | If rollback itself fails, are stop/contain/failover paths ready? | Runbook branches, fault drills, recovery plans. |
| **Traceability** | Can we reconstruct who decided, what happened, and outcomes? | Incident/change tickets, telemetry, evidence manifests. |
| **Residual risk** | Are reopened flaws logged, mitigated, and reviewed? | CVE/asset mappings, risk decisions, expiries, follow-up patches. |

### 3.2. Scope Is More Than One Repository

Assess rollback across all stateful or dependent components:

1. Application images, runtimes, dependencies, and feature flags.
2. Database schemas, data, transaction states, search indexes, and caches.
3. API contracts, message formats, queue consumers/producers.
4. Identities, sessions, service accounts, IAM, keys, certificates, and secrets.
5. Network policies, gateways, load balancers, service discovery, DNS.
6. Infrastructure as Code (IaC), cloud resources, OS packages, firmware.
7. Monitoring, alerting, logging, auditing, and operational dashboards.
8. Third parties: payment providers, SaaS integrations, managed services.

**Principle:** base decisions on **data flows and trust boundaries**, not merely the deployment name known to CI/CD tools.

## 4. Threat Modeling: What Risks Can Rollback Create?

A patch fixes a vulnerability; rollback can reopen the attack path. Identify these scenarios prior to deployment:

| Risk ID | Scenario | Potential Consequence | Control to Review |
| --- | --- | --- | --- |
| **RB-R01** | Reverting to an image holding an actively exploited CVE. | Re-exposure of data/infrastructure. | Vulnerability mapping, containment, approvals, expiries. |
| **RB-R02** | Old binary reads incompatible new schema. | Data corruption, data loss, or outages. | Expand-contract, compatibility matrix, data tests. |
| **RB-R03** | Rollback fails to revert IAM policies tightened with patch. | Over-broad privileges or service lockouts. | Effective IAM diffs, security regression tests. |
| **RB-R04** | Shifting traffic mid-in-flight transactions. | Double charges, duplicate exports, inconsistent state. | Draining, idempotency, reconciliation, retry semantics. |
| **RB-R05** | Rolling back one service while consumers/producers keep new schemas. | Message failures, poison queues, dropped jobs. | Contract compatibility, queue replay and DLQ tests. |
| **RB-R06** | Old artifact vanished or lacks trusted provenance. | Deploying wrong/tampered images. | Signed immutable artifacts, digest pinning, admission controls. |
| **RB-R07** | Attempting un-rehearsed rollback in production. | Prolonged cascading outages. | Rehearsals, stop criteria, runbook ownership. |
| **RB-R08** | Snapshot/restore wipes newer valid transactions. | Lost/corrupted orders or payroll runs. | Explicit RPO, recovery-point selection, data validation. |
| **RB-R09** | Keys/certificates rotated; old build cannot use them. | Decryption or authentication failures. | Credential compatibility; no unsafe key restoration. |
| **RB-R10** | Admins roll back using shared accounts without audits. | Zero traceability; abuse potential. | JIT access, change/incident IDs, independent verification. |
| **RB-R11** | Old build lacks new telemetry or audit events. | Blindness to misuse and missing evidence. | Security observability gates, compensating logs. |
| **RB-R12** | DNS/route caches still point to broken version. | Mixed versions, session inconsistencies. | Traffic validation, cache TTLs, rollout tracking. |

### 4.1. When Rollback Is Unsafe

Never assume rollback is possible solely because a prior image exists. If a patch includes **lossy schema migrations, credential rotation/revocation, breaking external API contracts, or non-downgradable firmware**, choose another strategy: roll forward, controlled restore, isolation, failover, or vendor intervention.

### 4.2. Assessing Threats When Reverting to a Vulnerable Build

Suppose build B patches an RCE flaw in build A. If B crashes the service, reverting to A restores availability while reactivating the RCE. Decisions must:

- Identify affected assets/versions and real exploitability.
- Weigh exploitation evidence, exposure, and KEV/EPSS where applicable—never assuming "no attacks seen" means safe.
- Evaluate alternative controls, e.g., closing endpoints, denying traffic, or isolating workloads.
- Restrict rollback to approved scope and duration; prioritize building C to fix the regression **while preserving the security fix** if feasible.
- Record risk owner, compensating measures, expiry, monitoring, and criteria to return to the patched branch.

Rollback is **a new risky change**, never an unconditionally risk-reducing action.

## 5. Lifecycle of a Rollback-Ready Patch

Good strategies are built **before deployment**, not drafted for the first time mid-incident.

```mermaid
flowchart TD
    A["Intake patch + vulnerability/change impact"] --> B["Inventory dependencies + blast radius"]
    B --> C["Choose deployment and rollback strategy"]
    C --> D["Snapshot/baseline + compatibility and security tests"]
    D --> E["Stage/canary deployment with evidence"]
    E --> F{"Health, data, security gates pass?"}
    F -->|"Yes"| G["Progressive rollout + monitoring"]
    G --> H{"Post-release verification pass?"}
    H -->|"Yes"| I["Close change; archive evidence + watch triggers"]
    F -->|"No"| J["Incident/rollback decision gate"]
    H -->|"No"| J
    J --> K{"Rollback safe and authorized?"}
    K -->|"Yes"| L["Controlled rollback + traffic/data/security checks"]
    K -->|"No"| M["Roll forward / contain / failover / recover"]
    L --> N["Reconcile, retest, residual risk assessment"]
    M --> N
    N --> O["Findings + new patch plan + assurance follow-up"]
```

### 5.1. Decision Gates

**Pre-deployment:** know exact builds, environments, last-known-good artifacts, non-rollbackable dependencies, and decision authorities.

**During deployment:** measure health, error budgets, data correctness, security controls, and signs of exploitation or outage.

**At stop points:** define thresholds forcing rollout pause, rollback, containment, or switching to roll-forward.

**Post-rollback:** verify actual traffic/versions, data state, security posture, audits, and risk registers—never rely solely on pipeline success messages.

## 6. Baselines: Knowing Exactly What to "Roll Back To"

"Previous version" can be ambiguous in microservices: which image, commit, secrets/feature flags/schemas, and security policies existed at that moment? Reliable rollbacks require verified, retained **last-known-good baselines**.

### 6.1. Required Baseline Manifest

| Component | Metadata to Record | Post-Rollback Verification |
| --- | --- | --- |
| Application | Immutable image digest/artifact ID, build provenance, dependency manifest. | Pod/container/server runtime digests, artifact verification. |
| Configuration | Config versions, runtime flags, environments, and owners. | Effective configurations, not just Git commits. |
| Database | Schema versions, migration history, backup/snapshot IDs, replication state. | Schema introspection, sample business queries, integrity checks. |
| API/messages | Contract versions and compatibility assumptions. | Contract tests, consumer compatibility, DLQ health. |
| Infrastructure | IaC revisions, resource IDs, network/IAM/key policies. | Runtime state vs. declared plan, drift detection. |
| Credentials | Key/cert/secret version references and lifecycle states. | Successful authenticated calls without reading plaintext secrets. |
| Traffic | Routing rules, feature flags, canary percentages, service discovery. | Effective routes, endpoint/version telemetry. |
| Observability | Dashboards, alert rules, logging schemas, health probes. | End-to-end event-to-alert tests and post-change visibility. |
| Security | Open vulnerabilities, controls, and exception approvals of old build. | Re-check CVE/reachability, authorization/segmentation tests. |

### 6.2. Last Known Good Means More Than HTTP 200

"Good" requires **availability, data correctness, security acceptance, and compatibility**. A previously stable build carrying an actively exploited CVE does not automatically qualify as a valid recovery target.

A baseline might be **Build A + new restrictive policy + feature flag off**, rather than restoring every historical state. Such combinations are safe only with explicit design, testing, and change authority.

### 6.3. Artifact Provenance and Availability

Retain immutable artifacts built from approved sources with digests and signatures/attestations per policy. Verify registry access, retention, signature checks, base image compatibility, architectures, and pull credentials. Never execute a rollback by rebuilding old code ad hoc without proving binary equivalence; upstream dependencies may have shifted and builds may not be reproducible.

## 7. Rollback Readiness Before Releasing a Patch

Every change record should answer:

1. Scope: which services, hosts, packages, tenants, regions, routes, and data will change?
2. Patch reason: vulnerability/finding ID, severity, priority, and deadline?
3. What are the artifact IDs and security postures before and after?
4. Which migrations are **not automatically reversible**?
5. If rolling back, who approves and who executes, with least privilege and audits?
6. What are the rollout stop thresholds for errors, latency, data integrity, and security controls?
7. How will traffic drain, in-flight transactions/jobs resolve, and idempotency hold?
8. If databases or state stores differ in version, how is compatibility ensured?
9. Which monitors and synthetic transactions will prove recovery?
10. If rollback fails, is there a containment, roll-forward, failover, or restore plan?
11. Which business owner approved RTO/RPO/availability objectives?
12. Was it rehearsed and are untested assumptions documented?

### 7.1. Gate-Style Readiness Checklist

| Gate | Passes When | If Failed |
| --- | --- | --- |
| **RDY-01 Scope** | Inventory covers affected services and dependencies. | Narrow scope, defer rollout, or authorize unknowns. |
| **RDY-02 Artifact** | Baseline artifact exists, matches digest, authorized to deploy. | Do not promise rollback; prepare alternate recovery. |
| **RDY-03 Data** | DB compatibility/backup/restore strategies tested. | Block destructive changes; design expand-contract. |
| **RDY-04 Security** | Old build evaluated for vulnerabilities and mitigations. | Roll forward/contain; if forced to roll back, escalate risk decision. |
| **RDY-05 Observability** | Health, transactions, security events, and alerts measurable. | Add canary/synthetic probes; avoid fake "green" dashboards. |
| **RDY-06 Runbook** | Triggers, commands, owners, stop/retry/escalation explicit. | Rehearse and complete backout plan. |
| **RDY-07 Access** | Privileged identities scoped with approvals and audits. | Grant JIT per policy; never use shared admin credentials. |
| **RDY-08 Recovery** | Plan B and drill evidence exist if rollback fails. | Do not deploy state-destructive changes unassessed. |

### 7.2. Classifying Rollback Complexity

**Trivial/low-complexity:** swapping stateless images/configs when contracts stay compatible and state is untouched.

**Conditional:** swapping images alongside feature flags, cache contracts, or network policies; requires checking dependencies/traffic.

**High-risk:** database migrations, key/credential lifecycles, message schemas, external side effects, firmware, or stateful OS changes.

**Potentially irreversible:** lossy data transformations, destroyed keys, third-party committed transactions, or forbidden/unsupported firmware downgrades.

These labels describe **architectural complexity**, not vulnerability severity. A tiny IAM configuration change can still carry immense impact.

## 8. Choosing Rollback, Roll-Forward, Containment, or Failover

A patch failure requires at least three perspectives: **service recovery urgency, security risk of reverting, and option feasibility**.

| Observed Condition | Option to Consider | Caveat |
| --- | --- | --- |
| New release spikes errors; old image compatible and policy-compliant. | Tested image/route rollback. | Verify data/jobs and confirm rollback opens no CVEs. |
| Old build has actively exploited flaw; new build regression fixable fast. | Roll forward with added patch; isolate broken feature temporarily. | Estimate time and risk; do not extend indefinitely. |
| One new feature broke; rest of system and security fix work. | Disable feature flag or pause feature route. | Verify flag blocks server-side, not UI only. |
| One region fails post-patch; another verified compatible. | Failover or route away per DR plan. | Check data consistency, key/config parity, and capacity. |
| Schema/data mutated incompatibly with old build. | Roll forward or restore within approved RPO. | Restore may wipe valid transactions post-snapshot. |
| OS/kernel patch panics; fallback image has severe security flaw. | Vendor-supported fallback with network isolation and timebox. | Weigh exploitability and service criticality. |
| Root cause unclear, errors climbing, telemetry missing. | Pause rollout, contain, gather evidence, minimize blast radius. | Never roll back multiple layers simultaneously without logging timelines. |

### 8.1. A Practical Decision Tree

```mermaid
flowchart TD
    A["Patch failure observed"] --> B["Validate signal / affected scope / severity"]
    B --> C{"Safety or data integrity incident?"}
    C -->|"Yes"| D["Stop rollout, protect evidence, contain risky writes"]
    C -->|"No"| E["Pause rollout and examine options"]
    D --> F["Assess rollback compatibility and vulnerability re-exposure"]
    E --> F
    F --> G{"Baseline compatible and security acceptable?"}
    G -->|"Yes"| H["Authorize + execute staged rollback"]
    G -->|"No"| I["Roll forward / isolate feature / failover / recover"]
    H --> J["Reconcile data, security checks, health and audit"]
    I --> J
    J --> K{"Recovery criteria pass?"}
    K -->|"Yes"| L["Reassess residual risk; follow-up patch"]
    K -->|"No"| M["Escalate incident + alternate recovery"]
```

### 8.2. Every Choice Must Be Data-Backed

Claiming "rollback is faster" needs rehearsed timings and matching environments. Claiming "cannot roll back" needs migration, key state, provider constraint, or compatibility evidence. If an option incurs data loss, **business-approved RPO and authority** are mandatory—not merely an engineering opinion.

## 9. RTO, RPO, and Rollback Trigger Thresholds

### 9.1. RTO and RPO Do Not Substitute for Each Other

- **Recovery Time Objective (RTO):** target duration to restore service availability post-incident per approved plan.
- **Recovery Point Objective (RPO):** maximum acceptable data loss measured by recovery time point.
- **SLI/SLO:** service quality indicators/targets, e.g., transaction success rate, latency, or feature availability.
- **Error budget:** allowable SLO violation within a defined review period.

Image rollback can restore an API rapidly without data restoration, preserving committed transactions. Yet if a database snapshot restore is needed, RPO becomes paramount. Never infer database RPO from service RTO.

### 9.2. Multi-Dimensional Triggers

| Category | Illustrative Trigger | What to Avoid |
| --- | --- | --- |
| Availability | Error rate breaches threshold continuously across approved window. | Reacting to statistically meaningless single spikes. |
| Latency | p95/p99 breaches threshold, hurting user flows. | Averaging away tail latency. |
| Data integrity | Reconciliation mismatches, lost/duplicate transactions, wrong tenant mapping. | Waiting for CPU/HTTP health failures before halting. |
| Security | Authz bypass, audit gaps, key/secret misuse, or patch re-exposure. | Reverting to vulnerable builds just because HTTP 200 returns. |
| Business | Payroll/payment/export completion drops below threshold. | Substituting synthetic health pings for real transactions. |
| Operational | Crash loops, queue lag, stuck DB migrations, node instability. | Ignoring downstream backlogs and in-flight work. |

Exact numbers belong in **approved service-level runbooks/policies**, never extrapolated from CVSS scales. Triggers need **observation durations, metric sources, owners, and planned actions**.

### 9.3. Timebox Decisions

During outages, waiting for complete root-cause analysis can breach RTO; reckless rollbacks can corrupt data. Runbooks should set **decision windows** and escalation rules, allowing write-stops/containment while information is incomplete. High-risk events must engage security/incident authorities immediately, rather than waiting until SLAs breach.

## 10. Stateless Application and Container Orchestration Rollbacks

These are typically simplest, yet not automatically safe.

### 10.1. What Must Be Controlled

- **Artifact identity:** exact image digest/version; never trust mutable tags like `latest`.
- **Replica compatibility:** can old and new versions coexist during rollout?
- **Traffic draining:** how are long requests and open connections handled?
- **Health gates:** readiness differs from liveness; health must reflect real serving capacity.
- **Feature flags/configs:** can the old release parse currently deployed configs?
- **Downstream contracts:** APIs, caches, queues, DB schemas, session versions.
- **Security controls:** does the old build uphold authorization, TLS/logging, and valid vulnerability posture?
- **Observability:** logs/metrics tagged by version, deployment ID, and route to observe real traffic.

### 10.2. Common Strategies

**Rolling deployment:** updates replica groups sequentially; on failure, reverts desired image/route to approved digest while preserving mixed-version contract compatibility.

**Blue-green:** maintains two equivalent environments with reversible traffic switching. "Switching routes" does not roll back data or external side effects.

**Canary:** exposes small traffic/tenant/region slices with metric gates, ramping up upon passing. On failure, drains canary traffic to limit blast radius.

**Immutable infrastructure:** deploys new images/nodes and shifts traffic; avoids mutating running hosts in-place so reversion targets stay clean.

### 10.3. When Image Rollback Fails Despite Orchestrator Success

The orchestrator may report version A running while:

1. A gateway keeps routing to B via caches or stale endpoints.
2. B wrote new cache/schema formats A cannot parse.
3. Worker jobs still run B on another queue.
4. Sessions/tokens issued by B are incompatible with A.
5. A is blocked from loading secrets because credentials/keys rotated.
6. A contains the vulnerability patched in B and lacks monitoring controls.

Verification must therefore inspect **effective traffic/versions, customer actions, data, and security**, not just controller rollout status.

## 11. Database Rollbacks: Separating Schemas from Newly Generated Data

This is usually the highest risk in stateful patch rollbacks. The database may already hold valid data written by the new build; reverting code/schemas can misread or wipe new values. Being able to reverse schema DDL does not mean **business outcomes are reversible**.

### 11.1. Three States to Separate

1. **Schema state:** tables, columns, indexes, constraints, enums, stored procedures, extensions, and migration versions.
2. **Business data state:** records, transactions, approvals, balances, payroll runs, inventories, event histories.
3. **Operational state:** replication, locks, long-running queries, migration bookkeeping, backups, index builds, CDC/outboxes.

A "down migration" might drop a column; if B populated that column, **data is lost**. Using `DROP COLUMN` or lossy type conversions just to let A run is especially hazardous.

### 11.2. Expand–Migrate–Contract

A rollback-friendly rollout phases compatible changes:

- **Expand:** add new columns/tables/contracts without removing old ones; both A and B operate cleanly during transition.
- **Migrate:** backfill data with checkpoints/reconciliation; bring B live, dual-reading/writing only with clear authoritative rules.
- **Contract:** delete old fields/paths only after all producers/consumers have migrated and the rollback window closes.

Example:

| Phase | Schema | App A | App B | Rollback Condition |
| --- | --- | --- | --- | --- |
| Pre-patch | `employee.phone` | Reads/writes `phone`. | Undeployed. | Baseline state. |
| Expand | Add nullable `phone_normalized`, keep `phone`. | Runs as before. | Reads both per contract. | Can revert B → A if data consistency holds. |
| Migrate | Backfill and verify mapping; write per approved contract. | Must still read data cleanly. | Uses new field with fallback. | Test A reading records newly written by B. |
| Contract | Drop `phone` after A's support window closes. | **No longer compatible.** | Runs on new schema. | Never promise simple A rollback; need forward-fix/restore plan. |

**Key takeaway:** expand/contract and dual-writes can fail too. Designate authoritative data sources, enforce idempotency, and verify **actual/transformed values**, not just that SQL exited cleanly.

### 11.3. Illustrative Migration Example

```sql
-- Expand step only: preserve the existing column.
ALTER TABLE employee
    ADD COLUMN phone_normalized VARCHAR(64) NULL;

-- Backfill should be implemented as a controlled, resumable job
-- with validation, tenant scoping and data-quality checks.
-- DO NOT drop the old column during the rollback window.
```

This is conceptual SQL; syntax and table-locking behavior depend on DBMS, data volume, and online DDL support. Never run directly on production without checking backups, locks, rollback paths, and migration permissions.

### 11.4. When Is a Database Restore Needed?

If a patch corrupted data or made schemas safely irreversible, consider snapshot/PITR restore. However:

- Identify the **valid data timestamp** and confirm business-owner RPO acceptance.
- Capture and preserve post-backup transactions to decide replay/reconciliation.
- Account for external side effects like emails, payments, transfers, and notifications that **do not reverse** with DB restores.
- Verify decryption keys, tenants, schemas, replication, audit logs, and customer data.
- Prepare a rollback plan for the restore operation itself should it fail.

**Restoring can lose valid data**, unlike swapping app images. It is a sensitive operation needing separate approval and evidence.

## 12. Stateful Services, Queues, Caches, and Distributed Transactions

Patches can alter message formats, cache keys, or processing order. Rolling back a consumer while producers emit new schemas can trigger poison-message loops, dropped events, or duplicate execution.

### 12.1. Message Contracts and Schema Evolution

Review:

- Are event types, versions, optional/required fields, enums, and encodings compatible?
- Can producer B emit events A understands?
- Can consumer A handle B's queued messages?
- Are DLQ or unparseable events silently dropped?
- Can consumers replay/resume from offsets without duplicating business actions?
- Are deduplication keys, transaction IDs, and idempotency enforced?

**Never use an "empty" queue as the sole success signal.** Empty queues can result from dropped messages, DLQ routing, or faulty consumer processing.

### 12.2. In-Flight Transactions

Before rollback:

1. Pause rollout and identify active workflows.
2. If needed, halt new writes at the narrowest authorized scope per runbook.
3. Drain connections/requests/jobs to a safe checkpoint.
4. Record correlation/transaction IDs of ambiguous in-flight items.
5. Switch versions/routes.
6. Replay/reconcile under idempotency rules; never blindly resend payments.

### 12.3. Third Parties and Irreversible Side Effects

Systems may have dispatched payments or customer emails/SMS. Code and DB rollbacks do not "recall" external requests. Query provider transaction statuses via APIs/idempotency keys, reconcile, and follow business rules for compensating transactions if applicable. In financial systems, never automate refunds/reversals without proper authority and rules.

### 12.4. Caches/Search Indexes

Build B may write cache keys/formats causing A to error or serve cross-tenant data. Namespace versioning, TTLs, selective invalidation, or rebuilds may be needed—yet **flushing caches globally** can trigger cascading DB overload. Search index rebuilds require authoritative sources of truth and reconciliation; never wipe an authoritative index unverified.

## 13. Compatibility Matrices and Multi-Service Rollback Ordering

When a patch touches APIs, workers, schemas, gateways, and storage simultaneously, rollback order critically shapes outcomes. No single rule ("backend first" or "frontend first") always holds.

### 13.1. Sample Compatibility Matrix

| Component | A (Baseline) | B (Patched) | Mixed Versions Safe? | Condition |
| --- | --- | --- | --- | --- |
| Public API | v1 | v2 | Yes, if request/response contracts stay compatible. | Tests for old/new clients, tokens/sessions. |
| Payroll worker | v1 | v2 | Only if message schemas stay compatible. | DLQ/replay checks, idempotency. |
| Database | S1 | S2 (expanded) | Yes, if app v1 safely reads/writes S2. | Keep v1 columns, compatible constraints. |
| Export format | E1 | E2 | Conditionally. | Third-party consumers accept E1/E2. |
| Identity policy | P1 | P2 | Not by default. | Old build must not reuse revoked grants. |
| Search index | I1 | I2 | Rebuildable. | Source data, index versions, correctness tests. |

### 13.2. Building a Rollback DAG

Map **component → contract/state** dependencies. If worker v1 understands only message v1, halt or adjust producers before reverting workers to v1, or deploy a verified adapter. If API v1 reads only schema S1, it cannot safely run once DB breaks compatibility at S2.

Example safe order for a backward-compatible system:

1. Halt rollout, lock out faulty new mutations, preserve evidence.
2. Verify DB S2 remains compatible with API/worker A.
3. Shift a small traffic slice to A; verify functionality and security.
4. Shift workers/producers per compatibility matrix.
5. Ramp traffic gradually; handle queues/caches and in-flight work.
6. Keep schema expanded without dropping columns; close rollback window once stable.

**This is illustrative**, not a universal template. Inverted dependencies require adjusting the runbook order explicitly.

### 13.3. Blast-Radius Control

Segment by cells/tenant cohorts/regions where architecture and privacy allow. A 1% canary handling complex transactions catches defects missed by 100% synthetic pings. Still, **protect canary customers**: never use real users as unguarded data-loss guinea pigs.

## 14. Configuration and Feature Flag Rollbacks

Many "patch failures" stem from configs or feature rollouts rather than binaries. This offers lower-risk recovery while keeping security fixes active.

### 14.1. Config Rollbacks Must Be Versioned

- Config versions, sources of truth, owners, and signatures/approvals where required.
- Effective runtime values, not just repository config files.
- Scope by tenant, region, service, and environment.
- Compatibility with both A/B and config distribution mechanisms.
- Who can modify/roll back, change audits, and reviews.
- TTLs/caches/propagation delays to know when policies actually take effect.

### 14.2. Feature Flags Do Not Replace Authorization

Toggling off a UI flag hides a button while leaving APIs reachable. When containing a flaw, verify **server-side enforcement** across direct calls, workers, caches, storage, and admin paths. If a flag carries security settings, rolling it back might inadvertently re-enable unsafe behavior.

### 14.3. Configuration Drift

After reverting application B → A, some environments retain config B. Inspect actual production state outside Git: mounted configs, environment variables, secret versions, feature rollouts, and cloud control planes. Drift invalidates "A restored" claims or causes security regressions.

## 15. OS, Kernel, Firmware, and Managed Infrastructure

Patch rollbacks extend beyond app containers. Hosts, OSes, kernels, firmware, hypervisors, and cloud services have distinct constraints.

### 15.1. OS/Package Rollback

Verify:

- Does the package manager support downgrades and retain prior versions?
- Are kernel reboots/driver/module ABIs compatible?
- Are filesystem snapshots/immutable node images tested?
- Are there downtime, boot failure, data corruption, or encryption-unlock risks?
- Do services depending on new versions still run on the old version?
- Does the old version reopen CVEs and fall outside vendor support?

In some architectures, **replacing nodes with a verified baseline image** and migrating workloads is safer than uninstalling packages in-place. However, stateful nodes, local disks, and placement constraints need dedicated handling.

### 15.2. Firmware, Secure Boot, and Rollback Protection

Some firmware or security hardware enforces **anti-rollback protections** blocking downgrades to builds missing security fixes. Never attempt to bypass those protections without vendor-approved procedures. Use backup boot slots, vendor recovery processes, or hardware replacement—never arbitrarily "flash an older version".

### 15.3. Managed Cloud Services

Not all cloud providers permit downgrading database engines or control plane versions; some migrations are strictly forward-only. When planning patches, review service capabilities, compatibility, maintenance windows, snapshots/PITR, failover designs, and operator privileges. If rollback is unsupported, runbooks must specify **roll forward/restore/failover** rather than promising a nonexistent rollback button.

## 16. Rolling Back Infrastructure as Code and Cloud Resources

Reverting an IaC Git commit does not guarantee safe infrastructure recovery. Plans might **destroy/recreate resources**, change addresses, lose data, or open network rules due to drift.

### 16.1. Safe Workflow

1. Identify IaC version and **effective runtime state** pre-patch.
2. Analyze diff/plan of the revert, specifically create/update/replace/destroy actions.
3. Evaluate persistent volumes, databases, secrets, IAM policies, public endpoints, and resource IDs.
4. Check for drift from post-patch hotfixes/manual edits.
5. Verify dependencies across services, networking, identity, KMS, and monitoring.
6. Obtain approvals matching destructive actions and business impact.
7. Apply within authorized scope; measure effective state, security checks, and restore readiness.

### 16.2. Example Risk

A security patch narrows a cloud role and alters a resource identifier. Unreviewed IaC reversion could restore wildcard permissions to the old role or replace a storage bucket, losing objects. **Infrastructure rollback = a security change** requiring policy review, guardrails, and testing, not just `"git revert"`.

### 16.3. Security Controls Must Be Preserved

Avoid rollbacks that simultaneously drop TLS policies, logging, encryption, security groups, audit trails, or key grants. Certain security controls must stay at the new version even if the app reverts to A; design architectures for compatibility and document decisions clearly.

## 17. Keys, Certificates, Secrets, and Sessions: Hard-to-Reverse Changes

A patch may modify token validation, key libraries, TLS cipher policies, certificate chains, or secret references. Post-rollback, the old binary may fail to parse new key formats, trust new issuers, or decrypt data.

### 17.1. States That Must Not Be Blindly Restored

| Component | What May Change Post-Patch | Rollback Risk |
| --- | --- | --- |
| TLS certificate | Cert/key rotated or revoked. | Restoring expired/revoked certs or breaking mutual TLS. |
| Data-encryption keys | DEKs rewrapped/rotated; records use new key version. | Old code cannot read data or key policy forbids old version. |
| Signing keys | Keys rotated for JWTs/artifacts. | New tokens fail verification; restoring old private keys reopens compromise. |
| API secrets | Credentials revoked and reissued. | Old code sends old secrets, failing calls or leaking paths. |
| Sessions | New session schemas, auth contexts, or token claims. | Unexpired sessions may bypass checks or invalidate unexpectedly. |
| IAM policies | Roles/grants narrowed to patch privilege escalation. | Full config revert may restore overly broad permissions. |
| Audit configs | Event schemas/collectors updated with patch. | Reverting binary drops audit coverage or triggers parser rejects. |

### 17.2. Principle of Retaining New Security Controls Where Possible

If build B patches privilege escalation via authorization policy changes while a regression hits the frontend, prioritize **keeping B's security policy** and rolling back only the compatible offending component instead of reverting everything wholesale.

**Never treat restoring a previously compromised secret/key as "returning to stability".** Revoked/leaked keys must never reopen just to let old code run; use migrations, adapters, or roll-forward compatible with the approved key lifecycle.

### 17.3. Compatibility Evidence

Pre-patch, establish which key versions, token audiences/issuers, and cert trust chains A and B support. Post-rollback, test **login, privileged actions, service-to-service calls, KMS encrypt/decrypt, and audit event ingestion** with synthetic data. Never put plaintext secrets or keys into reports.

## 18. Security Regressions Post-Rollback: Checking Re-Exposed Old Builds

This separates **security-aware rollback** from purely operational reverts.

### 18.1. Security Checklist for Rollback Targets

- Which CVEs/findings does the old artifact carry per inventory and scanner evidence?
- Are any actively exploited or backed by credible exploitation evidence?
- Are affected paths reachable in the current architecture?
- Did B fix an API authorization or tenant isolation flaw that A will reopen?
- Were secrets/tokens/keys rotated/revoked that A expects to reuse?
- Did B add logging/audit/telemetry requirements missing in A?
- Do active compensating controls block the relevant attack paths? Any bypasses?
- If rollback is permitted, **for how long and who accepts residual risk**?
- Is there a plan to ship C (keeping the security fix while fixing the regression) or retire the weak path?
- Did CI/CD, IaC, WAF, IdP, network, or KMS change independently and need preserving?

### 18.2. Verifiable Decision Table

| Situation | Security Condition | Appropriate Decision |
| --- | --- | --- |
| Target A has no major in-scope findings and is state-compatible. | Current security/compatibility evidence exists. | May roll back per change/incident policy. |
| A has a flaw, yet the access path is isolated with verification. | Mitigation scoped, monitored, bypass-tested, time-boxed. | Consider temporary rollback when risk authority approves. |
| A has an actively exploited, Internet-facing RCE. | No effective mitigation; sensitive data at risk. | Prefer contain/roll forward/failover; rollback may be unacceptable. |
| A restores availability, yet mis-handles new schema. | Risks corrupting business integrity. | Reject simple rollback; switch recovery method. |
| A lacks audit events on critical transactions. | Violates accountability without compensating controls. | Block/restrict flow or retain audited build; escalate. |

### 18.3. Current Residual vs. Target Residual Risk

**Current residual risk** is the actual risk while A runs post-rollback, given real controls and evidence. **Target residual risk** is the expected level once the new fix C deploys and verifies. Never mark current risk "Low" merely because a ticket exists to build C.

If incident pressure prevents deep pre-evaluation, record **assumptions, unknowns, time-bounded decisions, and urgent review triggers**—never implicitly assume missing data means safe.

## 19. Rollback Runbooks: From Signal to Reproducible Recovery

Effective runbooks are tailored to **service, environment, versions, traffic, state, and owners**. They specify stop criteria and decision evidence alongside commands.

### 19.1. Runbook Structure Template

| Section | Mandatory Content |
| --- | --- |
| **Identity** | Runbook ID, version, service, asset/tenant/region, change/incident reference. |
| **Baseline** | Target image/config/schema, artifact digest, effective security settings. |
| **Dependencies** | DB, queues, workers, caches, auth/KMS, networks, third parties, jobs. |
| **Preflight** | Approvers, permissions, data backup/restore status, compatibility evidence. |
| **Triggers** | SLI/SLO, data/security criteria, and observation durations. |
| **Stop conditions** | When to halt rollout, block writes, preserve evidence, escalate. |
| **Execution** | Exact sequence and steps per target environment; executors. |
| **Verification** | Functional, data, security, IAM, audit/monitoring, and route checks. |
| **Fallback** | If rollback fails: contain, roll forward, failover, restore, on-call. |
| **Closure** | Timeline, actual artifacts, retests, finding/risk decisions, new patch owner. |

### 19.2. Sequential Runbook Example

**Scenario:** image B breaks payroll exports while schema remains compatible with A.

1. Incident commander confirms trigger via synthetic payroll exports, error rates, queue lag, and customer impact.
2. Release owner pauses rollout, preserves evidence, and identifies affected cohorts/regions.
3. Security owner checks which CVEs B fixed over A and whether A qualifies for reversion.
4. Database owner confirms schema is at expanded state S2 and A reads/writes safely.
5. Operations drains traffic/jobs in the target cohort and logs in-flight work.
6. Deployment operator shifts a small cohort to artifact A via approved digest.
7. QA/Operations verify transaction data, export objects, retries, tenant isolation, logins, audit events, and live routing.
8. If gates pass, transition remaining cohorts/traffic per plan; if failed, halt and trigger fallback.
9. Reconcile jobs and data executed during the window for duplicates/misses; record completion timestamp.
10. Record current residual risk, interim controls, and plan for build C preserving the security fix.

### 19.3. Critical Stop Conditions

**Halt rollback and escalate** upon unexpected data loss/corruption, privilege leaks, signature/digest mismatches, missing backups when needed, incompatible mixed contracts, or downtime/risk breaching approved limits. Never keep firing commands just because "we are already halfway through".

### 19.4. Communication Is a Control

When rollbacks impact customers or operations teams, designate communication leads, approved messaging, status update cadences, and who confirms service restoration. Never declare "resolved" solely because an image swapped before data reconciliation and security verification finish.

## 20. Automating Rollback: Gates Rather Than Unconditional "Auto-Revert"

Automation cuts recovery time, yet controllers watching only CPU/HTTP errors and blindly reverting **can reopen vulnerabilities or corrupt schemas**. Safe automation levels depend on designed and verified safety properties.

### 20.1. Checks Suitable for Automation

- Comparing desired artifacts against **signed approved baselines**.
- Verifying environment/service/tenant scope and change IDs.
- Blocking rollback if targets are banned by vulnerability policy or lack trust.
- Checking compatibility flags, schema migration guards, and queue protocol versions.
- Measuring SLOs, health, data invariants, and security canary signals.
- Auto-pausing progressive rollouts when guardrails fail.
- Writing audit logs of decisions, approvals, actions, outcomes, and rollback attempts.

### 20.2. Decisions Requiring Policy-Mandated Human Escalation

- Rollback re-exposes severe or actively exploited vulnerabilities.
- Potential data loss or integrity-breaking schema rollback.
- Production database/PITR restores requiring RPO acceptance.
- Destructive IaC operations or firmware downgrades.
- Reopening keys, grants, or network access previously revoked for security.
- Expanding scope across multiple tenants/regions unrehearsed.

### 20.3. Decision Orchestration Pseudocode

```text
event = monitoring.detect_patch_regression()
change = change_registry.lookup(event.release_id)
scope = asset_inventory.resolve(change.deployed_artifacts)
baseline = approved_baselines.lookup(change.service, change.environment)

if not event.is_confirmed_by_required_signals():
    request_validation()
    stop_progressive_rollout_if_threshold_requires()

if not baseline.exists_or_is_verified():
    escalate("No trusted rollback artifact")
    consider_containment_or_roll_forward()

if not compatibility_checks.pass_for(scope, baseline):
    block_simple_rollback()
    escalate("State or contract incompatible")

if risk_engine.detects_security_re_exposure(scope, baseline):
    require_authorized_risk_decision_and_mitigation()

if rollback_is_authorized_and_safe():
    pause_rollout()
    drain_or_checkpoint_in_flight_operations()
    rollback_one_cohort_to_verified_artifact()
    verify_business_data_security_and_observability()
    if gates_pass():
        proceed_with_bounded_rollout()
    else:
        stop_and_activate_fallback()

record_decision_trace_change_ids_and_evidence()
reassess_residual_risk_and_plan_secure_forward_fix()
```

This is conceptual logic, **not a production script**. Functions like `risk_engine.detects_security_re_exposure` require threat/policy sources, owners, freshness, and reviews—never just filenames or client-supplied booleans. Failures retrieving critical data must **fail safely/escalate**, never default to allowing rollback.

## 21. Reviewable Rollback Plan YAML Template

This is an **educational architectural template**, not a runnable Kubernetes manifest, GitHub Actions workflow, or production config. Identifiers, thresholds, and evidence refs are hypothetical.

```yaml
rollback_plan_id: "RB-PAYROLL-2026-008"
plan_version: "1.3"
service: "SECURITY_SECURITY_ASSURANCE / HR SaaS example"
chapter: "Patch management"
topic: "Patch rollback"
change_ref: "CHG-PAYROLL-2026-042"
trigger:
  event: "Post-patch payroll export regression"
  evaluation_policy_ref: "SLO-PAYROLL-EXPORT"
  security_guard_ref: "POL-RELEASE-ROLLBACK-SECURITY"
scope:
  environment: "production"
  regions: ["region-example-1"]
  tenants: "approved-canary-cohort"
  components: ["payroll-api", "payroll-export-worker"]
baseline:
  patched_image_ref: "registry.example/payroll@sha256:PATCHED_DIGEST_REFERENCE"
  rollback_image_ref: "registry.example/payroll@sha256:KNOWN_GOOD_DIGEST_REFERENCE"
  artifact_verification_ref: "EV-RB-ARTIFACT-01"
  approved_config_ref: "CONFIG-PAYROLL-BASELINE-A"
  database_schema_current: "S2-expanded"
  database_compatibility_ref: "EV-RB-SCHEMA-02"
security_assessment:
  vulnerability_ref: "VULN-PAYROLL-2026-009"
  old_version_exposure: "requires_review"
  threat_snapshot_ref: "EV-RB-THREAT-01"
  mitigation_ref: "MIT-RB-TEMP-01"
  risk_decision_ref: "DEC-RB-RISK-01"
preconditions:
  - "Artifact signature/digest checked"
  - "Schema S2 compatible with old application"
  - "Queue and message contracts compatible"
  - "Backup/recovery readiness verified"
  - "Security and change approval present"
execution:
  strategy: "canary_rollback_then_progressive_traffic"
  drain_and_checkpoint: true
  stop_conditions:
    - "Data reconciliation mismatch"
    - "Unexpected authorization or tenant isolation failure"
    - "Signature or runtime version mismatch"
    - "Critical monitoring unavailable"
validation:
  expected:
    - "Payroll export success meets approved SLO"
    - "No duplicate or missing logical exports"
    - "Cross-tenant negative tests deny"
    - "Audit events searchable and correct"
  tests: ["RB-T01", "RB-T05", "RB-T09", "RB-T16"]
fallback:
  preferred: "secure_roll_forward_or_isolate_export_feature"
  recovery_plan_ref: "DR-PAYROLL-01"
governance:
  release_owner_role: "Platform release lead"
  security_reviewer_role: "Security assurance"
  incident_commander_role: "On-call incident lead"
  business_risk_owner_role: "HR product risk owner"
  approval_ref: "APP-RB-01"
  max_temporary_exposure_ref: "POL-RISK-EXCEPTION-TIMEBOX"
evidence:
  planned_manifest_ref: "EVM-RB-008"
  storage_policy_ref: "POL-SECURITY-EVIDENCE"
  post_rollback_review_required: true
```

**Do not use** strings like `PATCHED_DIGEST_REFERENCE` or `KNOWN_GOOD_DIGEST_REFERENCE` as real digests. In production, pin valid digests and verify provenance; workflows must never treat a populated `approval_ref` field as proof of approval without verifying validity and scope.

## 22. Test Matrix: Proving Safe Rollback Before and After Patching

A rollback assurance program requires **positive tests, negative tests, fault injection, data reconciliation, and security regression tests**—not just "command exited 0".

| Test ID | Scenario | Expected Outcome | Evidence |
| --- | --- | --- | --- |
| **RB-T01** | Revert app B to approved artifact A. | Runtime runs exact digest A; traffic shifts cleanly for cohort. | Deployment manifests, signatures, runtime digests, route probes. |
| **RB-T02** | Registry lacks artifact A or signature mismatches. | Rollback blocked, escalated, fallback selected. | Artifact verification, deny/approval trace. |
| **RB-T03** | B added DB column; A runs against expanded schema S2. | A reads/writes safely per compatibility contract. | Schema/version, fixture tests, data checks. |
| **RB-T04** | Migration already dropped column A needs. | Simple rollback blocked; alternate recovery chosen. | Schema checks, gate decision, rollback DAG. |
| **RB-T05** | B canary fails; traffic withdrawn to A. | Error/latency drops within bounds; no stray routes to B. | Traffic splits, SLI timelines, version metrics. |
| **RB-T06** | B emits new message schema; consumer A reads. | Compatibility holds or rollback blocked before bad processing. | Contract tests, DLQ, consumer acks. |
| **RB-T07** | Worker stopped with in-flight job. | Zero lost or double-executed business actions. | Job IDs, idempotency/reconciliation records. |
| **RB-T08** | Payment provider times out mid-rollback. | Status checked via idempotency key; no blind retries. | Provider sandbox results, business ledger. |
| **RB-T09** | Cross-tenant authorization test on A. | Cross-tenant access denied; audits log deny event accurately. | API negative tests, audit queries, policy refs. |
| **RB-T10** | A contains CVE patched in B. | Security risk gate blocks auto-rollback or mandates approval/mitigation. | CVE mappings, policy decisions, threat snapshots. |
| **RB-T11** | WAF/segmentation used as temporary mitigation. | In-scope attack path blocked; bypasses checked. | Effective policies, safe negative tests, limitations. |
| **RB-T12** | Keys/certificates rotated post-B. | A uses current credentials safely; revoked secrets stay dead. | TLS/service auth tests, key version metadata. |
| **RB-T13** | Config A differs from approved runtime config. | Drift caught; rollback never silently uses stale config. | Effective config diffs, approvals, corrections. |
| **RB-T14** | One region rolls back while another keeps B. | Cross-region contracts/replication/sessions stay safe. | Compatibility matrix, region metrics, data consistency. |
| **RB-T15** | Host/kernel rollback requires reboot. | Service drains/failovers and reboots per plan; health/security pass. | Node image/kernel versions, placement, recovery results. |
| **RB-T16** | Patch B and rollback A monitored. | Complete audit trail of actor, change ID, artifact, decision, result. | CI/CD/IdP/control-plane audit events, correlation. |
| **RB-T17** | Rollback affects log schemas and detectors. | Critical security events still ingest and alert cleanly. | Synthetic event-to-alert drills, parser/DLQ metrics. |
| **RB-T18** | Storage/DB restored from test snapshot. | Within approved RPO/RTO; data and keys work cleanly. | Restore drills, timestamps, checksums/reconciliations. |
| **RB-T19** | IaC revert plans deleting/recreating critical resource. | Gate stops for destructive approval; no silent apply. | IaC plans, drift/destroy analyses, decision records. |
| **RB-T20** | Firmware disallows downgrades. | Anti-rollback never bypassed; vendor-approved fallback used. | Device policies, support statements, recovery tests. |
| **RB-T21** | Monitoring drops partial metrics during rollback. | Gate marks Unknown/Unverified; never auto-PASSES. | Observability health and escalation events. |
| **RB-T22** | Rollback succeeds while A's vulnerability remains present. | Finding stays open/mitigated with bounded risk decision and re-patch plan. | Vulnerability scans, effective mitigations, risk register. |
| **RB-T23** | Artifact A runs yet data invariants fail. | Stop expanding traffic, investigate data, execute fallback. | Business reconciliations, invariant alerts, recovery decisions. |
| **RB-T24** | Rollback drill run on sufficiently prod-like staging. | RTO/steps, permissions, blockers, recovery, assumptions logged. | Drill report, gaps, action owners, rehearsed durations. |
| **RB-T25** | Patch redeployed post-rollback with regression fixed. | Secure build deployed/tested; temporary risk closed with evidence. | New build provenance, regression/security retests. |
| **RB-T26** | Post-rollback monitoring over one business cycle. | Metrics, queues, data, and security stable across approved window. | Observability timelines, incident closure reviews. |

### 22.1. Individual Test Structure

Each test requires: test ID, risk/requirement/control refs, preconditions, environment, service/tenant/data scope, build and artifact versions, synthetic inputs, expected/actual, execution timestamp, evidence source, executor/verifier, and limitations. **Pass** proves only within the tested scope.

### 22.2. Controlled Failure Injection

For database restores, queue poisoning, network partitions, or reboots, use isolated environments and test data; production tests require explicit runbooks, approvals, and risk controls. Tests that destroy real business data are never acceptable default proof.

### 22.3. Never Extrapolate from One Synthetic Health Check

A `GET /health` returning 200 does not prove payroll exports, authorization, data writes, queues/idempotency, or auditing work. Tie test plans to **critical business journeys and security invariants**, including negative tests for unauthorized access and incompatible states.

## 23. Rollback Drills: Rehearsing Before Incidents Strike

Rollback drills uncover missing assumptions: vanished old images, expired account privileges, incompatible migrations, inaccessible secrets, out-of-order runbooks, or silent alerts.

### 23.1. Preparation Phase

1. Pick a patch-regression scenario involving critical assets using synthetic data.
2. Define objectives: availability, integrity, confidentiality, RTO/RPO, and evidence.
3. Freeze/snapshot the test environment and define recovery points and permissions.
4. Inspect runbooks, artifact provenance, and data compatibility.
5. Prepare metrics, test identities, synthetic transactions, security checks, and audits.
6. Approve fault injection, scope, and rollback of the drill itself.

### 23.2. Execution and Observation

A drill scenario might:

- Deploy patch B to production-like staging.
- Generate synthetic transactions with traceable IDs.
- Inject a controlled regression, e.g., a test toggle breaking export workers.
- Trigger stop criteria; log decisions and approvers.
- Roll back one cohort from B → A.
- Reconcile transaction/job states; test cross-tenant authorization, audit ingestion, and tokens/keys.
- Measure step timings and functional recovery duration.
- Simulate a blocker like an unavailable registry to test fallbacks.

### 23.3. Drill Outputs Go Beyond Timings

| Drill Output | Meaning |
| --- | --- |
| Measured recovery time | Actual recovery capability in the test environment. |
| Data correctness/reconciliation | Were any business states lost, duplicated, or corrupted? |
| Permission/access gaps | Did operators have right permissions and full auditing? |
| Artifact/contract validation | Were baselines and dependencies compatible? |
| Security regression results | Which vulnerabilities and controls were re-exposed? |
| Observability quality | Were triggers caught, or were logs/metrics/alerts missing? |
| Recovery branch success | Did Plan B work when the main path failed? |
| Findings/action items | Owners, deadlines, retests, and runbook updates. |

A passing staging drill **does not guarantee identical production behavior**. Document differences in data scale, traffic, key management, providers, networks, regions, and privileges, and verify critical assumptions pre-release.

## 24. Evidence Package: From Failure Detection to Recovery Decision

For SECURITY_SECURITY_ASSURANCE, rollback value lies in an **independently re-verifiable evidence chain**:

**Patch risk/change → trigger → decision → target/version/provenance → execution → service/data/security verification → findings/remediation → current residual risk → follow-up patch → continuous monitoring.**

### 24.1. Evidence Layers

| Evidence ID | Illustrative Artifact | Supported Claim | Limitation |
| --- | --- | --- | --- |
| **EV-RB-01** | Patch/advisory, vulnerability ID, change approval. | Why the patch and rollback carry risk. | Does not prove current assets affected. |
| **EV-RB-02** | Baseline manifest, artifact digest/provenance. | Target A is accurately identified. | Artifact presence does not prove compatibility. |
| **EV-RB-03** | Compatibility matrix, schema/queue tests. | A works with current state within test scope. | May miss production-specific contracts. |
| **EV-RB-04** | Trigger SLIs/SLOs and incident timeline. | Substantiated basis to stop patch/roll back. | Metrics need correlation to business impact. |
| **EV-RB-05** | Target A security risk review and mitigations. | Decision weighed vulnerability re-exposure. | Risk acceptance is not a fix. |
| **EV-RB-06** | Approvals, JIT access, CI/CD operation logs. | Who decided/executed and when. | Signed tickets do not prove clean execution. |
| **EV-RB-07** | Runtime images, configs, routes, mixed-version states. | Target actually deployed in scope. | Does not prove data correctness. |
| **EV-RB-08** | Transaction/job reconciliations, RPO/RTO results. | Data and recovery objectives tested. | Applies only to checked window and dataset. |
| **EV-RB-09** | Authorization, secret/key, audit, security canary tests. | Security invariants protected in scope. | Does not prove all attack paths checked. |
| **EV-RB-10** | Monitoring/detection and response drills. | Incidents/controls remain observable and actionable. | Sample alerts do not replace threat detection coverage. |
| **EV-RB-11** | Findings/actions, root causes, follow-up patch retests. | Rollback improved process and reviewed risk. | Does not erase A's vulnerability. |

### 24.2. Separating Three Evidence Categories

**Design evidence:** diagrams, compatibility matrices, runbooks, SLAs, patch plans, and ADRs showing intended behavior.

**Implementation evidence:** code, IaC, CI/CD configs, artifacts, alert rules, and permissions showing the solution is built.

**Operating evidence:** live logs, runtime digests, probes, reconciliations, security regression tests, measured recovery, and review decisions showing real behavior in scope.

Never use design approvals or pipeline success alone as proof of end-to-end recovery.

### 24.3. Evidence Metadata

Each evidence record needs:

- ID and links to change/incident, vulnerability/risk/control/test.
- Environment, tenant/region/service, build/digest, policy/schema versions.
- Source system, query/filter, collection method, datetime, timezone.
- Expected/actual, outcome, limitations/confidence, scope exclusions.
- Executor, verifier, risk owner, decision authority.
- Integrity/provenance trail and protected storage location.
- Findings, remediation, retests, and review triggers for discrepancies.

Documentation on vulnerabilities, infrastructure, key references, and architecture is sensitive data. Never embed real tokens, credentials, customer data, or secrets in evidence packages; enforce access controls and retention per policy.

### 24.4. Illustrative Evidence Manifest

```yaml
manifest_id: "EVM-RB-PAYROLL-008"
service: "HR SaaS payroll"
change_ref: "CHG-PAYROLL-2026-042"
incident_ref: "INC-PAYROLL-2026-022"
scope:
  environment: "staging-drill"
  region: "region-example-1"
  tenants: ["tenant-test-A", "tenant-test-B"]
  from_release: "B-PATCHED"
  to_release: "A-APPROVED-BASELINE"
  artifact_ref: "EV-RB-ARTIFACT-01"
  schema_state: "S2-expanded"
verification:
  - test_id: "RB-T01"
    expected: "Runtime digest matches approved baseline"
    actual: "Matches in staging cohort"
    result: "pass_in_scope"
    evidence_ref: "protected-evidence-store:RB-T01"
  - test_id: "RB-T08"
    expected: "No duplicate or missing logical transactions"
    actual: "Reconciliation completed on synthetic jobs"
    result: "pass_in_scope"
    evidence_ref: "protected-evidence-store:RB-T08"
  - test_id: "RB-T10"
    expected: "Rollback does not reopen unmitigated critical exposure"
    actual: "Old version exposure requires security mitigation review"
    result: "unverified"
    finding_ref: "F-RB-02"
    evidence_ref: "protected-evidence-store:RB-T10"
review:
  verifier_role: "Security QA"
  release_owner_role: "Platform engineering"
  business_risk_owner_role: "HR product owner"
  risk_decision_ref: "DEC-RB-01"
  current_residual_risk: "pending_assessment"
  follow_up_patch_ref: "FIX-PAYROLL-C"
  next_trigger: "New patch, vulnerability exposure or failed monitoring"
```

This manifest is **an educational data example**, not reflecting actually executed tests. `pass_in_scope` values must rest on inspectable artifacts. It illustrates an unverified security rollback; never mark the entire change Pass just because two functional tests passed.

## 25. Case Study: Security Patch Rollback in a Multi-Tenant HR SaaS

### 25.1. Architecture and Scenario

An HR SaaS platform runs a payroll API, export-file worker, PostgreSQL database, object storage, queues, identity provider, KMS, and API gateway. It serves multiple tenants, protecting salary data and export accuracy.

Engineering discovers running build **A** contains an input-handling weakness in a library, posing substantial risk on a public endpoint. They deploy build **B** fixing the weakness while altering the job event format. Build B also executes **schema expansion S1 → S2**: adding a metadata column without dropping old ones.

Within 10 minutes of B:

- API health endpoints keep returning 200.
- A share of new queued export jobs fail because producer/worker message contracts diverged.
- Some jobs succeeded and sent user links; others sit pending.
- SOC notes external exploitation signals for A's flaw, though no evidence indicates this service was exploited yet.
- App B and worker B run mixed alongside some A replicas during canary.

The team must decide: **roll back to A, roll forward to C, pause exports temporarily, or continue B?**

### 25.2. Risk Analysis and Options

| Option | Benefit | Condition / Risk | Sample Decision |
| --- | --- | --- | --- |
| **Full rollback B → A** | Can restore old contract if schema compatible. | A re-exposes flaw; queues hold new messages; in-flight jobs ambiguous. | **Not approved** without proper mitigations/acceptance. |
| **Roll forward B → C** | Preserves security fix; fixes parser/contract regression. | Needs fast build/verification and backlog monitoring. | **Preferred** if timing and safety criteria are met. |
| **Pause export feature** | Bounds data impact while keeping other features live. | Export outage; must block actual server/job routes, not UI only. | **Containment** while building C. |
| **Canary rollback A in isolated cohort** | Investigates compatibility and measures recovery. | Must isolate exploit path and use test data or approved scope. | May **rehearse** in authorized environments. |
| **DB restore S2 → snapshot S1** | Restores old data schema. | Risks wiping valid transactions; cannot recall external links. | **Not chosen by default** because expanded S2 is compatible and new data exists. |

Illustrative decision: **halt B rollout, temporarily disable the sensitive export route per process, keep the security fix, and build C fixing the message parser**. If unable to fix within RTO, incident commander and risk owner evaluate alternatives using data—never auto-rolling back A from CPU/error alerts alone.

### 25.3. Illustrative Incident Timeline

| Relative Mark | Observation / Action | Evidence |
| --- | --- | --- |
| T+00 | B deployed to one canary cohort. | Change ID, signed artifact B, traffic mapping. |
| T+05 | Export failures spike; API readiness stays green. | Queue lag, worker failures, synthetic job IDs. |
| T+07 | Release controller halts rollout. | Automation decision trace, on-call acknowledgment. |
| T+10 | Security identifies A's re-exposure risk. | Vulnerability refs, threat snapshot, affected API scope. |
| T+14 | Operations blocks new export creation while preserving job state. | Feature/server enforcement and traffic/queue snapshots. |
| T+20 | Engineering proves producer/worker schema mismatch. | Contract tests, DLQ records, build metadata. |
| T+35 | Build C passes critical tests in test environment. | Artifact provenance, parser/authorization tests. |
| T+45 | C deploys to canary; retries jobs per idempotency rules. | Worker versions, logical job IDs, reconciliations. |
| T+60 | Workflow runs stably across test window. | Business metrics, data integrity, audits/alerts. |
| Post-incident | Compile findings and update runbooks/compatibility matrices. | Post-incident review, actions, risk decisions. |

Marks illustrate how to log timelines, not guaranteed recovery durations. Real actions must follow system capabilities and authority.

### 25.4. Why Not Roll Back the Database?

The migration was **expand-only** and tested backward-compatible. Database S2 holds valid post-patch transactions, so restoring to S1 would lose data. Retain S2 and fix application/worker contracts; decisions would differ if S2 corrupted data or ran lossy transforms, requiring independent data recovery.

### 25.5. Post-Incident Findings

| Finding | Root Cause or Gap | Action | Retest Criteria |
| --- | --- | --- | --- |
| **RB-F01** | Mixed-version message compatibility untested pre-canary. | Add consumer-driven contract tests and versioned schemas. | A/B/C message flows, DLQ, and retries pass. |
| **RB-F02** | Readiness measured HTTP only without business export probes. | Add synthetic payroll exports and backlog/lag metrics. | Simulated worker failure fires alert/gate. |
| **RB-F03** | Default auto-rollback ignored A's vulnerability. | Add security risk gate and approvals. | RB-T10: properly blocked/authorized in scope. |
| **RB-F04** | Runbook lacked in-flight job reconciliation. | Add job state map, idempotency, and replay plan. | RB-T07/RB-T08 pass with known job set. |
| **RB-F05** | Export audit records insufficiently bound to worker version. | Add event correlation/source version. | Event-to-store/query tests pass on C. |
| **RB-F06** | DB rollback window undocumented. | Enforce expand-contract and contract stage gate in change reviews. | Schema compatibility/drill passes on new build. |

### 25.6. Illustrative Assurance Conclusion

> Based on test data and telemetry within the canary scope, the failure stemmed from a message-contract mismatch between producers and workers during mixed-version execution. The team declined full rollback to A due to re-exposure risk of the patched vulnerability, applying temporary containment and build C preserving the security fix. Evidence shows test transactions suffered zero losses/duplicates and exports operated cleanly under C during the verification window. Continued monitoring of remaining production cohorts, completion of retests/audit coverage, and finding remediation are required before system-wide conclusions.

**Lesson:** rollback capability must still be designed and rehearsed, even when the optimal decision in a specific incident is **not to roll back**.

## 26. Governance, RACI, and Separation of Duties

Rollback alters security posture and multi-system state; operators must not decide every aspect unilaterally. The illustrative matrix assigns **one A per row**:

**R = Responsible (executes), A = Accountable (ultimately accountable), C = Consulted, I = Informed.**

| Activity | Product/Risk Owner (PO) | Engineering (ENG) | Platform/SRE (SRE) | Security/GRC (SEC) | DBA/Data Owner (DBA) | QA/Assessor (QA) | Incident Lead (INC) |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Define business criticality and RTO/RPO | **A/R** | C | R | C | C | I | C |
| Plan patch change, baseline, and dependencies | I | **A/R** | R | C | C | C | I |
| Design DB compatibility/restore plan | C | R | C | C | **A/R** | C | I |
| Review vulnerability re-exposure and mitigations | C | C | C | **A/R** | I | R | C |
| Rehearse rollback/roll-forward pre-release | C | R | **A/R** | C | R | R | I |
| Triage incident when rollout fails | I | R | R | C | C | C | **A/R** |
| Technical decision to execute approved rollback | C | R | **A** | C | C | C | R |
| Accept business residual risk within authority | **A** | C | C | R | C | C | I |
| Execute rollback and traffic/drain controls | I | R | **A/R** | C | R | C | C |
| Verify data, schemas, and transactional consistency | C | R | R | I | **A/R** | R | I |
| Security regression/audit assurance retest | C | R | C | **A** | C | **R** | I |
| Restore SLOs and post-change technical conclusion | C | R | **A** | C | C | R | R |
| Compile findings/post-incident improvements | C | R | R | **A** | R | R | C |

### 26.1. Separating Decision Authority from Execution Authority

A release engineer may shift traffic under an approved runbook, yet **lacks authority to accept the risk of restoring a critical CVE**. When emergencies demand instant action to protect data/availability, incident workflows must specify emergency powers, limits, logging, escalation, and post-reviews.

### 26.2. Audited Break-Glass Access

If normal identity/approval systems fail, controlled break-glass mechanisms may be needed. Require separate principals, purpose/timeboxing, monitoring, independent logs, post-use reviews, and policy-compliant session/credential revocation. Never rely on shared root passwords in runbooks.

### 26.3. Assessors Must Weigh Both Patch Risk and Unpatched Risk

Rolling back a security patch can pit **availability** against **confidentiality/integrity**. Product owners supply business impact, security owners explain exploit exposure, DBAs verify data integrity, SREs measure recovery, and incident leads coordinate timing and reviews. Record key viewpoints and assumptions for future auditability.

## 27. Exceptions, Waivers, and Post-Rollback Risk Acceptance

Reverting to an unpatched build is sometimes weighed temporarily when critical services fail on the patched version. Risk exception processes must be **bounded**, **conditional**, and never turn vulnerable builds into permanent baselines.

### 27.1. Required Exception Record Elements

- Vulnerability/CVE/finding refs, technical severity, and exploitation context.
- Assets, versions/digests, environments, tenants/regions, exposed paths.
- Why rollback was needed or roll-forward blocked.
- Business impacts, security objectives, and current residual risk.
- Compensating controls with owners, evidence, bypass analyses, and monitoring.
- Properly authorized approver; never self-accept risk beyond policy.
- Start/end times, expiry, and triggers if exploit evidence/control drift appears.
- Action/deadline for the replacement patch and exception closure criteria.
- Evidence of decisions, deployments, verification, risk reviews, and audits.

### 27.2. Compensating Measures Must Be Testable

For instance, if target A has a CVE on an admin-only endpoint, **temporarily disable the endpoint**, check all direct/internal paths, narrow IAM, isolate networks, and heighten detection. Never cite "firewall exists" as proof the attack path is blocked. Lacking effective mitigations, the risk owner may **deny rollback** and mandate another recovery path.

### 27.3. Waivers Do Not Override Obligations

Organizations may carry contractual or mandatory obligations prohibiting running vulnerable builds under certain conditions. Internal exceptions do not waive external obligations. Engage risk/legal/compliance teams where needed; this lesson does not impose hypothetical legal deadlines across all enterprises.

### 27.4. Never Treat "Rollback Completed" as Vulnerability Closure

After reverting to A, a finding patched in B may return to **Open/Exposed** on A. Rollback completion tickets and vulnerability remediation tickets are distinct workflows. Risk registers must reflect current active state, even while fix C is under development.

## 28. Metrics: Measuring Rollback Capability, Not Just Revert Counts

An organization might boast "100% rollback success" by counting commands exiting 0, hiding failed customer transactions, corrupted data, or reopened vulnerabilities.

| Metric | Formula and Denominator | Limitation |
| --- | --- | --- |
| **Rollback readiness coverage** | Critical services with current reviewed runbook/baseline/compatibility/evidence / total in-scope critical services. | Missing inventory inflates percentage. |
| **Rehearsal coverage** | High-risk change types with appropriate drills / total planned high-risk changes. | Staging drills differ from prod; log gaps. |
| **Trusted artifact availability** | Approved baselines with retrievable digests/signatures/provenance / total required baselines. | Artifact existence does not prove security compatibility. |
| **Automatic gate correctness** | Stop/proceed/rollback/deny scenarios handled properly / total test scenarios. | Misses unmodeled failure modes. |
| **Measured recovery time** | Confirmed trigger to restored critical journey, by percentile. | Do not substitute command exit for business outcomes. |
| **RTO adherence** | Recoveries meeting approved RTO / recoveries with applicable RTO. | Separate incident classes and assumptions. |
| **RPO/data-loss adherence** | Recoveries within policy data-loss budget / events with applicable RPO. | Never assume undetected loss equals zero. |
| **Transaction reconciliation completeness** | Known logical business actions verified / actions in rollback window. | Classify retries/duplicates and external side effects. |
| **Security regression check coverage** | Rollback executions with controls/vulnerability posture tested / total in-scope executions. | Scans alone fail if object authz is untested. |
| **Vulnerability re-exposure duration** | Time assets run targets with known flaws in scope, by impact tier. | Separate true exposure from installed packages. |
| **Temporary mitigation effectiveness** | Mitigations with current runtime/bypass tests / total credited mitigations. | "Enabled" config does not equal effective. |
| **Change/incident traceability** | Rollbacks with approval, actor, artifact, time, decision, evidence / total rollbacks. | Audit events do not prove data correctness. |
| **Rollback failure/reopen rate** | Rollbacks forced into fallbacks/reopens / evaluable cases. | Fewer rollbacks need not mean lower risk. |
| **Patch regression rate** | Patch changes causing confirmed regressions / valid in-scope patch changes. | Weigh severity, impact, detection lag. |
| **Mean time to secure forward fix** | From rollback/containment on old build to verified replacement patch. | Never incentivize hasty fixes causing new bugs. |
| **Unknown compatibility backlog** | Changes lacking DB/queue/key/contract evidence, by age and criticality. | Unknowns must never count Pass. |
| **Exception aging** | Overdue/unreviewed temporary security exceptions, by risk. | Accepted risk does not equal remediated. |
| **Post-rollback monitoring quality** | Critical journeys/alerts/reconciliations reviewed in window / required journeys/controls. | Green metrics may mean dead telemetry. |

### 28.1. Low Rollback Counts Do Not Prove Good Patches

A program with few rollbacks might ship stable patches—**or lack rollback plans so nobody dares revert**. Measure readiness, drill passes, mean recovery, safe alternatives, false-positive triggers, and dependency coverage.

### 28.2. Never Reward Unsafe Decisions

If operations teams are judged solely by MTTR, they may revert to vulnerable builds just to turn dashboards green fast while extending security exposure. Measure **availability + integrity + security posture + residual risk**; surface all waivers/timeboxes visibly.

### 28.3. Reports Must State Scope

Saying "rollback finished in 4 minutes" might cover only 10% canary traffic, omitting queue backlogs, data checks, or tenant authorization. Document **traffic cohorts, regions, builds, time windows, control tests, and limitations** before comparing against RTO.

## 29. Anti-Patterns: Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Waiting until a patch breaks to write a rollback plan. | Runbook lacks artifacts/permissions/state context. | Prepare/rehearse during change readiness. |
| Treating rollback as merely deploying the old image. | Ignores DB, queues, configs, keys, IAM, third parties. | Scope by data/control flows and compatibility matrix. |
| Using mutable `latest` image tags. | Target binary identity is ambiguous. | Pin immutable digests; verify provenance/signatures. |
| Reverting to a CVE-laden build unassessed. | Reopens patched attack paths. | Security gates, mitigations, time-bound risk decisions. |
| Auto-rolling back on health failures without checking data. | Can destroy schemas/data correctness. | Multi-dimensional SLI/business/security/data invariants. |
| Rolling back DB via column-dropping down migrations. | Loses new data or corrupts business records. | Expand-contract, compatible rollouts, recovery plans. |
| Treating snapshot restores as lossless. | Wipes valid post-snapshot transactions. | RPO approvals, transaction replay/reconciliation. |
| Running mixed A/B versions without message contract tests. | Poison queues, duplicate jobs, silent corruption. | Contract tests and versioned messages. |
| Killing workers mid-payment-processing. | Duplicate side effects or lost state. | Drain/checkpoint and idempotency. |
| Rolling back only frontend flags while backend stays open. | Security bypass persists. | Server-side enforcement and direct API tests. |
| Reverting IaC without reviewing plans. | Destroys/recreates resources, opens network access. | Plan reviews, destructive gates, effective drift checks. |
| Re-enabling revoked secrets so old builds work. | Reopens compromised credentials. | Align with current key lifecycles or roll forward. |
| Downgrading firmware bypassing anti-rollback. | Reopens flaws or bricks hardware. | Vendor-supported recovery; never bypass protections. |
| Testing only `/health` returning 200. | Business/data/security defects go unseen. | Synthetic critical journeys, reconciliations, negative security tests. |
| Checking only CI/CD exit code 0. | Live routes/runtime versions may differ. | Runtime digests, traffic, store, and IAM verification. |
| Failing to record in-flight transaction IDs. | Cannot reconcile double charges/exports. | Correlation/idempotency keys, transaction ledgers, audits. |
| Letting everyone roll back production. | Raises error/misuse risk with zero accountability. | JIT/PAM, roles, approvals, audits, verifiers. |
| Marking "rollback safe" without target security review. | May reopen active vulnerabilities. | Reassess CVE/exploitability/context. |
| Marking vulnerability tickets Fixed post-rollback. | Hides lingering flaws on the old build. | Separate finding states; reopen/mitigate/accept with evidence. |
| Lacking fallbacks if rollback fails. | Prolonged outage, deadlocked runbook. | Decision branches: contain, failover, restore, roll forward. |
| Deleting post-rollback logs to save storage. | Destroys evidence chains and forensics. | Protected evidence, approved retention, access controls. |
| Rehearsing only in wildly dissimilar environments. | False confidence absent in production. | Document gaps; test matching deps/permissions/scale. |
| Declaring done as soon as traffic flips. | Data, security, and backlogs unchecked. | Post-rollback verification windows and closure gates. |
| Deferring replacement patches after clean rollbacks. | Vulnerable builds turn into permanent baselines. | Assign secure forward-fix owners, deadlines, exception expiries, reviews. |

### 29.1. The Question Reviewers Must Ask After "Rollback Succeeded"

**Succeeded at which layer?** Controller, runtime artifacts, service SLOs, business transactions, data, security controls, or incident risk? Until reports separate these, evidence is insufficient to close changes under assurance standards.

## 30. Practical Exercise: Patch Rollback for a Multi-Tenant Payment Service

**Context:** a payment platform includes an API gateway, payment service, beneficiary service, message queue, database, payment-provider integration, fraud engine, KMS, secrets, CI/CD, audit store, and two deployment regions. Production holds real data; test environments use synthetic tenants/transactions.

The team just patched a library flaw on a public endpoint with version B. The patch also bumped schemas from S1 to S2, introduced queue event format E2, and rotated a service credential. Post-deployment:

- Payment status API returns 200, yet a subset of jobs retry because old workers misparse E2.
- Some requests sent to the provider received ambiguous timeouts.
- Database S2 retains an old column while writing new metadata.
- One region has not received the config update; another already uses the new secret.
- Version A lacks the vulnerability patch and remains Internet-reachable.
- The rollback controller suggests reverting all traffic to A due to high error rates.
- The monitoring pipeline had a 4-minute blind spot; potential lost events are unclear.
- An operator suggests restoring the DB snapshot from before B to "ensure cleanliness".

### 30.1. Tasks

1. **Scope:** inventory assets/versions, tenants, regions, data classifications, trust boundaries, external side effects, and owners.
2. **Threat model:** at least eight risks covering vulnerability re-exposure, schema mismatch, double payments, secret incompatibility, data loss, IAM drift, log loss, and cross-region inconsistency.
3. **Baseline manifest:** specify image digests, configs, schemas, queue contracts, key refs, routes, backups, and last-known-good conditions.
4. **Compatibility:** construct an A/B/S1/S2/E1/E2 matrix, identifying safe rollback paths vs. lost compatibility.
5. **Decision gate:** distinguish pausing rollout, containing, per-cohort rollback, rolling forward C, failover, and DB restore; select with rationale.
6. **RTO/RPO:** state hypothetical approved service objectives and consequences of restoring the snapshot.
7. **Runbook:** draft at least 12 steps from trigger to verification, naming owners, stop conditions, fallbacks, and communications.
8. **Security gate:** analyze A's vulnerability re-exposure; evaluate WAF/network/auth controls, direct bypasses, and waiver expiry.
9. **Data integrity:** design checks for payment IDs/idempotency keys and provider statuses without blind retries.
10. **Key/session compatibility:** verify whether the reverted build uses current credentials without restoring revoked secrets.
11. **Test matrix:** select at least 16 tests from RB-T01–RB-T26 covering rollback traffic, schemas, queues, keys, risk gates, audits, and recovery.
12. **Evidence manifest:** record sources/versions/times, expected/actual, scopes, environments, test identities, limitations, protected storage, and reviewers.
13. **RACI/exceptions:** who executes, who accepts residual risk, who approves destructive restores, and who closes findings?
14. **Post-incident:** write two conclusions—one for rollback to A with approved mitigations, one where rollback is blocked by security risk—noting remaining risks.
15. **Metrics:** design a dashboard tracking recovery time, data correctness, vulnerability re-exposure, exception expiry, and security test coverage.

### 30.2. Deliverables

Submissions should include a **DFD/trust-boundary diagram, baseline manifest, compatibility matrix, decision tree, runbook, risk register, test matrix, evidence manifest, RACI, findings, and report**. Unverified assumptions need owners and deadlines. Never run destructive migrations, real payment calls, secret rotations, or rollbacks against unauthorized systems.

**Passing criteria:** independent reviewers can trace **patch change → observed regression → data/security impact → rollback options/approvals → actual artifacts/states → transaction/security tests → residual risk → secure re-patching actions**, without conflating "service back up" with "safely recovered".

## 31. Self-Check Questions

**1. What is patch rollback?**  
Transitioning components back to a predefined/approved baseline or compatible recovery state when a patch causes issues; requires controlling availability, integrity, and security.

**2. How does rollback differ from database restore?**  
Rollback may swap only binaries/configs, whereas restore recovers data from a prior point and can lose valid subsequent transactions.

**3. Why might a "last known good" version still be unsafe?**  
It may contain patched-out vulnerabilities, revoked credentials, or incompatibilities with current data.

**4. When should roll-forward be chosen?**  
When fixing the regression with a new build preserving the security fix is safer/more feasible than reverting to a vulnerable or incompatible version.

**5. Why are immutable artifact digests needed?**  
To identify the exact deployed binary and prevent mutable tags or non-reproducible rebuilds from altering contents.

**6. Does HTTP 200 on `/health` prove rollback succeeded?**  
No. Verify business journeys, data, queues/jobs, routing, authorization, auditing, and security posture.

**7. How does expand-contract support rollbacks?**  
Preserves compatibility across schema transitions, preventing column/data deletion before rollback windows close and apps are verified.

**8. Why can down migrations be dangerous?**  
They can delete information written by newer builds or break integrity even when SQL executes cleanly.

**9. Are RPO and RTO the same?**  
No. RTO targets recovery time; RPO targets acceptable data loss upon recovery.

**10. Does rolling back an image reverse requests already sent to a payment provider?**  
No. External side effects require reconciliation, idempotency, and dedicated business processes.

**11. Why do message schemas govern rollback order?**  
Producer/consumer versions may misunderstand each other, causing poison queues, dropped messages, or duplicate processing.

**12. Is disabling a feature flag enough for security mitigation?**  
Not if it only hides UI; enforce server-side and check direct/alternate paths.

**13. Does `git revert` on IaC guarantee clean cloud-state reversion?**  
No. IaC plans may destroy/recreate resources or hit drift; require effective-state reviews and approvals.

**14. Can an old revoked secret be restored just so binary A works?**  
Not unilaterally. Doing so can reopen compromise; maintain key lifecycles and adapt or roll forward.

**15. Should firmware anti-rollback protections be bypassed?**  
No. Follow vendor-supported recovery procedures and security policies.

**16. When must auto-rollback pause/escalate?**  
When target artifacts are untrusted, states incompatible, data at risk, vulnerabilities re-exposed, or monitoring/approvals insufficient per gates.

**17. Why measure data integrity post-rollback?**  
Services may appear available while corrupting, dropping, or duplicating transactions and jobs.

**18. Does a clean rollback eliminate the patched vulnerability?**  
No. Reverting to an older build may reopen the flaw; findings must reflect the live deployment.

**19. Which fields matter most in rollback evidence?**  
Change/incident IDs, sources, artifact digests, config/schema versions, timestamps, decisions/approvals, tests, actual outcomes, reviewers, and risk refs.

**20. Who decides to accept residual risk when reverting to a vulnerable build?**  
Authorized governance roles per risk policy—never by default a release engineer or ticket assignee.

**21. When is a rollback drill considered passing?**  
When defined objectives and acceptance tests pass within scope, with data/security verification, recovery timings, and documented limitations.

**22. Why monitor after the rollback controller reports Completed?**  
To catch delayed queue failures, data drift, mixed versions, authorization gaps, audit drops, and re-exposure.

**23. Can you conclude production is safe because staging rollback passed?**  
No. Account for differences in versions, traffic, secrets, data, providers, permissions, and coverage; record unknowns.

**24. When may rollback incidents and security findings close?**  
By separate gates: service/data/security recovered, evidence reviewed, follow-up patches owned; security findings close only when fixes/mitigations are verified with proper risk decisions.

## 32. Summary

**Patch rollback is a conditional recovery option, not a risk-free undo button.** Responsible execution requires verified baselines/artifacts, compatibility across application–database–queue–config–key–infrastructure layers, handling data states and external side effects, measurable decision triggers, authorized approvers, and fallback branches. Fast rollback can be the wrong choice if it reopens an actively exploited vulnerability, drops transactions, or breaks tenant isolation.

A **SECURITY_SECURITY_ASSURANCE** program must evaluate the evidence chain **risk & patch scope → rollback readiness → tested baseline/compatibility → monitoring triggers → authorized decisions → controlled execution → data/security/runtime verification → findings/remediation → residual risk → secure forward fix → continuous assurance**. Honest conclusions state clearly what recovered, what remains unverified, and deadlines to resolve remaining risk. Proven rollback capability is demonstrated not merely by restoring availability, but by **preserving data, permissions, and security controls across development and operations**.
