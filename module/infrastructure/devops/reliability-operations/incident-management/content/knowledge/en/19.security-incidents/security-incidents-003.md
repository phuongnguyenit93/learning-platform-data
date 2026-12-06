# Distinguishing Recovery Goals from Isolation and Evidence Preservation Requirements

> **Chapter:** Security Incidents  
> **Module:** `DEVOPS_INCIDENT_MANAGEMENT`  
> **Primary Goal:** When system compromise is suspected, standard SRE recovery actions—restarting, redeploying, rolling back, failing over, restoring from backups, rotating keys—can conflict with **risk isolation (containment)** and **evidence preservation**. This lesson guides how to distinguish goals, weigh trade-offs, assign decision authority, protect users, and verify safe recovery under Incident Command.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **service recovery**, **containment**, **eradication**, **evidence preservation**, and **investigation/scoping**.
2. Explain why **zero 5xx responses**, **no remaining suspicious activity**, and **sufficient evidence collected** are three separate conclusions.
3. Identify scene-altering actions: restarts, node/pod termination, container recreation, log deletion, secret rotation/revocation, rebuilds, backup restores, rollbacks, and traffic shifts.
4. Evaluate **ongoing threat risk, user consequences, evidence loss, reversibility, urgency, and trustworthiness** before approving containment/recovery.
5. Use the Incident Command model bringing together **Security Incident Lead, SRE/Ops Lead, Forensics/Evidence Lead, data owner, privacy/legal, and communications** to decide when goals conflict.
6. Design **recovery gates**: trusted target systems, controlled identities/permissions/secrets, accurate data, active telemetry, and reconciled SLIs/SLOs and pending transactions.
7. Log timestamps, decision-makers, evidence, and impacts into an append-only timeline; understand minimum **chain of custody** requirements.
8. Practice two scenarios: a production runtime showing suspicious signals while processing payments, and backup recovery after suspected ransomware or data tampering.
9. Build runbooks, checklists, and drills to improve decision-making through blameless postmortems.

## 2. The Security Incident Paradox: Fast Recovery Can Hinder Investigation

Suppose a payment-processing worker starts showing unusual outbound egress and runtime detection flags out-of-policy activity. Meanwhile, queue age climbs and users have pending transactions. An on-call engineer may want to **delete the pod and deploy a clean version** to drain the backlog; Security IR wants to **preserve state and traces** to determine what happened; the business owner wants to **prevent duplicate transactions** and avoid further payment disruption.

All three needs are legitimate, yet their **goals, proof of success, and side effects differ**:

- Deleting the pod may free resources or replace a broken instance, yet also destroys useful volatile information.
- Leaving the pod intact for collection preserves investigative state, yet extends exposure if harmful activity is ongoing.
- Revoking credentials can stop unauthorized access, yet if those credentials also serve callbacks or legitimate backups, it breaks critical functionality.
- Restoring a backup can get the app running again, yet a backup containing unauthorized data edits or weak config can **reintroduce risk into production**.

**Principle:** never treat a single technical action as the answer to every goal. You must know *what you are optimizing for, what evidence exists, who decides, and how to verify post-execution*.

### 2.1. Fundamental Questions

1. **What must be stopped immediately?** Ongoing behavior, active credentials, data access, or lateral spread to other resources?
2. **What must be kept to understand what happened?** Logs, memory state, runtime details, IAM changes, artifacts, source/destination metadata, original data?
3. **What must be restored for users?** Login, checkout, APIs, accurate data, transaction reconciliation, backup capability, deadline-bound outputs?
4. **If we choose this action, what do we lose?** Volatile evidence, rollback capability, uncommitted data, service uptime, or scoping ability?
5. **Who holds authority to weigh trade-offs?** Security lead, Incident Commander, Operations Lead, data owner, privacy/legal within relevant scope?

## 3. Five Distinct Goals Within a Single Incident

| Goal | Question to Answer | Proof of Success | What Must **Not** Be Inferred |
| --- | --- | --- | --- |
| **Containment** | Can harmful behavior continue or spread? | Permissions/connection paths controlled; new activity blocked within verified scope | Does not prove root cause is removed or data was never accessed |
| **Evidence preservation** | Can trustworthy investigative state/data be retained? | Source, collection time, integrity, storage, permissions, and custody history | Does not prove evidence covers every action that occurred |
| **Investigation/scoping** | Which principals/resources/data/actions are involved? | Scope and confidence recorded; hypotheses verified | Does not prove the system is safe to reopen |
| **Eradication** | Have incident-enabling conditions and related persistence been removed? | Credentials, artifacts, permissions, configs, control gaps checked and handled per IR findings | Does not prove service capacity and correctness are restored |
| **Recovery** | Can users safely use the service and trust the data? | SLIs, synthetics, domain outcomes, integrity, permissions, and logging pass recovery gates | Does not remove duties for investigation, evidence retention, or notifications |

Phases can **overlap**: isolating risky permissions while spinning up a clean environment to shift traffic; restoring service while deep investigation continues. You do not always need full forensics completed before recovering, but it requires an **authorized risk decision** and proper verification criteria.

### 3.1. How Does Security Recovery Differ from Reliability Recovery?

In a pure availability outage, rolling back to a stable version may be good mitigation. In a security incident, before rolling back, ask:

- Was the "stable" artifact actually built/signed from a trusted source?
- Are CI/CD, registries, configuration, or IAM within the suspected affected scope?
- Was the data the rollback version will read modified without authorization?
- Will the rollback process reuse a suspected credential during deployment?
- Is telemetry sufficient to detect continued activity post-rollback?

A system that **can run again** is not necessarily a system **trusted to run in production**.

## 4. Trade-Off Model Across Safety, Evidence, and Continuity

Decisions can be viewed across three axes:

1. **Safety/containment:** reduce probability and severity of ongoing security harm.
2. **Evidence integrity:** preserve the ability to verify events, scope, and causes.
3. **Business continuity/correctness:** minimize downtime and avoid corrupting business data.

```mermaid
flowchart TD
    A[Suspected security incident + service impact] --> B[Assess ongoing threat risk]
    B --> C[Inventory volatile evidence and related resources]
    C --> D[Estimate user impact / state / deadlines]
    D --> E{Immediate high-harm risk?}
    E -- Yes --> F[Emergency containment per authority; log evidence impact]
    E -- Unclear or no --> G[Collect suitable evidence before destructive action if safe]
    F --> H[Recover via clean sources and trusted telemetry]
    G --> I[Choose narrow containment + recovery plan]
    I --> H
    H --> J[Security validation + service validation + residual impact]
    J --> K{Remaining risk/missing checks?}
    K -- Yes --> B
    K -- No --> L[Transition phase or close per policy]
```

This diagram shows **conditional decision-making**, not a mandate to wait for full evidence when harmful behavior is active. If the organization has an emergency playbook, trigger the right playbook first, then update the timeline and review impacts.

### 4.1. Less Destructive Actions First, When Appropriate

Some options achieve containment while preserving greater investigative capability—such as **restricting one permission or connection path under control** instead of wiping an entire cluster. However, "less destructive" **does not equal safe enough**: another credential might still be valid or traffic might take an alternate path.

Verify effectiveness along the **actual suspected path**, not merely on configuration dashboards. If a narrow measure fails to curb ongoing risk, escalate rapidly per authority.

## 5. What Is Lost When We Alter the Scene?

In a security incident, OS, containers, control planes, and storage hold evidence with varying durability.

| Evidence Type | What Can It Hold? | Actions That Lose/Alter It | Preservation Notes |
| --- | --- | --- | --- |
| **Volatile runtime state** | Active processes/connections, memory state, running tasks | Restart, VM/pod termination, kernel reboot | Specialized collection decided by forensics |
| **Ephemeral container/pod filesystem** | Temp files, session metadata, in-container logs | Pod recreation, image rollout, garbage collection | Distinguish ephemeral filesystem from persistent volumes |
| **Host/runtime audit** | Process events, agent status, connection metadata | Agent reset, log rotation, host rebuild | Preserve in independent storage and verify integrity |
| **Cloud/IAM audit** | Actor, action, resource, permissions, and timestamps | Altering logging/retention, read permissions, deleting trails | Keep in a separate account/store if policy permits |
| **Application logs/traces** | Request journeys, authorization failures, correlation IDs | Deploys changing schema, short retention, sampling | Keep source timestamps and ingestion times |
| **CI/CD provenance** | Commits, builds, artifact digests, approvals, runner context | Deleting runner/workflow history, rebuilding over old records | Save references to access-controlled sources |
| **Database domain events** | Confirmed transactions, permissions, and states | Improper replay, overwrites, wrong snapshot restore | Preserve originals and use authoritative sources |
| **Backups/snapshots** | Point-in-time state copies | Retention expiry, overwrites, snapshots from untrusted sources | Check source, timestamp, and integrity; do not auto-trust |
| **Ticket/partner evidence** | Reporter, impact timestamps, independent logs | Merging/deleting tickets, forwarding emails stripping headers | Keep originals, provenance, and edit history |

**Do not unilaterally perform volatile evidence collection in production without training and authorization.** Collection can alter state, cause disruption, or generate new sensitive data; follow Forensics/Security IR playbooks.

### 5.1. A "Snapshot" Does Not Automatically Prove Everything

A disk, VM, or volume snapshot can be useful, but does not automatically capture:

- Volatile memory or connection states.
- Logs residing on other backends or already dropped.
- Control-plane IAM/SSO activity outside the VM.
- Uncommitted event queues in external systems.
- Point-in-time consistency across distributed services.
- Proof of actual prior access permissions or events before the snapshot.

Record clearly **what the snapshot proves, what it misses, and which consistency conditions applied**. Never treat a snapshot as a "complete backup of the scene."

## 6. True Evidence Preservation: Provenance, Integrity, Chain of Custody

### 6.1. Minimum Principles

Investigative-grade evidence must document:

1. **Provenance:** service/account/host/region/dataset, data type, and collection source.
2. **Timing:** event time, collection time, receiver ingestion time, UTC/offset, and error margins.
3. **Collector and method:** authorized identity/team, tool, and version/procedure as appropriate.
4. **Integrity:** checksum/hash or tamper-detection controls, keeping originals separate from working copies.
5. **Storage:** approved vault, reference ID, access controls, and retention/legal hold where applicable.
6. **Chain of custody:** who accessed/exported/copied, when, why, and recipient.
7. **Limitations:** data loss, clock skew, sampling, potentially compromised sources.
8. **Incident link:** ID, scope, hypotheses, and decisions based on the evidence.

### 6.2. Evidence Manifest Example

```yaml
# Educational structure example, not a forensic collection procedure.
evidence_id: "EVD-2026-0042"
incident_id: "SEC-2026-018"
artifact_type: "cloud_iam_audit_export"
source:
  cloud_account_ref: "prod-account-redacted"
  region: "region-a"
  event_time_range_utc:
    from: "2026-12-01T01:00:00Z"
    to: "2026-12-01T02:00:00Z"
collected_at: "2026-12-01T02:13:04Z"
collected_by_role: "security-evidence-lead"
collection_method_ref: "approved-playbook-v3"
integrity:
  algorithm: "SHA-256"
  sha256: "<hash-computed-at-collection>"
storage_ref: "restricted-evidence://SEC-2026-018/EVD-0042"
access_classification: "restricted"
known_limitations:
  - "Cloud audit only covers the stated account and time window"
  - "Not yet reconciled with identity-provider logs"
```

Hashing detects whether the **collected copy was altered** after hashing, yet **does not prove the upstream source was honest prior to collection** or that the evidence captures every event. Real manifest/snapshot creation must follow approved guidance rather than treating this example as a legal standard.

### 6.3. Recording Activity as an Append-Only Event Stream

```text
02:10Z OBSERVED:
  Runtime alert on checkout-worker workload in region-a.
  Evidence ref: restricted-alert-582.
  Compromise not yet confirmed.

02:12Z IMPACT:
  Queue age rising and synthetic checkout failing; impact estimated
  since 02:08Z based on current data.

02:14Z DECISION:
  SIL requests holding redeploy until evidence is assessed.
  Ops Lead checking impact on pending transactions.

02:16Z RISK UPDATE:
  Signs of ongoing activity; Security assesses urgent containment needed.

02:18Z ACTION:
  Scoped containment executed with authorized approver.
  Impacts on volatile evidence and service recorded.

02:23Z RECOVERY PLAN:
  Provision worker pool from trusted artifact/provenance; do not reuse
  suspected credentials.

02:40Z SERVICE CHECK:
  SLIs improving; residual queue backlog not yet cleared.

03:10Z SECURITY CHECK:
  No further suspicious activity within checked scope; audits remain fresh.
  Root-cause and data-scope investigation ongoing.
```

Keep "compromise not yet confirmed" at 02:10 even if investigation at 04:00 proves a real incident. Later add a **RECONSTRUCTED** entry with sources without overwriting initial observations or hypotheses.

## 7. "Contain First or Preserve Evidence First?" Is an Underspecified Question

Both extreme answers are wrong:

- **"Always collect full evidence before isolating."** Can prolong ongoing data leakage or destructive behavior.
- **"Always isolate/wipe immediately, figure out evidence later."** Can destroy the basis for determining scope, miss remaining permissions/resources, or cause extra data loss.

Practical decisions weigh **ongoing risk, ability to preserve within a safe window, source reliability, and authority**.

### 7.1. Decision Matrix

| Situation | Immediate Priority | Example Handling Path |
| --- | --- | --- |
| Credible evidence of **ongoing** destructive/unauthorized data-reading activity with high harm | **Urgent scoped containment**, capturing feasible evidence without dangerous delay | Restrict permissions/access paths per playbook; collect what is feasible; assess impact |
| Anomaly only, no observed harm, system stable and sufficient time exists | **Verify and preserve** prior to evidence-destroying changes | Cross-check approvals, independent audits, inventory; forensics decides collection |
| Failing workload holding in-flight transactions | **Balance containment and correctness** | Assess state, idempotency, controlled drain/isolation capability |
| Suspected CI/registry tampering, no outage yet | **Freeze high-risk changes**, check trusted sources | Pause related rollouts; preserve provenance; prepare clean release path |
| Audit logs missing data during suspicion | **Restore visibility and reduce exposure** | Independent log sources, expected-source checks, curb unnecessary changes |
| Users experiencing broad outage due to containment | **Recover from clean path** in parallel with Security IR | SRE checks target data/credentials/artifacts; IC tracks SLIs and risk |

### 7.2. Risk Acceptance Must Be Documented

If IC/SIL decide to isolate early despite potential loss of volatile evidence, record:

- Current threat and basis of confidence.
- Harm if waiting.
- Evidence expected to be lost and what was kept.
- Alternative options considered.
- Approver, timestamp, and scope.
- Verification criteria confirming the action stopped the right threat.
- User/data impact and remediation plan.

Never judge a decision solely by **post-investigation outcomes**; postmortems must evaluate evidence and options **available at the time of the decision**.

## 8. Impact Matrix of Common SRE Actions

| Action | Helps Recovery? | Can Support Containment? | Risks to Evidence and Business |
| --- | --- | --- | --- |
| **Restart process/service** | May clear deadlocks or runtime bugs | Unreliable for cutting all unauthorized activity | Loses process state, resets connections; duplicate retry risk |
| **Delete/recreate pod** | Spins up new instance | Removes running workload, yet permissions persist | Loses ephemeral state/logs; harmful conditions may recur |
| **Terminate VM** | Supports replacement with clean host | Stops VM from continuing execution | Loses volatile evidence; local data/state must be assessed |
| **Rollback application** | Restores prior version | Only if target artifact is trusted and flaw is version-bound | Rollback from suspected pipeline may be unsafe; schema migrations |
| **Rebuild from trusted image** | Yes, if CI/provenance is trustworthy | Can remove unwanted runtime changes | Can wipe scene; must check secrets/IAM/data |
| **Rotate/revoke credential** | Can enable safe recovery | Can block abused identity | Breaks other services; old sessions may live; preserve audits |
| **Failover traffic** | Reduces availability impact | Avoids suspect region if truly independent | Target shares credentials/artifacts or wrong replicated data |
| **Restore database/volume** | Restores pre-error state | Removes bad data edits once verified | Overwrites evidence and valid new transactions; may reinfect |
| **Flush queue/delete DLQ** | Can cut visible backlog | Rarely true containment | **Very dangerous**: loses operations and evidence, breaks reconciliation |
| **Disable logging to shed load** | Can cut short-term overhead | No | Creates security blind spots and destroys proof capability |
| **Snapshot/collect per playbook** | Aids investigation, does not directly restore | Can inform containment decisions | I/O, state, sensitive data impact; requires authority |
| **Pause CI/CD** | Cuts bad rollout risk | Can halt suspect supply-chain channel | Blocks hotfix releases if paused too broadly |

This table is **not a direct operational prescription**; effectiveness depends on runtime, storage type, state, and actual controls. Note that an action aiding containment while causing an outage can still be the right call when risk is severe, provided it is justified and recorded.

## 9. Role Split Among Incident Commander, Security, and Operations

### 9.1. One Coordination Goal, Multiple Specialist Authorities

| Role | Primary Authority and Responsibilities |
| --- | --- |
| **Incident Commander (IC)** | Coordinates goals, severity, workstreams, cross-team decisions, timeline, and update cadence |
| **Security Incident Lead (SIL)** | Evaluates suspicion, scope, containment/eradication, adequacy of security validation |
| **Operations/SRE Lead** | SLIs/SLOs, dependencies, change risk, queues/state, recovery plans, and authorized production execution |
| **Forensics/Evidence Lead** | Defines evidence to preserve, collection methods, chain of custody, and limitations |
| **Cloud/IAM/Identity Owner** | Roles, tokens, sessions, policies, networking, and related permission paths |
| **Data/Domain Owner** | Source of truth, consistency, rollback/replay, sensitive data, and correctness impact |
| **Privacy/Legal/Compliance** | Evidence-hold obligations, data assessment, notifications under applicable law/contracts |
| **Communications/Support** | Approved messaging, customer symptoms, safe workaround alerts |
| **Scribe/Timeline Owner** | Logs who said what, which evidence, which decisions, timestamps, and unknowns |

Never let SIL and Ops Lead issue **conflicting orders** for the same resource. IC aligns approval workflows; security expertise and production change decisions must follow delegated authority. In imminent danger, playbooks may allow emergency containment with immediate follow-up coordination updates.

### 9.2. Illustrative RACI

| Task | IC | Security/SIL | SRE/Ops | Forensics | Data/Privacy |
| --- | --- | --- | --- | --- | --- |
| Open incident and assign coordinated streams | **A** | R/C | R/C | I | I |
| Assess ongoing security threat | C | **A/R** | C | C | C |
| Assess reliability/state impact | C | C | **A/R** | I | R/C |
| Define evidence preservation requirements | I | **A** | C | **R** | C |
| Approve security containment | C | **A** per policy | C/R | C | C |
| Execute production change | A/C via coordination | C/A for security impact | **R/A** per change authority | C | C |
| Restore accurate/complete data | C | C | **R** | C | **A** for domain data |
| Confirm security clearance | I | **A/R** | C | C | C |
| Confirm service recovery | I | C | **A/R** | I | C |
| Decide closure/phase transition | **A** per policy | Concurs security gates | Concurs service gates | C | C |

**R** = Responsible, **A** = Accountable, **C** = Consulted, **I** = Informed. Multiple "A"s represent **different domains of authority**, not two people holding supreme authority over the same action. Clarify disagreement resolution and escalation before incidents occur.

## 10. Decision Cadence During Active Incidents

An incident involving both security and reliability risks should run **two parallel streams, one shared log**:

```mermaid
flowchart LR
    T[Joint Incident Command] --> S[Security IR Stream]
    T --> O[Ops/SRE Stream]
    S --> E[Evidence / scope / containment]
    O --> R[SLI / data / reliability recovery]
    E --> C[Decision checkpoint]
    R --> C
    C --> A[Approved measures]
    A --> V[Security + Service validation]
    V --> T
```

### 10.1. Mandatory Checkpoints

- **Before restarting/terminating/replacing** suspected resources, if safe preservation is feasible.
- **Before broad credential revocation**, especially accounts shared across services.
- **Before failing over/rolling back** into unverified environments or artifacts.
- **Before restoring/replaying** where data state could be overwritten or transactions duplicated.
- **Before altering retention or log/audit configuration** within the investigation window.
- **Before public disclosures** regarding breaches or impact scope.
- **Before declaring security recovery or closing the incident**.

Routine actions like viewing metrics, checking owners, or reading audits via granted permissions do not require full meetings per step. The IC should separate **decision checkpoints** from independent investigative work to reduce delay.

### 10.2. Decision Record Template

```text
DECISION ID: DEC-017
Incident: SEC-2026-018
Proposed action: [e.g., restrict permissions on one service account]
Reason: [signals + ongoing risk]
Confidence: [observed / suspected / confirmed / unknown]
Scope: [service/account/region/credential]
Evidence to preserve: [IDs; uncollected state]
Possible service impact: [API, batch, retries, queue, deadlines]
Alternatives considered: [narrow restriction / traffic shift / wait]
Decision authority: [role, approver, UTC]
Executor: [owner, change reference]
Verification: [audit shows no activity; SLI/queue stable]
Fallback/rollback: [conditions and owner, without reopening risky path]
Follow-up: [re-evaluation milestone + responsible owner]
```

Records do not require absolute certainty on every field. What matters is a **decision with clear goals, scope, accountability, and verification checks**.

## 11. RTO/RPO Matter, But Must Not Override Safety Gates

### 11.1. What Do RTO and RPO Mean?

- **RTO — Recovery Time Objective:** target duration to restore a service/process to a defined operating level after disruption.
- **RPO — Recovery Point Objective:** acceptable data-loss window in time when recovering from a backup/restore point.

For example, a service has an **RTO of 1 hour and RPO of 5 minutes** under business continuity plans. If the latest backup is found tampered with or lacking integrity, recovering to meet RTO by serving corrupted data can cause worse damage than the outage.

**RTO/RPO are recovery management targets, not licenses to bypass security gates.** When trade-offs exceed policy risk tolerance, the IC must log escalation and obtain authorized decisions.

### 11.2. Quantitative Example

A database handles 120 valid transactions per minute. The most recent trusted backup is 20 minutes old. **If** choosing to restore from backup without reconciliation replay, up to roughly:

\[
120 \times 20 = 2{,}400\text{ transactions}
\]

…fall outside the snapshot under a steady-rate assumption. The figure **2,400 is not guaranteed lost transactions**: WAL/event logs, ledgers, replication, or reconciliation sources may recover them; conversely, some transactions might have been confirmed to users without reaching the backup. Therefore, build plans for **reconciliation, idempotent replay, cutoffs/watermarks, and consistency proof**, rather than treating RPO as permission to lose everything in that window.

### 11.3. Safety Goals and RTO Can Conflict

| Scenario | Proposed Fast Recovery | Security/Correctness Risk | How to Evaluate |
| --- | --- | --- | --- |
| Restore from latest backup | Short downtime | Backup may be altered or contain harmful conditions | Verify trust, integrity, recovery point, and audits |
| Redeploy from existing image | Immediate replicas | Registry/build pipeline may be in suspect scope | Verify provenance and fresh secrets |
| Shift to another region | Cut availability impact | Region shares IAM/credentials or corrupted data replication | Check failure domains and state |
| Keep running suspect workload | Avoid outage | Risk-generating activity may continue | Security lead evaluates risk and containment |
| Isolate all services sharing role | Fast exposure reduction | Broad multi-system outage and breaks backup/recovery | Seek narrow effective scope or accept justified outage |

## 12. Data Integrity: The Often-Overlooked Recovery Condition

When unauthorized data tampering or malware is suspected, **readable/writable services** do not prove data is correct. Distinguish:

- **Availability:** the system responds.
- **Freshness:** data is sufficiently current.
- **Completeness:** no valid records/events are missing.
- **Correctness:** values, permissions, and business relationships are accurate.
- **Authorization:** subjects read/write within proper permissions.
- **Auditability:** trustworthy change trails exist.

### 12.1. Reconciliation During Recovery

For payment pipelines, reconcile by **operation ID or business key**, not aggregate request volume:

1. Eligible transaction list and cutoff timestamp.
2. Accepted/authorized/settled events from authoritative sources.
3. Order outcomes already confirmed to users.
4. Pending transactions, DLQs, retries, and idempotency keys.
5. Changes during the suspect window that may need reversal or blocking.
6. Outcomes post-replay/backfill, with controls preventing double charges.

Never flush queues or clear DLQs just to "zero out dashboard backlogs" prior to reconciliation. They may hold both **evidence** and **state needing recovery**.

### 12.2. A "Clean" Recovery Point Is Not Just a Valid Snapshot Checksum

A checksum verifies that stored bytes have not changed after saving; it does not verify contents were safe when created. A snapshot taken **after unauthorized data edits** still passes checksum verification. Evaluate:

- Timeline of suspicious activity versus backup timestamps.
- Integrity checks and audits on sensitive records.
- Permissions of principals able to alter backups.
- Immutability/isolation of storage and catalogs.
- Ability to stand up a test environment to verify before production cutover.
- How valid data created after the restore point will be recovered.

## 13. Cloud/IAM: Isolating an Identity Does Not Equal Clean Recovery

### 13.1. What to Consider When Revoking a Credential

If an access key shows signs of unauthorized use:

- Who is the true owner and which applications depend on it?
- How do related short-lived sessions/tokens remain valid under provider mechanics?
- Were new roles/policies/trust relationships or secondary credentials created?
- Which data/config-modifying APIs executed successfully?
- Are other accounts/regions affected?
- Is the audit trail complete, disabled, or flowing through the suspect account?
- Could deploy/recovery workflows accidentally reuse the old secret?

Revoking the key can be vital containment, yet **is not complete recovery**. Follow up by verifying **permissions, artifacts, sessions, state, and business outcomes**.

### 13.2. Coordinating to Limit Outages

A service account shared across checkout, invoicing, and backups creates a large blast radius. When revocation is needed:

- Security assesses ongoing risk and required blocking scope.
- Ops maps dependencies and estimates downtime/state impact.
- IAM owner proposes controlled credential replacement and scoped restrictions.
- Data owner identifies any actively committing or reconciling jobs.
- IC approves sequence and records impact if interruption must be accepted.

Post-incident, action items might include **splitting identities per service**, narrowing permissions, short-lived credentials, and rotation drills rather than merely adding another alert.

## 14. Kubernetes/Containers: "Deleting a Pod" Is Neither Forensics Nor Eradication

A pod may run on shared nodes, mount persistent volumes, use service account tokens, call cloud APIs, and ship logs to external systems. When suspicious signals appear, determine which boundaries are truly affected.

| Component | Questions to Ask Before Recovery |
| --- | --- |
| **Pod/container** | What ephemeral state is easily lost? Which image digest is running? |
| **Node/runtime** | Are there signs of node-wide impact or just one container? |
| **ServiceAccount/RBAC** | Which permissions does the pod use; were new role bindings/tokens created? |
| **Persistent volumes** | What data is stored; are there integrity checks, cutoffs, and safe copies? |
| **Network policy/egress** | Which paths can be restricted without cutting the whole service? |
| **CI/registry** | Are artifacts launching new pods attested? |
| **Audit/logs** | Where do logs live, are they complete, and are collectors healthy? |
| **Readiness/liveness** | Do probes check only HTTP or also journeys and authorization? |

If a pod is deleted and the controller immediately recreates it from the same suspect config/secrets, the behavior can **recur** while the old pod's evidence is gone. Proper recovery requires **trusted causes/configs/permissions and artifacts** within the scope set by Security IR.

### 14.1. Pre-Action Question Sequence

```text
1. What is the signal, and is the source trustworthy?
2. Is the behavior ongoing, and how severe is the risk?
3. What state must be preserved before mutating the pod/node?
4. Is traffic isolation or identity restriction effective enough?
5. Which jobs are workers processing; do idempotency/checkpoints exist?
6. Does the replacement pool have trusted artifacts, secrets, policies, and nodes?
7. Who approves? Who executes? What is the safe rollback plan?
8. Which audits + synthetics + domain outcomes confirm success?
```

This list contains **coordination questions**, not a replacement for specific forensic playbooks or Kubernetes runbooks. Organizations must pre-test isolation and recovery in controlled environments.

## 15. CI/CD and Software Supply Chain: Provenance Recovery Gates

A rollback/redeploy after suspected supply-chain issues must verify:

1. **Source:** commits, branch protection, approver permissions, tags/releases checked.
2. **Build:** runners/workflows, dependencies, artifact digests, attestations/signatures per organizational controls.
3. **Storage:** whether registries/package repositories and publish permissions lie in suspect scope.
4. **Deploy:** release authority, IaC/configs, and secrets used in target environments.
5. **Runtime:** live running images match verified artifacts.
6. **Outcome:** SLIs, security controls, authorization, and domain correctness functioning properly.
7. **Monitoring:** provenance and deployment/audit logs remain adequately collected.

If CI/CD is suspected compromised, do not rebuild on the **same suspect runner** and assume the output is clean. Use a **suitably trusted build and verification path** approved by Security and the release owner.

### 15.1. Pausing Releases Does Not Mean Losing Emergency Patching

A blanket pipeline freeze can block critical security patches. Prepare an **emergency trusted release path** upfront with minimal permissions, auditing, and special approvals; never improvise review/signature bypasses mid-incident.

## 16. Backups, Data Recovery, and Encryption/Sabotage Risks

Upon signs of ransomware or anomalous data tampering, data recovery requires Security IR, storage/DB owners, data owners, and the IC.

### 16.1. Pre-Restore Checks

- Establish **when suspicion started** with error margins; never auto-pick the "latest backup."
- Check whether backups share the same potentially affected identity/storage account.
- Check immutability status, retention, catalogs, and accessibility from a clean environment.
- Check content integrity and test restoration capability.
- Identify valid data generated after the restore point, and whether WAL/journals/event logs remain usable.
- Identify permissions/secrets requiring replacement before reopening.
- Check requirements to retain suspect data copies for investigation.
- Review **RTO/RPO** targets and log risk-acceptance decisions if both cannot be met simultaneously.

### 16.2. Do Not Immediately Restore Over Evidence Sources

If feasible and per playbook, retain original data/snapshots for investigation and restore into a **controlled target/environment** to verify before cutover. This depends on cost, time, and risk; when outages threaten critical operations, IC/Security may authorize alternatives and **record rationale alongside potentially lost evidence**.

### 16.3. Data Recovery Criteria

| Condition | How to Prove |
| --- | --- |
| Accepted backup source | Provenance, permissions, timestamp, and integrity per policy |
| No reintroduction of harmful conditions | Security checks on permissions, artifacts, configs, and access paths |
| Consistent data | Domain invariants, reconciliation, schema tests, and business outcomes |
| No loss of recent valid operations | Cutoffs/watermarks, WAL/event reconciliation, idempotent replay |
| Detection of recurrence | Audits, EDR, logging, and fresh alerts providing adequate coverage |
| Meets user needs | E2E synthetics, SLIs with trustworthy samples, support/partner confirmation |
| Residual impacts owned | List of unprocessed records/jobs, assigned owners, and deadlines |

## 17. Blind Spots: Monitoring and Logs May Also Be Affected

If monitoring/audit systems share credentials, accounts, DNS, or regions with suspected systems, "no more anomalous signals" may simply mean **no more data**.

### 17.1. Three Properties to Verify

- **Presence:** which audit/metric/EDR sources **should exist** and are still present?
- **Freshness:** are new events/heartbeats arriving at expected intervals?
- **Completeness:** are any accounts, regions, namespaces, services, versions, or tenants missing?

A healthy collector does not prove exporters emitted **all** security events; a green SLI dashboard does not prove data was not read without authorization.

### 17.2. Combining Independent Sources

Corroborating sources may include:

- Cloud audits stored in an isolated-permission account.
- Identity provider logs, credential issuance/revocation records.
- Domain ledgers and data reconciliation.
- External synthetics, RUM, and support/partner reports.
- Independently controlled registries/provenance or backup catalogs.
- Out-of-band security controls and paging canaries/receivers.

Assess **shared failure domains**. Two dashboards reading the same backend are not two independent pieces of evidence.

### 17.3. Alerting on Observability Loss

```promql
# Example: continuous audit source is expected, yet loses all
# heartbeats over a window. Metrics and labels are hypothetical.
absent_over_time(
  security_audit_heartbeat_timestamp_seconds{
    account="production-critical",
    source="cloud-audit"
  }[10m]
)
```

This rule only detects when **the entire selector group has no samples**, failing to catch 1 missing region out of 4 if 3 still emit data. Maintain expected-source inventory/coverage and independent alert delivery checks. Never let audit no-data become an "all clear" state.

## 18. Recovery Gates: Conditions Required Before Reopening

Use a **multi-gate verification model**, never relying on a single `Ready` metric:

| Gate | Question | Verification Owner |
| --- | --- | --- |
| **G1 — Threat containment** | Have risky access paths/behaviors been controlled within verified scope? | SIL/IAM/security |
| **G2 — Trusted execution** | Are OS, images, artifacts, CI, configs, and secrets verified fit to run again? | Security + Platform/Release |
| **G3 — Data integrity** | Is data accurate, complete, properly authorized, with a reconciliation replay plan? | Data owner + SRE |
| **G4 — Evidence preserved** | Has needed evidence been captured, or is loss authorized and audited? | Forensics/Evidence Lead |
| **G5 — Observability restored** | Are audits/metrics/logs/alerts fresh, properly scoped, and delivering notifications? | Observability + Security |
| **G6 — User outcome** | Do synthetics/SLIs and critical journeys meet acceptance criteria? | Service owner/SRE |
| **G7 — Residual impact** | Are backlogs, pending items, corrupted data, and user actions resolved or owned? | Domain owner/Support |
| **G8 — Communications & obligations** | Are messages, relevant obligations, and policy decisions handled? | Comms/Privacy/Legal/IC |

A gate may be **waived/adjusted per policy** in emergencies or when out of scope, provided who accepted the risk and compensating monitoring are documented. Never unilaterally declare "clean" before Security IR evaluates G1/G2/G4.

### 18.1. Release-to-Production Checklist

```text
[ ] Security lead confirms containment scope is active and effective.
[ ] Target systems/artifacts/configs/identities have no unresolved trust gaps.
[ ] Plan and evidence exist for accurate/complete data recovery.
[ ] Required evidence is managed or exceptions approved.
[ ] Audits, SLIs, logs, synthetics, and paging paths work.
[ ] Small-scope test succeeds using safe test data.
[ ] Capacity/dependencies of the new pool meet requirements.
[ ] Pending/retry transactions have idempotency and reconciliation.
[ ] Rollback/fallback exists without reintroducing security risk.
[ ] Ops and Security report gate pass/fail status to IC.
[ ] IC authorizes traffic expansion per policy, recording timestamp and owner.
[ ] Post-cutover monitoring continues to detect recurrence.
```

Do not treat this checklist as standalone proof; every item requires **references and acceptance criteria**.

## 19. Dual-State Model in Incident Command

An incident may carry:

- **Security state:** suspected → contained → investigation ongoing → eradication verified → monitoring/closed.
- **Service state:** impacted → mitigating → recovering → restored → residual reconciliation.
- **Evidence state:** not assessed → preservation in progress → secured with limitations → available for investigation.

```mermaid
flowchart TD
    A[Security incident + service impact] --> B[Security: suspected]
    A --> C[Service: degraded]
    A --> D[Evidence: needs preservation]
    B --> E[Contained; scope still investigated]
    C --> F[Mitigation / clean recovery]
    D --> G[Evidence secured with provenance]
    E --> H[Security validation]
    F --> I[SLI/domain validation]
    G --> H
    H --> J[IC decision]
    I --> J
    J --> K[Recovery accepted or next actions owned]
```

Never apply a single `RESOLVED` label across all dimensions. If Security is contained yet the service remains down, customers still need updates and SRE retains ownership. If the service is healthy yet security risk remains unassessed, the incident may stay open or move to an owned dedicated case per policy.

### 19.1. Distinct Timestamps

| Milestone | Meaning |
| --- | --- |
| `security_contained_at` | Measures stopped activity within verified scope |
| `evidence_preserved_at` | Required evidence moved to protected storage per plan |
| `service_impact_ended_at` | User journeys stopped encountering new errors |
| `residual_cleared_at` | Pending transactions/bad data/backlogs resolved or handed off |
| `security_recovery_verified_at` | Checks on permissions, artifacts, integrity, telemetry, and recurrence risk passed |
| `incident_closed_at` | Administrative decision per policy once workstreams conclude |

Milestones can arrive **out of fixed order**. For instance, recovering service from a clean pool can finish before full investigation of old evidence.

## 20. Case Study A: Suspected Payment Worker With Waiting Customers

### 20.1. Hypothetical Background

A checkout system has an API returning HTTP 202, a queue, and workers processing payment callbacks. Runtime detection flags anomalous behavior on one worker simultaneously with requests to an out-of-inventory network destination. That worker holds 80 in-flight operations; deleting it immediately risks pending states or duplicate retries. All figures and timestamps below are **hypothetical for training**.

| UTC Milestone | Signal | Assessment Direction |
| --- | --- | --- |
| **09:00** | Checkout SLIs normal; 4 workers per inventory | Baseline |
| **09:04** | Runtime alert on worker W-3; compromise unconfirmed | Record source, evidence, and confidence |
| **09:06** | Out-of-baseline egress destination | Check valid change/vendor, ongoing risk |
| **09:08** | Queue lag rises; W-3 holds 80 in-flight operations | Parallel service and data risk |
| **09:10** | Security on-call and SRE ACK; IC opens bridge | Assign SIL, Ops Lead, Evidence Lead |
| **09:12** | SIL assesses ongoing activity risk | Weigh emergency containment without waiting for root cause |
| **09:14** | Evidence Lead notes volatile evidence; SRE details termination impact | Decision checkpoint |
| **09:16** | IC/SIL/Ops approve scoped measure per policy | Record owner, side effects, and potentially lost evidence |
| **09:20** | Worker W-3 stops accepting new jobs and risky paths are controlled per approved measure | Verify behavior, not just rule status |
| **09:24** | New worker pool launched from trusted artifacts, checked identities/secrets | Recovery begins per gates |
| **09:31** | Synthetic checkout passes, fresh SLIs improve; pending items remain | Residual impact not yet closed |
| **09:46** | Reconciliation of 80 operations ensures no double charges | Meets key correctness criterion |
| **10:15** | Audit confirms no recurrence in scope; evidence stored | Containment/visibility verified; investigation continues |
| **Later** | Security finishes assessing accounts, nodes, and related data access | Separate security recovery decision |

### 20.2. Three Options That Must Be Compared

**Option 1 — Delete pod/worker immediately, redeploy.** Spins up new workers fast, yet risks losing state, breaking in-flight handling, and failing to cut risky credentials/access paths. Only appropriate when policy and risk accept it, never as a knee-jerk reflex.

**Option 2 — Keep running indefinitely to capture all evidence.** Helpful for forensics, yet dangerous if harmful activity is active; users continue experiencing impact and data remains exposed to reads/edits.

**Option 3 — Scoped containment and parallel recovery.** Security lead assesses risk, Evidence Lead identifies feasible captures, Ops Lead reviews state/idempotency, IC logs decisions and monitors. Shift traffic to a **verified** pool rather than merely a "live" pool; reconcile transactions.

Option 3 is often a useful **joint decision model**, though no fixed rule applies to every case. When ongoing risk is severe, stronger immediate action may be necessary; document why.

### 20.3. Calculating Impact and Residual Risk

Suppose over 10 minutes there are 2,000 valid checkouts, and 50 operations breach the 2-minute deadline. The failed-timeliness ratio:

\[
\frac{50}{2000}\times100\% = 2.5\%
\]

This is **service impact** in the measured cohort, not proof of unauthorized data access rate. Even when metrics drop back down, the 80 operations W-3 once held must still be reconciled by business ID; never assume "80 failures" or "80 double charges" without verification.

### 20.4. Post-Incident Review Questions

- Why did or didn't SRE have a runbook to preserve state before recreate?
- Were shared accounts/credentials preventing narrower containment?
- Did synthetics verify final state or only API 202?
- Were audits/logs outside the suspected failure domain?
- Were an evidence manifest and risk acceptance logged for uncaptured data?
- Did traffic-shifting workflows ensure idempotency/queue consistency?
- When did Security confirm risk contained versus when SRE confirmed user outcomes?
- Which criteria should be drilled in a safe environment?

## 21. Case Study B: Suspected Data Tampering Requiring Urgent Restore

### 21.1. Hypothetical Background

An order management system detects mismatches between domain control checksums and audit events; multiple status records were modified outside approved workflows. The business wants to restore the database from the latest snapshot to minimize downtime. Security IR suspects an admin identity altered data over the past few hours, putting the newest backup inside the suspect window.

| Time | Facts | Coordinated Action |
| --- | --- | --- |
| **13:00** | Domain integrity check reports inconsistent data | Log business scope; do not bulk-fix manually |
| **13:05** | SRE sees rising API errors and proposes restoring 12:55 snapshot | Log proposal, evaluate recovery point |
| **13:08** | Security audit reveals unexplained IAM change at 12:20 | Bracket suspect window; triage needed |
| **13:12** | Data owner confirms valid records created after 12:20 | Full restore risks losing real transactions |
| **13:15** | IC, SIL, DB/Data Lead, and Evidence Lead hold decision call | Prevent conflicting restore/contain commands |
| **13:22** | Approve preserving source/backup metadata and scoping suspect privilege restriction | Control risk without wiping evidence |
| **13:30** | Test snapshot in approved isolated environment and check domain invariants | Do not blindly trust snapshot checksum |
| **13:45** | Team identifies clean restore point and valid event source for replay | Plan for integrity + RPO/impact |
| **14:10** | Controlled restore, verifying reads/writes and authorization | Test actual restored product |
| **14:30** | Reconcile orders created after snapshot timestamp | Ensure no missing/duplicated valid records |
| **15:00** | Service SLIs and correctness pass; Security still scoping accounts | Maintain two separate state tracks |

### 21.2. Why Is the "Latest Snapshot" Not Automatically Best?

- It may contain the tampered data itself.
- Overwriting on restore can wipe audits and states needed for investigation.
- It can discard valid transactions after the restore point.
- It can reapply untrusted permissions, configs, or artifacts.
- `SELECT 1` or HTTP 200 tests do not prove domain state is accurate.

A sound plan pairs **backup trust + source-of-truth reconciliation + reopening gates**, aligned across Security, Ops, data owners, and the IC per decision authority.

### 21.3. Documenting Uncertainty

Do not state "malware modified the data" solely from a checksum mismatch; it could be a migration or bug. Record:

- **Observed:** integrity checks failing on specific cohort; IAM event lacking matching approval.
- **Suspected:** data may have been modified without authorization within a window.
- **Unknown:** actor, origin, record count, whether backups are affected.
- **Immediate priority:** protect access, preserve evidence, and avoid restores that destroy valid data.
- **Recovery proof:** verified source of truth and domain invariants, trusted permissions and monitoring.

## 22. Edge Case: When Partial Evidence Loss Must Be Accepted

Every goal cannot be maximized simultaneously. A critical system may face ongoing dangerous activity where **waiting to collect evidence increases harm**. A responsible decision may prioritize immediate containment even though some volatile evidence goes uncaptured.

Minimum requirements:

1. Credible trigger and documented severity/risk.
2. Authorized person activates the emergency playbook.
3. Log decision and execution time, as feasible in live conditions.
4. Preserve sources that **do not cause dangerous delay** (e.g., existing independent audits).
5. Post-containment, review which sources were lost and which investigative questions cannot be concluded.
6. Never fill blind spots with speculation presented as fact.
7. Maintain recovery plans and recurrence monitoring.

A blameless postmortem must not label a containment call "wrong" just because the alert later proved false positive. Judge against **information, time, and authority** at the moment of decision.

## 23. Communications: Do Not Conflate Recovery With Security Closure

### 23.1. Internal Update Template

```text
Incident ID: SEC-... / INC-...
Time: [UTC]
Current states:
- Security: [suspected / contained / investigation ongoing / verified]
- Service: [degraded / mitigating / restored]
- Evidence: [preservation in progress / secured / limitations]

Verified:
- [Specific behaviors/impacts, sources, scope]
- [Actions taken, approver, impact]

Unverified:
- [Was data accessed/extracted?]
- [Other credentials or regions involved?]

Accepted trade-offs:
- [E.g., containment may delay one batch]
- [Uncaptured evidence and rationale]

Next:
- Security owner: [action, deadline]
- Ops/Data owner: [reconciliation/SLI, deadline]
- IC: [decisions + update cadence]

Next update: [time with timezone]
```

### 23.2. Customer Message Template During Concurrent Outage

```text
We are addressing an issue affecting the ability of some users
to [perform confirmed function].

Operations and information security teams are coordinating
appropriate protective measures and verifying transaction states.
Partial functionality has been restored, while we continue
verifying completeness of pending outcomes.

We will share updated impact scope and guidance through official
channels at [time, timezone].
```

The template **neither declares a data leak** nor denies risk before verification. Communications coordinates with Security/Privacy/Legal per policy and applicable regulations; never use "service restored" as confirmation that security investigation is closed.

### 23.3. Evidence Sharing Limits

Incident channels may span many groups. Share only **aggregated events and access-controlled references**; never paste memory dumps, tokens, user data, internal secrets, or copies of sensitive data into broad chats/tickets. If primary communication channels are suspected compromised, use verified out-of-band backups.

## 24. Computing Useful Metrics

### 24.1. Distinguishing Delays

| Metric | Suggested Span | Meaning |
| --- | --- | --- |
| **Time to detect** | `impact_or_activity_start → detected_at` | Detection capability; start time may be uncertain |
| **Time to security escalation** | `detected_at → security_oncall_ack` | Security coordination path |
| **Time to containment** | `detected_at → security_contained_at` | Speed of curbing risky behavior |
| **Time to service mitigation** | `detected_at → first_effective_mitigation` | Speed of improving user impact |
| **Time to evidence secured** | `detected_at → evidence_preserved_at` | Ability to retain useful investigative data |
| **Time to service restored** | `service_impact_start → service_impact_end` | Service disruption duration |
| **Time to residual cleared** | `service_impact_end → residual_cleared_at` | Time to clear lingering impacts |

When computing averages, define the sample set and **unknowns**. Never treat estimated timestamps as second-level precision to evaluate individuals.

### 24.2. Measuring Decision Quality, Not Just Speed

- **Containment effectiveness:** does suspect activity continue across sufficiently independent sources?
- **Evidence preservation coverage:** were sources needed for primary investigative questions retained?
- **Recovery integrity:** are transactions/data/permissions accurate post-recovery?
- **Containment-induced availability impact:** how much extra disruption did security measures cause, and were safer options available?
- **Residual work ownership:** do pending items have assigned owners and deadlines?
- **Repeat compromise risk:** were root control gaps addressed and verified?
- **Drill readiness:** can teams reach each other, approve, and execute per process?

Avoid setting a "lowest recovery time" KPI that pressures teams into restarting/wiping resources before security review.

## 25. Exercise: Deciding Among Three Conflicting Options

### 25.1. Prompt

An invoicing service runs on one legacy VM and two new workers. At 15:00 UTC:

- Security IR receives an EDR alert on the legacy VM, suspecting out-of-policy activity.
- The VM is processing 300 invoices not yet finalized; retries are not always idempotent.
- Cloud audit logs an unapproved IAM privilege change starting at 14:45.
- Uptime dashboards stay green; SLI `invoice_published_on_time` drops due to pending jobs.
- Forensics wants to capture appropriate memory/volatile state, yet data continues mutating.
- The business owner has an invoice issuance deadline at 15:30.
- Three options are proposed: **A)** terminate the VM immediately; **B)** leave it untouched until full forensic evidence is captured; **C)** coordinate scoped containment, suitable preservation, and stand up a clean pool to continue jobs with reconciliation.

**Tasks:**

1. Write the distinct **goals** of Security, Operations, Forensics, and the business owner.
2. List at least five questions to evaluate risk before deciding.
3. Select a conditional order of action, specifying when A or B would still make sense.
4. Draft a decision log with approvers, owners, timestamps, evidence, and rollback.
5. Identify evidence sources to preserve, including IAM and business events.
6. Write recovery gates so invoices are neither missing nor double-issued.
7. State how to communicate if the service deadline slips without proof of exposed data.
8. Select three post-incident action items and one safe drill scenario.

### 25.2. Suggested Solutions

**Question 1:** Security needs to stop harmful activity and privilege escalation; Ops needs to maintain service, SLIs, and consistent state; Forensics needs verifiable evidence preserved; the business owner needs accurate/complete invoices issued and customer explanation if delayed. IC aligns priorities and authority.

**Question 2:** Is the activity ongoing? What scope does the IAM role hold? Which commit stage are the 300 invoices in? Do independent idempotency keys/ledgers exist? What volatile evidence sits on the VM? Is a trusted clean pool ready? Are EDR/logs complete with accurate timestamps? Can access scope be restricted instead of terminating? If we wait 5 more minutes, what is the potential harm?

**Question 3:** C is the balanced model if time and risk controls allow; however, if severe destructive/data-reading harm is active with no effective narrow block, A may take priority under emergency playbooks. B only fits if ongoing risk is already contained or assessed sufficiently low, with a bounded owner-tracked wait window. No single option fits all incidents.

**Question 4:** Log decision ID, observed facts, threat status, option chosen, scope, volatile evidence at risk, side effects, approvers (SIL/IC/Ops per policy), executor, UTC timestamp, success conditions, safe rollback/fallback, and next verification step.

**Question 5:** Cloud/IAM audits, EDR/runtime detections, source/destination metadata, config/image digests, service logs, job checkpoints/ledgers, queue offsets, invoice statuses, change approvals, and the evidence manifest in a restricted vault. Specific collection is directed by Security/Forensics.

**Question 6:** Clean worker pool with valid artifacts/credentials; complete non-duplicate job inputs; pending invoices reconciled by ID; synthetic publish and domain SLIs passing; fresh audits; verified security containment; residual impacts owned. Never rely solely on "empty queue."

**Question 7:** Notifications may state the incident delayed issuance of some invoices, remediation steps underway, and verified update times. Neither announce nor deny a data breach until concluded by Security/Privacy/Legal.

**Question 8:** Split service accounts per workload, enforce invoice idempotency and checkpointing, test evidence-preserving isolation/recovery; drill an EDR alert colliding with batch deadlines alongside missing regional audits.

### 25.3. Advanced Exercise: Comparing RTO Against Security Gates

Suppose business continuity requires a 45-minute RTO, yet after 40 minutes artifact cleanliness remains unverified. Learners must identify **who is authorized to accept breaching RTO**, how to update leadership/customers, and why an insufficiently trusted artifact must never be pushed to production just to hit a metric.

Guidance: IC must flag the missed target, Security/Release owners provide evidence criteria and controlled recovery options, and the business owner assesses impact. Exceeding or waiving requirements must follow organizational risk-acceptance governance with bounds and compensating monitoring. Never use a "deadline" to unilaterally skip non-waivable controls.

## 26. Runbook: Distinguishing Recovery from Isolation and Evidence Preservation

```text
TRIGGER
- Production-related runtime/EDR/IAM/CI/data integrity signal.
- Need to restart/redeploy/restore/failover during suspected security incident.
- Planned containment may cause customer impact, state loss, or log loss.
- Monitoring/audits degrading right when verification is required.

INTAKE
1. Log signal, source, UTC event/received/detected times, affected assets.
2. Separate observed, suspected, confirmed, unknown; record CIA risk.
3. Page Security IR + Ops Lead; activate IC per policy.
4. Keep access-controlled evidence references; do not leak secrets/PII.

ASSESS
5. Is activity ongoing? What is the risk of delay?
6. Which evidence items risk loss on restart/delete/revoke?
7. Service state, in-flight jobs, queues, SLIs, deadlines, data correctness?
8. Which IAM/secret/artifact changes need verification?
9. Source of truth, backup trust, RTO/RPO, and recovery targets?
10. Do logs/alerts/audits retain presence/freshness/completeness?

DECIDE
11. Security/Forensics assess preservation and containment options.
12. Ops/Data assess blast radius, idempotency, failover, and recovery.
13. IC sets authority, scope, priorities, owners, and update cadence.
14. If urgent threat: contain per playbook, record evidence impact.
15. If safe window exists: preserve required evidence via approved methods.

EXECUTE
16. Execute containment with clear scope and approver.
17. Do not purge queues/DBs/logs or rebuild on untrusted sources.
18. Stand up trusted environment/credentials/artifacts per recovery plan.
19. Record timestamps, executor, changes, outcomes, and rollback conditions.

VERIFY
20. Security: no harmful activity in scope, permissions and audits right.
21. Evidence: manifest, integrity, chain of custody, and gaps recorded.
22. Ops: SLIs/synthetics/domain outcomes and capacity meet requirements.
23. Data: pending/backfill reconciled, correctness verified, no duplicates/gaps.
24. Communication: verified status and approved updates issued.

CLOSE / TRANSITION
25. Log contained_at, evidence_preserved_at, impact_ended_at separately.
26. Residuals owned; IC/SIL/Ops sign off gates per policy.
27. Blameless postmortem, update runbooks, and run drills.
```

## 27. Pre-Incident Readiness Checklist

- [ ] Containment, evidence preservation, eradication, and recovery defined distinctly, never used interchangeably.
- [ ] Contacts/backups exist for security on-call, Incident Commander, and Ops Lead.
- [ ] Decision authority assigned for revoke/rotate, isolation, termination, rollback, failover, restore, and disclosures.
- [ ] RACI and fast conflict-resolution mechanism exist between Security and SRE.
- [ ] Inventory covers critical credentials, service accounts, dependencies, backups, CI, and data stores.
- [ ] Expected telemetry/audit source model exists; dashboards never treat no-data as safe.
- [ ] Protected evidence vault, retention/chain of custody, and incident reference practices exist.
- [ ] Policy protects PII/secrets in chat, tickets, logs, and analysis artifacts.
- [ ] Distinct runbooks exist for stateful runtime/VMs/containers versus stateless services.
- [ ] Pre-check workflow exists before restarting/deleting pods or terminating suspect VMs.
- [ ] Emergency containment authority exists when ongoing risks allow no dangerous delay.
- [ ] Trusted artifact/provenance build/deploy path exists if CI/CD is suspect.
- [ ] Recovery plans do not blindly reuse suspect credentials or permissions.
- [ ] Databases/queues/ledgers have reconciliation, idempotency, and cutoff-based replay rules.
- [ ] Backups are restore-tested and integrity-verified, not just "backup job succeeded."
- [ ] Recovery gates cover security, trust, evidence, data, telemetry, SLIs, and residuals.
- [ ] Append-only timeline, decision log, and separate containment/recovery milestones are supported.
- [ ] Fallback comms exist if SSO/chat/IdP falls inside suspect scope.
- [ ] Privacy/legal/comms/data owners know when to join and who approves messaging.
- [ ] Drilled scenarios where containment causes outages and fast recovery destroys evidence.
- [ ] Blameless postmortems evaluate decisions using information available at the time.
- [ ] Action items carry owners, deadlines, acceptance proof, and real tests.

## 28. Key Takeaways

**Service recovery, isolating harmful behavior, and preserving evidence are three distinct goals that often run in parallel and sometimes collide.** Restarting, redeploying, or restoring may turn SLIs green again without proving the system is trusted or data is accurate; conversely, preserving a scene too long can allow harmful behavior to continue. Assess **risk urgency, volatile evidence at stake, business state, reversibility, and decision authority** before acting. The Incident Commander aligns one shared objective; Security IR sets containment and investigative requirements within its authority; SRE and data owners determine safe user recovery paths. Accept recovery only when **execution paths, permissions, and data are trusted, evidence is governed, telemetry works, user journeys pass, and residuals have owners**. Record every trade-off clearly so blameless postmortems and drills sharpen response capability.
