# What Is an IAM Audit? Auditing Identities, Access Rights, and the Joiner–Mover–Leaver Lifecycle

## 1. What Is an IAM Audit?

**An IAM (Identity and Access Management) audit** is the activity of **collecting, inspecting, reconciling, and evaluating evidence** to determine whether an organization **manages identities, authenticates users, grants access, uses access, and revokes access** in compliance with policy. An IAM audit helps answer a linked chain of questions:

- **Who** is the managed subject, and from where was the identity verified?
- **Who or which system** requested, approved, or executed the change?
- **What access rights** were granted/retained/adjusted/revoked, on **which resources and within what scope**?
- **When** did the event occur, take effect, and get recorded by the system?
- **Why** was the action accepted under what business need and policy?
- **Did the outcome** actually take effect at the target application/device/resource?
- **Is there any residual access** remaining after a Mover, Leaver, expiration, or incident?

For example: HRIS records that Lan moved from Sales to Finance; IAM plans to remove the `SALES_EXPORT` group; the SCIM connector reports processed. An IAM audit does not merely check for a **Completed** ticket, but looks for **evidence of HRIS event → policy/approval → connector operation → CRM readback of permissions → testing that the export action is denied**. Only when the links in the chain match is there a basis to conclude that revocation was enforced within the tested scope.

This lesson belongs to the **Identity audit** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. Module scope: **managing the identity lifecycle in IAM following Joiner–Mover–Leaver**, from verification, account creation, and access provisioning to review and revocation upon role changes, integrating **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and reducing **residual access**.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the purpose, scope, and core questions of an **IAM audit**.
2. Distinguish between **audit**, **audit log**, **security monitoring**, **access review**, and **compliance assessment**.
3. Identify **actor, subject, target, action, policy decision, execution result, and observed state** in an audit trail.
4. Design evidence linking **Joiner–Mover–Leaver**, authentication, SSO, SCIM, and authorization.
5. Distinguish between **approved**, **command dispatched**, and **verified effective access**.
6. Build an **event schema, correlation ID, timestamps, provenance, integrity protection, retention, and privacy controls**.
7. Audit hard-to-observe access such as **local accounts, service identities, tokens, credentials, and privileged sessions**.
8. Establish **testing, metrics, discrepancy detection, and runbooks** for a provable audit process.

## 2. Why Does IAM Need Auditing?

IAM is not just a login system; it is a **chain of decisions and execution** spanning HRIS, IdP, IGA, SaaS applications, cloud IAM, PAM, directories, databases, and internal systems. Each component may log **SUCCESS** for its own part while the overall chain is still wrong.

Some scenarios:

- An account was created without the required **identity proofing evidence**.
- A manager approved access, but the **resource owner** did not approve as required by policy.
- Access was granted via nested groups or local roles **outside the IAM catalog**.
- HRIS reported a Leaver, but the **SaaS local session remained active**.
- A group was removed in the IdP, but **old JWT/access tokens are still trusted by the API**.
- A service account lacks an owner or still retains a cloud role after the workload was retired.
- The person creating an access request also has permission to **approve their own request**, violating SoD.
- An access review campaign was closed while **REVOKE tasks remained Pending**.

**Auditing helps detect the gap between what an organization believes happened and what is actually proven.** It serves security, investigations, risk governance, process improvement, and applicable control requirements.

### Auditing Does Not Only Mean Finding Faults

A good audit result also proves that **controls are operating**: access is granted with proper approval, step-up MFA is required when needed, accounts are revoked in a timely manner, and targets actually deny actions that violate policy.

## 3. Distinguishing Audit, Logging, Monitoring, and Access Review

| Activity | Primary Question | Typical Output |
|---|---|---|
| **Event logging** | What event just occurred? | Records of login, grant, revoke, API call |
| **Audit trail** | Can we link and explain who did what, and on what basis? | Event chain with provenance and correlation |
| **IAM audit** | Are identity/access controls accurate, complete, and effective? | Evidence-backed conclusions, findings, remediation |
| **Security monitoring** | Is there suspicious behavior requiring immediate alert? | Alerts, incidents, detection rules |
| **Access review/certification** | Should existing access continue to be retained? | RETAIN, REVOKE, MODIFY, ESCALATE |
| **Reconciliation** | Does desired access match observed access? | Drift/findings and resolution status |
| **Compliance assessment** | Are specific control criteria/standards/obligations met? | Assessment and scope of evidence |
| **Forensic investigation** | In what sequence did an incident unfold? | Timeline, actor, impact, and evidence chain |

**An audit log is one source of audit evidence, not the entire audit activity itself.** A log line saying "role removed" does not indicate whether the permission still comes from another group. Conversely, an access review decision of "Retain" does not itself prove that runtime authorization is correct.

### Internal Audit and Operational Audit

Internal audit may evaluate policies/processes, segregation of duties, independence, and control effectiveness. Security/Platform teams typically perform operational audits via logs, scans, reconciliation, and dashboards. Both forms may use the same evidence, but **objectives, scope, and conclusion authority must be explicitly stated**.

## 4. IAM Audit Scope Coverage

| Control Area | What to Examine |
|---|---|
| **Identity proofing** | Identity verification source, assurance level, exceptions |
| **Enrollment** | Account/credential/MFA registration, identity linking |
| **Joiner** | Birthright roles, additional approvals, effectiveAt |
| **Mover** | Removing old roles, granting new roles, preventing privilege accumulation |
| **Leaver** | Disabling accounts, revoking tokens/sessions/entitlements |
| **Authentication** | MFA, passkeys, failures, step-up, risk policy |
| **SSO/federation** | IdP/OP, RP/SP sessions, claim mapping |
| **Authorization** | RBAC, ABAC, PBAC, SoD, scope, decisions |
| **Provisioning** | SCIM/API create/update/disable User, Group |
| **Access request/approval** | Requester, approver, reason, expiration |
| **Access review** | Reviewer authority, decisions, fulfillment |
| **Privileged access** | PIM/PAM, JIT, break-glass, session termination |
| **Non-human identity** | Service account, workload, machine, credential |
| **Policy management** | Who changes policies, whether changes are approved |
| **Logging/governance** | Log protection, retention, coverage, evidence integrity |

Not every audit has to inspect all areas at once. Scope must be defined based on **objectives, critical resources, risk, timeframe, and observability**, and **what was not inspected** must be explicitly documented.

## 5. Four Layers of Evidence: Intent, Decision, Execution, and Effect

An important way of thinking is separating the layers:

1. **Intent / Desired state:** The business need and access state permitted to exist under HRIS/JML/policy.
2. **Decision:** How did the system or reviewer Approve/Deny/Retain/Revoke, under what authority, and based on what evidence?
3. **Execution:** What operation did the connector, IdP, API, or administrator perform, and what result did it receive?
4. **Effect / Observed state:** What state are the account/entitlement/session actually in at the target system; is the action still Permitted?

~~~mermaid
flowchart TD
    SOURCE[HRIS / Contract / Workload Registry] --> DES[Desired access]
    POLICY[Business policy + approvals] --> DEC[Decision: Permit / Revoke / Modify]
    DES --> DEC
    DEC --> EXEC[IdP / SCIM / PAM / Target API operation]
    EXEC --> ACK[Acknowledgement and error]
    ACK --> OBS[Target readback / effective grants]
    OBS --> ACTION[Runtime authorization validation]
    DES --> RECON[Reconciliation]
    ACTION --> RECON
    RECON --> AUDIT[Audit finding / verified closure]
~~~

### Three Commonly Confused Statements

- **"Revoke command sent."** Only confirms intent/dispatch, without a target outcome.
- **"SCIM returned HTTP 204."** Usually indicates the operation was processed per the protocol, without confirming all other sources of access were removed.
- **"The API no longer allows export."** Is more direct evidence of effect, yet we still need to know the **subject, resource, action, timestamp, and coverage** of the check.

**A valuable audit must indicate which layer the evidence belongs to.** An administrative status must not be elevated into a conclusion of "no remaining access capability" without sufficient verification.

## 6. Subjects and Identifiers to Distinguish

An IAM event may involve multiple identities:

| Role | Question | Example |
|---|---|---|
| **Actor / Initiator** | Who initiated the operation? | Manager submits access request |
| **Requester** | Who is requesting the access? | Lan requests Finance Reader |
| **Beneficiary / Subject** | Who will receive or lose access? | person-2046 |
| **Approver / Reviewer** | Who has authority to decide? | Resource owner |
| **Executor / Connector** | Which component executes it? | iam-scim-connector |
| **Target account** | Which specific account at the target changes? | crm-user-7839 |
| **Target resource** | Which resource is affected? | CRM group or finance report |
| **Policy evaluator** | Who/which engine returns Permit/Deny? | Authorization service |
| **Workload owner** | Who is accountable for a non-human identity? | Payments Platform |

**Actor and beneficiary can be different.** An HRIS event updating Lan's account may be emitted by the HRIS connector, but the connector must not be mistakenly recorded as the business owner of the access.

### Reliable Identifiers

Use **immutable subject/person ID, relationship ID, target account ID, resource ID, and tenant ID** whenever possible. Email, display name, and username can change or be reused; they are useful for display but are not reliable audit trail join keys in all cases.

## 7. What Should an Audit Event Contain?

A minimal record should help answer **who, what, when, where, why, result** and link the chain.

| Field Group | Data | Purpose |
|---|---|---|
| **Event identity** | eventId, eventType, schemaVersion | Distinguish and decode events |
| **Time** | occurredAt, observedAt, ingestedAt | Reconstruct timeline |
| **Actor** | actorId, actorType, authenticationContext | Who requested/performed the action |
| **Subject** | subjectId, relationshipId, targetAccountId | Who is affected |
| **Resource** | systemId, tenantId, resourceId, entitlementId | Which permission/resource |
| **Action** | create, grant, revoke, login, review, approve | What was requested |
| **Decision** | Permit/Deny, policyVersion, reasonCode | Basis of the decision |
| **Execution** | operationId, target status, errorCode | Operation at target |
| **Observed result** | effectiveGrantState, verifiedAt | Actual state |
| **Correlation** | correlationId, causationId, sourceEventId | Link across systems |
| **Governance** | approverId, approvalId, exceptionId | Basis of authority |
| **Evidence** | evidenceRef, integrity metadata, coverage | Verification and traceability |

Not every event type is required to have all fields; for example, **AuthenticationFailed** might not know the authenticated userId. For missing data, express **UNKNOWN/NOT_OBSERVED** rather than filling in fake values.

## 8. JSON Audit Event Example for Access Revocation

~~~json
{
  "eventId": "evt-iam-20261123-0182",
  "schemaVersion": "1.0",
  "eventType": "EntitlementRevocationVerified",
  "occurredAt": "2026-11-23T09:20:00+07:00",
  "ingestedAt": "2026-11-23T09:20:04+07:00",
  "actor": {
    "id": "iam-provisioning-worker",
    "type": "WORKLOAD"
  },
  "subject": {
    "identityId": "person-2046",
    "relationshipId": "employment-2046-v2",
    "targetAccountId": "crm-user-7839"
  },
  "resource": {
    "systemId": "crm-production",
    "tenantId": "org-vn",
    "entitlementId": "crm-sales-export"
  },
  "action": "REVOKE_ENTITLEMENT",
  "reasonCode": "MOVER_ROLE_CHANGED",
  "sourceEventId": "hris-mover-00931",
  "sourceVersion": 7,
  "policyVersion": "access-lifecycle-v6",
  "operationId": "scim-op-12193",
  "targetObserved": {
    "grantPresent": false,
    "observedAt": "2026-11-23T09:19:57+07:00"
  },
  "correlationId": "corr-mover-2046-7",
  "decision": "VERIFIED_WITHIN_OBSERVED_SCOPE"
}
~~~

This is an **illustrative internal schema**, not a mandatory event standard for SCIM, OAuth, or any specific audit system.

**Note the difference:** an eventType stating "verified" should only be emitted after checking appropriate evidence. If only a connector response is available, record **RevocationOperationAcknowledged**, and do not self-label it as Verified.

### Do Not Log Secrets

Do not log **passwords, OAuth access/refresh tokens, session cookies, private keys, API keys, OTPs, recovery codes, or full sensitive payloads**. Use requestIds, non-credential token identifiers, appropriate fingerprints, and minimal information for tracing.

## 9. Audit Trail Across Joiner–Mover–Leaver

JML changes the **basis for access rights**; auditing needs to link events rather than only viewing a current account snapshot.

~~~mermaid
flowchart LR
    HR[HRIS: Joiner / Mover / Leaver] --> IAM[IAM Desired State]
    IAM --> APPROVE[Policy / Approval]
    APPROVE --> PROV[Provisioning / Deprovisioning]
    PROV --> IDP[IdP / Directory]
    PROV --> APP[App / SCIM / Cloud]
    IDP --> LOG[Audit Trail]
    APP --> LOG
    HR --> LOG
    APPROVE --> LOG
    PROV --> LOG
    LOG --> REV[Access Review / Reconciliation]
    REV --> FIND[Finding / Verified Close]
~~~

### Required Milestones

- **Event source and effectiveAt** from HRIS/contract authority.
- Which **identity relationship** was added/changed/terminated.
- What **desired access** is after the change.
- Policy and approvals for additional access.
- Which account/group/role was changed at the target.
- Which session/token/credential needs to be cut off.
- **Observed state** and re-check timestamp.
- Duration of **residual access**, if any.
- Who is responsible for remediation and the deadline.

**JML auditing cares about both access granted and access revoked**, avoiding measuring only onboarding speed.

## 10. Auditing Joiner: From Verification to Granting Access

A valid Joiner typically leaves the following chain:

1. HR/contract source creates an **identity candidate** and relationship.
2. **Identity proofing** process verifies required attributes.
3. IdP/IGA creates stable identity/account mapping.
4. **Authenticator enrollment** sets up MFA/passwordless or an approved mechanism.
5. Baseline roles are computed from job function, department, and scope.
6. Non-baseline access goes through **access request/approval**.
7. SCIM/API provisions accounts and memberships to targets.
8. Target readback confirms the right roles, groups, and scope.
9. Runtime access test or audit proves the action is Permitted per policy.
10. Audit records evidence, effectiveAt, owner, and review triggers.

### Audit Questions

| Question | Evidence |
|---|---|
| Was the account created for a real person/valid relationship? | HRIS identity/relationship and proofing record |
| Was the account activated before effectiveAt? | createdAt, activeAt, JML effectiveAt |
| Are baseline roles accurate? | Role mapping/policyVersion |
| Does sensitive access have approval? | Access request, approver authority |
| Are there duplicate local accounts? | Target account inventory and identity linking |
| Does MFA enrollment meet policy? | Authenticator enrollment metadata, without logging secrets |
| Did the target receive the right permissions? | SCIM/API result + observed entitlement |

**An account existing prior to the start date is not automatically a violation** if prepared validly; the audit must check **when it becomes accessible** and what the policy stipulates.

## 11. Auditing Mover: Preventing Privilege Accumulation

**Mover** changes job role, department, manager, project, tenant, or relationship type. The characteristic risk is **being granted new access while retaining old access**.

Example of Lan moving from Sales to Finance:

| Component | Before Mover | Desired After Mover |
|---|---|---|
| CRM SALES_READER | Present | Revoke when no longer needed for duties |
| CRM SALES_EXPORT | Present | Revoke, prioritized due to sensitive data |
| Finance REPORT_READER | Absent | Grant per baseline/approval |
| Finance PAYMENT_APPROVER | Absent | Only after approval and SoD check |
| SaaS local admin | Present outside IdP | Investigate and remove if no longer justified |

### A Complete Audit Will Check

1. **Mover source event version** and effectiveAt.
2. List of permissions before change and **grant source**.
3. Desired permissions per the new role.
4. Execution timestamps of **revoke old / grant new**.
5. Whether there was a window holding two conflicting permissions simultaneously.
6. Which SCIM groups or local grants remain after Mover.
7. Whether JWT/session/PAM still hold old claims or privileges.
8. Whether new permissions have approval with proper authority.
9. Whether a **negative action test** was performed for old permissions.
10. Findings, risk owner, and SLA if residuals remain.

**An audit does not conclude Mover is complete merely because Finance Reader was granted.** It must be proven that Sales Export is no longer usable per policy.

## 12. Auditing Leaver: Most Critical Is Effective Denial

When someone is a **Leaver**, the audit needs to measure access capability **after effectiveAt**, not just the account status in HRIS.

### Layers to Check

| Layer | Evidence | Limitations |
|---|---|---|
| **HRIS** | Leaver reason/effectiveAt/relationshipId | Event does not automatically cut off accounts |
| **IdP/Directory** | Disable account, SSO session revocation | App local sessions may still remain |
| **SCIM/SaaS** | User active=false, group removal | Local/direct app roles may still remain |
| **OAuth AS** | Refresh token revoke, client/session state | Self-contained access tokens may still be valid |
| **Resource server** | Request Deny, policy state | Need to review coverage across endpoints |
| **PAM/JIT** | Privileged grant/session termination | Independent terminal sessions may remain |
| **VPN/SSH/DB** | Account/key/cert/session revoke | Some open connections may not be disconnected |
| **Cloud IAM** | Role bindings and service account access | Temporary credentials may still be alive |
| **Reconciliation** | Desired vs observed and tests | Incomplete inventory leads to limited conclusions |

### Two Status Columns That Should Not Be Merged

- **Workflow state:** revoke job Queued/Sent/Acknowledged/Failed.
- **Access state:** Active/Disabled/Entitlement removed/Session terminated/Action denied.

If a job succeeds at the IdP but an API key still works, the audit must record a **ResidualAccessFinding**, rather than closing the Leaver based solely on the IdP.

## 13. Auditing Identity Proofing and Enrollment

IAM auditing begins **before access is granted**. If an account is attached to the wrong person, subsequent permissions and logs may be technically valid but belong to the wrong subject.

### Identity Proofing

Need to see:

- Which data source is considered **authoritative**.
- Whether required verification evidence was collected and processed per policy.
- Who performed or decided on exceptions.
- Proofing result, assurance, and timestamp.
- Cases of duplicate, merge, split identity, and email reuse.
- PII access rights of those performing proofing.

There is no need—and one should not—copy full identity documents into general audit logs. Store **evidence reference, result, and minimal metadata**; raw data is protected in a dedicated system per retention policy.

### Authenticator Enrollment

Audit events:

- Passwordless/passkey/security key/MFA factor registered or removed.
- Performing actor, session assurance, and step-up.
- Whether recovery/reset policy was followed.
- Enrollment tokens/secrets are not logged.
- When factors change abnormally, whether the system has appropriate alerts/notifications and reviews.

**An enrolled authenticator does not prove every login achieved MFA.** Each authentication/session event and the assurance actually used must be checked.

## 14. Auditing Authentication, MFA, and Sessions

Events commonly needing observation:

- **AuthenticationSucceeded/Failed**.
- **MFAChallengeIssued/Passed/Failed**.
- **AuthenticatorAdded/Removed**.
- **PasswordReset/RecoveryCompleted**.
- **SessionCreated/Rotated/Revoked/Expired**.
- **StepUpRequired/Completed**.
- **AccountLocked/Unlocked**.
- **RiskPolicyChanged/Blocked**.

### Recommended Metadata

| Field | Purpose |
|---|---|
| identityId/tenantId | Link correct subject and scope |
| authEventId/sessionAuditRef | Trace without exposing cookies |
| occurredAt/auth_time | Evaluate authentication timestamp |
| method/assurance | MFA/step-up per policy |
| device reference, approximate network context | Detect anomalies with privacy limits |
| policy decision + reason | Why Permit/Deny |
| IdP/client/applicationId | Who issued or consumed the login |
| risk signal/outcome | Investigation and monitoring |

### Careful Interpretation

**AuthenticationSuccess does not mean AuthorizationPermit.** A validly logged-in user may be denied export permission. Conversely, **MFAFailed** could be a user mistake or an attack, requiring cross-referencing other evidence sources rather than automatically concluding user malice.

## 15. Auditing IdP, SSO, and Federated Sessions

In SSO, one person can have an **IdP/OP session and multiple application-local sessions**.

~~~mermaid
sequenceDiagram
    participant U as User Browser
    participant IDP as IdP
    participant CRM as CRM App
    participant FIN as Finance App
    participant AUD as Audit
    U->>IDP: Login/MFA
    IDP-->>AUD: Authentication + IdP session event
    U->>CRM: SSO callback
    CRM-->>AUD: RP session created
    U->>FIN: SSO callback
    FIN-->>AUD: RP session created
    IDP-->>AUD: Global/IdP logout requested
    CRM-->>AUD: Local session revoke outcome
    FIN-->>AUD: Local session revoke outcome
~~~

### Events That Must Be Distinguished

1. User **logs in to IdP**.
2. IdP issues **federation assertion/authorization response**.
3. RP/SP creates **local session**.
4. IdP logs out/revokes session.
5. RP receives/executes **federated logout**, if supported.
6. App local sessions or SaaS API tokens may still remain.

**IdP reporting logout success does not prove all SaaS local sessions have ended.** A rigorous audit must record the **scope and status of each integration**.

### Correlation

Use event references, RP clientId, session audit reference, subject, and request/correlation IDs when provided. Do not put raw ID tokens, SAML assertions, or cookies into logs for correlation.

## 16. Auditing OAuth/OIDC Tokens and Credential Lifecycle

In OAuth/OIDC, distinguish:

| Object | Audit Focus |
|---|---|
| **ID token** | Did the RP validate issuer/audience/nonce and authentication context correctly? |
| **Access token** | For which client/audience/scope did AS issue it; what does RS check? |
| **Refresh token** | Rotation/reuse/revocation and token family |
| **Client credentials** | What authentication evidence does the client/workload have? |
| **OAuth consent/grant** | Who/which representative approved the scope and when? |
| **JWT signing key** | Key rotation, access, kid/issuer, and integrity |
| **API key/PAT** | Owner, scope, expiry, revocation at issuer/target |
| **Session cookie** | Local application session, TTL, and invalidation |

### Key Points

- **TokenIssued** does not yet mean **API action executed**.
- **TokenRevoked** at the authorization server may not cause all already-issued JWTs to be immediately rejected by the resource server.
- **RefreshTokenRevoked** blocks obtaining new tokens per AS capability, but old access tokens may still be valid until expiration.
- **Token validation** must inspect audience, issuer, expiry, scope, and authorization at the resource.
- **An ID token is not an API bearer token for arbitrary resources.**
- **Deleting a credential from a vault** does not prove the credential was revoked at the SaaS/database.

### Store Evidence Instead of Credentials

Audits can record **clientId, token family reference, issuedAt, expiry, scope identifiers, issuer, and revoke result** as needed. Do not log raw tokens or private signing keys.

## 17. Auditing SCIM Provisioning and Deprovisioning

SCIM typically syncs **Users and Groups** between IAM/IdP/IGA and SaaS. Auditing needs to check:

1. **Source identity/relationship** and desired target state.
2. **Target User ID**, Group ID, and tenant are mapped accurately.
3. Operation type: POST/PUT/PATCH/DELETE, business content changed.
4. **HTTP response**, SCIM errors, and retry/idempotency capability.
5. **Group.members** after the operation, not just read-only User.groups.
6. **Account active** or application state read back.
7. Whether local/direct grants outside SCIM are inventoried.
8. Whether still-live sessions/tokens/API keys are handled properly.
9. Event version when Mover/Leaver interleave.
10. Findings when targets cannot be verified.

### Timeout Scenario Example

A connector sends a PATCH to remove a group member, but times out before receiving an HTTP response. The log only records **TIMEOUT**; it must not be assumed to have definitely failed or definitely succeeded. Perform a **readback** before retrying to avoid unnecessary operations or state drift.

### SCIM User.active Is Not an Authorization Engine

An application may treat active=false as blocking an account, but **the extent of invalidating local sessions/tokens and access via other paths depends on the service provider**. The audit must determine actual behavior and any additional APIs/connectors required.

## 18. Auditing RBAC, ABAC, PBAC, and Effective Permissions

**Role-based Access Control (RBAC)** attaches permissions to roles; **Attribute-based Access Control (ABAC)** uses subject/resource/action/context attributes; **Policy-based Access Control (PBAC)** describes decisions via a policy set.

### Audit Layers

| Layer | What to Record |
|---|---|
| **Role definition** | Which permissions does the role grant and who manages it? |
| **Role assignment** | Who assigned/revoked it, on what basis, with what expiry? |
| **Group hierarchy** | Are there nested memberships and inherited permissions? |
| **Direct grant** | Are there permissions outside the catalog/IGA? |
| **ABAC attributes** | Attribute source, freshness, integrity, and version |
| **Policy evaluation** | Subject/action/resource/context, policyVersion, decision |
| **PEP enforcement** | Are actual actions Permitted/Denied accurately? |
| **Resource scope** | Tenant, project, data classification, and object ownership |

### An Example

Lan has the role **FINANCE_READER**, but **report.export** is only allowed with approval, current MFA, and the proper resource scope. If the API returns Permit based solely on role name, a log saying **role check passed** does not prove the ABAC guard was applied.

### Effective Permissions

Auditing needs to compute permissions from **role inheritance, nested groups, direct grants, resource policies, JIT eligibility/activation, and local accounts**, not merely capture a list of roles in the IdP.

**A single RoleRemoved event does not prove an action was revoked if the permission is still granted through another path.**

## 19. Auditing Access Request and Approval Workflows

An access request typically has these stages:

~~~mermaid
flowchart TD
    REQ[Access request created] --> VAL[Identity, purpose, scope validated]
    VAL --> SOD[SoD / risk / policy check]
    SOD --> APP[Manager / resource owner approval]
    APP --> DEC{Approve / Deny / Need info}
    DEC -->|Approve| PROV[Provision or JIT activation]
    DEC -->|Deny| END[Closed denied]
    DEC -->|Need info| VAL
    PROV --> READ[Target readback]
    READ --> CLOSE[Verified or remediation finding]
~~~

### Essential Audit Questions

- Does the beneficiary have a **valid employment/sponsor relationship**?
- Does the request have a **business reason, resource scope, and expiry**?
- Does the approver have **authority for the resource/tenant**?
- Is there any prohibited **self-approval or SoD conflict**?
- Is the approval still valid after a **newer Mover/Leaver event**?
- Did provisioning use the exact **approved entitlement**?
- Was the access scope changed after approval without re-approval?
- Did target readback confirm the permissions were granted correctly?

**Approval is a governance decision**, not evidence that provisioning actually occurred. And a previously granted approval **cannot override a newer JML policy**.

## 20. Auditing Access Reviews and Entitlement Certification

**Access review** is the process of certifying existing access, but the audit must evaluate **decision quality**, not just click completion rates.

### A Review Item Should Be Traceable For

- Beneficiary, target account, entitlement, and **effective permission**.
- Grant provenance: role, group, direct grant, request, or exception.
- Reviewer identity, authority, delegation, and SoD.
- Snapshot as-of, target observedAt, and policy/source version.
- Decision: RETAIN, REVOKE, MODIFY, NEED_MORE_INFO, ESCALATE.
- Reason/rationale and evidence provided to the reviewer.
- Fulfillment: changes dispatched.
- Readback: target permissions after the decision.
- Findings when partial, overdue, or unverified.

### Three Common Review Mistakes

1. **Bulk certifying all entitlements** without explaining actual permissions.
2. Closing a campaign when review collection finishes while **REVOKE actions have not been executed**.
3. Using RETAIN from a pre-Mover snapshot to **re-grant access already removed by JML**.

An audit conclusion should separate **review completion rate** from **verified remediation rate** and clearly state coverage.

## 21. Auditing Separation of Duties (SoD)

**Segregation of Duties** requires high-risk functions to be performed by independent subjects or under compensating controls.

Examples:

- **vendor.create** and **vendor.payment.approve**.
- **invoice.create** and **invoice.approve on the same invoice**.
- **user.assignRole** and **certify own grant**.
- **release.author** and **approve own release**.

### Auditing Static and Dynamic SoD

| Type | Primary Evidence |
|---|---|
| **Static SoD** | Assignment/entitlement sets, scope overlap, rule version |
| **Dynamic SoD** | Actor history, resource state, createdBy/approvedBy, runtime decision |
| **Cross-system SoD** | Person-account linking, cloud/SaaS/direct grants |
| **Exception/compensating control** | Risk owner, scope, expiry, approval, monitoring |

A role name alone is insufficient to detect toxic combinations. Auditing requires the **effective action set** by scope and **per-transaction history** when policy requires it.

### Exceptions Are Not a Way to Bypass Policy

If the organization allows an exception, there must be a **risk owner, reason, expiration, scope, compensating controls, and verification evidence**. Status **EXCEPTION_REQUESTED** does not yet mean execution is permitted.

## 22. Auditing PAM, JIT, Break-Glass, and Privileges

Privileged access has high impact, so auditing needs to go deeper than "user logged in".

| Object | Evidence |
|---|---|
| **PIM eligibility** | Who can request activation of an admin role? |
| **JIT activation** | Who activated it, approval/step-up, scope, TTL |
| **Privileged session** | Broker/session ID audit, commands, termination |
| **Root/admin credential checkout** | Recipient, approval, post-use rotation |
| **Break-glass account** | Emergency reason, user, alerts, post-review |
| **Cloud admin role** | Role binding, trust, target permissions |
| **Emergency policy override** | Actor, risk owner, effective duration |

**Eligible is not Active.** Auditing must distinguish activatable permissions, currently active permissions, open sessions, and still-live tokens/credentials.

### Example

PAM grants an admin role with a 30-minute duration. At minute 31, the **GrantExpired** event appears, yet an already-open SSH session can still execute commands. The audit must record **privileged session residual access**, not auto-close simply because grant metadata expired.

## 23. Auditing Non-Human Identities, Service Accounts, and Machine Identities

Non-human identities include **service accounts, bots, workload identities, CI/CD principals, device identities, and machine certificates**. They do not have an HRIS manager under the same employee model, but must have an **owner team, purpose, and lifecycle**.

### Minimum Checks

1. Does the workload/device have an **immutable ID, registry entry, and owner**?
2. Which credential is in use: **managed identity, federation, API key, password, certificate**?
3. Who has permission to **rotate, reissue, revoke, or change trust policy**?
4. Are permissions scoped accurately to **environment, tenant, action, and resource**?
5. Are there unnecessary long-lived/static credentials?
6. Is an account retired while its roles/secrets remain active?
7. Can CI jobs from forks/untrusted workflows obtain production credentials?
8. When a human owner is Mover/Leaver, are personal permissions revoked and ownership transferred?
9. Do logs separate the **workload principal** from the **human actor** who triggered automation?
10. Do target readback and runtime actions match desired state?

### A Common Mistake

A service principal has an **OWNER who left the company**, yet the workload continues running validly. The audit should not recommend blindly deleting the production service. It needs to **transfer ownership, inspect secrets known to the former owner, review runtime grants, and revoke human access**, then assess whether the workload truly needs those permissions.

## 24. Auditing Credential Vaults, Keys, and Certificates

Credentials and tokens have multiple distinct lifecycles:

| Secret/Credential | What to Check |
|---|---|
| **Vault token/lease** | Who can obtain it, TTL, scope, revoke status |
| **Static DB password** | Who can read it, rotation, target disable |
| **Dynamic DB credential** | Lease and whether target user/session remains |
| **SaaS API key/PAT** | Owner, scope, last use, issuer revoke |
| **OAuth refresh token** | Token family, rotation, reuse, and revoke |
| **TLS private key** | Key custody, certificate issuance, rotation |
| **Machine certificate** | Issuer, SAN, EKU, expiry, revocation/trust |
| **Cloud temporary credential** | Trust assumption, role, target validity |
| **Break-glass secret** | Custody, usage, dual control, post-review |

### Losing Access at the Vault Differs from Losing Access at the Target

If a departing employee **read an API key** and copied it externally, revoking **read secret** permission at the vault only prevents new reads. The copied key still works if the SaaS accepts it. Auditing needs to look for **target revoke/rotate** and evidence that the API no longer Permits it.

### Certificate Revocation Has Limits

A certificate marked revoked by a CA does not automatically terminate all **TLS sessions, legacy apps, or relying parties that do not check revocation**. Auditing must describe the enforcement mechanism, CRL/OCSP when used, TTL, and blocking capability at the PEP.

## 25. Event Schema and Structured Audit Logging Principles

To join data across multiple systems, audit events should have a **versioned schema, consistent field names, and clear semantics**.

Example taxonomy:

~~~text
Identity:
  IdentityCreated
  RelationshipActivated
  RelationshipMoved
  RelationshipTerminated

Authentication:
  AuthenticationSucceeded
  AuthenticationFailed
  SessionCreated
  SessionRevoked
  AuthenticatorAdded

Access Governance:
  AccessRequested
  AccessApproved
  AccessDenied
  ReviewDecisionRecorded
  SoDConflictDetected

Provisioning:
  EntitlementGrantRequested
  EntitlementGrantAcknowledged
  EntitlementGrantObserved
  EntitlementRevokeRequested
  EntitlementRevokeAcknowledged
  EntitlementRevokeVerified

Authorization:
  PolicyDecisionEvaluated
  ResourceActionPermitted
  ResourceActionDenied

NonHuman:
  WorkloadRegistered
  CredentialIssued
  CredentialRevoked
  WorkloadRetired

Control:
  AuditPolicyChanged
  AuditSinkUnavailable
  ReconciliationFindingOpened
  ReconciliationFindingClosed
~~~

The event names above are an **illustrative convention**, not a standard list supported by every product. The key point is avoiding generic names like **SUCCESS** lacking **operation, subject, resource, and result**.

### Schema Evolution

- Include **schemaVersion**.
- Use stable eventTypes; do not change field meanings without versioning.
- Distinguish **null / unknown / not applicable**.
- Do not use email or display name as a unique key.
- Maintain a mapping table from **vendor logs** to canonical events.
- Verify timestamp units and timezones.
- Do not drop an event merely because the record contains a new field.

## 26. Correlation and Causation: Linking Logs from HRIS to API

A JML event often spawns multiple asynchronous tasks. Two types of links are needed:

- **correlationId:** links events belonging to the same workflow/business request.
- **causationId / sourceEventId:** indicates which event or decision caused the next operation.

~~~mermaid
sequenceDiagram
    participant HR as HRIS
    participant IAM as IAM / IGA
    participant SCIM as SCIM Connector
    participant APP as Target App
    participant AUD as Audit Store
    HR->>IAM: Mover event E1, sourceVersion 7
    HR-->>AUD: E1
    IAM->>IAM: Compute desired grants
    IAM-->>AUD: Decision D1 causedBy E1
    IAM->>SCIM: Revoke group, operation O1
    SCIM-->>AUD: O1 dispatch/ack causedBy D1
    SCIM->>APP: PATCH /Groups / membership
    APP-->>SCIM: Response
    SCIM-->>AUD: Target operation response
    IAM->>APP: Readback effective grants
    APP-->>IAM: Current state
    IAM-->>AUD: Verification V1 causedBy O1
~~~

### Do Not Rely Only on Timestamps to Join

Two provisioning jobs can run concurrently for one person or the same target. Joining solely by **subjectId + nearest minute** can mislink requests. Request/operation IDs and versions are needed.

### Cross-System Mapping

HRIS **personId** and SaaS **targetAccountId** need to be linked via authoritative identity mapping. **Email changes, username reuse, or different tenants** must not cause two people to be merged mistakenly.

## 27. Time: occurredAt, effectiveAt, processedAt, and observedAt

In distributed systems, "when?" has multiple answers.

| Timestamp | Meaning |
|---|---|
| **occurredAt** | When the event originated at the source |
| **effectiveAt** | When the policy or relationship takes effect |
| **ingestedAt** | When the audit system received the event |
| **processedAt** | When the workflow/connector processed it |
| **approvedAt** | When the reviewer/approver decided |
| **fulfilledAt** | When the grant/revoke operation was executed |
| **observedAt** | When the target state was read |
| **verifiedAt** | When evidence became sufficient to confirm the audit condition |
| **expiresAt** | When the token/grant/session ends by design |

### Example of a Late Leaver

HRIS records Leaver **effectiveAt=16:00**, but the IAM webhook receives it at **16:03**, the connector removes the group at **16:05**, and CRM terminates the session at **16:07**.

If the audit only records **processedAt=16:05**, it misses **7 minutes of access exposure after effectiveAt**. A multi-timestamp timeline is needed, evaluating SLA against policy without automatically concluding a violation before knowing the rules and observability.

### Clocks and Event Ordering

- Normalize timestamps with appropriate timezone/UTC.
- Synchronize clocks and record clock-skew when detected.
- Do not assume event ingest order equals source order.
- Use **source version/sequence, idempotency, and fencing** for critical JML state.
- If timestamps conflict, record uncertainty rather than fabricating an exact timeline.

## 28. Data Provenance: Where Does Evidence Come From and How Trustworthy Is It?

An event is only valuable when its **source, authenticity, and context** are known.

| Source | Can Prove | Does Not Prove on Its Own |
|---|---|---|
| **HRIS authoritative record** | Employment/relationship state per source | SaaS session closed |
| **IAM desired-state log** | What permissions policy proposes | Target actually applied it |
| **Approval system** | Who approved/denied | Grant already exists |
| **SCIM connector log** | Operation sent/response | All effective permissions cut off |
| **SaaS entitlement readback** | Grant present/absent at read time | All tokens/sessions invalidated |
| **API authorization log** | Specific action Permitted/Denied | Other endpoints also check properly |
| **PAM session record** | Privileged action within brokered session | Credentials outside broker are gone |
| **Vault audit** | Principal fetched/generated secret | Secret was not copied |
| **SIEM correlation** | Links/alerts per rules | Legal conclusion or complete truth |

### Evidence Reliability

Consider **source authority, timestamp, coverage, integrity, collection errors, identity mapping, and policy version**. A screenshot can support an audit, but **lacking source/timestamp metadata** is typically weaker than API data collected under control and reconciled.

**Internal logs should not be treated as unforgeable merely because they reside in SIEM.** The pipeline and access to logs must be protected.

## 29. Architecture for Collecting and Distributing Audit Events

~~~mermaid
flowchart TD
    HR[HRIS / Contract Events] --> COL[Log Agents / Event Collectors]
    ID[IdP / SSO / MFA] --> COL
    IAM[IAM / SCIM / PAM / Vault] --> COL
    AP[Applications / APIs / Cloud] --> COL
    COL --> SAN[Schema Validation + Redaction]
    SAN --> BUS[Durable Event Transport]
    BUS --> RAW[(Protected Raw Evidence)]
    BUS --> NORM[Canonical Event Processing]
    NORM --> STORE[(Searchable Audit Store)]
    STORE --> DET[Detection / SIEM]
    STORE --> RECON[Reconciliation / Audit Queries]
    RAW --> AUDIT[Audit Evidence Review]
    RECON --> AUDIT
    DET --> RESP[Incident / Remediation]
~~~

### Required Properties

1. **TLS/mTLS or authenticated channel** from source to collector.
2. **Authorization and integrity** for event producers; prevent spoofed sources.
3. **Schema validation**, identifying events missing critical fields.
4. **Secret redaction** prior to writing or forwarding.
5. **Buffering, backpressure, retry** when sink is unavailable.
6. Use **eventId** and deduplication to prevent duplicate writes.
7. Monitoring **dropped events, lag, and collection coverage**.
8. Separate **raw evidence** from normalized data to preserve provenance when needed.
9. **Role-based access** for those searching or exporting logs.
10. Retention, archive, and deletion per applicable policy/law.

### Avoid Turning the Logging System into a Leak Point

Audit events contain identities, IPs, devices, resource IDs, and sensitive actions. Collectors or dashboards with overly broad permissions can become major data leak sources. Protecting the audit pipeline is part of IAM auditing.

## 30. Ensuring Integrity and Preventing Audit Log Tampering

A log record can be altered by privileged operators, attackers, or misconfiguration. To strengthen evidentiary value, use:

- **Append-only storage** and permissions disallowing arbitrary modification/deletion.
- **WORM/retention lock** where supported by system and policy.
- **Digital signatures/MACs** on batches or events per trust model.
- **Hash chaining** or log transparency mechanisms when needed.
- **Independent log export** to a protected zone isolated from the audited system.
- **Access controls, separation of duties, and auditing of log management operations themselves**.
- **Clock synchronization, schema/provenance, and immutable evidence references**.
- Monitoring log loss, event sequence gaps, and audit policy modifications.

### Illustrative Hash Chain

~~~text
H0 = Hash(initial_metadata)
H1 = Hash(H0 || canonical_event_1)
H2 = Hash(H1 || canonical_event_2)
H3 = Hash(H2 || canonical_event_3)
~~~

This model helps detect **modifications to records in the chain if the checkpoint/head hash is independently protected**. If an attacker can alter both the entire chain and the checkpoint without a trusted anchor, an internal hash chain alone is insufficient. Hashing techniques also **do not prove the recorded event is truthful** if the producer is already compromised.

### Audit Logs of the Audit System Itself

Need to record:

- Who changed retention/audit policies?
- Who is allowed to export/download evidence?
- Did anyone disable or lower log levels?
- Did the system lose collectors, clocks, signing keys, or storage?
- Who changed SIEM/dashboard permissions?
- Are there unusual queries targeting sensitive users' logs?

**Subjects who could hide their tracks should not have full authority to self-approve audit control changes** when SoD policy requires independence.

## 31. Privacy, Data Minimization, and Retention

IAM auditing processes personal data, access behaviors, and information that could reveal system architecture. **Collecting more does not mean safer**.

### Practical Principles

1. **Purpose limitation:** define specific audit/incident/compliance purposes.
2. **Data minimization:** collect enough to verify controls, without storing raw secrets.
3. **Need-to-know:** only auditors/Security/owners see relevant portions.
4. **Pseudonymization** where appropriate, while maintaining authoritative ID mapping in a protected system.
5. **Retention schedule** by event type, risk, and applicable requirements; there is no universal retention period for all organizations.
6. **Deletion/archival procedure** following policy and legal hold when applicable.
7. **Cross-border/third-party sharing** must undergo appropriate review and controls.
8. **Access logs of audit logs:** audit who views/exports evidence.
9. **Avoid secondary uses:** do not use login data to evaluate individual productivity outside authorized purposes.
10. **Secure exports:** minimize fields, restrict recipients, and limit access duration.

### What Not to Log

- Raw passwords or password reset secrets.
- Reusable session IDs/cookies.
- OAuth access/refresh tokens.
- Private keys, API keys, OTP/MFA recovery codes.
- Full proofing documents if unnecessary.
- Full payloads containing customer data or sensitive content where audit only needs metadata.

### Tension Between Immutable Audit and Data Deletion Rights

If deletion or data restriction obligations apply, an **appropriate retention and legal hold architecture** is needed; do not promise an immutable record can be altered/deleted at any time. Tokenization, cryptographic erasure, or separating PII mappings can be used depending on requirements, while evaluating the impact on verifiability and applicable policies.

## 32. Coverage and Limitations of Audit Conclusions

An IAM audit may miss:

- Local accounts in legacy applications.
- Direct grant permissions outside IdP/IGA.
- Nested groups and role hierarchies not exported.
- Temporary cloud roles, API keys, PATs, or service principals.
- SaaS sessions lacking a logout API.
- OAuth JWTs still accepted by RS due to caching.
- Operations on long-lived WebSocket/SSH/DB sessions.
- External contractors/guests residing in another tenant.
- Logs lost due to collector outages.
- Data plane not recording object-level authorization decisions.

### Avoid Overclaiming

Instead of saying **"All access revoked"**, a more accurate report might be:

> Target CRM User no longer holds SALES_EXPORT membership and the report.export API from the tested account returned Deny at 16:07; PATs issued by the legacy application could not be verified because the connector lacks an inventory API.

Conclusion strength must match **coverage, evidence freshness, and test reliability**.

### Sampling and Assurance Level

Audits may use full-population testing, risk-based sampling, or targeted inspection. When sampling, state the **population, sampling method, timeframe, and extrapolation limits**; do not turn results from a few accounts into a guarantee for all accounts.

## 33. Security Detection from Audit Events

The audit trail is also a source for detection engineering, though alerts do not replace control effectiveness audits.

| Detection Use Case | Signal | Action |
|---|---|---|
| **Privileged grant outside workflow** | Admin role assigned without approval reference | Alert, inspect grant provenance |
| **Self-approval** | Requester also approves own grant when prohibited by policy | SoD finding |
| **Leaver residual access** | Action Permitted after effectiveAt | Incident/containment |
| **Impossible privilege chain** | Create user → grant admin → disable audit | Investigate control privileges |
| **MFA reset anomaly** | Factor removed followed by unusual admin action | Step-up/incident |
| **Secret exfiltration suspicion** | Workload reads bulk unfamiliar secrets | Revoke/limit vault role |
| **SCIM deprovision failure** | Prolonged target error/timeout | Remediation/negative test |
| **Unowned service identity** | Privileged workload without owner | Assign owner/restrict |
| **Audit logging disabled** | Sink/retention turned off, scope reduced | High-priority security alert |
| **Bulk certification anomaly** | Manager retains many admin rights very rapidly | Review quality investigation |
| **Stale grant reappears** | Regrant after JML revoke with old sourceVersion | Fencing incident |
| **Cross-tenant denial pattern** | Requests to another tenant's resources | Investigate mapping/abuse |

### Detection Must Have Context

A login from a new address may be valid VPN/roaming; a service reading many secrets may be an approved rotation job. **Business context, policy, workload purpose, and false positives** must be evaluated rather than inferring malice from a single log.

## 34. Illustrative Audit Queries and Analysis

With a canonical event store, questions can be asked such as:

- Which **Leavers** have Permitted actions after effectiveAt?
- Which admin roles were assigned **without approval**?
- Which REVOKE review items lack a **target readback**?
- Which **RETIRED** workloads are still being issued credentials by STS?
- Which connectors have high rates of timeouts or unknown outcomes?
- Which SaaS accounts cannot be mapped to any **person/workload identity**?

### SQL Example Analyzing Leaver Residual Access

~~~sql
-- Schema and syntax are illustrative, not directly applicable to every log store.
SELECT
    a.subject_id,
    a.target_system,
    a.action,
    a.occurred_at,
    l.effective_at
FROM authorization_events AS a
JOIN relationship_terminations AS l
  ON a.subject_id = l.subject_id
 AND a.relationship_id = l.relationship_id
WHERE a.decision = 'PERMIT'
  AND a.occurred_at >= l.effective_at
  AND a.occurred_at < l.effective_at + INTERVAL '7 days';
~~~

This is a **PostgreSQL-like** example, not representative of every SQL dialect or every event source.

### Handling Exceptions During Analysis

- Use the exact **relationshipId** if a person has multiple relationships.
- Actors/workloads acting on behalf of someone else must be linked accurately.
- Align timezones and account for clock skew.
- Do not trust a **decision=PERMIT** claim if it came from policy simulation rather than enforcement.
- Multiple duplicate logs for one operation must be deduplicated.
- Late-arriving events require appropriate watermark/reprocessing windows.
- Business exceptions and access scopes must be evaluated per policy.
- Absence of events does not mean absence of actions if **coverage is incomplete**.

## 35. Reconciliation and Residual Access Evidence

**Reconciliation** compares **desired state** per JML/approval/policy against **observed state** at the target.

### A Discrepancy-Finding Model

~~~text
desired = deriveAllowedGrants(
    identity.relationships,
    jobRoles,
    currentApprovals,
    exceptions,
    currentPolicy
)

observed = collectEffectiveAccess(
    targetAccounts,
    directGrants,
    groupHierarchy,
    resourcePolicies,
    activeSessions,
    temporaryCredentials
)

unexpected = observed - desired
missing = desired - observed

for each unexpected:
    createFinding(
        subject,
        target,
        sourceGrant,
        risk,
        owner,
        dueAt,
        evidenceRefs
    )
~~~

The pseudocode only illustrates the concept. **Simple set subtraction cannot fully model time/conditions/deny precedence/SoD**, so real implementations must compute **effective permissions** according to target semantics.

### How to Close a Finding

A finding should have:

1. Verified discrepancy data.
2. Owner/remediation plan and deadline.
3. Authorized revoke/modify operation or exception.
4. Post-remediation target state readback.
5. Negative authorization test if warranted by risk.
6. Status of related tokens/sessions/connections.
7. Audit evidence references and closure approver.

**Do not close a finding merely because the connector ticket moved to Done.** Closure must reflect verified conditions.

## 36. Event Ordering, Retry, Duplicates, and Stale Decisions

IAM event streams may arrive late or repeat due to webhooks, queues, and connector retries.

| Scenario | Audit Risk | Control |
|---|---|---|
| **Duplicate event** | Overcounting grants/revokes | Event ID/deduplication |
| **Out-of-order** | Old Mover overwrites newer Leaver | Source version and event fencing |
| **Timeout unknown outcome** | Reporting Failed even though target changed | Readback before retry |
| **Source clock skew** | Wrong timeline | Multiple timestamps, clock monitoring |
| **Partial failure** | One target removed, another remains | Per-target outcome/finding |
| **Delayed ingestion** | Alerts/queries miss recent data | Ingestion lag/watermark |
| **Log loss** | False "no events" conclusion | Gap detection, durable transport |
| **Rollback** | Restoring revoked roles/tokens | Desired state version check |
| **Rejoiner** | Reusing account/email with wrong old roles | Stable IDs and relationshipVersion |
| **Concurrent decisions** | Overlapping approvals/revokes | Conflict handling and policy revalidation |

### Pseudocode to Audit a Revoke Decision

~~~text
function verifyRevocation(item, decision):
    if not validDecisionAuthority(decision.reviewer, item):
        return FINDING_UNAUTHORIZED_DECISION

    current = loadAuthoritativeLifecycle(item.subjectId)
    if newerLifecycleEvent(current, decision.sourceVersion):
        return REEVALUATE_CURRENT_STATE

    observed = readTargetEffectivePermissions(
        item.targetAccountId,
        item.entitlement,
        item.resourceScope
    )

    if observed.unavailable:
        return FINDING_UNVERIFIED_TARGET

    if observed.permissionStillEffective:
        return FINDING_RESIDUAL_ACCESS

    if item.riskRequiresRuntimeTest:
        result = safeNegativeAuthorizationTest(item)
        if result != DENY:
            return FINDING_RUNTIME_ACCESS_STILL_PERMITTED

    return VERIFIED_WITHIN_TESTED_COVERAGE
~~~

**This is pseudocode.** A permission removed from role A but still present via group B must be treated as **still effective**. An audit decision does not itself fix the role; remediation requires a separate workflow and risk evaluation of the operation.

## 37. Auditing Identity Data Quality and Account Mapping

An IAM system may contain flawed data leading to logs that are "technically correct, wrong subject".

### Issues to Detect

- **Duplicate identity**: one person has two unlinked person IDs.
- **Wrongly merged identity**: two people have permissions or histories merged.
- **Username/email reuse**: an old account mistakenly attached to a new person.
- **Orphan account**: a target account without a valid owner/relationship.
- **Unmapped workload**: a service principal lacking a registry entry.
- **Wrong tenant**: assignment in an incorrect tenant.
- **Stale job/department**: policy computes roles from outdated HRIS fields.
- **Group mapping drift**: an IdP group changes semantics in SaaS.
- **Missing grant provenance**: cannot locate request/baseline/exception.
- **Broken correlation**: events mislinked due to missing immutable IDs.

### Why Audits Cannot Rely Solely on Email

An email can change when an employee changes names, switches domains, or is reused after someone leaves. Audits should bind **persistent identity IDs** and **specific target account IDs**, along with mapping validity intervals. Avoid inferring users solely from display names.

## 38. Metrics for Evaluating IAM Audit Effectiveness

| Metric | Meaning | Limitations |
|---|---|---|
| **Audit event coverage** | Share of systems/action types with logs | Having logs does not mean sufficient fields |
| **Identity mapping coverage** | Share of target accounts linked to identities | Incorrect mappings can still report 100% |
| **JML processing latency** | Time from source event to processing | Differs from runtime revoke latency |
| **Leaver residual access window** | Duration access remains Permitted after effectiveAt | Requires target evidence |
| **Verified revocation rate** | Revokes with passing target readback/test | HTTP ack must not count as verified |
| **Access review completion** | Review items with valid decisions | Does not reflect remediation |
| **Review remediation closure** | REVOKE/MODIFY remediated | Requires reading effective permissions |
| **Privileged access coverage** | Admin/JIT/PAM events inspected | May miss direct grants |
| **SoD conflicts detected** | Toxic combinations identified | Depends on rule coverage |
| **Orphan accounts/identities** | Accounts without owners/basis | Must distinguish valid services |
| **Authentication anomaly rate** | Unusual login/MFA events | Has false positives |
| **Audit ingestion lag** | Delay of events reaching SIEM/store | Affects timelines and alerts |
| **Dropped/invalid event rate** | Lost or schema-failing events | Impacts reliability |
| **Policy changes with approval** | Sensitive changes with review | Approval alone does not prove policy safety |
| **Evidence freshness** | Age of target/source data during audit | Stale snapshots can mislead |
| **Open high-risk findings** | Unresolved risks | Must have owners and SLAs |

### Avoid Vanity KPIs

A campaign with **100% review completed** where 20 admin permissions remain after REVOKE is not a successful control outcome. Metrics should prioritize **demonstrable reduction of unauthorized access**, not merely administrative action counts.

## 39. Testing the IAM Audit System

| Test Case | Scenario | Expected Outcome |
|---|---|---|
| **Joiner** | Account created for right person and role | Chain source → approval → provision → readback |
| **Mover** | Sales → Finance | Records old role removed and new role granted |
| **Leaver** | IdP disabled but SaaS token remains | Residual access finding |
| **Rejoiner** | Same email, new relationship | Does not mislink historical access |
| **Multiple relationships** | One relationship ends, another remains | Correct relationship scope |
| **Self-approval** | User approves own admin request when banned | SoD finding and Deny |
| **Bulk review** | Manager certifies sensitive roles in bulk | Audit reason, risk flag |
| **SCIM timeout** | PATCH has unknown outcome | Do not self-report verified; readback |
| **Nested groups** | Direct role removed, nested role still grants access | Effective permission still detected |
| **JWT stale claim** | Role revoked, token still valid | Audit/runtime checks action Deny per policy |
| **PAM expiry** | Admin grant expired but SSH session remains | Session residual detected |
| **Workload retire** | Service principal still has cloud role | Finding |
| **Untrusted CI** | Fork job attempts to fetch production token | Deny and log action |
| **Secret leakage** | Raw token appears in logs | Redaction/test prevents storage |
| **Wrong tenant** | Account A accesses resource B | Deny + auditable target |
| **Out-of-order JML** | Old Mover event arrives after Leaver | Version/fencing prevents regrant |
| **Duplicate event** | Queue redelivers same eventId | Does not double-count or mis-operate |
| **Clock skew** | Producer clock drifted | Timeline includes error metadata |
| **Audit sink outage** | Collector cannot receive logs | Buffer/gap alert; do not silently drop |
| **Log tampering** | Attempt to alter/delete records | Detected or blocked by design |
| **Unauthorized audit read** | Another user views user logs | Deny |
| **Evidence export** | Auditor downloads data | Proper permissions, redaction, and audit |
| **Retention expiry** | Record reaches retention limit | Handled per retention/legal hold policy |
| **Policy change** | Admin disables logging | Approval/audit/alert per risk |
| **Negative runtime test** | Grant revoked yet API still Permits | Do not close finding |
| **Partial coverage** | SaaS lacks entitlement API | Report unverified, do not assume clean |

### Test Categories

1. **Event schema & serialization:** required fields, enums, versions.
2. **Provenance & identity mapping:** stable IDs, target mapping.
3. **End-to-end JML:** proofing, entitlements, session/token termination.
4. **Access governance:** approval, SoD, reviews, and remediation.
5. **Distributed systems:** retries, duplicates, ordering, clock skew.
6. **Security of logs:** tamper evidence, role separation, exports.
7. **Privacy:** masking, retention, no raw secrets.
8. **Reconciliation & negative access:** target Deny after revocation.
9. **Failure injection:** collector outage, target unavailable, stale cache.
10. **Compliance/control evidence:** reproducible queries and scope.

## 40. Runbook: When Audits Lack Sufficient Evidence or Detect Discrepancies

### A. Required Event Not Found

1. Identify **event type, source system, subject/account, and time window**.
2. Check logging configuration, schema mapping, and collection coverage.
3. Check collector lag, dead-letter queue, dropped events, and permissions.
4. Check timezone, clock skew, and source version.
5. Retrieve raw source evidence if available and authorized.
6. Mark **UNVERIFIED/EVIDENCE_GAP**, do not assume the event did not happen.
7. Remediate the pipeline and add tests against log loss.

### B. IAM Reports REVOKE but Target Still Permits

1. Gather **source event, approval/decision, connector operation ID**.
2. Verify correct target account, tenant, entitlement, and scope.
3. Read back direct grants, nested groups, role inheritance, and local accounts.
4. Check OAuth tokens, refresh tokens, SaaS sessions, PAM, and independent credentials.
5. Block sensitive actions at PEP/resource server if feasible.
6. Create finding/incident with owner, SLA, and evidence.
7. Close after target accurately Denies within tested scope.

### C. Suspected Log Modification or Deletion

1. Preserve evidence sources and restrict further changes.
2. Check IAM permissions managing audit sink, storage, and retention.
3. Compare hashes/signatures/checkpoints or independent exports when available.
4. Inspect raw source logs, sequence gaps, and administrative operations.
5. Handle incident and distinguish **log tampering** from legitimate ingestion/retention errors.
6. Do not alter/delete original records to make a "cleaner timeline"; record a separate correction event.

### D. Access Granted Without Approval

1. Identify grant source: birthright, policy auto, direct, exception, or manual.
2. Check account/identity mapping and grant timestamp.
3. Compare against policy/SoD and approval requirements for that entitlement.
4. Check executing actor, delegated authority, and role policy version.
5. If grant violates policy, restrict or revoke per process/risk.
6. Reconcile target, open finding, and prevent recurrence.

### E. Leaver Retains Access in a Legacy System

1. Retrieve HRIS effectiveAt, relationshipId, and target account ID.
2. Determine whether the system lacks SCIM/session APIs or only the connector failed.
3. Prioritize disabling accounts/credentials via authorized channels.
4. Check local sessions, API keys, SSH/VPN/DB connections.
5. Apply compensating controls at gateway/network/resource policy as appropriate.
6. Read back and test action Deny.
7. Document **coverage, risk, owner, and deadline**, without declaring clean if unproven.

## 41. End-to-End Scenario: Lan's Audit Journey

Suppose an enterprise uses **HRIS, IAM/IGA, an IdP supporting MFA and SSO, CRM provisioned via SCIM, Finance API using RBAC/ABAC, PAM**, alongside CI/CD and service principals.

### Stage 1 — Joiner

HRIS creates identityId **person-2046** and relationship with effectiveAt. IAM/IdP creates the account; MFA enrollment succeeds. Business role SALES_READER is granted per policy. An additional export permission receives resource owner approval.

The audit trail links **HRIS identity event, proofing reference, MFA enrollment metadata, role mapping policy, approval, and target SCIM readback**. Neither MFA secrets nor passwords are logged.

### Stage 2 — Access Request and Authorization

Lan requests CUSTOMER_EXPORT to complete a project. The manager approves the business need, while the resource owner restricts scope to tenant A only. Access is granted with an expiry; the API checks **subject, action, resource, tenant, authentication assurance, and policyVersion**. The audit sees not only grant SUCCESS, but also the **approved scope**.

### Stage 3 — Mover

Lan transfers Sales → Finance. IAM computes the new desired state and removes Sales Export. The SCIM connector returns an acknowledgement, yet another local CRM group still grants **customer.export**. Reconciliation detects that observed effective permissions do not match desired. The audit opens a **ResidualAccessFinding**, rather than closing Mover because the job reported Done.

### Stage 4 — Remediation

The owner identifies the directly assigned local group from earlier. IAM/app admin removes that group, and the resource server test of **customer.export** on a controlled resource returns Deny. The audit links finding → remediation → readback → negative test, with verifiedAt and coverage.

### Stage 5 — Access Review and SoD

The quarterly campaign reviews Finance permissions. An authorized reviewer confirms **REPORT_READER**, but cannot self-certify **PAYMENT_APPROVER** if SoD policy forbids self-review. The audit inspects reviewer identity, decision, snapshot/sourceVersion, reason, and fulfillment, not just the Certified count.

### Stage 6 — Leaver

Lan leaves effective 16:00. IdP blocks login and revokes sessions; SCIM disables the account; OAuth AS handles refresh tokens; PAM terminates sessions. A legacy SaaS does not support global logout and retains a PAT. The audit checks down to the **target API action** and records a finding for the unrevoked PAT; Security handles the issuer key and verifies Deny afterward.

### Stage 7 — Service Ownership Handover

Lan previously managed a reporting bot. When Lan becomes a Leaver, personal permissions on vault/CI are removed, while the valid production bot is transferred to an owner team. The audit verifies the dedicated workload principal, secret rotation per exposure risk, and remaining appropriate target grants; it does not blindly delete the workload merely because the human owner departed.

### Key Takeaways

**IAM auditing is a verifiable chain of evidence**, not a report saying "all jobs succeeded". JML relationships, approvals, effective permissions, session/token logs, target system states, and behavioral tests must be linked by clear identifiers, timestamps, and policies.

## 42. Checklist for Building Reliable IAM Audits

1. **Purpose:** Which control/risk is the audit evaluating?
2. **Scope:** Are systems, tenants, time windows, and population defined?
3. **Definitions:** Are logs, audit trails, access reviews, monitoring, and compliance distinguished?
4. **Source of truth:** Are HRIS/contracts and workload registries trustworthy?
5. **Identity linking:** Are personId/relationshipId/targetAccountId stable?
6. **Actor:** Are requester, beneficiary, approver, connector, and resource owner separated?
7. **Event schema:** eventId/type/version, action, outcome, policy version?
8. **Correlation:** Are sourceEventId, causationId, operationId, and correlationId present?
9. **Timestamps:** occurredAt, effectiveAt, observedAt, and ingestedAt?
10. **Joiner:** Do proofing, enrollment, baseline, and approvals have evidence?
11. **Mover:** Is old access removed before/as new access is granted per risk?
12. **Leaver:** Are target actions actually Denied after effectiveAt?
13. **Rejoiner:** Is old access prevented from resurrecting by historical email?
14. **SSO:** Are IdP sessions and local RP sessions cleanly separated?
15. **OAuth:** Is token issued/revoked distinguished from resource action enforced?
16. **SCIM:** Is connector ack distinguished from target readback?
17. **RBAC:** Are role/group/direct grants and hierarchy computed?
18. **ABAC:** Are attributes, sources, and freshness trustworthy?
19. **SoD:** Do static/dynamic conflicts have rules, scope, and evidence?
20. **Access request:** Are approver authority, business need, and expiry valid?
21. **Access review:** Do decisions have provenance and versions; do revokes have fulfillment?
22. **PAM/JIT:** Are eligible/active/session/credential audited separately?
23. **Non-human:** Do services/workloads/devices have owners, purpose, and lifecycles?
24. **Vault/secrets:** Are raw credentials excluded from logs; are rotation/revocation verified at targets?
25. **Audit pipeline:** Source authenticity, schema, redaction, and delivery?
26. **Availability:** Are collector lag, dropped events, and sink outages alerted?
27. **Integrity:** Append-only/WORM/signing/checkpoints per risk?
28. **Audit of audit:** Who modifies log policies, retention, or exports?
29. **Privacy:** Minimal collection, clear access controls, and retention?
30. **Versioning:** Do out-of-order JML events avoid causing regrants?
31. **Reconciliation:** Desired vs observed and runtime access?
32. **Evidence quality:** Are source, timestamp, completeness, and confidence known?
33. **Coverage:** Are missing local SaaS/API/PAT or target logs explicitly stated?
34. **Testing:** Are there end-to-end positive/negative JML, SoD, and revocation tests?
35. **Metrics:** Are verified revocation, residual window, and review completion tracked separately?
36. **Findings:** Does each issue have risk, owner, SLA, control, and evidence?
37. **Closure:** Is control effectiveness proven within the audited scope?
38. **Limits:** Do reports avoid claiming beyond observable data?

### Key Takeaways

**IAM auditing is an evidence-based audit process for identities and access rights to determine who was granted what access, by whom, under which policy, when, and whether effective access is accurate.** The core principle is **never confusing logging with auditing, approval with provisioning, connector success with target state, or session closure with all credentials being revoked**. A reliable system requires **event schemas, stable identity mapping, correlation, timestamps/provenance, log protection, privacy, reconciliation, and negative authorization tests**. Within **Joiner–Mover–Leaver**, auditing must cover **IdP/SSO, SCIM, RBAC/ABAC/PBAC, SoD, access reviews, PAM/JIT, service/workload identities, tokens, and credentials**, while evaluating **residual access** using evidence from target systems rather than looking only at administrative task statuses.
