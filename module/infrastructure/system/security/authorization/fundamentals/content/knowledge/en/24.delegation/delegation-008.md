# Delegation Audit: Auditing the Lifecycle and Use of Delegated Authority

A finance manager goes on leave and delegates invoice approval to a colleague for **three days**, restricted to **tenant T-ALPHA**, **project P-10**, and amounts up to **10 million VND**. Two days later, an invoice approval appears that the manager insists they never performed. If logs record only **approvedBy=U-29** or **role=Approver**, the operations team may be unable to answer: Who actually logged in? Who issued the delegation? Was the authority still active? Which tenant did the invoice belong to? Which policy did the PDP evaluate? Was the approval actually written to the database, or merely accepted by the API?

**Delegation audit** is the practice of recording, protecting, correlating, and querying evidence about **granting, modifying, accepting (if required), using, denying, revoking, and terminating delegations**. A sound audit record must distinguish **the delegator**, **the delegate**, **the actual human or workload executing (actual actor)**, **the represented principal (effective/on-behalf-of subject)**, **permission scope**, and **actual execution outcome**.

**Foundational principle:** An audit record proves the system logged an event; **audit never grants permission by itself**. Every request using a delegation still requires **authentication and authorization on the server**, checking subject – action – resource – context, tenant, and object-level permissions. Audits must link to PEP/PDP decisions and actual state changes so logs never claim "permitted" when a transaction rolled back, or vice versa.

This lesson belongs to the **Delegation** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module: authentication/authorization fundamentals, RBAC and ABAC, object-level/tenant authorization, policy governance, auditing, and access vulnerability testing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **delegation audit** and why logging **userId/action** alone is insufficient to investigate actions taken on someone else's behalf.
2. Distinguish **delegator**, **delegate**, **actual actor**, **effective subject**, **target principal**, **workload**, and approver.
3. Design an event taxonomy: request/grant/accept/use/deny/revoke/expire/suspend/modify and execution outcomes.
4. Accurately log **scope** across tenant, action, resource, time, purpose, policy version, and approval evidence when needed.
5. Link **authentication context → authorization decision → enforcement outcome → domain side effect** via trusted IDs.
6. Use append-only audit/outbox, transactions, idempotency, ordering, and integrity protection with realistic bounds.
7. Never log tokens/secrets or sensitive payloads; apply least privilege, retention, privacy, and audit read access control.
8. Trace nested delegation, impersonation, on-behalf-of, background jobs, API keys, revocation, and attribute freshness.
9. Build PostgreSQL, TypeScript, JSON, Mermaid examples and tests ensuring **Deny produces zero side effects**.
10. Investigate suspicious events without over-inferring from incomplete logs or unsynchronized clocks.

## 2. Review: What Is Delegation and Where Does Audit Fit?

**Delegation** is when an authorized principal grants or allows another principal to perform **a bounded set of actions** per contract, within a specified window or set of conditions. It does not mean the recipient becomes the delegator, copies all roles, or bypasses policy.

An example delegation grant:

~~~text
delegationId: DEL-701
tenantId: T-ALPHA
delegator: U-17
delegate: U-29
allowedActions: [invoice:read, invoice:approve]
resourceScope: project P-10
maxAmountMinor: 10000000
validFrom: 2026-12-01T00:00:00Z
expiresAt: 2026-12-04T00:00:00Z
status: active
~~~

When U-29 invokes **invoice:approve** on I-101 in P-10, the PDP must still verify that this grant remains active and sufficiently specific; the invoice belongs to the right tenant/project, the amount meets the cap, the caller is not barred from self-approval, and **no higher-priority explicit Deny applies**.

**Delegation audit** additionally answers: who requested/issued grant DEL-701, what approvals it passed, when it was used, who actually called, how the PDP decided, whether data changes committed, when it was revoked, and whether the events are trustworthy for investigation.

### 2.1. Delegation Differs from Role Assignment and Impersonation

| Concept | Nature | Must Be Audited |
|---|---|---|
| **Role assignment** | Assigns role/permission in a scope to a principal | Who assigned, which role, scope, duration, approval, revocation |
| **Delegation grant** | Scoped authority from delegator to delegate | Both principals, authority source, action/resource, timing, chain |
| **Impersonation** | Acting on behalf of or in a simulated session of another user | **Real actor** and **effective subject**, justification, scope |
| **On-behalf-of (OBO)** | Workload acting for a user across multiple services | Original user, client/workload, audience, token exchange context, chain |
| **Share/ACL grant** | Grants a principal access to an object | Who shared, object, permission, tenant, changes/revocation |
| **Audit event** | Record of an action and its outcome | Never a usable grant or token |

A system may combine delegation, role assignment, sharing, and OBO. Never collapse all of them into **role=Admin** in logs; that destroys the explanation of why an action received Permit.

### 2.2. Audit Differs from Operational Logs

**Operational logs** diagnose timeouts, latency, exceptions, and retries. **Security audits** need queryable, protected structure: identities, authority, target object, decision basis, policy version, changes, and outcome. Avoid treating raw debug logs as audits because they contain secrets and lack integrity and retention guarantees.

## 3. Running Scenario: Accounting and Two Tenants

Suppose a SaaS billing platform has synthetic fixtures:

| Principal | Identity | Tenant, Role | Interpretation |
|---|---|---|---|
| U-17 / An | Human H-17 | FinanceManager T-ALPHA | Delegator |
| U-29 / Binh | Human H-29 | FinanceStaff T-ALPHA | Delegate |
| U-34 / Chi | Human H-34 | FinanceReviewer T-ALPHA | Independent approver if policy requires |
| U-70 / Dung | Human H-70 | FinanceStaff T-BETA | Outside T-ALPHA grant |
| W-9 / billing-worker | Workload | Restricted job processor | Job executor, not a second human |

Resources:

| Invoice | Tenant | Project | AmountMinor | Creator | Status |
|---|---|---|---|---|---|
| I-101 | T-ALPHA | P-10 | 5,000,000 | U-34 | pending |
| I-102 | T-ALPHA | P-10 | 15,000,000 | U-34 | pending |
| I-103 | T-ALPHA | P-20 | 3,000,000 | U-34 | pending |
| I-201 | T-BETA | P-90 | 2,000,000 | U-70 | pending |

Grant DEL-701 for Binh: only invoice:read/approve, only P-10, max 10,000,000 minor units, within validity window and while both principals satisfy policy.

| Usage Event | Assumed Decision | What Audit Must Show |
|---|---|---|
| Binh approves I-101 | May Permit | Actual actor U-29, delegator U-17, DEL-701, I-101, commit |
| Binh approves I-102 | Deny due to amount limit | Checked scope, reason, zero side effects |
| Binh approves I-103 | Deny due to wrong project | Real resource P-20, never mislogged as P-10 |
| Binh approves I-201 | Deny cross-tenant | T-ALPHA grant does not apply to T-BETA |
| An self-approves I-101 via Binh's session | Depends on actor identity, usually violates SoD | Real actor differing from effective identity must be inspected |
| Worker runs Binh's job after revocation | Does not Permit merely because job was queued | Job, delegated actor, revocation/version, and outcome |

**The purpose of auditing is not merely counting grant uses.** It must prove denied requests **never turned into data writes** and executed operations had valid authority at the defined moment.

## 4. Questions an Audit System Must Be Able to Answer

When investigating an action taken on another's behalf, security teams need to establish:

1. **Who actually executed the request?** Real user, workload, or authenticated service?
2. **On whose behalf?** Was an effective subject or delegator used in evaluating authority?
3. **Who issued the delegation?** Was the grant real, holding grant permission, approved, with proper evidence?
4. **What did the grant allow?** Actions, objects, tenant, purpose, caps, and validity window?
5. **Was the authority still valid?** Grant status/version, memberships, roles, policy, and revocation?
6. **What did the request attempt to do?** Action, resourceType, resourceId, and key attributes?
7. **What did the PDP/PEP decide?** Permit, Deny, NotApplicable, Indeterminate, plus reason?
8. **What actually happened?** DB updated, job queued, file exported, provider called, or rolled back?
9. **Was there a chain or other actor?** Proxy, OBO token exchange, nested delegation, impersonation?
10. **Is the trail intact?** Audit writer, commits, event ordering, hashes/checkpoints, and access controls?
11. **Was privacy violated?** Were tokens, secrets, or invoice contents over-logged?
12. **Can we prove zero unauthorized side effects?** Cross-check transactions, queues, ledgers, and outputs.

A single event rarely suffices. Design for **consistent correlation IDs and resource identities** across every hop.

## 5. Identities That Must Be Distinguished

In delegation, **actor** is an easily overloaded term. Standardize clearly in the schema.

| Field | Example | Meaning |
|---|---|---|
| **authenticatedPrincipalId** | U-29 | Principal passing AuthN at entry point |
| **realActorId / realHumanId** | U-29 / H-29 | Real person acting; vital during impersonation |
| **delegatorId** | U-17 | Person or entity that delegated authority |
| **delegateId** | U-29 | Principal granted the delegation |
| **effectiveSubjectId** | U-17 | Semantically represented subject, if policy model uses one |
| **requesterId** | U-29 | Who created the job/request; may differ from executor |
| **executorWorkloadId** | W-9 | Workload executing asynchronously |
| **approverId** | U-34 | Who approved delegation if required |
| **targetPrincipalId** | U-70 | Recipient of role/permission if action is granting rights |
| **tenantId** | T-ALPHA | Verified tenant under which the decision applies |

**Not every system sets `effectiveSubjectId=delegatorId`.** Some models evaluate permissions based on a grant given to the delegate without pretending to be the delegator. If using an effective subject, document the semantics clearly and always retain the **real actor** so delegate actions are never misattributed to the delegator.

### 5.1. Real Actor and Effective Subject in Impersonation

Example: support staff H-34 impersonates U-17 in an approved session:

~~~text
realActorId: support-U-34
effectiveSubjectId: U-17
impersonationSessionId: IMP-901
authorizationSource: support-impersonation-grant
reasonCode: SUPPORT_CASE_SCOPED
~~~

Audits **must never record only `actor=U-17`** making it look as though An acted personally. Every action in an impersonation session needs scope, expiry, justification, approver, and separate revocation tracking.

### 5.2. One Person Holding Multiple Accounts

Two user IDs can belong to the same human identity. For **two-person rule** controls or anti-self-approval, record a **canonical humanId** when legitimately collected, checking true independence rather than comparing two user IDs alone. Never guess same-person identity purely from email/IP without basis.

### 5.3. Never Trust Client-Declared Identities

Unverified JSON fields **delegatorId**, **realActorId**, **approvedBy**, **effectiveSubjectId**, or header **X-Acting-As** are not proof of authority. They may be request hints, whereas identities fed to the PDP and audit must come from trusted AuthN / token exchange / authorization services.

## 6. Delegation Audit Event Taxonomy

Maintain a stable **event taxonomy**. Every event must separate intent, decision result, and actual effect.

| Illustrative Event Type | Timing | Meaning |
|---|---|---|
| **DelegationRequested** | Delegation proposed | Not yet usable |
| **DelegationGrantAuthorized** | PDP permits issuance | Decision only; grant not necessarily committed |
| **DelegationGranted** | Grant record committed | Grant created with scope/version |
| **DelegationAccepted** | Delegate accepts if policy requires | Does not waive duration/approval |
| **DelegationModified** | Scope/expiry changed via workflow | Increments version, never edits history |
| **DelegationSuspended** | Grant temporarily paused | No Permit while suspended |
| **DelegationUseEvaluated** | PDP/PEP evaluates usage | Decision exists; side effect not guaranteed |
| **DelegationUsed** | Action executed per definition | Tied to domain outcome and transaction |
| **DelegationUseDenied** | PEP blocks request | Reason, zero side effects |
| **DelegationRevoked** | Revocation effective per contract | Downstream caches/jobs must be protected |
| **DelegationExpired** | Validity window ended, if logged | Expiry is also normally derived from timestamp |
| **DelegationRejected/Cancelled** | Workflow rejected/canceled | Creates no unintended authority |
| **DelegationChainEvaluated** | Multi-hop delegation chain evaluated | Every hop must be checked |
| **DelegationAuditFailure** | Unable to persist/emit evidence | Operational incident needing separate handling |

Follow organizational naming conventions. More important than names is **unambiguous semantics**. Specifically, **Granted ≠ Used**, **Permit ≠ Committed**, **Accepted ≠ Authorized Forever**, and **Expired does not always require a scheduler to emit an event**.

### 6.1. Expired Events Can Be Derived State

A grant with **expiresAt=12:00 UTC** expires automatically once current time crosses that threshold. Even if the system did not emit **DelegationExpired** right at 12:00, evaluators must Deny past that point. An expiry audit event, if emitted, aids lifecycle observability; **never depend on a scheduler running on time to reject expired grants**.

### 6.2. Never Log "Used" Merely Upon Receiving a Request

A PEP may log **DelegationUseEvaluated effect=Permit** before the handler runs UPDATE. If the UPDATE fails or the transaction rolls back, record **executionOutcome=FAILED/ROLLED_BACK**, rather than concluding "delegation was successfully used." Define **DelegationUsed** strictly for committed effects, or distinguish **ATTEMPTED/COMMITTED** explicitly.

## 7. Complete Event Sequence of a Grant

~~~mermaid
sequenceDiagram
    participant D as Delegator U-17
    participant API as API PEP
    participant PDP as PDP/PIP
    participant DB as Delegation + Invoice DB
    participant O as Audit Outbox
    participant U as Delegate U-29

    D->>API: Grant DEL-701 scope P-10
    API->>PDP: Check delegation:create
    PDP-->>API: Permit per tenant/action/scope
    API->>DB: Transaction insert grant + outbox
    DB->>O: DelegationGranted
    API-->>D: Grant committed
    U->>API: Approve invoice I-101 using DEL-701
    API->>PDP: Check delegate/action/resource/status
    PDP-->>API: Permit / policyVersion
    API->>DB: Conditional update invoice
    DB->>O: DelegationUsed + domain change
    DB-->>API: Transaction committed
    API-->>U: Approval completed
    D->>API: Revoke DEL-701
    API->>PDP: Check delegation:revoke
    PDP-->>API: Permit
    API->>DB: Mark revoked + audit/outbox
    DB->>O: DelegationRevoked
~~~

**Auditing and workflows move together**, though this model does not require every operation to live in one database. When external systems like payment providers are involved, record pending/confirmed states explicitly and use idempotency/reconciliation.

### 7.1. Event Chain Within a Single Transaction

For sensitive write operations, prefer:

1. Authenticate principal and load delegation context.
2. Evaluate grant usage permission.
3. Verify object, tenant, action, caps, and state.
4. Perform conditional business write inside a transaction.
5. Write audit/outbox **within the same transaction** if required for consistency.
6. Commit; publish external events only after commit.
7. Audit collector worker delivers events with retry/deduplication.

If step 5 fails and auditing is mandatory, roll back the transaction; never mutate the DB, log "audit failed," and treat the transaction as compliant.

## 8. Audit Event Schema: Minimum and Useful Fields

An event envelope may contain:

| Group | Fields | Purpose |
|---|---|---|
| Identity | eventId, eventType, schemaVersion | Identifier, type, and schema version |
| Time | occurredAt, recordedAt | When it happened and when persisted |
| Correlation | requestId, traceId, jobId, causationId | Cross-service correlation |
| Actor | authenticatedPrincipalId, realActorId, actorType | Who actually invoked |
| Delegation | delegationId, delegationVersion, delegatorId, delegateId | Exact delegation record |
| Acting-as | effectiveSubjectId, chainId, impersonationId | Representation/hop semantics |
| Scope | verifiedTenantId, action, resourceType, resourceId | Authority over resource |
| Grant | scopeDigest, validFrom, expiresAt, grantStatus | Permission bounds |
| Decision | decisionId, effect, reasonCode, policyVersion | Why Permit/Deny |
| Attributes | attributeVersions/freshness metadata | Critical evaluation basis |
| Enforcement | enforcementOutcome, domainTransactionId | Real side effect |
| Approval | approvedBy, approvalId, approvalRevision | Evidence for sensitive grant issuance |
| Security | assuranceLevel, clientId, workloadId | Context when needed and permitted |
| Integrity | eventSequence, previousHash, eventHash | Bounded integrity evidence |

A system does not need every field on every event. **It must capture enough to reconstruct critical logic**, protect personal data, and carry clear schema/versions. Never overload a single **actorId** field for delegator, recipient, and executor alike.

### 8.1. Distinguishing Three Timestamps

- **occurredAt:** When the domain/decision event actually happened per trusted source.
- **recordedAt:** When audit storage persisted the record.
- **publishedAt:** When the event was successfully delivered to consumers, if applicable.

These can differ due to outbox lag, retries, or async processing. Never order events across services solely by timestamp lacking ordering guarantees; use entity-scoped **sequence/version** numbers where needed.

### 8.2. Resource and Tenant Must Come from Authoritative Data

A request containing **tenantId=T-BETA** does not prove the user is authorized in T-BETA. Audits should distinguish **requestedTenant**, **verifiedTenant**, and **resourceTenant** when they differ, never falsely logging them as matching scope. For unauthorized objects, never return `resourceTenant`/owner to the caller merely because internal audits know it.

### 8.3. Reason Codes and Supplementary Data

Reasons like **DELEGATION_EXPIRED**, **ACTION_OUT_OF_SCOPE**, **TENANT_MISMATCH**, **NO_DELEGATION_GRANT**, **REVOKED**, **PDP_UNAVAILABLE** aid investigation. Avoid dumping full permission sets, tokens, PII, or policy secrets into every event.

## 9. JSON Examples: Issuing and Using a Delegation

**Committed grant event:**

~~~json
{
  "eventId": "AUD-701",
  "schemaVersion": 1,
  "eventType": "DelegationGranted",
  "occurredAt": "2026-12-01T00:00:00Z",
  "requestId": "req-701",
  "verifiedTenantId": "T-ALPHA",
  "authenticatedPrincipalId": "U-17",
  "realActorId": "U-17",
  "delegatorId": "U-17",
  "delegateId": "U-29",
  "delegationId": "DEL-701",
  "delegationVersion": 1,
  "scope": {
    "allowedActions": ["invoice:read", "invoice:approve"],
    "projectId": "P-10",
    "maxAmountMinor": 10000000
  },
  "validFrom": "2026-12-01T00:00:00Z",
  "expiresAt": "2026-12-04T00:00:00Z",
  "policyVersion": "v13",
  "decision": "Permit",
  "enforcementOutcome": "GRANT_COMMITTED"
}
~~~

**Committed use event:**

~~~json
{
  "eventId": "AUD-702",
  "schemaVersion": 1,
  "eventType": "DelegationUsed",
  "occurredAt": "2026-12-02T08:10:00Z",
  "requestId": "req-702",
  "decisionId": "dec-702",
  "verifiedTenantId": "T-ALPHA",
  "authenticatedPrincipalId": "U-29",
  "realActorId": "U-29",
  "delegatorId": "U-17",
  "delegateId": "U-29",
  "delegationId": "DEL-701",
  "delegationVersion": 1,
  "action": "invoice:approve",
  "resourceType": "Invoice",
  "resourceId": "I-101",
  "resourceVersionBefore": 4,
  "resourceVersionAfter": 5,
  "decision": "Permit",
  "policyVersion": "v13",
  "enforcementOutcome": "COMMITTED",
  "domainTransactionId": "tx-702"
}
~~~

**Denied event:**

~~~json
{
  "eventId": "AUD-703",
  "schemaVersion": 1,
  "eventType": "DelegationUseDenied",
  "occurredAt": "2026-12-02T08:11:00Z",
  "requestId": "req-703",
  "verifiedTenantId": "T-ALPHA",
  "realActorId": "U-29",
  "delegatorId": "U-17",
  "delegateId": "U-29",
  "delegationId": "DEL-701",
  "action": "invoice:approve",
  "resourceType": "Invoice",
  "resourceId": "I-102",
  "decision": "Deny",
  "reasonCode": "AMOUNT_OUT_OF_SCOPE",
  "enforcementOutcome": "BLOCKED",
  "policyVersion": "v13"
}
~~~

**These are synthetic records**, not real production events. The grant above illustrates the start of its active window; if acceptance is required, **status must be pending**, never logging **Granted active** before mandatory steps complete.

### 9.1. Never Log Copies of Bearer Tokens

Instead of storing **Authorization: Bearer ...**, store **tokenId (jti) if permitted**, a server-computed reference hash of the credential/token, keyId, issuer/audience, and authentication context only as needed. Even token hashes can be sensitive/linkable data requiring retention and read access controls; never hash and log every token indefinitely by default.

## 10. Managing Delegation Lifecycle Through Audits

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Active: Grant approved/committed
    Requested --> Rejected: Policy Deny/approval reject
    Active --> Active: Use/Denied use recorded
    Active --> Suspended: Suspend authorized
    Suspended --> Active: Resume authorized
    Active --> Revoked: Revoke committed
    Suspended --> Revoked: Revoke committed
    Active --> Expired: Time >= expiresAt
    Suspended --> Expired: Time >= expiresAt
    Revoked --> [*]
    Expired --> [*]
    Rejected --> [*]
~~~

**This is an academic state machine.** If acceptance or dual approval is required before activation, add intermediate states. Audits must record **actual transitions**, never inventing a new state merely because a client sent **status=active**.

### 10.1. When Modifying Scope: Bump Version or Issue a New Grant?

Some systems allow **DelegationModified v2**; high-risk systems may require revoking DEL-701 and issuing DEL-702. Either way, audits must preserve the old version, reason, actor, new approval, and **never retroactively apply v1's broader scope to uses evaluated after v2**.

### 10.2. Revocation and Effective Timing

A **DelegationRevoked** event should carry an authoritative timestamp/version, actor/reason, and commit outcome. Post-revocation, PEPs/workers must stop returning Permit within the **revocation latency contract**. A "revoked" log does not prove every cache invalidated; monitor propagation and test it.

### 10.3. Never Delete History When a Grant Ends

Deleting active grant records may be required by data policies, yet **audit history** often must be retained for the retention window to explain past actions. Keep controlled minimal evidence, and never use audit tables as runtime authorization tables.

## 11. Authorization for Issuing, Using, and Revoking

**Not everyone holding a permission may delegate that permission.** Policy must bound source authority, scope, and re-delegation capability.

### 11.1. Issuing Delegations

A grant-issuance request must verify:

- Delegator is authenticated, active, and holds **delegation:create** in the tenant.
- Delegator actually holds **delegable** authority, not just usage permission.
- Grant does not exceed the **delegable subset** of source authority across action/resource/tenant/caps.
- Delegate is eligible per policy and does not belong to another tenant without approved cross-tenant sharing/delegation.
- TTL does not exceed max allowed; validFrom/expiresAt are valid.
- If consent, approval, or step-up is required, it completes prior to activation.
- SoD/denies and conflicts of interest are not bypassed.

Grant issuance audits must capture **sourcePermissionVersion**, grant scope/version, and **approval evidence** when applicable. If the grant is denied, log a Deny event without creating an active delegation.

### 11.2. Using Delegations

A grant-usage request must concurrently verify:

- Caller matches **delegate** or contract-allowed acting party.
- Grant is not suspended/revoked/expired, with trusted source binding.
- Action and resource fall within scope, exact tenant, and ABAC attributes.
- Delegator still retains necessary source authority, or grant is a time-bounded snapshot per policy.
- No new explicit Deny, SoD, or owner/resource restriction applies.
- Policy and attributes are sufficiently fresh; PEP enforces the decision properly.
- Any side effects occur strictly after Permit.

**Auditing replaces none of these steps.** A log saying "DEL-701 exists" is never grounds for Permit.

### 11.3. Revoking Delegations

Who may revoke? Potentially the delegator, delegate (decline/cancel), tenant owner, or security admin with dedicated permission. Check **delegation:revoke** scoped to the grant; never let someone revoke another tenant's grant solely by ID.

Revocation audits record **realActor**, **reasonCode**, old/new status/version, commit event, and subsequent invalidation activity. Never treat an API returning 200 without modifying the DB as success.

## 12. Identity/Provenance Fields for Delegation Chains

A chain may look like:

~~~text
User U-17 --grants DEL-701--> User U-29
User U-29 --requests JOB-801--> report-worker W-9
W-9 --calls--> invoice-service
~~~

At invoice-service, we need to know:

- Which original user created the authority/delegation?
- Who actually sent the final request?
- In which tenant, and for what action/resource, was the job created?
- Is the workload allowed to process that job type?
- Did DEL-701 permit onward execution via a job, and was it revoked?
- Do hops enforce audience, expiry, delegation scope, and provenance bindings?

### 12.1. Chained Delegation Does Not Widen Permissions

If policy allows A → B → C, effective scope at each hop must be **no broader than the valid chain scope**, while bounding depth, duration, and privilege escalation risk. Never grant C all of A's permissions just because the chain starts with one grant.

**Audit tables** can store **delegationChainId**, **parentDelegationId**, **depth**, and references to each hop. Avoid copying tokens or unnecessary sensitive data into events; keep IDs queryable in protected stores.

### 12.2. Never Count a Worker as a Human Reviewer

Under two-person rules or independent approvals, W-9 is an executor workload, **not a second human approver**. If delegation is used in workflows with two-person rules, audits must link independent human reviewer approvals rather than counting a service principal.

### 12.3. OBO / Token Exchange

In architectures using **on-behalf-of tokens** or token exchange, tokens may carry principal/actor chains depending on the mechanism and system profile. Verify issuer/audience, signature, expiry, scope, and policy at every hop, never trusting self-declared actor headers. Audits record **verified provenance**, never copying raw access tokens into logs.

## 13. PostgreSQL: Grant Data and Append-Only Audits

An illustrative schema, simplifying IAM/tenant tables and the policy engine:

~~~sql
CREATE TABLE delegations (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  delegator_user_id uuid NOT NULL,
  delegate_user_id uuid NOT NULL,
  allowed_actions text[] NOT NULL,
  resource_type text NOT NULL,
  resource_scope jsonb NOT NULL,
  scope_digest text NOT NULL,
  valid_from timestamptz NOT NULL,
  expires_at timestamptz NOT NULL,
  status text NOT NULL CHECK (
    status IN ('pending', 'active', 'suspended', 'revoked')
  ),
  version bigint NOT NULL DEFAULT 1,
  granted_by_user_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  revoked_at timestamptz,
  PRIMARY KEY (tenant_id, id),
  CHECK (expires_at > valid_from)
);

CREATE TABLE delegation_audit_events (
  event_id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL,
  delegation_id uuid,
  event_type text NOT NULL,
  event_schema_version integer NOT NULL,
  occurred_at timestamptz NOT NULL,
  recorded_at timestamptz NOT NULL DEFAULT now(),
  authenticated_principal_id text,
  real_actor_id text,
  delegator_user_id uuid,
  delegate_user_id uuid,
  effective_subject_id text,
  action_code text,
  resource_type text,
  resource_id text,
  request_id text,
  job_id text,
  decision_id text,
  decision_effect text,
  reason_code text,
  policy_version text,
  delegation_version bigint,
  enforcement_outcome text NOT NULL,
  domain_transaction_id text,
  event_payload jsonb NOT NULL DEFAULT '{}'::jsonb,
  FOREIGN KEY (tenant_id, delegation_id)
    REFERENCES delegations(tenant_id, id)
);

CREATE INDEX delegation_audit_by_grant
ON delegation_audit_events
  (tenant_id, delegation_id, occurred_at);

CREATE INDEX delegation_audit_by_request
ON delegation_audit_events (request_id, occurred_at);
~~~

**Intentional limitations of the example:** Not production-ready SQL. **Deny events** can occur when `delegationId` does not exist or belongs to another tenant, so `delegation_id` is nullable; never link an FK to an unverified caller-supplied ID. Some audit records must outlive active grant deletion; thus production designs may **omit a hard FK** to the grants table, or use tombstones/retention. Choosing FKs involves trade-offs between integrity and lifecycle: design deliberately so historical audits are never lost.

### 13.1. Disallow Arbitrary Audit UPDATE/DELETE

An **append-only audit store** should use restricted database roles and a dedicated event-writing API:

- Application domain holds INSERT via controlled interfaces, never modifying old events.
- Readers hold SELECT scoped to need, tenant/scope, and field policies.
- Archiver/retention service manages deletions via an approved, audited workflow.
- Never use broad superuser/BYPASSRLS service accounts for normal requests.

**Application-level append-only** alone does not prevent a privileged DB admin from deleting rows; add external WORM/tamper-evident checkpoints, separated admin duties, and periodic verification per your threat model.

### 13.2. Tenant Scoping of Audits

Audits contain sensitive permission-activity data. A TenantAuditor of T-ALPHA must never SELECT T-BETA events by eventId. Queries require **verifiedTenantId**, role **audit:read**, plus field restrictions on IPs/devices/identities. If cross-tenant support exists, isolate it behind explicit approvals and justification.

### 13.3. Indexes and Sensitive Data

Indexing by tenant, delegationId, and occurredAt aids event-chain investigation; yet queries need pagination, retention/partitioning, and quotas so audits do not become an exfiltration vector. JSON `event_payload` must never store arbitrary unvalidated client input.

## 14. SQL: Grant Mutation and Outbox in One Transaction

When revoking a grant, the update and business event record should be consistent.

~~~sql
BEGIN;

UPDATE delegations
SET status = 'revoked',
    revoked_at = now(),
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :delegation_id
  AND status IN ('active', 'suspended')
  AND version = :expected_grant_version
RETURNING tenant_id, id, version;

-- If not exactly one row: do not treat as a new successful revocation.
-- After delegation:revoke policy returned Permit, write audit/outbox
-- in the SAME transaction as UPDATE.
INSERT INTO audit_outbox (
  event_id, tenant_id, aggregate_id, event_type, payload_json
) VALUES (
  :server_generated_event_id,
  :verified_tenant_id,
  :delegation_id,
  'DelegationRevoked',
  :server_generated_audit_payload
);

COMMIT;
~~~

This is a **transaction sketch**. Transaction code must inspect the UPDATE row count and decide **COMMIT/ROLLBACK**, never inserting and committing unconditionally. `audit_outbox` is a conceptual table; concrete schemas vary. Never take audit payloads or `tenantId` straight from unverified request bodies.

### 14.1. Revocation Requires Propagation

Post-commit, the outbox publisher can emit **DelegationRevoked(version=4)**. Every PEP/PIP/cache uses monotonic versions and must not retain old Permits past the revocation contract. **An audit event confirms revocation committed**, not that every worker received it on time; monitor consumer lag and test it.

### 14.2. Auditing Denies Has No Domain Transaction

A denied usage must never start an UPDATE. Persist **DelegationUseDenied** via an independent audit channel (after valid authentication/validation) with **enforcementOutcome=BLOCKED**. If the audit store is unavailable, define clear policy: sensitive actions must either block or use an approved durable buffer; never turn audit failures into Permit.

## 15. TypeScript: Data Model and Audit Helper

The code below illustrates the **contract between policy evaluator, enforcement, and auditing**, not a copy-paste production library.

~~~ts
type Effect = "Permit" | "Deny" | "Indeterminate";

type Principal = {
  userId: string;
  humanId: string;
  enabled: boolean;
  activeTenantId: string; // Verified by server
};

type Grant = {
  id: string;
  version: number;
  tenantId: string;
  delegatorId: string;
  delegateId: string;
  status: "active" | "suspended" | "revoked";
  allowedActions: ReadonlySet<string>;
  projectId: string;
  maxAmountMinor: number;
  validFromMs: number;
  expiresAtMs: number;
};

type InvoiceMeta = {
  id: string;
  tenantId: string;
  projectId: string;
  amountMinor: number;
  status: "pending" | "approved" | "paid";
  version: number;
};

type Decision = {
  effect: Effect;
  reasonCode: string;
  decisionId: string;
  policyVersion: string;
};

type AuditEvent = {
  eventId: string;
  eventType: string;
  requestId: string;
  occurredAt: string;
  verifiedTenantId: string;
  realActorId: string;
  delegationId: string | null;
  delegatorId: string | null;
  delegateId: string | null;
  action: string;
  resourceType: string;
  resourceId: string;
  decisionId: string | null;
  decision: Effect | null;
  reasonCode: string;
  policyVersion: string | null;
  enforcementOutcome: "BLOCKED" | "COMMITTED" | "ROLLED_BACK";
};

function safeAuditEvent(
  args: Omit<AuditEvent, "eventId" | "occurredAt">
): AuditEvent {
  return {
    ...args,
    eventId: identifiers.newAuditId(),
    occurredAt: clock.nowIso()
  };
}
~~~

### 15.1. Never Take Audit Identities from Payloads

**realActorId** must come from the authenticated principal; **delegationId** should be resolved from the grant store by tenant and actor; **resourceId/tenantId** from verified resource metadata or checked sources. `safeAuditEvent` only wraps the event without verifying inputs; if callers pass forged data in `args`, audits are still wrong. The service layer owns the trust boundary.

### 15.2. Never Turn Deny Into a Success Event

A **Deny** or **Indeterminate** decision can be logged with reason and outcome **BLOCKED**. Never emit **DelegationUsed(COMMITTED)** for a denied request.

## 16. TypeScript/Express: Usage PEP and Auditing

Suppose endpoint **POST /api/invoices/:id/approve**. Middleware **requireAuthentication** has verified the principal without reading identities from the request body. The request may specify `delegationId` as a selector; the server **never trusts the selector as permission**.

~~~ts
app.post(
  "/api/invoices/:id/approve",
  requireAuthentication,
  async (req, res) => {
    const actor = req.principal as Principal;
    const delegationId = String(req.body?.delegationId ?? "");
    const requestId = req.requestId; // Edge/server-generated, verified

    if (!/^DEL-[0-9]+$/.test(delegationId)) {
      return res.status(422).json({ code: "INVALID_DELEGATION" });
    }

    const tenantId = actor.activeTenantId;
    let grant: Grant | null;
    let invoice: InvoiceMeta | null;
    let decision: Decision;

    try {
      grant = await grants.findActiveWithinTenant({
        tenantId, delegationId
      });
      invoice = await invoices.findMetadataWithinTenant({
        tenantId, invoiceId: req.params.id
      });

      if (!grant || !invoice) {
        await audit.recordDeniedSafely({
          eventType: "DelegationUseDenied",
          requestId, actorId: actor.userId,
          tenantId, delegationId,
          action: "invoice:approve",
          resourceId: req.params.id,
          reasonCode: "NOT_FOUND_OR_NOT_AUTHORIZED"
        });
        return res.sendStatus(404);
      }

      decision = await policy.evaluateDelegatedAction({
        actor, grant, invoice,
        action: "invoice:approve",
        context: { tenantId, nowMs: clock.nowMs() }
      });
    } catch {
      // Unable to determine Permit; emit audit-error telemetry if possible.
      return res.status(503).json({ code: "AUTHZ_UNAVAILABLE" });
    }

    if (decision.effect !== "Permit") {
      try {
        await audit.recordDeniedSafely({
          eventType: "DelegationUseDenied",
          requestId, actorId: actor.userId,
          tenantId, delegationId,
          action: "invoice:approve",
          resourceId: invoice.id,
          reasonCode: decision.reasonCode,
          decisionId: decision.decisionId,
          policyVersion: decision.policyVersion
        });
      } catch {
        // Audit failure policy governs dedicated response/alerting.
      }
      if (decision.effect === "Deny") return res.sendStatus(403);
      return res.status(503).json({ code: "AUTHZ_UNAVAILABLE" });
    }

    try {
      const updated = await db.transaction(async tx => {
        const changed = await tx.invoices.approveIfCurrent({
          tenantId,
          invoiceId: invoice.id,
          expectedInvoiceVersion: invoice.version,
          expectedGrantVersion: grant.version,
          delegationId: grant.id,
          actorId: actor.userId
        });
        if (!changed) {
          throw new Error("INVOICE_OR_DELEGATION_CHANGED");
        }

        // Audit/outbox in the same transaction as the invoice mutation.
        await tx.auditOutbox.insert({
          eventType: "DelegationUsed",
          requestId,
          actorId: actor.userId,
          delegatorId: grant.delegatorId,
          delegateId: grant.delegateId,
          delegationId: grant.id,
          delegationVersion: grant.version,
          action: "invoice:approve",
          tenantId,
          resourceType: "Invoice",
          resourceId: invoice.id,
          decisionId: decision.decisionId,
          policyVersion: decision.policyVersion,
          enforcementOutcome: "COMMITTED"
        });
        return true;
      });

      if (!updated) return res.sendStatus(409);
      return res.status(200).json({ approved: true });
    } catch {
      // Transaction rolled back; do not record DelegationUsed COMMITTED.
      return res.status(409).json({ code: "NOT_COMPLETED" });
    }
  }
);
~~~

**Important note:** This is an illustrative model, not a complete production handler. `approveIfCurrent` must genuinely enforce invoice state, tenant, version, self-approval/amount rules, and **grant validity/version** per the consistency contract; passing `expectedGrantVersion` has zero security value if the repository ignores it. When grants live in a separate service from the invoice DB, local transactions **cannot lock remote grants**: use revocation version fences/leases, near-write reauthorization, or appropriate architecture.

**Deny auditing also needs explicit rules:** The snippet does not handle errors across every logging branch. For actions requiring mandatory auditing, classify audit failures and apply fail-safe handling. Never swallow audit failures and implicitly allow sensitive operations, especially when no durable buffer exists.

### 16.1. PIP Errors Are Not Permission Denials

In audits, an exception from an unavailable role store needs reason **AUTHZ_DEPENDENCY_UNAVAILABLE** and effect **Indeterminate**, never **NO_PERMISSION** as if a deterministic Deny occurred. Whenever an audit event cannot be written, emit incident telemetry/alerts and follow operational procedures.

### 16.2. Semantics of 403, 404, 409

- **403/404:** Insufficient permissions or hiding existence of out-of-scope resources per contract.
- **409:** Resource/grant state changed or operation could not commit safely.
- **503:** PDP/PIP or authority source unavailable; no Permit obtained.

Never infer side effects from status codes alone. Inspect DB, outbox, queues, and provider outcomes.

## 17. Workers, Queues, and On-Behalf-Of Auditing

A job may be created while Binh holds permission, yet execute after An revokes DEL-701. If worker logs record only **actor=billing-worker**, it becomes hard to investigate which user requested it and which grant was used.

A **trusted job envelope** may store:

~~~json
{
  "jobId": "JOB-801",
  "jobType": "invoice-approval-batch",
  "requestedBy": "U-29",
  "delegatorId": "U-17",
  "delegationId": "DEL-701",
  "delegationVersion": 1,
  "verifiedTenantId": "T-ALPHA",
  "action": "invoice:approve",
  "resourceIds": ["I-101"],
  "requestedAt": "2026-12-02T08:00:00Z",
  "policyVersionAtSubmit": "v13"
}
~~~

**Worker contract:**

1. Verify job source, signature/queue trust, integrity, and workload identity.
2. Resolve tenant and resources from trusted data, never unverified bodies.
3. Check current delegation or an authorization snapshot with policy-defined scope/expiry/revocation.
4. Re-evaluate each resource/action prior to execution when needed.
5. Audit **requestedBy**, **executorWorkload**, delegation chain, and real outcome.
6. Idempotency on retries; never turn a Denied job into executed.
7. File/result/job status views also enforce object-level authorization.

### 17.1. Job Accepted Differs from Job Executed

The API may return **202 Accepted** after creating a job. The corresponding audit event is **DelegationJobSubmitted** or **DelegationUseRequested**, not **DelegationUsed(COMMITTED)** for all invoices. When the worker succeeds, emit a separate execution event with **causationId=job submit event**.

### 17.2. When Revoked While Queued

A **DelegationRevoked** occurs after submission yet before execution. The worker must follow revocation policy: typically reauthorize and block, or honor a still-valid delegation snapshot if policy permits. Never conclude "the job entered the queue so Permit still holds."

### 17.3. Multi-Item Batch Jobs

A batch may contain one permitted item and one forbidden item. Audits must record **executionMode=atomic/partial**, requestedCount/committedCount/deniedCount, and per-item outcomes or references to protected item-audit tables. Never log **COMMITTED 3** if only 1 item succeeded.

## 18. Security Requirements of the Audit Pipeline

An audit pipeline typically includes:

~~~mermaid
flowchart LR
    API["API / Worker / PEP"] --> PDP["PDP decision + reason"]
    PDP --> TX["Domain transaction"]
    TX --> OUT["Transactional Outbox"]
    OUT --> BUS["Event bus / collector"]
    BUS --> STORE["Protected audit store"]
    STORE --> QUERY["Audit query service"]
    QUERY --> AUD["Authorized auditor"]
    STORE --> ALERT["Security detection"]
~~~

For Deny requests having no domain transaction, use a dedicated audit channel; specify durability, integrity protection, and behavior when that channel is unavailable.

### 18.1. Tamper Evidence Differs from Absolute Immutability

An event can carry a **hash chain** or be signed at an audit checkpoint. For example:

~~~text
eventHash[n] =
  SHA-256(
    canonical(event[n]) ||
    eventHash[n-1] ||
    partitionId ||
    sequenceNumber
  )
~~~

This design **can help detect tampering within a chain**, yet **cannot by itself stop** an administrator with privileges to delete/rewrite all data and recompute hashes. Stronger tamper resistance requires external independent checkpointing/signing, key protection, separated admin duties, append-only/WORM storage, and periodic verification.

### 18.2. Sequencing / Ordering

Events from multiple services and regions can arrive out of order. Per delegation, use **delegationVersion** or guaranteed ordered event sequences where available. Never infer global order solely from **occurredAt** across differing clocks and networks.

### 18.3. At-Least-Once Delivery

Outboxes are often published/retried and events may arrive multiple times. Collectors must **deduplicate by eventId/aggregate/version** appropriately, never counting two "uses" just because the same event arrived twice. Dashboards must separate **delivery attempts** from **domain executions**.

### 18.4. Backpressure and Audit Loss

Audit collectors can slow down or become unavailable. Monitor backlog, last acknowledged event, outbox retention, retry budgets, and alerts. Never purge outbox entries prior to trusted acknowledgement per contract. When outbox capacity fills up, sensitive actions requiring mandatory audit may need to be blocked; decide based on risk and approved policy.

## 19. Protecting Audit Data: Secrets, Privacy, and Retention

Delegation audits can reveal who did what, who substituted for whom, which organization, which objects, and sometimes sensitive reasons. Apply **data minimization** and field-level access control.

### 19.1. What Must Never Be Logged?

Avoid recording:

- Access tokens, refresh tokens, API keys, session cookies, private keys.
- Passwords, OTPs, recovery codes, or MFA codes.
- Full bank account details, unnecessary PII, or medical data.
- Full invoice/document payloads when resourceId and digest suffice.
- Forwarded OBO tokens or still-valid signed URLs.
- Headers containing secrets or unredacted raw HTTP requests.
- Overly granular identity-linking data when `humanId` suffices for SoD audits.

Certain fields may be required by business regulations; if so, document justification, encrypt, apply retention, and restrict read access—never "log everything for easy debugging."

### 19.2. Audit Read Access Control

| Role | Appropriate Permissions |
|---|---|
| TenantAuditor T-ALPHA | Read events in tenant A and permitted fields |
| SecurityInvestigator | Investigate within incident scope, with query logging |
| TenantUser | May view their own delegation history with filtered data |
| PlatformSupport | View cross-tenant audits only via approved support workflow |
| AuditWriter | Append events; cannot edit/delete or read arbitrary secrets |
| RetentionService | Purge/anonymize per approved, audited policy |

**Audit APIs are also vulnerable to BOLA/field-level exposure.** `GET /delegation-audit/:eventId` must check tenant, action, and caller read permissions. Never return full audit events containing humanId, IP, device, role, or internal reasons to anyone holding a link.

### 19.3. Retention and Personal Data Erasure

Retain audits long enough for investigations, reconciliation, and applicable obligations, yet not indefinitely without reason. Policies may set retention by event type, tenant, sensitivity, legal hold, and deletion/anonymization requests. Avoid picking a default day count across all industries; base it on contracts, regulations, and threat models.

### 19.4. Protecting Exported Audits

A CSV/PDF audit export is a **new resource**. Someone permitted to view events does not automatically have permission to bulk-export full history. Require **audit:export**, row/field scope, watermarking/correlation, file access controls, expiry, download auditing, and data checks before release.

## 20. Attribute Freshness, Revocation, and Policy Drift

Data driving delegation can change:

- Delegator has source authority revoked or leaves tenant.
- Delegate account is locked.
- Delegation is revoked/suspended.
- Resource changes owner, tenant, project, or classification.
- New policy bans an action or lowers caps.
- Role assignment, consent, or approval expires.
- Identity binding discovers two accounts share one humanId.
- Job uses an outdated cached grant version.

### 20.1. Audits Need Source Versions

Record **delegationVersion**, **policyVersion**, **membershipVersion**, **resourceVersion**, and timestamps/freshness of key attributes where relevant. During investigations, teams need to know which data snapshot the PDP evaluated, not only **Permit**.

### 20.2. Freshness Contracts Must Be Explicit

For example, monetary permissions require fresh source membership/grant data and tight revocation enforcement. If the PIP cache is too stale, the PDP must not return Permit. Audits should log **STALE_ATTRIBUTE** or **MIN_POLICY_VERSION_NOT_MET**, rather than conflating them with **NO_GRANT**.

### 20.3. Revocation Events Do Not Guarantee Immediacy

An event can arrive late; if the PEP keeps using a stale Permit during that window, thorough auditing only enables post-incident detection. Enforce at runtime: recheck, version fences, or appropriate decision leases.

## 21. Using Audits to Detect Anomalous Behavior

Security monitoring can configure conditional alerts:

| Signal | Possible Meaning | What to Verify |
|---|---|---|
| Frequent cross-tenant Denies | Swapped IDs or UI picking wrong tenant | Actor, request context, scope |
| Delegate uses grant right near expiry | Legitimate or suspicious | Time, resource, business context |
| One grant used across unusually many objects | Scope/batch wider than expected | Limits, authorized item set |
| New delegation grants unusually broad rights | Potential privilege escalation | Delegable subset, approval |
| Permits/commits continue after grant revocation | Risk of stale cache or race | Version, timestamp, contract |
| Actor uses multiple accounts to receive grants | Potential SoD bypass or legitimate accounts | Canonical identity, lifecycle |
| Audited Granted lacking domain grant | Pipeline/transaction bug | Outbox/DB consistency |
| Domain update lacking matching audit | Enforcement bypass or audit loss | Transaction logs, service paths |
| Job uses delegationId from another tenant | Scope mismatch | Job origin, PEP, queue |
| Worker executes after policy change | Potentially stale permissions | Minimum version, reauth |
| Large audit export | Legitimate investigation or data exfiltration | Approver, scope, file access |

**Alerts are not conclusions.** Causes can include team transfers, UI bugs, migrations, or sync glitches. Investigations must verify authority sources, timing, and side effects rather than accusing from patterns alone.

### 21.1. Metrics to Measure

- New, revoked, and expired grants by tenant/action.
- Permit/Deny/Indeterminate uses by grant/actor/resource.
- Rate of delegation usage near expiry or past revoked versions.
- Audit outbox and collector lag; duplicate/dropped events.
- Requests where `realActor` differs from `effectiveSubject`.
- Rate of missing/stale identity or policy attributes.
- Jobs blocked due to revocation or policy drift.
- Blocked delegations exceeding max duration/scope.
- Rate of domain side effects missing audit correlation.

Bound metric cardinality: never place raw `userId`, `tokenId`, or `resourceId` into unbounded metric labels. Detailed data belongs in protected audit stores/traces.

## 22. Guide to Investigating a Suspicious DelegationUsed Event

Suppose audits show **U-29** used DEL-701 to approve **I-101** at 08:10 UTC. Follow a structured check:

1. **Preserve evidence:** capture event ID, related logs, traces, outbox, DB transaction references; restrict access.
2. **Verify the grant:** did DEL-701 exist, with matching tenant/action/scope/expiry/version, and was it committed?
3. **Verify the actor:** who passed AuthN, was impersonation/OBO/alternate account involved? Is `realHumanId` trustworthy?
4. **Reconstruct timeline:** Granted → Accepted (if any) → UseEvaluated → Used → Revoked/Expired.
5. **Inspect policy:** which version did the PDP evaluate, which memberships/roles/SoD, any explicit Deny or stale data?
6. **Inspect the resource:** I-101's actual tenant/project, amount/status/version at execution—never rely solely on inputs.
7. **Reconcile side effects:** did the invoice DB update, or did a job/payment provider actually transition state?
8. **Check replay/duplicates:** are the same eventId/requestId/jobId/idempotency key repeated?
9. **Check consistency:** did audit outbox or downstream consumers lag, reorder events, or drop correlations?
10. **Assess blast radius:** which objects were touched; were any out-of-scope tenants/fields affected?
11. **Respond per playbook:** revoke grants or lock accounts if warranted; isolate workers/jobs, protect evidence.
12. **Remediate and prevent:** fix PEP/PDP/permissions, add tests, monitoring, and adjust retention.

**Exercise caution in conclusions:** missing execution logs do not automatically mean the invoice wasn't modified; seeing only Permit does not automatically mean it committed. Reconcile domain DBs/ledgers/outboxes with authoritative sources.

## 23. Common Mistakes in Delegation Auditing

### Mistake 1: Logging Only Effective User

~~~json
{ "actorId": "U-17", "action": "invoice:approve" }
~~~

Binh acted for An, yet the audit logs An as acting directly. **Fix:** Log authenticated principal/real actor, delegator, delegate, effective subject, and delegationId with unambiguous semantics.

### Mistake 2: Logging "DelegationUsed" As Soon As PDP Returns Permit

The transaction later rolls back or a provider rejects, yet audit claims success. **Fix:** Distinguish **decision effect** from **enforcementOutcome**, emitting a matching commit event.

### Mistake 3: Logging Only "delegationId exists"

A valid ID does not authorize every action/object. **Fix:** Log scope, resource, tenant, policy decision, and reason.

### Mistake 4: Trusting Actor/Delegator from JSON

Client sends `actorId=TenantAdmin` to make logs look valid. **Fix:** Derive identities from AuthN and server sources; reject/audit conflicting inputs when needed.

### Mistake 5: Omitting Token Issuer/Audience Provenance

OBO from another client is accepted without traceability, or a wrong-audience token is used. **Fix:** Verify token exchange and log permitted metadata, not raw tokens.

### Mistake 6: Logging Raw JWTs and PII

Operations staff inadvertently expose secrets while searching audits. **Fix:** Data minimization, structured audits, and redaction.

### Mistake 7: Revoking Without Event and Propagation

Grant is revoked yet cached Permits stay active, and audits omit which revocation applied. **Fix:** Versioning, outbox, monitoring, and checking effective cutoffs.

### Mistake 8: Cross-Tenant Audit Exposure

TenantAuditor T-ALPHA reads T-BETA events by eventId. **Fix:** Object-level and field-level policies on audit query APIs.

### Mistake 9: Updating Old Events Instead of Appending New Ones

When a grant's scope changes, the system UPDATEs the original Granted audit row. **Fix:** Append **DelegationModified** with old/new versions or protected references; never overwrite required history.

### Mistake 10: Treating Debug Logs as the Sole Evidence

Logs can rotate, drop via sampling, or miss context. **Fix:** Dedicated audit pipeline with durability, schema, retention, and correlation.

### Mistake 11: Redelivered Events Counted as Two Uses

Outbox retries cause dashboards to double-count. **Fix:** Deduplicate by eventId and separate attempts from commits.

### Mistake 12: Missing Revision Binding When Jobs Run

Job was approved for initial action/resource, then payload changed. **Fix:** Digest/revision, job integrity, and reauthorization.

### Mistake 13: Grant in Tenant A Yet Resource in Tenant B

Audit logs `tenantId` from request body, missing the mismatch. **Fix:** Audit `verifiedTenantId` and `resourceTenantId` from sources of truth, checking cross-tenant isolation.

### Mistake 14: Ignoring the Actual Executor

A worker with broad service credentials processes all jobs while audits log only `requestedBy`. **Fix:** Log `executorWorkloadId`, `jobId`, delegated actor, and delegation/policy state.

### Mistake 15: Using Audit Events to Reconstruct Runtime Permissions

A consumer sees `DelegationGranted` without seeing a newer `Revoked`, and grants Permit. **Fix:** Authorization runtime must rely on authoritative/consistent source state, never replaying stale events.

### Mistake 16: Collapsing All Errors Into NO_PERMISSION

Unavailable PDP gets logged as Deny as if the user attempted unauthorized access. **Fix:** Distinguish **Deny**, **Indeterminate**, timeouts, and fail-safe enforcement.

### Mistake 17: Treating Unexpired Tokens as Unexpired Grants

Grant is revoked or membership changes while cached token/claims retain permissions. **Fix:** Revocation/freshness contracts and version fences; audit version context.

### Mistake 18: No Alerting When the Audit Sink Fails

Domain actions keep executing while the outbox fills up, lacking mandatory evidence. **Fix:** Monitor audit health, classify actions requiring blocking, and maintain recovery procedures.

## 24. Delegation Audit Test Matrix

Use synthetic fixtures DEL-701, tenant T-ALPHA, delegator U-17, delegate U-29, invoices I-101/I-102/I-103/I-201. Tests must verify **audit events, authorization effect, and actual data state**, not HTTP statuses alone.

| # | Scenario | Expected Result |
|---|---|---|
| 1 | U-17 issues valid grant to U-29 in T-ALPHA | DelegationGranted after commit, accurate scope/version |
| 2 | Grant request Denied by PDP | No active grant, Deny logged per contract |
| 3 | Grant Permitted yet DB insert rolls back | No Granted COMMITTED |
| 4 | Client sends delegatorId differing from principal | Cannot spoof actor/delegator |
| 5 | Client sends approvedBy or isApproved=true | Does not auto-validate grant |
| 6 | U-17 lacks `delegation:create` | Deny and do not create grant |
| 7 | Grant requests action beyond delegable subset | Deny, reason/action scope recorded |
| 8 | Grant requests project in T-BETA | No unauthorized cross-tenant grant |
| 9 | Grant expiresAt exceeds max TTL | Reject per policy, not active |
| 10 | Delegate lacks active membership | Do not issue/use grant against policy |
| 11 | Grant requires acceptance yet unaccepted | Do not record active/used prematurely |
| 12 | Grant requires independent approval yet incomplete | Not active, evidence protected |
| 13 | U-29 uses DEL-701 to approve I-101 | Permit if conditions hold; Use audit includes actor/delegator |
| 14 | U-29 approves I-102 over amount cap | Deny, zero side effects, accurate reason |
| 15 | U-29 approves I-103 wrong project | Deny, exact resource scope |
| 16 | U-29 approves I-201 in tenant B | Deny, leak no tenant B metadata |
| 17 | U-70 uses delegationId DEL-701 | Cannot use another delegate's grant |
| 18 | U-29 token valid yet membership revoked | Do not use stale claims violating contract |
| 19 | Grant revoked prior to request | Deny, accurate version/source |
| 20 | Grant expired yet expiry scheduler hasn't run | Still Deny based on time |
| 21 | Grant suspended | Deny usage |
| 22 | Grant modified narrowing scope | Usage must obey new version |
| 23 | New policy adds explicit Deny | Cannot use stale Permit below minimum version |
| 24 | Resource owner/project/status changes after metadata lookup | Conditional check/update prevents error |
| 25 | PDP unavailable at use time | Indeterminate, no commit |
| 26 | PIP missing delegate identity | Never auto-Permit, never write false audit |
| 27 | Resource deleted after Permit | Never log Used COMMITTED if update fails |
| 28 | API returns 403 yet invoice approved in DB | Test FAIL: unauthorized side effect |
| 29 | API returns 200 yet transaction rolled back | Test FAIL: false response/audit |
| 30 | Mandatory audit outbox fails | Transaction rolls back per policy |
| 31 | Audited Use includes policyVersion and decisionId | Basis is traceable |
| 32 | Audit Used omits realActorId | Test FAIL or flagged integrity gap |
| 33 | Audit logs only delegator, omitting delegate | Test FAIL when attribution required |
| 34 | Support impersonates user account | Logs real actor and effective subject |
| 35 | Delegated user holds two accounts under same humanId | SoD/identity not bypassed |
| 36 | Worker processes JOB-801 for T-ALPHA | Captures requestedBy, workload, job, grant scope |
| 37 | Worker runs job with tampered tenantId | Never processes out of scope |
| 38 | Job queued before revoke, runs after revoke | Reauthorize/contract, never auto-Permit |
| 39 | Worker receives job lacking valid grant | Never treats queue as authorization |
| 40 | Batch contains out-of-tenant item | Forbidden item uncommitted; accurate audit counts |
| 41 | GraphQL mutation bypasses REST PEP | Test detects bypass |
| 42 | Internal API uses broad workload credential | Still bound to business delegation/scope |
| 43 | Outbox event published twice | Audit store deduplicates, no double use count |
| 44 | Audit events arrive out of order post-revocation | Never reverts to stale state/grant |
| 45 | Clock skew from region B | Investigations use version/ordering where present |
| 46 | Revoke request lacks permission | Grant unchanged; appropriate Deny audit |
| 47 | Revoke commits successfully | Audit captures actor, old/new version, outcome |
| 48 | Revoke UPDATE affects 0 rows yet API reports new success | Test FAIL |
| 49 | Post-revoke grace period exceeds contract | Alert and test fail |
| 50 | TenantAuditor A GETs tenant B event | Deny, leak no audit payload |
| 51 | Normal user exports entire audit | Lacks `audit:export` permission |
| 52 | Logs contain raw JWT/refresh token | Test FAIL: secret exposure |
| 53 | Logs contain unnecessary full account numbers | Test FAIL or require redaction |
| 54 | Hash chain event tampered | Verification detects when checkpoint protected |
| 55 | Admin can wipe all checkpoints | Re-evaluate threat model/permissions, no false security |
| 56 | Audit sink unavailable on audit-mandatory action | Fail-safe, never commit lacking evidence |
| 57 | Collector lag exceeds SLO | Alert, never purge unacked outbox |
| 58 | Investigation searches by requestId/jobId | Links decision and domain outcome |
| 59 | Use Denied yet reasonCode is NO_PERMISSION on PIP timeout | Test FAIL: misclassified |
| 60 | Queries delegation audit with valid eventId yet wrong tenant | No cross-tenant access |
| 61 | Permit cached by delegationId omitting actor | Test FAIL if usable by another actor |
| 62 | Delegation A → B → C exceeds max depth | Block and audit chain denial |
| 63 | Chain A → B → C expands action beyond parent scope | Deny, no privilege expansion |
| 64 | Revoking parent delegation invalidates child per policy | Cannot use child violating chain |
| 65 | Audited Granted differs from DB grant record | Reconciliation detects mismatch |
| 66 | Audit Used COMMITTED lacks domain transaction | Inspect and alert on inconsistency |
| 67 | Denial audit log echoes secret from raw request | Test detects and blocks |
| 68 | Already-executed job retried | Zero duplicate domain side effects |
| 69 | Token exchange at service B has wrong audience | AuthN/authorization blocks, safe audit metadata |
| 70 | Actor switches tenant selection mid-request | Verified context remains isolated |
| 71 | Audit SQL query lacks tenant filter | Test catches tenant B event leak |
| 72 | Audit retention expires under legal hold | Consistently enforce retention/hold policy |

### 24.1. Testing Both Log Accuracy and Log Security

A solid test verifies:

- Zero grants created on Deny/Indeterminate.
- Zero approvals/side effects if action is out of scope.
- Zero **DelegationUsed COMMITTED** when DB update rolls back.
- Grant Used captures real actor, delegate, delegator, action/resource/tenant.
- Revoke events and downstream propagation have traceable versions/timestamps.
- Audit readers cannot access another tenant's events.
- Zero tokens, secrets, or sensitive payloads in events/logs.
- Retries/redeliveries never double-count domain executions.

**HTTP 403 does not prove side effects were blocked**; assert DB state, outbox, queues, and provider calls in test fixtures.

## 25. Integration Test Examples with Synthetic Data

~~~ts
describe("Delegation audit", () => {
  it("records the delegate and delegator for a committed use", async () => {
    const res = await request(app)
      .post("/api/invoices/I-101/approve")
      .set("Authorization", "Bearer TEST_TOKEN_U29")
      .send({ delegationId: "DEL-701" });

    expect(res.status).toBe(200);
    const audit = await testDb.findAuditForInvoice("I-101");
    expect(audit.eventType).toBe("DelegationUsed");
    expect(audit.realActorId).toBe("U-29");
    expect(audit.delegatorId).toBe("U-17");
    expect(audit.delegationId).toBe("DEL-701");
    expect(audit.enforcementOutcome).toBe("COMMITTED");
  });

  it("blocks cross-tenant use and records no commit", async () => {
    const before = await testDb.getInvoice("T-BETA", "I-201");

    const res = await request(app)
      .post("/api/invoices/I-201/approve")
      .set("Authorization", "Bearer TEST_TOKEN_U29")
      .send({ delegationId: "DEL-701" });

    expect([403, 404]).toContain(res.status);
    expect(await testDb.getInvoice("T-BETA", "I-201")).toEqual(before);
    expect(
      await testDb.committedUses("DEL-701", "I-201")
    ).toBe(0);
  });

  it("does not write a committed-use audit after rollback", async () => {
    testFixture.forceInvoiceUpdateConflict("I-101");

    const res = await request(app)
      .post("/api/invoices/I-101/approve")
      .set("Authorization", "Bearer TEST_TOKEN_U29")
      .send({ delegationId: "DEL-701" });

    expect([409, 503]).toContain(res.status);
    expect(
      await testDb.committedUses("DEL-701", "I-101")
    ).toBe(0);
  });

  it("does not let a tenant auditor read another tenant event", async () => {
    const res = await request(app)
      .get("/api/delegation-audit/AUD-OF-T-BETA")
      .set("Authorization", "Bearer TEST_TOKEN_AUDITOR_ALPHA");

    expect([403, 404]).toContain(res.status);
    expect(res.text).not.toContain("PRIVATE_BETA_EVENT");
  });
});
~~~

`TEST_TOKEN`s and IDs are placeholders for isolated fixtures. Production tests must additionally verify retrying outbox/collector flows; never assume an event was published immediately upon a 200 response in an async outbox architecture.

## 26. Practice Exercise: Investigating Misused Delegated Authority

An invoicing system has:

~~~text
DEL-701: U-17 -> U-29, T-ALPHA, P-10,
         invoice:approve <= 10,000,000, expiry 12:00 UTC.
I-101: T-ALPHA, P-10, amount 5,000,000.
I-201: T-BETA, P-90, amount 2,000,000.
~~~

An operator inspects three log lines:

~~~json
[
  {
    "time": "11:55:00Z",
    "actor": "U-29",
    "action": "invoice:approve",
    "resourceId": "I-101",
    "status": "ALLOW"
  },
  {
    "time": "12:01:00Z",
    "actor": "U-29",
    "action": "invoice:approve",
    "resourceId": "I-101",
    "status": "ALLOW"
  },
  {
    "time": "12:03:00Z",
    "actor": "billing-worker",
    "action": "invoice:approve",
    "resourceId": "I-201",
    "status": "SUCCESS"
  }
]
~~~

**Tasks:**

1. Why are these three log lines insufficient to conclude who was authorized and which actions committed?
2. For the 11:55 action, which at least ten audit fields should be added?
3. Is the 12:01 action valid when the grant expires at 12:00? Which timestamps and contracts must be checked?
4. Who could the worker at 12:03 be acting on behalf of? How do you verify the job/tenant without jumping to conclusions?
5. Which data must not be logged into audits despite wanting fast investigations?
6. Design JSON audits for one **DelegationUseDenied** and one **DelegationUsed COMMITTED**.
7. Design handling when a grant is revoked before a job runs yet after job submission.
8. If a collector receives an event twice, how does the dashboard avoid double-counting uses?
9. If logs and the domain DB disagree, what are the response and evidence-preservation steps?
10. Write at least six negative tests proving delegation audits never leak tenant B.

### Reference Answers

**1.** The logs lack delegationId, delegator, verifiedTenant, decisionId/policy version, resource metadata, and enforcementOutcome. `ALLOW` may be merely a pre-transaction PDP Permit; the worker's `SUCCESS` may be just job acceptance or a domain commit.

**2.** eventId, schemaVersion, requestId, realActorId, delegateId, delegatorId, delegationId/version, action, resourceType/id, verifiedTenant, decision/effect, policyVersion, grant validity/freshness, transactionId, enforcementOutcome.

**3.** If executed past expiresAt without an approved snapshot/delegation lease mechanism, it must Deny. Inspect actual occurredAt, clocks, job submittedAt/executedAt, policy, and expiry semantics rather than relying solely on log time.

**4.** The worker is a workload; check jobId, origin, requestedBy, delegation grant, tenant, resource tenant, and outputs. I-201 belongs to T-BETA and cannot use T-ALPHA's DEL-701 merely because a job carries a tenantId string.

**5.** Bearer tokens, refresh tokens, secrets, passwords/OTPs, full bank accounts, entire invoices, and unnecessary PII.

**6.** Denied event has realActor U-29, DEL-701, effect Deny, reason DELEGATION_EXPIRED, BLOCKED, no transaction. Used event has matching delegate/delegator, tenant, resource, policy, domainTransactionId, and COMMITTED.

**7.** Worker must re-authorize or adhere to an explicitly defined scoped/expiring/revocable snapshot. Normally revocation blocks new executions; audit the blocked job with an accurate reason.

**8.** Give every logical event a stable eventId and make the collector idempotent; distinguish outbox delivery attempts from domain executions.

**9.** Preserve log/outbox/DB evidence, inspect transactions and versions, check audit pipeline health; investigate under access control, never altering historical events.

**10.** Test cross-tenant APIs, audit query BOLA, GraphQL, job tampering, replay, audit export, field-level leakage, and zero side effects after Deny.

## 27. Delegation Audit Implementation Checklist

- [ ] Distinguish delegation, role assignment, sharing, impersonation, and OBO.
- [ ] Accurately define delegator, delegate, real actor, effective subject, executor.
- [ ] Record event types and schemaVersion; avoid ambiguous event types.
- [ ] Audit grant/request/accept/modify/use/deny/revoke/expiry across the real lifecycle.
- [ ] Never treat audit events as runtime authorization proof.
- [ ] Grant scope includes tenant, action, resource, ABAC conditions, duration, and version.
- [ ] Role/delegable subset and delegated privileges never exceed source authority per policy.
- [ ] AuthN/PEP/PDP/PIP verify actor, delegation, and object before every use.
- [ ] Log decisionId/effect/reason/policyVersion, distinguishing Deny from Indeterminate.
- [ ] Separate decision Permit from execution COMMITTED/ROLLED_BACK.
- [ ] Sensitive operations write audit/outbox in the same transaction when mandatory.
- [ ] Never publish Granted/Used COMMITTED prior to real commit.
- [ ] Denial logging uses a safe dedicated channel free of sensitive payloads.
- [ ] RequestId/traceId/jobId/causationId correlate across services and providers.
- [ ] Use server-generated eventIds and deduplication on outbox retries.
- [ ] Tenant scope and resource tenant come from trusted sources, not raw body.
- [ ] Revoke/expire/suspend have clear versioning and freshness contracts.
- [ ] Caches/jobs/workers never reuse Permits past validity.
- [ ] When delegation chains exist, record parent/chain ID, depth, effective scope.
- [ ] Impersonation preserves real actor; workloads never count as human checkers.
- [ ] Audit store is append-only with least-privilege writer/reader/retention roles.
- [ ] Consider hashing/checkpointing/WORM per threat model without claiming absolute tamper-proofing.
- [ ] Audit query API enforces its own object/field/tenant authorization.
- [ ] Never log tokens, passwords, raw signed URLs, secrets, or unnecessary PII.
- [ ] Retention, legal hold, data export, and masking have explicit policies.
- [ ] Monitor collector lag, outbox backlog, lost/duplicate events, and version drift.
- [ ] Test BOLA, Deny side effects, rollbacks, async workers, revocation, and audit readers.
- [ ] Reconcile audits against domain DBs, queues, and providers; maintain incident runbooks.
- [ ] Schema/event/policy changes are reviewed, versioned, and tested.

## Key Takeaways

**Delegation audits must faithfully recount who delegated what to whom, who actually acted on whose behalf, which action/resource/tenant was touched, what decision was reached, and whether side effects truly committed.** Never log a single ambiguous actor field; never conflate Grant, Permit, JobSubmitted, and Committed into one event. Tie identities, delegation scope/version, policy/attribute freshness, and request/decision/job/transaction IDs together through structured auditing with integrity and read access controls.

A thorough audit trail helps detect violations, yet **never replaces PEP authorization**. Every usage still requires checking subject – action – resource – context, RBAC/ABAC, tenant/object scope, revocation/expiry, failing closed without Permit, preventing TOCTOU/replay, and testing for zero unauthorized side effects. Audit data must be durable and minimal so delegation tracking never leaks secrets or cross-tenant information.
