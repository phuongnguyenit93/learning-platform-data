# Accountability in IAM: Tracing Actions and Establishing Responsibility Across the Identity Lifecycle

**Accountability** in Identity and Access Management (**IAM**) is the ability to **determine which person or system is responsible for granting, using, modifying, and revoking access**, while providing trustworthy evidence to verify, explain, and act on those decisions. Knowing merely that an action "happened" is insufficient; the organization must know **which subject, on whose behalf, using which permission, on which resource, approved by whom, when, and with what outcome**.

Within **Identity Lifecycle Management** under the **Joiner–Mover–Leaver (JML)** model, accountability spans verifying a person at onboarding, provisioning accounts and permissions via IdP/SCIM, SSO authentication, RBAC/ABAC role updates, and revocations at departure. In particular, it helps uncover and explain **residual access**: which permissions stay active, how they were granted, who is accountable for fixing them, and when revocation was confirmed.

A system letting employees log in personally without recording who granted `ADMIN`, what it is used for, or when it expires becomes nearly impossible to investigate. Accountability turns IAM policy concepts into **responsibility verifiable through events, state, and evidence**.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain accountability in IAM and distinguish it from **authentication**, **authorization**, **auditing**, **responsibility**, and **non-repudiation**.
2. Identify accountable parties: users, requesters, approvers, resource owners, administrators, automated services, and operations teams.
3. Design mechanisms to **attribute actions to stable identities** across IdP, SSO, local accounts, sessions, and APIs.
4. Model evidence chains across granting, adjusting, using, reviewing, and revoking entitlements in JML.
5. Handle traceability for **delegation, controlled impersonation, privileged accounts, service accounts, and background jobs**.
6. Structure useful audit records while protecting integrity, restricting access, and avoiding secret leakage in logs.
7. Design detection for orphaned access, out-of-band grants, and drift between the IdP and target apps.
8. Propose tests and operational metrics to evaluate IAM accountability.

## 2. How Does Accountability Differ from Commonly Confused Concepts?

| Concept | Core Question | Example |
| --- | --- | --- |
| **Identification** | Which subject is this in the system? | Stable identifier `P-1842`. |
| **Authentication** | Is there sufficient proof of control over the account's auth factor? | SSO login via passkey/MFA. |
| **Authorization** | Is the subject allowed to perform this action on this resource? | Allow `invoice:approve` in tenant A. |
| **Accounting / Auditing** | What events and decisions occurred? | Log timestamp, action, resource, outcome. |
| **Accountability** | Who must explain/answer for it, and what evidence proves the decision/action chain? | Tracing both the approver and executor of an approval action. |
| **Non-repudiation** | Is evidence strong enough that a party cannot plausibly deny a specific action? | Digital signature or auth evidence engineered to required assurance. |

**Having logs does not automatically equal accountability.** If logs say only `user=admin`, you cannot tell which human used the shared account or how that access originated. If a job runs under a service account, knowing only the job name fails to show who owns the workflow or approved sensitive actions.

**Accountability also does not equal non-repudiation.** Application logs aid investigations and accountability, yet a single log line is not conclusive legal or cryptographic proof that a specific human pushed the button. Evidentiary strength depends on authentication method, session-binding quality, data integrity, and chain of custody.

## 3. Four Questions Every Significant Action Must Answer

An IAM record is valuable when it answers four groups of questions:

1. **Who and in what capacity?** Real subject, technical identifier, role, relationship type, tenant, originating account, delegated account.
2. **Which action and which object?** Operation type, permission used, resource, scope, affected record.
3. **Why allowed and approved by whom?** RBAC/ABAC policy, work ticket, approver, expiration, access conditions.
4. **What actually happened?** Allow/deny decision, business state, changes in target app, timestamps, and post-verification evidence.

Example when an accountant approves an invoice:

| Element | Data to Locate |
| --- | --- |
| Actor | Stable subject ID and IdP issuer. |
| Session used | Session reference, qualifying authentication method, auth timestamp. |
| Action | `invoice:approve`. |
| Resource | Invoice `INV-409`, tenant A, version number at approval time. |
| Effective access | Role `FINANCE_APPROVER`, tenant A scope, monetary limit, SoD. |
| Grant basis | Access request/campaign, approver, effective date. |
| API decision | ALLOW/DENY, policy ID, and reason. |
| Business outcome | Invoice approved or rejected, transaction commit timestamp. |

With this data, auditors can distinguish **properly granted access used in the wrong context** from **over-provisioned access** or an **API authorization bug**.

## 4. Assigning Clear Responsibility: Request, Approval, Execution

Accountability requires governance, not merely delegating logging to engineers. Each step involves one or more roles; depending on org structure, one team may wear multiple hats.

| Role | Typical Responsibility | Evidence to Retain |
| --- | --- | --- |
| **Authoritative source** (HRIS, contractor mgmt) | Confirms employment, effective dates, role changes, and contract end. | Source record, source ID, event timestamps/version. |
| **Direct manager** | Validates business need and duty changes. | Justified request, confirmation of needed scope. |
| **Resource / Data Owner** | Approves who accesses resources and at what scope. | Approvals, classification rules, access review outcomes. |
| **IAM / IGA Operations** | Manages role catalog, provisioning, deprovisioning, reconciliation. | Jobs, policies, versions, per-application outcomes. |
| **Application team** | Enforces API permissions and protects audit logging. | Authorization decisions, operation outcomes, target data. |
| **PAM / Privileged Access Owner** | Governs privileged access, JIT, break-glass. | Approvals, expirations, privileged sessions, post-audits. |
| **Operations / SOC** | Detects anomalies, investigates incidents, coordinates response. | Alerts, incidents, timelines, containment decisions. |
| **Audit / independent assessment** | Verifies evidence and control effectiveness. | Findings, drift reports, remediation actions. |
| **Workload owner** | Confirms service account purpose, scope, and lifecycle. | Workload inventory, owner, credentials/roles, deployment version. |

A **RACI** model (*Responsible – Accountable – Consulted – Informed*) helps eliminate ownership gaps. Still, diagrams do not replace evidence: marking someone "Accountable" on paper without approval, attestation, or drift-remediation workflows falls short.

### 4.1. Responsibility Split Example for Sensitive Access

Suppose employee A requests payroll export access for 24 hours:

- **Requester:** A supplies business reason and scope.
- **Manager:** confirms job necessity.
- **Data owner:** approves access to payroll data.
- **IAM:** activates the time-bounded entitlement.
- **Application:** enforces permission and logs each export.
- **Owner / audit:** reviews grant and usage as needed.

If unauthorized data exfiltration occurs, the organization can pinpoint **an approval error, provisioning bug, enforcement flaw, or abuse of authority** instead of looking solely at a login username.

## 5. Attributing Actions to Stable Identities and Specific Sessions

To establish accountability, IAM needs a trustworthy chain from **real subject** to **technical account**:

```mermaid
flowchart LR
    HR[HRIS or authoritative identity source] -->|Source record| ID[Stable person/workload ID]
    ID -->|Identity correlation| IDP[IdP account / subject]
    IDP -->|SSO authentication| SESSION[Session or token]
    SESSION -->|API action| APP[Application event]
    APP --> AUDIT[Audit trail]
    IDP --> AUDIT
    HR --> AUDIT
```

### 5.1. Why Not Use Email as the Audit Key?

Emails and display names change. Addresses can be recycled under org policy; aliases collide or transfer. If logs record only `lan@example.org`, email changes make historical event tracing ambiguous.

Use a stable, non-reusable internal identifier mapped back to the subject. With federated sign-in protocols, understand **subject namespaces**: two different IdPs can issue the same `sub` string to two different humans. Correlation typically requires **issuer + subject** or an equivalent verified identifier.

### 5.2. Sessions and Devices Do Not Prove Absolutely Who Sits at the Keyboard

Sessions can be hijacked, devices shared, or credentials leaked. Session logs prove an **account/credential executed the request**, not conclusively that the identity owner physically clicked the button.

To increase assurance, require phishing-resistant MFA, bound session lifetimes, use step-up authentication for critical actions, verify device posture, and monitor sessions. Assurance must match risk and system capability.

### 5.3. Which Identity to Log When Services Call on a User's Behalf?

In `frontend → API A → API B → database`, logging only `service-account-B` loses the originating caller. For **on-behalf-of** operations, trace:

- **End-user subject:** who initiated the business request.
- **Delegated / acting identity:** which service directly called the target API.
- **Delegation context:** authorization source, permitted action, and scope.
- **Correlation ID:** reference linking steps together.

Never trust a client-asserted `requestedByUserId` field without verification. Each hop must bind context to trusted tokens/credentials and enforce appropriate permissions.

## 6. Accountability in Joiner – Mover – Leaver

### 6.1. Joiner: Why Were This Identity and Access Created?

When newcomers join, accountability starts with **verification source and grant rationale**. Evidence should show:

1. Authoritative source confirming relationship and start date.
2. Which subject the source record mapped to, and duplicate checks run.
3. Who or which policy created the IdP account.
4. Which baseline roles/entitlements were assigned and by what rule.
5. Which special privileges received separate authorized approval.
6. How SCIM/API provisioning created and synced groups/rights per target.
7. Whether accounts and permissions became usable or hit errors needing remediation.

For example, a new support hire receives `SUPPORT_AGENT` from the standard catalog. Logs should identify **which policy and version** drove the assignment. If `CUSTOMER_EXPORT_ALL` is also present, an explicit exception request and approver must exist.

### 6.2. Mover: Who Decided to Retain, Transition, or Revoke Access?

On role change, systems must compare **desired permissions** against **actual permissions** rather than merely adding new roles. Accountability must capture:

- Authoritative change event and effective date.
- Who/which unit confirmed the new duties.
- Which permissions were revoked, which added, and why.
- Any handover exceptions retained, approver, and expiration.
- Which target systems confirmed removal and which have not.
- Residual access discovered via ACLs, nested groups, local roles, or tokens.

**Example:** employee A moves from support to finance. SCIM removed the support group, yet the ticketing app kept a manually assigned export role. Transfer evidence must show the lingering entitlement, accountable owner, and remediation ticket.

### 6.3. Leaver: Can We Prove Access Was Revoked?

When employees depart or contractors expire, a single log saying "HRIS sent Leaver" does not confirm completion. Track the **mandatory cutoff** and each path's status:

| Access Layer | Required Evidence |
| --- | --- |
| IdP / SSO | Account lock timestamp, session/refresh token revocation outcomes where supported. |
| SaaS / SCIM | Target account disabled; which groups/roles removed. |
| Cloud and databases | Console/API rights, policy bindings, or local accounts revoked. |
| Repositories / CI/CD | PATs, SSH keys, memberships, and associated credentials handled. |
| Shared resources | ACLs, ownership, project groups, share links reviewed. |
| PAM / JIT | Active privileges and admin sessions handled per policy. |
| Owned workloads | New owner assigned; unneeded identities revoked. |

**SCIM success does not mean standalone sessions and tokens lost effect.** Distinguish **revocation command sent**, **target app acknowledged**, and **access path actually unusable**. Timestamps and evidence across these three stages measure the risk window.

## 7. What Should Audit Records Contain?

An event schema can organize fields by group:

| Group | Example Fields | Purpose |
| --- | --- | --- |
| Event identity | `eventId`, `correlationId` | Deduplicate processing, link across systems. |
| Source | `sourceSystem`, `serviceId`, `eventType` | Identify emitter and event category. |
| Actor | `actorSubjectId`, `actorIssuer`, `onBehalfOf` | Separate technical executor from requester. |
| Target | `targetSubjectId`, `resourceType`, `resourceId`, `tenantId` | Identify affected person or resource. |
| Action | `action`, `permission`, `entitlementId` | Describe operation and relevant privilege. |
| Basis | `policyId`, `policyVersion`, `approvalId` | Explain decision and approver. |
| Timing | `occurredAt`, `effectiveAt`, `receivedAt`, `confirmedAt` | Separate event, processing, and effective times. |
| Result | `decision`, `outcome`, `reasonCode` | Separate allow/deny, errors, and business outcomes. |
| Context | `sessionRef`, `authnAssurance`, `requestId` | Link session, auth level, and request. |

Not every event needs every field. For example, reading a document under a standard role lacks a per-access `approvalId`; record **the role/grant source and applied policy** rather than fabricating approval IDs.

### 7.1. Sample Grant Event

```json
{
  "eventId": "evt-grant-8042",
  "correlationId": "req-9210",
  "sourceSystem": "IAM_ORCHESTRATOR",
  "eventType": "ENTITLEMENT_GRANTED",
  "actorSubjectId": "service:iam-provisioner",
  "onBehalfOf": "P-0105",
  "targetSubjectId": "P-1842",
  "entitlementId": "ERP-INVOICE-APPROVE",
  "resourceScope": "TENANT-A",
  "approvalId": "APR-732",
  "policyId": "finance-access-v3",
  "effectiveAt": "2026-12-01T02:00:00Z",
  "occurredAt": "2026-12-01T02:00:03Z",
  "outcome": "SUCCEEDED"
}
```

This is an **internal schema example**, not a mandatory SCIM/OIDC standard. `actorSubjectId` identifies the service account executing provisioning; `onBehalfOf` represents the verified requester; `approvalId` traces to the authorized approver. Production systems should also record approver identity and approval timestamp distinctly.

### 7.2. Sample Denied API Event

```json
{
  "eventId": "evt-authz-8043",
  "correlationId": "req-9211",
  "eventType": "AUTHORIZATION_DECISION",
  "actorSubjectId": "P-1842",
  "actorIssuer": "https://idp.example.org",
  "action": "invoice:approve",
  "resourceType": "INVOICE",
  "resourceId": "INV-409",
  "tenantId": "TENANT-A",
  "policyId": "invoice-approval-v5",
  "decision": "DENY",
  "reasonCode": "SEPARATION_OF_DUTIES",
  "occurredAt": "2026-12-01T03:00:00Z"
}
```

Denial logs are equally valuable: they surface privilege abuse, client bugs, and active controls. User-facing responses should balance helpfulness against avoiding disclosing sensitive out-of-scope details.

## 8. Correlating Events Across IdP, SSO, SCIM, and Apps

One action generates logs across multiple systems. Without correlation, operations teams resort to matching emails and timestamps—error-prone under concurrent requests.

```mermaid
sequenceDiagram
    participant HR as HRIS
    participant J as JML Orchestrator
    participant I as IdP
    participant S as SaaS / SCIM
    participant API as Business API
    participant L as Central Audit
    HR->>J: Mover event + sourceVersion
    J->>L: Source event / correlation ID
    J->>I: Update group
    I-->>J: Update result
    J->>S: SCIM patch / group membership
    S-->>J: Response + target status
    J->>L: Provisioning outcomes
    API->>L: Later access decision + subject ID
```

### 8.1. What Is a Correlation ID?

A **Correlation ID** links steps within one request or workflow. For example, Mover event `change-602` carries that ID across IdP and three target-app operations in internal logs.

However, a client-supplied ID **must never be trusted for identity or permission decisions**. Systems may accept or normalize IDs for tracing, provided they bind them to authenticated sources, sessions, and requests.

### 8.2. Recording Per-Target Outcomes

Example Leaver event:

| Target | Command | Observed Status | Next Responsibility |
| --- | --- | --- | --- |
| IdP | Disable account | `SUCCEEDED` | Verify sessions/tokens as supported. |
| CRM | SCIM `active=false` | `SUCCEEDED` | Check local accounts/roles if any. |
| Git | Revoke PAT | `FAILED` | Retry, alert owner, remediate manually. |
| VPN | End session | `PENDING` | Reconcile until confirmed. |

Never declare "full Leaver complete" while a critical system stays `FAILED` or `PENDING` without an authorized exception decision.

### 8.3. Event Sequencing and Clocks

Networks and distributed systems can delay or reorder events. Distinguish:

- **Event time:** when the event occurred at source.
- **Effective time:** when policy says the change takes effect.
- **Processing time:** when the system processed it.
- **Confirmation time:** when the target app confirmed.

Synchronize clocks and store timezone-aware timestamps; for ordering state updates, prefer **source version or reliable ordering rules** over comparing receipt timestamps across services.

## 9. Accountability for Privileged Access and Admin Sessions

Privileged access can alter configurations, grant access to others, or reach sensitive data. Because impact is high, traceability requirements exceed routine reads.

### 9.1. Dedicated Admin Accounts and PAM

If every operator shares `root` or `admin`, logs show only the generic technical account. A **Privileged Access Management (PAM)** system helps:

- Identify the human requesting admin access.
- Verify and approve requests by scope/task.
- Grant **Just-in-Time (JIT)** or **Just Enough Access (JEA)**.
- Log time, session, target, and operations per platform capability.
- Revoke privileges at expiry and verify post-conditions.
- Alert on anomalies and require post-incident review.

Session recording depth and content protection depend on privacy policy, platform capability, and risk. Avoid indiscriminately capturing secrets without clear purpose.

### 9.2. Break-Glass Still Requires Accountability

Emergency accounts operate when normal IdP or PAM paths fail. Capture **who activated it, why, who was notified, usage duration, and post-audit evidence**. Where shared emergency credentials exist, control custodianship, protect secrets, trigger alerts, and rotate credentials afterward where appropriate.

An "emergency" account used for daily admin tasks without logs or an owner is a major accountability gap.

## 10. Shared Accounts, Delegation, and Impersonation

### 10.1. Why Do Shared Accounts Undermine Traceability?

If three staff share `finance-admin`, logs show which account ran an action, not which human acted. Preferred mitigations:

1. Use individual accounts for routine work.
2. Link admin privileges to personal identities via PAM, JIT, and approvals.
3. If a shared account is an unavoidable exception, govern credential checkout, duration, sessions, and management evidence.
4. Review exceptions periodically and minimize sharing windows.

Never attribute personal blame based on a self-typed name field without session-bound verification.

### 10.2. Delegation: Distinguishing Requester from Actor

Suppose assistant B is delegated by team lead A to approve a document type. Logs must show **B as actor** and **B's authority delegated from A**, with scope and validity. Logging as though A directly clicked the button falsifies evidence.

For customer-support **impersonation**, require an authorized workflow, purpose, time limit, action restrictions, and logs identifying the **actual support agent**, not merely the impersonated customer.

## 11. Accountability for Service Accounts and Workload Identities

Non-human identities require both a **technical subject** and an **accountable human/team**. The `owner` need not trigger every request manually, yet operations must trace the service, release, pipeline, and source system behind activity.

| Component | Accountability Binding Needed |
| --- | --- |
| **Service account** | Using service/workload, purpose, owner, environment, resources. |
| **API key / secret** | Issued client, approver, expiration, rotation/revocation mechanism. |
| **CI/CD pipeline** | Repository, workflow/job, run, artifact, triggering user/process. |
| **Workload runtime** | Namespace, cluster/project, workload identity, deployed version. |
| **Background task** | Originating user or source event, job ID, delegated scope. |
| **Third-party integration** | Partner, contract, sponsor, scope, expiration, incident contact. |

### 11.1. Data Export Job Example

Nightly job `billing-exporter-prod` generates reports. Logs can capture:

```json
{
  "eventId": "job-exec-308",
  "eventType": "DATA_EXPORT",
  "actorServiceId": "billing-exporter-prod",
  "workloadEnvironment": "production",
  "jobRunId": "run-308",
  "deploymentRef": "release-2026-12",
  "ownerTeam": "finance-platform",
  "resourceId": "billing-report-dataset",
  "requestedBy": "scheduler:nightly",
  "outcome": "SUCCEEDED",
  "occurredAt": "2026-12-01T01:00:00Z"
}
```

In production, IDs and metadata must derive from trusted workload authentication, schedulers, and deployment platforms. Never accept a self-declared process string as sufficient proof.

### 11.2. When the Owner Leaves the Organization

Owner Leaver does not always require stopping a live service. Instead, IAM must trigger **ownership review/transfer**, confirming the new custodian, valid credentials, and truly needed permissions. Service accounts lacking valid owners or workloads must be retired via workflow.

## 12. Log Integrity and Reliability

Audit logs must be **hard to tamper with, hard to delete silently, and reliable enough for analysis**. Yet no mechanism provides absolute guarantees if the logging infrastructure itself is compromised.

Practical controls:

- **Separate write from storage:** ship critical security logs from apps to a central collector promptly.
- **Segregate write/read/delete permissions:** services may emit events only, never edit or delete stored logs; segregate log-store administration.
- **Tamper-resistant retention:** use append-only/immutable retention or WORM storage where needed and supported.
- **Integrity checks:** signatures or hash chains can detect tampering under defined threat models; effectiveness requires protecting signing keys and trust anchors.
- **Missing-log monitoring:** alert on silent sources, large backlogs, sequence gaps, or failing sinks.
- **Time synchronization:** accurate timestamps, consistent timezones, clock-skew awareness.
- **Transport security:** authenticate emitters and encrypt logs in transit.
- **Backup / recovery:** prevent evidence loss when log stores fail.

### 12.1. Log Hashing Is No Silver Bullet

Hashing log entries detects tampering **only if hashes or signatures are protected outside the attacker's reach**. If someone can alter both logs and hashes in the same store, hashing alone offers weak assurance. Design **threat models, signing keys, access segregation, and missing-event detection**.

### 12.2. Logging Both Successes and Failures

For permission changes, record separately:

- Request received.
- Grant/deny decision.
- Provisioning command dispatched.
- Target application response.
- Reconciled state.
- Errors/retries and manual actions if any.

Logging only "grant requested" leaves unclear whether access took effect. Logging only "grant succeeded" without who approved leaves the grant unexplained.

## 13. Avoiding Turning Audits into Data Leaks

IAM events often contain sensitive fields: subject IDs, IPs, device info, resources, and denial reasons. Logs aid investigations yet create risk if over-collected or overly accessible.

**Never log:** passwords, full access tokens, refresh tokens, session cookies, private keys, MFA recovery codes, secrets, confidential document contents, or unnecessary ID document scans.

Instead:

1. Log **safe references**, such as opaque session references unusable for authentication.
2. Record only fields serving clear security/investigative purposes.
3. Restrict log access by job role, tenant, and sensitivity.
4. Enforce retention and deletion periods per applicable regulations.
5. Audit reads and exports of sensitive logs by operators themselves.
6. Beware logging raw `request body` or headers containing secrets or user-supplied payloads.

**Good accountability does not require hoovering up all personal data.** It demands purposeful evidence strong enough to answer responsibility questions.

## 14. Accountability in API Authorization Design

A backend should verify permissions per action and real resource, then bind the decision to evidence.

Illustrative logic:

```text
approveInvoice(request):
    principal = verifyToken(
        issuer = expectedIssuer,
        audience = expectedAudience,
        token = request.accessToken
    )
    actor = loadTrustedSubject(principal)
    invoice = loadInvoice(request.invoiceId)
    context = loadPolicyContext(actor, invoice)

    decision = policy.evaluate(
        subject = actor,
        action = "invoice:approve",
        resource = invoice,
        context = context
    )

    auditAuthorizationDecision(
        correlationId = request.correlationId,
        actorId = actor.id,
        invoiceId = invoice.id,
        policyVersion = decision.policyVersion,
        decision = decision.result,
        reasonCode = decision.reason
    )

    if decision.result != ALLOW:
        denyRequest()

    result = approveWithConcurrencyCheck(invoice, actor.id)

    auditBusinessOutcome(
        actorId = actor.id,
        invoiceId = invoice.id,
        transactionRef = result.transactionRef,
        status = result.status
    )
    return result
```

This is **pseudocode**, not a complete implementation. Production systems need atomicity or the **transactional outbox** pattern so committed business actions never lose outcome logs. For sensitive data, define fallback when auditing fails—such as blocking the action or buffering durably locally, depending on reliability and resilience requirements.

### 14.1. Why Separate Decision from Outcome?

A request can be **authorized** yet **fail** because another session already approved the invoice. Logging only `ALLOW` misleads investigators into thinking "the invoice was approved." Separate:

- **Authorization decision:** ALLOW/DENY.
- **Business outcome:** SUCCEEDED/FAILED/NO_CHANGE.
- **Persistence confirmation:** whether changes committed, plus transaction reference if available.

### 14.2. When a Resource Is Not Found

A request targeting a document ID in another tenant may return HTTP 404 to conceal resource existence. Internal logs should still record the true cause and object **if permitted by policy**, without exposing sensitive details in responses to unauthorized callers.

## 15. Access Governance Workflow: From Request to Revocation

A reliable access governance flow produces a closed-loop evidence chain:

```mermaid
flowchart LR
    Q[Access request] --> P[Policy & SoD check]
    P --> A[Approval / Denial]
    A --> G[Provision / Revoke]
    G --> V[Readback in target application]
    V --> R[Periodic review]
    R -->|Keep, justified| V
    R -->|Remove| G
    Q --> L[Audit trail]
    P --> L
    A --> L
    G --> L
    V --> L
    R --> L
```

Every entitlement should record:

- **Origin:** automatic baseline or exception request.
- **Owner:** person accountable for deciding whether access remains necessary.
- **Scope:** environment, tenant, resource, role, duration.
- **Approval:** who, when, under which policy.
- **Execution:** which system granted/removed access and target status.
- **Review:** keep or revoke verdict, reason, and execution date.
- **History:** renewals, role transitions, scope edits, and exceptions.

An "approved" entry in the IAM tool is insufficient if the target app failed to enforce the change or acquired out-of-band local roles.

## 16. End-to-End Example: Department Transfer and Departure

Suppose **Ha** starts in customer support, moves to finance, and later leaves. Systems include HRIS, IdP, ticketing app, ERP, VPN, and repository manager.

### 16.1. Joiner Stage

HRIS creates `P-1842` confirming Ha as support staff starting Dec 1. IAM creates the IdP account, assigns `SUPPORT_AGENT`, and syncs via SCIM to ticketing.

Required evidence: source record, stable subject ID, baseline role policy, app list, grant timestamp, readback status. If `SUPPORT_EXPORT_ALL` were added separately, an explicit request and justified approval must exist.

### 16.2. Mover Stage

Ha moves to finance. IAM plans to revoke support roles, grant `FINANCE_READER`, and grant time-bounded approval only upon valid request. An old export role was assigned directly in ticketing outside SCIM groups.

**Finding:** post-Mover reconciliation reveals Ha still holds `ticket:export-all`.

**Trace:** that entitlement was manually granted by an admin account during an old incident; it had no expiration and no valid approval record.

**Action:** resource owner and IAM confirm no ongoing need, revoke in the target app, verify post-revocation state, log the event, and report the out-of-band provisioning gap.

Accountability reveals **why the access lingered** and **who must fix the process**, alongside removing the permission.

### 16.3. Leaver Stage

HRIS emits termination effective 18:00. IdP locks sign-in on time; ERP confirms SCIM `active=false` at 18:01; repository retains an active personal PAT until 18:06.

| Component | Effective Cutoff | Confirmation | Note |
| --- | --- | --- | --- |
| IdP | 18:00 | 18:00 | Account lock confirmed. |
| ERP | 18:00 | 18:01 | Check local session status if any. |
| Repository PAT | 18:00 | 18:06 | Residual credential window requires investigation. |

Accurate reporting preserves the **original effective cutoff**, confirmation timestamps, and delay cause—never altering departure time to look on-time. Operations determines when the PAT was minted, which system owns it, why Leaver missed it, and how to prevent recurrence.

## 17. Metrics for Measuring IAM Accountability

Metrics must define clear denominators, in-scope systems, and **verification evidence**.

| Metric | Reference Definition | Meaning |
| --- | --- | --- |
| **Accounts with valid subject/owner rate** | Accounts bound to an active subject or workload owner / total accounts. | Finds orphaned or ungoverned shared accounts. |
| **Grants with traceable source rate** | Entitlements with valid policy/approval and origin / total governed entitlements. | Measures explainability of why access exists. |
| **Critical events with complete audit rate** | Events containing required fields, correlation, and outcome / total in-scope events. | Surfaces missing or unusable logs. |
| **Fully confirmed Leaver rate** | Leaver events with readback from all mandatory targets / total Leavers. | Measures revocation completeness. |
| **Permission revocation latency** | `confirmedRevokedAt - effectiveRevocationAt` per system. | Exposes residual access windows. |
| **Enforced access review rate** | Review verdicts with completed grant/revoke + readback / total verdicts. | Avoids paper-only rubber-stamp reviews. |
| **Out-of-band account/permission count** | App accounts or roles lacking valid policy/approval links. | Detects unmanaged local configuration. |
| **Ownerless service account count** | Non-human identities lacking an accountable person/team. | Highlights lifecycle gaps. |
| **Access drift remediation time** | Elapsed time from detection to verified fix or documented exception. | Measures IAM responsiveness. |
| **Privileged actions tied to personal identity rate** | Admin actions attributable to a specific human and approved session / total admin actions. | Shrinks shared-account blind spots. |

Pretty numbers do not replace real verification. "100% have owners" means little if owners left the company or lack approval authority; "100% revoked" is misleading if counting dispatched calls without confirming target state.

## 18. Testing Accountability

Accountability must be tested as a system property, not merely by checking whether log files appear.

### 18.1. Scenario Matrix

| Scenario | Expected Evidence |
| --- | --- |
| User logs in via SSO and acts | Stable subject, issuer, session, action, resource, and outcome. |
| User denied for missing permission | DENY event, policy/reason, no data leaked in response. |
| Admin grants non-baseline entitlement | Requester, approver, scope, effective time, provisioning, post-check. |
| User changes roles | Source event, delta to remove/grant, per-app statuses. |
| Leaver when one SaaS is unreachable | `PENDING/FAILED` state, owner, retry, alert; never mark complete early. |
| Emergency shared account | Verified user, justification, session, duration, post-audit. |
| Job running on user's behalf | Source user, executing service identity, job ID, delegated scope. |
| Service account loses owner | Detected, transfer or revocation triggered. |
| Duplicate or out-of-order events | Event ID/source version, idempotent handling or stale event ignored. |
| Logging pipeline fails | Alerting and defined policy handling for sensitive actions. |

### 18.2. Advanced Tests

- **Email or name change:** historical logs still resolve to the same subject.
- **Two IdPs sharing a `sub`:** never merge distinct humans across different issuers.
- **Access token used via stolen session:** logs support investigation without over-claiming direct human action.
- **Approval revoked:** access never provisioned, or revoked with explicit reason.
- **Role via nested group:** reports expose the true grant lineage.
- **Data export API:** logs originating subject, job, and exported resource scope, not only the service account.
- **Clock skew:** events carry timezones and source ordering sufficient for timeline reconstruction.
- **Unauthorized log edits/deletions:** test access controls and tamper/gap detection.
- **Revoked access with valid token:** logs clarify revocation request time, real block time, and residual path.
- **Viewing sensitive logs:** operators reading or exporting audit records are themselves accountable.

## 19. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Logging everything as `admin` | Cannot distinguish actors. | Individual accounts or PAM binding sessions to humans. |
| Logging only email or display name | Renames/email changes break traces. | Stable subject ID and issuer/source correlation. |
| Logging only `SUCCESS` | Hides resource, policy, and approver. | Event schema with actor/action/resource/reason/outcome. |
| Conflating requester with executing service | Loses delegation chain and technical actor. | Log actor, on-behalf-of, and delegation context separately. |
| Logging grants without logging revocations | Cannot prove access ceased. | Log requests, commands, responses, and readback states. |
| Treating SCIM `200 OK` as complete offboarding | Misses sessions, tokens, local ACLs. | Reconcile all in-scope access paths. |
| Unknown service account owners | Nobody reviews credentials or stale access. | Maintain inventory of owner, purpose, workload, review cycle. |
| Allowing apps to edit/delete audit logs | Evidence can be destroyed. | Centralize storage, segregate permissions, verify integrity. |
| Using local hashes and claiming non-repudiation | Both logs and hashes can be altered together. | Define threat model, protect keys/anchors, establish evidence process. |
| Logging tokens, passwords, or full bodies | Logs leak credentials. | Redact, use safe references, minimize logged data. |
| Measuring only "command dispatched" | Reports on-time revocation while access works. | Measure confirmation timestamps and actual enforcement. |
| Uncorrelated logs with drifting clocks | Impossible to reconstruct timelines. | Explicit timezones, clock sync, correlation IDs, source versions. |

## 20. Practical Scenarios

### Scenario A – Shared Operations Account

Four engineers share `prod-admin`. Logs show it dropped a table at 02:15 with no way to know who logged in.

**Question:** What is missing for accountability, and what is the priority fix?

**Hint:** Missing attribution to personal identity and session. Prioritize personal accounts/PAM with approval, scope, expiration, and session logging. If sharing is unavoidable, control checkout, credential issuance, and post-audit—never claim a culprit from the account name alone.

### Scenario B – Residual Access Post-Mover

An employee moves from support to finance yet still exports customer lists from an old SaaS app. The IdP removed the support group.

**Question:** Which events must be inspected to establish accountability?

**Hint:** Initial grant records, out-of-band grants, Mover source event, IdP group state, SCIM provisioning, actual SaaS roles/ACLs, entitlement owner, and post-reconciliation revocation evidence.

### Scenario C – Ownerless Service Account

An API key with production read rights ran for two years; no records show who created it, which workload uses it, or which team owns it.

**Question:** Why is this an accountability and lifecycle issue?

**Hint:** Neither grant origin, owner, nor retirement criteria can be traced. Investigate available evidence, establish an owner and purpose/scope, rotate the key safely, and retire unneeded permissions.

### Scenario D – Difference Between ALLOW and SUCCEEDED

An API logs `ALLOW` for an invoice approval, yet the transaction fails because another session already approved it. An audit dashboard displays "User approved invoice."

**Question:** Where is the error?

**Hint:** Conflated **authorization decision** with **business outcome**. Separate authorization decisions from business transaction outcomes, link via correlation ID, and confirm commit/rollback.

### Scenario E – Departed Employee with Usable Token

HRIS marks departure at 18:00. IdP locks on time; repository PAT revokes at 18:06. IAM reports "offboarding completed at 18:00."

**Question:** How must the report be corrected?

**Hint:** Record effective cutoff 18:00, per-app confirmation timestamps, residual token window, and delay cause. Assess risk, assign remediation ownership, and improve detection of non-IdP access paths.

### Scenario F – Hashed Logs Still Tampered

An application hashes every log entry yet stores logs and hashes in the same database; administrators can alter both.

**Question:** Why is this insufficient?

**Hint:** No trust anchor outside the admin boundary in question; an attacker can alter content and recompute hashes. Segregate permissions, ship logs to a controlled store, protect signing keys where needed, and monitor for missing logs.

## 21. IAM Accountability Implementation Checklist

- [ ] Every user and workload account has a **stable identifier** and valid owner.
- [ ] Systems distinguish **technical actor**, **requester**, and **approver** under delegation.
- [ ] Roles/entitlements have traceable grant origin, owner, scope, duration, and policy/approval.
- [ ] Joiner, Mover, and Leaver events carry source ID, version, effective time, and outcome.
- [ ] On Mover, all grant paths are reviewed, including ACLs, nested groups, and local roles.
- [ ] On Leaver, readback and confirmation timestamps exist from every in-scope target system.
- [ ] Applications log action, resource, subject, policy version, and execution outcome.
- [ ] Systems separate authorization ALLOW/DENY from business commit SUCCEEDED/FAILED.
- [ ] Background jobs and on-behalf-of service calls preserve correlation and delegated scope.
- [ ] Shared/privileged accounts are minimized and have traceable usage sessions.
- [ ] Log systems enforce access segregation, integrity monitoring, retention limits, and gap detection.
- [ ] Credentials, full tokens, and unnecessary sensitive personal data are excluded from logs.
- [ ] Processes exist to handle exceptions, orphaned rights, and residual access with accountable owners.
- [ ] Metrics track audit coverage, revocation latency, access reviews, and workload accountability.
- [ ] Periodically test reconstructing full timelines from approval through grant, usage, and revocation.

## 22. Key Takeaways

**Accountability** is the ability to explain and prove the **chain of responsibility and actions** in IAM. SSO logins, RBAC/ABAC roles, and SCIM commands are merely individual links; they must connect into evidence showing **who, did what, why, on which resource, when, and with what actual outcome**.

Across the **Joiner–Mover–Leaver** lifecycle, accountability explains why identities/access were created, who approved changes, and what residual access remains unrevoked. For privileged, shared, delegated, or workload identities, distinguish the **technical subject** from the **accountable person/team**. Logs must be accurate, protected, correlatable, and verified after critical actions.

When evaluating a design, ask: **"If we uncover an unauthorized action or lingering permission today, what evidence lets us identify the grant origin, approver, executing subject, enforcement point, outcome, and accountable remediator?"**
