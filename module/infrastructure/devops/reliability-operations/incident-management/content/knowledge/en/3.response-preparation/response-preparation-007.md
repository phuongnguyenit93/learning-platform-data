# Preparing Access Permissions, Emergency Accounts, and Control Mechanisms

> **Chapter:** Response Preparation  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT — Service Incident Management

At 02:13, the organization's centralized login system (SSO) suffers an outage. Customers begin failing to log in; at the same time, on-call engineers cannot open dashboards, access the cloud management platform, or read runbooks because everything depends on the same identity system. One engineer knows how to restore the service but only holds read-only permissions; the person with change permissions is on leave and must approve requests through that very broken SSO. **Without a valid access path, technical capability cannot translate into recovery actions.**

Conversely, granting permanent full-admin rights to every on-call engineer creates severe risks: accidental mistakes, customer data exposure, untraceable changes, or account compromise. Therefore, response preparation must solve **two simultaneous objectives**:

1. **Availability of access:** When an incident strikes, the right person can rapidly use needed permissions to verify, mitigate, and recover.
2. **Security and accountability:** Access is scoped to need, tied to an identified user, appropriately approved, time-bounded, logged, monitored, and revoked.

This lesson explains how to design **standing operational access**, **temporary elevated access**, and **emergency accounts/mechanisms (break-glass)** in the DEVOPS_INCIDENT_MANAGEMENT module. These mechanisms support Incident Command organization, investigation, safe incident handling, emergency communication, recovery verification, and runbook improvement—never bypassing security policies or data protection obligations.

**Learning objectives:**

1. Distinguish identity, role, permission, authentication, session, and access-granting paths in production operations.
2. Build a permission matrix aligned to actual tasks required in detection, investigation, mitigation, and recovery.
3. Design safe just-in-time (JIT) elevation and break-glass mechanisms when SSO, PAM, or related systems are unavailable.
4. Set activation criteria, authorized approvers, authentication methods, expirations, auditing, and emergency access revocation.
5. Prevent risks from over-broad permissions, shared accounts, sensitive data handling, and circular dependencies between response tools and failing systems.
6. Drill the complete chain: **receive alert → gain access → execute authorized measure → record evidence → revoke access → post-use review**.

## 1. Terminology That Must Be Aligned

| Concept | Meaning | Example |
| --- | --- | --- |
| **Identity / Principal** | An entity that can be authenticated and granted rights; human or workload | On-call engineer A, automation service account |
| **Authentication (AuthN)** | Verifying who the actor truly is | Security key, MFA, login via identity provider |
| **Authorization (AuthZ)** | Deciding what an authenticated actor may do | Read logs, roll back deployment, manage keys |
| **Role / Permission** | Set of rights bound to a specific function or operation | incident-observer, deployment-rollback-operator |
| **Session / Token** | Time-bounded session or credential used to access resources | Temporary admin session with TTL and audit |
| **Least privilege** | Grant only the rights and scope needed for the task | Roll back one service, not administer the whole cloud account |
| **Just-in-time access (JIT)** | Temporarily elevated rights when valid need arises, then expired/revoked | 30-minute elevation to recover one cluster |
| **Privileged Access Management (PAM)** | Mechanism to manage privileged access: grant, control, record, revoke | Approve privileged sessions, fetch credentials from vault |
| **Break-glass** | Pre-approved, protected emergency access path when normal paths are blocked | Backup identity independent of the failing SSO |
| **Separation of duties / dual control** | Splitting responsibility and checking sensitive decisions | One person proposes primary DB failover, another authorized person approves |
| **Audit trail** | Evidence sufficient to reconstruct who requested, approved, did what, and the outcome | Request ID, incident ID, principal, role, timestamp, action |

**Key distinction:** An emergency account is not synonymous with an all-powerful root admin account. Depending on architecture, break-glass may be **a backup identity**, **a scoped recovery role**, or **a procedure for accessing specially protected credentials**. The broader the rights, the stricter the activation conditions and controls must be.

### 1.1. Access Permissions Differ from Operational Capability

Someone permitted to view dashboards may lack rights to read logs containing sensitive data. Someone able to run a rollback command may not know whether database migrations are backward-compatible. Conversely, someone with full expertise who lacks an access route cannot recover the system either.

Thus check **all three factors together**:

- **Authorized:** Permissions granted for the right resource and action.
- **Capable:** Trained, equipped with runbooks, and aware of safety preconditions.
- **Reachable when needed:** AuthN, network, devices, tools, credentials, and approval channels still work or have backups.

## 2. Start from Response Tasks, Not Admin Rights

A weak preparation approach asks "who needs administrator rights?". A better way lists **tasks needed during incidents**, then determines least-privilege rights, durations, and authorized roles.

| Incident task | Target to access | Suggested least privilege | Risks to control |
| --- | --- | --- | --- |
| Verify user impact | SLIs, dashboards, synthetic tests | Read telemetry scoped by service/region | Missing segments; data may contain PII |
| Investigate errors | Logs, traces, metrics, live configs | Scoped read, mask/encrypt sensitive fields | Exposing personal data and secrets via logs |
| Verify recent changes | Audit logs, deploy history, feature flags | Read config history and state | Reading wrong environment or missing rollout context |
| Roll back service | Deploy system / cluster | Rollback rights on exact service/environment | Incompatible schema; rollback corrupts data |
| Adjust load limits | Gateway, queue, autoscaler | Rights to tune runbook-permitted parameters | Resource exhaustion or blocking legitimate users |
| Infrastructure failover | DNS, load balancer, database, region | Specific change rights with proper approval | Split-brain, replication lag, data loss |
| Reconcile data | Transaction store, reconciliation tool | Audited verification read, run approved standard jobs | Data exposure, duplicate writes, accidental deletion |
| Revoke exposed credentials | IAM, secrets, key management | Revoke/rotate rights per procedure | Locking live services, cascading outage |
| Update users / partners | Status page, comms tools | Separate draft / approve / publish rights | Publishing unverified or sensitive info |
| Preserve post-incident evidence | Incident tracker, evidence store | Write to audited, retention-managed store | Lost trails or secret leakage |

Permissions are defined as **action + resource + environment + conditions**. For example, "allow rolling back *checkout-api* in *production-region-A* with a valid incident ID and approved session" is far narrower than "production Kubernetes admin".

### 2.1. Three Operational Access Tiers

A three-tier framework clarifies boundaries:

| Tier | Characteristics | When used |
| --- | --- | --- |
| **Controlled standing read** | View dashboards, masked logs, catalog, and runbooks; managed by on-call role | Initial investigation, impact triage, recovery verification |
| **Temporary elevated rights (JIT)** | Granted only on task need; narrow duration and scope; audited | Rollback, config change, targeted resource remediation |
| **Emergency rights (break-glass)** | Backup path when normal mechanisms fail or cannot respond fast enough to major risk | SSO down; PAM blocked; exceptional recovery scenarios |

Not every action in an incident needs break-glass. **Prefer working normal paths** to minimize excess privilege. Break-glass is a controlled exception, never a daily shortcut to avoid approvals.

### 2.2. From SLO/RTO to Access Readiness

If a service has a fast recovery target yet only an on-leave admin holds rights to act safely, the recovery plan is unworkable. When planning recovery, measure **time to obtain appropriate access**, not just command execution time after login.

For example, if regional-loss RTO is 60 minutes, yet mobilizing an approver averages 45 minutes and vault access requires the failing SSO, failover may be infeasible. Drill access-granting, authentication, approval, and data permissions alongside technical failover procedures.

## 3. Role-Based Permission Matrix

A permission matrix prevents both **over-privileging** and **operational gridlock** on shift.

| Role | Read telemetry | Read sensitive logs | App rollback | Data / DB mutation | Approve external comms |
| --- | --- | --- | --- | --- | --- |
| **Service on-call** | Within owned scope | On need and proper rights | Via scoped standing or JIT | Not by default | No |
| **Technical Lead** | Within investigation scope | Per granted rights | Propose / coordinate action | Propose, coordinate with data owner | No |
| **Platform / DB team** | Within owned infra | When role-appropriate | Only on assigned resources | Via controlled workflow | No |
| **Incident Commander** | View impact picture | Not by default | Coordinate/approve per workflow, no auto execution rights | Not by default | Coordinate with Comms per policy |
| **Communications Lead** | Read verified impact | No | No | No | Draft/approve/publish per delegation |
| **Security / privacy** | Per investigation duty | When authorized | Within specialized scope | Separate control mechanisms | Review content touching data/security |
| **Break-glass operator** | On authorized resources | Only when needed | Time-bound, audited special recovery rights | Ultra-sensitive rights with extra controls | Not automatically |

This table is a **design template**, not a mandatory permission policy. In small orgs, one person may wear multiple hats; still record when they are **coordinating**, when **executing**, and who provides independent checks for high-risk changes.

### 3.1. Technical Principles for Granting Access

- **Role-based access control (RBAC):** Bind rights to roles rather than broad manual grants to individuals.
- **Attribute/condition-based controls:** Restrict by resource, environment, duration, incident status, or auth assurance where supported.
- **Just-in-time / just-enough access:** Grant only the time and action set needed to finish the task.
- **Separation of duties:** For high-risk actions, separate proposer, approver, and verifier where feasible.
- **Strong authentication:** Use strong auth, favoring phishing-resistant methods where supported; protect backup credentials proportional to privilege.
- **No shared daily admin accounts:** Never share one admin account for daily shifts; audit trails must tie to individual identities or verified accountability mechanisms.
- **Default deny:** Sensitive rights are never granted just because someone is in a chat channel or knows an internal URL.

## 4. Auditing Dependencies of the Access Path Itself

Operators regularly check availability of customer-facing services while ignoring **their own login and recovery dependency chain**.

### 4.1. Diagram of a Normal Access Path

~~~mermaid
flowchart LR
    USER["On-call / Technical Lead"] --> DEVICE["Approved device & network"]
    DEVICE --> SSO["SSO / Identity Provider"]
    SSO --> MFA["Strong authentication"]
    MFA --> PAM["PAM / JIT elevation"]
    PAM --> TOOL["Cloud / Cluster / DB console"]
    TOOL --> SERVICE["Target service"]
    PAM --> AUDIT["Audit and access alerting"]
~~~

This is a logical path, not a mandatory sequence for every IAM platform. When SSO, private networks, PAM, MFA providers, vaults, DNS, certificates, or logging share a failing region, on-call teams can lose control paths even while traffic-serving infrastructure runs.

### 4.2. Asking About Common-Mode Failures

| Dependency | If it fails, what does on-call lose? | What to prepare |
| --- | --- | --- |
| **SSO / IdP** | Cannot log into dashboards, cloud console, chat, runbooks | Backup identity avoiding shared SPOF, controlled auth path |
| **PAM / JIT approval** | Cannot grant temporary elevation | Independent emergency approval flow or pre-designed backup rights |
| **Secret vault / KMS** | Cannot retrieve credentials needed for recovery | Architecture-aligned recovery plan and protected custody |
| **MFA provider or device** | Authorized person cannot complete AuthN | Pre-registered and tested strong backup auth factors |
| **DNS / VPN / bastion / network** | Cannot reach control plane | Approved, protected alternate admin network path |
| **Cloud control plane / IAM** | Cannot edit configs or grant rights via admin API | Runbook for control-plane outage; know backup limits |
| **Logging / SIEM** | Audit logging lost or delayed | Local/backfill logging per policy; alert on audit disruption |
| **Paging / chat / tracker** | Cannot obtain approvals or reach right holders | Tested alternate comms channels, backup record template |

**Avoid circular dependencies:** If IAM is broken and fixing IAM requires logging in via IAM, the recovery path is dead. Likewise, if emergency keys live inside a vault requiring the failing SSO, it is not truly a backup path.

### 4.3. "Independent" Does Not Mean "Uncontrolled"

An emergency access path must be **sufficiently independent** of expected failure points, yet still enforce strong authentication, scoped rights, monitoring, and named accountability. Never solve an SSO dependency by creating a no-MFA account with a shared password and zero logging.

If full online controls cannot run while monitoring tools are broken, design **compensating evidence, multi-party custody, or pre-approved manual logging and post-incident audits**. The goal is preserving recovery capability without opening an invisible backdoor.

## 5. Designing Just-In-Time (JIT) Elevation

### 5.1. Normal Elevation Flow

~~~mermaid
flowchart TD
    A["On-call identifies operational need"] --> B["Specify incident ID, goal, scope, and duration"]
    B --> C{"Are standing permissions sufficient and safe?"}
    C -->|"Yes"| D["Execute per runbook and existing permissions"]
    C -->|"No"| E["Request JIT with specific role and resource"]
    E --> F{"Passed auth, policy, and proper approval?"}
    F -->|"No"| G["Add evidence or escalate authority"]
    F -->|"Yes"| H["Grant temporary session; audit and monitor"]
    H --> I["Execute approved action; record result"]
    I --> J["TTL expires or task done: revoke / close session"]
    D --> K["Verify effect and update timeline"]
    J --> K
~~~

**TTL (time to live)** is the granted duration of the permission/session. Pick a TTL long enough to do the work, no longer; define how extensions work if tasks overrun. Extending TTL or re-granting must be logged and reviewed, never silently turning temporary rights into permanent ones.

### 5.2. Minimum Fields of a JIT Request

| Field | Suggested content |
| --- | --- |
| **request_id / incident_id** | Links request to incident and coordination record |
| **requester identity** | Actual person needing to act; verified per policy |
| **role / permissions** | Minimal set of actions requiring elevation |
| **resource scope** | Specific service, environment, region, cluster, resource |
| **business justification** | Impact, reason for access, and alternatives weighed |
| **duration / expiry** | Expected duration and expiration timestamp |
| **approver / approval evidence** | Authorized role, timestamp, and approved scope |
| **constraints** | Access point, monitored session, stop conditions |
| **audit reference** | Grant, session, and action logs |
| **revoke / verification** | Who confirmed revocation and checked results |

During urgent incidents, forms must be **short and easy to fill**, without omitting details needed later to reconstruct who changed production.

### 5.3. When JIT Is Not Enough

JIT can fail if approval tools, SSO, PAM, or networks are down. Responders must check:

1. Do **standing read rights** allow continuing investigation meanwhile?
2. Does **someone else already hold valid rights** whose mobilization is faster and lower-risk?
3. Does impact/risk meet **break-glass activation criteria**?
4. Is the break-glass path independent of the failing component?
5. Which authorized role or emergency mechanism will approve and log usage?

Switch to break-glass only with valid cause. Never use it just because "JIT makes me fill out a form" when normal systems work.

## 6. Break-Glass: Rules Before Any Incident

**Break-glass** is prepared, protected, and tested emergency access for situations where normal access paths fail, especially when further delay worsens damage or blocks service recovery.

### 6.1. Reference Activation Conditions

Usage may be permitted when **all** apply:

- **Valid emergency need:** Restoring a critical service, preventing data loss/corruption, isolating a security risk, or running defined recovery tasks.
- **Normal path unavailable or too slow:** SSO/PAM/approval path is down, no valid right-holder responds within support limits, or normal path hits a circular dependency.
- **Clear scope and goal:** Which rights, on which resources, intended action, and how to verify.
- **Recording and control mechanism:** Way to notify authorized roles, alert on activation, preserve evidence, and review afterward.

If compromise or account takeover is suspected, **never casually use emergency accounts inside a suspected environment**. Coordinate with Security to protect credentials, pick safe access points, and preserve evidence.

### 6.2. What Break-Glass Never Permits

- Never use it to skip high-risk change approvals merely because approvals are inconvenient.
- Never share passwords or auth codes across people in chat or calls.
- Never leave elevated rights open and forget to revoke post-incident.
- Never use for routine work, ad-hoc testing, or personal convenience outside approved scope.
- Never disable logging/auditing just for speed when a safe alternative exists.
- Never alter data, privacy controls, or payments outside runbooks and defined authority.
- Never treat "having admin rights" as proof that a recovery step is correct or safe.

### 6.3. Control Layers to Include

| Control layer | Objective | How to apply |
| --- | --- | --- |
| **Identity / custody** | Know who can initialize and who used it | Bind auditable identities; if platform limits force shared emergency creds, log custody and add compensating controls |
| **Independent strong AuthN** | Avoid depending on failing system; resist takeover | Pre-registered backup factor kept under proper protection |
| **Least feasible privilege scope** | Limit blast radius from mistakes or compromise | Recovery roles scoped by account/region/resource where supported |
| **Emergency approval mechanism** | Maintain accountability or compensating checks | Pre-authorization by scenario class, dual control where feasible, immediate notice to IC/Security |
| **Usage time limit** | Prevent indefinite privilege persistence | Short sessions, post-use credential rotation/revocation, stale-session checks |
| **Appropriate immutable audit** | Detect anomalies and reconstruct actions | Login, grant, API-change logs; independent log export where feasible |
| **Immediate alerting** | Never allow silent emergency access | Page Security/IAM and IC whenever activated |
| **Periodic readiness proof** | Account not locked/expired/lost device | Controlled drills in safe environments or scopes |
| **Post-use review** | Confirm valid purpose, zero lingering rights | Reconcile incident ID, logs, and results; rotate creds as needed |

For **ultra-sensitive rights** like cloud account root, key management, or primary DB mutations, apply custody/dual-control, separated privileges, and risk-proportional approvals. Not every platform supports per-command restrictions on root accounts; if broad rights must exist, establish pre-approved **compensating organizational and technical controls**.

## 7. Break-Glass Workflow During an Ongoing Incident

Pre-written workflows keep teams from inventing security rules under pressure. The steps below cover **governance and control**, not instructions for extracting passwords, bypassing MFA, or defeating controls.

### 7.1. Step-by-Step from Activation to Revocation

1. **Verify the situation:** On-call/Technical Lead confirms user impact, normal access blockers, and why emergency rights are needed.
2. **Bind to incident record:** Create or reference an incident ID, recording service, environment, goal, and requester. If the tracker is down, use a controlled backup log.
3. **Evaluate lower-privilege options:** Page an already-authorized owner, use a narrower backup role, or continue read-only investigation if sufficient.
4. **Confirm criteria and authority:** Policy-designated owner checks activation criteria; apply dual-control or emergency approval if required.
5. **Activate prepared access path:** Authorized user employs approved authentication and custody; never pass secrets in broad coordination channels.
6. **Notify and log event:** Trigger break-glass alerts; record timestamp, principal, scope, and rationale. If central logging is temporarily down, apply local logging and backfill.
7. **Execute only authorized actions:** Follow runbooks with pre/post checks, stop/rollback plans, and impact monitors; do not improvise scope expansion.
8. **Verify recovery:** Check user journey SLIs, error/latency deltas, data, and remaining tasks; update IC.
9. **End session, revoke/rotate:** Disable temporary rights, close sessions, rotate credentials if policy requires, confirm no active tokens/sessions outlive need.
10. **Independent post-use review:** Security/IAM and owners reconcile actions against authorized events, inspect anomalies, and log improvements.

Never push Step 9 to "later" where it gets forgotten. **Revoking and confirming zero lingering privilege** is part of completing emergency access, with a named owner and deadline even after customer service recovers.

### 7.2. Role and Decision Sequence

~~~mermaid
sequenceDiagram
    participant O as On-call
    participant I as Incident Commander
    participant A as IAM / Approver
    participant S as Security monitoring
    participant T as Technical operator
    O->>I: Report impact and blocked normal access path
    I->>A: Request break-glass evaluation per policy
    A-->>I: Confirm scope, rights, and mandatory controls
    A->>S: Notify activation, incident ID
    A->>T: Permit access via protected emergency mechanism
    T->>T: Execute per runbook with logging
    T-->>I: Action outcome and recovery verification
    T->>A: End session, request revocation
    A->>S: Send revocation and review evidence
    S-->>I: Anomaly review findings and open items
~~~

This diagram illustrates **responsibilities**, not a strict requirement for sequential steps or distinct individuals in every organization. When primary approvers are unreachable, policy must define **alternate approval paths or conditional pre-authorization** to avoid deadlocks. The IC's power covers coordination and impact triage; the IC **is not automatically authorized to grant root access**.

### 7.3. Emergency Access Request and Usage Log Template

~~~markdown
# Emergency Access Request — INC-2026-0142

Status: REQUESTED
Requested at: 2026-11-20T02:18:00+07:00
Requester: Identity team on-call
Incident: INC-2026-0142 — production login degraded
Verified impact: portion of users unable to create sessions
Blocked normal path: SSO depends on the failing service itself

Goal: restore identity component per approved runbook
Required scope: production region A, designated identity-control resource
Proposed role: emergency-recovery-operator (hypothetical role)
Proposed duration: 30 minutes, re-evaluate if extended
Operational risk: routing changes may affect active sessions
Safety conditions: technical owner checks rollback plan
Approver / alternate path: per active emergency access policy
Audit channel: link to permissioned session and action logs

## Post-use
- Session start/end timestamps:
- Actions taken and change IDs:
- Outcome evidence:
- Rights/session revoked:
- Credential rotation needed: yes/no and owner
- Reviewer and conclusion:
~~~

Role names, resources, and durations are **illustrative data**. Never record passwords, secret keys, OTP codes, or customer data inside this form.

## 8. Privilege Controls by System Type

One generic policy is insufficient: cloud root, primary databases, and public status pages carry different consequences. Add system-specific appendices tied to owners and runbooks.

### 8.1. Cloud Accounts and Infrastructure Platforms

- Separate **read roles**, **resource-scoped deploy/rollback roles**, and **org/account admin roles**.
- Specify production, region, account/subscription; avoid broad cross-account rights unless needed.
- For root or highest privileges, enforce dedicated custody, strong MFA, and platform-supported monitoring/recovery.
- Never rely solely on one federation path if federation itself can fail; test provider-supported recovery paths.
- For failovers or traffic routing, check data, write capability, backup region capacity, and rollback plans before acting.
- Record **before/after state and change IDs**, not just "cluster recovered".

### 8.2. Kubernetes and Workloads

- Scope RBAC by namespace/workload where feasible; restrict cluster-wide or secret-management rights.
- Investigate first using read-only rights: deployment state, events, metrics, masked logs.
- If restart or rollback is needed, use scoped roles and verified runbooks.
- Avoid leaving direct node access or control-bypass paths open by default; if required for recovery, apply separate emergency access rules.
- Verify post-action: rollout state, readiness, error rate, and user journeys—never just Running pod counts.

### 8.3. Databases and Integrity

**Reading status metadata** differs starkly from **mutating production data**. For incidents risking duplicate payments or bad data:

1. Identify the authoritative data store, record scope, and business impact.
2. Favor approved, audited queries/reconciliation jobs minimizing PII exposure.
3. If data must be mutated, follow a plan reviewed by the data owner with verified backups/snapshots and checkability.
4. Evaluate idempotency, transaction order, replication, and downstream consumers.
5. Never bulk-replay transactions with uncertain status just because write access exists.
6. Log approver, script/change ID, scope, and reconciliation outcome.

Crucially, **never equate break-glass rights with permission to bypass data-correctness controls**. Often, safely degrading a feature beats an emergency write that causes irreversible corruption.

### 8.4. Secrets, Keys, and Security Services

- Tie secret access to specific tasks with tight scopes; never allow reading all secrets to debug one service.
- Use prepared rotation/revocation flows, checking impact on workloads using keys.
- When credential compromise is suspected, coordinate with Security to pick clean devices/access paths and preserve evidence.
- Never print tokens, secret values, private keys, or sensitive info into chat, tickets, runbooks, or standard audit logs.
- Post-change, confirm systems accept valid new credentials and old ones are disabled as planned.

### 8.5. Communications and Coordination Tools

Reading incident records differs from **changing severity**, **closing incidents**, **approving external notices**, or **posting to status pages**. Separate roles cleanly: engineers supply facts, Communications crafts messages, and authorized approvers publish externally. Never use an un-audited shared comms account in an emergency.

### 8.6. Vendors and Third Parties

When vendors assist investigations, grant **time-bound, scoped access**, never permanent admin accounts. Define:

- Internal owner accountable for granting and revoking;
- Allowed data/resource scope;
- Approvals, NDAs/contracts, and applicable data-protection constraints;
- Workspace, access duration, and session monitoring;
- Conditions to terminate access once vendor help ends or security concerns arise.

Vendors are not automatically invited to all internal channels or allowed to inspect logs containing customer data.

## 9. A Configuration-Style Emergency Access Control Design

The YAML sample below illustrates policy for a **hypothetical** system and is **not** valid runnable config for any specific cloud, PAM, or IAM tool. It contains no real credentials.

~~~yaml
policy_id: incident-emergency-access
version: "example-1.0"
owner_team: security-iam
operational_partners:
  - reliability-operations
  - platform-engineering
  - data-platform

scope:
  environments: [production]
  service_groups:
    - critical-services
    - shared-platforms

access_modes:
  read_only:
    availability: standing_with_review
    conditions:
      - managed_identity
      - appropriate_logging
  just_in_time:
    availability: request_based
    require:
      - incident_id_or_approved_change
      - named_requester
      - scoped_resource_and_role
      - approval_per_risk_level
      - session_audit
    default_ttl_minutes: 30
    maximum_ttl_minutes: 60
    renewal_requires_review: true
  break_glass:
    availability: exception_only
    conditions:
      - credible_urgent_recovery_need
      - normal_access_unavailable_or_inadequate
      - scope_documented
    authentication: approved_independent_strong_method
    approval: preauthorized_conditions_or_emergency_dual_control
    immediate_notifications:
      - security-iam-duty
      - incident-command-duty
    allowed_role: emergency-recovery-operator
    audit_required: true
    post_use_review_required: true
    access_termination_required: true
    credential_rotation: per_account_policy

restrictions:
  do_not_store_secrets_in_incident_record: true
  vendor_access_requires_separate_approval: true
  data_mutation_requires_data_owner_control: true
  public_communication_requires_comms_authority: true
  no_auto_grant_based_on_alert_severity_alone: true

fallback:
  if_sso_unavailable: approved_independent_identity_path
  if_pam_unavailable: approved_emergency_custody_workflow
  if_incident_tracker_unavailable: controlled_offline_record_and_reconcile
  if_audit_pipeline_delayed: approved_local_evidence_and_post_reconciliation

post_use:
  owner: security-iam
  checklist:
    - end_privileged_session
    - revoke_temporary_grants
    - rotate_credentials_if_required
    - check_for_unexpected_actions
    - confirm_recovery_evidence
    - reconcile_emergency_audit_records
    - create_follow_up_actions

review:
  on_team_change: true
  on_platform_change: true
  after_each_break_glass_use: true
  scheduled_review_days: 90
  exercise_required: true
~~~

**Implementation notes:** The 30–60 minute TTLs and 90-day review cycle are **design examples**, not universal standards. A root-level account cannot share the exact same mechanism as dashboard read access; classify risk levels, feasibility, and post-use checks separately. **allowed_role** must map to real permissions reviewed by resource owners.

## 10. Auditing, Abuse Detection, and Trail Recovery

A strong break-glass path achieves two things: **legitimate responders can use it when needed**, and **every use is detected and auditable**.

### 10.1. Events to Record

| Event | Required data |
| --- | --- |
| Access request | Request ID, incident ID, requester, goal, scope, duration |
| Approval or conditional trigger | Authorized person/mechanism, time, rationale, exception conditions |
| AuthN and session open | Identity, auth method, timestamp, permitted source |
| Grant or unlock | Role, resource, environment, validity window |
| Privileged action | Principal, action, resource, timestamp, outcome, change ID link |
| Unexpected activity | Out-of-scope access, action unlinked to incident, auth failures, anomalous attempts |
| Access end | Logout/session termination, revoke/rotation, and check for lingering tokens |
| Post-use review | Reviewer, findings, remediation actions, closure confirmation |

Audits should use **standardized timestamps**, preserve integrity, and separate log-editing rights from the operator where possible. Retention, storage, and viewing follow organizational policy. Never invent legal retention timelines without verifying applicable requirements.

### 10.2. Spotting Anomalous Usage

Signals Security/IAM must evaluate include:

- Emergency accounts used **outside approved incidents or drills**.
- Access from unapproved devices, locations, or channels.
- Elevation exceeding requested resources or unusual session extensions.
- Bulk queries/reads of sensitive data unrelated to recovery.
- Attempts to disable logging, mint new credentials, make broad IAM changes, or alter security policies.
- Account activity after reported session end or incident closure.

An anomaly signal **does not prove wrongdoing on its own**; investigate with context and evidence. Still, break-glass activation must emit prominent events never buried beneath thousands of routine ops logs.

### 10.3. When Central Logging Also Fails

If the audit pipeline is disrupted, teams should not blindly disable controls and operate untraceably. Policy must define:

1. Which actions **must stop** without minimum logging capability.
2. Which essential recovery actions are allowed under approved emergency rules with **compensating controls**.
3. Where protected backup event logs are written, who holds custody, and how timestamps are verified.
4. How to backfill and reconcile against system logs once platforms recover.
5. Who owns post-incident review and anomaly assessment after logging returns.

**Never claim "full audit exists"** when only manual notes exist. Document gaps, compensating sources, and residual risk.

## 11. Connecting Access Permissions to Incident Command

Major incidents create authority clashes if roles are not settled beforehand. An IC may direct the Technical Lead to mitigate, yet **technical approval and access grants** follow policy-designated roles.

| Decision | Primary responsibility | Coordination requirement |
| --- | --- | --- |
| Declare incident, triage severity | Policy-authorized role; IC coordinates | Grounded in user impact and risk |
| Mobilize authorized specialists | IC / Duty Coordinator | Service owner, IAM/Security as needed |
| Request JIT elevation | Operator / Technical Lead | Approver for target resource/risk |
| Activate break-glass | Role defined in emergency access policy | IC knows scope; Security/IAM alerted/controlling |
| Execute controlled rollback | Technical operator within granted rights | Technical Lead/owner assesses safety |
| DB failover or sensitive data mutation | Domain-authorized owner | Special approval, consistency & impact checks |
| External publication | Communications authority | IC supplies verified facts |
| Close privileged session | User + IAM/PAM per procedure | Evidence of revoke/rotation and review |
| Confirm service recovery | IC based on owner evidence | User SLIs, data, backlogs, affected scope |

### 11.1. Shift Handoff While Temporary Access Is Active

Suppose responder A holds a 30-minute JIT grant with 10 minutes left before shift change. Never pass a token to responder B to keep using as a shared session. The workflow requires:

1. Record action state, risks, and A's session expiry.
2. Hand off tasks with **B's confirmation** in the incident record.
3. If B needs to continue, B requests access under **their own identity** with appropriate scope and duration.
4. A closes their session and confirms zero unneeded rights remain.
5. IC tracks recovery continuity and verifies no overlapping production edits.

Personal privileges must never be "handed off" by sharing credentials or accounts.

### 11.2. Access Rights in Emergency Communication

Communications staff may need impact summaries and status without reading sensitive logs or holding cloud admin rights. Likewise, engineers with rollback access do not automatically publish partner notices. Separating these early avoids both **missing needed rights** and **over-exposing sensitive data** as more people join an incident.

## 12. Illustrative Scenario: Identity Outage Cuts Off Recovery Paths

### 12.1. Context

A SaaS platform uses a shared identity provider for customer login and internal ops tools. At **02:13**, user login success drops from ~99% to 65% in one region. Internal dashboards and cloud consoles require the same SSO, blocking new on-call logins. Platform has a pre-designed emergency path, though it has never been drilled alongside the approval workflow.

**Dual risk:**

1. Users cannot log in — product impact requiring severity triage.
2. Responders struggle to access tools — limits recovery capacity and risks prolonging the outage.

### 12.2. Applying the Workflow

| Illustrative time | Decision | Controls and evidence |
| --- | --- | --- |
| **02:13** | Login journey alerts; on-call verifies via still-accessible signals | Record timestamp, affected segment, and confidence |
| **02:16** | Declares incident per policy; mobilizes IC, Identity owner, IAM/Security duty | Create incident ID and open working coordination channel |
| **02:18** | Confirms SSO also blocks ops access | Document blocked tools and shared dependency |
| **02:20** | Checks remaining normal access options; evaluates break-glass criteria | Do not jump to emergency accounts merely for convenience |
| **02:23** | Authorized role approves emergency access scoped to Identity recovery | Log approval/conditions, principal, role, TTL, notify Security |
| **02:25** | Operator runs approved runbook via permitted emergency path | Record change ID, action, before/after state, and risks |
| **02:32** | Login SLI improves; continues checking affected regions and sessions | Do not declare full recovery from one green pod |
| **02:45** | End-to-end auth flow stabilizes; normal access works again | Test user flows and admin tools; verify recovery |
| **02:48** | Ends emergency session, revokes/manages credentials per policy | Log completion; Security/IAM conducts review |
| **Post-incident** | Reviews why emergency path went untested and any lingering SSO ties | Action items fixing runbooks, drills, and backup access |

Timestamps and percentages are **hypothetical training numbers**. Severity cannot be deduced from login rate alone; weigh user count, contracts, data, scope, and policy.

### 12.3. What Happens When Controls Are Weak?

**Case A — Emergency account stored in an SSO-gated vault.** On-call cannot fetch credentials; the "backup" exists on paper yet fails in practice. Design and test **emergency path dependencies**.

**Case B — Someone pastes the emergency password into chat.** Cannot attribute who ran which command, and credential exposure spikes. Enforce protected custody and approved identity/auditing, **never secrets in broad channels**.

**Case C — On-call holds root and edits IAM and network simultaneously.** One action masks causes and widens blast radius. Enforce least scope, Technical Lead, sequential changes, and per-step checks.

**Case D — Service recovers yet the emergency session stays open.** Privilege outlives need, expanding attack surface. Confirm revocation/rotation and final review rather than only closing the customer ticket.

**Case E — Logging failed yet the report claims "fully audited".** Post-incident review misses actions. State gaps explicitly and reconcile compensating evidence once logs return.

## 13. Drilling Access and Break-Glass Plans

A documented workflow is insufficient; prove **it works when real dependencies break**. Drills must be approved and designed to avoid unnecessary production disruption.

### 13.1. Testing Tiers

| Test level | What is verified | Safety bounds |
| --- | --- | --- |
| **Static config review** | Every critical service has owner, recovery role, approver, audit source, backup route | Inspect metadata only, grant no live access |
| **Normal on-call check** | Can responders open dashboards, logs, runbooks, and request JIT for right resources? | Use read-only or approved harmless actions only |
| **SSO/PAM outage tabletop** | Responders know activation criteria, backup credential source, and approvers | Never expose real secrets in meetings |
| **Controlled break-glass drill** | AuthN and grant paths actually work, alerts/audits fire, revocation works | Use sandbox resources or controlled read-only actions if valid |
| **Logging outage drill** | Backup evidence workflow works and backfills | Never turn off production auditing just to test |
| **Shift handoff** | Incoming responder gains access under own identity; outgoing revokes | Never share sessions/tokens |
| **Multi-team game day** | IC, owners, IAM, and Security coordinate during shared dependency outage | Explicit stop conditions and approved scope |

### 13.2. Sample Tabletop Session

**Roles:** Identity on-call, backup IC, IAM duty, Security duty, Technical Lead, and Scribe.

**Injects:**

1. **SSO disruption:** Login SLI drops while dashboards fail to open. Ask what participants can still verify when normal tools are blocked.
2. **JIT unavailable:** PAM requires auth via the broken SSO. Ask whether backup paths are truly independent and who can authorize them.
3. **Primary approver unresponsive:** Test conditional pre-authorization or backup approvers, timers, and escalation rules.
4. **Over-broad emergency role:** Participants notice access across unrelated accounts. Ask how to bound actions, add compensating controls, and fix post-drill.
5. **Data edit requested:** Someone proposes patching production records to "clear errors". Ask about correctness checks, data owner, and authority.
6. **Central logs delayed:** Session is active yet SIEM shows no events. Ask for backup evidence and which actions must wait.
7. **Service recovers:** Login SLI normalizes, emergency rights remain active. Ask session termination rules and who verifies revocation.
8. **Handoff:** On-call ends shift with 8 minutes left on JIT. Ask how the incoming responder obtains fresh access under their own identity.

**Evaluation approach:** Never score based on whether participants "know the emergency password"; the goal is **knowing the workflow, proving usability, and protecting credentials**.

### 13.3. Data to Record After Drills

- Could responders locate procedures using still-working documentation?
- Was the emergency path independent of simulated broken dependencies?
- Did granted rights match scope and TTL? Any over-privilege or role conflicts?
- Were approvers/executors identifiable, and did Security alerts fire?
- Was audit sufficient to reconstruct goal, actions, and outcome?
- Could sessions/credentials be revoked and checked for lingering tokens?
- Did time from request to usable access fit recovery targets?
- Which steps need training, runbook fixes, or IAM architecture changes?

If a test fails, create action items with **owner, risk-based priority, due date, and re-test evidence**, not just a vague note.

## 14. Metrics for Safe Access Readiness

| Metric | Calculation / check | Context for interpretation |
| --- | --- | --- |
| **Operational access coverage** | % of critical services with confirmed read roles, JIT actions, and approvers | Does recovery of any service depend on one person? |
| **Emergency path coverage** | % of key recovery flows with backup plans when normal AuthN/PAM fails | Do emergency paths share SPOFs? |
| **Time to valid access** | From identifying need to operator holding properly scoped session | Slow due to provisioning, approval, device, or network? |
| **Properly scoped grant rate** | JIT/break-glass requests matching resource, role, TTL / total audited requests | Is there over-privilege? |
| **Audit completeness rate** | Privileged sessions linking request/incident, actions, termination / total sessions | Are there blind spots to fix? |
| **Post-use revocation time** | From task completion to rights/session fully inactive | Are privileged sessions lingering? |
| **Successful alert trigger rate** | Emergency access uses alerting designated teams / total uses | Can misuse or compromise be detected? |
| **Post-use review completion** | Emergency sessions reviewed and actions closed / total emergency sessions | Are issues recurring? |
| **Drill quality** | Tests completing full chain: access, audit, safe execution, revocation | Reproducible without the system designer? |
| **Unresolved circular dependencies** | Recovery paths still tied to the very service needing repair | Which dependencies to break first? |

Targeting only "fastest possible access" creates pressure to drop controls. Evaluate **speed alongside proper scoping, auditing, revocation, and user recovery**. Likewise, never use break-glass usage count as an individual KPI: low usage might reflect effective JIT, or fear of reporting access gaps.

## 15. Governance and Maintenance Process

### 15.1. Owners and Access Lifecycle

| Group | Responsibility |
| --- | --- |
| **Service Owner** | List recovery tasks needing access, who is on-call, and potential blocking dependencies |
| **Platform / IAM** | Design roles, JIT grants, identities, TTLs, revocation, backup reachability |
| **Security** | Assess risk, monitor emergency usage, audit, and post-use reviews |
| **SRE / Incident Management** | Connect access policies to severity, IC, runbooks, and drills |
| **Data / Business Owner** | Approve risks touching data, payments, or business obligations |
| **Risk / Compliance / Legal** | Advise on retention and control obligations under applicable rules |

Trigger proactive reviews whenever:

1. Staff change teams, leave, change on-call roles, or lose auth devices.
2. Services split/merge, change regions/cloud accounts, or add databases.
3. SSO, PAM, vault, bastion, network, or logging tools change.
4. A runbook demands an action lacking matching permissions.
5. Incidents/postmortems uncover slow access, over-privilege, or broken emergency paths.
6. Security/privacy policies or contractual duties change.

Standing, JIT, emergency, and vendor access should be reviewed **by risk level**, not merely on one generic annual calendar.

### 15.2. Where Must Information Live?

- **Service catalog:** service_id, owner, critical ops tasks, and links to access runbooks.
- **IAM / PAM:** actual roles, permissions, grantees, AuthN rules, TTLs, approve/revoke logic.
- **On-call directory:** routes to reach approvers and backups; never store credentials in directories.
- **Runbooks:** preconditions for using access, safe steps, scope, and recovery checks.
- **Incident tracker:** rationale, decisions, request/session references, outcomes, and post-use reviews.
- **Audit / Security monitoring:** login, elevation, action, and anomaly events.

Avoid maintaining conflicting copies. Guidance docs should **point to live permission sources**, never containing manually updated passwords, tokens, or secrets.

## 16. Common Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Granting permanent admin to all on-call staff | Expands blast radius from mistakes or compromise | Scoped read, per-resource JIT, break-glass for exceptions |
| Break-glass requires the very failing SSO | Unreachable when needed most | Analyze emergency dependencies and drill independently |
| Storing emergency passwords in wiki/chat | Credential exposure, lost attribution | Protected custody, access controls, and auditing |
| Emergency account without MFA or audit | Easy takeover with zero evidence | Strong auth, alerting, and compensating controls |
| No backup approver | Major incident stalls waiting on one person | Alternate approval paths or conditional pre-authorization |
| Emergency role always has org-wide root | One mistake causes widespread impact | Scoped roles, special controls for highest privileges |
| Granted permissions without runbooks | Wrong or out-of-bounds changes | Train/test safe actions and permissions in one workflow |
| Missing change IDs, outcomes, or executors | Postmortem cannot reconstruct actions | Timeline with actor, approval, audit ref, and verification |
| Closing incident yet forgetting to revoke sessions | Privileges persist past need | Revoke/rotation checklist with owner/due date |
| Sharing sessions/tokens on shift handoff | Unclear attribution, higher risk | Incoming responder authenticates and requests own grant |
| Using DB rights to "quick-fix" data directly | Duplicate charges, data loss, hard reconciliation | Separate data-mutation approval and correctness checks |
| Assuming full audit while SIEM is down | Unexplained blind spots | Log gaps, compensating evidence, and backfill reconciliation |
| Drilling only technical steps, not access paths | Recovery works on paper yet fails live | Game days covering AuthN, approval, access, audit, revoke |

## 17. Practical Exercise

**Context:** A medical booking system includes Appointment API, Identity, Slot Database, Payment Adapter, Notification Worker, and cloud admin tools. Staff use SSO for dashboards, tickets, chat, and PAM. Appointment on-call holds metric read rights but needs JIT to roll back. Slot Database allows writes only by Data Platform. The organization has one overly broad emergency account untested for six months.

Three events occur overnight:

- **A — 02:05:** Region A user logins fail; internal SSO simultaneously stops issuing new on-call sessions.
- **B — 02:10:** Appointment API reports DB commit errors; evidence shows some bookings were paid without receiving appointment codes.
- **C — 02:20:** IAM/PAM recovers, yet a break-glass session remains open and primary on-call is nearing shift end.

**Tasks:**

1. Build a minimal role matrix for Appointment on-call, Identity owner, Data Platform, IC, IAM/Security, and Communications. Distinguish reading telemetry, app rollback, data mutation, and public notices.
2. Diagram the chain **on-call → SSO/MFA → PAM → admin tools** and mark potential circular dependencies in scenario A.
3. Define exact conditions to **consider break-glass**, plus when to stick to normal paths or summon an already-authorized person.
4. Draft an **emergency access request** with incident ID, requester, scope, goal, TTL, approver, evidence, and revocation criteria; use no real credentials.
5. For scenario B, explain why **having DB write access does not authorize ad-hoc data edits**. Propose idempotency checks, transaction reconciliation, and approval controls.
6. For scenario C, show how to hand off shifts without sharing tokens, terminate the emergency session, and prove revocation.
7. Design alerts for emergency accounts used outside incidents or out-of-scope broad permission edits.
8. If SIEM is also down, write a compensating evidence plan and stop conditions for high-risk actions.
9. Propose a safely scoped game day testing access paths during SSO loss and post-use review steps.
10. Pick at least five KPIs evaluating speed and **safety** of access workflows without using KPIs to blame individuals.

**Self-check hints:**

- Incident A clearly illustrates a **circular dependency** between product and recovery tools; break-glass paths must be tested as sufficiently independent.
- Incident B carries **data integrity and duplicate transaction** risks; do not edit production rows or retry charges while status is unclear.
- Incident C requires **revoking the old session**, the incoming responder requesting access under their own identity, and IAM/Security reviewing privileged events.
- IC coordinates decisions and severity, without automatically holding all technical or publishing powers.
- Logs must separate request, approval, action, outcome, and revocation; never post tokens, passwords, or patient data in broad channels.

## 18. Acceptance Checklist for Incident Access Readiness

- [ ] **Task-and-permission matrix** exists for critical journeys/services, distinguishing read, ops actions, and data mutation.
- [ ] Standing rights follow **least privilege**, JIT handles elevated tasks, and break-glass covers approved exceptions.
- [ ] **Owners, approvers, IC, IAM/Security, executors, and reviewers** are defined per action class.
- [ ] Admin login paths analyzed for dependencies on **SSO, MFA, PAM, vault, network, DNS, cloud control plane, and audit**.
- [ ] Emergency mechanisms are **sufficiently independent of target failure points**, yet retain strong AuthN, scoping, and controls.
- [ ] Emergency accounts/credentials are **protected under custody**, never stored in chat/wikis or shared as tokens across shifts.
- [ ] Clear criteria govern **break-glass activation, alternate approvers, alerting, and monitoring**.
- [ ] Every privileged request links **incident ID, goal, scope, TTL, authority, and audit reference**.
- [ ] Runbooks detail **safety preconditions, action bounds, and recovery checks**; access rights never replace data-risk approvals.
- [ ] Closure includes **session/privilege revocation, credential rotation when required, state checks, and independent review**.
- [ ] Plans cover **SSO/PAM/secret vault/logging/pager** outages without ad-hoc uncontrolled access.
- [ ] Vendor access and sensitive data permissions are governed separately with bounds, expirations, and revocation.
- [ ] Practiced **standing reads, JIT elevation, controlled emergency access, auditing, revocation, and shift handoffs**.
- [ ] Weaknesses feed into **blameless postmortems** with owners/due dates and re-tests.
- [ ] Recovery is declared only with **user-journey and data evidence**, never simply because an operator managed to log in.

**Key takeaway:** Response-ready access does not mean "everyone always holds maximum privileges". It means **the right role-holder can authenticate, receive scoped permissions for the needed work, act safely, leave an audit trail, and revoke access afterward**—even when part of the identity infrastructure is failing. That foundation enables fast Incident Command while safeguarding systems, data, and user trust.
