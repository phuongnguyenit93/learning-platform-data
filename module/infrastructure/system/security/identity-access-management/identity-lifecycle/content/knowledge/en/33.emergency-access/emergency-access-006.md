# Emergency Session Monitoring in IAM: Tracking Break-Glass, Preserving Evidence, and Safely Closing Privileges

**Emergency session monitoring** is the set of activities for **observing, recording, alerting, evaluating, and reconciling** access sessions opened under **emergency access/break-glass** mechanisms when an organization must handle severe incidents or restore operations. Emergency sessions typically carry high privileges, occur outside routine workflows, or run when part of the authentication/administration infrastructure is unavailable; therefore, they require **controls tracking who acted, what they did, on which resources, during which timeframe, and what privileges remain afterward**.

For instance, an outage prevents normal logins to the IAM/SSO system. A designated operator uses an emergency access method to restore the authentication service. A good outcome is not merely "SSO works again," but also **evidence proving whom the emergency session belonged to, that actions matched purpose, that alerts were handled, that credentials/sessions were revoked or re-secured, and that changes underwent post-incident review**.

This lesson belongs to the **Emergency access** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, focusing on **Joiner–Mover–Leaver IAM lifecycle management**: from verification, account creation, and provisioning through role-change adjustments, reviews, and offboarding revocation. Emergency session monitoring links **IdP/SSO, PAM/PIM, SCIM, RBAC/ABAC, service/workload accounts, auditing, and reducing residual access**.

**Core principle:** **Break-glass is a pre-designed exception, never permission to bypass all controls.** Monitoring must work well under normal conditions and provide **safe degradation** when central systems fail. **"Session recorded" does not mean "every action was safe,"** and **"emergency ticket closed" does not mean "all lingering privileges, tokens, and sessions lost validity."**

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain emergency access session monitoring and distinguish **authentication, authorization, logging, recording, alerting, intervention, and post-incident review**.
2. Identify entities that must bind to a session: **actor, subject/account, emergency identity, ticket/incident, target, action, scope, time, and policy version**.
3. Describe monitoring collection points: **PAM/bastion, IdP, PIM, operating systems, cloud audit, API/PEP, databases, workloads, and SIEM**.
4. Design **pre–during–post-session** controls: activation, tracking, alerting, termination, credential locking/rotation, and effective-privilege readback.
5. Distinguish **monitoring/recording** from **prevention/enforcement** and identify access paths outside PAM/SSO.
6. Classify dangerous events such as **scope overreach, privilege escalation, policy edits, log disabling, bulk data export, cross-tenant access, and post-expiry use**.
7. Protect the **integrity, availability, confidentiality, and evidentiary value** of logs/recordings, even when monitoring infrastructure is degraded.
8. Handle emergency session monitoring across **human privileged accounts, shared/legacy accounts, and service/workload identities**.
9. Link post-incident review with **Joiner–Mover–Leaver**, residual privileges, credentials, sessions/tokens, and ownership.
10. Build checklists, scenarios, and metrics proving sessions were **used properly and closed safely**.

## 2. How Do Emergency Sessions Differ from Routine Admin Sessions?

**Routine administrative sessions** serve planned operations or support tasks; they pass through normal approval workflows, IdP/SSO, MFA, and PAM/PIM.

**Emergency sessions** are opened under a **defined exception procedure** when urgent protection or system recovery is needed, such as:

- Normal IdP or MFA is unavailable.
- Central PAM/PIM tooling is disrupted and recovery access is required.
- Critical infrastructure failure requires operations outside standard change windows.
- Security incidents demand rapid action to contain impact or restore services.
- Standard admin paths broke or lost an essential dependency.

**Not every after-hours session is an emergency session.** Planned maintenance at 02:00 can still use routine administrative access. Conversely, a session at 10:00 can be break-glass if systems are down and emergency access workflows were properly triggered.

### 2.1. Four Elements to Separate

| Concept | Question Answered | Example |
|---|---|---|
| **Emergency authorization** | Why use the emergency path, and who authorized it? | Incident INC-204, designated on-call responder |
| **Emergency session** | How did the specific session/connection start, run, and end? | SSH/Bastion or cloud console session |
| **Session monitoring** | What observes, detects, and proves activity? | Login events, command/API audits, alerts, recordings |
| **Post-use review** | Did activity fit the purpose and were privileges closed? | Post-incident approval, readback, and rotation |

**An approval is not a session**, and **a session record alone does not prove activation was approved**. Data across all layers must be linked.

## 3. Why Monitor Closely When Emergency Access Is Activated?

During emergencies, teams face intense time pressure, infrastructure may be degraded, and operators wield broad privileges. These conditions invite:

- **Privilege abuse:** using an emergency role for non-incident tasks.
- **Errors under pressure:** deleting wrong data, editing the wrong tenant, applying overly broad changes.
- **Session hijacking:** emergency credentials or tokens used by unauthorized parties.
- **Blind spots:** parts of SIEM, IdP, PAM, or log transport failing.
- **Weak accountability:** multiple people knowing the break-glass password or sharing generic accounts.
- **Post-incident persistence:** roles, keys, sessions, or emergency paths surviving recovery.
- **Concealing actions:** high-privilege operators disabling auditing or altering log retention.
- **Data leakage:** leveraging broad privileges to read/export unrelated secrets or data.

**Monitoring enables detection, investigation, and coordinated response**, yet does not replace **least privilege, MFA where available, time bounds, proper approvals, and resource protection at PEPs/APIs/targets**.

## 4. Control Objectives: Safety and Recoverability Must Coexist

Designs focused solely on "everything must go through PAM" can create a **single point of failure**: when PAM breaks, operators cannot recover PAM itself. Conversely, ungoverned emergency paths become **standing backdoors**.

Balance carefully:

| Objective | Approach | Pitfall to Avoid |
|---|---|---|
| **Availability** | Maintain emergency path independent of failure-prone components | Relying on the broken system itself to log in and fix it |
| **Accountability** | Bind actors to emergency identities, incidents, and sessions | Unattributed shared passwords |
| **Least privilege** | Scope by target/action where technically feasible | Defaulting to global admin for every incident |
| **Monitoring** | Multi-source logs, alerts, and independent evidence | Trusting only target-local logs an admin can delete |
| **Timely response** | Anomaly alerts, active responders, intervention authority | Recording sessions nobody watches or acts upon |
| **Safe closure** | Revoke grants/credentials/sessions, readback, review changes | Closing incidents while leaving residual access |
| **Privacy** | Data minimization, recording access control, retention | Capturing tokens/passwords/PII indiscriminately |

**No single configuration fits every organization.** Data centers, cloud tenants, and business applications differ in dependencies and control points. Emergency paths must be **assessed before incidents and drilled periodically per policy**.

## 5. Components of an Emergency Session to Track

A good record distinguishes:

| Component | Meaning | Example |
|---|---|---|
| **Actor** | Real human or automation executing actions | On-call responder P-2048 |
| **Subject/account** | Identity/account actually accepted by the target | `emergency-admin-02` |
| **Emergency role/grant** | Active emergency privilege | `directory.recovery.admin` |
| **Incident/change** | Basis for activation | `INC-204` |
| **Target/resource** | System, host, tenant, data | IdP management node, tenant-A |
| **Connection/session ID** | Traceable session identifier | `SES-8801` |
| **Start/stop time** | Actual start and end timestamps | Timestamps with UTC/offset |
| **Action** | Operations executed | Config edits, service restarts |
| **Authorization evidence** | Approval, break-glass policy, on-call duty | `EMG-POL-v5` |
| **Monitoring sources** | Available logs/recordings | Bastion, host audit, API, SIEM |
| **Result/impact** | How the system changed | SSO restored |
| **Closeout evidence** | How sessions/privileges/credentials were handled | Target readback, secret rotation |

### 5.1. Actor Need Not Match Target Account

In legacy systems, someone may log in as `root` or `emergency-admin`. Audits showing only `user=root` **do not establish individual accountability**. Establish **actor–session–target account correlation**, such as authenticated requests, owned credential checkouts, or identity-aware brokers.

If full attribution is impossible during infrastructure degradation, **document evidence limitations explicitly** rather than guessing the actor from an account name.

## 6. Reference Monitoring Architecture

~~~mermaid
flowchart TD
    INC["Incident / Emergency declaration<br/>Purpose + owner + scope"] --> E["Emergency authorization<br/>Actor, account, TTL, policy"]
    ID["Identity source / IAM<br/>JML + authorized responders"] --> E
    E --> BR["PAM/Bastion or<br/>fallback recovery path"]
    BR --> PEP["PEP / Target enforcement<br/>RBAC/ABAC, resource scope"]
    PEP --> T["IdP / Cloud / OS / DB / App<br/>Target resources to recover"]
    BR --> L1["Session metadata / recording<br/>When available"]
    T --> L2["Native target audit<br/>Command / API / config"]
    E --> L3["Approval + activation log"]
    L1 --> SEC["Log pipeline / SIEM<br/>Alerting and correlation"]
    L2 --> SEC
    L3 --> SEC
    SEC --> ON["SOC / Security / Incident lead<br/>Monitoring and intervention"]
    T --> VER["Post-use verification<br/>Session, role, credential, token"]
    ON --> VER
    VER --> AUD["Audit evidence + closeout<br/>Unresolved exceptions if any"]
~~~

**This model is logical**, not a requirement to deploy every box as a separate service. During **PAM/IdP/SIEM outages**, fallback paths must avoid **absolute reliance on broken components**, while still preserving **protected local logs, fallback records, witnesses/dual control, or post-recovery log forwarding**.

### 6.1. Monitoring Needs Multiple Sources

A single collection point rarely suffices:

- A PAM broker knows **who opened a session**, yet may miss API calls made directly from a host.
- Cloud audits show **API policy changes**, yet may not identify who sat behind a shared account without correlation.
- RDP screen recording shows visuals, yet struggles to prove background service modifications.
- Host audits record commands, yet `root` rights can jeopardize local log integrity.

Combine **identity/authorization logs, session metadata, native audits, app action logs, and independent log infrastructure** aligned to risk.

## 7. Session Lifecycle: Before, During, and After Emergency Access

~~~mermaid
sequenceDiagram
    autonumber
    actor O as Responder
    participant I as Incident lead / Approver
    participant E as Emergency access control
    participant P as PAM/Bastion or fallback
    participant T as Target / API
    participant M as Monitoring / SOC
    participant V as Verification / Audit

    O->>I: State incident, task, target, duration
    I-->>E: Confirm activation per emergency policy
    E->>E: Check actor, eligibility, scope, TTL
    E->>P: Grant controlled access path
    P-->>M: Session start, actor, incident, target
    O->>P: Perform emergency tasks
    P->>T: Execute operations on resources
    T-->>M: API/host/config events
    M-->>I: Alert on out-of-scope/risky actions
    O->>P: End session
    P-->>M: Session end
    E->>T: Revoke roles/credentials as appropriate
    V->>T: Read back, verify sessions/tokens/grants
    T-->>V: Current observed state
    V-->>I: Post-review actions and residual privileges
    I-->>V: Confirm closure or open exception
~~~

**Not every emergency has synchronous pre-approval** before acting. Organizational workflows may allow **pre-designed conditional emergency activation**, paired with **instant alerts, independent monitoring, and mandatory post-review**. Never mark "approved" if in fact it is **post-use approval pending**.

## 8. Pre-Session: Verifying Emergency Grounds and Executor

Good monitoring starts **before connecting to the target**:

1. **Verify incident:** ID, timestamp, impact, recovery goal.
2. **Identify actor:** identity, unit, on-call shift, break-glass eligibility.
3. **Identify account/credential:** which emergency account, verified owner and safeguards.
4. **Bound target/actions:** only systems and actions needed for the goal.
5. **Bound time:** session/activation TTL and early termination criteria.
6. **Set monitoring:** native logs, PAM recording, alert recipients, fallbacks if one stream drops.
7. **Attach correlation:** incident ID, activation ID, session ID, and change ticket if any.
8. **Assign accountability:** who monitors live, who intervenes, who post-reviews.
9. **Verify availability:** does the recovery path actually work if IdP/PAM fail?
10. **Protect secrets:** never paste credentials/OTPs/private keys into tickets or unprotected records.

### 8.1. "Right Person" Differs from "Right Account"

An emergency account can sign in with a valid credential without proving **the authorized individual is behind it**. When normal systems degrade, use pre-designed **out-of-band actor verification**; if absolute confirmation is impossible, record the confidence level and apply risk-based supplemental controls.

## 9. During Session: Which Events to Monitor?

Session monitoring programs should prioritize **security-impacting events**.

| Event Group | Observed Data | Alerts to Consider |
|---|---|---|
| **Activation/login** | Actor, account, factor, source, time, session | Sign-in outside workflow or anomalous concurrency |
| **Scope/target access** | Target ID, tenant, environment, role | Connecting to targets outside the incident |
| **Policy/identity changes** | Creating users, assigning roles, editing MFA/SSO config | Self-granting rights, altering trusts, removing controls |
| **Credential operations** | Vault access, key rotation, credential creation | Reading unrelated secrets or minting long-lived keys |
| **Infrastructure operations** | Deploys, restarts, firewall, cluster config | Changes impacting unrelated systems |
| **Data operations** | Bulk read/export/delete, backup, restore | Sensitive exports, deletions, retention edits |
| **Audit modifications** | Stopping agents, editing log config, deleting audits | Suspected activity concealment |
| **Delegation/lateral movement** | Creating secondary sessions/accounts/roles | Expanding actors/targets beyond approval |
| **Session lifecycle** | Idle, reconnect, concurrent use, logout | Sessions lasting past TTL, unjustified reconnects |
| **Monitoring health** | Log agents, brokers, collectors, timestamps | Log loss coinciding with elevated activity |
| **Emergency status** | Incident open/closed, control mode | Sessions staying active after incident closure |

**Never log plaintext passwords or tokens** solely for "observability." Record **events and references** sufficient for traceability while curbing unnecessary sensitive content.

## 10. How Logging, Recording, and Live Monitoring Differ

| Control | Value | Limitation |
|---|---|---|
| **Session start/end metadata** | Shows who connected where, when, and how long | Does not reveal every in-session action |
| **Command/audit logs** | Shows commands/APIs/actions and outcomes | May lack context or payload details |
| **Screen/session recording** | Aids visual post-review for RDP/SSH sessions | Misses background API/service calls; can capture secrets |
| **Live session observation** | Human/engine watches and responds in real time | Requires staffing, SLOs, and comms channels |
| **Rule-based alerts** | Quickly flags out-of-profile/out-of-scope behavior | False positives, false negatives, context gaps |
| **SIEM correlation** | Joins sources to reconstruct action chains | Depends on clocks, events, and data quality |
| **PEP/command controls** | Blocks unauthorized actions | Covers only enforced execution paths |
| **Post-use certification** | Verifies rationale, actions, results, and residual rights | Post-hoc detection cannot undo all harm |

**Recording ≠ blocking actions.** A fully recorded session can still execute destructive operations. Sensitive tasks need **policy enforcement and privilege limits** alongside monitoring.

### 10.1. SSH, RDP, Web Consoles, APIs, and Automation

- **SSH/shell:** monitors connections, commands, host audits, and file/config changes; command logs do not always capture complex script behavior.
- **RDP/GUI:** recordings show clicks yet are hard to search; native audits supply specific objects/actions.
- **Cloud console:** requires cloud control-plane API audits because many modifications run via background API calls, not clicks.
- **Database:** query/DDL/role-change auditing is essential; screen video cannot replace query logs.
- **Kubernetes:** API audit, RBAC/namespace, workload logs; separate CLI actor from executing service accounts.
- **Web applications:** PEP/action/resource logs, not merely IdP logins.
- **Automation/scripts:** bind deployment/job identity, caller, change ID, and API events; often lacks any screen to record.

**Never deploy one recording tool and claim full coverage of all access paths.**

## 11. Correlation: Linking People to Accounts, Sessions, and Changes

Emergency access spans multiple hops:

~~~text
Human actor: P-2048
  -> Emergency activation EMG-101
  -> PAM session SES-8801
  -> Target login: emergency-admin-02
  -> Cloud API request REQ-77
  -> Changed resource: idp-policy-prod
  -> Incident: INC-204
  -> Post-use review: REV-330
~~~

Keeping disconnected logs makes it hard for investigators to answer **who altered which policy for which incident**.

### 11.1. Identifiers to Standardize

- `actorId`: verified identity of the executing person.
- `subjectId`/`targetAccountId`: target account used.
- `emergencyGrantId` or `activationId`.
- `sessionId` and, if applicable, `parentSessionId`.
- `incidentId`/`changeId`.
- `targetId`, `resourceId`, `tenantId`.
- `requestId`/`traceId` for APIs.
- `policyVersion` and approval/review states.

**Never rely solely on display names or emails as correlation keys** if they can change or be reused. Use immutable IDs and verify mappings against identity sources.

### 11.2. Time Synchronization

Log **timestamps with offset/UTC** and track clock drift across systems. If the IdP logs UTC while a server runs 12 minutes off local time, an action timeline can sort incorrectly. Monitor **time synchronization health** and factor clock skew into analysis.

## 12. Minimal Auditable Event Model

Example JSON record for session start:

~~~json
{
  "eventType": "EMERGENCY_SESSION_STARTED",
  "eventId": "EVT-2026-3019",
  "time": "2026-12-08T21:04:00+07:00",
  "incidentId": "INC-204",
  "activationId": "EMG-101",
  "sessionId": "SES-8801",
  "actor": {
    "canonicalId": "P-2048",
    "kind": "HUMAN",
    "verificationMethodRef": "OUT_OF_BAND_VERIFIED"
  },
  "target": {
    "systemId": "idp-prod-01",
    "accountId": "emergency-admin-02",
    "environment": "production",
    "tenantId": "company-vn"
  },
  "requestedScope": [
    "identity-service.restart",
    "identity-config.read"
  ],
  "emergencyPolicyVersion": "emergency-v5",
  "plannedExpiresAt": "2026-12-08T22:00:00+07:00",
  "monitoring": {
    "pamRecording": "AVAILABLE",
    "targetAudit": "AVAILABLE",
    "centralLogDelivery": "DEGRADED",
    "fallbackRecordRef": "FALLBACK-330"
  },
  "result": "STARTED",
  "correlationId": "CORR-204-01"
}
~~~

This is **illustrative data**, not an actual log or standard schema. `verificationMethodRef` references the verification method and **must never store secret answers** or sensitive authentication data.

### 12.1. End Records Differ from Start Records

A session-start event only proves **a session began**. Session-end/closeout events must capture:

- `endedAt` and termination reason.
- Whether the session ended by normal logout, timeout, forced termination, or disconnect.
- Whether the target still accepts credentials/tokens.
- Whether emergency rights remain in roles/groups/direct ACLs/PIM.
- Open alerts, log gaps, and post-use review status.
- Readback or exceptions with owner/expiry.

**Never equate "lost connection to PAM" with "session terminated at target."** Some protocols/sessions survive broker disconnection depending on architecture.

## 13. Priority Alert Categories in Emergency Sessions

Do not alert on every mouse click; prioritize signals indicating **breached emergency rationale or high impact**.

### 13.1. Basis and Identity Alerts

- Emergency access used **without a valid incident** or mismatched justification.
- Emergency account used **outside the eligible actor roster**.
- Same emergency account used simultaneously from **two independent sources** against procedure.
- Responder underwent **Mover/Leaver** yet credentials were used.
- Indicators of credential sharing, session hijacking, or anomalous authenticators.

### 13.2. Privilege/Scope Alerts

- Modifications to IAM policies, federation trusts, or token-signing config outside objectives.
- Creating new admins or granting broad roles to oneself.
- Accessing resources in a **different tenant/project/environment** than the incident.
- Downloading/exporting sensitive data beyond recovery needs.
- Deleting backups/logs or altering retention without justification.
- Creating long-lived credentials to persist access post-session.

### 13.3. Monitoring and Lifecycle Alerts

- Disabling/interrupting audit agents right as an admin session starts.
- Log pipeline loss or anomalous clock skew.
- Session continuing **past expiry** or after incident closure.
- Emergency tokens/credentials still granting access after revocation decisions.
- Session recording shows activity while target audits contain no matching events.

**Alerts must route to accountable responders**, rather than generating thousands of unacknowledged notifications.

## 14. Monitoring Rules Must Evaluate Context Accurately

A rule flagging "all IAM policy edits are suspicious" floods false positives during an IdP outage. Conversely, "everything done during an emergency is valid" is dangerously broad.

Example:

~~~text
Incident INC-204:
  Objective: restore IdP authentication service.
  Target: idp-prod-01.
  Allowed actions: read config, restart identity service.
  Planned window: 21:00–22:00.

Action A: restart service on idp-prod-01
  -> Likely in scope; still record audit.

Action B: grant global admin to an external account
  -> Out of scope; critical alert required.

Action C: delete last month's SIEM logs
  -> Unrelated to objective; block/investigate per policy.

Action D: continue editing config at 23:00
  -> Beyond window; check whether valid approval/extension exists.
~~~

**Do not turn examples into rigid auto-judging engines:** real triage verifies action semantics, owner, target, policy, and incident state. Unusual actions may be **legitimate recovery steps authorized mid-incident by the incident commander**; update scope/authorization rather than suppressing logs.

## 15. Alert Severities and Response Routing

| Illustrative Level | Example | Response Route |
|---|---|---|
| **Informational** | Session starts/ends per policy | Record, correlate |
| **Attention** | Reconnects, prolonged session, log delay | Incident lead/PAM operator verifies |
| **High** | Out-of-scope target, excessive role | SOC/security + emergency approver evaluate intervention |
| **Critical** | Unauthorized admin creation, audit disabled, suspected hijacking | Security incident response per policy |
| **Loss of visibility** | Both logs and recordings lost while session stays privileged | Trigger fallback/compensating controls or restrict per risk |

**No universal time/count thresholds** apply across all systems. Severity definitions, response SLAs, and session-kill authority must be agreed upon beforehand with response teams.

### 15.1. Intervention Differs from Observation

A SOC analyst may **receive alerts** without having permission to **kill sessions**. Procedures must clarify:

- Who can call the operator to pause actions?
- Who holds authority to terminate sessions/lock credentials?
- When does stopping malicious activity outweigh the risk of causing an outage?
- Who preserves evidence and reviews intervention decisions afterward?
- If the target is mid-recovery, how do we avoid ruining critical restoration steps?

**Never hand out session-termination powers indiscriminately to everyone viewing a dashboard.**

## 16. Separation of Duties in Emergency Access Monitoring

Separate roles based on risk:

| Role | Duty | What to Control |
|---|---|---|
| **Incident lead** | Defines recovery goals and priorities | Not granted default power to alter all evidence |
| **Emergency operator** | Executes operations on target | Does not unilaterally certify all their own actions |
| **Emergency approver/risk owner** | Confirms or post-reviews usage rationale | Independent where policy requires |
| **PAM/credential custodian** | Manages issuance paths and secrets | Cannot arbitrarily purge audits |
| **SOC/monitoring operator** | Watches, triages, alerts | Understands recording viewing boundaries |
| **Application/target owner** | Validates correctness of changes | Cannot alter evidence invisibly |
| **Audit/security reviewer** | Conducts post-review, verifies evidence and findings | Read access appropriate, independent of operator |

### 16.1. Dual Control and Four-Eyes

In some environments, activation or sensitive operations require **two people**: an executor and an independent confirmer. When systems fail, workflows may use **an assigned observer/out-of-band record** if pre-approved. Not every session needs two people in identical form; calibrate to **risk and recoverability**.

### 16.2. Never Self-Review Your Own Session

If one person uses break-glass, marks all their own actions valid, and deletes recordings, SoD is broken. Post-review requires **an authorized reviewer, incident references, and evidence from sources not wholly controlled by the operator**.

## 17. Degraded Monitoring Infrastructure: No Excuse to Stop Recording

Emergency access can strike precisely when:

- Central SIEM loses connectivity.
- PAM broker goes down.
- IdP/SSO/MFA platforms have not recovered.
- Network segmentation or DNS breaks.
- Time synchronization drifts.
- Cloud logging lags or temporarily drops.

A resilient design defines **minimum permissible operating conditions** and **fallbacks**.

| Failing Component | Risk | Options to Consider |
|---|---|---|
| **SIEM collector** | No real-time alerts | Protected local audit buffer, out-of-band alerts, forward post-recovery |
| **PAM** | Loses session broker/recording | Separately approved emergency path with native audit and extra oversight |
| **IdP** | Cannot auth via SSO | Controlled independent emergency identity, out-of-band actor proofing |
| **Time sync** | Hard to reconstruct action order | Record offset and clock health/skew; reconcile afterward |
| **Target audit agent** | Missing command/action telemetry | Cloud control-plane API logs, broker, or alternate channels if present |
| **Log storage** | Evidence loss risk | Bounded, protected spool/buffer; verify integrity on upload |
| **Alert delivery** | SOC misses risks | Dedicated paging/phone channel, current recipient roster |

### 17.1. Never Assume Fallbacks Always Work

A "backup" channel sharing the same network, IdP, vault, or service account may fail simultaneously. **Rehearse simultaneous dependency outages** and disclose monitoring points that cannot be guaranteed.

### 17.2. Decide Fail-Open vs. Fail-Closed Upfront

- **Arbitrary fail-open** whenever PAM/SIEM disconnects turns emergency paths into backdoors.
- **Rigid fail-closed** can block critical infrastructure recovery, prolonging outages.

Organizations need **pre-approved risk-based degraded modes** specifying actor, target, action, duration, verification method, alternate recording, and post-review. **Never write `if monitoringDown then PERMIT_ALL`.**

## 18. Preserving Integrity of Logs and Recordings

Emergency users may hold `root` or cloud admin rights; if logs sit solely on the target host they administer, they can tamper with evidence.

Measures to consider:

1. **Ship logs off-target** to an independently permissioned system wherever feasible.
2. Use **append-only/WORM** or platform-appropriate tamper protections.
3. **Encrypt in transit/at rest** with separate key and viewer controls.
4. **Timestamps/correlation** from trusted sources; monitor clock skew.
5. **Integrity verification** via digests/signatures or supported product mechanisms.
6. Separate target administrators from permissions to **delete audits/alter retention**.
7. Record **gaps, drop rates, pipeline health**, and missing evidence.
8. Upon recovery, **replay/forward buffers** with deduplication and source checks.
9. Enforce **retention, legal hold, and chain-of-custody** policies for investigations.
10. Never claim absolute "tamper-proof" guarantees if protections depend on the same admin permissions.

### 18.1. Integrity Is Not Confidentiality

Hashes help detect altered recordings, yet do not hide passwords shown on screen. Pair **masking, encryption, and access reviews** for recordings/logs alongside integrity protection.

### 18.2. Explicitly Disclose Evidence Limitations

If a session used a local console on an isolated host with only host logs, reports must state:

- Which evidence genuinely exists.
- Which sources could not be collected.
- Who directly observed or what out-of-band records exist.
- Limits on reconstructing **all actions**.
- Supplemental remediation/investigative steps.

**Never set `recorded=true` solely to pass an audit gate.**

## 19. Privacy and Data Protection in Session Monitoring

Emergency recordings can inadvertently capture:

- Passwords, OTPs, tokens, API keys, or private keys.
- Customer/employee data visible on screen.
- Sensitive business records.
- Chat, ticket, or clipboard contents.
- Unrelated personal traces.

Therefore:

- **Clear purpose:** collect for security, investigation, and policy-backed audit, not boundless surveillance.
- **Data minimization:** capture only fields needed for traceability; prefer event metadata when sufficient.
- **Masking/redaction:** protect sensitive fields/inputs where supported; avoid creating recordings packed with secrets.
- **Access restriction:** limit viewing to authorized SOC, security reviewers, auditors, or owners.
- **Recording access history:** log who opened, exported, and shared evidence.
- **Retention/deletion:** align with policy, legal, and investigative requirements.
- **Evidence export:** use controlled copies; restrict distribution.
- **Secret exposure handling:** if recordings accidentally capture credentials, follow secret-leak procedures.

**Never paste or attach plaintext credentials into tickets or logs** under the pretext of "emergency."

## 20. Recordings Can Be Bypassed by Alternate Access Paths

An organization may record PAM SSH sessions, yet an emergency user might:

- Call APIs directly using an access token.
- Use a cloud console outside the bastion-protected target.
- Connect to a local console bypassing PAM during a PAM outage.
- Run scripts/CI jobs executing background activity.
- Use database tools with local accounts.
- Use pre-known keys/certificates.

These paths may **never appear in an SSH session recording**. **Inventory and restrict bypass paths** by risk while collecting native audits per system.

### 20.1. "No Recording" Does Not Mean "No Activity"

If an emergency actor bypassed PAM, zero recorded minutes does not prove zero privilege usage. Reconcile **IdP/direct sign-in logs, cloud API events, local audits, session/token issuances, and resource state changes**.

## 21. Detecting Out-of-Scope Actions Beyond Incident Purpose

An emergency session may begin legitimately yet drift out of scope later.

Cross-check three sets:

~~~text
ApprovedPurpose / AuthorizedScope:
  Incident objectives and permitted actions

ObservedActions:
  Actual operations from PAM/target/API logs

CurrentPolicy / JML State:
  Actor status, remaining valid privileges,
  tenant/resource, time, SoD

Review:
  Are ObservedActions within valid scope?
  Were privileges, secrets, or data altered beyond purpose?
  Are there unobservable actions or missing logs?
~~~

### 21.1. Never Rely Solely on Command Name Lists

`cat` or `curl` may be harmless or touch sensitive data depending on target/path/endpoint. A `POST` API call might create a backdoor account or execute an approved task. Evaluate **action/resource context and app data**, not raw string matching alone.

### 21.2. Signals Requiring Verification

- Accessing another tenant/region/cluster.
- Creating accounts/credentials outside recovery plans.
- Disabling/editing logging, alerting, or backups.
- Bulk exporting data unnecessary for recovery.
- Extending sessions/activations after incident closure.
- Altering owners or review permissions to evade oversight.

**Alerts do not automatically prove violations.** Triagers must check actual incident facts and authority, classifying findings as benign, authorized exception, policy violation, or security incident.

## 22. Session Termination Conditions and Ending Privileges

An emergency session must not stay open simply because the operator forgot to log out.

### 22.1. Triggers to Monitor

- Incident restored/closed.
- Approved task completed.
- Emergency activation `plannedExpiresAt` reached.
- Actor loses eligibility due to Mover/Leaver, account suspension, or security hold.
- Risk owner/security orders termination.
- Session idle/concurrent-use policy exceeded.
- Credential suspected leaked or misused outside scope.

### 22.2. Closing the Connection Is Insufficient

Distinguish clearly:

| Action | What It May Do | What Still Requires Checking |
|---|---|---|
| **PAM session terminated** | Closes brokered connection | Do direct target sessions remain? |
| **IdP logout / account disabled** | Blocks new authentications per design | Are access tokens/local sessions still valid? |
| **PIM activation expired** | Ends PIM elevation | Does target retain cached permissions/admin sessions? |
| **SCIM role removed** | Removes group/role on supported target | Direct ACLs and other local accounts? |
| **Password rotated** | Invalidates old password if target enforces | Do SSH keys/certs/other tokens remain? |
| **SSH/API key revoked** | Disables one credential | Do open sessions or other grants persist? |
| **Incident closed** | Ends incident tracking | Do emergency accounts and grants still hold privileges? |

**Security closure criteria** require **desired access and effective access to align within mandatory scope**, with open exceptions audited.

## 23. Revoking Stale Tokens and Sessions After Emergency Access

An emergency session can spawn multiple **continuing access paths**:

- Unexpired JWT access tokens.
- Refresh tokens capable of minting new access tokens.
- Local application cookies/sessions.
- Cloud console/CLI session credentials.
- SSH keys, certificates, API keys, or PATs.
- Database connections or tunnels.
- Roles/groups/ACLs modified mid-session.
- Backup credentials or checked-out secrets.

Upon closure, determine:

1. **Which credentials were used, newly issued, or exposed?**
2. **Which sessions remain active at targets, including outside PAM?**
3. **Which roles/entitlements remain and via which grant sources?**
4. **Do Resource Servers check current state or trust self-contained tokens until expiry?**
5. **Can we terminate/rotate/revoke safely without breaking other recovery operations?**

Never assert "immediate logout = all JWTs invalidated." Design verification around the system's actual **token validation/revocation and caching mechanisms**.

## 24. Post-Use Review: Mandatory Review, Not Just Ticket Closure

Post-incident, reviews must be performed by **an independent authorized reviewer per policy**.

### 24.1. Questions to Answer

1. Why was the emergency path activated? Did conditions comply with policy?
2. Who executed, and is actor–account mapping backed by evidence?
3. When did sessions start/end; did they overlap other activity?
4. Did all targets/actions match the incident and approved boundaries?
5. Were scope or privileges expanded; was approval updated?
6. Were any alerts untriaged or logs missing?
7. Were secrets read/changed, or new keys/roles/accounts created?
8. Do policy or infrastructure edits require change management review?
9. Were sessions/tokens/grants/credentials closed or rotated per policy?
10. Is there **readback evidence**, anomaly findings, owners, and exception deadlines?
11. Can recovery paths be improved to reduce future break-glass needs?
12. Did the review uncover fraud, process errors, or audit data gaps?

### 24.2. Separate Service Restoration from Security Closure

**Service restored** is an operational milestone. **Emergency access closed and verified** is a separate milestone. Services may return at 22:00 while a direct grant/credential takes until 22:30 under an approved plan. Disclose pending status openly rather than merging both milestones.

## 25. JML Lifecycle and Emergency Access Eligibility

Ability to use emergency accounts requires an **eligible actor roster**, verified and updated from IAM/HR/VMS and response team governance.

### 25.1. Joiner

New operations hires:

- Complete identity proofing and MFA/credential enrollment per policy.
- **Do not automatically receive break-glass rights** simply for joining IT.
- Added to responder rosters only after training, approval, and role eligibility checks.
- May require drill verification, target scoping, and separation of normal/admin accounts.
- Access before `effectiveAt` is never implicitly allowed just because an account exists early.

### 25.2. Mover

When an SRE transfers to another department:

- Remove privileges enabling **activation of emergency accounts/roles** no longer part of duties.
- Revoke credential/checkout eligibility, PAM/PIM roles, IdP groups, or local emergency mappings.
- Inspect active sessions/tokens or special privileges previously held.
- Hand over on-call duties via **time-bound** exceptions with owners if needed.
- Update designated operators, approvers, and monitoring reviewers.
- Reconcile effective access and ability to re-open sessions post-Mover.

### 25.3. Leaver

When a responder leaves the organization:

- Revoke accounts/personas/eligible roles and active sessions per policy.
- Assess emergency credentials previously known/checked out; rotate or revoke at targets as needed.
- Inspect local accounts, PATs, SSH keys, cloud sessions, direct roles, and secret access.
- Reassign emergency credential custody/monitoring responsibilities.
- Verify **sufficient qualified staff and valid emergency coverage remain** after revocation.
- Preserve readback and evidence that all mandatory paths were blocked.

**Never wait for periodic access reviews** to process Leavers. Authoritative HR/VMS events must trigger JML updates on schedule.

## 26. Session Monitoring for Service Accounts and Workloads

**Emergency access is not always interactive human work.** Automation/workloads may execute recovery jobs, key rotations, deployment rollbacks, or service restarts.

| Attribute | Human Session | Emergency Workload Activity |
|---|---|---|
| **Subject** | Human identity/emergency persona | Workload/service principal |
| **Actual actor** | Human operator | Job, deployment, and initiating human if any |
| **Authenticator** | MFA/passkey/privileged credential per policy | Managed identity, certificate, client credential |
| **Session** | SSH/RDP/browser/PAM | API calls/job runs/token context |
| **Recording** | May include screen/terminal capture | Typically API audits, job logs, traces |
| **Scope** | Action/target/time | API audience, resource, environment, TTL |
| **Owner** | Incident lead and operator | Service owner/technical approver |
| **Closure** | Logout, revoke grants, verify sessions | End job, revoke tokens/secrets/roles as needed |

### 26.1. Link Jobs to Requesters

A `restore-identity-service` job may use a high-privilege service principal. Logs showing only `client_id=svc-recovery` do not answer **who ordered the job, for which incident, and whether it was approved**.

Bind:

~~~text
Incident ID
  -> Requester / approver
  -> Job run ID + deployment version
  -> Workload identity / client ID
  -> API/target action + resource
  -> Logs and recovery outcome
  -> Credential/grant cleanup
~~~

If a job auto-triggers from an approved rule, record the **policy/trigger version**, never fabricating a human actor who did not execute the action.

### 26.2. Workload Owner Becomes a Leaver

The job creator leaving does not mean immediately deleting a production recovery workload. **Transfer ownership, inspect dependencies, and secure/rotate at-risk credentials**, preventing **ownerless privileged service principals** from persisting unchecked.

## 27. Direct Local Emergency Accounts and Shared Credentials

Some systems need **local emergency accounts** because SSO paths can fail. This architectural choice serves **recoverability** while complicating individual attribution.

### 27.1. Reducing Risk When Using Local Accounts

- Maintain clear inventory, owner, purpose, and targets.
- Secure credentials and test periodically.
- Restrict who can access credentials per workflow.
- For checkouts, log actor/incident/timestamp and check-in/rotation workflows.
- Record native target audits and ship logs off-target where available.
- Restrict network/console/host paths to emergency conditions.
- Monitor and alert on direct logins **outside emergency sessions**.
- Perform post-review, credential replacement, and session cleanup per policy.
- Consider migrating shared identities to individual attribution where systems allow.

**A shared password known by multiple people cannot yield perfect attribution** from host logs alone. Capture corroborating evidence and disclose evidentiary limits.

### 27.2. Never "Delete Emergency Accounts" Simply for Low Usage

Emergency paths are designed to be used rarely. Reviews must evaluate **timely usability, authorized holders, credential protection, scope, and monitoring**—not raw `last-login` timestamps.

## 28. Structured Emergency Session Monitoring Policy

Organizations should document:

- Scenarios permitting activation.
- How to verify actors/incidents when IdP or approval services fail.
- Inventory of emergency accounts/roles/targets.
- Monitoring requirements per session type/protocol.
- Minimum log levels, masking, storage, and retention.
- Alert signals, recipients, and triage SLAs.
- Degraded/fallback mechanisms and gap recording.
- Authority to end sessions, revoke access, and coordinate with incident leads.
- Post-use review deadlines, reviewers, SoD, and closeout evidence.
- Drill schedules and JML ownership updates.

### 28.1. Illustrative Policy YAML

~~~yaml
# Educational example, not a product configuration schema.
policyId: emergency-session-monitoring-v1
owner: security-iam-governance
scope:
  allowedPurposes: [identity-recovery, critical-service-restoration]
  privilegedSubjects: [approved-human-responders, recovery-workloads]
  permittedTargets: [registered-critical-systems]
activation:
  incidentReferenceRequired: true
  actorAttributionRequired: true
  timeBound: true
  onNormalApprovalUnavailable: USE_PREAPPROVED_FALLBACK
monitoring:
  minimum:
    - activation-and-authorization-events
    - session-start-and-end
    - target-native-privileged-actions
    - monitoring-health-state
  independentLogPathWhenAvailable: true
  onCollectorFailure: PROTECTED_LOCAL_BUFFER_AND_OUT_OF_BAND_ALERT
  prohibitSecretCaptureWherePossible: true
  gapsRequirePostUseReview: true
alerts:
  - out-of-scope-target
  - unauthorized-privilege-change
  - audit-disable-or-tamper
  - credential-created-outside-incident
  - session-past-approved-end
  - current-operator-ineligible
termination:
  verifyTargetSessions: true
  verifyRolesAndDirectGrants: true
  assessTokenCredentialRotation: true
postUse:
  independentReviewerRequiredByRisk: true
  evidenceAndExceptionsRequired: true
  noAutoCloseOnMissingReadback: true
~~~

This is a **sample statement of control intent**. Verify real capabilities across IAM/PAM/cloud/host products, and set risk thresholds, owners, and deadlines per organizational policy.

## 29. Pseudocode for Evaluating Emergency Session Alerts

This Python example illustrates **reconciling signals against verified context**; it does not auto-grant access or terminate production sessions.

~~~python
# Educational pseudocode, not a production SOC/PAM engine.
def evaluate_emergency_event(event, authoritative):
    issues = []

    activation = authoritative.activation(event["activationId"])
    actor = authoritative.actor(event["actorId"])
    incident = authoritative.incident(event["incidentId"])

    if activation is None or incident is None:
        issues.append("UNVERIFIED_EMERGENCY_CONTEXT")
    else:
        if not incident.is_open_or_authorized_closeout():
            issues.append("INCIDENT_NOT_ACTIVE")

        if not activation.includes_target(event["targetId"]):
            issues.append("OUT_OF_SCOPE_TARGET")

        if not activation.includes_action(event["action"]):
            issues.append("OUT_OF_SCOPE_ACTION")

        if event["time"] > activation.expires_at:
            issues.append("ACTION_AFTER_APPROVED_EXPIRY")

    if actor is None or not actor.eligible_for_emergency_access():
        issues.append("INELIGIBLE_OR_UNKNOWN_ACTOR")

    if event.get("auditTamperSignal"):
        issues.append("POTENTIAL_AUDIT_TAMPER")

    if event.get("monitoringState") == "UNAVAILABLE":
        issues.append("MONITORING_GAP")

    # These are signals for authorized human triage,
    # NOT an automatic finding of violation from alert codes alone.
    return {
        "alert": bool(issues),
        "reasonCodes": issues,
        "requiresHumanTriage": bool(issues)
    }


# Real designs must normalize timestamps/clock skew,
# concurrency/idempotency, trusted source validation,
# logging integrity, policy versioning, and escalation workflows.
# Never treat client-supplied claims as trusted evidence.
~~~

### 29.1. Limitations of This Model

- `activation` and `incident` must come from authoritative sources, never client JSON.
- Events can arrive late or drop; missing events do not prove missing actions.
- Timestamps require proper offset parsing and clock skew checks.
- Triage must check mid-incident approved scope updates.
- Distinguish **subject vs. actor** in delegated/shared-account contexts.
- **Block/terminate** actions must pass through policy and authorized humans/automation.

## 30. Live Monitoring and Risk-Based Response

A live monitoring workflow may include:

1. Session begins; emit event to SOC/on-call.
2. Confirm matching incident and actor.
3. Establish permitted targets/actions.
4. Continuously monitor alerts and monitoring health.
5. Triage unusual actions with incident lead and app owner.
6. Upon compromise indicators or severe abuse, **escalate to security incident response**.
7. Where necessary, authorized personnel **restrict sessions, revoke grants, or isolate targets** via predefined low-impact methods.
8. Save timeline, evidence, and intervention decisions.
9. Post-session, reconcile outcomes and telemetry gaps.

### 30.1. Avoid Two Operational Errors

**Record now, review only later:** risks missing immediate destructive acts. Very high privileges require live **alerts and response paths**.

**Kill every session upon any alert:** risks interrupting valid recovery operations, especially during availability outages. Define **severity/risk policies, verification steps, and intervention authority** clearly.

## 31. Post-Session Evidence Readback

Once the operator says "done," the system should reconcile:

| What to Verify | Reference Source | Why Necessary |
|---|---|---|
| PAM session ended | Session controller/PAM | Brokered session gone |
| Target session ended | Host/DB/cloud/app session state | No live connections bypassing broker |
| Emergency role/grant removed | PIM/IAM/directory/target | Special privileges removed |
| Local account re-secured | Target owner/credential system | Prevents standing access path |
| Credential/key rotation needed? | Secret/vault/target audit | Handles exposed/newly created secrets |
| Tokens/refresh tokens still valid? | Authorization Server/Resource Server | Shrinks residual privilege window |
| Config/policy changes approved? | Change/audit/diff | Avoids leaving risky temporary configs |
| In-session actions matched task? | API/host/cloud audit + incident | Verifies alignment with purpose |
| Alerts triaged? | SIEM/SOC case | Prevents closing with open suspicions |
| Log gaps investigated? | Monitoring pipeline | Never masks missing evidence |
| Emergency account remains governed? | IAM/IGA/JML | Avoids orphaned owners/eligible roles |

### 31.1. Readback Does Not Need to Be Destructive

Do not run destructive commands to prove privileges are gone. Use **permission checks, denied authorization attempts in safe test environments, read-only state queries, or approved simulations** to verify revocation. For sensitive production resources, design **safe negative tests**.

### 31.2. When Readback Is Unreachable

Hold **`PENDING_VERIFICATION`/`EXCEPTION_OPEN`** with an owner, risk, next action, and compensating controls. Never mark `verified=true` just to close an incident ticket.

## 32. From "Logged" to "Audit-Grade Evidence"

A post-review case file should include:

- Incident/activation/session references, subject, and actor.
- Target list, time window, policy/approval.
- Session start/end, log sources, missing data, and data confidence.
- Key actions, config diffs, and outcomes.
- Alert/triage decisions, handlers, and timestamps.
- Credential/role/token/session cleanup and target readbacks.
- Independent reviewer, decision, SoD status.
- Exceptions, owners, deadlines, and risk acceptances if any.
- Retention, integrity evidence, and audit trail of who accessed the case file.
- Lessons learned to improve emergency access workflows.

**Never dump every command or raw recording transcript into a ticket.** Reference protected evidence stores instead to prevent leaking secrets or customer data.

## 33. Practice Scenarios

### 33.1. Scenario A — SIEM Down When Break-Glass Is Needed

**Context:** IdP fails; SIEM also loses connectivity to the production network. On-call is authorized to use an emergency account to restore IdP. Central alerts fail to reach SOC.

**Common mistake:** Grant unlimited privileges without expiry and write "no logs because systems were down."

**Correct approach:**

1. Trigger the pre-designed emergency workflow for monitoring outages.
2. Verify actor/incident via still-working channels; record timestamps and targets.
3. Preserve native host/cloud audits and independent local buffers/logs where possible.
4. Assign an extra observer and maintain controlled logs/correlations.
5. Restrict recovery tasks, track deadlines, and never expand privileges indefinitely.
6. Once SIEM recovers, ship logs with integrity checks and document gaps explicitly.
7. Post-review actions, privileges, sessions, and credentials; open exceptions for missing evidence.

**Lesson:** **Fallback monitoring must be prepared upfront**, never improvised mid-incident while pretending evidence is complete.

### 33.2. Scenario B — PAM Records Screen While Actor Calls API Directly

**Context:** Responder enters a recorded bastion and is authorized to restart one service. Later they use an existing API key to modify a firewall rule; the API call bypasses the recording.

**Mistake:** Reporting "100% of operations recorded" based solely on the PAM video file.

**Correct approach:**

- Inspect cloud/API audits and identify the key.
- Determine whether firewall edits fell within incident scope.
- Trace who held permission to use the key and the credential source.
- Explicitly note PAM recording covered only brokered connections.
- Review API keys, IAM policies, token lifetimes, and direct access paths.
- Upgrade monitoring to join **sessions + API actions** while tightening direct permissions.

**Lesson:** Session monitoring must cover **every path affecting the target**, not just the initial protocol.

### 33.3. Scenario C — Two People Share an Emergency Account

**Context:** `emergency-root` was used by two engineers during a shift. Native host logs show only `root`, hiding who modified a critical policy.

**Correct approach:**

- Reconcile checkout timestamps, incident logs, bastion/network logs, and shift records.
- Do not fabricate attribution to a specific person if evidence is insufficient.
- Document the attribution gap and open an audit finding.
- Improve workflows with individual identities, actor binding, secret checkouts, and session tracking where feasible.
- Re-evaluate whether the shared account remains necessary for recoverability.

**Lesson:** **Accountability cannot rely solely on a shared account name.**

### 33.4. Scenario D — Emergency Session Persists After Incident Closure

**Context:** IdP recovered at 22:00, yet an emergency DB admin session stays active until 23:15; PIM shows the grant expired at 22:05.

**Risk:** Grant TTL failed to stop already-open target sessions.

**Correct approach:**

1. Inspect current target sessions/connections and accountable owner.
2. Assess whether post-recovery work was legitimate; if so, require new approval/scope.
3. Per policy, terminate or restrict sessions and remove related ACLs/roles.
4. Check tokens, keys, and local credentials used by the session.
5. Read back effective privileges and actual denial timestamp.
6. Fix PIM/PAM/target runbooks to prevent recurrence.

**Lesson:** **Grant expiry alone does not prove emergency access stopped working.**

### 33.5. Scenario E — Operator Disables Audit During Recovery

**Context:** To improve server performance during recovery, an operator turns off an audit agent and forgets to turn it back on. SIEM flags missing events while the session ends normally.

**Questions to resolve:**

- Was disabling the agent truly necessary for recovery and approved?
- Did native logs or other monitoring channels continue?
- Is there a complete evidentiary blackout window?
- Was the agent re-enabled and verified working?
- Were any other changes made during the log gap requiring reconciliation?
- What safer audit design prevents operational disruption without disabling telemetry?

**Lesson:** Never assume every audit-disable is malicious, yet **always investigate and verify monitoring restoration**, never brushing it off with technical excuses.

### 33.6. Scenario F — Mover Can Still Activate Break-Glass

**Context:** An transferred out of Platform; the emergency responder group was never updated. During a drill, An opens a Cloud Admin session using the emergency account.

**Correct approach:**

- Reconcile HR/VMS Mover events against eligible roles.
- Revoke obsolete activation privileges.
- Check credentials, PIM/PAM, local accounts, and tokens/sessions.
- Review responder list owners and event-driven sync.
- Record finding and verify An cannot trigger emergency access against policy.

**Lesson:** **Emergency eligibility must follow the JML lifecycle**, never standing permanent access.

### 33.7. Scenario G — Leaver Previously Knew Emergency Password

**Context:** A responder resigns. Their IdP account is disabled, yet a legacy system's local emergency password was never rotated; they had checked it out previously.

**Correct approach:**

1. Identify the target and everyone who ever knew the credential.
2. Assess risk across external reachability, networks, and admin scope.
3. Plan rotation at target, updating vaults and dependent systems.
4. Inspect other sessions/SSH keys/tokens and local logins.
5. Read back that the old credential fails authentication.
6. Verify the emergency path still works for current responders.
7. Log audit and fix Leaver triggers.

**Lesson:** **Disabling IdP cannot revoke a password known by a departed user if the target still trusts it.**

### 33.8. Scenario H — Recovery Automation Creates Persistent Privileges

**Context:** An emergency DB recovery job creates role `recovery_admin` for speed and fails to delete it post-job. No human video exists because a workload ran it.

**Correct approach:**

- Trace job run ID, workload identity, initiator, and incident.
- Inspect target audit/role history to confirm when the role appeared.
- Verify rationale, owner, and duration of the role.
- Remove the role/credential once unneeded without breaking valid dependencies.
- Add mandatory cleanup/TTL and verification into the job runbook.
- Watch for accounts/roles reappearing when similar workflows execute.

**Lesson:** **Emergency automation session monitoring relies on API/workload audits and grant lifecycles**, not PAM screen video.

### 33.9. Scenario I — Recording Captures a Secret

**Context:** During configuration changes, an RDP screen displayed a private key; video was saved in the recording system downloadable by multiple reviewers.

**Correct approach:**

- Restrict view/download permissions on the affected recording.
- Evaluate whether the secret requires immediate rotation/revocation.
- Never send raw video over unprotected email/tickets.
- Redact/copy for audit as feasible and permitted by policy.
- Log everyone who accessed it and exposure scope.
- Improve masking, operational procedures, and retention.

**Lesson:** **Security evidence can itself leak credentials if unprotected.**

## 34. Session Monitoring Quality Metrics

| Metric | Meaning | Pitfalls to Avoid |
|---|---|---|
| **Emergency activation coverage** | % of activations with actor, incident, scope, TTL | Having a ticket doesn't prove the right actor |
| **Session attribution coverage** | % of sessions mapped actor–account–target | Shared accounts may lack full attribution |
| **Monitoring-path coverage** | Protocols/targets/APIs with proper telemetry | PAM recording misses direct API paths |
| **Session start/end completeness** | Sessions with reliable start/end events | Disconnect doesn't always end target sessions |
| **Target audit coverage** | Privileged actions logged by target | Local logs may be alterable by target admins |
| **Log delivery delay** | Time from event to monitoring ingestion | Delayed logs don't mean nothing happened |
| **Monitoring gap duration** | Telemetry blackout window while session active | Never treat missing logs as safe |
| **Alert triage latency** | Time from alert to accountable responder | ACK does not mean resolved |
| **Out-of-scope action findings** | Actions outside incident scope | Check context; avoid hasty conclusions |
| **Policy/privilege changes post-session** | Roles/keys/policies created/edited persisting | Don't check only session logout |
| **Emergency access closure time** | From task completion to verified revocation | Closing ticket ≠ losing privileges |
| **Post-use review coverage** | % of sessions reviewed by authorized independent party | Self-review does not qualify |
| **Credential rotation findings** | Credentials needing post-session rotation and handled | Don't rotate blindly causing outages |
| **Residual access findings** | Tokens/sessions/grants remaining past revocation deadline | Separate verified active vs. unknown |
| **Exception aging** | Exceptions missing evidence or unrevoked | Approved exceptions are not "fixed" |
| **Recording privacy incidents** | Recordings leaking secrets/sensitive data | Capturing more doesn't automatically mean safer |

### 34.1. Coverage Must State Exact Denominators

For example: 100% of sessions **going through PAM** are recorded, while 30% of emergency activity hits cloud APIs directly. Never advertise "100% of emergency access is recorded." Report:

~~~text
PAM sessions recorded:        100% of brokered sessions
Cloud API telemetry covered:  X% of identified API actions
Direct local sessions:        Y% have independent audit
Unattributed shared sessions: Z items under investigation
Verified emergency closure:   W% of completed activations
~~~

X/Y/Z/W must come from real measurements, never guesses. **When inventory is incomplete, state exact inventoried scope.**

## 35. Emergency Session Monitoring Implementation and Post-Review Checklist

- [ ] **Emergency definition:** Defined which incidents permit break-glass, barring routine work?
- [ ] **Actor:** Verified human/workload identity and mapped to target account?
- [ ] **Eligibility:** Responders active in duties, Mover/Leaver updated?
- [ ] **Approval/SoD:** Risk-appropriate activation conditions or independent post-review?
- [ ] **Purpose:** Clear incident ID, objective, and target/action scope?
- [ ] **Time:** Activation/session TTL and early termination triggers?
- [ ] **Least privilege:** Avoided global admin when narrower rights suffice?
- [ ] **Dependencies:** Emergency path independent of the system needing rescue?
- [ ] **PAM/session:** Where broker available, start/end and appropriate recording captured?
- [ ] **Direct paths:** Native auditing for console/API/local logins bypassing PAM?
- [ ] **Cloud/DB/K8s:** Audits for privileged actions, policy/role/secret edits?
- [ ] **Workloads:** Automation carries job ID, service principal, actor/trigger, resource, and owner?
- [ ] **Correlation:** Links actor, incident, activation, session, target, API request, and policy version?
- [ ] **Timestamps:** UTC/offset, clock skew, and log pipeline lag monitored?
- [ ] **Alerts:** Rules for out-of-scope, admin grants, audit disable, sensitive data, TTL, and JML?
- [ ] **Response:** Alerts have owners, priorities, and clear intervention authority?
- [ ] **SOC:** Live observation or risk-aligned response channels available?
- [ ] **Monitoring failure:** Rehearsed degraded modes and fallback channels?
- [ ] **Data gaps:** Missing evidence explicitly recorded?
- [ ] **Integrity:** Logs/recordings protected from modification/deletion by target operators?
- [ ] **Privacy:** No tokens/secrets/passwords logged; viewer permissions and retention enforced?
- [ ] **SoD:** Operators barred from self-reviewing or deleting evidence per policy?
- [ ] **Change tracking:** Every policy, credential, role/account edit in-session recorded?
- [ ] **Session end:** Target sessions terminated, not solely PAM connections?
- [ ] **Tokens/credentials:** Evaluated refresh/access tokens, keys/certs/secrets, and rotation?
- [ ] **RBAC/ABAC:** Remaining permissions match target/tenant/resource and current policy?
- [ ] **IdP/SSO/SCIM:** Disabling/group removal not confused with effective target blocking?
- [ ] **JML:** Joiners trained, Movers stripped of eligibility, Leavers lose known credentials?
- [ ] **Post-use review:** Independent reviewer, evidence, and findings with deadlines?
- [ ] **Readback:** Evidence showing effective access returned to desired state?
- [ ] **Exceptions:** Unverified items carry owners, risks, mitigations, and expiries?
- [ ] **Metrics:** Measures attribution, monitoring coverage, alert latency, residual access, and closure?
- [ ] **Practice:** Rehearsed IdP/PAM/SIEM outages while maintaining justified monitoring?
- [ ] **No shortcuts:** Never `monitoringDown => PERMIT_ALL` or auto-closing without readback?

## 36. Self-Check Questions

**Question 1.** PAM records an SSH session. Does that prove every emergency action was captured?

**Hint:** No. Cloud APIs, local consoles, tokens, databases, or automation may run outside the PAM session; native audits and correlation are needed.

**Question 2.** What distinguishes emergency activation from an emergency session?

**Hint:** Activation authorizes/enables privileges on a valid basis; a session is the live connection exercising them; their lifecycles and durations may differ.

**Question 3.** When SIEM is unavailable, may all admin actions proceed without logs?

**Hint:** No. Pre-approved degraded/fallback monitoring, protected native/local evidence, and gap post-reviews are needed.

**Question 4.** Why can session recordings become a security risk?

**Hint:** They may capture passwords, tokens, secrets, or sensitive data; strict viewer permissions, masking, and retention are required.

**Question 5.** The actor is P-2048 yet target logs show `root`. What data establishes accountability?

**Hint:** Activation, credential checkout, broker/session mapping, incident record, and trusted actor verification sources.

**Question 6.** Incident closed and PIM role expired, yet an admin target session stays live. Has emergency access ended?

**Hint:** Not if the session still exercises unauthorized privileges; perform target readback, terminate sessions, and review tokens/credentials.

**Question 7.** An operator recovering IdP is seen creating a new global admin. Should you immediately conclude an attack?

**Hint:** It is a high-risk alert requiring triage; check purpose, approval, target, and policy. Neither ignore it nor convict from one rule alone.

**Question 8.** An emergency account owner becomes a Leaver, yet the account still reaches local consoles. Why wasn't disabling SSO enough?

**Hint:** Local credentials and accounts can be independent of the IdP; revoke/rotate and verify at the target.

**Question 9.** Why avoid deleting a recovery workload automatically when its creator leaves?

**Hint:** Workloads have separate lifecycles/owners and may remain critical for production; check dependencies, transfer ownership, and secure secrets/rights by risk.

**Question 10.** What issue arises if the post-use reviewer is the same person who used break-glass?

**Hint:** Conflict of interest/SoD violation; assign an independent authorized reviewer per policy.

**Question 11.** Target auditing recorded zero events for 20 minutes. Can you conclude nothing suspicious occurred?

**Hint:** No. That could be a monitoring gap; inspect health, alternate sources, timelines, and document the limitation.

**Question 12.** Why monitor newly created credentials/roles during a session?

**Hint:** They can preserve privileges after session end, creating persistence/residual access.

## 37. Conclusion

**Emergency session monitoring** is an essential control enabling organizations to **recover systems when normal paths fail** while sustaining **accountability, detection of out-of-scope actions, evidence protection, and safe privilege closure**. It spans **actor identification, incident verification, session and target-action monitoring, risk-based alerting, log/recording protection, response intervention, post-incident review, and readback**—far beyond turning on screen recording.

Sound designs distinguish **PAM/SSO from native audits, recording from enforcement, activation from sessions, and incident closure from verified revocation**. When monitoring degrades, rely on **rehearsed fallbacks and disclose evidence limits**, never allowing uncontrolled access. **IAM/IGA, IdP/SSO, SCIM, RBAC/ABAC, PAM/PIM, and workload/service account governance** must coordinate to track what privileges persist at targets.

Within the **Joiner–Mover–Leaver** lifecycle, **new hires** gain emergency rights only when qualified, **Movers** lose obsolete eligibility, and **Leavers** lose necessary accounts, tokens, credentials, and sessions. **A session is security-closed only once remaining privileges are verified policy-compliant and open exceptions have accountable owners.** That is how emergency access monitoring supports resilience while **curbing privilege abuse and residual access**.
