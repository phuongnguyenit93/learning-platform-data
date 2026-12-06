# Triggering Coordination Between Operations and Security Incident Response

> **Chapter:** Security Incidents  
> **Module:** `DEVOPS_INCIDENT_MANAGEMENT`  
> **Focus:** Establish an actionable coordination mechanism between **on-call/SRE/DevOps** and **Security Incident Response (Security IR/SOC)** as soon as a security risk emerges. This lesson covers detection, escalation, decision authority, Incident Command, evidence preservation, and containment through recovery validation, communications, blameless postmortems, and drills.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Recognize **when an operational alert must trigger the security track**, even while user-facing SLIs/SLOs remain green; and when a security alert requires immediate support from operations.
2. Design **triggers**, 24/7 contact routes, response deadlines, and fallback escalation when no one acknowledges.
3. Clearly assign roles across **Incident Commander (IC)**, **Security Incident Lead (SIL)**, SRE/service owner, cloud/IAM owner, forensics, data owner, privacy/legal, communications, and support; prevent two commanders from issuing conflicting orders.
4. Record initial events, confidence levels, impact scope, data classifications, **detection time**, evidence, and decisions in an auditable timeline.
5. Build a **decision-authority matrix** for isolating workloads, revoking credentials, throttling traffic, pausing CI/CD, snapshotting, rolling back, recovering, and publishing disclosures.
6. Balance **stopping security risk** against **maintaining/recovering service**, without accidentally destroying evidence or causing new business consequences.
7. Organize two parallel workstreams—security investigation/containment and reliability mitigation/recovery—with synchronized decisions.
8. Distinguish between **observed**, **suspected**, **verified**, and **unknown** when communicating internally or to customers and partners.
9. Confirm incident closure with evidence from both security and operations; conduct blameless postmortems, owner-assigned action items, and cross-team drills.

## 2. Why Must Both Teams Be Triggered Early?

An SRE team might spot rising outbound traffic, modified cloud permissions, or a CI pipeline using credentials outside expected runtimes. Security IR has the expertise to assess identity abuse, data scope, evidence preservation, and containment. However, Security IR may **lack full visibility into service architecture**, dependencies, transaction state, feature flags, or the blast radius of revoking a service account.

Conversely, Security IR receives a privileged login alert and wants to isolate a workload. SRE knows that workload processes asynchronous payments: killing it abruptly could leave transactions hanging, trigger duplicate retries, or break the recovery path. Without cross-team coordination, a well-intentioned security action can trigger a reliability outage or data loss.

**The goal of coordination is not to wait until you know the exact attacker or root cause before acting.** The goal is organizing a fast enough response with transparent authority and continuous evaluation of every decision's consequences.

### 2.1. Two Goals That Must Be Protected Simultaneously

| Goal | Core Question | Example Evidence |
| --- | --- | --- |
| **Security** | Who can access/modify what, is the activity ongoing, and is there lateral spread risk? | IdP/IAM audits, EDR, CI provenance, access logs, sensitive data |
| **Reliability** | Can users complete critical journeys, does the service have capacity, and is data accurate and fresh? | SLIs/SLOs, synthetics, RUM, queues, ledgers, deployment status |
| **Evidence integrity** | Does investigative data have provenance, timestamps, access controls, and chain-of-custody history? | Audit logs, snapshots, checksums per playbook, chain of custody |
| **Business impact** | Is there financial loss, double billing, unauthorized visibility, partner disruption, or special obligations? | Domain events, reconciliation, data classification, support/legal input |
| **Recoverability** | Can the service return to a trusted state without reusing suspected credentials/artifacts? | Trusted builds, approved configs, permission checks, backup/restore verification |

A green dashboard only proves what the dashboard **actually measures**. Security can degrade while HTTP 200 and p95 latency look completely normal.

## 3. Distinguishing Security Event, Suspicion, and Security Incident

Not every SIEM alert, failed login, or IaC drift is a confirmed incident. Yet risk levels may require action before verification finishes.

| Status | Example | Appropriate Response |
| --- | --- | --- |
| **Event** | Creating a token, updating a policy, exec into a pod | Store audit log; classify per contract/policy |
| **Anomaly** | Token used from unfamiliar environment, spike in object reads | Enrich with context, owner, and independent checks |
| **Security incident candidate** | Privileged IAM created outside approval alongside sensitive data activity | Page security on-call, preserve evidence, prepare containment |
| **Confirmed security incident** | Verified unauthorized activity or violation of confidentiality/integrity/availability | Execute Security IR plan, assess impact and obligations |
| **Benign authorized activity** | Approved maintenance with valid principal and scope | Close candidate with evidence; tune detection if noisy |
| **Unknown/visibility degraded** | Audit logs drop during suspicion, insufficient verification sources | Do not conclude safe; establish out-of-band sources and escalate by risk |

Organizations should define statuses and confirmation authority in internal policy. **"Suspected" does not mean "do nothing."** Narrowing permissions or pausing high-risk changes can be reasonable precautions if approved and impact-controlled.

## 4. When to Trigger SRE–Security IR Coordination?

Activation should be driven by **risk type and required skills/decision authority**, not alert volume alone.

### 4.1. Triggers Requiring Immediate or Urgent Escalation

| Initial Signal | Why Coordination Is Needed | Who Must Be Invited |
| --- | --- | --- |
| High-privilege production credential suspected exposed or abused | Privilege escalation risk; revoking the key may stop services | Security IR, IAM/cloud owner, service owner |
| IAM role/trust policy changed outside change approval | Access rights changed even if SLOs stay green | Security IR, cloud/platform, change owner |
| Confirmed cross-tenant data access | Confidentiality/integrity risk and related obligations | Security IR, app/data owner, privacy/legal per policy |
| Audit/EDR disabled, altered, or suddenly missing during suspicion | System is blind during a critical window | Security IR, observability owner, platform |
| Runtime detection involving production workloads | Isolating hosts/pods can destroy state and evidence | Security IR/forensics, Kubernetes/SRE owner |
| CI/CD workflow/artifact mismatching approved source | Supply-chain risk; rollback/stop rollout needs assessment | Security IR, release/CI owner, service owner |
| Signs of data destruction or ransomware | Requires fast containment and clean recovery plan | Security IR, SRE, database/backup, IC |
| DDoS or traffic abuse causing an outage | Protect availability while avoiding blocking legitimate users | Network/security, SRE, support, IC |
| Partner warns of exposed integration account/token | Needs usage reconciliation, rotation, and integration outage handling | Security IR, partner liaison, integration owner |
| Security control disabled during deployment | Could be authorized change or severe blind spot | Security IR, deploy/change owner, observability |

In practice, on-call responders may **page Security IR before knowing full scope**. For instance, signals of unauthorized customer data reads deserve immediate verification without waiting for SLI error rates to breach thresholds.

### 4.2. Reverse Trigger: Security IR Calling Operations

Security IR should convene operations whenever decisions could impact:

- Services with specific SLOs or recovery commitments.
- Shared credentials, secrets, DNS, certificates, IAM, networking, databases, or message brokers.
- CI/CD, artifacts, images, IaC, and release control planes.
- Transactional data, idempotency, queues, backups, and recovery.
- Host/container isolation, traffic shifting, rollbacks, or restarts.
- Logging/monitoring needed to preserve evidence and detect recurrence.

**Never let one team unilaterally execute high-risk production changes merely under a "security" or "operations" label.** Processes must define emergency exceptions, approval authority, and accountability.

## 5. Defining Severity: Two Perspectives, One Coordination Decision

Security and reliability may evaluate severity along different axes:

| Dimension | Security IR Concern | Operations Concern |
| --- | --- | --- |
| **Confidentiality** | Was sensitive data accessed outside authorization? | Is the API returning data to the wrong caller? |
| **Integrity** | Were configs, artifacts, transactions, or logs altered without authorization? | Is data accurate/complete and recoverable? |
| **Availability** | Is there sabotage, ransomware, or abuse causing denial of service? | SLIs/SLOs, capacity, backlog, and downtime |
| **Scope** | Privilege level, system count, tenants, datasets, and exposure duration | Users, regions, features, failed transaction ratio |
| **Time sensitivity** | Ongoing activity, lateral spread potential, active credentials | Business deadlines, degradation rate, time to mitigate |
| **Reversibility** | Leaked data is hard to recall; integrity can be hard to verify | Replay/rollback risks lost or duplicate transactions |
| **Observability** | Are audits complete enough to determine scope? | Are SLIs, synthetics, monitoring, and paging trustworthy? |

An **unauthorized data read** can be a critical security incident even if nobody reports an outage. Conversely, a DDoS wave may require prioritizing availability recovery alongside security coordination to filter malicious traffic.

**Approach:** IC and Security Incident Lead align on coordination/priority level per **organizational policy**, keeping both security severity and customer-impact severity clear if the organization uses two scales. Never assign SEV solely because "there are 20 alerts" or "there are no 5xx errors."

## 6. Joint Incident Command Model

No single org chart fits every company; what is mandatory is a **clear coordination line** and **unambiguous specialist authority**.

### 6.1. Key Roles

| Role | Responsibilities and Scope |
| --- | --- |
| **Incident Commander (IC)** | Sets coordination goals, update cadence, priorities, owners, cross-team decisions, and closure criteria per policy |
| **Security Incident Lead (SIL)** | Leads security triage/IR, evaluates suspicion, scope, containment, evidence, and recurrence risk; approves security technical actions within authority |
| **Operations Lead / SRE on-call** | Protects services, SLIs/SLOs, dependencies, rollbacks, capacity, failover, and executes approved production changes |
| **Forensics/Evidence Lead** | Plans collection, evidence preservation, chain of custody, sensitive data handling, and investigative methods |
| **Cloud/IAM/Platform Owner** | Permissions, tokens, workload identity, networking, logging, Kubernetes, and platform changes |
| **Data/Domain Owner** | Data classification, source-of-truth identification, transaction reconciliation, and correctness/confidentiality impact |
| **Privacy/Legal/Compliance** | Assesses legal/contractual obligations, notifications, and evidence retention under applicable law |
| **Communications Lead** | Approved messaging, status updates, internal/external communications, and distribution channels |
| **Support/Partner Liaison** | Collects reports, guides users/partners, updates scope and residual consequences |
| **Scribe/Timeline Owner** | Records developments, evidence, decisions, owners, timestamps, and open unknowns |

In smaller organizations, one person may hold multiple roles. However, **decision authority and execution responsibility** must be explicit; one person trying to investigate while fielding all communication requests cannot sustain effectiveness during prolonged incidents.

### 6.2. IC and SIL Do Not Compete for Command

For example, the IC aligns on the objective: "stop unauthorized access, preserve accepted transactions, confirm data scope." The SIL defines evidence preservation requirements and identity-abuse containment within their authority; SRE analyzes safe implementation and operational impact; the data owner verifies pending transactions.

If an organization uses **unified command**, pre-defined rules must specify: who can halt transaction flows, who approves revoking secrets, who coordinates multi-incident overlap, and how disagreements are resolved in emergencies. Never allow two teams to send conflicting production commands to the same executor.

### 6.3. Coordination Workflow

```mermaid
flowchart TD
    A[Detection from SOC, SRE, support, partner, or domain outcome] --> B[Intake: time, source, scope, evidence]
    B --> C[Parallel security triage + operations triage]
    C --> D{Risk/impact requires incident?}
    D -- Yes --> E[IC activated, assigns SIL and Ops Lead]
    D -- Unclear --> F[Owner, independent check, re-evaluation checkpoint]
    F --> D
    E --> G[Security stream: preserve, scope, contain]
    E --> H[Operations stream: SLI, customer impact, continuity]
    G --> I[Decision checkpoint: risk, authority, consequences]
    H --> I
    I --> J[Execute approved measures and verify]
    J --> K[Security validation + service validation]
    K --> L{Ready to close or hand off residuals?}
    L -- No --> I
    L -- Yes --> M[Notify, close per policy, postmortem and drill]
```

## 7. RACI Matrix and Decision Authority

RACI reduces the question "who is working on this?" However, RACI does not replace formal **organizational delegation** for security, legal, and production changes.

| Task | IC | SIL/Security IR | SRE/Service owner | Forensics | Privacy/Legal | Comms |
| --- | --- | --- | --- | --- | --- | --- |
| Intake and create incident candidate | I | R | R | C | I | I |
| Classify security risk | C | **A/R** | C | C | C | I |
| Assess SLI impact and business consequences | C | C | **A/R** | I | C | I |
| Maintain single timeline/owners/cadence | **A** | C | C | C | I | R if acting as scribe |
| Evidence preservation plan | I | A | C | **R** | C | I |
| Select security containment measure | C | **A** per policy | R/C to assess & execute | C | C | I |
| Disruptive production changes | A for coordination | C/A for security aspects | **R/A** per change authority | C | C | I |
| Reconcile data/pending transactions | I | C | **R** with data owner | C | C | I |
| External notification content | C | C | C | I | A/C per obligation | **R** |
| Confirm security containment/eradication | I | **A/R** | C | C | C | I |
| Confirm service recovery | I | C | **A/R** | I | I | I |
| Decide phase transition/incident closure | **A** per policy | Concurs on security gates | Concurs on service gates | C | C | R for comms |

**R = Responsible; A = Accountable; C = Consulted; I = Informed.** Cells with multiple A's indicate *domain-specific authority*; establish final tie-breaking approval before an incident when decisions intersect. This table is a starter template, not permission to bypass change, privacy, or organizational approval processes.

### 7.1. Decision Authority by Action

| Action | Proposer/Assessor | Conditions to Align |
| --- | --- | --- |
| Lock or restrict suspected exposed credential | SIL + IAM owner | Privilege level, session scope, service dependencies, recovery plan |
| Isolate pod/VM/network segment | SIL/forensics + platform owner | Scene/evidence, blast radius, traffic, data impact |
| Pause release pipeline | SIL + release owner | Artifact tampering risk, impact on patch releases, rollback |
| Shift traffic or failover | SRE/Ops Lead | Is destination trusted/safe, capacity, data state, auth policy |
| Enable additional logging | Security + observability owner | Cost, retention, PII, risk of logs exposing secrets |
| Repair or restore data | Data owner + Ops + Security | Source of truth, integrity, idempotency, audit trail, user impact |
| Publicly disclose leak/incident | Comms + Privacy/Legal + Security per policy | Evidence threshold, messaging, obligations, and approver |
| End security containment | SIL | Proof activity stopped, credentials, permissions, remaining scope |
| Close overall incident | IC + relevant owners | Security and service recovery verified, residuals have owners |

For severe ongoing risks, playbooks may grant **emergency containment authority** without waiting for a full meeting. Actions must be executed by authorized personnel and record rationale, timestamp, and side effects.

## 8. Pre-Incident Readiness: What Must Be Prepared Before an Alert Fires

During suspected credential abuse, looking up the security on-call phone number or figuring out who can lock a cloud role is too late. A minimum readiness program includes:

1. **24/7 on-call directory:** security IR, SRE/service owners, cloud/IAM, data owners, and escalation paths on missed ACKs.
2. **Trigger tiers:** which signals must page security, which need owner triage, and criteria to escalate severity and invoke IC.
3. **Critical system inventory:** service/tenant/data classification, dependencies, credentials, and owners.
4. **Emergency execution authority:** who can modify IAM, revoke keys, isolate workloads, halt rollouts, and take snapshots per policy.
5. **Backup communication channels:** when chat/email/SSO is suspected compromised, how to verify identities and coordinate out-of-band.
6. **Protected evidence vault:** audit logs, cloud trails, SIEM, artifacts, snapshots, retention, read-only permissions, and access history.
7. **Contain/rollback runbooks:** side-effect assessments and evidence preservation rules, plus how to restore user journeys.
8. **Independent verification paths:** synthetics, domain outcomes, audit sources outside the primary failure domain.
9. **Communication templates:** internal status, executive briefs, support/partner notices, and message approval workflows.
10. **Regular drills:** scenarios forcing security and operations to make joint decisions under pressure.

### 8.1. Protect Coordination Tools Too

In a security incident, **chat, ticketing, paging, CI/CD, and IAM tools may fall inside the suspected compromise scope**. Never assume every chat message was sent by the named person. Fallback channels need verified contact lists, identity re-verification methods, and policies limiting sensitive evidence sharing.

## 9. Initial Phase: First 15 Minutes of Coordinated Startup

> The 15-minute frame is for practicing priority order. For ongoing harmful threats, playbook-authorized escalation and emergency actions do not wait out the clock.

| Practice Milestone | Key Tasks | Output |
| --- | --- | --- |
| **0–2 min** | Record source, time, scope, outcome, and initial responder | Incident candidate and raw evidence refs |
| **2–5 min** | Page security on-call and service owner; verify reachability | Assigned security and ops owners, or backup escalation |
| **5–8 min** | Check CIA risk, SLIs/SLOs, business impact, and audit health | Preliminary severity assessment and unknowns |
| **8–11 min** | IC/SIL align on goals, workstreams, responsibilities, and coordination channel | Verification plan, containment options, update cadence |
| **11–15 min** | Execute approved emergency measures if needed; preserve evidence, check impact | Decisions and outcomes logged; next steps have owners |

### 9.1. Minimum Intake

```text
Candidate / Incident ID: [SEC-... / INC-...]
Detected at (UTC): [time actionable signal reached intake path]
Initial source: [IdP / cloud audit / EDR / service log / user / partner]
Observed: [actual events and outcomes; no attacker/root cause claims]
Scope: [service, environment, account, principal class, data class]
Risk: [confidentiality / integrity / availability / unknown]
Evidence: [access-controlled IDs and paths; clock source]
Security owner: [role/team name]
Operations owner: [role/team name]
Decision authority: [IC/SIL/change owner per policy]
Actions taken: [who, when, scope, status]
Unknowns: [credential scope, data, logs, user impact]
Next verification: [task + owner + deadline]
Next update: [UTC/offset, channel]
```

Incomplete fields can be marked `unknown`. Never delay paging just because not every field is known.

### 9.2. What to Ask Immediately on the Incident Bridge?

- **SIL:** "What makes the suspicion credible? Is activity ongoing? What evidence must be preserved before changes?"
- **SRE/Ops:** "If we lock the credential or isolate the workload, what happens to users and async data? Is there a less destructive mitigation?"
- **Data owner:** "Which data is sensitive, where is the source of truth, and can reads/writes be reconciled?"
- **IC:** "Who decides in the next 5 minutes? What is known/unknown? When is the next update? Is there a fallback comms channel?"
- **Comms:** "What is verified enough to state externally? Who holds approval authority?"

## 10. Shared Timeline and Evidence Security Boundaries

An incident can generate thousands of logs, tickets, and hypotheses. The shared timeline only needs **meaningful events and decisions**, linked to access-controlled detailed evidence.

### 10.1. Timestamps That Must Be Kept Separate

| Milestone | Meaning |
| --- | --- |
| `suspected_activity_started_at` | Earliest proven/estimated time of suspicious behavior, reconstructible later |
| `initial_signal_observed_at` | When the measurement source observed the event |
| `signal_received_at` | When the ingestion system received the event/alert |
| `detected_at` | When the response path had an actionable signal per policy |
| `security_triage_ack_at` | Security on-call acknowledged receipt |
| `ops_ack_at` | Operations owner acknowledged receipt |
| `incident_declared_at` | IC or authorized person declared an incident |
| `containment_decided_at` | When the authorized person finalized the approach |
| `containment_executed_at` | When the measure was actually deployed |
| `security_activity_contained_at` | When risky behavior ceased within verified scope |
| `service_impact_ended_at` | When user-facing symptoms stopped |
| `residual_cleared_at` | When residual impact/data was resolved or assigned owners per policy |

Never overwrite `detected_at` to an earlier activity timestamp if older logs are uncovered later. Those two timestamps answer two different questions.

### 10.2. Keep Records Append-Only

```text
02:10Z OBSERVED — Cloud audit: CI principal created privileged credential.
         Evidence ref: restricted-audit-127.
02:12Z DETECTED — Security triage received correlation alert.
         Need to verify runner inventory and change approval.
02:14Z OPS_ACK — SRE received request to check credential dependencies.
02:17Z DECISION — SIL requested preparing restriction, holding revocation
         until dependent payment path is identified.
02:20Z SECURITY_EVIDENCE — Audit preserved per playbook.
02:22Z DECISION — SIL/IC/Ops approved pausing runner deployments.
02:25Z ACTION — Related runner/permissions controlled per scope.
02:30Z VERIFICATION — No new operations; logging remains active.
03:00Z RECONSTRUCTED — Partner logs indicate activity may have started at 02:06Z.
         Added estimate; did not rewrite detected_at=02:12Z.
```

Events above are training samples only. Real records require IDs/owners and access-controlled links to logs/approvals.

## 11. Evidence Preservation: Coordinate Before Altering the Scene

### 11.1. Why Should Operations Not Unilaterally "Clean Up"?

Routine operational actions like restarting, redeploying, terminating VMs, deleting pods, rotating secrets, purging logs, rebuilding images, or resetting databases can:

- Destroy volatile state, active sessions, and timing traces.
- Skew event ordering, making investigation harder to reconstruct.
- Delete data needed for reconciliation or break business workflows.
- Alter access permissions before capturing the current state.
- Eliminate the chance to determine scope and onset of suspicious behavior.

This does not ban all emergency changes: containment may be required immediately if harm is ongoing. **The crux is coordinating decisions and recording traces.**

### 11.2. Specific Responsibilities

| Security/Forensics | SRE/Platform |
| --- | --- |
| Identify evidence types to preserve and sensitivity levels | Provide resource maps, permissions, dependencies, and service state |
| Select collection methods aligned with policy | Execute snapshots/exports/audits under authority and guidance |
| Oversee chain of custody, integrity, and access | Ensure data goes to approved storage, never public channels |
| Assess whether containment actions destroy evidence | Outline impact of restart/rollback/isolate and less destructive options |
| Identify blind spots (missing logs, clock skew, compromised sources) | Check collectors, retention, service discovery, telemetry coverage |
| Record preservation decisions or accepted partial evidence loss | Record change ID, executor, timestamp, and post-change checks |

### 11.3. Minimum Chain of Custody

An evidence item requires **source**, collector/tool, timestamp, collection method, secure storage location, integrity checks where applicable, access rights, and transfer history. Specialized forensic techniques must be performed by trained personnel per playbook; this lesson does not ask learners to touch live devices.

**Information security warning:** never copy passwords, API tokens, private keys, customer data, or database dumps into shared chats, public tickets, or personal laptops for "temporary storage."

## 12. Containment Decisions: Protecting Users, Evidence, and Continuity

Containment is **limiting the ability of risky behavior to continue**, not removing the root cause or achieving full recovery.

### 12.1. Safe Options Matrix

| Option | Security Goal | Operational/Evidence Risk | Who Must Coordinate |
| --- | --- | --- | --- |
| Revoke or rotate suspected exposed access key | Cut credential usage capability | Service account using key; valid tokens/sessions; logging during rotation | SIL, IAM, service owner |
| Reduce role/trust policy permissions | Narrow blast radius | Backup, deployment, or recovery workflows may be blocked | SIL, cloud owner, SRE |
| Isolate endpoint/VM/workload | Limit access and lateral spread | Lost traffic, in-flight jobs; volatile evidence may change | SIL/forensics, platform, IC |
| Pause deploy/CI pipeline | Prevent releasing suspected tampered artifacts | Cannot ship hotfixes if entire pipeline is halted | SIL, release owner, SRE |
| Limit egress or data routes | Block suspected data exfiltration | Blocks partners, backups, and legitimate business flows | Network security, SRE, data owner |
| Block abuse per policy | Protect accounts/services | False positives locking out legitimate users | Security, identity, support |
| Shift traffic away from suspect region | Restore availability | Target region might share suspect credentials/artifacts | IC, SRE, SIL |
| Recover from trusted image/artifact | Remove untrusted components | Could destroy evidence or reuse exposed secrets | SRE, release owner, forensics, SIL |
| Enable controlled extra telemetry | Verify progression and scope | Logging overload, increased retention, sensitive data leaks | Security, observability, privacy |

### 12.2. Five Questions Before High-Risk Changes

1. **What must be stopped immediately?** Ongoing behavior or just an old indicator?
2. **What is the smallest effective scope?** One role, workload, network rule, tenant, provider, or entire environment?
3. **What is the execution impact?** Availability, state, pending transactions, data integrity, and continued investigation.
4. **What evidence must be captured/recorded first?** If immediate action is required, what evidence could be lost and how decisions are logged.
5. **How will success and safe rollback be verified?** Audit logs active, permissions right, user SLIs met, no recurrence risk.

### 12.3. Do Not Automate Destructive Workflows Blindly

Automation like "unfamiliar IP detected → delete pod and rotate all secrets" can cause major outages, fail to block credentials issued elsewhere, and destroy evidence. Production-impacting controls require **scope guards, policy approval, action auditing, kill switches, and consequence checks**. Some controls may auto-block immediately if pre-approved and thoroughly tested; never make that the default for all suspicions.

## 13. Rollback, Failover, and Rebuild When Systems Are Untrusted

Routine reliability recovery may rely on rolling back to a prior version. In security incidents, the prior version might also be suspect, or permissions and data may have been modified.

### 13.1. Preconditions Before Using an Artifact for Recovery

- Digest/signature/provenance matches an approved build.
- Release pipeline and artifact registry are not suspected compromised within the verified scope.
- Config/IaC and secrets are independently checked.
- Roles/service accounts have **least-privilege permissions** and related sessions are controlled.
- Data to be read has integrity; backups do not accidentally contain malicious configuration.
- Deployment has both **security and business health checks**, not just pod `Ready`.
- Plans exist for traffic restoration, blast-radius limits, and recurrence monitoring.

### 13.2. Differences Between Containment, Eradication, and Recovery

| Phase | Goal | Reference Criteria |
| --- | --- | --- |
| **Containment** | Stop ongoing risky behavior | Credentials/access paths controlled; audits confirm no new activity in scope |
| **Eradication** | Remove incident mechanisms and related persistence | Root cause/control gaps addressed per IR findings; environment/artifacts trusted |
| **Recovery** | Return service/data to safe operating state | SLIs, synthetics, correctness, permissions, audits, and residuals meet criteria |
| **Post-recovery monitoring** | Detect recurrence or unresolved blind spots | Sufficient log sources, active alerts, assigned monitoring owners |

Never equate "revoked the key" with "all investigation complete." Other sessions or credentials may still exist; verify within the scope set by the security lead.

## 14. Observability Systems May Be Within Incident Scope

If a cloud or CI account is suspected abused, logs, dashboards, monitoring accounts, and notification tools **may also be affected**. Evaluate the trustworthiness of each source.

### 14.1. Blind Spots to Investigate

- Audit logging disabled, retention changed, or sources missing from inventory.
- Collectors/remote write stopped sending; queries return no samples.
- Clock skew or delayed event ingestion distorting timelines.
- SIEM rules disabled/silenced; notifications not reaching security on-call.
- Endpoint agents/EDRs missing heartbeats.
- Metrics still updating, yet measuring only HTTP status rather than **proper authorization**.
- One cloud region/account stops sending logs while others appear normal.

### 14.2. Out-of-Band Verification Paths

Use audits stored in a more isolated account/permission boundary, IdP data, domain events, backup catalogs, E2E synthetics, RUM, or support/partner reports as applicable. No source is infallible: evaluate **failure domains, access controls, source timestamps, and coverage**.

If a critical source is missing, record `visibility_degraded` or `unknown`. Never treat "no security alerts" as proof an incident is over when rules or collectors are unverified.

## 15. Coordinating Two Parallel Workstreams

A combined incident should split tasks by **goal and owner**, while keeping one shared timeline and decision mechanism.

| Security Workstream | Operations Workstream |
| --- | --- |
| Identify principals, permissions, signs of abuse, and evidence sources | Identify affected services/dependencies and customer journeys |
| Investigate scope across accounts, datasets, artifacts, credentials | Track SLIs/SLOs, error budgets, queues, RUM, and synthetics |
| Preserve evidence and chain of custody | Prepare state-aware rollback/failover/traffic controls |
| Propose containment and forensics needs | Check side effects on data, availability, and consistency |
| Confirm risk is controlled; monitor for recurrence | Confirm restored journeys, backlogs, and correctness |
| Coordinate privacy/legal if sensitive data is involved | Coordinate support/partners on symptoms and workarounds |
| Define security clearance criteria | Define service recovery criteria |

### 15.1. Mandatory Synchronization Checkpoints

Hold checkpoints prior to:

1. **Credential/permission changes** affecting multiple services.
2. **Isolating/restarting/terminating** resources needed for forensic evidence.
3. **Shifting traffic/failing over** to regions or artifacts not yet security-assessed.
4. **Backfills/replays** that could impact financial transactions or sensitive data.
5. **External disclosures** when new scope or risk is uncovered.
6. **Closing the incident** while one workstream has not confirmed recovery.

Teams may investigate independently between checkpoints; routine log reading should never block on a full bridge meeting.

## 16. Handoffs and Shift-Change Updates

Incidents can span multiple on-call shifts. A good handoff states not only "what we did" but also **what we still do not know and which decisions remain in effect**.

### 16.1. Concise Handoff Template

```text
INCIDENT: [SEC/INC ID]  |  STATE: [suspected / confirmed / contained]
IC: [role + contact]   |  SIL: [role + contact]
OPS LEAD: [role + contact]  |  NEXT UPDATE: [UTC]

KNOWN:
- [Observed security events and sources]
- [Verified user/data impact]
- [Identified resource/identity scope]

UNKNOWN:
- [Other credentials/sessions, data read, audit coverage, root cause]

DECISIONS IN EFFECT:
- [Active containment, owner, scope, and expiry]
- [Paused rollouts/failovers/silences, reopen conditions]

EVIDENCE:
- [Access-controlled references; timeline and chain-of-custody ID]

OPERATIONS:
- [SLIs/synthetics, pending jobs, data correctness, capacity]
SECURITY:
- [Permissions/credentials, audit sources, new activity signs]

NEXT ACTIONS:
- [1] Owner + deadline + success criteria
- [2] Owner + deadline + success criteria

ESCALATION:
- [Severity change triggers, backup incident bridge, approver]
```

### 16.2. Do Not Pass State Only Through Chat Messages

Update the official incident system or timeline using access-controlled evidence links. When new responders join the bridge, they can read active decisions instead of guessing from hundreds of chat messages.

## 17. Secure Coordination Channels and Preventing Spoofed Directives

Security incidents can involve SSO, email, chat apps, or user accounts. Someone with access in the messaging system could send fake messages, ask to turn off logging, share credentials, or trigger destructive changes.

### 17.1. Minimum Rules

- Designate the **coordination channel**, **restricted evidence channel**, and **out-of-band fallback channel** before an incident.
- Verify identity and authority of anyone requesting sensitive operations per process, especially across unfamiliar channels.
- Never paste credentials, tokens, private keys, data dumps, or PII-heavy logs into incident chat.
- Use clear incident IDs, change IDs, evidence references, and approvers.
- Control channel membership, log who joined, and know when to remove non-essential participants.
- If internal tools are suspected compromised, switch to the pre-approved authenticated fallback channel.
- Record out-of-band call decisions into the secure timeline whenever possible.

### 17.2. Protecting "Break-Glass" Operations

Emergency access may be needed if primary SSO/IAM fails or is suspected abused. Require:

1. Minimal permissions sufficient for the specific operation.
2. Authentication of authorized personnel via a trusted channel.
3. Usage and access-duration auditing.
4. Explicit expiration and revocation upon completion.
5. Verification that it does not share suspected compromised credentials.
6. Preservation of evidence and actual changes made.

Never use shared, unaudited accounts to "move fast," as that makes investigation and recovery harder to verify.

## 18. Communications Among Security IR, SRE, Leadership, and Customers

The crucial distinction is **confidence level**. "Tool detected anomalous behavior" differs from "confirmed unauthorized access" and differs from "confirmed data disclosure."

### 18.1. Internal Update Template

```text
Incident ID: SEC-...
Detected at: [UTC] via [source and reference]

OBSERVED
- [Principal/resource/action/outcome per audit]
- [Related service or data class]
- [Current SLIs and telemetry gaps]

VERIFYING
- [Change validity, credential provenance, data scope]
- [Whether security impact is confirmed]

DECIDED
- [Scoped containment, approver, and executor]
- [Service and evidence protection measures]

RISKS / LIMITATIONS
- [Unreconciled data, missing logs, clock skew, side effects]

OWNERS
- IC: [...]  SIL: [...]  Ops: [...]  Data: [...]  Comms: [...]

Next update: [time + timezone].
```

### 18.2. Customer-Facing Message Template (Only After Approval)

```text
We are investigating a security issue that may affect
[verified feature/scope]. We have implemented appropriate scoped
controls and are coordinating with specialized teams to determine
impact.

Scope evaluation is ongoing. We will share verified information
and any needed guidance through official channels at [update time].

If users experience [known symptom], please follow [approved safe
workaround or support channel].
```

This is a structural template only: publication and exact wording must be assessed by authorized personnel, security/privacy/legal, and communications. Never declare a "data breach" or "no data affected" without sufficient evidence. Do not commit to specific legal deadlines without knowing the applicable framework.

### 18.3. Two Update Cadences

- **Operations cadence:** SLI changes, user impact, mitigations, next update time.
- **Security cadence:** suspicion/verification state, containment, evidence sources, data scope, and legal decisions as applicable.

An executive summary can bridge both without exposing sensitive investigative details to those without need-to-know.

## 19. Coordinating with Privacy/Legal, Partners, and Third Parties

When sensitive data may have been accessed without authorization, **a security incident is not solely a technical problem**. Evaluating obligations requires the right information, right people, and right timing.

| Stakeholder | Role |
| --- | --- |
| **Privacy/Legal** | Classify data types, identify contractual/legal frameworks, notifications, and evidence retention rules |
| **Data owner** | Identify datasets/sources of truth, access scope, integrity, and business consequences |
| **Third-party provider** | Verify credential/integration usage audits, incident status, and rotate/revoke paths |
| **Support/Customer Success** | Collect symptoms, manage tickets, deliver approved guidance to customers |
| **Executive/Business owner** | Make business risk-acceptance or priority decisions within authority; never overrides security expertise |
| **Vulnerability/Change team** | Feed underlying vulnerabilities/misconfigurations into long-term remediation once current incident is controlled |

Processes must specify **who contacts partners**, what information may be shared, evidence transfer paths, and response-milestone ownership. A partner email noting "risk signals" can be the initial detection source even when SRE sees zero errors.

### 19.1. Do Not Guess Notification Obligations

Notification requirements, deadlines, and recipients depend on jurisdiction, data types, industry, contracts, and confirmed incident facts. This lesson does not replace legal counsel; in practice, consult privacy/legal and record **detection, confirmation, scope timestamps, and authorized decisions**.

## 20. Case Study A: Suspected Abused CI Credential While SLOs Stay Green

### 20.1. Background

An e-commerce platform uses a CI service account to release `orders-api`. The account can read a set of secrets and deploy approved workloads. Cloud audits detect privileged credential creation and data access inconsistent with the recently completed job. Checkout SLIs remain on target; there are no customer tickets.

**All figures and timestamps below are hypothetical for training.**

| UTC Milestone | Observation | Coordinated Decision |
| --- | --- | --- |
| **02:00** | Valid release pipeline completes; artifact digest matches approval | Baseline and release evidence |
| **02:07** | CI principal logged from runtime not in inventory | Security suspicion; verify runner/approval |
| **02:09** | Audit logs access key creation with higher privileges than CI needs | Page security on-call immediately |
| **02:11** | Access to a sensitive secret group spikes | Verify data scope; do not assert exposure yet |
| **02:13** | Detection fires alert and creates candidate | Record `detected_at`, reference, and source |
| **02:15** | Security ACKs; SRE paged to check dependencies | Both owners engaged; coordination starts |
| **02:18** | Release owner finds no matching job/approval | Risk rises; activate IC per policy |
| **02:20** | IC aligns SIL, Ops Lead, IAM/Data owners, and comms | Lock workstreams, evidence, and decision authority |
| **02:23** | Forensics stores audit/source metadata in restricted vault | Preserve evidence before changes where safe |
| **02:26** | SRE confirms suspect key is not used by live checkout, but relates to a reconciliation job | Narrow containment feasible; assess job and residual data |
| **02:30** | SIL/IAM approve revoking key and pausing related runner; SRE executes | Contain risk without unnecessarily shutting down all CI |
| **02:38** | Audit shows no further key activity; reconciliation job rescheduled with owner | Initial containment; full scope not yet confirmed |
| **02:50** | Artifact/provenance and data access checks continue | Security scoping ongoing |
| **03:10** | Synthetics, SLIs, and reporting queues remain healthy; data owner checks outputs | Healthy service does not mean zero remaining security risk |
| **Post-investigation** | Security confirms activity validity and data scope | Determine final state from evidence, not assumptions |

### 20.2. What Happens If the Two Teams Act Separately?

**Scenario 1 — Security locks the entire account immediately:** A pipeline running reconciliation could break, causing missed reporting deadlines, whereas the suspected credential could be isolated more narrowly. If harmful activity is ongoing, rapid broad locking might still be right; the key is balancing **scope, risk, and side effects** per playbook.

**Scenario 2 — SRE waits for red SLOs before calling Security:** The privileged key could continue being used or escalate privileges while user-facing dashboards stay green. That misjudges the category of harm to prevent.

**Scenario 3 — SRE deletes runners/pods to "clean up":** Volatile state and investigative metadata could be lost; control-plane permissions/tokens may persist. Security evidence and containment coordination is essential.

**Good execution:** SIL assesses ongoing risk, SRE supplies the dependency map and least-disruptive options, IC sets priorities/cadence and logs audits. Narrow containment is approved while verifying activity from **sources outside the same failure domain** where possible.

### 20.3. Non-Negotiable Criteria

- No signs of continued credential activity **and** audits remain complete.
- Related permissions/tokens/sessions reviewed within Security's scope.
- CI/CD artifacts, rollouts, IaC, and build provenance verified.
- Potentially accessed data identified with the data owner; privacy/legal obligations reviewed as needed.
- Reconciliation jobs, async tasks, and user SLIs are not dropped after containment.
- Never claim "no leakage" simply because there are no 5xx responses.

## 21. Case Study B: Security Incident Causing an Outage and Decision Conflict

### 21.1. Hypothetical Background

A runtime security rule alerts that a production workload shows out-of-baseline activity. Shortly after, checkout latency rises and queues back up. Security wants to isolate the node to limit risk; SRE worries isolation will kill workers processing active transactions.

| UTC Milestone | Observation | Discussion and Action |
| --- | --- | --- |
| **10:00** | Checkout baseline, metrics, and audits intact | Comparison baseline |
| **10:04** | EDR/runtime detects suspicious behavior on node N | Security event; must verify agent health |
| **10:06** | Queue age rises, checkout p99 climbs by region | Signs of service impact |
| **10:08** | Security IR and on-call SRE both ACK | Establish joint security and ops incident bridge |
| **10:10** | IC aligns priorities: protect users, stop risk, preserve evidence | Log objectives and authority |
| **10:12** | SRE identifies node N hosts workers with in-flight transactions | Immediate kill risks pending/duplicate transactions if retries misfire |
| **10:15** | SIL/forensics list evidence to keep; SRE proposes safe traffic drain if time allows | Decision checkpoint; weigh ongoing risk |
| **10:18** | Based on risk assessment, authorized lead approves scoped containment per runbook | Execute with logging, without wiping all data |
| **10:25** | Traffic shifts to verified pool, SLIs stabilize | Confirm target pool has trusted artifacts/permissions |
| **10:40** | Synthetics pass; queue still holds transactions needing reconciliation | Do not close incident yet |
| **11:05** | Reconciliation ensures no dropped or double-charged transactions in verified scope | Evidence-backed service recovery |
| **Post-investigation** | Security determines root cause/node status, audit sources, and residual risks | Decide further eradication/recovery |

### 21.2. Key Learning Points

- **It is not a binary "isolate or do not isolate" choice.** Isolation scope and sequence can be tailored to urgency.
- If behavior is causing severe ongoing harm, fast containment may take priority with **controlled acceptance** of service impact.
- If safe time permits, stopping new job intake, draining traffic, or preserving checkpoints can cut pending/bad retries—but only via tested procedures.
- Never assume the EDR vendor is infallible or the node is compromised from one alert alone.
- **Service impact** can end before Security completes its full investigation; track timestamps separately.

## 22. When an Alert Is Determined to Be Legitimate Activity

A suspicious IAM alert might come from **approved break-glass usage**. Closing the candidate safely requires:

1. Verifying owner identity, approval, and scope.
2. Matching audit events (action, resource, time, outcome) against the change record.
3. Confirming no unapproved actions or unusual sensitive data access occurred.
4. Ensuring telemetry is trustworthy; never infer "benign" when logs disappeared.
5. Recording the verifier and classification evidence.
6. If false positive stemmed from missing rule context, file an action item to tune detection rather than silencing indefinitely.

**De-escalation requires facts.** Never assume all activity from an automation account is legitimate simply because it normally deploys software.

## 23. Recovery and Closure: Two Axes of Evidence

A combined incident should only transition phases or close when clear criteria are met from both sides. **HTTP 200 and Alertmanager resolved do not mean risk is controlled.**

### 23.1. Security Checklist

- Suspect principals/credentials/roles reviewed within the scope defined by Security IR.
- Unauthorized configuration changes resolved or governed by an approved control plan.
- Artifacts, images, IaC, and release paths sufficiently trusted for production.
- Audit/EDR/IdP sources and detection rules active; missing telemetry evaluated.
- Potentially accessed resources/datasets verified with data owners.
- Security scope and consequences concluded or formally transferred to an investigation owner per policy.
- Privacy/legal/compliance obligations reviewed where applicable.

### 23.2. Operations Checklist

- SLIs/SLOs for relevant journeys recovered with trustworthy **sample sizes, cohorts, and fresh data**.
- External synthetics verify final outcomes, not just `GET /health`.
- Queues, DLQs, pending transactions, retries, and duplicate risks reviewed.
- Data accurate/complete/fresh per domain outcomes and reconciliation.
- New credentials and permissions suffice for service operation without excess privilege.
- No risky rollouts/failovers or indefinite temporary changes left behind.
- Paging, logging, and recovery runbooks adequate to detect recurrence.
- Support/partners briefed with guidance for residual impact if needed.

### 23.3. Four Milestones That Must Not Be Merged

| Milestone | Meaning |
| --- | --- |
| **Security activity contained** | Potential for suspected behavior to continue is controlled within scope |
| **Service impact ended** | Users stop experiencing new impacts per verified data |
| **Residual operational impact cleared** | Backlogs, pending items, corrupted data, and support queues resolved |
| **Investigation/recovery completed** | Scope assessment, integrity, permissions, telemetry, and security decisions meet criteria |

An incident may remain open to finish investigation or transition long-term inquiry to a dedicated owned case per policy. Never proclaim "completely safe" while major unverified blind spots remain.

## 24. Measuring Coordination Effectiveness Post-Incident

Success must not be judged solely by "how often Security pages" or "how fast SRE rolls back."

| Metric | Meaning | Limitations |
| --- | --- | --- |
| **Time to security escalation** | From credible signal to Security IR taking ownership | Must define when the first actionable signal arrived |
| **Time to joint acknowledgment** | From detection until both Security and Ops have owners | Does not mean containment has started |
| **Time to decision** | From escalation until priority measure receives approval | Decisions may require different evidence thresholds |
| **Time to containment** | From confirmed risk until activity is controlled | "Activity started" may be reconstructed with error margins |
| **Service impact duration** | Duration users experienced degradation | Requires reliable SLIs; security incidents may cause zero outage |
| **Preservation completeness** | Proportion of needed evidence retained per plan | Absence of evidence does not prove absence of behavior |
| **Decision reversals** | Decisions changed due to discovered side effects or wrong hypotheses | Decision quality must be judged by information available at the time |
| **Recovery verification coverage** | Security, domain correctness, SLI, and telemetry axes verified | Passing a checklist does not mean zero remaining risk |
| **Drill performance** | Ability to contact, confirm authority, hand off, and contain safely | Drills differ from real incidents; focus on learning improvements |

Metrics can drive system improvements, but **must never** be used to blame responders for awaiting forensic/legal approval or weighing risks before acting.

## 25. Tabletop Drill: Suspected Exposed Credential as Transaction Report Deadline Looms

### 25.1. Objective

In a safe exercise (no production changes), SRE, Security IR, IAM, data owner, support, and IC practice:

- Paging the right people and confirming escalation.
- Maintaining the boundary between observation, hypothesis, and conclusion.
- Choosing scoped containment without breaking a critical batch job.
- Recording evidence/timelines and using secure communication channels.
- Verifying both security controls and user outcomes.
- Updating messaging without overstating confidence.

### 25.2. Scenario and "Injects"

A `daily-ledger-report` job is scheduled to finish at 04:00. Its automation account can read classified sensitive data. At 03:40, Security IR receives an alert that the service account is being used from an out-of-inventory runner.

| Drill Time | Inject | Questions the Team Must Answer |
| --- | --- | --- |
| **03:40** | Audit logs automation principal creating tokens from unfamiliar runtime | Who receives this first? Page SRE immediately? What is known for certain? |
| **03:43** | IAM audit shows role granted extra permissions with no visible approval | When is IC activated? Who is SIL? Who decides on privilege restriction? |
| **03:46** | SRE determines report batch is running, 14 minutes before deadline | If credential is revoked now, what are the business impact and residual data? |
| **03:48** | Data owner notes dataset has sensitive fields; one region's access logs are delayed | What evidence to keep? Without logs, how do you describe confidence? |
| **03:51** | Someone in chat asks to "delete the runner and send the full token to check" | How do you verify identity/directive? Why not share the token? |
| **03:54** | Additional evidence indicates key is likely still in active use | Which narrow containment measure is approved and deployed? |
| **04:00** | Report did not finish, yet no further actions from suspect key appear | How do you separate security containment from SLA/timeliness? |
| **04:12** | Audits and data reconciliation recover; 2 batches need backfill | What are the recovery criteria and residual-impact owner? |
| **04:30** | Comms asks whether to announce "data was leaked" | Who approves, and what has actually been verified? |

### 25.3. Required Deliverables

Each group produces:

1. An incident card with `detected_at`, initial source, CIA risk, SLI impact, and owners.
2. Concise RACI and who holds approval authority for each measure.
3. Containment decision table covering **effect, side effects, evidence, rollback, and verification check**.
4. Timeline without overwriting timestamps when late evidence arrives.
5. An internal update and draft external message with `known / suspected / unknown` sections.
6. Verification checklist for security containment, service recovery, and residual effects.
7. Three action items with owners, deadlines, and acceptance criteria.

### 25.4. Suggested Guidance

**There is no fixed rule to "always revoke first" or "always wait for the batch."** Choices depend on ongoing threat level, privilege scope, data sensitivity, ability to isolate individual credentials/sessions, batch safety, and actual authority. Prioritizing security and accepting a delayed batch may be necessary; document the decision-maker and remediation plan.

A strong response demonstrates: proper escalation routing, preventing unilateral conflicting team actions, preserving evidence where safe, evaluating waiting risk and user impact, never exposing credentials, and confirming recovery only with two-sided evidence.

## 26. Concise Runbook: Triggering SRE–Security IR Coordination

```text
TRIGGER
- High-risk signals in credentials/IAM/CI/CD/authorization/data access
- Runtime/endpoint detection, or audit logging disabled/missing
- Security control causing outage or service incident showing abuse signals
- Support/partner reporting unauthorized access or actions

INTAKE
1. Stamp detected_at, source, event timestamp, and receiver timestamp.
2. Record observed/suspected/unknown, CIA impact, service/data scope.
3. Store evidence references in restricted vault; never copy secrets.
4. Page Security IR and service owner; use fallback if no ACK.

ACTIVATE COMMAND
5. IC confirms goals, severity per policy, and update cadence.
6. SIL leads security investigation and containment proposals.
7. Ops Lead owns SLIs, dependencies, production changes, and recovery.
8. Assign evidence, IAM, data, comms/privacy/legal owners as appropriate.

ASSESS
9. Verify audit/monitoring freshness, inventory, and coverage.
10. Cross-check change approvals, identities, artifacts, data access, logs.
11. Assess ongoing activity, privileges/data, and potential consequences.
12. Assess user journey impact, data correctness, queues, deadlines.

DECIDE & CONTAIN
13. For all high-risk changes: define scope, authority, and side effects.
14. Log evidence to preserve; apply emergency policy exceptions if needed.
15. Execute approved revoke/restrict/isolate/pause/rollback.
16. Record timestamp, executor, change/evidence reference, and outcome.

RECOVER
17. Verify permissions, credentials, artifacts, source of truth, data scope.
18. Verify SLIs/synthetics, backlogs, pending transactions, telemetry.
19. Keep containment / impact ended / residual cleared timestamps separate.
20. Security lead and Ops Lead report completion criteria to IC.
21. Communicate through appropriate channels and approvals.

IMPROVE
22. Auditable timeline, blameless postmortem, owner-assigned action items.
23. Fix permissions, runbooks, dashboards, notifications, coordination paths.
24. Regularly drill combined security + outage / missing telemetry scenarios.
```

## 27. Practical Implementation Checklist

- [ ] Triggers defined requiring Security IR paging even while user SLOs are green.
- [ ] Criteria defined for when Security IR must engage SRE/service owners prior to containment.
- [ ] 24/7 on-call directory and escalation path exist for missed ACKs.
- [ ] Designated leads for Incident Command, Security IR, and Operations.
- [ ] Approval authority clear for revocation, isolation, rollback, failover, CI pause, and public comms.
- [ ] RACI prevents two people from issuing conflicting orders for the same resource.
- [ ] Incident card captures `detected_at`, source, observed/suspected/unknown, scope, and owners.
- [ ] Timeline logs event/source time, receiver time, decisions, and execution time separately.
- [ ] Protected audit/forensic storage, access controls, and chain of custody exist per policy.
- [ ] Backup comms path exists if primary SSO/chat/email is suspected untrusted.
- [ ] Sharing tokens, private keys, PII, or sensitive dumps in shared chats/tickets is prohibited.
- [ ] SRE maintains dependency map showing which keys/roles affect services, jobs, backups, and transactions.
- [ ] Security has ways to verify identity/approvals/data access and remaining privilege scope.
- [ ] Containment plans evaluate waiting risk, scope, and user-facing side effects.
- [ ] Safe recovery path exists from verified artifacts/backups without reusing suspect secrets.
- [ ] Synthetics/SLIs/domain reconciliation exist to evaluate services post-containment.
- [ ] Audit/EDR/telemetry health and blind-spot checks exist when sources go dark.
- [ ] Owners exist for privacy/legal/partner/support when data type or obligations require.
- [ ] Messaging separates observed facts, hypotheses, confirmations, and unknowns.
- [ ] Closure criteria include security containment, service recovery, integrity, and residuals.
- [ ] Blameless postmortems document both detection quality and security–availability trade-offs.
- [ ] Drilled both a non-outage suspected credential leak and a service-disrupting containment.

## 28. Key Takeaways

**Triggering coordination between operations and security incident response is a decision to protect users, data, and recoverability—not a ticket-handoff formality.** SRE understands architecture, SLIs, state, and change side effects; Security IR understands abuse assessment, permissions, evidence, and containment. The Incident Commander needs a unified objective, clear authority delegation, a reliable timeline, and secure comms so both teams act in parallel without colliding. Do not wait for HTTP 5xx when unauthorized access or data abuse is suspected; equally, do not isolate or wipe resources without weighing transaction state, evidence, and recovery capability. Incident closure must be verified along **both axes: security risk controlled and user services/data confirmed recovered**, with owners for residual impact and action items from blameless postmortems.
