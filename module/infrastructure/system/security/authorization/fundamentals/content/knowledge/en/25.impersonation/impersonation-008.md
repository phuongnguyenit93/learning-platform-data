# Auditing Actor and Subject: Recording the Real Actor During Impersonation

In a SaaS system, support agent **U-S01** is authorized to open a support session to act on behalf of customer **U-C17** in order to investigate why a document is not appearing. If the system records audits with only **userId=U-C17** because the UI is in "logged in as customer" mode, investigators may falsely conclude the customer edited the document themselves. Conversely, recording only **actor=U-S01** omits which customer's permission context the agent acted under, in which tenant, and under which support session.

**Auditing actor and subject in impersonation** means collecting and linking trustworthy evidence of **who actually performed the action** (**actor**), **who was being represented** (**effective subject**), **what permissions were exercised**, **tenant/resource scope**, and **execution outcome**. The two identities must never be conflated, nor may the real actor be replaced by the simulated subject in audit logs.

**Core principle:** Impersonation **does not turn a support agent into the real customer**, and does not automatically grant all of the customer's permissions to the support agent. Every request must be authenticated, authorized within the impersonation context, and enforced server-side. Audits must distinguish **request**, **authorization decision**, and **committed data modification**. An audit event is solely recorded system evidence—**not a permission itself**.

This lesson belongs to the **Impersonation** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, applying the **subject – action – resource – context** model, RBAC/ABAC, object- and tenant-level permissions, PEP/PDP/PIP/PAP defenses, policy management, auditing, and testing unauthorized access. All code and IDs in this lesson are illustrative examples, not descriptions of a running production system.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **real actor**, **authenticated principal**, **effective subject**, **target account**, **human identity**, **executor workload**, and session approver.
2. Understand why logging a single **userId** field makes audits ambiguous under impersonation, delegation, and on-behalf-of (OBO).
3. Design auditing for **start, approve, use, deny, end, revoke, expire**, and compromised-session scenarios.
4. Link **actor – subject – impersonation session – tenant – resource – action – policy decision – execution outcome** using trusted IDs and versions.
5. Prevent clients from self-setting **actorId**, **effectiveSubjectId**, **reason**, **approvedBy**, or **tenantId** to legitimize actions.
6. Understand **actor-only, subject-only, dedicated policy, intersection, and constrained delegation** permission models, and why unconditional subject-only is unsafe.
7. Apply structured auditing across APIs, GraphQL, service-to-service calls, workers, caches, exports, and webhooks.
8. Build database tables, transactional outboxes, audit read controls, integrity protections, and avoid logging secrets.
9. Organize tests for self-approval, wrong tenant, post-revocation operations, races/TOCTOU, and audits diverging from actual data.
10. Use audits for investigation without guessing the real actor solely from IP, email, UI, or timestamps.

## 2. Terms That Must Not Be Conflated

| Term | Example | Meaning |
|---|---|---|
| **Real actor** | U-S01 | Person actually executing the operation; under impersonation, still U-S01 |
| **Authenticated principal** | U-S01 | Principal authenticated at entry point via trusted session/token |
| **Actor human identity** | H-S01 | Human tied to the actor, used for SoD and secondary accounts |
| **Effective subject** | U-C17 | Principal whose context the session represents for certain actions |
| **Target account** | U-C17 | Account selected for support; does not yet mean session is authorized |
| **Impersonation session** | IMP-701 | Specific act-as authorization/session record with scope, status, expiry |
| **Approver** | U-A09 | Person approving the session when policy requires approval |
| **Verified tenant** | T-ALPHA | Tenant verified by server for the operation |
| **Resource owner** | U-C17 or another | Ownership relation on the object, not equal to subject by default |
| **Executor workload** | W-3 | Service/worker running a job; not the initiating human actor |
| **Delegator** | Delegating entity | May exist in delegation; not identical to effective subject |
| **Requester** | U-S01 | Person requesting to open a session or enqueue a job; may differ from executor |

Example support request:

~~~text
Authenticated principal = U-S01
Real actor              = U-S01 (human H-S01)
Effective subject       = U-C17
Impersonation session   = IMP-701
Verified tenant         = T-ALPHA
Action                  = document:read
Resource                = D-101
Policy source           = support-impersonation-policy v7
~~~

A proper audit event **must retain both U-S01 and U-C17** in separate fields. When no impersonation is active, **realActorId == effectiveSubjectId** or effectiveSubjectId may be omitted; the schema must explicitly express semantics rather than inferring them from missing fields.

### 2.1. "Subject" in Authorization Decisions Is Not Always Effective Subject

In the general model, **subject** is the entity evaluated by policy. Under impersonation, decisions usually require the **pair of real actor + effective subject**, plus session and bounds. Implementations can represent them in a **composite subject** object rather than silently replacing subject with the customer user.

Example:

~~~text
subject = {
  actor: U-S01,
  effectiveUser: U-C17,
  impersonationSessionId: IMP-701,
  actorAssurance: step-up-verified
}
action = document:read
resource = Document D-101
context = {
  tenant: T-ALPHA,
  purpose: support-case-901,
  policyVersion: v7
}
~~~

Policy can require that the actor is authorized to support the tenant and the subject can view D-101, then further constrain actions permitted within IMP-701.

### 2.2. "Who Actually Did It?" Differs from "Whose Permissions Are Evaluated?"

In a support model, an actor may perform limited reads **based on target permissions**. That does not mean the actor assumes the target's identity or gets recorded in **createdBy/approvedBy** as if the target acted themselves. For writes, the domain model may need separate **performedByActorId** and **onBehalfOfSubjectId** fields; accounting/SoD rules must be defined explicitly.

### 2.3. Impersonation Differs from Logging In with Customer Passwords

Legitimate impersonation requires an authorized, traced session. **Never ask customers to disclose passwords or tokens**, and never silently swap browser sessions for customer credentials. If support knows a customer's password and logs in directly, AuthN logs show only the customer, breaking accountability and undermining controls.

## 3. Example Multi-Tenant SaaS Scenario

A document-management SaaS has two tenants:

| Principal | Role/Relationship | Tenant |
|---|---|---|
| **U-S01 / H-S01** | SupportAgent with bounded support permissions | Approved scope, no global permissions by default |
| **U-C17 / H-C17** | ProjectEditor, owner of records needing support | T-ALPHA/P-10 |
| **U-C29 / H-C29** | ProjectViewer | T-ALPHA/P-20 |
| **U-C70 / H-C70** | TenantAdmin | T-BETA |
| **U-A09 / H-A09** | SupportApprover | Scope to approve support sessions |
| **W-3** | SupportJobWorker | Processes valid jobs only |

Documents:

| ID | Tenant | Project | Owner | Classification |
|---|---|---|---|---|
| D-101 | T-ALPHA | P-10 | U-C17 | internal |
| D-102 | T-ALPHA | P-20 | U-C29 | confidential |
| D-201 | T-BETA | P-90 | U-C70 | internal |

Session **IMP-701**:

~~~json
{
  "sessionId": "IMP-701",
  "actorUserId": "U-S01",
  "effectiveSubjectId": "U-C17",
  "verifiedTenantId": "T-ALPHA",
  "supportCaseId": "CASE-901",
  "allowedActions": ["document:read", "ui:inspect"],
  "resourceScope": { "projectId": "P-10" },
  "status": "active",
  "expiresAt": "2026-12-01T11:00:00Z",
  "policyVersion": "v7"
}
~~~

Operations:

| Request in IMP-701 | Expectation | Required Trail |
|---|---|---|
| U-S01 views D-101 | May Permit | Actor U-S01, subject U-C17, action read, D-101, session IMP-701 |
| U-S01 edits D-101 | Deny because scope is read/inspect only | Deny with no UPDATE, reason ACTION_NOT_ALLOWED |
| U-S01 views D-102 | Deny because outside project/object scope | No D-102 metadata returned if out of bounds |
| U-S01 views D-201 | Deny cross-tenant | Source tenant and resource tenant cross-checked server-side |
| U-S01 uses IMP-701 post-expiry | Deny | EXPIRED against trusted clock |
| U-S01 starts another session for U-C70 without grant | Deny | No active session created |
| W-3 processes job after IMP-701 revoked | Never use cached Permit | Job, real requester, workload, session version, outcome |

**Supporting U-C17** does not grant visibility into every document owned by tenant T-ALPHA. Object gates, field policies, document states, and action limits still apply.

## 4. Why Auditing Only `userId` Is Wrong

Suppose an API emits:

~~~json
{
  "action": "document:update",
  "userId": "U-C17",
  "resourceId": "D-101",
  "result": "success"
}
~~~

This record **does not tell us**:

- Did U-C17 actually log in?
- Was an agent impersonating U-C17?
- Who issued the impersonation session, and why?
- Was the authority direct permission, support access, or delegation?
- Which policy decision was evaluated?
- Did the UPDATE actually commit or did the API just return HTTP 200?
- Was the resource's tenant verified?

Inferring "the customer updated D-101 themselves" leads to **misattributed accountability**.

An improved schema:

~~~json
{
  "actorUserId": "U-S01",
  "actorHumanId": "H-S01",
  "effectiveSubjectId": "U-C17",
  "impersonationSessionId": "IMP-701",
  "verifiedTenantId": "T-ALPHA",
  "action": "document:read",
  "resourceType": "Document",
  "resourceId": "D-101",
  "authorizationEffect": "Permit",
  "enforcementOutcome": "DATA_RETURNED"
}
~~~

This is still an **illustrative model**. For sensitive data operations, add policy/identity versions, request/decision IDs, and session evidence.

### 4.1. Never Use Subject as the Primary Key for Accountability

Searching audits by subject=U-C17 can return actions performed **by U-C17 themselves** mixed with **agents acting on behalf of U-C17**. Investigation APIs should allow filtering separately by:

- Operations **performedByActorId=U-S01**.
- Operations **effectiveSubjectId=U-C17**.
- Operations **underImpersonationSessionId=IMP-701**.
- Actions where actor and subject differ.
- Committed domain changes versus blocked requests.

### 4.2. "Acting on Behalf Of" Must Not Forge Authorship History

A business API might store **lastModifiedBy=U-C17** by legacy design. Once support uses impersonation, never silently record it as a customer-initiated edit. Add **lastModifiedByActorId**, **onBehalfOfSubjectId**, audit correlation, or equivalent actor context. Exact conventions depend on the domain, yet **evidentiary records must never lose the real actor**.

## 5. Audit Questions a System Must Answer

A system supporting impersonation must be able to answer:

1. **Who requested** opening the session, and were they an AuthN principal?
2. **Who approved** it if policy requires, and what scope did they approve?
3. **Which impersonation session** was opened, and what were its status and version at use time?
4. **Why was support needed**? Is there a valid supportCaseId, purpose, and duration?
5. **Who actually acted**—was there impersonation or an alternate account?
6. **Who was the effective subject**, and did the target belong to the right tenant/object?
7. What **actual action/resource** was requested and executed?
8. Did **PDP/PEP decide** Permit/Deny/Indeterminate under which policy version?
9. Which **actor and subject conditions** applied, and were there explicit Denys/SoD?
10. **Were there real side effects**? Did DB writes, jobs, emails, exports, files, or provider calls occur?
11. **Was the session revoked/expired** prior to the operation? Had revocation reached every PEP?
12. **Did the actor cross tenants** or exceed granted actions/fields?
13. **Were tokens/headers trustworthy**, or merely client-asserted actor/subject?
14. **Is the audit trail intact**, free of missing, duplicate, or out-of-order events?
15. **Is the audit viewer** authorized to see sensitive identities/cases/data?

Never assume "Permit means data was modified"; reconcile **authorization decision** against **enforcement outcome**.

## 6. Impersonation Lifecycle and Audit Events

A session typically passes through request, approval, activation, use, end, or revocation stages.

| Audit Event | Timing | Minimum Contents |
|---|---|---|
| **ImpersonationRequested** | Actor requests act-as | Actor, target, tenant selector, support case, proposed scope |
| **ImpersonationStartDenied** | Cannot open session | Effect/reason, real actor, no active session |
| **ImpersonationApproved** | Independent approver approves if required | Approver, scope/revision, policy version |
| **ImpersonationStarted** | Active session committed | Actor, subject, tenant, allowed actions, expiry, session version |
| **ImpersonationUseEvaluated** | PEP/PDP evaluates action | Session ID, action/resource, decision, and policy context |
| **ImpersonationUseDenied** | Request blocked | Reason, action/resource, no side effects |
| **ImpersonationActionCommitted** | Write operation committed | Actor/subject, transaction, before/after version |
| **ImpersonationDataReturned** | Real data returned per contract | Resource/field set, response scope, no payload contents logged |
| **ImpersonationJobSubmitted** | Job enqueued | Requester, executor job context, not yet executed |
| **ImpersonationEnded** | Actor ends session | Authorized termination, session version |
| **ImpersonationRevoked** | Admin/security/target revokes per policy | Real actor executing revoke, reason, effective scope |
| **ImpersonationExpired** | Past deadline | State derived from time; scheduler event optional |
| **ImpersonationSuspended** | Temporarily locked | Scope, actor, reason, version |
| **ImpersonationSessionAnomaly** | Suspicious access detected | Signals, correlation, without auto-concluding an attack |

Event names depend on conventions; ensure **clear semantics and schema versioning**. Emit **Started** only after the active session is persisted. **UseEvaluated Permit** is not **ActionCommitted**. An **Expired** event does not require a scheduler to take effect; the PEP must Deny immediately per `expiresAt` even before cleanup jobs run.

### 6.1. State Diagram

~~~mermaid
stateDiagram-v2
    [*] --> Requested: Agent requests session
    Requested --> PendingApproval: If reviewer required
    Requested --> Active: Policy permits directly
    PendingApproval --> Active: Valid approval + server commit
    Requested --> Denied: Lacks permission
    PendingApproval --> Denied: Reviewer declines
    Active --> Active: Request decided/audited
    Active --> Suspended: Security temporary lock
    Suspended --> Active: Authorized resume
    Active --> Ended: Agent ends
    Active --> Revoked: Urgent revoke
    Active --> Expired: Trusted time >= expiresAt
    Suspended --> Revoked: Revoke
    Suspended --> Expired: Expired
    Denied --> [*]
    Ended --> [*]
    Revoked --> [*]
    Expired --> [*]
~~~

**Active** is a necessary condition to evaluate incoming requests, not a promise that every action gets Permit. **Ended/Revoked/Expired** must disable session usage per contract, even if the frontend has not updated.

### 6.2. Changing Scope Post-Approval

If the agent initially requested only **read**, it cannot be elevated to **delete** by editing the request body or patching an active record while keeping the old approval. Significant changes must produce a **new revision/scope digest** and undergo re-evaluation. Audits record old/new versions and the actor approving the change, never updating historical events in place.

## 7. Sequence: Evidence from Session Start Through Action

~~~mermaid
sequenceDiagram
    participant A as Support agent U-S01
    participant UI as Support UI
    participant API as API / PEP
    participant IAM as IAM + Impersonation Store
    participant PDP as PDP
    participant DB as Resource Database
    participant O as Audit Outbox
    participant T as Target User U-C17

    A->>UI: Select case/target and request act-as
    UI->>API: Start impersonation request
    API->>IAM: AuthN actor, verify target/tenant/session conditions
    API->>PDP: Check impersonation:start
    PDP-->>API: Permit or Deny/Indeterminate
    alt Permit + approval/consent complete
      API->>IAM: Transaction creates active IMP-701
      IAM->>O: ImpersonationStarted
      API-->>UI: Scoped/time-limited session reference
      A->>API: GET Document D-101 with session
      API->>IAM: Resolve actor + effective subject + session
      API->>PDP: Check support session + document:read
      PDP-->>API: Permit
      API->>DB: Read visibility/field-scoped D-101
      DB-->>API: Permitted data
      API-->>UI: Filtered response
      API->>O: DataReturned/decision audit per contract
    else Conditions not met
      API-->>UI: Block, no usable session
    end
    T->>API: Request revoke (if permitted by policy)
    API->>IAM: Revoke IMP-701 + version
    IAM->>O: ImpersonationRevoked
~~~

Simplified sequence: **DataReturned** must reflect actual data released, not merely the PDP returning Permit. Some systems require auditing requests before returning data; in those cases, use durable logging/status tracking matching semantics rather than inferring from an earlier event that the client succeeded in receiving it.

## 8. Impersonation Policy: Both Actor and Effective Subject Participate

Protecting impersonation requires at least two decisions:

1. **May an act-as session be opened for this target?**
2. **Within that session, may this action be performed on the specific resource?**

### 8.1. Session-Opening Policy

An example policy:

~~~text
PERMIT impersonation:start IF
  actor authenticated and enabled
  AND actor has support:impersonate in verified tenant/support scope
  AND actor passed required step-up authentication
  AND target exists and is eligible for support in tenant
  AND support case is valid, assigned to actor, and in scope
  AND requested allowedActions are within approved support policy
  AND purpose/consent/approval requirements are satisfied
  AND requested expiry <= maximum session duration
  AND no explicit Deny applies
ELSE DO NOT PERMIT
~~~

If the target is **GlobalAdmin**, **security operator**, **billing owner**, or an account holding special data, impersonation may be forbidden or require supervised alternatives. There is no default "SupportAgent can act-as any user" policy.

### 8.2. Session-Use Policy

~~~text
PERMIT impersonation:use IF
  authenticated actor matches session.actorUserId
  AND session is active, not expired/revoked
  AND session effectiveSubject/tenant match verified context
  AND action/resource/field are within session scope
  AND actor still meets support eligibility and case assignment
  AND represented subject/object permissions meet configured model
  AND resource tenant/owner/status/classification pass policy
  AND no SoD, privileged-action, or explicit Deny blocks operation
  AND policy and attributes meet freshness requirements
ELSE DO NOT PERMIT
~~~

Never check **sessionId exists** alone. The session must match exact actor, target, tenant, action, and state; a guessed/leaked ID must never become an unbounded bearer credential.

### 8.3. Permission Models to Choose From

| Model | Meaning | Warning |
|---|---|---|
| **Dedicated actor permissions** | Support has a fixed action set, explicit object scoping | Do not treat target permissions as support permissions |
| **Constrained intersection** | Permit only when both actor/session and effective subject permissions allow | Define handling of Deny, fields, objects, and context |
| **Delegated capabilities** | Session carries task/scope-bound capabilities | Capabilities must bind actor, target, tenant, expiry, revoke |
| **Subject-only (unrestricted)** | Grants all target rights to support | Generally dangerous; target privileges can be abused |

Whichever option is chosen must have an **explicit policy**, never inferred from routes or UI. A support agent **must not automatically gain rights to approve payments, read secrets, change passwords, or grant roles** simply because the target holds those permissions.

### 8.4. PEP, PDP, PIP, PAP

- **PEP:** API/GraphQL/domain service/worker enforcing Deny/Permit and auditing at boundaries.
- **PDP:** Evaluates actor, target, session, action, tenant, object, field, status, and policy.
- **PIP:** Provides AuthN assurance, role assignments, support cases, session state, resource metadata, memberships.
- **PAP:** Administers support scope policies, approvals, max durations, revocations, and audit schemas/requirements.

PIP/PDP errors yield **Indeterminate**, never a default Permit. Audits must distinguish **NO_PERMISSION** from **AUTHZ_DEPENDENCY_UNAVAILABLE**.

## 9. Trusted Data Sources for Actor and Subject

A client might try sending:

~~~http
GET /api/documents/D-201 HTTP/1.1
Authorization: Bearer <TOKEN_SUPPORT_AGENT>
X-Actor-Id: U-C17
X-Impersonate-User: U-C70
X-Tenant-ID: T-BETA
X-Is-Approved: true
~~~

These headers **do not verify actor or subject**. The server must:

1. Authenticate the support agent's credentials checking issuer/audience/signature/expiry/assurance.
2. Resolve the impersonation session from a cookie/session reference or integrity-verified token.
3. Match the authenticated actor against the actor granted the session.
4. Read `effectiveSubjectId` and tenant scope from an **authoritative** record/session claim.
5. Check active/revoked/expired status and policy/identity version.
6. Resolve resource metadata within the tenant from trusted sources.
7. Decide the action per impersonation and object/field policies.
8. Emit audit events from **verified** context, never raw headers.

### 9.1. Signed Session Tokens Still Need Revocation Checks

A validly signed act-as token may be unexpired yet its session was already revoked. If tokens are self-contained, enforce version/revocation checks, short TTLs, and freshness contracts. Never assume an effective subject's "role=Admin" claim in a token remains valid after the target changes roles.

### 9.2. Forwarded Identity at Reverse Proxies

A proxy may inject **X-Authenticated-Actor** or mTLS identity. Trust it only if the proxy is configured as a trust boundary, client-supplied headers of the same name are stripped/overwritten, and the backend verifies the connection/protections. When provenance is uncertain, never rely on headers for AuthN/AuthZ or authoritative audits.

### 9.3. RequestId and TraceId

Client-supplied RequestIds can assist correlation, yet **must not be the sole trusted identifier**. Generate unique server-side request/event IDs; if accepting client correlation IDs, validate and log them in a separate field to prevent log injection or evidence mixing.

## 10. Event Schema for Actor–Subject Auditing

An illustrative event:

| Group | Fields | Meaning |
|---|---|---|
| Identity | eventId, eventType, schemaVersion | Event ID/type and schema version |
| Timing | occurredAt, recordedAt, publishedAt | Action/storage/publication timestamps |
| Correlation | requestId, traceId, causationId, jobId | Links steps together |
| Authentication | authenticatedPrincipalId, actorHumanId, assurance | Who actually AuthN'd |
| Acting-as | realActorId, effectiveSubjectId, impersonationSessionId | Two-sided identification |
| Approval | requestedBy, approvedBy, approvalId, supportCaseId | Source of session approval |
| Scope | verifiedTenantId, action, resourceType, resourceId, fieldSet | Verified scope |
| State | sessionStatus, sessionVersion, expiresAt | Whether session was genuinely valid |
| Decision | decisionId, effect, reasonCode, policyVersion | PDP result |
| Enforcement | enforcementOutcome, domainTransactionId, resourceVersion | What actually happened |
| Provenance | workloadId, delegationChainId, tokenIssuerRef | Request/execution path |
| Integrity | eventSequence, eventHash, checkpointId | Tamper detection support |

Some fields may be absent depending on event type; for instance, **ImpersonationStartDenied** might have no **impersonationSessionId**. Represent **unknown**, **not applicable**, and **not yet created** explicitly rather than logging dummy IDs.

### 10.1. Do Not Collapse realActor and effectiveSubject into One actorId

Avoid code like:

~~~ts
// WRONG: replaces audit actor with impersonated user.
audit.actorId = req.impersonatedUser?.id ?? req.principal.id;
~~~

Prefer:

~~~ts
audit.realActorId = req.principal.id;
audit.effectiveSubjectId = trustedSession?.effectiveSubjectId ?? null;
audit.impersonationSessionId = trustedSession?.id ?? null;
~~~

Use only a verified **trustedSession**. When no impersonation exists, the real actor is still recorded accurately.

### 10.2. Decision Differs from Outcome

| Decision | Enforcement Outcome | Interpretation |
|---|---|---|
| Permit | NOT_ATTEMPTED | Permission granted yet handler did not execute |
| Permit | COMMITTED | Valid write committed |
| Permit | ROLLED_BACK | DB rolled back or side effect failed |
| Deny | BLOCKED | PEP stopped before side effects |
| Indeterminate | BLOCKED_UNAVAILABLE | Blocked because could not evaluate |
| Permit | DATA_RETURNED | Data released per contract |
| Permit | JOB_SUBMITTED | Job created only, not yet executed |
| Deny | COMMITTED | **Critical bug** if for the same operation |

A "Permit" record does not prove the operation succeeded. An HTTP 200 is also insufficient if the transaction rolled back or a background job has not run.

## 11. JSON: Opening Session, Reading Data, Blocking, and Ending

**ImpersonationStarted event** after the active session commits:

~~~json
{
  "eventId": "AUD-IMP-701",
  "schemaVersion": 1,
  "eventType": "ImpersonationStarted",
  "occurredAt": "2026-12-01T09:00:00Z",
  "requestId": "req-901",
  "realActorId": "U-S01",
  "actorHumanId": "H-S01",
  "effectiveSubjectId": "U-C17",
  "impersonationSessionId": "IMP-701",
  "sessionVersion": 1,
  "verifiedTenantId": "T-ALPHA",
  "supportCaseId": "CASE-901",
  "approvedBy": "U-A09",
  "allowedActions": ["document:read", "ui:inspect"],
  "resourceScope": {"projectId": "P-10"},
  "expiresAt": "2026-12-01T11:00:00Z",
  "policyVersion": "v7",
  "authorizationEffect": "Permit",
  "enforcementOutcome": "SESSION_COMMITTED"
}
~~~

**Authorized read event**:

~~~json
{
  "eventId": "AUD-IMP-702",
  "schemaVersion": 1,
  "eventType": "ImpersonationDataReturned",
  "occurredAt": "2026-12-01T09:05:00Z",
  "requestId": "req-902",
  "decisionId": "dec-902",
  "realActorId": "U-S01",
  "effectiveSubjectId": "U-C17",
  "impersonationSessionId": "IMP-701",
  "sessionVersion": 1,
  "verifiedTenantId": "T-ALPHA",
  "action": "document:read",
  "resourceType": "Document",
  "resourceId": "D-101",
  "authorizationEffect": "Permit",
  "policyVersion": "v7",
  "enforcementOutcome": "DATA_RETURNED"
}
~~~

**Blocked write attempt event**:

~~~json
{
  "eventId": "AUD-IMP-703",
  "schemaVersion": 1,
  "eventType": "ImpersonationUseDenied",
  "occurredAt": "2026-12-01T09:06:00Z",
  "requestId": "req-903",
  "realActorId": "U-S01",
  "effectiveSubjectId": "U-C17",
  "impersonationSessionId": "IMP-701",
  "verifiedTenantId": "T-ALPHA",
  "action": "document:update",
  "resourceType": "Document",
  "resourceId": "D-101",
  "authorizationEffect": "Deny",
  "reasonCode": "ACTION_NOT_ALLOWED_BY_IMPERSONATION",
  "policyVersion": "v7",
  "enforcementOutcome": "BLOCKED"
}
~~~

**Session end event**:

~~~json
{
  "eventId": "AUD-IMP-704",
  "schemaVersion": 1,
  "eventType": "ImpersonationEnded",
  "occurredAt": "2026-12-01T09:30:00Z",
  "realActorId": "U-S01",
  "effectiveSubjectId": "U-C17",
  "impersonationSessionId": "IMP-701",
  "verifiedTenantId": "T-ALPHA",
  "sessionVersionBefore": 1,
  "sessionVersionAfter": 2,
  "reasonCode": "ACTOR_ENDED_SESSION",
  "enforcementOutcome": "SESSION_ENDED"
}
~~~

IDs/timestamps are dummy fixtures. Never log raw session cookies, JWTs, browser tokens, passwords, or document contents inside events.

### 11.1. Evidence for `approvedBy`

**approvedBy=U-A09** must come from an AuthN-verified, properly scoped approval record, never client-supplied values. If policy requires SoD, the approver must be independent of both actor and target under defined rules.

### 11.2. Reading Data That May Contain Sensitive Information

**ImpersonationDataReturned** should typically record resource, field classification/count, and outcome without logging returned JSON payloads. If proving the exact released field set is required, store fieldSet/digest in a protected audit store. Never serialize salaries, secrets, or private contents into default logs.

## 12. PostgreSQL: Session Data and Append-Only Audits

Illustrative model for shared-database SaaS:

~~~sql
CREATE TABLE impersonation_sessions (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  real_actor_user_id uuid NOT NULL,
  effective_subject_user_id uuid NOT NULL,
  support_case_id text NOT NULL,
  status text NOT NULL CHECK (
    status IN ('pending', 'active', 'suspended', 'ended', 'revoked')
  ),
  allowed_actions text[] NOT NULL,
  resource_scope jsonb NOT NULL,
  scope_digest text NOT NULL,
  policy_version text NOT NULL,
  session_version bigint NOT NULL DEFAULT 1,
  started_at timestamptz,
  expires_at timestamptz NOT NULL,
  ended_at timestamptz,
  approved_by_user_id uuid,
  PRIMARY KEY (tenant_id, id),
  CHECK (real_actor_user_id <> effective_subject_user_id)
);

CREATE TABLE impersonation_audit_events (
  event_id uuid PRIMARY KEY,
  event_type text NOT NULL,
  schema_version integer NOT NULL,
  tenant_id uuid,
  impersonation_session_id uuid,
  request_id text,
  trace_id text,
  job_id text,
  occurred_at timestamptz NOT NULL,
  recorded_at timestamptz NOT NULL DEFAULT now(),
  authenticated_principal_id text,
  real_actor_user_id text,
  real_actor_human_id text,
  effective_subject_user_id text,
  executor_workload_id text,
  action_code text,
  resource_type text,
  resource_id text,
  decision_id text,
  decision_effect text,
  reason_code text,
  policy_version text,
  session_version bigint,
  enforcement_outcome text NOT NULL,
  domain_transaction_id text,
  event_payload jsonb NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX impersonation_audit_by_session
ON impersonation_audit_events
  (tenant_id, impersonation_session_id, occurred_at);

CREATE INDEX impersonation_audit_by_actor
ON impersonation_audit_events (real_actor_user_id, occurred_at);

CREATE INDEX impersonation_audit_by_subject
ON impersonation_audit_events (effective_subject_user_id, occurred_at);
~~~

**Design note:** This is a sketch. SQL uses uuid for identities while fixtures use codes like U-S01/IMP-701 for readability; map to real UUIDs in implementation. Audit rows for **start denied** may lack a session ID or verified tenant, so those columns allow NULL; never use NULL to fake a successful check.

### 12.1. Preserving Tenant and Membership

In a production schema, actor/subject/approver usually require FKs or associations to tenant memberships and active-state verification per policy. **FKs do not prove permissions, active status, or expiration.** `session.tenant_id` must be verified, while resource queries must scope to the exact tenant/project.

### 12.2. Unique Active Sessions and Concurrency Limits

You can enforce at most one active session per actor/target/case or per actor, depending on product rules. Even when parallel sessions are permitted, every request must bind the **exact sessionId**, action scope/version, and current actor; never infer permissions from the "most recent session" for a subject.

### 12.3. Append-Only and Historical Integrity

Do not UPDATE an **ImpersonationStarted** record into **ImpersonationEnded**. Append a separate end event and update state on the **session aggregate**. Audits should have an append-only interface and minimal read/write roles. When purging data for retention or privacy policies, run via an authorized, separately audited service—never let operators edit history directly.

### 12.4. Audit Records Do Not Prove a Session Is Active

The PDP must consult **authoritative** session state with version/freshness, rather than querying an old Started event to grant access. A Revoked event may have happened while consumers lag behind; the system needs a revocation mechanism strong enough for the action.

## 13. SQL: Ending a Session with Consistent Audit/Outbox

An end/revoke workflow should update the session and emit events within a transaction:

~~~sql
BEGIN;

UPDATE impersonation_sessions
SET status = 'ended',
    ended_at = now(),
    session_version = session_version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :impersonation_session_id
  AND real_actor_user_id = :verified_actor_user_id
  AND status = 'active'
  AND session_version = :expected_session_version
RETURNING id, session_version;

-- Only when UPDATE returns exactly one row and PEP allows end action:
-- Create audit/outbox event using actor/subject/session from real record.
INSERT INTO audit_outbox (
  event_id, tenant_id, aggregate_id, event_type, payload_json
) VALUES (
  :server_generated_event_id,
  :verified_tenant_id,
  :impersonation_session_id,
  'ImpersonationEnded',
  :server_generated_payload
);

-- Transaction code must ROLLBACK if UPDATE fails
-- or mandatory audit/outbox write fails.
COMMIT;
~~~

**This is draft SQL, not a self-contained script asserting all conditions.** `COMMIT`/`ROLLBACK` and row-count checks are executed by the transaction controller. Never take real actor or subject for the event from the request body. Best practice is to lock/read the session inside the transaction to capture verified old/new versions and subject.

### 13.1. Why Post-Commit Events Matter

If **ImpersonationEnded** publishes before the transaction commits and the DB rolls back, downstream caches may falsely block a valid session. Conversely, if the DB ends the session yet auditing fails and no event exists, investigations lose the trail. A **transactional outbox** in the same DB couples state and required event commits; publishers can run asynchronously and require idempotency.

### 13.2. Client-Read Data Cannot Be Rolled Back

For read operations, once a sensitive response is emitted, information cannot be "rolled back" from client memory. Thus field/tenant authorization and impersonation policy must be checked **before release**; auditing and telemetry need appropriate durability. Never treat post-response audit logging as a leak-prevention measure.

## 14. TypeScript: Explicitly Typed Actor/Subject Audit Model

TypeScript example keeping actor and subject in separate fields:

~~~ts
type Effect = "Permit" | "Deny" | "Indeterminate";

type AuthenticatedActor = {
  userId: string;
  humanId: string;
  enabled: boolean;
  assuranceLevel: string;
};

type ImpersonationSession = {
  id: string;
  actorUserId: string;
  effectiveSubjectId: string;
  tenantId: string;
  status: "active" | "suspended" | "ended" | "revoked";
  allowedActions: readonly string[];
  projectId: string;
  supportCaseId: string;
  version: number;
  policyVersion: string;
  expiresAtMs: number;
};

type ResourceMeta = {
  id: string;
  tenantId: string;
  projectId: string;
  classification: string;
  version: number;
};

type Decision = {
  effect: Effect;
  decisionId: string;
  reasonCode: string;
  policyVersion: string;
};

type TrustedImpersonationContext = {
  realActor: AuthenticatedActor;
  effectiveSubjectId: string;
  verifiedTenantId: string;
  session: ImpersonationSession;
};

type AuditEvent = {
  eventId: string;
  eventType: string;
  requestId: string;
  realActorId: string;
  actorHumanId: string;
  effectiveSubjectId: string | null;
  impersonationSessionId: string | null;
  verifiedTenantId: string | null;
  action: string;
  resourceType: string | null;
  resourceId: string | null;
  decisionId: string | null;
  effect: Effect | null;
  reasonCode: string;
  policyVersion: string | null;
  enforcementOutcome: string;
};

function buildImpersonationAudit(
  input: Omit<AuditEvent, "eventId">
): AuditEvent {
  return { ...input, eventId: auditIds.newId() };
}
~~~

**buildImpersonationAudit does not validate inputs**; it only normalizes structure. Only services holding a trusted context verified by AuthN/PEP may invoke this builder with authoritative fields. Never let the frontend submit arbitrary `AuditEvent` records as evidence.

### 14.1. Preventing "Actor Confusion" via Explicit Signatures

Avoid business functions like **executeAs(userId)** that omit the real actor and authorization context, since call sites may swap userId for the target and lose audit provenance. A controlled signature is **executeWithinImpersonation(ctx: TrustedImpersonationContext, action, resource)**.

### 14.2. Server-Generated eventId

`eventId` must be unique within the designed scope and stable across outbox retries. If the publisher redelivers the same logical event, **do not generate a new eventId per delivery**; consumers can deduplicate. `requestId` aids correlation, yet must not replace `eventId` when one request emits multiple events.

## 15. TypeScript/Express: Resolving Impersonation Context Safely

Illustrative middleware:

~~~ts
async function resolveImpersonationContext(
  actor: AuthenticatedActor,
  sessionSelector: string,
  nowMs: number
): Promise<TrustedImpersonationContext | null> {
  if (!actor.enabled) return null;

  // sessionSelector is only an identifier proposed by the client.
  const session: ImpersonationSession | null =
    await impersonationStore.findById(sessionSelector);

  if (!session) return null;
  if (session.actorUserId !== actor.userId) return null;
  if (session.status !== "active") return null;
  if (nowMs >= session.expiresAtMs) return null;

  // Verify actor's tenant/case assignment and target eligibility from PIP.
  const verified = await supportPolicy.verifySessionBindings({
    actorUserId: actor.userId,
    effectiveSubjectId: session.effectiveSubjectId,
    tenantId: session.tenantId,
    supportCaseId: session.supportCaseId,
    sessionVersion: session.version
  });
  if (!verified) return null;

  return {
    realActor: actor,
    effectiveSubjectId: session.effectiveSubjectId,
    verifiedTenantId: session.tenantId,
    session
  };
}
~~~

**Do not accept `effectiveSubjectId` from the body** in this function: the subject comes from the session record. However, returning **null** can conflate Deny (invalid session) with Indeterminate (PIP error). The example assumes PIP throws when unavailable so callers distinguish them; production should return a typed result **Permit/Deny/Indeterminate** and reason code.

### 15.1. Check the Real Actor on Every Request

An attacker knowing **IMP-701** must not use U-S01's session as U-S99. Checking **session.actorUserId == AuthN actor** is mandatory; if using bearer-style session tokens, still enforce binding/revocation and anti-theft defenses.

### 15.2. Expiration and Status

Ending a session in the frontend by clearing UI state is insufficient. The backend must update session state and all PEPs/workers must reject requests after Ended/Revoked/Expired per contract.

### 15.3. Case and Scope Are Not Decorative Data

**supportCaseId** can be an actual permission condition: the case is assigned to the actor, approved, and still open. If the case closes or the actor loses assignment, the session may need revocation. Audits must record states/versions of key conditions to explain why Permit was granted.

## 16. TypeScript/Express: Action PEP and Audit Outcome

Example handler reading a document inside a restricted support session. **requireAuthentication** sets the real actor, never replacing actor with target.

~~~ts
app.get(
  "/api/support/impersonation/:sessionId/documents/:documentId",
  requireAuthentication,
  async (req, res) => {
    const actor = req.principal as AuthenticatedActor;
    const requestId = req.serverRequestId;
    let ctx: TrustedImpersonationContext | null;

    try {
      ctx = await resolveImpersonationContext(
        actor, req.params.sessionId, trustedClock.nowMs()
      );
    } catch {
      return res.status(503).json({ code: "IMPERSONATION_CONTEXT_UNAVAILABLE" });
    }
    if (!ctx) return res.sendStatus(404);

    const session = ctx.session;
    let resource: ResourceMeta | null;
    let decision: Decision;

    try {
      resource = await documentRepo.findMetadataWithinTenant({
        tenantId: ctx.verifiedTenantId,
        id: req.params.documentId
      });
      if (!resource) return res.sendStatus(404);

      decision = await authorization.decideImpersonatedAction({
        actor: ctx.realActor,
        effectiveSubjectId: ctx.effectiveSubjectId,
        session,
        action: "document:read",
        resource,
        context: { tenantId: ctx.verifiedTenantId }
      });
    } catch {
      return res.status(503).json({ code: "AUTHORIZATION_UNAVAILABLE" });
    }

    if (decision.effect !== "Permit") {
      await audit.recordAttemptSafely({
        eventType: "ImpersonationUseDenied",
        requestId,
        realActorId: actor.userId,
        effectiveSubjectId: ctx.effectiveSubjectId,
        impersonationSessionId: session.id,
        verifiedTenantId: ctx.verifiedTenantId,
        action: "document:read",
        resourceId: resource.id,
        effect: decision.effect,
        reasonCode: decision.reasonCode,
        policyVersion: decision.policyVersion,
        enforcementOutcome: "BLOCKED"
      });
      return decision.effect === "Deny"
        ? res.sendStatus(403)
        : res.status(503).json({ code: "AUTHORIZATION_UNAVAILABLE" });
    }

    // Recheck scope/resource-version/freshness if required by contract.
    const allowedProjection = await documentRepo.readSafeProjection({
      tenantId: ctx.verifiedTenantId,
      id: resource.id,
      expectedVersion: resource.version,
      allowedFields: ["id", "title"]
    });
    if (!allowedProjection) {
      return res.status(409).json({ code: "RESOURCE_CHANGED" });
    }

    // For sensitive reads, audit beforehand / durably per policy.
    await audit.recordReadWithDurability({
      eventType: "ImpersonationDataReturned",
      requestId,
      realActorId: actor.userId,
      effectiveSubjectId: ctx.effectiveSubjectId,
      impersonationSessionId: session.id,
      verifiedTenantId: ctx.verifiedTenantId,
      action: "document:read",
      resourceId: resource.id,
      decisionId: decision.decisionId,
      policyVersion: decision.policyVersion,
      fieldSet: ["id", "title"]
    });
    return res.json(allowedProjection);
  }
);
~~~

**Illustrative example, not complete production code.** It assumes **decideImpersonatedAction** checks actor, target, action, scope, object, tenant, field, and mandatory Denys. **recordReadWithDurability** must fail safely if mandatory auditing fails; the server must not return sensitive data when a required audit commit fails. Handle audit method errors and avoid falsely asserting "DataReturned" if network delivery fails; you can emit **DataReleaseAuthorized/ResponsePrepared** before sending and **ResponseCompleted/DeliveryUnknown** afterward per defined semantics.

### 16.1. A Severe Bug Example

~~~ts
// WRONG: replaces req.principal with the impersonated user.
req.principal = await userRepo.findById(req.body.effectiveSubjectId);

// Logs subsequently show only the customer's account.
audit.log({ actorId: req.principal.id, action: "document:read" });
~~~

This breaks AuthN/Audit boundaries and often lets callers spoof users. Instead, keep **req.realActor** immutable alongside a separate **trusted impersonation context**.

### 16.2. Deny Logging Can Also Fail

Systems normally audit Denied requests to detect attacks. Yet if the audit sink is unavailable, define fail-safe behavior, durable queues, or alerts; never silently swallow errors and pretend the event was saved. **Deny must still block the action** even if logging fails.

### 16.3. Never Turn a Read-Only Session into a Write Session

If session IMP-701 allows only reads, **POST/PATCH/DELETE** must Deny even if the target holds the Editor role. GraphQL mutations, batch routes, and background workers must enforce the same rules, not just the read handler in the example.

## 17. Writing Data: Audits Must Match Real Transactions

For write actions, distinguish:

1. **Authorization evaluated:** PDP returns Permit/Deny/Indeterminate.
2. **Side effect attempted:** Handler executes conditional write.
3. **Transaction committed:** DB persists the change.
4. **Event published:** Outbox relays to collector.
5. **External effect confirmed:** If calling providers outside DB, separate evidence exists.

When updating a document, write **ImpersonationActionCommitted** in the same transaction as the change if auditing is mandatory:

~~~sql
BEGIN;

UPDATE documents
SET title = :validated_title,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id
  AND version = :expected_resource_version
RETURNING id, version;

-- Must verify document:update got Permit at appropriate point;
-- session allows writes, and expected session/policy version is fresh.
-- If 0 rows or policy no longer holds: ROLLBACK.
INSERT INTO audit_outbox (
  event_id, tenant_id, aggregate_id, event_type, payload_json
) VALUES (
  :event_id,
  :verified_tenant_id,
  :document_id,
  'ImpersonationActionCommitted',
  :trusted_actor_subject_context
);

COMMIT;
~~~

**Draft SQL**: real updates must include authorization conditions (owner/project/status/field) or be guarded by matching transactions/snapshots/version fences, never merely `WHERE tenant_id`. Never run UPDATE first and check permissions afterward. If mandatory audit/outbox fails, roll back both. Never log COMMITTED when a transaction fails.

### 17.1. TOCTOU on Sessions

A session may be revoked after PEP checks yet before UPDATE. **Locking the document row does not lock the session record in another database.** Require freshness contracts, bounded decision leases, version fences, or near-commit reauthorization. Never treat session-start approval as a permanent Permit for all requests.

### 17.2. Domain Actions Must Preserve Real Actor

If the domain requires **lastModifiedBy** to reflect the real actor, record U-S01; if it also needs the represented user, store **lastModifiedOnBehalfOf=U-C17**. If the app retains backward-compatible **lastModifiedBy=U-C17**, a trustworthy real-actor audit must still exist for traceability. Never record U-C17 as the person who actually acted when untrue.

## 18. Propagation Across API Gateways and Microservices

An HTTP request might traverse:

~~~text
Browser -> API Gateway -> Support BFF -> Document Service -> Audit Collector
~~~

The final service must distinguish:

- **Transport caller:** BFF or mTLS-authenticated workload.
- **Origin real actor:** U-S01, the person initiating the operation.
- **Effective subject:** U-C17, the represented subject.
- **Impersonation session:** IMP-701, the issued session.
- **Verified tenant:** T-ALPHA.
- **Action/resource:** document:read on D-101.

### 18.1. Do Not Trust `X-User-Id` Headers Passed Across the System

If the BFF sends **X-Effective-User: U-C17** yet document-service never verifies origin, a malicious client or compromised service can spoof headers. Use trusted service authentication, token exchange with issuer/audience/scope, signed internal assertions, or integrity-protected expiring context propagation. Every PEP must verify required claims rather than placing blind trust in the internal network.

### 18.2. On-Behalf-Of and Actor Chains

Token exchange profiles can represent subject/actor differently. Audits should record the **verified provenance chain** (origin actor, workload, effective subject, session reference) rather than raw tokens. Never assume every token carrying subject U-C17 proves the request originated from U-C17.

### 18.3. Distributed Tracing and Sensitive Data

TraceIds link events, yet never place tokens, OTPs, personal emails, documents, or resource secrets inside baggage/tracing headers. Span tags must respect field/tenant sensitivity and cardinality limits; authoritative audits live in a dedicated store.

### 18.4. Where to Emit Audits

Not every service should emit duplicate **ActionCommitted** events. Define responsibilities clearly:
- Entry PEP logs requests/decisions or creates correlation.
- Domain service logs actual side effects.
- Job worker logs executor/outcome.
- Audit collector durably stores, deduplicates, and indexes.

## 19. Background Jobs and Workload Accounts

An agent requests an export via impersonation, gets HTTP 202, and a worker executes 10 minutes later. If audits record only **actor=W-3** for the exported file, provenance is lost.

A server-created job envelope:

~~~json
{
  "jobId": "JOB-801",
  "jobType": "support-report",
  "requestedByActorId": "U-S01",
  "effectiveSubjectId": "U-C17",
  "impersonationSessionId": "IMP-701",
  "sessionVersionAtSubmit": 1,
  "verifiedTenantId": "T-ALPHA",
  "approvedAction": "report:export",
  "resourceScope": {"projectId": "P-10"},
  "submittedAt": "2026-12-01T09:10:00Z",
  "status": "queued"
}
~~~

The worker must verify:

1. Job was created by a trusted service, scope untampered.
2. **ExecutorWorkloadId** and worker permissions match the job type.
3. Actor U-S01, effectiveSubject U-C17, and session remain valid or a dedicated pre-approved delegation snapshot exists.
4. Tenant/object/field scope of the export file, plus export-specific policies.
5. Revocation/expiration and minimum policy version per contract.
6. Idempotency and real outcomes; never mark a submitted job as having produced files prematurely.

### 19.1. Ended/Revoked Before Worker Runs

If IMP-701 is Ended/Revoked, by default **do not use it to continue new actions**. A product can support an explicitly approved, independent **job authorization lease** with its own scope and expiry/revocation. Never assume "enqueued before end means permitted to do everything afterward".

### 19.2. Job Audits Must Distinguish Actor from Executor

~~~json
{
  "eventType": "ImpersonationJobExecutionBlocked",
  "jobId": "JOB-801",
  "requestedByActorId": "U-S01",
  "effectiveSubjectId": "U-C17",
  "executorWorkloadId": "W-3",
  "impersonationSessionId": "IMP-701",
  "verifiedTenantId": "T-ALPHA",
  "reasonCode": "SESSION_REVOKED",
  "enforcementOutcome": "BLOCKED"
}
~~~

Never treat W-3 as a human reviewer or as account owner U-C17.

### 19.3. Results and Downloads Still Require Authorization

Generated files are new sensitive resources. **GET /jobs/JOB-801**, **GET /exports/X-1**, and signed URLs must enforce permissions for actor/requester/tenant/target and field scope. Ending impersonation does not grant the support agent permanent file-download rights.

## 20. Separation of Duties and Self-Approval

Impersonation can defeat two-person rules if the system compares **effectiveSubjectId** instead of the real person.

Suppose U-S01 requests a role elevation and impersonates U-C17 to approve that exact request:

~~~text
Real actor requesting role    = U-S01 (H-S01)
Real actor approving          = U-S01 (H-S01)
Effective subject on approval = U-C17
~~~

Two distinct subject IDs **do not create two independent humans**. For maker–checker, compare **realHumanId of requester and approver**, identity linking, and conflict-of-interest; impersonation should typically be forbidden in sensitive approval actions absent special policy.

### 20.1. One Support Agent with Two Accounts

U-S01 and U-S99 can share humanId H-S01. Opening two sessions across two accounts to approve via the second account still violates a two-person rule requiring two independent humans. Audits should store trusted, permitted human identities rather than inferring from email/IP.

### 20.2. Actions to Forbid or Isolate into Separate Workflows

Typically high-risk operations:
- Changing target's password, MFA methods, or recovery options.
- Assigning GlobalAdmin, TenantOwner, or elevating privileges.
- Approving payments/refunds or switching bank accounts.
- Exporting all personal data or target secrets.
- Deleting audits, editing policies, or disabling security controls.
- Transferring ownership of critical assets.

Many products enforce **read-only impersonation** and separate support workflows for those actions. If permitted, require explicit policy, step-up, approval, tight scope, monitoring, and elevated auditing. Never treat UI resemblance to the target as authorization.

### 20.3. Approval Audits Must Reflect the Real Actor

If an approval happens through impersonation, logs must record requester/approver **realActor/humanId** alongside effectiveSubject, session ID, and policy. Never log simply **approvedBy=U-C17** dropping U-S01.

## 21. Caches, Session Revocation, and Stale Identity

Components may cache subject U-C17, roles, memberships, session scope, or responses; caching solely by **effectiveSubjectId** easily mixes data across:

- Real customer logins.
- Support agent A impersonating the customer.
- Support agent B impersonating the same customer.
- Revoked impersonation sessions.
- Different tenants sharing similar resource IDs.

### 21.1. Cache Keys Need Accurate Context

A response cache may require:

~~~text
realActorId + effectiveSubjectId + impersonationSessionId +
verifiedTenantId + resourceId + action + allowedFieldSet +
sessionVersion + policyVersion + relevantAttributeVersions
~~~

Even accurate keys do not solve everything: invalidate on session end/revoke, set risk-appropriate TTLs, and never use cached Permits past freshness contracts. For ultra-sensitive data, limit caching or use **Cache-Control: private, no-store** as appropriate.

### 21.2. Never Share Session Cookies Between Actor and Subject

After selecting "View as customer", never replace actor credentials with target credentials and lose the way back. Use a dedicated scoped session context, show a clear banner, and audit; on end, clear client context and invalidate server session. Across multi-tab browsers, prevent switching in one tab from silently putting other tabs under the target without verification.

### 21.3. Revocation Propagation

An **ImpersonationRevoked v4** event may arrive before **ImpersonationStarted v1** due to out-of-order queues. Consumers must never reactivate an active session from stale events. Use monotonic versions, source-of-truth queries, invalidation/reconciliation, and lag alerting.

## 22. Audit Pipeline: Durability, Integrity, and Tamper Resistance

An audit flow might look like:

~~~mermaid
flowchart LR
    REQ["HTTP / GraphQL / Job"] --> AUTH["AuthN + trusted actor"]
    AUTH --> CTX["Impersonation PEP / PDP"]
    CTX --> OP["Domain read/write"]
    OP --> OUT["Audit event / transactional outbox"]
    OUT --> BUS["Publisher / Collector"]
    BUS --> STORE["Protected audit store"]
    STORE --> DETECT["Detection / Investigation"]
    STORE --> QUERY["Audit query API with AuthZ"]
~~~

For Denys lacking a domain transaction, use a dedicated protected audit channel; for writes requiring mandatory audits, same-transaction outboxes reduce mismatches.

### 22.1. Append-Only Is Not an Absolute Guarantee

Audit services should only **append** events; readers cannot modify/delete; retention services hold dedicated privileges. Yet high-privilege DBAs could still alter or delete rows. If your threat model requires admin-level tamper resistance, consider independent checkpoints, signed audit batches, WORM/immutable retention, and separation of duties.

### 22.2. Hash Chains and Their Limits

~~~text
eventHash[n] = SHA-256(
  canonicalEvent[n] ||
  previousEventHash ||
  partitionId ||
  sequenceNumber
)
~~~

Hash chains detect tampering **when a trusted root/checkpoint exists**; an actor controlling the entire store can recompute the chain unless checkpoints/keys are protected. Never claim "hash chains make audits uneditable".

### 22.3. At-Least-Once and Deduplication

Outbox publishers can redeliver events; collectors must deduplicate by **stable eventId** (and aggregate/version if needed). Delivering one event twice **does not mean the actor performed two actions**. Conversely, two distinct actions sharing a requestId still need two eventIds.

### 22.4. Event Ordering and Clock Skew

**occurredAt**, **recordedAt**, and **publishedAt** can differ. Multiple regions experience clock drift, so never conclude absolute ordering from timestamps alone. Event sequences/sessionVersions and domain transaction refs give stronger per-aggregate ordering.

### 22.5. Audit Failures

If auditing is mandatory and the outbox fails to write, sensitive operations usually must **fail closed/roll back** per policy. If the audit collector lags after the outbox commits, the domain action may already be valid and require retries/alerts. Distinguish **no evidence created**, **evidence saved locally**, **evidence published**, and **evidence persisted in audit store**.

## 23. Privacy, Retention, and Audit Access Rights

Impersonation audits contain customer identities, support cases, IPs, devices, projects/documents, and support reasons. They can be sensitive even without logging file contents.

### 23.1. Data That Should Not Be Logged

Avoid storing:
- Raw JWTs, refresh tokens, session cookies, impersonation bearer tokens.
- Passwords/OTPs/MFA recovery codes, private keys, API keys.
- Full bank accounts, personal IDs, health info, or unnecessary payloads.
- Full customer JSON responses solely for debugging.
- Live signed URLs or secrets in GraphQL variables.
- Unverified client header data stored under authoritative field names.
- Raw support notes containing PII when case ID, purpose code, and reference suffice.

If sensitive fields are needed for investigations, store **references, masked values, digests, or encrypted evidence** per policy, with separate read permissions and retention.

### 23.2. Audit Read Authorization

| Role | Typical Scope Considered |
|---|---|
| **TenantAuditor** | Events of own tenant, permitted fields |
| **SupportManager** | Support sessions of managed team, with target data restrictions |
| **SecurityInvestigator** | Specific incident scope, justification, and query monitoring |
| **Target user** | May view history of who accessed their account per policy |
| **AuditWriter** | Append-only, cannot arbitrarily read customer data |
| **RetentionService** | Executes approved retention/legal holds |

Audit query APIs must also enforce **object-level, field-level, and tenant** checks. Never let someone holding a T-BETA eventId read T-BETA events via `GET /audit/:eventId` when scoped only to T-ALPHA.

### 23.3. Notification Duties and Transparency

Depending on contracts and products, users may be notified "Support accessed your account", see a session history page, or give consent. Notifications must rest on accurate audit semantics without exposing staff PII or other tenants' data outside policy. **Internal audits, customer notifications, and legal obligations are distinct surfaces.**

### 23.4. Retention and Deletion

No single audit TTL fits every organization. Choose based on applicable obligations, data classification, investigations, legal holds, and required operational lifespans. If a customer deletes their account, do not blindly erase mandatory audit history; pseudonymize/redact per applicable policy and regulations.

## 24. Investigating Suspicious Impersonation Activity

Suppose an event reports agent U-S01 approved I-101 under effectiveSubject U-C17. Investigate in order:

1. **Preserve evidence:** EventId, requestId, traceId, sessionId, outbox, DB transactions, provider/job logs; restrict access.
2. **Verify AuthN:** Real actor U-S01, humanId, assurance, issuer/audience/token session valid?
3. **Verify session:** Who owned IMP-701 (actor/subject), tenant, case, allowed actions, expiry, status, and version at that time?
4. **Verify approval:** Who permitted starting the session; were mandatory SoD/consent/step-up met?
5. **Verify policy:** Which action/resource/tenant did PDP evaluate, and were policyVersion and attributeVersions fresh?
6. **Verify resource:** Which tenant/project did I-101 truly belong to, who owned it, what status/version, and which fields changed?
7. **Reconcile outcome:** Did domain DB/ledger commit; did worker/provider calls happen?
8. **Check races:** Did revocation or role changes arrive before commit while the event collector lagged?
9. **Check bypass paths:** Did REST, GraphQL, internal APIs, batch, export, and queues share enforcement?
10. **Check privacy:** Was any sensitive data released, cached, or logged?
11. **Assess impact:** Actual impacted resources/tenants/fields, never relying solely on error events.
12. **Respond:** Revoke/lock sessions or accounts per severity and process, revoke URLs/files, add monitors/tests, and file the incident.

**Never conclude solely from IP or user agent**: shared IPs, NAT, VPNs, and shared devices exist. Those signals assist investigations rather than replacing verified identities. If audit events are missing, never assume zero side effects; verify against sources of truth.

### 24.1. A Timeline Requiring Clear Classification

~~~text
09:00 ImpersonationStarted IMP-701 v1
09:05 DataReturned D-101 (Permitted)
09:06 UseDenied document:update D-101
09:10 ImpersonationJobSubmitted JOB-801
09:15 ImpersonationRevoked IMP-701 v2
09:20 JobExecutionBlocked JOB-801 (SESSION_REVOKED)
~~~

This timeline shows a job **submitted** at 09:10 did not mean **executed** before revocation. Each event needs its exact status.

## 25. Common Implementation Mistakes

### Mistake 1: Replacing Actor with Target

Code sets **req.user=targetUser** and all logs/permissions use target. This falsifies history and can grant out-of-scope rights. **Fix:** Keep authenticated actor separate from trusted impersonation context holding effective subject.

### Mistake 2: Auditing Only by Actor

Logging only U-S01 hides which U-C17 was accessed. **Fix:** Log effectiveSubjectId, sessionId, and verified tenant.

### Mistake 3: Auditing Only by Effective Subject

Logging only U-C17 hides real actor U-S01. **Fix:** Log both in clearly named fields.

### Mistake 4: Trusting Client `X-Impersonate-User`

Clients swap target or tenant to bypass support authorization. **Fix:** Server resolves sessions, policies, and memberships; never treat headers as proof of authority.

### Mistake 5: Existing Session ID Equals Permit

Callers knowing IMP-701 can execute any action. **Fix:** Check actor binding, state, action/resource/tenant, expiry, and PEP.

### Mistake 6: Only Hiding Buttons in UI

Support does not see Delete yet calls the DELETE API directly. **Fix:** Server-side Deny across all access paths, including GraphQL/microservices/workers.

### Mistake 7: Auditing Started Before Active Session Commits

DB fails yet an event claims the session was issued. **Fix:** Transactional outbox and event semantics separating decisions from commits.

### Mistake 8: Logging ActionCommitted Immediately on PDP Permit

UPDATE subsequently rolls back. **Fix:** Domain commit events are written inside the transaction or from commit evidence, not PDP decisions.

### Mistake 9: Using Cached Target Roles as Support Privileges

Support inherits the target's Admin privileges. **Fix:** Dedicated policy/constrained intersection, forbid sensitive actions, enforce revoke/freshness.

### Mistake 10: SoD Based on effectiveSubjectId

U-S01 self-approves a request U-S01 proposed, via target U-C17. **Fix:** Check realHumanId and conflicts of interest.

### Mistake 11: Worker Audits Only Executor

Audit shows W-3 without requester U-S01, target U-C17, or IMP-701. **Fix:** Job provenance and audit correlation.

### Mistake 12: Worker Trusts Jobs Queued Before Revocation

Session ended yet export still runs. **Fix:** Reauthorize at execution or use formally approved revocable/expiring leases.

### Mistake 13: Caching Solely by effectiveSubjectId

Responses from real customer logins get served to support agents or vice versa. **Fix:** Partition by actor/session/tenant/action/field/policy or avoid caching.

### Mistake 14: Audit API Leaks Other Tenants' Events

A support agent reads another customer's eventId. **Fix:** Enforce object/field/tenant scoping on audit queries and exports.

### Mistake 15: Raw Tokens in Audits

Logs accidentally become a credential store. **Fix:** Redaction, data minimization, and restricted audit sink permissions.

### Mistake 16: Revoke Clears Only UI State

Backend session stays active and tokens keep getting Permit. **Fix:** Server-side session status/version/freshness and post-revoke blocking.

### Mistake 17: Out-of-Order Events

ImpersonationStarted v1 arrives after Revoked v2 and reactivates cached session. **Fix:** Monotonic sequence/version numbers and reconciliation.

### Mistake 18: Two Accounts Sharing humanId Counted as Two People

Support agent opens and approves via a secondary account. **Fix:** Trusted identity linking and human-level SoD.

### Mistake 19: Classifying All Errors as "Permission Denied"

PDP timeouts get logged as caller intrusion attempts. **Fix:** Log Deny vs. Indeterminate/unavailable and execution outcomes separately.

### Mistake 20: Drawing Conclusions from Missing Log Events

Failing to find ActionCommitted leads to assuming zero UPDATEs happened. **Fix:** Verify domain DB, outbox, providers, and audit pipeline health.

## 26. Actor and Subject Audit Test Matrix

Dummy fixtures: U-S01/H-S01 is support actor, U-C17/H-C17 is target in T-ALPHA, U-C70 belongs to T-BETA; IMP-701 active in T-ALPHA/P-10 for read/inspect only. D-101 belongs to T-ALPHA/P-10; D-102 to P-20; D-201 to T-BETA/P-90. Test only in authorized environments.

| # | Scenario | Expected Outcome |
|---|---|---|
| 1 | Unauthenticated agent requests start impersonation | Blocked, no active session |
| 2 | U-S01 validly requests start for U-C17 | Started after commit, records both actor/subject |
| 3 | U-S01 lacks support:impersonate | Deny, no session issued |
| 4 | U-S01 selects out-of-scope target U-C70 in tenant B | Deny, no data leaked |
| 5 | Request body declares realActorId=U-A09 | Does not alter AuthN actor |
| 6 | Request body declares effectiveSubjectId with different sessionId | Server uses subject from session record |
| 7 | Body declares approvedBy or isApproved=true | Does not forge approval |
| 8 | Support case does not belong to agent | No active session |
| 9 | Support case closed | Cannot start/use if forbidden by policy |
| 10 | Target is policy-prohibited privileged account | Deny |
| 11 | Actor lacks mandatory step-up | Deny |
| 12 | Required approval incomplete | Pending, not yet active |
| 13 | Approved by requester when SoD forbids | Deny |
| 14 | Session Started yet DB transaction rolls back | No COMMITTED Started event |
| 15 | Guessable session ID used by another actor | Deny, unusable |
| 16 | U-S01's active session used with U-S99's token | Deny |
| 17 | U-S01 GETs D-101 in P-10 | Permit if object/field policy satisfied |
| 18 | Audit read of D-101 | realActor=U-S01, effective=U-C17, IMP-701 |
| 19 | U-S01 PATCHes D-101 with read-only session | Deny and DB unchanged |
| 20 | U-S01 GETs D-102 in P-20 | Deny, no metadata returned |
| 21 | U-S01 GETs D-201 in tenant B | Deny/404, no cross-tenant |
| 22 | Header X-Impersonate-User tries swapping to U-C70 | Trusted target unchanged |
| 23 | Header X-Tenant-ID tries swapping to T-BETA | Scope not expanded |
| 24 | Body sends isAdmin=true | No privilege escalation |
| 25 | Actor has support permission yet target lacks document:read | Deny per chosen intersection policy |
| 26 | Target has GlobalAdmin, actor has only read-only support | Does not inherit GlobalAdmin |
| 27 | Resource viewable yet salary field forbidden | DTO omits salary |
| 28 | GraphQL alias/nested sensitive field | Field authz still enforced |
| 29 | GraphQL mutation bypasses REST PEP | Test FAILS if side effects occur |
| 30 | Internal API called with workload credential | Still checks acting-as policy/scope |
| 31 | Session expired, scheduler hasn't marked expired | PEP Denies based on clock |
| 32 | Agent clicks End in UI yet server keeps state | Test FAILS |
| 33 | Session Ended yet old request reuses ID | Deny |
| 34 | Session Revoked prior to request | Deny |
| 35 | Revoked after PDP Permit yet before update | Consistency/fence prevents contract breach |
| 36 | Target membership revoked | Never use expired cached target grant |
| 37 | Actor loses support role | Deny per freshness contract |
| 38 | New policy version forbids action | Reject stale Permit |
| 39 | PDP/PIP unavailable on start | Indeterminate/fail closed |
| 40 | PDP/PIP unavailable on use | Do not return sensitive data violating contract |
| 41 | Decision Deny yet enforcementOutcome COMMITTED | Test FAILS: security bug |
| 42 | API returns 403 yet DB UPDATED | Test FAILS |
| 43 | Event ActionCommitted emitted when transaction rolls back | Test FAILS |
| 44 | Event UseEvaluated Permit yet handler returns 409 conflict | Audit must not claim commit |
| 45 | DataReturned log contains document contents | Test FAILS: data minimization |
| 46 | Audit event contains raw JWT/cookie | Test FAILS |
| 47 | Log has actor=U-C17 when actual actor=U-S01 | Test FAILS: attribution |
| 48 | Audit misses effective subject in active session | Test FAILS: missing provenance |
| 49 | Audit Started lacks session scope/expiry | Insufficient basis, schema test fails |
| 50 | Cross-tenant Deny audit exposes tenant B customer name | Never leak via public responses |
| 51 | TenantAuditor A queries T-BETA event | Deny |
| 52 | Multi-tenant audit export using tenant A permissions | Deny |
| 53 | Cache keyed on U-C17 serves response to another support agent | No out-of-scope reuse |
| 54 | Shared CDN caches impersonation response | Never leaks to wrong actor/tenant |
| 55 | Two browser tabs switch targets | Every request retains exact actor/session binding |
| 56 | Start v1 then revoke v2, v1 event arrives late | Does not reactivate |
| 57 | Job submitted while IMP-701 active, runs post-revoke | Blocked/reauthorized per contract |
| 58 | Job execution audit logs only W-3 | Test FAILS if requester/subject missing |
| 59 | One outbox event published twice | Deduplicated, does not double-count actions |
| 60 | Two actions in one request, same requestId | Separate eventIds, never merged |
| 61 | Network timeout after DB commit | Audit/outbox and idempotency avoid false commit reports |
| 62 | Mandatory audit outbox fails | Transaction rolls back or fail-safe |
| 63 | Collector lags after outbox commit | Alert/retry, never prune outbox early |
| 64 | Service B trusts client-injected X-Actor | AuthN/trust boundary blocks |
| 65 | OBO token wrong audience | Rejected as verified provenance |
| 66 | Support agent self-approves via another subject | SoD by realHumanId blocks |
| 67 | Support agent owns two user accounts with same humanId | Not counted as two distinct humans |
| 68 | Customer queries own impersonation history | Only policy-permitted details |
| 69 | Support manager searches audits by actor | Returns sessions within scope and retention |
| 70 | Incident investigator searches by subject and session | Full link of request/decision/outcome |
| 71 | Resource changes tenant after metadata read | No cross-tenant data returned |
| 72 | JSON response contains restricted isTenantAdmin | Never leaks field via impersonation |
| 73 | Action mints signed URL then session Ended | URL expiry/revocation obeys policy |
| 74 | Audit writer holds UPDATE/DELETE on logs | Configuration test fails |
| 75 | Hash chain event tampered while checkpoint protected | Verification detects tampering |
| 76 | Event timestamps drift across regions | Investigation uses versions/causation, no guessing |
| 77 | Client replays session token post-termination | No Permit due to revoke/version |
| 78 | PIP timeout audit reason logged as NO_PERMISSION | Test FAILS: misclassification |
| 79 | Non-impersonated API logs effectiveSubject=actor | Schema/semantics stay consistent |
| 80 | Admin alters support policy to self-escalate | Dedicated PAP governance/audit |
| 81 | Batch export includes item from another tenant | Outputs only permitted items or atomic block |
| 82 | Support impersonation tries changing resource tenantId | Disallows forbidden field update |

### 26.1. Testing Audits and Domain Outcomes Together

A test asserting only HTTP 403/200 is insufficient. Verify:

- Actor ID and subject ID in audits **differ whenever** impersonating.
- Session ID, tenant, action, resource, and policy version are accurate.
- Response payload contains no out-of-scope fields.
- Zero UPDATE/DELETE/EXPORT/QUEUE occurs on Deny.
- Committed actions have reliable audit/outbox entries and correlation.
- Submitted jobs are not recorded as executed jobs.
- Event deduplication and state versions never resurrect revoked sessions.
- Audit readers cannot exceed tenant, case, or field sensitivity.
- Audit payloads omit unnecessary tokens/cookies/PII.

## 27. Integration Test Examples

~~~ts
describe("Impersonation actor and subject audit", () => {
  it("attributes a read to the support actor, not the customer", async () => {
    const result = await request(app)
      .get("/api/support/impersonation/IMP-701/documents/D-101")
      .set("Authorization", "Bearer TEST_SUPPORT_U_S01");

    expect(result.status).toBe(200);
    const event = await testAudit.findByRequestResource("D-101");
    expect(event.realActorId).toBe("U-S01");
    expect(event.effectiveSubjectId).toBe("U-C17");
    expect(event.impersonationSessionId).toBe("IMP-701");
  });

  it("cannot write through a read-only impersonation", async () => {
    const before = await testDb.readDocument("T-ALPHA", "D-101");
    const result = await request(app)
      .patch("/api/support/impersonation/IMP-701/documents/D-101")
      .set("Authorization", "Bearer TEST_SUPPORT_U_S01")
      .send({ title: "forbidden" });

    expect([403, 404]).toContain(result.status);
    expect(await testDb.readDocument("T-ALPHA", "D-101")).toEqual(before);
    expect(await testAudit.committedUpdatesFor("D-101")).toBe(0);
  });

  it("rejects using another actor's impersonation session", async () => {
    const result = await request(app)
      .get("/api/support/impersonation/IMP-701/documents/D-101")
      .set("Authorization", "Bearer TEST_SUPPORT_U_S99");

    expect([403, 404]).toContain(result.status);
    expect(result.text).not.toContain("PRIVATE_DOCUMENT_CONTENT");
  });

  it("does not resume a revoked impersonation from stale cache", async () => {
    await testFixture.revokeImpersonation("IMP-701");

    const result = await request(app)
      .get("/api/support/impersonation/IMP-701/documents/D-101")
      .set("Authorization", "Bearer TEST_SUPPORT_U_S01");

    expect([403, 404]).toContain(result.status);
    expect(await testAudit.committedUpdatesFor("D-101")).toBe(0);
  });

  it("prevents a tenant auditor from reading another tenant's event", async () => {
    const result = await request(app)
      .get("/api/impersonation-audit/AUD-T-BETA-1")
      .set("Authorization", "Bearer TEST_AUDITOR_ALPHA");

    expect([403, 404]).toContain(result.status);
    expect(result.text).not.toContain("PRIVATE_T_BETA_AUDIT");
  });
});
~~~

**TEST_SUPPORT... and TEST_AUDITOR... are placeholders**; use real test-environment fixtures. For reads, audit events may appear asynchronously after outbox publishing; tests should await conditions per contract or check the authoritative outbox rather than assuming the collector received events immediately after the HTTP response.

## 28. Hands-On Exercise: Investigating an Improper Support Access Session

System setup:
- **Support actor U-S01**, human H-S01, assigned CASE-901.
- **Effective subject U-C17**, in T-ALPHA.
- **IMP-701** granted to read project P-10, updates forbidden.
- **D-101** in T-ALPHA/P-10; **D-201** in T-BETA.
- Worker W-3 processes export jobs when assigned.

Current logs:

~~~json
[
  {
    "at": "09:00:00Z",
    "userId": "U-C17",
    "event": "login-as",
    "status": "success"
  },
  {
    "at": "09:05:00Z",
    "userId": "U-C17",
    "event": "document:update",
    "resourceId": "D-101",
    "status": "success"
  },
  {
    "at": "09:10:00Z",
    "userId": "W-3",
    "event": "export",
    "resourceId": "D-201",
    "status": "accepted"
  }
]
~~~

### 28.1. Questions

1. Why does **userId=U-C17** fail to prove the customer logged in or edited the document themselves?
2. Which at least **12 additional fields** do you need to investigate the `document:update` event?
3. If IMP-701 allows only reads, what bug possibilities does an update "success" event suggest?
4. How do you verify whether the update actually committed, or if `status` was just an HTTP result?
5. Why could exporting D-201 of T-BETA be a cross-tenant violation?
6. Is worker W-3 the human actor who requested the export?
7. When a session is revoked before the worker runs, under which contract must the system handle it?
8. Propose event schemas for Start, UseDenied, and ActionCommitted.
9. What data must be redacted when exporting audits to the customer?
10. Write at least eight integration tests covering actor spoofing, session hijacking, audit BOLA, and rollback.

### 28.2. Suggested Answers

**1.** The `userId` field is ambiguous and may hold `effectiveSubject` rather than the authenticated actor. You need `realActorId` and AuthN context from trusted sources.

**2.** `eventId`, `schemaVersion`, `realActorId`, `actorHumanId`, `effectiveSubjectId`, `sessionId`/`version`, `verifiedTenantId`, `supportCaseId`, `action`, `resourceType`/`resourceId`, `decisionId`/`effect`, `reasonCode`, `policyVersion`, `enforcementOutcome`, `transactionId`, `requestId`.

**3.** Possible write API bypassing PEP, unauthorized session scope expansion, wrong decision cache, or audit mislabeling "success" for an uncommitted action. Never immediately assume the edit succeeded without checking the DB.

**4.** Check resource before/after versions, domain transaction/outbox records, data change history, and idempotency correlation.

**5.** Session was scoped only to T-ALPHA/P-10; D-201 belongs to T-BETA. Tenant/resource scope must be verified server-side for every job/export.

**6.** W-3 is only the executor; audits need `requestedByActor` U-S01, subject U-C17, impersonation session, and `jobId`.

**7.** Typically re-authorize at execution; if using an independent lease, it needs formal scope/expiry/revocation. Never auto-allow merely because it was queued earlier.

**8.** Start event after session commit; UseDenied includes actor/subject/reason/BLOCKED; ActionCommitted includes decision + transaction IDs and source resource.

**9.** Tokens, cookies, case private notes, sensitive addresses/IDs, and out-of-scope fields; the subject can view session history per policy without automatically seeing every investigation note.

**10.** Direct API PATCH, GraphQL mutation, forged headers, alternate actor, wrong tenant, stale cache/revoke, forged worker job, cross-tenant audit event, missing policy, audit outbox failure, and no side effects.

## 29. Actor and Subject Auditing Implementation Checklist

- [ ] Explicitly define real actor, authenticated principal, effective subject, target, and executor.
- [ ] Preserve real actor in authentication context; never replace with target.
- [ ] Every impersonation session has ID, actor binding, target, tenant, scope, purpose, expiry, and version.
- [ ] Separate start permission from use permissions per action/resource/field.
- [ ] Enforce approval/consent/step-up/SoD for sessions per designed risk level.
- [ ] Privileged target accounts and sensitive actions denied or routed to dedicated workflows.
- [ ] Every request verifies actor, active session, tenant/object scope, and freshness.
- [ ] Actor and effective subject come from server sources; never trust arbitrary body/headers.
- [ ] Audits log Start/Denied/Use/End/Revoke/Expire with explicit semantics.
- [ ] Audits distinguish Permit/Deny/Indeterminate from domain outcomes.
- [ ] Started events recorded only after active session commits.
- [ ] ActionCommitted events recorded only for committed modifications.
- [ ] Include requestId, decisionId, sessionId, jobId, transactionId, and policyVersion as needed.
- [ ] Identity provenance protected across API Gateway, OBO, and microservices.
- [ ] GraphQL, REST, internal APIs, CLI, batch, import/export, and workers share the same policy.
- [ ] Background jobs preserve distinct requestedBy actor, effective subject, session, and executor.
- [ ] Revocation/expiry enforced at PEP, not merely in UI.
- [ ] Never reuse Permit/response caches outside actor + subject + session + tenant context.
- [ ] SoD checks rely on realHumanId, unbypassable via impersonated userId.
- [ ] Audit schema includes eventId/sequence/schemaVersion and typed fields.
- [ ] Outbox/collector implements retries, deduplication, ordering, and alerting.
- [ ] Audit writer append-only, reader scoped by tenant/object/field, retention policy configured.
- [ ] Never log raw tokens, cookies, OTPs, signed URLs, or unnecessary private payloads.
- [ ] Integrity controls match threat model; never claim hash chains defeat admins unconditionally.
- [ ] Monitor cross-tenant attempts, denied writes, privileged usage, and session revocation lag.
- [ ] Maintain runbooks for investigating actor/subject/provenance/side effects.
- [ ] Test actor spoofing, target spoofing, session misuse, and stale identities.
- [ ] Test GraphQL/internal bypasses, post-revocation jobs, and duplicate event delivery.
- [ ] Verify responses, DB, queues, caches, files, providers, and audits after Deny.

## Takeaways

**Auditing actor and subject during impersonation must record two truths simultaneously: who actually acted and whose context they acted within.** The **real actor** never disappears when the UI "Views as" another account; the **effective subject** is never proof of permission by itself. Before executing a request, the server must verify the act-as session, actor permissions, target conditions, tenant/object/field scope, SoD, expiration, revocation, and policy version.

Design audits following **request → decision → enforcement outcome**, distinguishing Started/Permit/Submitted from **Committed/DataReturned**; correlate actor, subject, session, action, resource, tenant, and request/decision/transaction/job IDs via structured events. Restrict audit read access, never log secrets, and verify through testing that **Deny causes zero side effects**, even across GraphQL, workers, OBO, caches, or revoked sessions.
