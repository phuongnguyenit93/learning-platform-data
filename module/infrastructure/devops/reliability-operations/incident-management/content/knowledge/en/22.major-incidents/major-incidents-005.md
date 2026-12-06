# Managing High-Cost or Hard-to-Reverse Decisions

During a severe payment incident, engineers detect that replica data may lag behind the primary. One proposal is to fail over the database immediately to restore writes. Another is to pause transaction writes, measure replication lag, and confirm the authoritative data source before switching roles. Both choices carry costs: waiting prolongs the outage; failing over wrongly can lose acknowledged transactions, cause split-brain, or complicate reconciliation. At the same time, one group wants to purge a queue backlog to free resources while another proposes replaying all messages. Acting wrongly can ripple across money, orders, and customer trust.

This is when the Incident Commander (IC) must recognize a special class of choice: **high-cost, wide-blast-radius, or hard-to-reverse decisions**. These arise under time pressure, incomplete information, multiple owners, and actions capable of altering data state or control authority. They cannot be handled like a read-only query or an instance restart backed by a safe runbook.

This lesson belongs to the **Major Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capabilities from detection, impact classification, and Incident Command through investigation, mitigation, and recovery verification; it also develops emergency communications, blameless postmortems, runbook improvement, and drills. Here the focus is **recognizing hard-to-reverse decisions, engaging rightful authorities, weighing action vs. delay costs and alternatives, preserving option value, staging execution safely, and verifying outcomes before proceeding**.

> **Principle:** Whenever an action can lose data, alter financial state, erode recoverability, expand access, or create external commitments, **clarify the decision before clarifying the command**. Specify objective, evidence sources, scope, authorized approvers, safety conditions, stop conditions, compensation/recovery plans, and verification. Time pressure can compress review, yet never invents authority to bypass mandatory safety gates.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Recognize high-cost or hard-to-reverse decisions during major incidents, even when disguised as minor technical commands.
2. Distinguish reversible, compensatable, partially reversible, and effectively irreversible actions.
3. Evaluate consequences of acting vs. waiting: data loss, duplicate transactions, security exposure, downtime, quota/capacity, financial cost, and external commitments.
4. Separate proposer, risk reviewer, approver, executor, verifier, and informed stakeholders.
5. Use a decision brief capturing objective, options, evidence, assumptions, confidence, dependencies, scope, trade-offs, and review timestamps.
6. Preserve *option value* by narrowing scope, testing by cohort, taking verified snapshots, running canaries, or applying bounded temporary containment.
7. Design preconditions, stop conditions, rollback/compensating actions, and recovery plans per operation class.
8. Govern decisions for database failover/restore, schema migration, queue replay/purge, credential rotation, traffic shifts, and public statements.
9. Decide under uncertainty without confusing "approved" with "safe" or "executed."
10. Document decision histories for shift handovers, blameless postmortems, and runbook/drill improvements.

## 2. Recognizing High-Cost or Hard-to-Reverse Decisions

### 2.1. Do Not Judge Risk by Command Length

A one-line command can have massive consequences:

- Purging a queue or dead-letter queue.
- Promoting a database primary, restoring a backup, or altering replication topology.
- Running a migration containing destructive DDL.
- Disabling authentication, authorization, fraud detection, or idempotency checks.
- Revoking/rotating a credential shared across many services.
- Shifting 100% traffic to a provider/region with unverified capacity.
- Replaying a batch of transactions or jobs with external side effects.
- Publishing a notice confirming data safety or declaring root cause without evidence.

Conversely, a complex read-only query with resource limits that leaves system state untouched carries lower risk. Classify actions by **consequence, scope, recoverability, and authority**, not command length.

### 2.2. Four Reversibility Classes

| Class | Characteristics | Examples | Key Questions |
| --- | --- | --- | --- |
| **Reversible** | Can return to prior state via tested steps without losing critical data | Temporarily toggling a versioned feature flag; bounded replica scaling | Who holds rollback authority? Can effective config be verified? |
| **Compensatable** | Cannot erase occurred effects, yet has a reliable offsetting/reconciliation flow | Refunding captured transactions; resending delayed notifications | Is compensation exactly-once, auditable, and owned? |
| **Partially reversible** | Some state recovers; other portions are lost or require reconstruction | Failover after new writes; restoring snapshot plus partial event replay | Which part cannot be recovered? Writes after what timestamp are affected? |
| **Effectively irreversible** | No reliable way to restore original state, evidence, or trust | Deleting data without valid backups; leaking secrets; sending wrong customer claims; duplicate settled payments | What consequences persist even after technical systems return? |

Classification depends on system design. "Having backups" does not turn deletion into reversible unless backups are restore-tested, timely, and preserve subsequent valid writes. "Can issue refunds" does not mean faulty transactions disappear from ledgers or accounting obligations.

### 2.3. Impact Extends Beyond Downtime

A decision can cause:

- **Integrity loss:** lost events, duplicates, reordering, wrong balances, inconsistent order states.
- **Traceability loss:** wiped logs, overwritten snapshots, broken audit trails, altered timestamps, destroyed evidence.
- **Security/privacy harm:** overly broad ACLs, leaked credentials, disabled access checks, exposed PII.
- **Customer harm:** dropped sessions, canceled orders, mischarges, wrong notices, inaccurate disclosures.
- **Operational harm:** failover overloading target region, spiking DB connections, breaking neighbor capacity.
- **Financial/contractual harm:** provider fees, SLA penalties, refund obligations, missed settlement cutoffs.
- **Lost future options:** purging queues, overwriting data, or issuing public claims forecloses diagnostic and recovery paths.

### 2.4. Initial Screening Matrix

| Question | If "Yes," What Is Needed? |
| --- | --- |
| Does the action write/delete/alter business data? | Data Owner, backup/recovery check, consistency verification, audit |
| Does it affect multiple services/tenants/regions? | Impact map, scoped limits, dependency review, IC coordination |
| Could it destroy evidence? | Preservation/retention check, evidence owner |
| Does it alter access rights, credentials, or security controls? | Security/Privacy approval and rotation/revocation plan |
| Does it trigger non-idempotent side effects? | Idempotency, deduplication, replay guards, dry-run |
| Does it send communications outside the organization? | Communications/Legal/Business approval per policy |
| Does it consume quotas, money, or reserve capacity? | Cost/capacity estimate, caps, stop conditions |
| Are failure consequences impossible to estimate? | Pause at a safe point, gather evidence, or escalate |

An "unknown" answer does not automatically forbid all action. It signals the need to **record uncertainty, an owner, and a plan to reduce it** while avoiding steps that amplify unmanaged harm.

## 3. Separating Proposal, Decision, Approval, and Execution

In major incidents, phrases like "we agreed," "IC said do it," and "job succeeded" often blur distinct steps. High-risk decisions demand keeping them separate.

| Step | Meaning | Typical Accountable Role |
| --- | --- | --- |
| **Observation / Evidence** | Observed facts, sources, and scope | SME/Workstream Lead |
| **Proposal** | Candidate option; not authorized until approved | Technical Lead/Service Owner |
| **Risk assessment** | Consequences, dependencies, safety gates, recoverability | Data/Security/Service/Business Owner |
| **Approval / Decision** | Authorized approval or rejection within scope | Policy approver; IC coordinates |
| **Execution** | Actual change on target resource/scope | Action Owner |
| **Verification** | Outcome, side effects, and limit checks | Verification Owner / independent SME |
| **Closure / Follow-up** | Accept residual risk, hand off, postmortem | IC + authorized owner |

**The IC is not automatically the approver for every risk domain.** IC locks priority and incident sequencing; database failover, transaction mutations, security exceptions, data disclosures, and external statements often require distinct Data/DB/Security/Privacy/Legal/Business authorities. Follow real org policies and permissions.

### 3.1. Executors Do Not Infer Permissions from Assigned Tasks

An engineer tasked to "investigate settlement" may hold read-only query rights only. A Network Lead asked to prepare a failover proposal does not automatically hold approval to shift traffic. A Communications Lead drafting copy cannot publish without sign-off.

Clarify:

- Who proposes?
- Who reviews technically?
- Who accepts business/data/security risk?
- Who locks incident sequence?
- Who executes?
- Who verifies?
- Who receives updates and at what privilege level?

Never use chat ACKs or a line of YAML to grant IAM roles, data access, production change rights, or publication authority.

## 4. Evaluating Decisions Under Uncertainty: Both Action and Delay Have Costs

Major incidents rarely offer a "zero-risk" choice. Acting now risks side effects; waiting prolongs customer impact, grows backlogs, or lets evidence expire.

### 4.1. Comparing Three Cost Types

1. **Cost of action:** harm if execution fails or misses the mark—data loss, secondary outage, expense, exposure.
2. **Cost of delay:** harm while waiting—extended downtime, growing transaction queues, user retries, missed SLAs/cutoffs.
3. **Cost of lost options:** harm when an action closes off future recovery or diagnostic paths—overwriting source of truth, purging evidence, losing snapshots, unaudited edits.

A strong decision brief presents all three. Listing only action risks causes paralysis; listing only delay costs drives reckless haste.

### 4.2. Option Comparison Table

| Option | Expected Benefit | Risk If Wrong | Cost of Waiting / Inaction | What to Verify |
| --- | --- | --- | --- | --- |
| Fail over DB now | Restores writes if primary truly dead | Data loss, split-brain, stale replica becomes source | Downtime, backlog, blocked writes | Replication lag, fencing, write authority, consistency |
| Hold writes, inspect further | Avoids promoting unsafe replica | Prolonged disruption if primary dead | Growing queues, blocked transactions | Primary health, failover triggers, time to gather evidence |
| Restore backup | Recovers from severe data corruption | Loses writes post-backup, bad replay | Current data remains untrusted | Backup integrity, PITR, event logs, reconciliation |
| Controlled retry pause | Stops duplicates/amplification | Lowers throughput or drops transactions if misdesigned | Retry storm keeps harming | Idempotency, retry semantics, pending states |
| Purge queue | Frees resources fast | Loses work, evidence, unrecoverable side effects | Queue keeps pressuring system | Message classes, retention, DLQ, replay/backup |
| Cohort traffic throttle | Limits blast radius, preserves telemetry | One cohort still errors; routing complexity | Slower full relief | Target capacity, cohort accuracy, fallback |

Monetary quantification is not always required. If the org uses expected-loss models, document assumptions, uncertainty bounds, and who verified them. **Safety gates must never become arithmetic points traded away against revenue.**

### 4.3. Distinguishing "Insufficient Info" from "No Options"

When data does not yet support a regional failover, you can still:

- Halt or throttle a risky operation under an approved runbook.
- Capture/preserve authorized evidence without adding load or mutating data.
- Measure replication lag, traffic, write status, and dependencies.
- Stage configs/commands without applying them.
- Test in a safe environment or representative approved cohort.
- Choose a narrower, reversible, temporary measure.

The aim is **buying information without worsening harm**. If no safe step reduces uncertainty, the IC documents why we wait, accepted consequences, and the next decision checkpoint.

## 5. High-Cost Decision Framework

A lean framework must be strict enough to block reckless moves yet fast enough not to turn an incident into an endless committee.

### 5.1. Eight Questions Before Locking

1. **Objective:** What is this restoring or preventing?
2. **Evidence:** What is verified vs. hypothesis? Source, scope, UTC, confidence?
3. **Scope:** Which services, data, tenants, regions, cohorts, transaction windows, and dependencies?
4. **Consequences:** If it succeeds, fails, or partially succeeds, what happens to users, data, security, and neighbors?
5. **Reversibility/compensation:** Can it roll back? Will data be lost? Is compensation reliable and owned?
6. **Authority & gates:** Proposer, approver, Action Owner, verifier? Which safety gates must pass?
7. **Alternatives:** Is there a smaller, staged option or a way to defer the irreversible part?
8. **Post-action controls:** Stop conditions, monitoring, verification, next review, and notifications?

### 5.2. Decision Brief

~~~text
[HIGH-IMPACT DECISION BRIEF]
Incident / Decision ID:
Decision requested at UTC:
Decision owner / required approvers:
Objective:
Current impact and why action is needed now:
Evidence refs / scope / confidence:
Unknowns and assumptions:
Proposed action / exact resource scope:
Expected benefit:
Potential harms if success, partial success or failure:
Reversibility class:
Prerequisites / safety gates:
Alternative options (including delay/no-op):
Rollback or compensating action:
Stop conditions:
Action Owner:
Verification Owner and acceptance criteria:
Next review / escalation:
Stakeholder communication needed:
~~~

A brief can shorten when covered by a tested low-risk runbook. Destructive DB ops, transaction replays, and security exceptions require full fields and rightful authorities.

### 5.3. "Stop-Before-Executing" Rules by Action Class

| Action Class | Must Confirm Before Proceeding |
| --- | --- |
| **Destructive data operation** | Data Owner, target/source, verified backup/PITR, retention/evidence, dry-run, scope, restore/replay plan |
| **Database failover/restore** | Primary fencing, replication state, write authority, split-brain prevention, lag, acceptance criteria |
| **Schema/data migration** | Compatibility, lock/downtime, backups, forward/backward path, dual-write/consumer compatibility |
| **Queue purge/replay** | Message semantics, dedupe/idempotency, poison messages, side effects, audit, bounded replay |
| **Credential revoke/rotate** | Security authority, dependent services, rollout overlap, secret distribution, verification, revocation scope |
| **Traffic shift/failover** | Target capacity/quota, data locality, health, routing propagation, stop/backout, per-journey verification |
| **Disable security control** | Security approver, compensating control, duration, monitoring, audit, auto-expiry if policy allows |
| **External/public statement** | Confirmed facts, audience, scope, approvals, correction path, timestamp |

These are **control questions**, not technical substitutes for specialized runbooks. Never run heavy backups or snapshots that strain production without approval; evidence preservation itself must be safe.

## 6. Preserving Options: Staged Actions and Option Value

*Option value* is the benefit of keeping viable paths open while facts remain incomplete. Often a small, haltable, reversible step cuts impact while yielding diagnostic data before committing to a major move.

### 6.1. Moving from All-or-Nothing to Controlled Steps

| Approach | Characteristics | When Appropriate |
| --- | --- | --- |
| **Canary/cohort** | Change a small measurable traffic slice | Target capacity & routing support it; cohort representative |
| **Staged rollout** | Expand step-by-step after each verification | Measurable and haltable between steps |
| **Read-only first** | Gather evidence prior to mutations | Reading adds negligible load/risk and is authorized |
| **Snapshot/checkpoint** | Preserve comparable baseline state | Valid snapshot, safe load, proper retention |
| **Shadow/compare** | Run parallel logic without committing side effects | Outputs isolatable with zero data exposure |
| **Temporary containment** | Bound risky behavior briefly | Runbook/authority permit, with owner & expiry/review |
| **Compensating action** | Offset outcomes when full rollback impossible | Designed, audited, verified reconciliation flow |

Not every architecture supports canary or shadow modes. Never invent an untested deployment path mid-incident; rely on established mechanisms.

### 6.2. Splitting Decisions into Reversible and Irreversible Parts

Example provider shift:

1. Read capacity/quotas and inspect destination health.
2. Stage route config without applying.
3. Payments Owner validates idempotency/fallback for in-flight transactions.
4. Shift a small bounded cohort per runbook.
5. Measure success, latency, retries, and settlement outcomes.
6. Expand along approved checkpoints.
7. Only post-verification decide whether to keep or revert.

Preparation and measurement preserve options; dumping 100% traffic blinds comparisons and risks overloading the target. **Never skip steps merely because one source graph turned red.**

### 6.3. Reversible Does Not Mean Harmless

A feature flag can flip back, yet disabling it mid-flight pushed active transactions down a different code path. A route can revert, yet requests already dispatched to the new provider cannot be "un-sent." A credential can rotate, yet whoever saw the leaked secret cannot unsee it.

Evaluate all six facets:

- **Config reversibility:** can settings revert?
- **Runtime reversibility:** can in-flight requests/sessions/jobs revert?
- **Data reversibility:** can committed side effects be undone?
- **Security reversibility:** can exposure/unauthorized access be fully revoked?
- **Customer reversibility:** can user actions/communications be offset?
- **Evidence reversibility:** can overwritten logs/audits be recovered?

A "toggle back" reverts configuration only—it does not erase occurred side effects.

## 7. Managing Decisions Involving Data and Database Risk

### 7.1. Database Failover Is Not an "Instant Restore" Button

Failover helps when a primary is genuinely unrecoverable and a replica qualifies. Yet premature or wrong failover can:

- Promote a replica missing acknowledged writes.
- Leave two nodes accepting writes if fencing fails.
- Leave clients writing to the old endpoint due to DNS/connection pools/caches.
- Leave in-flight transactions with ambiguous commit states.
- Let workers replay messages and create duplicate side effects.
- Lose new writes upon failing back to the old primary.

Prior to failover, the **DB/Storage Owner** must assess source of truth, replication lag, fencing/leader election, write authority, connection routing, and consistency checks. The IC coordinates priorities and stakeholders—never substituting for DBA judgment or approvals.

### 7.2. Backup Restores Restore Service While Losing Newer Data

Restoring a 09:00 snapshot discards valid transactions between 09:00 and 10:15. With transaction logs/PITR, check:

- Have backup integrity and restore capability been verified?
- What is the exact timestamp/LSN/log position?
- Can event logs replay safely in order with idempotency?
- Did external writes (payment providers, emails, inventory) happen after the snapshot?
- Can source-of-record reconciliation run before reopening writes?
- Who accepts unrecoverable data gaps and compensating plans?

Never declare "backups healthy" from a green backup job alone. Verify restore tests, completeness, encryption key availability, and consistency.

### 7.3. Schema Migrations and Destructive DDL

Dropping columns/tables, rewriting rows, truncating, changing encodings, or altering constraints may lack safe rollback once newer app versions write data. In an incident:

- Never run a "quick fix" migration without understanding version mix and compatibility.
- Verify whether old and new consumers can read/write safely together.
- Use expand/contract only if the architecture supports it.
- Estimate locks/dry-run and narrow scope where possible.
- Record migration version, target, preconditions, backup/restore plan, and approver.
- Verify both app and data post-migration, not just migration exit codes.

### 7.4. Replay, Retry, and Queue Purge

Queues mix payments, orders, emails, analytics, and OTPs. Never purge or replay blindly just to clear a backlog graph.

| Action | Risk | Safety Conditions to Check |
| --- | --- | --- |
| Purge queue | Lost work and audit trail | Message class, durable backup/export, business approval, replay path |
| Replay entire DLQ | Duplicate side effects or bad ordering | Idempotency keys, dedupe, consumer behavior, bounded batches |
| Raise concurrency | DB/provider overload and cascade | Capacity, rate limits, downstream saturation |
| Raise retries | Retry storms, duplicate effects | Backoff, jitter, retry budgets, transaction states |
| Drop poison messages | Lost actionable events | Quarantine, owner, evidence, business disposition |

When unsure whether a message has side effects, hold it safely per design and assign an owner rather than purging blindly.

### 7.5. Sample Data-Risk Decision Record

~~~yaml
incident_id: INC-20261201-301
decision_id: D12
requested_action: "Fail over payment ledger database"
requested_at_utc: "2026-12-01T10:14:00Z"
objective: "Restore write availability without losing acknowledged transactions"
evidence:
  - id: E21
    observation: "Primary write latency elevated; errors observed"
  - id: E22
    observation: "Replica lag not yet within approved failover threshold"
unknowns:
  - U05: "Exact acknowledged-write gap"
  - U06: "Fencing status across old primary clients"
reversibility: PARTIALLY_REVERSIBLE
required_approvers:
  - "Database/Storage Owner"
  - "Payments/Data Owner"
decision_owner_role: "Incident Commander for incident sequencing"
preconditions:
  - "Fencing verified"
  - "Replication state and acceptable loss window assessed"
  - "Write endpoint ownership confirmed"
  - "Recovery/consistency checks documented"
stop_conditions:
  - "Old primary may still accept writes"
  - "Replica state cannot be reconciled"
  - "Unexpected divergence found"
action_owner_role: "Authorized DBA"
verification_owner_role: "Payments Data Verification"
status: PROPOSED
~~~

This record is **hypothetical**. Because replica lag fails the example criterion, status stays PROPOSED; never treat this as failover approval or an operational command. Real decisions use concrete system thresholds, fencing checks, and authorities.

## 8. Credential Rotation, Security Controls, and Access Authority

### 8.1. Revoking an Exposed Secret Is Urgent Yet Risks Outages

If an API key or certificate may be exposed, leaving it active invites unauthorized access, while instant revocation breaks connected services. This **two-sided risk** demands coordination between Security/Credential Owner, Service Owners, IC, and customer teams as needed.

Before rotating/revoking, determine:

- Which credential, type, and owning service/account/tenant—never record secret values in incident docs.
- Exposure evidence: location, time, access scope, audit logs; what is only suspicion?
- Where the credential lives: workloads, CI/CD, secret managers, providers, clients, caches, backups.
- Can a new credential run in overlap during a bounded transition window?
- Safe distribution, consumer reload verification, and exact revocation timing for the old secret.
- Whether issued sessions/tokens need separate revocation.
- Impact of partial/failed rotation and recovery paths that do not reinstate compromised secrets.

**Never delay containment if Security policy mandates urgent revocation**, while coordinating rollout to limit secondary outages. If dual-active overlap is impossible, Security and Service Owners weigh risk and approve the sequence properly.

### 8.2. Controlled Rotation Sequence

1. Security Lead confirms track, scope, and approval authority.
2. Credential Owner inventories consumers/dependencies via inventory and audits.
3. Provision new credential in approved secret manager with minimal read access.
4. Roll out to a canary/subset of consumers per runbook.
5. Verify connectivity, audits, auth errors, and live traffic.
6. Expand rollout across checkpoints; track down straggler consumers on old secret.
7. Revoke old secret per approved decision and timing.
8. Re-check access logs, caches/sessions, automation, and lingering copies.
9. Record credential ID/version and state—never secret values.
10. Hand over rotation follow-ups, audits, evidence preservation, and access reviews.

An exposed secret **never becomes secret again** once the new credential works. Rotation halts ongoing misuse; it does not undo past exposure—making it fundamentally different from flipping a feature flag back.

### 8.3. Disabling Security Controls to Recover Faster

Proposals to disable MFA, authorization checks, fraud rules, TLS validation, or audit logging are **extremely high-risk**. Almost always seek narrower alternatives:

- Disable only a confirmed false-positive rule instead of the whole defense layer.
- Use scoped, expiring allowlists only where policy permits.
- Route traffic through an approved path retaining equivalent security posture.
- Temporarily restrict features rather than bypassing authentication/authorization.
- Increase monitoring/alerting or deploy Security-approved compensating controls.

If policy forbids disabling a control, the IC cannot override it for availability. Valid emergency exceptions require **approver, scope, expiry, compensating controls, monitoring, and automatic closure**—never open-ended waivers.

### 8.4. Sample Rotation/Exception Record

~~~yaml
incident_id: INC-20261201-302
decision_id: D13
action_class: CREDENTIAL_ROTATION
credential_reference: "approved-secret-manager-reference"
secret_value_in_record: false
exposure_state: CREDIBLE_SUSPECTED
security_owner_role: Security Incident Lead
service_owner_role: Identity Service Owner
availability_ic_role: Incident Commander
scope:
  consumers: ["identity-api", "checkout-session-adapter"]
  environment: prod
plan:
  - "Issue new credential via approved secret manager"
  - "Roll consumers in bounded stages"
  - "Verify authentication and dependency health"
  - "Revoke old credential after required consumers move"
stop_conditions:
  - "New credential rejected by a critical consumer"
  - "Uncontrolled fallback to exposed credential"
approvals:
  security: PENDING
  service_owner: PENDING
verification_owner_role: Security + Service Verification
state: PROPOSED
~~~

This is neither an execution script nor a place to paste secrets. Use references only if tooling allows safe referencing; never paste tokens, passwords, private keys, cookies, or privileged URLs in Markdown or war rooms.

## 9. Traffic Shifts, Failover, and Wide-Blast-Radius Changes

### 9.1. Shifting Traffic Can Move Failures Rather Than Remove Them

Failover from provider P to Q, region A to B, or old cluster to new often looks like rescue. Yet the target may:

- Lack capacity or quota.
- Carry drifted schemas, configs, or secrets.
- Have replication lag or unsynced data.
- Lack connection pools or downstream dependencies.
- Exhibit higher latency under load.
- Serve a different cohort mix, skewing metrics.
- Generate new side effects when in-flight requests retry or replay.

Before shifting, confirm **the target is genuinely ready for this traffic** and who verifies it.

### 9.2. Pre-Failover Check Layers

| Layer | What to Verify | Typical Owner |
| --- | --- | --- |
| Capacity/quota | RPS, concurrency, CPU/memory, connection limits, provider quotas | Platform/Network/Provider Owner |
| Data locality/consistency | Replication lag, write/read authority, transaction state | DB/Data Owner |
| Security | Secrets, identity, network policies, access scope | Security/Service Owner |
| Routing | DNS/edge propagation, sticky sessions, caches, open connections | Network/Edge Owner |
| App compatibility | Version, config, schema, feature flags, runtime behavior | Service Owner |
| User journey | Synthetics, business success, latency, errors, fallback | Verification Owner |
| Rollback/stop | How to halt/scale/revert traffic; auto-stop criteria | IC + Action Owner |

### 9.3. Staged Traffic Shifts and Checkpoints

Hypothetical sequence:

| Stage | Scope | Condition to Proceed |
| --- | --- | --- |
| 0 | Read-only target health/capacity | Data/security/service owners verify preconditions |
| 1 | Canary or small cohort per runbook | Target success/latency stable, no data-integrity alerts |
| 2 | Expand one approved step | Sufficient sample, downstream capacity and business outcomes healthy |
| 3 | Shift remainder via separate decision | All journeys/regions verified with clear backout path |
| 4 | Monitor and handle source/failback | Zero dual write authorities or routing loops |

Percentages like 1%, 5%, 10%, or 50% must come from approved runbooks/capacity plans—not improvised because they "sound small." Even a tiny cohort carrying high-value transactions or sensitive data poses major risk.

### 9.4. Failback Is Also a Hard-to-Reverse Decision

Post-failover, the old primary may have diverged, missed writes, or lost authoritative status. Never shift traffic back simply because the old primary "turned green." You must:

- Compare state, replication direction, writes since failover, and transaction logs.
- Confirm the active primary and fencing of the old node.
- Clear backlogs and reconcile before switching write authority.
- Assess capacity, maintenance windows, and backout plans.
- Obtain owner approvals per policy, log D/A IDs, and verify.

Failback can spark **a brand-new outage** if treated as the trivial reverse of failover. Never assume "switching back" is safe.

## 10. Public Notices, Customer Data, and External Commitments

A status-page post, customer email, or root-cause claim can be irreversible in terms of trust and obligations. Deleting a post does not make people un-read it, delete screenshots, or undo decisions made on it.

### 10.1. Statements Requiring Careful Review

- "Fully recovered" when only one region or cohort was verified.
- "No transactions affected" prior to reconciliation.
- "Caused by vendor" based solely on correlation.
- "No data exposed" before Security scopes the event.
- "All customers will be refunded" without policy/approval.
- Firm ETAs lacking evidence and update mechanisms.
- Internal technical details, PII, or credentials inappropriate for the audience.

Communications Lead drafts; Incident/Business/Security/Legal owners review per content type. **Publication authority** must be clear. The IC coordinates incident state without necessarily holding legal authority to issue external commitments.

### 10.2. Three Messaging Tiers

| Tier | Safe to State | Avoid |
| --- | --- | --- |
| **Investigating** | Affected journeys in known scope, teams working, next update time | Speculative root cause, scope, or ETA |
| **Mitigating/monitoring** | Applied measures, improved metrics/cohorts, items still watched | Claiming "everyone is fine" from a small sample |
| **Recovered in verified scope** | Which journeys/regions/cohorts met criteria; open reconciliation/follow-ups | Hiding residual risk or calling all tickets closed |

### 10.3. When a Correction Is Needed

If previously published info was wrong, never silently edit the page erasing history:

1. Preserve the prior release, timestamp, and audience.
2. Identify the exact error, reason, and affected recipients.
3. Verify replacement wording with owners/approvers.
4. Publish correction on appropriate channels, stating clearly what changed.
5. Record timestamp, approver, and updated sources.
6. Assess contractual/legal notification obligations per process.

A correction limits confusion without erasing prior impact—hence **major publication choices also merit decision records**.

## 11. Governing Decisions by Risk Tier and Approval Authority

Not every choice warrants a committee. An effective framework distinguishes pre-delegated tasks, cross-cutting choices, and domain-gated authorities.

### 11.1. Reference Authority Matrix

| Decision Category | Proposer | Required Reviewers / Approvers | IC Role |
| --- | --- | --- | --- |
| Authorized read-only queries | SME | None extra if policy permits | Set scope/owner; ensure results hit canonical truth |
| Service restart/rollback per runbook | Service On-call | Owner/approval per change policy | Sequence across multi-service dependencies |
| Traffic shift/failover | Network/Service Lead | Network/Service Owner; Data/Security if relevant | Lock priorities/sync actions and reviews |
| DB failover/restore | DBA/Storage Lead | DB/Data Owner, specialized approvers | Coordinate impact & stakeholders; never replace DBA authority |
| Replay/purge/transaction edits | Data/Payments Lead | Data/Business Owner per policy | Guard scope/sequence and align teams |
| Credential revoke/rotate | Security/Credential Owner | Security authority and Service Owner | Coordinate availability, owners, and comms |
| Security exception | Security Lead | Security risk owner per policy | Never self-waive controls |
| Public/legal/customer commitments | Communications/Business | Authorized Comms/Legal/Business approver | Supply verified incident status |

This is an **illustrative model**, not a substitute for your org's RACI/authority matrix. Where policy pre-delegates an emergency step to on-call, avoid adding red tape that slows rescue—just meet conditions and log it.

### 11.2. Two Decision Layers: Incident Coordination vs. Domain Authority

- **Incident coordination:** priority, timing, scope, sequence, who collaborates, what gets communicated.
- **Domain authority:** accepting database/data risk, security/privacy risk, production changes, legal/customer commitments.

One decision often spans both. IC saying "prioritize ledger recovery" does not authorize the DBA to fail over to an unqualified replica; the Data Owner can block unsafe steps and propose alternatives. When disagreements arise, document **the issue, authority, and escalation path** rather than pulling rank.

### 11.3. Emergency Authority and Break-Glass Access

Some organizations define emergency change or break-glass access. Pre-define:

- Who can invoke it and under what conditions?
- Least-privilege scope, expiry, audit trail, and post-incident review?
- Which actions remain strictly prohibited?
- How rationale, commands/actions, and approval sources are logged?
- When temporary access revokes?
- How actual execution is verified?

Never simulate break-glass by sharing accounts or asking someone to run commands under another person's credentials. If you lack valid access, escalate to an authorized holder or pick a safe alternative.

## 12. Stop, Roll Back, or Compensate After a Wrong Turn?

Actions can go sideways mid-flight: destination overloads, migrations lock tables, new credentials miss a consumer, or replays cause duplicates. Distinguish **stop**, **rollback**, and **compensating action**.

### 12.1. Pre-Written Stop Conditions

| Action | Stop Condition | Next Step |
| --- | --- | --- |
| Traffic failover | Target errors/latency breach approved threshold; data-integrity alarm | Halt expansion, back out if safe, hold controlled traffic |
| DB promotion | Fencing unconfirmed, lag breaches policy limit, split-brain signal | Halt promotion; engage DB authority |
| Queue replay | Duplicate side effects, abnormal DLQ growth, consumer saturation | Pause replay safely, retain checkpoint and audit |
| Credential rotation | Critical consumer auth fails, uncontrolled fallback to old secret | Halt rollout/triage; Security + Service Owner decide |
| Schema migration | Locks/latency exceed threshold, version mismatch | Stop at supported checkpoint; avoid ad-hoc destructive rollback |
| Public statement | Scope/claims no longer accurate | Hold publication or issue approved correction |

Stop conditions must be **observable and assigned to an owner**. "Stop if it looks bad" fails under stress.

### 12.2. Rollback Is Not Always Safe

Rollback can be hazardous when:

- New schemas already contain writes from the new version.
- External systems already received side effects.
- Old credentials were revoked or leaked.
- Traffic shifted and states across regions diverged.
- A destructive migration has no reverse script.
- Consumers already sent notices or captured funds.

In these cases, use **forward fixes, reconciliation, or compensating actions** instead of naive config reversal.

### 12.3. Designing Compensating Actions

For example, erroneous captures need business refunds; duplicate messages need correction notices; corrupt records need audited correction events. A compensating plan specifies:

- Exact target/transaction scope and authoritative source data.
- Selection predicates to avoid harming valid records.
- Authorized approver.
- Idempotency/deduplication and retry behavior.
- Before/after state and audit trail.
- Independent verification where feasible.
- User communication and exception handling.

Never run manual SQL updates or unchecked replays to "make numbers match" without Data/Business Owner sign-off and proper logging.

## 13. Decision Logs and Handing Over Open Decisions

### 13.1. A Decision Record Must Be Reconstructible

An incoming responder needs to know:

- When was the decision requested, locked, started, completed, and verified?
- What facts informed it and what were their limits?
- Which alternatives were weighed and why selected/deferred?
- Who proposed, reviewed, approved, executed, and verified?
- Exact scope (cohort/region/transaction window)?
- Agreed stop conditions and recovery/compensation paths?
- Residual risks, unknowns, next review, and owners?

### 13.2. Decision Log Template

~~~yaml
incident_id: INC-20261201-305
decision_id: D18
requested_at_utc: "2026-12-01T10:14:00Z"
decided_at_utc: "2026-12-01T10:21:00Z"
decision_owner_role: "Authorized domain approver"
incident_coordination_owner_role: "Incident Commander"
proposed_by_role: "Technical Lead"
objective: "Reduce duplicate-processing risk while preserving acknowledged transactions"
evidence_refs: [E31, E32, E33]
unknown_refs: [U08, U09]
scope:
  service: payment-worker
  environment: prod
  region: sg
  message_class: "capture-confirmation"
reversibility: COMPENSATABLE
alternatives:
  - "Continue current retry policy"
  - "Pause bounded replay and reconcile pending events"
selected_option: "Pause bounded replay, reconcile, then resume in controlled batches"
rationale: "Avoid uncontrolled repeated side effects while preserving messages for review"
preconditions:
  - "Data Owner validates source of truth"
  - "Action Owner confirms replay checkpoint and idempotency behavior"
stop_conditions:
  - "Duplicate outcome observed"
  - "Ledger mismatch exceeds approved threshold"
action:
  action_id: A18
  owner_role: Payments Operations Lead
  state: APPROVED_NOT_STARTED
verification:
  owner_role: Data Verification Owner
  criteria: ["No duplicate side effects in checked scope", "Pending items have owner"]
next_review_at_utc: "2026-12-01T10:31:00Z"
residual_risks:
  - "Unresolved messages outside checked window"
communication:
  required: true
  owner_role: Communications Lead
~~~

This template is **illustrative**. Never store real customer data/PII inside widely shared YAML. Follow your org's approved ticketing schema; the point is decision transparency rather than exact key names.

### 13.3. Handing Over Approved-But-Not-Started Actions

Specify:

- Is the decision still valid or does it need IC/approver re-review?
- Which preconditions passed vs. remain pending?
- Have target resources, traffic, or scope shifted since approval?
- Who is Action Owner, backup, and verifier?
- Have conflicting decisions or actions invalidated this approval?
- Where are stop conditions and backout paths?
- When does the approval expire or require review?

Never assume an approval remains valid after topology, traffic, severity, or data changes. A decision based on 10:00 replica lag may be unsafe at 10:30.

### 13.4. Shift Handover by Decision State

IC/Scribe reviews **open decisions** by state:

| State | Must Hand Over |
| --- | --- |
| PROPOSED | Missing evidence, reviewers, decision deadline |
| APPROVED_NOT_STARTED | Preconditions, expiry/review, Action Owner, stop conditions |
| RUNNING | Resource scope, command/job ref, start time, expected effect, monitor |
| STOPPED/FAILED | Stop reason, current system state, recovery/compensation needed |
| COMPLETED_NOT_VERIFIED | Action output, missing checks, verifier, deadline |
| VERIFIED | Verified scope and remaining limits |
| COMPENSATION_PENDING | Transaction/data scope, authority, audit, owner |
| CLOSED | Closure rationale, evidence, open follow-ups |

Incoming owners must ACK, verify permissions, and understand **what must not be run next** before handover completes.

## 14. Communicating Decisions with Hard-to-Reverse Consequences

### 14.1. Internal Decision Update

Structured message example:

> "D18, 10:21 UTC — Approved pausing replay for scope message class capture-confirmation to reconcile state before resuming. Payments Operations owns A18; Data Verification checks duplicate outcomes and pending items. Messages outside the checked window remain held and are not marked complete. Reassessment at 10:31 UTC or earlier upon bad-data signals."

This states **what was approved, in what scope, who owns it, what stays unconfirmed, and when it re-evaluates**.

### 14.2. Customer Update on Transactions Under Review

> "We are verifying the status of certain transactions submitted during the affected window. Please avoid resubmitting the same payment if your app shows a processing state, and contact our official support channel if verification is needed. We will update once confirmed results are available."

This is a **sample only**. Publish only if the guidance truly fits product behavior without harming users or stripping rights, and with Business/Payments/Communications approvals per policy. Never tell users to retry before confirming idempotency behavior.

### 14.3. Never Promise Compensation Without Authority

Saying "all failed transactions will be refunded within 24 hours" creates costly obligations. Before publishing, verify scope, eligibility, mechanics, feasibility, and authorized sign-off. You may state **reconciliation is underway and next steps will follow** when accurate and approved.

## 15. End-to-End Scenario: Ledger Failover Decision During Unstable Settlement

The scenario below is **purely hypothetical**, designed to practice high-cost decisions during a major incident. Timestamps, thresholds, IDs, and numbers are neither policy nor direct production prescriptions.

### 15.1. Context

On 2026-12-01, an e-commerce payment platform sees escalating errors. Checkout times out; settlement workers accumulate retry backlogs; primary DB shows elevated write latency and replicas lag. Several users report being charged while the app still shows "processing." System-wide duplicate settlement has not been confirmed.

Proposals emerge:

- **P01:** fail over DB to replica immediately to restore writes.
- **P02:** restore latest snapshot to wipe suspected bad rows.
- **P03:** purge retry queue to relieve DB pressure.
- **P04:** pause a bounded replay subset per runbook and reconcile before resuming.
- **P05:** shift checkout traffic to backup provider.
- **P06:** publish notice saying "all transactions are safe."

These proposals span databases, data integrity, queues, routing, and customer comms—they cannot all be lumped under "just do it to turn things green."

### 15.2. Initial Evidence and Unknowns

| UTC | ID | Observation | Limits |
| --- | --- | --- | --- |
| 10:02 | E01 | Checkout timeouts rise in prod/sg | Need numerator/denominator & business success |
| 10:04 | E02 | Primary DB write latency & connection waits rise | Unclear if primary is cause or symptom |
| 10:05 | E03 | Replica lag rising per metric | Lag query & consistency semantics need DBA check |
| 10:07 | E04 | Settlement retry backlog grows | Message classes & side effects unclassified |
| 10:08 | E05 | Support hears "charged but unconfirmed" | Needs reconciliation; double settlement unproven |
| 10:09 | E06 | A worker restarted near backlog surge | Correlation, not root cause |
| 10:10 | D01 | IC activates major mode per hypothetical policy | Sets command; not a failover decision |

Priority unknowns:

- U01: Is primary still accepting valid writes, and since when?
- U02: Does replica hold all acknowledged writes required by business?
- U03: Which transactions were captured by provider yet missing from ledger?
- U04: Does the retry queue contain side-effecting messages, and is idempotency intact?
- U05: Can the old primary be fenced reliably before promotion?
- U06: Can backup/PITR restore and replay cleanly to a valid point?
- U07: Does provider Q have adequate quota/capacity and matching semantics?

### 15.3. Classifying the Decisions

| Proposal | Reversibility | Consequence If Wrong | Required Owners |
| --- | --- | --- | --- |
| P01 DB failover | Partially/hard to reverse | Data loss, split-brain, stale source | DBA/Storage Owner, Payments/Data Owner |
| P02 Restore snapshot | Hard to reverse for post-backup writes | Loses valid transactions, ledger–provider drift | DBA, Data, Business |
| P03 Purge queue | Effectively irreversible absent valid archive | Lost transactions/jobs, lost audit/replay | Payments/Data Owner |
| P04 Pause bounded replay | Reversible/resumable with controls | Larger backlog, slower processing | Payments Ops, Data Owner |
| P05 Provider shift | Config reversible, side effects may not be | Duplicate captures, target overload, fees | Network, Payments, Provider Owner |
| P06 Public statement | Cannot fully retract | Misinformation, liability/trust harm | Comms, Business, Legal/Security as needed |

### 15.4. Coordinating Before Choosing

IC assigns:

| Role | Hypothetical Owner | Duty |
| --- | --- | --- |
| IC | Duty Incident Commander | Objective, sequence, escalation, command brief |
| Technical Lead | Payments Technical Lead | Compare P01–P05, dependencies, options |
| DBA/Storage Lead | Database On-call Lead | Primary/replica, fencing, backup/PITR, consistency |
| Data/Payments Owner | Payments Data Lead | Source of truth, reconciliation, idempotency |
| Queue Lead | Messaging/Payments Ops | Message classes, checkpoints, pause/replay semantics |
| Network Lead | Network/Provider Lead | Provider Q capacity and routing |
| Verification Owner | SRE + Business Verification | Checkout success, ledger accuracy, queue/target health |
| Scribe | Incident Scribe | E/D/P/A/U log, timestamps, owners |
| Communications Lead | Incident Comms | Accurate updates without premature data-safety claims |

### 15.5. Evaluating Each Proposal

**P01 — Database failover**

DBA has not verified fencing and replica lag breaches hypothetical policy limits. P01 stays PROPOSED, unapproved. DBA continues read-only checks on primary write activity and split-brain risk. Payments Owner defines acceptable data loss and reconciliation; IC does not decide this unilaterally.

**P02 — Restore snapshot**

Latest snapshot is from 09:45 UTC; incident started ~10:02 UTC. Restoring risks losing valid post-09:45 writes. No evidence confirms restore-testing with full transaction logs. P02 is deferred due to lost-write costs and unresolved external side effects. DBA/Data Owner must evaluate PITR, replay, and reconciliation before re-proposing.

**P03 — Purge retry queue**

Queue holds captures, auth statuses, and notices. Unknown which messages already triggered provider side effects. Full purge is destructive and wipes evidence; P03 is rejected for this scope. Queue Lead preserves messages per retention/access and classifies contents. To relieve pressure, evaluate pausing/throttling bounded processing per runbook instead of purging.

**P04 — Pause bounded replay**

Payments Ops proposes pausing a checkpointed replay subset without deleting messages while reconciling ledger/provider outcomes. This is reversible containment aligned with queue design and authority. Specify owner, scope, stop conditions, and review time; never assume pausing is always safe if messages face strict TTLs or real-time obligations.

**P05 — Shift to provider Q**

Provider Q has spare capacity, yet transaction semantics/in-flight behavior remain unverified. P05 can curb checkout timeouts, requiring Payments/Data Owner sign-off on idempotency and Network Owner sign-off on quotas, routing, and backout. Stage config and run read-only checks first rather than shifting 100% traffic.

**P06 — Announce all transactions safe**

Current evidence cannot support this claim. Communications Lead drafts a neutral update noting transaction verification is underway, seeks proper approvals, and makes zero refund or no-duplicate promises prior to reconciliation.

### 15.6. Decision D02: Prioritizing Containment and Option Preservation

Suppose at 10:20 UTC, IC coordinates decision:

~~~yaml
incident_id: INC-20261201-301
decision_id: D02
decided_at_utc: "2026-12-01T10:20:00Z"
decision_owner_role: Incident Commander for response sequencing
domain_approvers:
  database: "DB/Storage Owner"
  data: "Payments Data Owner"
objective: "Reduce unsafe retry pressure while preserving transaction evidence"
selected:
  - "P04: bounded pause of the approved replay subset"
not_selected:
  - id: P01
    state: PROPOSED
    reason: "Fencing and replica consistency not verified"
  - id: P02
    state: ON_HOLD
    reason: "Potential loss of acknowledged writes after snapshot"
  - id: P03
    state: REJECTED_FOR_SCOPE
    reason: "Queue contains unclassified side-effect messages"
  - id: P05
    state: PREPARING
    reason: "Need provider capacity and idempotency checks"
  - id: P06
    state: NOT_APPROVED
    reason: "No complete reconciliation evidence"
action:
  action_id: A04
  owner_role: Payments Operations Lead
  scope: "Approved replay subset only; no queue deletion"
  preconditions:
    - "Data Owner confirms subset and checkpoint"
    - "Queue Owner confirms pause/resume behavior"
  stop_conditions:
    - "Unexpected live capture or expiry risk"
    - "Checkpoint cannot be reconstructed"
verification_owner_role: Payments Data Verification
next_review_at_utc: "2026-12-01T10:30:00Z"
state: APPROVED_WITH_PREREQUISITES
~~~

This decision is **hypothetical**. It takes effect only once policy approvers confirm; YAML never substitutes for real commands, permissions, or change records.

### 15.7. Execution and Verification

| UTC | Event | ID | Meaning |
| --- | --- | --- | --- |
| 10:22 | Data Owner confirms replay subset and checkpoint | E10 | Scoped preconditions checked |
| 10:24 | Queue Owner confirms pause/resume semantics | E11 | Zero deletion; resumable from checkpoint per runbook |
| 10:25 | A04 begins | A04 | Actual action, not yet outcome |
| 10:27 | A04 completes | A04 | Subset paused, audit ref logged |
| 10:29 | Retry pressure drops; DB connections stabilize | E12 | Observed improvement; root cause unproven |
| 10:31 | Payments reconciles partial ledger/provider records | E13 | Zero duplicates in checked slice; pending remains |
| 10:33 | DBA finds fencing/replica still short of failover criteria | E14 | P01 stays on hold |
| 10:35 | Network/Payments verify Q capacity & idempotency for canary | E15 | P05 ready to re-propose for small scope |
| 10:40 | IC approves canary P05 post-sign-off | D03 | New decision, no auto full expansion |

Improvement post-A04 **does not prove queue retries were the sole root cause**. Traffic may have dipped, provider recovered, or another component shifted. Timeline preserves parallel facts.

### 15.8. When Can a Decision Be Reopened?

If replica lag drops, fencing verifies, and primary proves unrecoverable, P01 can re-submit with fresh evidence. If reconciliation exposes mismatches, P04 adjusts under Payments/Data Owner. If provider Q overloads, P05 halts per stop rules. Never overwrite old decisions to pretend we knew new facts earlier; create a new linked decision.

### 15.9. Case Takeaways

- Choosing controlled containment that preserves messages and evidence beats purging queues for a pretty dashboard.
- Failover/restore waits until source of truth, fencing, replication, and data-loss windows are assessed.
- Pausing bounded replay requires owner, scope, checkpoints, and stop conditions.
- Every proposal tracks its own state—never blur proposals, approvals, actions, and verification.
- Customer updates never declare data safe ahead of reconciliation.
- Revisit choices as evidence shifts rather than defending stale picks out of inertia.

## 16. Common Pitfalls in Hard-to-Reverse Decisions

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating short commands as low risk | Misses data/security side effects | Classify by harm, scope, reversibility |
| Weighing cost of action only | Excessive delay, rising downtime & backlog | Weigh delay cost and lost options too |
| "We have backups" so delete away | Untested backups or lost newer writes | Verify restore/PITR/consistency and authority |
| Failing over with unclear replica lag | Data loss, split-brain, wrong source of truth | DBA authority, fencing, write ownership |
| Purging queues to clear backlog | Lost messages/evidence and un-replayable effects | Classify, checkpoint, bounded pause/replay |
| Retrying everything to cover errors | Duplicate charges, retry storms | Idempotency, dedupe, bounded replay |
| Disabling security controls to recover | Opens unauthorized access | Narrow scope, Security approval, compensating controls |
| Rotating credentials without consumer map | Extended outage or old-secret fallback | Dependency map, staged rotation, verification |
| Shifting 100% traffic immediately | Target overload, data locality/contract failures | Capacity gates, canaries, stop conditions |
| Rolling back schema/data like app config | Incompatible or lost newer data | Forward fix/expand-contract/restore plan |
| Treating approval as completed action | Unclear if change even ran | Separate decision, action, verification IDs/timestamps |
| Treating job success as recovery | User journeys/ledgers still broken | End-to-end & downstream verification |
| Using composite scores to override data risk | Revenue offsets safety gates | Separate hard safety gates, domain approvers |
| IC unilaterally approves every risk type | Exceeds domain authority | Domain authority matrix |
| Omitting stop conditions | No trigger to halt mid-action | Observable stop triggers + owner |
| Blindly rolling back on regression | Rollback creates fresh side effects | Assess current state, forward fix/compensate |
| Claiming "no data affected" prematurely | Unretractable false claim | Scope/confidence/approvals & correction path |
| Logging only final choice | Next shift misses rationale/alternatives | Decision log with evidence, rationale, timestamps |
| Handing over stale approvals unreviewed | Conditions changed; approval invalid | Revalidate prerequisites/expiry |
| Postmortem hunts who typed the command | Ignores missing runbooks, unclear rights, pressure | Blameless systemic review |

## 17. Practice Exercises: High-Cost Decisions

### 17.1. Exercise A — Failover Now or Wait to Verify?

A DB primary shows high write latency. Replica lag climbs while monitoring lags 90 seconds behind. Checkout fails and settlement backlog grows. An engineer proposes promoting the replica immediately because "primary is basically dead."

Hypothetical facts:

- Last metric shows 45s replica lag.
- Old primary fencing unconfirmed.
- Some provider-confirmed transactions remain pending in internal ledger.
- Latest backup is 20 minutes old with no shift-verified restore test.
- Primary still returns partial write acknowledgements.

**Tasks:**

1. Classify reversibility of promoting replica vs. restoring backup.
2. Name three unknowns that could flip the decision.
3. Identify domain authorities vs. incident coordinator.
4. Draft a decision brief comparing immediate promotion vs. holding writes/checking further.
5. List safe parallel tasks that do not mutate the source of truth.
6. Write stop conditions and verification criteria.
7. If primary suddenly stops responding completely, why must the choice re-evaluate immediately?

**Suggested Answers:**

- Replica promotion is typically **partially reversible** or effectively irreversible for lost writes if the replica lacks data; you cannot trivially "promote and flip back."
- Restoring backup risks discarding newer writes and breaking external side effects, carrying high cost.
- Unknowns: exact acknowledged-write gap; fencing/write authority; provider/ledger transaction states; independent real replication lag; backup/PITR and replay feasibility.
- DBA/Storage Owner governs database safety; Payments/Data Owner assesses transactions; IC coordinates priorities and updates.
- Read-only evidence, transaction inventories, provider outcome checks, and backup validation run safely in parallel within rights.
- Stop: never promote while old primary accepts writes; never reopen writes until consistency passes criteria.
- If primary dies completely, cost of delay spikes; IC/DBA evaluate emergency failover per runbook, yet fencing and data-loss checks still require rightful authority.

### 17.2. Exercise B — Purge Queue or Pause Bounded Replay?

A queue holds 2 million messages causing memory pressure. One team proposes purging the oldest 80%; another wants full-speed replay to lower age. The queue mixes payment captures, order creations, OTPs, and analytics events.

**Tasks:**

1. Why is queue age insufficient to justify a purge?
2. Separate message classes and state each class's harm if dropped/replayed.
3. Propose a temporary measure preserving evidence without dropping messages.
4. Write replay preconditions and approvals.
5. Design verification and stop conditions to catch duplicate side effects.
6. Describe shift handover if reconciliation spans shifts.

**Suggested Answer:** Never purge or replay wholesale before checking semantics, idempotency, and side effects. Identify source of truth, checkpoints, DLQ/retention, transaction states, dedupe keys, consumer rates, and downstream capacity. Bounded pause or replay is valid only if queue design/runbook permits, with Data/Business Owner, action owner, audit, and verifier. If safety cannot be confirmed, retain data per policy and escalate.

### 17.3. Exercise C — Rotate Exposed Credential or Keep During Outage?

A payment provider credential may appear in a trace export. Security wants immediate revocation; Payments fears service outage if workers lack the new secret.

**Tasks:**

- Separate confirmed exposure from credible suspicion.
- Inventory consumers and map new-secret distribution.
- Propose a rotation sequence and revocation criteria for the old secret.
- Assign approvers, executors, and verifiers.
- Write stop conditions if a critical consumer fails auth.
- Explain evidence preservation without leaking secrets into incident docs.

**Suggested Answer:** Security Lead owns exposure assessment and security rulings per policy; Credential/Service Owner verifies consumers and rollout; IC coordinates availability. Issue new secret, stage rollout, and verify before revoking old if policy permits; if urgent revocation is required, coordinate fail-safe steps under authority. Secret values stay strictly out of chat/decision logs.

### 17.4. Exercise D — Public Notice with Financial Promises

Support wants to email "all failed transactions will be refunded within 24 hours." Payments has reconciled only 30%, Business has not finalized compensation scope, and Legal has not reviewed.

**Tasks:**

1. Why is this notice hard to reverse?
2. Rewrite using confirmed facts only.
3. Identify approvers and evidence needed before promising refunds/ETAs.
4. If wrong info already reached some users, draft a correction plan.
5. Log decision, approver, audience, and timestamp.

**Suggested Answer:** Never promise refunds or timelines before verifying transactions and authority. State that transactions in the affected window are under review, direct users to official support channels, and give an update checkpoint. If mis-sent, preserve the original, scope affected recipients, get revised wording approved, and publish a tracked correction.

### 17.5. Exercise E — Smallest Percentage Is Not Always Safest

A 1% canary route shows no errors yet lacks representativeness because it carries low-risk traffic only. A 20% shift yields clearer proof yet larger blast radius. Another option uses shadow traffic without committing side effects.

**Tasks:**

1. Compare all three across value of information, blast radius, representativeness, and reversibility.
2. State when a tiny canary has adequate sample quality.
3. Explain how to isolate side effects if using shadow mode.
4. Identify decision owners and expansion criteria.
5. Explain why "smallest %" is not automatically safest.

**Suggested Answer:** Balance risk against value of information. Unrepresentative canaries mislead; shadow mode works only if outputs cannot write/charge/send or leak data; 20% fails if destination lacks capacity. Select via policy, traffic mix, cohorts, risk gates, and verifiers—never percentage size alone.

### 17.6. Self-Evaluation Criteria

Passing work demonstrates:

- Classification across reversible, compensatable, partially reversible, and effectively irreversible.
- Assessment of cost of action, cost of delay, and cost of lost options.
- Separation of proposal, risk review, approval, execution, verification, and closure.
- Rightful domain approvers for data/security/business/legal.
- Concrete scope, preconditions, stop conditions, and recovery/compensation plans.
- Never treating backups, rollbacks, failovers, queue purges/replays, or rotations as "safe by default."
- Evidence preservation without leaking secrets/PII.
- Decision logs handing over open approvals and actions cleanly.
- Customer notices strictly backed by verified facts and publication authority.
- Blameless postmortems reviewing system conditions.

## 18. Postmortems and Improving High-Impact Decision Making

### 18.1. Judging Decisions by Point-in-Time Information

A decision can be sound when made yet yield a poor outcome. Postmortems ask:

- What evidence was available at decision time vs. discovered later?
- Which assumptions were explicit vs. implicit?
- Was cost of delay weighed alongside cost of action?
- Did someone flag risk without a clear escalation path?
- Were approvals clear and reachable on shift?
- Did runbooks specify stop conditions, rollbacks, or compensating actions?
- Did tooling keep full decision/action/audit trails?
- Could changes have staged to keep options open?
- Why were deferred options revisited or discarded?
- Did communications stay within verified facts?

Never grade decisions mechanically by final outcomes. **Hindsight bias** blinds reviewers to the uncertainty and pressure responders navigated in real time.

### 18.2. Action Items with Acceptance Criteria

| Gap | Improvement | Owner Role | Acceptance Criteria |
| --- | --- | --- | --- |
| Unclear failover authority | Decision/approval matrix for DB and shared state | DB Reliability Owner | Tabletop identifies rightful approver and backup |
| Untested backup restores | Restore/PITR drills measuring data-loss window | Backup/Storage Owner | Recorded restore proof, real RPO/RTO, and owner |
| Unguarded queue replay | Checkpoints, dedupe, and bounded replay runbook | Messaging/Data Owner | Drill catches duplicates and halts cleanly |
| Secret rotation causes outage | Consumer inventory & staged rotation drill | Security/Credential Owner | All consumers have owners/verification |
| Ambiguous major change approvals | Emergency change workflow and audit | Change Management Owner | On-call identifies rights/expiry cleanly |
| Missing stop conditions | Observable thresholds and stop owners | Service/Platform Owner | Drill halts before broad blast radius |
| Decision log omits alternatives | Structured decision brief/record template | Incident Program Owner | Handover reconstructs rationale/approvals |
| Premature public claims | Review matrix & correction workflow | Comms/Legal/Business Owner | Drill emits zero unverified claims |

### 18.3. Drilling Hard-to-Reverse Decisions Specifically

Do not drill only "service down, roll back release." Run injects like:

- Primary DB unresponsive, replica lag unknown, old primary unfenced.
- Massive queue backlog mixing payment captures and notifications.
- Possible credential exposure in logs; rotation threatens outage.
- Backup region hits quota caps while two services demand failover.
- Backup job green, yet restore test never ran.
- Draft customer email contains claims unverified by Payments/Legal.
- Approved action whose preconditions change before execution.
- Unresponsive approver while on-call operates under emergency policy.

Evaluators score **clarity of unknowns, authority discipline, option preservation, timely stops, verification, and handover**—not button-clicking speed.

## 19. Sample Runbook and Checklists for Hard-to-Reverse Decisions

### 19.1. "High-Impact / Hard-to-Reverse Decision" Runbook

~~~markdown
# Major incident — high-impact decision record

## A. Decision identity
- Incident ID / Decision ID:
- Requested at UTC / decision due:
- Decision owner / domain approvers:
- Proposed by / technical reviewer:
- Action Owner / Verification Owner:
- Current incident mode and user impact:

## B. Objective and evidence
- Objective / harm to prevent:
- Evidence refs, source, scope, UTC, confidence:
- Unknowns / assumptions / evidence gaps:
- Cost of action:
- Cost of delay:
- Cost of lost options:

## C. Reversibility and scope
- Reversibility class:
- Services, regions, tenants, data, transactions:
- Side effects and dependencies:
- Blast radius / resource capacity:
- Data, security, privacy, legal or customer risks:

## D. Options
| Option | Expected benefit | Harm if fails | Delay cost | Reversibility | Required authority |
| --- | --- | --- | --- | --- | --- |
| A | ... | ... | ... | ... | ... |
| B | ... | ... | ... | ... | ... |
| Wait/contain | ... | ... | ... | ... | ... |

## E. Preconditions and execution
- Required approvals and evidence:
- Dry-run/checkpoint/snapshot if safe and authorized:
- Staged scope / canary / sequence:
- Stop conditions:
- Rollback or compensating action:
- Audit/change/job reference:
- Action started/completed UTC:

## F. Verification and handoff
- Technical verification:
- Business/data/security verification:
- Residual risks / pending unknowns:
- Next review / expiry of approval:
- Stakeholder communication and approver:
- Incoming owner ACK / effective handoff UTC:
- Postmortem owner and action items:
~~~

### 19.2. Pre-Approval Checklist

- **Objective:** What issue is solved and what harm prevented?
- **Evidence:** Are source, scope, UTC, confidence, and unknowns clear?
- **Consequences:** What happens under success, failure, or partial success?
- **Delay cost:** Is the cost of waiting explicitly stated?
- **Lost options:** Does this destroy data, evidence, recoverability, or diagnostic paths?
- **Reversibility:** Reversible, compensatable, or only partially recoverable?
- **Scope:** Specific service, region, tenant, cohort, transaction window, and dependencies?
- **Authority:** Are proposer, domain approver, IC owner, action owner, and verifier separated?
- **Safety gates:** Do Data, Security, Privacy, Legal/Business controls pass?
- **Alternatives:** Is a narrower, staged, containment, or read-only step available to cut uncertainty?
- **Prerequisites:** Backup/restore, fencing, idempotency, capacity, compatibility, secret distribution?
- **Stop conditions:** Observable signals and an owner ready to halt?
- **Recovery:** Realistic, approved rollback, forward fix, or compensating action?
- **Audit:** D/A IDs, timestamps, job refs, and decision rationale logged?
- **Verification:** Who verifies user journeys, data correctness, and side effects?
- **Communications:** Facts, scope, approvals, and correction paths covered?
- **Handover:** Does the incoming owner see unexecuted decisions and changed preconditions?

### 19.3. In-Execution Checklist

- Executor reads back scope/resource/conditions.
- Run only approved or explicitly pre-delegated steps.
- Never silently expand scope.
- Watch stop signals and downstream effects continuously.
- Log start/completion, output, and actual runtime state.
- Halt or escalate if preconditions break.
- Never trigger automated rollback if rollback creates fresh side effects.
- Verify independently where feasible before expanding.
- Re-evaluate decisions if evidence, topology, capacity, or impact shifts.
- Never claim recovery or data safety beyond verified scope.

### 19.4. Post-Decision Checklist

- Decisions and actions logged distinctly in timeline.
- Outcomes verified per scope, not merely job exit codes.
- Residual risks have owners, review dates, and formal acceptance.
- Temporary credentials/access revoked per policy.
- Reconciliation/compensation and evidence retention handed off.
- External notices updated or corrected if needed.
- Prior approvals revalidated if conditions shifted.
- Postmortem evaluates choices against point-in-time facts.
- Runbooks/drills updated with acceptance criteria.

**Takeaway:** High-cost or hard-to-reverse decisions demand safeguards proportional to consequences, not longer meetings for trivial work. Separate proposal, approval, execution, and verification; weigh acting, waiting, and foreclosed options; stage scope narrowly where viable; lock domain authority, stop rules, and compensation paths upfront. With data, credentials, queues, failovers, and public notices, reverting config rarely undoes real-world side effects. Keep handoff-ready decision logs, verify end-to-end outcomes, and review choices against real-time evidence—that is how Incident Command moves fast while protecting data, users, and long-term resilience.
