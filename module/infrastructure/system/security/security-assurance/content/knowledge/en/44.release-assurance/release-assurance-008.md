# Rollback Readiness: Proving the Ability to Recover a Release to a Safe State

**Rollback readiness** is the prepared, tested, and evidence-backed capability to transition a service or system **from a faulty post-release state back to an acceptable state of functionality, data integrity, information security, and operability** within an approved scope and timeframe. It is not merely having a command to redeploy an older version. A release can change code, IAM, database schemas, keys, event formats, DNS, third-party integrations, and data states; reverting one component can break compatibility elsewhere or reintroduce an old security vulnerability.

Within the **Release assurance** chapter of the **SECURITY_SECURITY_ASSURANCE** module, this topic connects to learning how to **evaluate with evidence** that systems meet security objectives: from risk analysis, security requirements, and controls through testing, audits, detection, remediation, and continuous improvement across development and operations. Consequently, a “rollback ready” claim needs **scope, triggers, trusted artifacts, runbooks, dependencies, deadlines, owners, tests, evidence, and limitations** verifiable by others.

> **Core principle:** a successful rollback does not mean restoring every byte of the prior state; success means reaching an **approved recovery state** satisfying defined data invariants, security controls, and business acceptance criteria. Where reverting is unsafe or infeasible, controlled **fail-forward, containment, or disaster recovery** is required instead of forcing a revert.

Scenarios, metrics, and IDs in this lesson are educational examples, not universal SLA mandates or evidence of any real system.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **rollback**, **roll-forward/fail-forward**, **feature disable**, **traffic failback**, **backup restore**, **disaster recovery**, **containment**, and **re-deployment**.
2. Analyze changes using **before/after states**, trust boundaries, and reversible vs. irreversible components.
3. Define rollback objectives around **service recovery, data integrity, security invariants, RTO/RPO, and business impact**, rather than merely command execution time.
4. Inventory mandatory rollback dependencies: artifacts, container images, IAM, DNS, KMS, secrets, schemas, queues, storage, third-party APIs, observability, and capacity.
5. Design rollback strategies for stateless, stateful, database migration, identity change, and key rotation releases.
6. Build **release/rollback gates** with triggers, stop conditions, go/no-go rules, authority, and runbooks operable under incident pressure.
7. Verify provenance and trustworthiness of **older artifacts** so rollback never inadvertently reintroduces a severe vulnerability into production.
8. Apply canary, progressive delivery, blue-green, and feature flags while measuring actual state across the entire affected population.
9. Analyze risks of **backward compatibility, dual-write, queue replay, data deletion, session/token validity, rollback drift, and partial failures**.
10. Build a **rollback rehearsal** incorporating positive/negative tests, representative data, fault scenarios, security assertions, and evidence.
11. Coordinate release manager, SRE, security, database, identity, data owner, SOC, IR, and risk owner roles.
12. Track rollback readiness over time via KPIs, retests, decision records, and continuous release assurance.

## 2. Rollback Readiness vs. “Can Redeploy the Previous Version”

### 2.1. Terminology

| Concept | Meaning | Example | Limitations |
|---|---|---|---|
| **Application rollback** | Reverting app code/config to a chosen build | Redeploy pre-release image digest | Does not revert database, IAM, keys, or external state |
| **Infrastructure rollback** | Restoring pre-change infra or policy state | Restore approved network rule | Can destroy new resources holding data |
| **Feature flag disable** | Turning off a risky feature or route | Disable data export feature | New code and schema may remain present |
| **Traffic switch/failback** | Routing traffic to a working version/region | Blue-green switch back to blue | Data/queues may have updated under green |
| **Roll-forward / fail-forward** | Patching the running release with a compatible hotfix | Deploy schema-compatible correction | Requires patch checks, provenance, and release gates |
| **Data restore** | Restoring data from checkpoint/snapshot/backup | Restore DB to valid recovery point | Can lose data written after the checkpoint |
| **Disaster recovery** | Restoring service after a major failure domain event | Recover in another region/account | Spans many dependencies and BIA objectives |
| **Containment** | Limiting danger before or instead of reverting | Block sensitive route, revoke credentials | May not remove the underlying root cause |
| **Compensating control** | Alternate control reducing risk per objective | Restrict access and monitor while patch waits | Requires effectiveness checks, scope, and expiry |
| **Safe degraded mode** | Operating with restricted functions under approval | Read-only, halt new transactions | Can impact business objectives or contracts |

**Rollback readiness** is the **readiness and reliability of the entire recovery path**: whether it can be executed safely when needed, backed by current evidence. Having rolled back a stateless service once does not prove rollback readiness for a release with a destructive migration.

### 2.2. Two Dimensions That Must Hold

**Business correctness:** the service sustains critical functions without losing or duplicating transactions, corrupting data, or shrinking service scope unacceptably.

**Security correctness:** authentication/authorization, encryption/decryption, audit logging, secrets, data isolation, image provenance, detection, and recovery permissions still satisfy mandatory security assertions.

Restoring 200 HTTP responses while widening tenant permissions fails security acceptance. Protecting IAM while leaving transactions duplicated and unreconciled fails business acceptance.

### 2.3. Rollback Is Not Time Travel

Between release start and rollback, the system may have created:

- Completed payments, orders, or ledger entries.
- Issued user and service tokens/sessions/credentials.
- Messages/events emitted to queues or third parties.
- Records using the new schema, some unrepresentable in the old schema.
- Data sent to analytics, webhooks, vendors, or emails.
- New backups, keys, storage lifecycles, and encryption metadata.
- Network allowlists, DNS caches, signed URLs, or external approvals.

Rolling code back to an older version **does not recall effects that already left the system**. You need **reconciliation, idempotency, business compensation, key compatibility, message handling, and residual risk management**, not simply “git revert”.

## 3. Security Assurance Objectives of Rollback

### 3.1. Why Is Rollback a Security Control?

An unsafe rollback can:

- Reintroduce a patched vulnerability onto a public API.
- Drop enforced MFA or least privilege by reverting to an old policy.
- Disable audit logs/telemetry to speed up restoration.
- Restore an unclean backup containing post-incident persistence.
- Break tenant authorization isolation via schema/application mismatch.
- Widen KMS permissions temporarily for decryption and forget to revoke them.
- Lose or duplicate transactions, violating **integrity**.
- Breach RTO/RPO, violating **availability**.
- Destroy investigative evidence by overwriting logs or losing event IDs.
- Reintroduce an artifact lacking verified provenance or valid trusted signatures.

Rollback readiness must therefore be treated as a **verifiable security control objective**, not just a release checklist line item.

### 3.2. Security Invariants to Preserve

A **security invariant** is a condition that must hold continuously or be restored per requirements before the service is deemed safe. Examples:

| Invariant | Assertion to Prove | Verification Method |
|---|---|---|
| **Authorization** | Unauthorized principals cannot read/modify out-of-scope resources | Negative/positive authorization tests |
| **Authentication** | Admin paths enforce MFA; break-glass is controlled | Effective policy + controlled login tests |
| **Encryption** | Pre-/post-rollback data remains decryptable with right permissions | KMS/key access + restore/data reads |
| **Secret lifecycle** | Revoked credentials never regain validity | Revoke deny tests, token/session checks |
| **Audit trail** | Security events reach central store with required fields | Synthetic event source → SIEM → alert |
| **Data integrity** | No transaction loss or duplication beyond recovery objective | Reconciliation, idempotency, constraints |
| **Supply chain** | Rollback artifact has valid provenance/trust and meets current baseline | Digest, signing/attestation, scan/exception |
| **Tenant/data boundaries** | No cross-tenant leaks from code/schema mismatch | Multi-tenant regression tests |
| **Recovery access** | DR/recovery identities hold only necessary privileges | Effective permission/deny tests |
| **Observability** | Detects errors, lost sources, and privileged actions | Health, controlled fault/canary events |
| **Retention & privacy** | Rollback neither loses nor discloses data illegally | Retention/deletion/access checks |

A release can introduce new invariants. When rolling back to an old version, check whether the old version satisfies **currently active** requirements; never assume the “pre-release” state automatically remains acceptable.

### 3.3. Four Conclusion Tiers

1. **Designed:** documented rollback strategy aligned with scope and dependencies.
2. **Prepared:** artifacts, permissions, capacity, tools, communications, checkpoints, and runbooks ready.
3. **Rehearsed:** steps executed in a representative environment/scenario with recorded outcomes and failure handling.
4. **Validated in context:** during the actual release, verified that assumptions still hold and rollback/restore fits live runtime state.

A thorough runbook does not prove rehearsal. Last month's rehearsal may be invalid once schema, IAM, or vendor APIs change.

## 4. Defining Rollback Objectives and Scope

### 4.1. Business Questions Before Choosing Tooling

- Which **services and functions** does the release serve, and what is their BIA criticality?
- Which incidents force rollback: outage, authz breach, corrupted data, lost logs, security vulnerability, regression?
- Is the goal **restoring the old version**, **preserving continuity**, **eliminating risk**, or **isolating an incident**?
- Is temporary **read-only/degraded mode** acceptable?
- What is the maximum tolerable data loss or compensation, and who approves it?
- Which external actions are irreversible?
- Does the old build comply with current security policies?
- Are people, permissions, networks, quotas, artifacts, and keys available during an incident?

### 4.2. RTO/RPO and Rollback Metrics

**Recovery Time Objective (RTO)** and **Recovery Point Objective (RPO)** are business/recovery targets derived from BIA and scenarios—not metrics automatically emitted by deploy tools.

- **RTO:** target duration from a defined disruption point until the **service meets acceptance criteria**.
- **RPO:** maximum acceptable data rollback gap between disruption and the latest consistently recoverable data point.

For non-destructive release rollbacks, RPO may differ from DR backup restores. If restoring an older snapshot, assess data loss, replayability, and business compensation; **never assume RPO = 0**.

Hypothetical example:

| Milestone | UTC | Meaning |
|---|---|---|
| T0 | 09:00 | Disruption confirmed per organizational rules |
| Tdecision | 09:12 | Authorized person decides to roll back |
| Ttraffic | 09:25 | Traffic shifted to rollback environment |
| Tdatabase | 09:31 | Data reconciliation and schema alignment finished |
| Tsecurity | 09:37 | Auth, audit, secrets, and required control tests PASS |
| Tservice | 09:41 | Functional + security acceptance complete |

If **service recovered** is defined at 09:41, actual recovery time from T0 is **41 minutes**. Do not cite 09:25 for RTO if data consistency or security gates were not yet satisfied.

### 4.3. Decision and Execution Time Breakdown

We can decompose:

\[
T_{\text{total recovery}}
= T_{\text{detect}}
+ T_{\text{decide}}
+ T_{\text{execute}}
+ T_{\text{validate}}
\]

Provided milestones are sequential, non-overlapping, and share a time base. In reality, tasks overlap; record raw timestamps rather than vague labels.

If 30 minutes are lost waiting for artifact access or an unreachable approver, optimizing command execution by 20 seconds does not fix the bottleneck.

### 4.4. Scenario Scope

Select scenarios matching risks:

- Code regression in new deploy.
- Faulty IAM/security policy.
- Incompatible database migration.
- Loss of telemetry/detection post-update.
- KMS key rotation breaking backup reads.
- Partial rollout across regions/clusters.
- Misrouted load balancer/DNS.
- Backward-incompatible vendor API change.
- Known-vulnerable rollback image.
- Security incident demanding containment and trusted recovery.
- Recovery team locked out of privileged access during IdP outage.

Do not expect one drill to cover all scenarios. Each scenario needs **scope, prerequisites, fault trigger, acceptance criteria, limitations, and evidence**.

## 5. Reversibility Assessment: What Can Be Reversed?

### 5.1. Classification Table

| Change Type | Reverses More Cleanly When | Rollback Risks |
|---|---|---|
| Stateless application code | API contracts backward-compatible, artifact ready, config independent of new version | Old version has vulnerability or cannot parse new tokens/schemas |
| Container image | Pinned digest, rollout history, trusted image, admission permits | Registry garbage-collected image, signature expired/revoked, new policy blocks |
| IaC config | State/plan protected, resources restorable | IaC destroy deletes stateful resources or wipes keys |
| IAM policy | Prior version saved, emergency access ready | Reverting reopens risky privileges |
| Feature flag | Flag truly isolates logic from data side effects | Async jobs already sent external data or mutated DB |
| Additive DB schema | Both app versions read/write compatibly | Old clients misinterpret new data |
| Destructive DB schema | Valid snapshot, planned replay/reconciliation | Restoring old snapshot loses transactions or breaks constraints |
| KMS/key rotation | Old key retained validly, key access/metadata intact | Restore cannot decrypt; key revocation breaks data access |
| Network/DNS | Old route ready, TTL and dependencies understood | Slow DNS/caching; stale sessions still hit faulty build |
| Event schema | Producers/consumers support multiple versions | Old/new messages incompatible; replay corrupts state |
| Third-party integration | Vendor supports rollback/old API and old token scopes | External side effects already executed cannot be undone |
| Data deletion/retention | Permitted retained snapshot and lawful recovery basis | Restoring legally deleted data violates obligations |

### 5.2. Reversibility Is Not Just a Single Score

Assign explicit statuses:

- **REVERSIBLE_WITH_VERIFIED_RUNBOOK:** tested with scoped evidence.
- **REVERSIBLE_WITH_CONDITIONS:** reversible only if key/schema/data volume conditions hold.
- **PARTIALLY_REVERSIBLE:** service recovers, yet data reconciliation/replay is needed.
- **FAIL_FORWARD_REQUIRED:** cannot revert to old design while preserving invariants.
- **IR_RECOVERY_REQUIRED:** suspected compromise requires rebuilding from trusted roots rather than simple rollback.
- **UNKNOWN:** evidence missing or assumptions unverified.

**UNKNOWN must never be reported as READY.** Conversely, do not condemn an entire release solely for lacking an irrelevant scenario; triage by impact and remediation plan.

### 5.3. Before/After State Map

A rollback assessment should inventory:

1. **Application:** commit, image digest, runtime config, feature flags.
2. **Infrastructure:** networks, ingress, egress, DNS, LB, autoscaling, region/quotas.
3. **Identity:** human/workload roles, tokens, sessions, break-glass.
4. **Crypto:** KMS keys, encryption metadata, certificate trust, secrets.
5. **Data:** schema version, new fields, migration checkpoints, backups, transaction logs.
6. **Messaging:** topics, consumers, schema registry, offsets, pending jobs, deduplication.
7. **Observability:** log sources, parser versions, alert routes, event retention.
8. **External systems:** webhooks, vendor APIs, payment processors, export jobs.
9. **Business:** completed orders/payments, invoices, notifications, customer-visible state.
10. **Assurance:** active control requirements, exceptions, findings/incidents, and evidence.

Each item needs **rollback impact**, **verification test**, and **owner**.

## 6. Rollback Readiness Gates in Release Assurance

### 6.1. Four Questions Before Approval

1. **Is there a reliable backward or forward path?** Are strategies matched to every stateful dependency?
2. **Are execution prerequisites ready?** Artifacts, permissions, capacity, checkpoints, keys, runbooks, on-call?
3. **Are activation triggers clear?** Monitoring, thresholds, decision-makers, stop conditions?
4. **Can post-recovery state be verified?** Functional, integrity, security, data loss, observability, and business acceptance?

Never mark a gate **PASS** merely because a ticket links to an unrehearsed runbook.

### 6.2. Reference Gate Matrix

| Gate | Assertion | Required Evidence | When Unmet |
|---|---|---|---|
| **G1 — Scope** | Affected services/assets and dependencies identified | Release diff, service map, inventory | INCONCLUSIVE/REVIEW_REQUIRED |
| **G2 — Artifact trust** | Rollback image/config from trusted origin meeting current policy | Digest, provenance, scans, signing controls | BLOCK/ESCALATE per risk |
| **G3 — Compatibility** | Old/new code, schemas, queues, and API versions interoperate safely | Contract tests, migration matrix | FAIL if backward compatibility is needed but unmet |
| **G4 — Data recovery** | Checkpoints, backups, keys, and reconciliation fit targets | Restore exercise, data tests, RPO plan | Block destructive cutover if missing |
| **G5 — Security invariants** | IAM, authz, crypto, audit, and control boundaries do not degrade unapproved | Effective config/negative tests | Critical control gate fail |
| **G6 — Observability** | Faults can be detected and verified; logging path works | Synthetic event, alert routing/latency | Cannot claim canary observability |
| **G7 — Operational readiness** | People, permissions, tools, quotas, contacts, communications ready | Rehearsal, permission/capacity checks | Unready to execute |
| **G8 — Decision & timing** | Thresholds, owners, go/no-go, time budget, escalation clear | Runbook, approval, BIA link | INCOMPLETE_DECISION |
| **G9 — Post-rollback validation** | Tests confirm service/security/data in scope | Test plan, pass/fail criteria | Cannot declare verified rollback |
| **G10 — Residual risk** | Risks and exceptions managed under proper authority | Risk register, expiry, compensating controls | Escalate; never self-legitimize |

High-risk releases can enforce **mandatory critical gates**, while stateless releases with verified guardrails can use a streamlined automated path. Rigor must reflect **risk, BIA, and applicable obligations**, not document page count.

### 6.3. Release Decision Model

~~~mermaid
flowchart TD
    CHANGE["Release proposal + scope"] --> CLASS["Classify reversibility and risk"]
    CLASS --> STRAT["Rollback / fail-forward / containment strategy"]
    STRAT --> GATES{"Pre-release readiness gates?"}
    GATES -- "Fail/unknown critical" --> HOLD["Fix / rehearse / authorized risk decision"]
    HOLD --> GATES
    GATES -- "Pass within scope" --> CAN["Progressive rollout + monitoring"]
    CAN --> TRIGGER{"Safety trigger crossed?"}
    TRIGGER -- "No" --> CONT["Continue / verify full rollout"]
    TRIGGER -- "Yes" --> DEC["Incident/change owner decision"]
    DEC --> SAFE{"Is backward rollback safe?"}
    SAFE -- "Yes" --> RB["Execute verified rollback path"]
    SAFE -- "No" --> FF["Contain / fail-forward / recover"]
    RB --> VERIFY["Data + business + security verification"]
    FF --> VERIFY
    VERIFY --> CLOSED{"Acceptance achieved?"}
    CLOSED -- "No" --> DEC
    CLOSED -- "Yes" --> CLOSE["Evidence, closure and prevention"]
    CONT --> CLOSE
~~~

### 6.4. Stop Conditions and Time Budget

Runbooks must specify conditions where **progression must halt**:

- Backup/recovery point missing or integrity unverifiable.
- Rollback artifact suspected compromised or carries an actively exploited severe vulnerability.
- Migration plan no longer reflects live data state.
- Decryption keys or permissions missing with no fallback.
- Concurrency/transaction state risks losing or duplicating transactions on revert.
- Logging/evidence path lost during an investigation-worthy incident.
- Affected services exceed the rehearsed runbook scope.
- Action could destroy vital forensic evidence.
- Required decision-maker or owner unreachable.
- Time budget exceeded, forcing transition to an alternate strategy.

**Time budgets** must encompass detection, decision, execution, and validation—not just rollback tool runtime. If time runs out, invoke **escalation and alternate recovery**, never bypassing extra controls just to beat the clock.

## 7. Rollback Planning for Stateless Applications

### 7.1. Favorable Conditions

Stateless applications roll back more cleanly when:

- Pre-release image/artifact digest is retained under policy.
- Build and deploy retain provenance, integrity checks, and versioning.
- Configs/secrets are compatible with both old and new versions.
- API contracts remain backward-compatible upstream/downstream.
- Session/token semantics preserve authentication/authorization.
- New state resides only in external services handling compatibility.
- Load balancer/DNS/mesh switches traffic swiftly and verifiably.
- Capacity suffices to run the old version during failback.
- Observability enables before/after comparison and fault detection.

Even a “stateless” service often relies on stateful databases, caches, queues, and IdPs; conclude only that the **application tier is stateless**, never that the **entire release is stateless**.

### 7.2. Progressive Delivery and Rollback

| Strategy | Advantages | Review Focus |
|---|---|---|
| **Rolling update** | Needs no full parallel environment | Old/new pods coexist; schema compatibility, max unavailable |
| **Canary** | Bounds blast radius and observes before expansion | Representative tenant/traffic sample, guardrails, promotion criteria |
| **Blue-green** | Prior environment ready for traffic switch | Shared DB, writable state, DNS caches, capacity, security policies |
| **Feature flags** | Rapidly disables new logic | Async side effects/data migrations persist |
| **Immutable deployments** | Reduces runtime drift and aids provenance | Old artifact stays trusted; keys/configs remain valid |
| **Shadow traffic** | Evaluates new compute paths with low impact | Must avoid side effects and leaking sensitive data via shadow |

**Rollback command succeeded** means only that the controller accepted the change. Verify that **every relevant pod/instance/region** runs the right version and traffic no longer reaches the faulty build.

### 7.3. Kubernetes Example: Evidence to Collect

A runbook should not merely say “kubectl rollout undo”; specify namespace/workload, context, target revision, image digest, and control gates.

~~~yaml
rollback_plan:
  strategy: "kubernetes-progressive-rollback"
  scope:
    environment: "production"
    cluster: "cluster-example"
    namespace: "payments"
    workload: "payments-api"
  known_good:
    application_revision: "rev-41"
    image_digest: "EXAMPLE_TRUSTED_DIGEST"
    configuration_revision: "config-12"
  prerequisites:
    - "Verified artifact provenance and current security policy"
    - "Database schema compatible with rev-41"
    - "IAM and KMS configuration remain compatible"
    - "On-call roles and cluster authorization tested"
  trigger:
    - "Confirmed cross-tenant authorization regression"
    - "Critical payment integrity check fails"
    - "Loss of required audit event path"
  steps:
    - "Freeze promotion and preserve current evidence"
    - "Confirm target revision and scope"
    - "Apply approved rollback through controlled CD mechanism"
    - "Verify all affected workloads are at the intended digest"
    - "Run transaction, authz and logging acceptance tests"
  stop_conditions:
    - "Schema or key compatibility unknown"
    - "Rollback artifact fails trust/security gate"
  closure:
    - "Business and security approvals documented"
    - "Evidence recorded and findings assigned"
~~~

This YAML is a **guidance template**, not an executable Kubernetes manifest or pipeline. Real execution must verify authorizations, cluster context, rollout history, and the live CD system.

### 7.4. Checking the Rollback Version Before Deployment

An older version might:

- Contain a newly disclosed vulnerability.
- Lack support for recently rotated certificates/trust chains.
- Fail to validate new tokens/claims.
- Fail to parse new schemas/events.
- Have logging lacking current requirements.
- Have revoked signatures or untrusted artifacts.
- Be incompatible with recently emitted queue messages.

Therefore, **known-good does not mean known-safe forever**. Review rollback candidate lists whenever security baselines, threats, or certificates change.

## 8. Data and Schema: Where Rollback Is Usually Hardest

### 8.1. Why Do Schema/Data Migrations Break Reversibility?

Suppose release V2 adds transaction status **PENDING_REVIEW**. V1 understands only APPROVED and REJECTED. Once V2 writes PENDING_REVIEW records and code rolls back to V1, the app may:

- Crash unable to parse the new status.
- Misinterpret it and finalize an incomplete transaction.
- Enter infinite error retries.
- Overwrite status with an invalid default.
- Double-process records because consumer semantics shifted.

**Reverting the schema so V1 runs** may force deleting or mutating created data, breaking integrity. Never assume schema rollback is safe without checking generated states.

### 8.2. Expand–Migrate–Contract

A viable strategy for many database changes:

1. **Expand:** add V1-compatible schema/fields/indexes while deploying V2.
2. **Adapt:** old and new versions read/write compatibly during a defined window.
3. **Migrate:** backfill data in checkpointed, idempotent batches while watching lag.
4. **Validate:** reconcile integrity, authorization, data classification, and backups.
5. **Cut over:** shift traffic/consumers once ready.
6. **Contract:** drop legacy paths only after the rollback window closes and risk/approvals permit.

This **preserves a compatibility window** allowing application rollback while the schema stays expanded. It does not fit every case; destructive changes, data laws, key rotation, and vendor APIs need tailored strategies.

### 8.3. Backward/Forward Compatibility Matrix

| Application | Schema v1 | Expanded Schema v1+v2 | Schema v2-Only |
|---|---|---|---|
| **Application v1** | Passes under old tests | PASS only if backward compatibility verified | Likely FAIL; prohibit blind rollback |
| **Application v2** | Likely FAIL if fields missing | PASS if thoroughly tested | PASS if data migrated accurately |
| **Rollback to v1 after V2 writes** | Viable only with conversion/replay | Potentially safe with dual-read and invariants | Usually requires fail-forward or valid restore |

This table is a qualitative model; real verdicts require **contract tests against real versions**.

### 8.4. Checkpoints, Reconciliation, and Transactional Integrity

Define:

- Last accepted timestamp and transaction sequence.
- Snapshots/backups, WAL, or event logs for replay.
- Reconciliation of transaction counts, balances/ledgers, foreign keys, and states.
- Halting writers/consumers to prevent uncontrolled concurrent writes.
- Idempotency keys, duplicate detection, and any exactly-once claims.
- Dead-letter queues, retry offsets, ordering, and poison messages.
- Backfills to external systems and customer-notified data.
- Audit trails for migration/replay actions and operator privileges.
- RPO and transactions needing manual reconciliation when unreplayable.

**Backup file checksums** do not replace business-transaction integrity checks. A byte-valid backup can still contain application-level inconsistent state.

### 8.5. Data Rollback and Information Protection Obligations

Restoring an older snapshot can:

- Resurrect data lawfully deleted under erasure requests.
- Reinstate outdated consent/permission states.
- Copy sensitive data into an unapproved region.
- Re-expose old tokens/secrets meant to be destroyed.
- Violate retention limits or wipe newer audit records.

Security reviewers must run a **data protection/privacy check** aligned with applicable obligations before major restores or replays. “Having a backup” does not grant carte blanche to restore data anywhere.

### 8.6. Choosing Fail-Forward When Rollback Corrupts Data

Fail-forward may be the right choice when:

- Schema v2 processed states unrepresentable in v1.
- A vendor supports only API v2.
- The old key was legitimately revoked and cannot/should not be restored.
- The old rollback image carries a critical vulnerability.
- V1 lacks tenant isolation mandated by current requirements.
- External side effects cannot be reversed.
- Data restore breaches business RPO limits.

In such cases, **holding the service in safe degraded mode** while shipping a compatible hotfix reduces risk better than trying to roll back the entire system.

## 9. IAM, Secrets, Encryption Keys, and Sessions

### 9.1. Reverting IAM Policies Does Not Immediately Revoke Live Access

When a release adds roles/service accounts or changes federation:

- Old and new policies can overlap during transition windows.
- Existing sessions and tokens can remain valid until expiry despite policy reverts.
- Resource-based policies, trust policies, and inherited grants may differ from expectations.
- Rollback might accidentally restore privileges revoked due to an incident.
- Break-glass paths might be removed, locking out the recovery team.
- Secrets issued to external vendors do not vanish when application config is reverted.

**Assertions to test:** in-scope principals hold only needed privileges, revoked old tokens are denied, required MFA remains enforced, emergency access is protected, and auditing functions.

### 9.2. Key Rotation and Data Compatibility

Encryption-related rollback must examine:

| Scenario | What to Check |
|---|---|
| V2 encrypts data using key K2 | Can/may V1 use K2 if it must read new data? |
| K1 needed to decrypt old backups | Do lifecycle/retention/rotation ensure K1 is not destroyed prematurely? |
| Recovery account must decrypt via K2 | Are IAM/KMS policies scoped properly and controlled restores PASSing? |
| K2 suspected compromised | Is reverting to K1 allowed, or must a trusted new key/IR recovery be used? |
| Secrets rotated at deploy | Can rollback version use new secrets without reactivating old secrets? |
| Certificate chain changed | Do clients/old services trust the chain, expiration, and revocation semantics? |

Never propose opening a wildcard KMS key policy to roll back “faster” when least-privilege grants suffice. If security policy mandates revoking an old key, select a strategy independent of that key.

### 9.3. Testing Keys/Privileges in a Recovery Context

- Test decryption/restoration using the **actual scoped recovery identity**, not root/admin.
- Use representative test datasets without leaking secrets/PII in logs.
- Verify access-denied paths for unauthorized principals.
- Confirm KMS/key-access audit logs.
- Verify key grants, regions, quotas, and dependencies.
- Test expired tokens/certificates and rotation capability during an IdP outage.
- Post-recovery, revoke temporary privileges granted for recovery.
- Record PASS/FAIL/UNKNOWN by scope, timestamp, and test ID.

A database restore job succeeding as superadmin does not prove the **production runbook** works safely under the recovery service identity.

## 10. Logging, Detection, and Forensic Evidence During Rollback

### 10.1. Do Not Sacrifice Auditability for Speed

Rollbacks happen amid chaos, reduced telemetry, heightened operator access, and rapid IAM/config edits—precisely when logs and evidence matter most.

Preserve:

- Change/deploy/rollback IDs, actors, approvers, and event timestamps.
- Old/new image digests, config revisions, migration checkpoints.
- Before/after IAM/network/KMS states within appropriate access bounds.
- Failed alerts or control assertions that triggered the rollback.
- Source → collector → SIEM status, parser, and detection rule versions.
- Monitoring gap intervals and alternate forensic evidence plans.
- Incident references if rollback relates to active compromise.
- Decision logs and communications with affected service owners.

### 10.2. End-to-End Logging Test

1. Pick a safe representative **security event** post-rollback, such as an approved controlled admin edit.
2. Record event ID, test actor, UTC timestamp, and synthetic resource.
3. Verify at source and routing/collector.
4. Confirm event arrival in the central index with required fields.
5. Verify detection rule/alert routing if tied to security objectives.
6. Check pipeline freshness, drops, retries, parser errors, and last-seen.
7. Save evidence, limitations, and retest owner.

**Healthy agent status** does not prove critical events were preserved. One arriving event also does not prove completeness across the rollback window; check source coverage, ingestion gaps, and retention.

### 10.3. Distinguishing Incident-Response Rollback from Release Rollback

When an **artifact shows signs of compromise**, reverting to the previous version is insufficient:

- Attackers may hold credentials/sessions or persistence elsewhere.
- A “known-good” backup/image may already be infected before the chosen point.
- Redeploying can overwrite forensic evidence.
- Active threats demand containment, eradication, trusted recovery, and credential hygiene.
- Incident commanders may require separate approvals for imaging, isolation, or system rebuilds.

**IR recovery** must assess the **trustworthiness of the recovery point**, not merely code compatibility. “Pre-release build” is not automatically clean.

## 11. Rollback Runbooks Operable Under Incident Pressure

### 11.1. Runbooks Must Guide Someone Other Than the Author

A good runbook never relies on tribal knowledge or an engineer's laptop. It must specify:

- Service objectives and recovery criteria.
- Triggers and decision authorities.
- Preflight prerequisites and execution permissions.
- Target environments/accounts/regions and how to verify exact scope.
- Approved artifacts/revisions and trust origins.
- Backup/restore points, schema compatibility, and keys.
- Step-by-step sequence **with checkpoints and stop conditions**.
- Data consistency and security acceptance tests.
- Criteria to continue rollback / stop / escalate / fail-forward.
- Notification channels, incident/change records, and owners.
- Evidence collection/checkpoints, logging, and auditing.
- Partial-failure scenarios and escape hatches.
- Privilege-cleanup plan after recovery completes.
- Link to latest rehearsal test and its limitations.

### 11.2. Sample Runbook

~~~yaml
runbook:
  id: "REL-RB-2026-008"
  version: "1.3"
  service: "payments-api"
  environment: "production"
  purpose: "Return to a security-acceptable release state"
  owners:
    release: "release-lead"
    runtime: "platform-on-call"
    data: "database-owner"
    security: "security-assurance-reviewer"
    decision: "authorized-incident-or-service-owner"
  trigger_examples:
    - "Confirmed tenant authorization violation"
    - "Transaction integrity gate failure"
    - "Required audit source becomes unavailable after release"
  approved_scope:
    clusters: ["prod-cluster-example"]
    application: "payments-api"
    database: "payments-db"
  required_prerequisites:
    - "Verify old artifact digest/provenance and security baseline"
    - "Verify schema forward/backward compatibility"
    - "Verify last consistent checkpoint and reconciliation plan"
    - "Verify IAM/KMS/logging and change approval"
    - "Verify communication and recovery personnel readiness"
  execution:
    - step: "Freeze promotion and preserve evidence"
      owner: "release-lead"
    - step: "Capture production state and checkpoint"
      owner: "platform-on-call"
    - step: "Quiesce or route affected traffic as approved"
      owner: "platform-on-call"
    - step: "Apply version-specific rollback or fail-forward strategy"
      owner: "release-lead"
    - step: "Reconcile data and pending messages"
      owner: "database-owner"
    - step: "Verify authz, keys, logging and business functionality"
      owner: "security-assurance-reviewer"
    - step: "Approve resumed normal operation and clean up privileges"
      owner: "authorized-incident-or-service-owner"
  stop_conditions:
    - "Artifact is no longer trusted"
    - "Old schema cannot interpret new data"
    - "Snapshot or recovery key unavailable"
    - "Transaction duplication/loss cannot be bounded"
  expected_evidence:
    - "Before/after inventory and deployment revision"
    - "Execution log and decision timestamps"
    - "Business reconciliation and security test results"
    - "Risk exceptions and monitoring gaps"
  closure_verdict: "NOT_YET_EXECUTED"
~~~

This is an **illustrative** runbook, not production-ready commands. Real systems need dry-run modes, exact permissions, explicit paths, process controls, and guardrails against executing in the wrong account.

### 11.3. Commonly Forgotten Prerequisites

- Registry garbage-collected the old image.
- Artifact signature/key trust rotated and policy rejects the old one.
- Snapshots deleted or retention insufficient.
- KMS key disabled, pending deletion, or in another region.
- Cluster lacks quota to run blue and green concurrently.
- DB schema already contracted, losing backward compatibility.
- Message consumers emitted/read new events incompatible with old versions.
- Incident occurs during an IdP outage while the runbook assumes SSO.
- New certificate/secret incompatible with older clients.
- Vendor deprecated old API/version.
- Runbook permissions tested only in staging, not production.
- The lone authorized executor is off-call or left the company.
- Alert parser changed; dashboard looks “green” due to missing telemetry.
- Rolling back to the old image violates a new security policy.

Run **live preflight checks** on critical assumptions immediately before release, rather than rubber-stamping them.

### 11.4. Rollback Permissions and Least Privilege

Rollback permissions must suffice for recovery without becoming unrestricted admin accounts:

- Dedicated, named release/rollback roles.
- Separate permissions for deploy, traffic switching, backup restore, KMS, and IAM.
- Grant elevated permissions just-in-time with expiry.
- Emergency access available if the IdP is down, with independent auditing where feasible.
- Never store plaintext secrets inside runbooks or artifacts.
- Require approval and audit trails for data deletion/restoration actions.
- Post-recovery, revoke temporary privileges and audit sessions/tokens.
- Test permission validity periodically so missing access is not discovered mid-incident.

A runbook with unchecked access paths can look complete yet be **unexecutable when needed**.

## 12. Canary, Blue-Green, and Feature Flags in Rollback Plans

### 12.1. Canary Bounds Blast Radius Without Guaranteeing Reversibility

**Canary** shifts a fraction of traffic/tenants to the new version, measuring health/security before promotion. Define:

1. **Sample scope:** do tenants, regions, traffic types, data, and roles represent key risks?
2. **Observation duration:** does it span batch jobs, cache TTLs, token lifetimes, and peak load?
3. **Security signals:** authorization anomalies, token errors, audit gaps, secret access, tenant leakage.
4. **Business invariants:** transaction balances, order duplication, latency, state consistency.
5. **Stop conditions:** which indicators breaching thresholds halt promotion?
6. **Rollback target:** which build is chosen, and does it remain trusted?
7. **Data compatibility:** did the canary write new-format records into a shared database?
8. **Parallel versions:** do old and new clients/consumers handle shared messages?
9. **Capacity:** does the stable cohort have capacity to absorb 100% traffic back?
10. **Evidence:** records bound to release/digest/tenant to trace results.

**Never run canaries only on low-risk tenants** and assume all users/regions are safe. If sensitive data or privileged paths need separate verification, test within that exact scope.

### 12.2. Blue-Green Switches Traffic Fast, Yet Carries Shared-State Risk

Blue-green can quickly route back to the prior cluster. However:

- Both clusters may write to a shared database/schema v2.
- Session cookies, auth claims, or API protocols may differ.
- Public DNS caching can keep routing clients to green after switchback.
- Queue consumers may process concurrently, causing duplication.
- Encryption keys/secret versions may differ between clusters.
- Logging/detection rules may be onboarded only on green.
- The blue artifact may be outdated against current security policy.

Test **end-to-end traffic draining, read/write compatibility, credential scope, and log source coverage**, not just flipping a deployment dashboard color.

### 12.3. Feature Flags Do Not Undo Side Effects

A feature flag is a useful containment control when designed upfront, yet:

- Already-launched background jobs can continue sending webhooks.
- Generated export files persist and require access/retention management.
- Data migrations may already have transformed records.
- API clients may have cached new schemas/responses.
- Tokens with new scopes remain valid; disabling the flag does not revoke them.
- Emails/notifications or external payments cannot be unsent.

Treat a **kill switch** as a security control: define who can trigger it, audit it, default fail-safe, enforce effective windows, and test that disabled paths are genuinely unreachable.

### 12.4. Promotion and Rollback Should Share Immutable Evidence

A release controller should link:

- Release ID and change approvals.
- Source revision, pipeline run, build provenance.
- Image/artifact digests, config/secret version references.
- Traffic weights per region/tenant and timestamps.
- Control assertions and smoke/security test outcomes.
- Trigger thresholds and rollback approver.
- Post-traffic-switch evidence.
- Inventory of all workloads still running old/new versions.
- Reconciliation outcomes for stateful dependencies.

If “production version” is tracked only by a mutable tag, reviewers cannot verify which exact version was rolled back.

## 13. Rollback Triggers and Go/No-Go Decisions

### 13.1. Triggers Grounded in Security and Business Objectives

Triggers can include:

| Trigger | Signal / Evidence to Verify | Action to Consider |
|---|---|---|
| **Authorization regression** | Controlled test or evidenced alert of cross-tenant/privilege leak | Stop promotion, isolate, roll back, or hotfix |
| **Critical secrets/identity gap** | Over-privileged key/token, MFA bypass, failed revocation | Revoke/reduce access; assess incident |
| **Transaction integrity failure** | Reconciliation mismatch, duplicates, invalid states | Stop writes where appropriate, preserve checkpoints, fix data |
| **Loss of required audit logs** | Missing synthetic event verified in pipeline; source silence | Halt change, restore telemetry, assess blind spot |
| **Availability breach** | Error budget, latency, critical workflow failures | Switch traffic / roll back per SLO and risk |
| **Data leakage indicator** | Substantiated incident/security alert | IR triage; rollback does not replace incident containment |
| **KMS/backup failure** | Decrypt/restore test FAIL or wrong key access | Hold stateful cutover, fix key plan, retest |
| **Untrusted artifact** | Provenance/signature mismatch or suspected compromise | Freeze rollout, isolate, trusted recovery |
| **Region/tenant asymmetry** | Cohort missing config or running stale artifact | Check population; partial rollback if safe |
| **Third-party incompatibility** | Changed contract/API response, webhook retries/dupes | Disable integration; fail-forward/compensate |

Never trigger automated rollback on an unverified metric spike if rollback itself could corrupt data. Yet for pre-defined **hard security gates** with reliable signals, waiting too long for approvals can worsen impact. Define clear policies for auto-pause, auto-rollback, and human decisions.

### 13.2. Safe Decision Tree

~~~mermaid
flowchart TD
    S["Security/business trigger"] --> V["Validate scope and signal quickly"]
    V --> IR{"Active compromise or sensitive data impact?"}
    IR -- "Yes" --> INCIDENT["Incident commander + containment + evidence"]
    IR -- "No" --> H["Release/operations owner assessment"]
    INCIDENT --> H
    H --> COMP{"Old artifact and data backward-compatible?"}
    COMP -- "Yes" --> OLD{"Old release still meets security baseline?"}
    OLD -- "Yes" --> RB["Rollback via approved runbook"]
    OLD -- "No" --> ALT["Fail-forward, isolation or trusted recovery"]
    COMP -- "No/Unknown" --> ALT
    RB --> TEST["Functional + data + security verification"]
    ALT --> TEST
    TEST --> PASS{"Required invariants PASS?"}
    PASS -- "No" --> ESC["Escalate, keep containment, alternate recovery"]
    ESC --> H
    PASS -- "Yes" --> REVIEW["Closure, residual risk and follow-up"]
~~~

### 13.3. When Is Auto-Rollback Appropriate?

Auto-rollback fits **stateless, non-destructive changes with tested compatibility** and reliable metrics. Requirements include:

- Triggers with low false positives and data-quality checks.
- Old version verified trusted and compatible.
- Traffic routing capable of clean draining/restoration.
- No irreversible data decisions involved.
- Loop protection against endless auto-retry/rollback thrashing.
- Events logged and routed to accountable owners.
- Post-rollback monitoring and fallback if rollback fails.
- Controls preventing attackers from abusing triggers to force downgrade to a vulnerable release.

**Never enable auto-rollback** for destructive schema, key-lifecycle, or forensic-sensitive incident scenarios simply because the deployment tool offers an auto-rollback flag.

### 13.4. Do Not Equate Alerts with Causal Proof

A post-deploy authorization alert could stem from a real test, a parser bug, or an active attack. Rapidly verify source, version, data quality, and context before deciding. Even before confirming root cause, **high-impact risk may justify immediate containment**. Record “signal confirmed, root cause pending” rather than declaring the release guilty without proof.

## 14. Post-Rollback State Verification

### 14.1. Three Validation Layers

**Layer 1 — Deployment/runtime state:**

- Target image digest/config revision matches scope.
- No unintended old/new pods still receiving traffic.
- Required IAM, network, KMS, secrets, and feature flags active.
- DNS/load balancer/mesh routing matches intended state.

**Layer 2 — Business/data state:**

- Core APIs and background workers operational.
- Transactions/ledgers/data records reconciled.
- No duplicates/missing messages exceeding tolerance.
- Third-party side effects/notifications handled.
- Backlogs, retries, DLQs, and consumer offsets healthy.

**Layer 3 — Security assurance:**

- Positive/negative authn/authz tests PASS.
- Privileged paths enforce active controls.
- Old artifact satisfies supply-chain trust with no new blocking risks.
- Cryptographic keys/decrypt/restore work under least privilege.
- Audit events and in-scope detections remain evidenced.
- No unapproved changes to data boundaries, regions, or retention.
- Temporary emergency privileges revoked when appropriate.

### 14.2. Example Validation Matrix

| Assertion | Appropriate Test | PASS When | Evidence |
|---|---|---|---|
| **REL-RB-A01: Deploy scope** | Compare cluster inventory and digests | All rollback workloads match target artifact | Runtime export, release diff |
| **REL-RB-A02: Access control** | Negative cross-tenant requests | Cannot read/modify another tenant's resources | Authz test results, audit events |
| **REL-RB-A03: MFA/privilege** | Effective permissions, controlled logins | No unapproved privileged bypass | IAM snapshot, deny tests |
| **REL-RB-A04: Data integrity** | Transaction-level reconciliation | Locked invariants hold; any gaps dispositioned | DB checks, reconciliation |
| **REL-RB-A05: Token lifecycle** | Revocation/expiration tests | Prohibited old tokens rejected | Auth tests, revocation logs |
| **REL-RB-A06: Crypto/recovery** | Decrypt/restore representative data | KMS/backups operate within approved scope | Restore record, key access |
| **REL-RB-A07: Telemetry** | Synthetic security event | Event reaches SIEM with required fields/timing | Source/ingest/alert IDs |
| **REL-RB-A08: Business service** | Core workflows + latency/errors | Service acceptance satisfied | Functional health tests |
| **REL-RB-A09: Incident evidence** | Verify forensic/evidence references | Investigative data intact | Evidence manifest, custody |
| **REL-RB-A10: Monitoring** | Source silence/drift check | Alert fires when source/critical control fails | Controlled fault test |
| **REL-RB-A11: Third party** | Idempotency and webhook replay tests | No duplicate side effects beyond tolerance | Partner test, dedupe record |
| **REL-RB-A12: Cleanup** | Audit temporary privileges/sessions/flags | No unauthorized leftover elevated access | IAM/change history |

Track **PASS/FAIL/INCONCLUSIVE/NOT_TESTED** per assertion. An unexecuted test must not be marked PASS. If 8/12 pass while 4 critical assertions lack evidence, never report “rollback successful” without disclosing limitations.

### 14.3. Retesting Across the Actual Population

Suppose a rollout spanned 30 deployments across three regions: 20 reverted to the old version and passed tests, 5 remain on the new version isolated, 3 are unchecked, and 2 lost telemetry.

If all deployments must return to an approved recovered state, **verified recovery coverage = 20/30 = 66.7%** at that moment. Never report 20/20 = 100% as full recovery; unverified deployments stay in the denominator.

If an **approved partial rollback plan** exists, explicitly list deployments authorized to stay on the new build and verify their controls rather than blending them into “rollback version coverage”.

### 14.4. Real Rollback Evidence Differs from Rehearsal Evidence

- **Rehearsal evidence:** proves the procedure works under simulated scenarios and conditions.
- **Actual execution evidence:** confirms that during a real incident/release, execution met version, data, scope, and acceptance rules.
- **Ongoing evidence:** monitors drift, delayed faults, long-running jobs, and exceptions post-recovery.

All three support assurance, yet none replaces the others.

## 15. Rehearsals, Tabletops, and Fault Simulation

### 15.1. Types of Exercises

| Exercise | Objective | Limitations |
|---|---|---|
| **Tabletop** | Verify roles, decisions, communications, triggers, stop conditions | Does not prove code/data rollback actually works |
| **Runbook walkthrough** | Spot missing steps, permissions, dependencies, ambiguities | Does not verify timing or runtime enforcement |
| **Staging technical rehearsal** | Execute rollback with representative artifacts/schemas | May lack production data volume or IAM/region parity |
| **Pre-production controlled drill** | Near-real path test measuring gates and capacity | Must isolate from real data/traffic |
| **Canary rollback test** | Verify within bounded live rollout scope | Does not prove all regions or background workloads |
| **DR/recovery exercise** | Test major failure-domain recovery | High cost/risk; requires dedicated approval |
| **Authorized fault injection** | Test monitoring, fault detection, rollback/stop behavior | Requires blast-radius guardrails and abort switches |

**Never run fault injection in production without proper authorization, safety plan, and abort capability.** Use suitable test environments and synthetic data.

### 15.2. Hypothesis-Driven Rehearsal Design

A sound rehearsal includes:

1. **Hypothesis:** “When V2 deploy fails, we can revert to V1 while preserving data/key compatibility.”
2. **Initial state:** exact before/after artifacts, configs, schemas, and privileges.
3. **Fault injection:** controlled failure, e.g., readiness or authorization test failing in canary.
4. **Detection:** measure time from failure to appropriate alert.
5. **Decision:** authorized person chooses rollback/fail-forward via decision tree.
6. **Execution:** run runbook, logging commands and checkpoints.
7. **Verification:** application/data/security assertions.
8. **Recovery outcome:** measure timing and data loss against milestones.
9. **Evidence & debrief:** failed steps, false assumptions, findings, corrective actions.
10. **Retest:** fix runbook/controls and rerun critical failure cases.

### 15.3. Sample Rehearsal Result

~~~yaml
exercise_id: "REL-RB-EX-2026-008"
runbook_id: "REL-RB-2026-008"
service: "payments-api"
scenario: "rollback-after-canary-authorization-regression"
environment: "pre-production-representative"
started_at: "2026-11-28T06:00:00Z"
ended_at: "2026-11-28T06:52:00Z"
scope:
  deployments_required: 8
  deployments_verified: 8
  database_schema: "expanded-v2-compatible"
  representative_data_set: "synthetic-orders-with-v1-v2-states"
fault:
  type: "controlled-authorization-negative-test-failure"
  approved_by_role: "resilience-test-owner"
timeline:
  signal_detected_at: "2026-11-28T06:06:00Z"
  rollback_decided_at: "2026-11-28T06:11:00Z"
  traffic_restored_at: "2026-11-28T06:32:00Z"
  data_verified_at: "2026-11-28T06:40:00Z"
  security_verified_at: "2026-11-28T06:47:00Z"
  business_accepted_at: "2026-11-28T06:52:00Z"
security_assertions:
  authorization: "PASS"
  iam: "PASS"
  data_integrity: "PASS"
  audit_event_delivery: "PASS"
  artifact_provenance: "PASS"
  temporary_privileges_revoked: "PASS"
result: "PASS_WITH_SCOPE"
evidence_refs:
  - "REL-EV-2026-021"
  - "REL-EV-2026-022"
  - "REL-EV-2026-023"
limitations:
  - "Preproduction data volume is smaller than production"
  - "No public DNS propagation path tested"
reviewer_role: "security-assurance"
~~~

All data is **illustrative**, not a real exercise outcome. Never assume production will meet RTO solely from a 52-minute pre-production rehearsal if traffic, volume, and dependencies differ.

### 15.4. Testing Adverse Conditions, Not Only Happy Paths

- Runbook executor absent.
- IdP down, requiring break-glass.
- Container registry unreachable or image garbage-collected.
- KMS key disabled or region-restricted.
- Queue holds V2 messages unreadable by V1 consumers.
- One region rolls back cleanly while another fails.
- Backup valid yet restore times out on capacity.
- Logging collector fails mid-rollback.
- Legacy vendor API no longer supported.
- Rollback image has a known critical vulnerability.
- Emergency approval channel unreachable.

Rehearsals should **prioritize high-risk failure modes**, not try to break production indiscriminately.

### 15.5. Representativeness Criteria

Rehearsals provide stronger evidence when key conditions match reality:

- Versions and image digests.
- IAM/KMS policies and identity paths.
- Network segmentation/latency/regions.
- Data schema/content/volume and traffic shape.
- CI/CD/change workflows, secret stores, and trust chains.
- Quotas, capacity, DNS, and load balancer semantics.
- Logging/detection/alert routing.
- On-call staff execution capability against the runbook.
- Applicable business goals and security assertions.

Byte-for-byte parity is not always needed, yet **differences capable of altering conclusions must be documented with compensating plans**.

## 16. People Readiness and Decision Authority

### 16.1. Roles in a Trustworthy Rollback

| Role | Responsibility |
|---|---|
| **Release manager** | Coordinates change, pauses promotion, tracks artifact/rollout scope, maintains decision record |
| **Service/business owner** | Confirms business goals, outage tolerance, degraded mode, and customer impact |
| **SRE/platform/on-call** | Executes routing, deployment, infrastructure rollback, health monitoring |
| **Database/data owner** | Checkpoints, quiesces writes, restores, reconciles, replays |
| **Identity/KMS owner** | Recovery privileges, key compatibility, revocations, secret lifecycle |
| **Security assurance** | Verifies control assertions, evidence quality, scope, and verified outcomes |
| **SOC/IR** | Triages incident indicators, preserves evidence, maintains detection continuity |
| **Privacy/legal/compliance** | Advises on data, contractual, and notification obligations |
| **Risk owner** | Approves residual risk or exceptions within delegated authority |
| **Communications lead** | Coordinates technical/business notifications per policy |
| **Third-party contact** | Coordinates with vendors when APIs/support/DR depend on external services |

One individual may wear multiple hats in smaller teams, but ownership and sign-off for **critical data/security decisions** must be clear with backup contacts.

### 16.2. Illustrative RACI

R = Responsible, A = Accountable, C = Consulted, I = Informed.

| Activity | Release | Service Owner | Platform/DB | Security/IR | Risk Owner |
|---|---|---|---|---|---|
| Define rollback strategy | **A** | C | **R** | C | I |
| Approve business/security gates | R | **A** (business) | C | **R** (security) | C |
| Trigger standard rollback | **A** (per policy) | C | R | C | I |
| Incident containment | C | C | R | **A/R** (per IR plan) | I |
| Data restore/destructive action | C | **A** (per gov.) | **R** | C | C |
| Security validation | I | C | R | **A/R** (assurance) | I |
| Accept residual risk | C | C | C | C | **A/R** |
| Record/closure | **A/R** | C | R | C | I |

This RACI is illustrative; align permissions with actual systems and policies. Never allow a single operator to execute a destructive restore and self-approve the outcome where policy requires independence.

### 16.3. Operator Readiness Conditions

- On-call rotation and backup owners reachable.
- Runbook tested by someone other than its author.
- Privileged access verified pre-release, not assumed.
- Fallback path ready if IdP/SSO or chat tooling is down.
- Alternate approvers listed with appropriate authority.
- Two-person check enforced for dangerous operations per policy.
- Independent incident/change notification channel available.
- Training refreshed when runbooks change.
- Zero reliance on secrets stored on personal laptops.
- Handover process active when owners or vendors change.

### 16.4. Communication During and After Rollback

A communication plan must separate:

**During incident:** who decides, who coordinates, who touches traffic/data, update cadence, and out-of-band channels if internal tools fail.

**Post-recovery:** service status, residual data uncertainty, privacy/security impact, follow-up investigation, and which customers/partners require notice under obligations.

Never announce “zero data loss” before reconciliation finishes. Never jump to declaring a breach solely because a rollback occurred; if evidence indicates a security incident, follow IR procedures.

## 17. The Old Version May No Longer Be Safe: Security Regression Risk

### 17.1. Reintroducing Vulnerabilities via Rollback

Suppose release V2 patches an actively exploited CVE on a public API, yet causes a regression breaking a key payment flow. Rolling back to V1 restores payments but reopens the vulnerability.

Decisions must compare:

- **Availability/integrity impact of keeping V2.**
- **Exposure and exploitation risk of reverting to V1.**
- **Feasibility of hotfixing V2** to resolve the functional bug.
- **Availability of tested temporary mitigations** (narrowing routes/privileges/exposure).
- **Safe degraded mode** such as read-only or disabling the affected endpoint.
- **Timeframe, owner, and residual risk approval conditions.**

Never call an old version “known-good” when it carries an unmitigated vulnerability. A previously approved build may no longer satisfy current security policy at rollback time.

### 17.2. Risk Decision Record

A decision when the old version carries risk must document:

1. New version, rollback version, and known vulnerabilities.
2. BIA/security impact and threat scenarios.
3. Current incident state and confidence level.
4. Alternatives: roll-forward, traffic isolation, mitigated rollback, safe degraded mode.
5. Compensating controls with test evidence and scope.
6. Properly authorized owner/approver.
7. Decision start/end timestamps and expiry.
8. Revocation triggers (active exploitation, mitigation failure, rising impact).
9. Next patch/retest milestone.
10. Evidence and audit history.

Where laws or contracts prohibit exceptions, internal risk acceptance never converts non-compliance into compliance.

### 17.3. Cleanliness of the Recovery Point

During a supply-chain incident, both V1 and V2 artifacts might have been built by a compromised pipeline. An old image digest does not prove origin trustworthiness on its own. Check:

- Were trust roots or signing keys exposed?
- Was the pipeline run protected at build time?
- Does artifact provenance remain trustworthy and policy-compliant?
- Does the image/package contain malware/persistence, leaked secrets, or vulnerable dependencies?
- Has the compromise window been bounded?
- Are backups/data snapshots clean under the investigated threat scenario?
- Have credentials/sessions been revoked and rotated?

**Trusted recovery** typically requires additional IR and forensics; normal rollback cannot prove attackers were evicted.

## 18. Linking Change/Release Assurance to Rollback

### 18.1. Requirements That Must Start at Release Design

Rollback readiness cannot be bolted on at the end of a sprint. From initial change design:

- Define the rollback horizon (window during which revert remains feasible).
- Specify schema/API/queue contract versions that must stay compatible.
- Select migration, feature-flag, and traffic strategies.
- Define data checkpoints and replay/compensation.
- Set artifact retention and integrity controls.
- Plan permissions and key lifecycles.
- Pick monitoring and decision triggers.
- Define functional/security recovery acceptance criteria.
- Schedule pre-release rehearsals proportionate to risk.
- Assign owners and time budgets aligned with BIA.

A release designed **without safe backward rollback** can still deploy if fail-forward/recovery has adequate evidence and authority, yet must never be labeled “rollback-ready” in the full sense of reversion.

### 18.2. Pre-, Mid-, and Post-Release Gates

| Phase | Question | Evidence |
|---|---|---|
| **Design** | Which data/privilege boundaries change and what reversal strategy fits? | Change impact, threat model, dependency map |
| **Build** | Do both rollback and release artifacts have trusted provenance? | Digests, build records, security scans |
| **Pre-deploy** | Are schemas/keys/migrations compatible, and backups/permissions ready? | Compatibility/restore tests, preflight |
| **Canary** | Can signals catch security/business regressions fast enough? | Synthetic events, health/SLO/security tests |
| **Go/no-go** | Are approvers and alternate strategies ready if rollback is unsafe? | Decision record, runbooks, risk acceptance |
| **Post-deploy** | Were runtime/security and rollback horizon verified? | Population checks, live digests, monitoring |
| **Closure** | Are evidence verified and exceptions/remediation tracked? | Release assurance report, retest results |
| **Continuous** | Do artifacts/keys/runbooks stay compatible as the environment evolves? | Periodic rehearsals, drift triggers, audits |

### 18.3. Change Assurance vs. Release Assurance

**Change assurance** examines the impact of one change and its affected controls. **Release assurance** verifies that a coordinated package/version combining multiple changes can deploy and operate safely—including how failures are handled.

A release of 10 small changes can create **cumulative risk** (e.g., code V2 + schema V2 + KMS policy V2 + parser V2); even with every ticket approved, the combined release's rollback path can still FAIL.

### 18.4. Out-of-Pipeline Changes

Manual console edits, vendor updates, emergency actions, or autoscaling can break runbook assumptions:

- IAM roles modified outside IaC.
- Keys disabled or scheduled for deletion.
- Legacy vendor APIs deprecated.
- Cloud resources/regions automatically replaced.
- Runtime images drifting from deployment manifests.
- Log pipeline modifying parsers.

Require **drift detection and revalidation triggers** so rollback readiness stays valid beyond runbook authoring.

## 19. Evidence Contract for Rollback Readiness

### 19.1. Attributes of Sound Evidence

An evidence artifact must answer:

- **Assertion:** which condition is being proven?
- **Scope:** service, env, cluster, region, data class, release version?
- **Time:** when collected, which test period, still valid?
- **Source:** originating system, executor, method?
- **Relevance:** does it directly support rollback/security criteria?
- **Sufficiency:** does it cover enough scenarios, assets, and data states?
- **Reliability:** are source/method trustworthy and collector privileges appropriate?
- **Integrity:** is the artifact protected and verifiable?
- **Result:** PASS/FAIL/INCONCLUSIVE/NOT_TESTED and rationale?
- **Limitations:** untested cases, assumptions differing from production?
- **Ownership:** who is accountable and who reviewed?
- **Freshness:** do version/key/schema changes trigger retesting?

### 19.2. Example Evidence Register

| Evidence ID | Artifact | Assertion | Limitations |
|---|---|---|---|
| **REL-EV-001** | Artifact manifest, image digest, signature/provenance | Rollback image trusted per policy | Does not prove business behavior |
| **REL-EV-002** | V1↔V2 schema compatibility tests | Old app reads required data types | Test dataset smaller than production |
| **REL-EV-003** | DB backup/restore rehearsal | Data restore and integrity gates | Does not represent another failure region if untested |
| **REL-EV-004** | Effective IAM/KMS permissions and deny tests | Recovery identities hold right access | Point-in-time snapshot; no proof against later drift |
| **REL-EV-005** | Synthetic audit event trace | Logging/detection operational post-rollback | One event does not cover all event classes |
| **REL-EV-006** | Traffic switch exercise | Routing/proxy/DNS cleanly revert to old build | External cache/TTL behavior may differ |
| **REL-EV-007** | Transaction reconciliation report | No discrepancies exceeding scope tolerance | Excludes external side effects outside source |
| **REL-EV-008** | Approved runbook and drill | Staff, tools, and authority can execute | Owners/permissions can change |
| **REL-EV-009** | Canary rollout/rollback record | Blast radius bounded, triggers work | Does not prove full-scale rollout |
| **REL-EV-010** | Old artifact security vulnerability review | Rollback avoids unresolved blockers | Advisories and exposure change over time |

### 19.3. Digests Matter, Yet Are Not Complete Evidence

Hashes/digests match an artifact against a trusted reference. Yet if an attacker controls **both the artifact and digest record**, matching values do not prove safety. Signed provenance adds assurance when trust roots are protected, though it cannot prove bug-free code. Evidence stores need **ACLs, retention, access audits, immutable/append-only safeguards where suitable, and independent reviews**.

### 19.4. Versioning and Historical Truth

When a rollback test FAILs and then PASSes after remediation:

- Retain the original FAIL and timestamp.
- Record issue, root cause, remediation, and tester.
- Create new evidence for the PASS without overwriting the FAIL.
- Version runbooks, tools, artifacts, keys, and schemas.
- If risk is accepted, record scope/approver/expiry separately.
- Never rewrite prior-period metrics to PASS just because this period fixed it.

**Honest history** shows whether recoverability genuinely improved or merely changed measurement methods.

## 20. Risk Exceptions and Decisions When Rollback Is Unready

### 20.1. When Must an Exception Be Evaluated?

Suppose a release must patch a severe advisory, yet full database rollback remains unproven. Options to weigh:

- Halt release and apply mitigations on the older version.
- Split the release into compatible increments.
- Build a fail-forward path instead of forcing rollback of a destructive change.
- Operate in read-only/degraded mode within approved limits.
- Deploy after backup/rehearsal and confirming sufficient on-call capacity.
- Temporarily accept residual risk if policy and obligations allow.

Never choose “ship unready” solely for business deadlines, nor use “no rollback” to stall critical security patches indefinitely. Conduct a **two-sided risk assessment**.

### 20.2. Sample Exception Decision Record

~~~yaml
decision_id: "REL-RISK-2026-008"
release_id: "REL-2026-042"
service: "payments"
issue: "Data migration has no verified backward rollback"
security_objective: "Maintain transaction integrity and recoverability"
assessment:
  state: "NOT_ROLLBACK_READY_FOR_SCHEMA"
  risk_if_deploy: "Data incompatibility during failure"
  risk_if_delay: "Exposure remains on previous release"
  context_confidence: "HIGH_FOR_SCHEMA_CONDITION"
alternatives:
  - "Split expand/migrate/contract"
  - "Fail-forward correction with verified recovery checkpoint"
  - "Delay destructive contract step"
proposed_controls:
  - "Representative backup/restore rehearsal"
  - "Write quiescence and replay/reconciliation procedure"
  - "Canary with security and business acceptance"
approval:
  state: "PENDING"
  risk_owner_role: "payments-risk-owner"
  valid_from: null
  valid_until: null
conditions_to_release:
  - "Independent approval within permitted policy"
  - "No critical data-integrity or security gate failed"
  - "Fail-forward and recovery test evidence available"
next_review_at: "2026-11-29T00:00:00Z"
status: "NOT_APPROVED"
~~~

This is a **hypothetical pending record**, not an active exception. Valid exceptions require formal approval, scope, expiration, compensating controls, and review rules under policy.

### 20.3. Authority Boundaries

A release manager may trigger standard application rollbacks per playbook, yet **does not necessarily hold authority to accept data loss beyond RPO, drop logging, open wildcard KMS access, or breach data-protection obligations**. Such decisions belong to service/risk/data/security owners and governing rules.

**Risk acceptance never turns a FAILED control into PASS** and never waives contractual or legal duties.

## 21. Security Incidents, Ransomware, and Trusted Recovery

### 21.1. When Normal Rollback Is Insufficient

A functional bug can often be resolved via code rollback if data is compatible. Under suspected **compromise**, also inspect:

- Entry points, persistence, and potential active attacker access.
- Exposed secrets/certificates/tokens awaiting rotation.
- Whether backups/artifacts were touched by the attacker.
- Whether recovery points predate the attacker's ability to alter data.
- Whether control-plane identities and IaC sources of truth remain trustworthy.
- Whether immediate restore/rollback destroys forensic evidence.
- Whether an isolated recovery environment can validate cleanliness before reopening traffic.
- Whether logging/detection can spot re-compromise.

Invoke **incident response and cyber recovery** under proper authority rather than labeling an old-version rollback “incident resolved”.

### 21.2. Clean Recovery Assertions

| Assertion | Appropriate Verification |
|---|---|
| Recovery artifact trusted | Provenance, known compromise window, independent verification |
| Runtime free of known persistence | Forensic triage/hunting within authorized scope |
| Identity boundary restored | Credential rotation/revocation tests, effective permissions |
| Data integrity acceptable | Transaction reconciliation, trusted checkpoints |
| Recovery keys secure | KMS access isolation, key lifecycle checks |
| Network isolation prior to traffic | Egress/ingress tests, segmentation |
| Telemetry/detection active | Synthetic events, alert routing |
| Business functionality met | Core workflow acceptance |
| Residual uncertainties governed | Incident/risk owner decisions and follow-up |

No single check proves absolute “system cleanliness”. State threat scope, evidence, methods, and limitations.

### 21.3. Preserving Evidence During Recovery

- Mark timestamps, actors, systems, and volume/resource IDs per policy.
- Create immutable/controlled copies where permitted and appropriate.
- Record evidence origins, digests/references, collection methods, and custody.
- Exclude secrets and raw customer PII from broadly shared reports.
- Avoid overwriting critical instances/logs unless required for containment.
- When forced into emergency restoration, document which data may be lost or unobservable.
- Link incident cases, change/release records, and forensic evidence.

Urgent actions to restore availability may be justified, yet still require assessing impacts on evidence and legal/privacy duties.

## 22. Third-Party Dependencies and Irreversible Side Effects

### 22.1. What a Release May Have Already Emitted Externally

Rollback cannot undo events already processed by external systems. Examples:

- A payment or refund already settled by a payment processor.
- Emails, SMS, or push notifications delivered to customers.
- Webhooks received and acted upon by partner vendors.
- Data exported to analytics or subprocessors and persisted there.
- Identity federation creating external tokens or sessions.
- DNS/certificate changes cached by clients.
- Keys/data replicated to recovery regions.
- Legal/contractual notices sent and taking effect.

A runbook that only restores a local database can leave **internal systems out of sync with external effects**.

### 22.2. Compensation Instead of “Reversing” Business Events

Once a payment clears, do not issue an ad-hoc “reverse payment” database edit as if it never happened. Instead:

1. Identify the original transaction and partner-confirmed status.
2. Confirm business rules permit refund/void/compensation.
3. Evaluate idempotency, retries, settlement, and audit trails.
4. Obtain owner/approval for financial or sensitive-data actions.
5. Execute compensation via supported APIs/processes.
6. Reconcile internal records against the partner post-compensation.
7. Preserve historical trails; never delete transactions to “clean up” data.
8. Evaluate customer notifications and related obligations if needed.

This follows **compensating business transaction** principles; not every external side effect has a valid reversal.

### 22.3. Replay and Idempotency

| Scenario | Risk | Guardrail |
|---|---|---|
| Consumer processed v2 event; producer rolls back to v1 | Consumer parses mismatched schema | Contract/schema compatibility tests |
| Replaying messages after restore | Duplicate orders or refunds | Reliable idempotency keys and dedupe stores |
| Rewinding queue offsets | Consumer reruns side-effecting work | Checkpoints, dedupe, reconciliation |
| Job interrupted mid-flight | Partial data exported to vendor | Quiesce, cancel/compensate, audit |
| Retry after provider timeout | Provider processed while client timed out | Status lookup, idempotent retry semantics |
| DLQ holds new-schema messages | Old app cannot parse them | Compatible readers, quarantine, fail-forward |

Never assume **exactly-once** delivery merely because a broker or flag claims idempotency. Verify end-to-end effects across databases, downstream APIs, and real failure modes.

### 22.4. Shared Responsibility for Rollback

Vendors control API availability and retention, while customers own version pinning, token scopes, data exports, and reconciliations. A third-party rollback readiness review covers:

- SLA/support contacts, business hours, and emergency support.
- API deprecation, backward compatibility, vendor-side flags.
- Data retention/deletion and backup export constraints.
- Client-side retries/idempotency and webhook replay semantics.
- Credential revocation and integration access logs.
- Testing rights and sandbox fidelity.
- Approvals for data processing/region/subprocessor changes.
- Exit/provider-switching feasibility if the vendor lacks a rollback path.

A vendor's general compliance certificate does not prove **that API v1 will still operate** when you need to roll back.

## 23. KPIs and Leading Indicators for Rollback Readiness

### 23.1. Choosing Metrics That Answer Real Questions

A sound KPI defines **unit, population, period, source, PASS condition, and owner**. Never reward “100% of runbooks created” when runbooks remain untested or lack recovery permissions.

| KPI / KCI | Formula or Unit | Watch Out For |
|---|---|---|
| **Rollback strategy coverage** | Required releases with approved strategy / all required releases | Existence does not prove executability |
| **Rehearsed rollback coverage** | Required release-scenario units with valid PASS tests / total required units | Denominator from release/risk inventory, not executed tests |
| **Validated recovery-path coverage** | Passing critical recovery assertions / total mandatory assertions | Unknown and NOT_TESTED stay in denominator |
| **Artifact retention readiness** | Approved rollback candidates available, trusted, and deployable / required candidates | Provenance and vulnerability state can shift |
| **Schema compatibility coverage** | Required app/schema version pairs passing tests / required pairs | Happy-path tests alone are insufficient |
| **Recovery permission readiness** | Required IAM/KMS paths verified / required paths | Access can be revoked or drift post-rehearsal |
| **Time to rollback decision** | Tdecision – Ttrigger, by scenario/cohort | Does not reflect full service recovery time |
| **Time to business/security acceptance** | Taccepted – Tdisruption per definition | Must track RTO, data/security gates, open incidents |
| **Rollback rehearsal success** | Exercises passing acceptance / attempted or required exercises | Separate test completion from effectiveness |
| **Data reconciliation exceptions** | Unresolved transaction discrepancies post-rollback | Low count does not prove full population checked |
| **Post-rollback control regressions** | Confirmed post-rollback security failures | Needs adequate monitoring/telemetry to detect |
| **Runbook freshness** | Required runbooks reviewed/retested after material changes | Paper review does not replace execution tests |
| **Emergency access readiness** | Required recovery roles/paths tested in scope | Account existence does not prove usable permissions |
| **Rollback-trigger detection latency** | Tsignal – Tfailure where measurable | Exact failure onset may be unknown |
| **Evidence quality gaps** | Assertions lacking valid evidence / mandatory assertions | Never equate missing evidence with technical FAIL |
| **Rollback re-introduced vulnerabilities** | Rollbacks re-exposing unapproved critical exposures | Assess actual deployed scope and exposure window |

### 23.2. Coverage Formula

Let **unit = release × required rollback scenario** for a quarter:

\[
\text{Verified Rollback Readiness Coverage}
=\frac{\text{Required scenario units with valid rehearsal PASS}}
{\text{Total required scenario units}}\times 100\%
\]

Suppose 40 scenario units require verification in the period:

- 26 PASS.
- 5 FAIL.
- 6 NOT_TESTED.
- 3 INCONCLUSIVE (missing permissions/telemetry).

**Verified coverage = 26/40 = 65%.** Never report 26/31 = 83.9% as overall coverage by dropping 9 unverified units; that ratio, if cited at all, measures pass rate only over a narrower subset.

### 23.3. Never Use Metrics to Incentivize Hiding Risk

Anti-patterns:

- Dropping hard releases from the risk inventory to inflate KPIs.
- Simplifying rehearsal scope to unrepresentative trivial schemas.
- Marking tests PASS because the runbook was read rather than run.
- Deleting failed rehearsals once a retest passes.
- Measuring rollback time until traffic switch instead of security acceptance.
- Counting accepted risks/exceptions inside the PASS numerator.
- Omitting failed recovery exercises as “unrelated to production”.
- Shrinking required scenarios by mislabeling changes as stateless.
- Ignoring old-artifact security regressions to hit recovery time.
- Testing only when the runbook author is present.

Report **coverage, quality, failures, unknowns, critical blockers, and verified improvements** side-by-side rather than one aggregate readiness score.

### 23.4. Tracking Tail Risk and Sample Size

Rollback exercises across a year may vary widely—for example, **8, 10, 12, 15, and 135 minutes**:

- Mean = **36 minutes**.
- Median = **12 minutes**.

The median reflects a typical run, yet the **135-minute** outlier can breach a critical service's RTO. Report **count, scope, outliers, maximum, failed cases, and data loss/impact**, never hiding tail failures behind an average.

On tiny samples, p95/p99 create false statistical precision; always accompany percentiles with sample size and interpretation limits.

## 24. Sample Rollback Readiness Record for a Release Gate

### 24.1. Consolidated Readiness Record

~~~yaml
release_id: "REL-2026-01128-PAY"
security_assurance_id: "REL-ASSURANCE-2026-044"
service: "payments-api"
environment: "production"
created_at: "2026-11-28T07:00:00Z"
scope:
  regions: ["region-example-a"]
  clusters: ["cluster-a"]
  affected_services:
    - "payments-api"
    - "payments-worker"
    - "payments-db"
  data_classes:
    - "payment-records"
    - "customer-identifiers"
risk_context:
  service_criticality: "HIGH"
  release_risk: "HIGH"
  key_threats:
    - "Cross-tenant data disclosure"
    - "Transaction integrity failure"
    - "Loss of mandatory audit events"
before_after:
  current_release: "v2"
  rollback_candidate: "v1"
  rollback_artifact_digest: "EXAMPLE_DIGEST_NOT_REAL"
  config_revision: "cfg-17"
  database_schema: "expanded-compatible-v2"
strategy:
  application: "controlled-progressive-rollback"
  database: "retain-compatible-expanded-schema"
  messaging: "quiesce-and-reconcile-before-resume"
  secrets: "new-secret-remains-valid-with-v1"
  alternative: "fail-forward-or-safe-read-only-mode"
prerequisites:
  artifact_trust: "VERIFIED_WITH_SCOPE"
  schema_compatibility: "PASS_WITH_SCOPE"
  backup_restore: "PASS_WITH_SCOPE"
  kms_permissions: "PASS_WITH_SCOPE"
  recovery_capacity: "VERIFIED_WITH_SCOPE"
  runbook_access: "PASS_WITH_SCOPE"
  logging_detection: "PASS_WITH_SCOPE"
exercise:
  rehearsal_id: "REL-RB-EX-2026-008"
  date: "2026-11-28"
  scenario: "authorization-regression-during-canary"
  verdict: "PASS_WITH_SCOPE"
  limitations:
    - "No production-scale queue backlog included"
    - "Public DNS caches not exercised"
acceptance:
  data_integrity: "mandatory"
  effective_authorization: "mandatory"
  audit_event_flow: "mandatory"
  trusted_artifact: "mandatory"
  business_workflow: "mandatory"
decision:
  readiness_state: "READY_WITH_LIMITATIONS"
  allowed_release_scope: "canary-first"
  owner_role: "release-risk-owner"
  reviewer_role: "security-assurance"
  approval_state: "PENDING_REAL_APPROVAL"
  next_review_trigger:
    - "database-schema-contract"
    - "key-rotation"
    - "third-party-api-change"
evidence_refs:
  - "REL-EV-001"
  - "REL-EV-002"
  - "REL-EV-003"
  - "REL-EV-004"
~~~

This is **sample data**. Because approval is pending, **READY_WITH_LIMITATIONS does not grant production deployment authority**. Real systems must evaluate go/no-go policies and supplement evidence for high-risk assumptions.

### 24.2. Separating Readiness State from Release Approval

| State | Meaning |
|---|---|
| **NOT_ASSESSED** | Rollback/recovery strategy not yet evaluated |
| **DESIGNED_NOT_TESTED** | Strategy/runbook exists yet remains unverified |
| **PREPARED_PENDING_REHEARSAL** | Prerequisites ready; mandatory scenario drill pending |
| **READY_WITH_SCOPE** | Required gates proven within scope |
| **READY_WITH_LIMITATIONS** | Scoped evidence exists, yet material limitations require decision |
| **NOT_READY** | One or more critical assertions FAIL or strategy unexecutable |
| **UNKNOWN_DATA_QUALITY** | Evidence missing/stale or lacks coverage to conclude |
| **APPROVED_FOR_RELEASE** | Authorized go-live decision, potentially conditional |
| **ROLLBACK_EXECUTED_UNVERIFIED** | Rollback ran, yet acceptance unproven |
| **ROLLBACK_VERIFIED** | Recovery meets scoped assertions with evidence |
| **FAIL_FORWARD_ACTIVE** | Recovering via alternate strategy; do not log as rollback PASS |

Even if an organization uses a different taxonomy, keep the **meanings of designed, tested, approved, executed, and verified** distinct.

### 24.3. Decision Log When Switching Strategies

When pivoting from rollback to fail-forward, record:

- Why rollback is unsafe (schema, keys, vulnerability, data).
- New triggers/evidence and discovery timestamp.
- Evaluated alternatives and risk tradeoffs.
- Authority approving the strategy pivot.
- Current service/data exposure and temporary controls.
- Deadlines, owners, and new test plan.
- Actual applied changes/versions.
- Retests and decision to resume normal operations.

Never edit historical runbooks retroactively to pretend everything was foreseen and passed from the start.

## 25. Case Study 1: New API Release Introduces Cross-Tenant Authorization Bug

### 25.1. Context

An order management service deploys **API V2** to speed up search. In canary, a controlled test discovers that a tenant A support role can read order metadata belonging to tenant B. This is a **confirmed authorization regression within test scope**, not yet evidence of real external customer unauthorized access.

The release includes:

- V1 retained in a blue environment with a verified image digest.
- Expanded database schema supporting V2, tested backward-compatible earlier.
- V2 background workers handling new export requests.
- New audit events generated under schema V2.
- V1 previously had a rate-limiting finding mitigated at the edge.

### 25.2. Trigger and Decision

**Trigger:** negative tenant-isolation test FAILS. Under hypothetical policy, this is a hard security gate; promotion halts immediately.

Triage steps:

1. Stop V2 rollout; preserve evidence and trace IDs.
2. Verify scope: tenants/resources/endpoints, and whether any real traffic was affected.
3. Confirm V1 still meets authz/rate-limit baselines and artifact trust.
4. Check whether V2 workers/batch jobs created side effects or new-schema data.
5. Choose V1 API/worker rollback or export-flag disable per strategy.
6. Verify V1 authz against schema V2 using synthetic tenants.
7. Verify logging/detection after traffic switch.
8. Update findings, remediation, regression tests, and decision records.

### 25.3. Mandatory Verification Checks

| Test | Question | Acceptance Criterion |
|---|---|---|
| Artifact verification | Does V1 image/trust still meet policy? | Exact digest/provenance, zero unresolved critical blockers |
| Schema compatibility | Can V1 read V2-written records? | No data loss or invalidation of required states |
| Authz negative | Can role A read resource B? | **DENY** |
| Authz positive | Can role A access resource A? | **ALLOW** |
| Export side effects | Did V2 jobs send data/links externally? | Inventory, revoke/expire/clean up per procedure |
| Audit | Do post-rollback events capture actor/resource/outcome? | Events logged and queryable in central store |
| Runtime coverage | Are any V2 pods/workers still running? | Affected workloads match approved state |
| Business | Do order search and support still work? | Accepted functional checks pass |
| Monitoring | Do alerts fire if authz bypass recurs? | Controlled test/rule outcome verified |

### 25.4. Assurance Conclusion

If all critical tests pass and the affected deployment population reconciles, record **ROLLBACK_VERIFIED_WITH_SCOPE**. Keep the V2 authz finding, root cause, and regression tests open for the next rollout attempt.

If V1 can only run by widening service-account privileges beyond baseline, the rollback **fails security acceptance** and must shift to approved mitigations or fail-forward. Never mask an authz FAIL behind an availability PASS.

## 26. Case Study 2: Database Migration and KMS Rotation Make Rollback Unsafe

### 26.1. Context

A transaction system's V3 release changes:

- Database schema to **v3-only**, dropping legacy columns.
- Encryption key from K1 to K2.
- Message format from format A to B.
- New service workers handling additional event states.
- Processed transactions and sent partner notifications before errors surfaced.

One hour post-rollout, the application fails on a subset of transactions. The team wants to **redeploy V2** immediately to restore availability.

### 26.2. Reversibility Assessment

| Component | Question | Preliminary Assessment |
|---|---|---|
| App V2 | Does it understand the new states/fields? | Untested; do not assume |
| DB v3-only | Can schema revert without losing new transactions? | High risk of data loss or invalid state |
| K2 | Can V2 read data encrypted with K2? | Needs testing with exact permissions |
| Queue format B | Can V2 consumers parse it? | Needs contract test / replay plan |
| External notifications | Can they be recalled or compensated? | Likely not directly reversible |
| Artifact V2 | Still trusted and security-valid? | Check provenance / known vulnerabilities |
| Backups | Do recovery point / transaction replay meet RPO? | Must verify consistency |

### 26.3. Right Decision Is Not “Roll Back as Fast as Possible”

Without proven compatibility, pushing V2 to production can corrupt data. A better-grounded strategy:

1. Halt or constrain risky writer paths per procedure.
2. Preserve backups, transaction logs, queue checkpoints, and evidence.
3. Isolate business impact: which transactions settled, remain pending, or need replay?
4. Check if a **V3 fail-forward hotfix** fixes the bug while keeping schemas/keys.
5. If restoring, check RPO and replay/partner-compensation feasibility.
6. Test V2→v3-only schema and K2 decryption safely before any rollback.
7. Consult service/data/security/risk owners on data loss vs. downtime.
8. Execute the approved strategy with stop conditions.
9. Reconcile transactions and external effects by ID/timestamp.
10. Verify authorization, crypto, audit, business workflows, and backup recovery.
11. Retain FAIL test history and the decision not to roll back.

### 26.4. Takeaway

**“Restoring the old image” is not rollback readiness** when data states, keys, and external side effects have shifted. Releases with destructive migrations need recovery strategies integrated from design, and sometimes **fail-forward is the only safe option** within accepted risk bounds.

## 27. Case Study 3: Rollback Restores Availability Yet Reintroduces a Vulnerability

### 27.1. Context

A public API deploys V2 containing a security patch for an actively exploited vulnerability, yet causes a regression breaking a critical business flow. V1 ran stably beforehand; the release controller proposes auto-rollback to V1.

The security assurance goal is **not reopening an actively exploitable critical path** while restoring acceptable business service.

### 27.2. Options to Compare

| Option | Benefit | Risks to Manage |
|---|---|---|
| **Unmitigated rollback to V1** | Quickly restores old behavior | May reopen an Internet-exposed exploitable flaw |
| **Rollback to V1 with verified isolation** | Preserves partial service, limits exposure | Must verify bypass paths and scope |
| **Disable broken feature in V2** | Keeps security fix, curbs business regression | Side effects and feature-flag coverage |
| **Fail-forward V2.1** | Fixes regression, preserves security improvements | Rushed build/testing can introduce new defects |
| **Read-only/degraded mode** | Protects data integrity, shrinks attack surface | Restricted availability/functionality |
| **Shift traffic to another clean build** | Can preserve both security and service | Capacity, data compatibility, trust, recovery controls |

### 27.3. Guardrails and Decision

- Verify V1 version/security fix status and vulnerability applicability.
- Assess active exploitation signals and Internet exposure.
- If using mitigations, test network/WAF/routing **against the exact exploit path**, including bypasses.
- Maintain audit logs, detection, incident response, and decision records.
- Never deduct risk based on untested mitigation configs.
- Check whether V2 can safely disable the faulty feature via flag.
- Engage authorized owners for the security vs. availability tradeoff.
- Time-box residual risk per policy if permitted; never call V1 “secure” while gaps remain.
- Retest patch path, authz, functionality, and recovery post-deployment.
- Track follow-up root cause and ensure V1 is never reintroduced once fixed.

### 27.4. Conclusion

A **default auto-rollback** can clash with security goals if it reverts to an untrusted build. Release controllers need guardrails for **minimum security versions / prohibited artifacts / trusted candidate lists** plus alternate recovery routes. Availability matters, yet cannot be bought by blindly reopening a confirmed vulnerability.

## 28. Common Mistakes When Assessing Rollback Readiness

| Misconception | Why Dangerous | Proper Practice |
|---|---|---|
| “Having a rollback command means we're ready.” | Command proves nothing about data, keys, permissions, or business compatibility | Preflight checks, runbook rehearsals, post-rollback assertions |
| “Reverting the commit undoes everything.” | External side effects, schema/data migrations, and tokens do not auto-revert | Before/after state map and compensation/recovery plan |
| “V1 used to be safe, so it's always safe.” | Threats, vulnerabilities, keys, and security policies evolved | Re-evaluate trusted artifacts and baseline before rollback |
| “Backup job PASS means restore works.” | KMS, corruption, volume, schema, or account permissions can block restores | Representative restore/decrypt/data validation |
| “DR RTO equals server boot time.” | Service/business/security gates remain unmet | Measure from disruption to accepted recovery |
| “Canary PASS means all production passes.” | Tenants, regions, batches, and privileged paths differ | Population reconciliation and targeted risk tests |
| “Blue-green rollback touches no data.” | Both environments often share DBs/queues | Shared-state compatibility and traffic draining |
| “Disabling feature flag reverts everything.” | Jobs, exports, webhooks, and tokens already acted | Cancel/revoke/clean up/compensate and verify |
| “Old schema reads new data.” | New enums/fields/constraints can break compatibility | Cross-version matrices and data/state tests |
| “Reverting app means all pods reverted.” | Partial rollouts, stale instances, and traffic routing linger | Effective digest/version/traffic checks across full scope |
| “Matching checksum means clean artifact.” | Does not prove honest source or absence of malware | Trusted provenance, policy checks, incident context |
| “KMS key exists so DR decrypt works.” | Recovery identities, grants, and regions differ | Authorized key/restore rehearsals |
| “Old sessions vanish after IAM rollback.” | Tokens/session grants can persist until expiry | Revocation/expiry and negative access tests |
| “Healthy logging agent means continuous audit.” | Event classes can drop or parsers lose fields | Synthetic source → SIEM → alert tests |
| “No alerts means safe rollback.” | Sensors may be blind or workflows unexecuted | Test assertions, telemetry quality, monitoring windows |
| “Using a CVE-affected old build is fine for speed.” | Reintroduces critical attack surface | Security candidate gates, verified mitigations, or fail-forward |
| “Restoring an old snapshot loses nothing.” | New transactions/partner effects already occurred | RPO, WAL/replay, reconciliation, compensation |
| “Staging rehearsal represents everything.” | Volume, IAM, KMS, DNS, and traffic differ from prod | Fidelity assessments and risk-based extra tests |
| “Emergencies skip reviews and records.” | Uncontrolled access/data and unauditable actions | Minimum guardrails, authority, time-boxed post-checks |
| “Risk acceptance makes the control pass.” | Governance differs from technical assurance | Keep FAIL/unknown separate; record scope, expiry, retest |
| “One runbook owner is enough.” | Owner may be unreachable or lack permissions | Backup owners, on-call, emergency access, rehearsals |
| “Rollback succeeds once traffic shifts.” | Data and security checks still unmet | Separate traffic-recovered from accepted-recovery time |
| “Metrics count only passing exercises.” | Drops FAIL/NOT_TESTED from denominator | Independent required scenario inventory |
| “Change version and delete old FAIL results.” | Destroys audit trail and root-cause learning | Versioned evidence and decision history |
| “Incident recovery = deploy old artifact.” | Attacker persistence, stolen tokens, untrusted backups | IR/cyber recovery, trusted artifacts, forensic checks |
| “Restoring any data copy is fine.” | Privacy/deletion/retention/region restrictions | Data compliance/authorization review |
| “One rollback version fits every future change.” | Schemas, keys, and vendor APIs evolve | Revalidate candidates after material changes |
| “No need to test fail-forward if rollback exists.” | Rollback may become infeasible post-cutover | Alternate strategies and risk-based rehearsals |

## 29. Self-Check Questions and Suggested Answers

**Question 1.** A Kubernetes deployment has rollout history and an undo command. Can Rollback readiness be marked PASS?

**Hint:** No. Check image trust/availability, affected deployment scope, data/schema compatibility, IAM/KMS, business and security assertions, decision/permissions, rehearsals, and runtime verification plans.

**Question 2.** Release V2 adds a database column; V1 read V2 data cleanly in rehearsal. Does that mean rollback is always safe?

**Hint:** No. Verify real data states/enums, async jobs, migrations, rollback windows, traffic, and keys; rehearsals have limitations and can expire as V2 continues writing data.

**Question 3.** An export service's feature flag is switched off right after a bug surfaces. Do already-created export files vanish automatically?

**Hint:** No. Inventory outputs, revoke/expire/clean up per retention, check external transfers, and preserve audit history.

**Question 4.** Rollback image V1 has an actively exploited CVE, while V2 throws 5xx on a minor feature. What should you do?

**Hint:** Do not blindly auto-rollback. Consider disabling the faulty feature in V2, hotfixing/failing forward, safe degraded mode, or tested isolation with owner/risk decisions; never reintroduce an exploit just for speed.

**Question 5.** Post-rollback, HTTP 200 and CPU look normal, yet synthetic audit events do not reach SIEM. Can it be marked VERIFIED_CLOSED?

**Hint:** Not if logging is a critical security gate. Inspect source/collector/parser/routing, remediate, and retest; functional health is not security acceptance.

**Question 6.** Database restore succeeded under a superuser account, yet the recovery service identity lacks KMS permissions. Is production restore proven ready?

**Hint:** Not yet. Test with the exact designated identity/permissions and representative data without opening wildcard privileges just to pass tests.

**Question 7.** A region rolled back 8/10 pods; two remain on the new version due to capacity limits. What is verified rollback coverage if all 10 must revert to V1?

**Hint:** At most 8/10 = 80%, provided all eight passed acceptance tests. Do not declare the region complete while two pods still serve traffic in violation of scope.

**Question 8.** A payment service sent refund requests to a vendor before rollback, then restored the local DB from a snapshot. What must be verified?

**Hint:** External transaction outcomes, idempotency/retries, vendor reconciliation, and proper compensation; never erase history as if transactions never occurred.

**Question 9.** A tabletop exercise passed; does it prove production application RTO will be achieved?

**Hint:** No. Tabletops test processes/communications, not real restore speeds, capacity, or data paths. Technical rehearsals or other appropriate evidence are needed.

**Question 10.** Key K1 rotated to K2; the live app decrypts cleanly. Can V1 rollback use the new data?

**Hint:** Verify V1 supports the crypto metadata/K2, effective key policies, recovery permissions, and backup keys—never infer from V2's readability.

**Question 11.** Post-rollback, data reconciliation shows 12 duplicate transactions. The time SLA was met. Was the rollback a success?

**Hint:** Not if data integrity is mandatory acceptance. Contain, correct/compensate, find root cause, and obtain risk-based approvals; hitting time targets never masks integrity failures.

**Question 12.** An incident involves suspected build-pipeline artifact compromise. Can the pre-release image serve as a trusted recovery point?

**Hint:** Unsubstantiated. Bound the compromise window, verify pipeline trust, signing keys, persistence, credentials, and forensics; trusted cyber recovery may be required.

**Question 13.** There are 40 mandatory rollback scenario units: 26 PASS, 5 FAIL, 6 NOT_TESTED, 3 INCONCLUSIVE. What is coverage?

**Hint:** 26/40 = 65%; never exclude untested scenarios from the denominator if they belong in mandatory scope.

**Question 14.** A runbook was rehearsed 6 months ago. The new release changes schema, KMS, and third-party APIs. Can old readiness conclusions be retained?

**Hint:** Re-evaluate material changes; old tests apply only to unchanged assumptions. Schema/key/vendor paths must be retested.

**Question 15.** Rollback restores request serving in 20 minutes, while security tests finish at 35 minutes. Which milestone marks accepted recovery if security gates are mandatory?

**Hint:** 35 minutes from disruption per definition, assuming business/data gates passed by then; the 20-minute traffic milestone is an interim operational signal.

**Question 16.** A risk owner approves running an older build lacking a control for 48 hours, yet a contract mandates the control continuously. Is compliance achieved?

**Hint:** Internal acceptance never waives contractual duties. Review authority/terms and proper alternatives; keep documenting the control gap and risk decision.

## 30. Hands-On Exercise: Assessing Rollback Readiness for a Multi-Component Release

### 30.1. Hypothetical System

You are the security assurance engineer for a transaction-processing and customer-support platform. Release **R42** heading to production includes:

- Application API from V1 to V2, supporting a new transaction-status field.
- Expanded database schema, scheduled to drop legacy fields after 24 hours.
- Encryption key K1 rotated to K2.
- Queue consumer V2 emitting a new event format downstream.
- A batch export job sending pseudonymized customer data per policy to a vendor.
- A new service-account role granting read access to a sensitive data group.
- SIEM parser updated to ingest V2 events.
- V1 stored in the container registry under a mutable tag without a locked digest record.
- BIA targets RTO **60 minutes** and RPO **10 minutes** for the scenario in scope.
- Backup jobs PASS, yet no restore rehearsal exists with K2.
- Canaries run in 1/3 regions, skipping batch jobs and vendor callbacks.
- Incident playbook requires evidence of actor/change/decision for emergency releases.

**Emerging incident:** After R42 takes 15% production traffic, a negative authorization test reveals cross-tenant data access. Simultaneously, alerts show audit logs missing the actor field. Some V2 transactions/events were already written and sent to the vendor; there is no evidence of real data loss yet.

### 30.2. Tasks

1. Define the **release boundary** and list at least 10 stateful/security dependencies.
2. Classify changes as reversible, conditional, partially reversible, fail-forward required, or unknown, with rationale.
3. Define **critical security invariants** for tenant isolation, transaction integrity, IAM/KMS, logging, and artifacts.
4. Write **risk-based go/no-go** criteria and stop conditions before expanding traffic further.
5. Propose **three recovery options**: application rollback, feature disable/containment, and fail-forward; compare security and business risks.
6. Determine whether V1 can read new status data, V2 events, and K2; specify required tests.
7. Plan write quiescing/replay and vendor reconciliation to prevent duplicate transactions.
8. Design a **rollback runbook** with owners, identities/permissions, execution steps, checkpoints, rollback/fail-forward switch, and monitoring.
9. Build a table of at least **12 assertions** with positive/negative tests and evidence.
10. Identify which forensic/incident evidence must be preserved before rollback and how to restrict access.
11. Use BIA assumptions to define RTO/RPO measurement milestones without treating traffic switch time as accepted recovery.
12. Design a schema/K2/queue rehearsal with representative test data and safe fault injection.
13. Propose how to verify the full population (regions, pods, consumers, queues) post-rollout/rollback.
14. Propose readiness KPIs using an independent required-scenario denominator.
15. Write a short decision record separating **confirmed gap**, **unknown**, **risk acceptance**, and **not applicable**.
16. Propose two preventive actions for future releases—one on artifacts/versions and one on cross-component compatibility.

### 30.3. Suggested Approach

**What is certain:** within controlled testing, the authorization assertion FAILED; in tested events, the actor field is missing as observed. Both are immediate security issues; do not jump to declaring a real data breach.

**What is unknown:** whether V1 is compatible with K2/schema/V2 event format, which events the vendor received/processed, and whether restoration meets RPO/RTO. Thus, **V1 rollback cannot be declared safe without testing**.

**Immediate risk reduction:** halt promotion and restrict the faulty function; protect logs/evidence; isolate exports or tighten privileges under business/security approval; start incident triage once evidence warrants.

**Recovery branches:**

- If V1 proves compatible and security-valid, perform a controlled rollback and pass all data/security assertions.
- If V1 is incompatible, prioritize fixing authorization/parser in V2 or failing forward in safe degraded mode.
- If data must be restored, verify recovery point, RPO, replay, external effects, and authority; never restore arbitrarily.
- If compromise is suspected, trigger trusted recovery/IR rather than merely reverting versions.

### 30.4. Recovery Timing Calculation Example

Suppose rehearsal milestones occur at:

| Milestone | UTC |
|---|---|
| Disruption confirmed | 09:00 |
| Recovery decision | 09:09 |
| Traffic routed to stable | 09:18 |
| Data reconciliation passed | 09:30 |
| Key + IAM + logging tests passed | 09:42 |
| Full business acceptance achieved | 09:49 |

Provided all mandatory security assertions and data tests PASS, **accepted recovery duration = 49 minutes**, meeting the hypothetical scenario's **60-minute RTO**. Whether the **10-minute RPO** was met can be determined only from the **last consistent recovery point** timestamp, not inferred from the 49-minute RTO.

### 30.5. Evaluation Rubric

| Criterion | Meets Expectations |
|---|---|
| **System scope** | Identifies runtime, data, keys, identities, queues, vendors, and regions |
| **Reversibility** | Never assumes backward compatibility without tests |
| **Security** | Assertions cover authz, least privilege, crypto, logs, and artifact trust |
| **Data integrity** | Covers checkpoints, replay, dedupe, reconciliation, and RPO |
| **Decision** | Clear stop conditions, owners, authority, and risk alternatives |
| **Recovery** | Executable runbook plus fail-forward path if rollback is unsafe |
| **Evidence** | Test IDs, sources, timestamps, digests, limitations, and custody |
| **Verification** | Never declares rollback successful prior to business/security acceptance |
| **Governance** | Exceptions have proper authority, scope, expiry, and history |
| **Continuous** | Defines re-review triggers when schemas/keys/vendors/baselines change |

## 31. Rollback Readiness Checklist: Pre-, Mid-, and Post-Release

### 31.1. Pre-Release

- [ ] Release ID, scope, service owner, business criticality, and impacted populations clear.
- [ ] Change impact covers code/config, schema/data, IAM, keys, logging, network, queues, and vendors.
- [ ] RTO/RPO and business/security recovery criteria defined from BIA context.
- [ ] Components classified as fully/partially/non-reversible with evidence.
- [ ] Rollback, containment, or fail-forward strategy exists per risky dependency.
- [ ] Old artifact/release candidate has digest/provenance, remains available, and is trusted under current policy.
- [ ] Rollback build avoids reopening known critical vulnerabilities, or holds valid decision where unavoidable.
- [ ] App and DB schema compatibility tested with representative data.
- [ ] Data checkpoints/backups/restores and replay/compensation prepared.
- [ ] KMS keys, certs, secrets, and token/session semantics tested across old and new runtimes.
- [ ] IAM/DR/recovery permissions suffice to execute yet remain least-privilege, with emergency access.
- [ ] Queues, batch jobs, and third-party side effects have pause/drain/reconcile plans.
- [ ] Feature flags/kill switches checked for permissions, audit, and side effects.
- [ ] DNS/LB/mesh traffic switch has capacity and verified draining/TTL behavior.
- [ ] Canary sample, promotion criteria, security/business monitoring, and rollback triggers clear.
- [ ] Stop conditions, time budget, alternate strategy, and escalation authority defined.
- [ ] Runbook approved, versioned, scoped accurately, with primary/backup owners.
- [ ] Rehearsal sufficiently representative with pass/fail evidence and limitations.
- [ ] Evidence collectors, SIEM/alert routes, and log integrity operational.
- [ ] Data privacy/retention and regional processing rules reviewed if affected.
- [ ] Release gates have decision records without turning UNKNOWN into PASS.
- [ ] Exceptions properly approved, scoped, time-bound, with remediation plans.

### 31.2. When Triggering Rollback or Fail-Forward

- [ ] Verify trigger, severity, scope, data quality, and risk; engage IR if needed.
- [ ] Halt promotion / freeze changes appropriately to curb blast radius.
- [ ] Preserve logs, deployed state, data checkpoints, decision timestamps, and evidence.
- [ ] Confirm target artifact/config/version and active security baseline.
- [ ] Verify database/keys/queues can revert without data corruption.
- [ ] Confirm operator context/permissions/region/service to avoid misdirected actions.
- [ ] Log go/no-go decision, alternate plan, and approver.
- [ ] Execute traffic draining / quiesce jobs/writers per runbook if needed.
- [ ] Measure timing and log sourced execution checkpoints.
- [ ] Stop if a stop condition hits; never force a rollback causing greater harm.
- [ ] If backward rollback is unsafe, pivot to approved containment/fail-forward/recovery.
- [ ] Maintain communications cadence and assess business/customer impact.

### 31.3. Post-Rollback or Alternate Recovery

- [ ] Runtime state verified across all affected assets/regions/pods/tenants.
- [ ] Running artifacts satisfy trust, vulnerability, and signing/provenance controls.
- [ ] Positive/negative authentication and authorization tests pass.
- [ ] IAM/service roles, break-glass, and temporary privileges scoped accurately.
- [ ] Keys/secrets/certificates valid; no revoked credentials reactivated.
- [ ] Transaction/data reconciliation and RPO/data-loss assessment finished.
- [ ] Queue offsets, retries, idempotency, DLQs, and external side effects reconciled.
- [ ] Source → SIEM audit events and alert routing tested across required classes.
- [ ] Data encryption, retention, privacy, and tenant boundaries remain valid.
- [ ] Business workflows, latency, and critical functionality accepted.
- [ ] Time-to-accepted-recovery calculated with exact milestones and disclosed limitations.
- [ ] FAIL/INCONCLUSIVE tests kept separate, not merged into PASS.
- [ ] Residual risks, exceptions, owners, and deadlines logged for any remaining gaps.
- [ ] Logs/forensic evidence and decision history stored with proper permissions.
- [ ] Vendor/subprocessor operating conditions verified when relevant.
- [ ] Recovery/emergency privileges revoked or re-reviewed.
- [ ] Incidents/findings linked to remediation, root cause, and preventive controls.
- [ ] Runbooks, compatibility matrices, rollback candidates, and artifact retention updated.
- [ ] Monitoring window aligned with business/security cycles completed or handed to an owner.
- [ ] Future release rollback readiness rechecked whenever schemas/keys/vendors change.
- [ ] Closure approved only with properly scoped and authorized evidence.

## Conclusion

**Rollback readiness is a demonstrable recovery capability, not an undo button.** A release can alter code, data, privileges, keys, audit pipelines, queues, vendors, and trust boundaries. Safe recovery requires knowing which components are reversible, which effects are irreversible, and when fail-forward, containment, or trusted recovery is necessary. Even an older version that once ran reliably may no longer fit current security baselines or data.

In **SECURITY_SECURITY_ASSURANCE**, rollback readiness is substantiated through the chain: **release scope → reversibility/security impact → rollback/fail-forward strategy → readiness gates → trusted artifacts and dependencies → rehearsal → authorized decision → controlled execution → business/data/security verification → evidence/verified closure → monitoring and improvement**. When each link has an owner, acceptance criteria, trustworthy evidence, realistic testing, and disclosed limitations, rollback becomes an effective pillar of **continuous release assurance**, curbing impact when changes fail without sacrificing data integrity or critical security controls.
