# Approved reveal: unlocking masked data with the right permission and purpose

## 1. What is an approved reveal?

**Approved reveal** is a workflow allowing an **authenticated person or workload** to view or use the **full value** of a data field that is **masked by default**, **only after satisfying authorization, purpose, scope, and—when policy requires—an independent approval decision**. This access must be **time-bounded, traceable, and revocable**, rather than a "Show all" button granting permanent access.

For example, a customer support application displays:

~~~text
Order ID: ORD-DEMO-042
Contact number: ******1234
Delivery location: [MASKED]
Status: In delivery
~~~

A support agent resolving an assigned ticket may need to see **one specific phone number** to verify delivery details. The system can let them submit a reveal request with **`ticket_ref`, `order_ref`, `field_id`, `purpose`, and `justification`**; an authorized reviewer evaluates if required; and the backend checks active permissions before unlocking data. Granted access applies solely to the approved **record/field/actor/action** for a short window. Once the session or task ends, the interface reverts to masked form.

Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, approved reveal is a **supporting control** alongside inventory, classification/labeling, purpose limitation, masking, redaction, access control, collection/sharing minimization, retention, and deletion. It **never legitimizes** excess data collection or allows deleted data to return.

> **Principle:** **Display only the minimum amount of data by default.** Viewing more requires a demonstrated need, valid business authority, and commensurate approval/controls. **Approval does not replace authorization**; **a single reveal does not automatically grant export, download, or onward sharing rights**.

### Learning objectives

Learners can:

1. Distinguish **masking, redaction, pseudonymization, encryption/decryption, reveal, unmasking, and export**.
2. Identify cases where **no reveal is needed** by using flags, reference codes, or reduced-granularity values.
3. Design reveal permissions around **actor, tenant, object, field, purpose, ticket, sensitivity tier, recipient, and duration**.
4. Distinguish **request, approval, grant, enforcement, use, audit, and revocation**.
5. Apply **separation of duties, dual control, step-up authentication, just-in-time access**, and emergency exceptions when appropriate.
6. Prevent **IDOR/BOLA, confused deputy, stale approvals, over-reveal, mass enumeration, and leakage via UI/logs/caches/APIs**.
7. Build policy flows, Java/Spring Boot examples, SQL, and tests for approved reveals.
8. Connect reveals with **decrypt permissions, retention/deletion, recipients, backups, data maps, and test data**.

## 2. Masking, redaction, and reveal: distinctions to make before designing

| Mechanism | Meaning | Can the original be revealed? | Example |
|---|---|---|---|
| **Presentation masking** | Obscures values in UI/responses while original remains in a protected store. | **Conditionally**, if source remains and actor is authorized. | Phone displays `******1234`; backend holds phone in governed store. |
| **Dynamic data masking** | System returns masked versions per role/context at DB/API. | Only if policy and source permit full access; never merely because a reveal button exists. | Viewer sees email as `m***@example.test`. |
| **Static masking** | Transforms data into a masked dataset, typically for lower environments. | Unlikely; masked dataset may lack originals. | Test dataset contains fake emails. |
| **True redaction** | Removes content from a release/document/output, ideally **unrecoverable from the released artifact**. | **Not from the redacted release** if content was truly stripped; requires requesting access to a **separate still-valid original source**. | PDF with sensitive text and hidden layers truly stripped. |
| **Encryption** | Protects data with keys; ciphertext can be decrypted given key and permission. | Decryptable when key and rights are valid, yet **decrypt ≠ reveal approval**. | Field AEAD with KMS-managed DEKs. |
| **Pseudonymization/tokenization** | Replaces identifiers with codes or mappings. | Reversible if authorized mapping/key exists. | `customer_ref` instead of phone number. |
| **True anonymization** | Eliminates identifiability per applicable assessment. | No "identity reveal" exists from truly anonymized outputs. | Aggregation sufficient to prevent identification in context. |
| **Export/download** | Creates a copy that can leave the control boundary. | A **separate action** needing approval by recipient/purpose/fields. | CSV containing fully unmasked phones. |

### A common point of confusion

When a PDF is **safely redacted** for publication, staff must not "click an unredact button" on the published file to recover text. If the enterprise retains the **original document** in a legal store with separate permissions and retention, valid needs must be handled as **controlled access to the original source**, not recovering data from the redacted release.

Conversely, with **presentation masking**, the original legitimately exists. Reveal is essentially a **privileged read of the original value**, and must be controlled like any other sensitive data access.

### Never treat partial masking as "absolute safety"

Even `****1234`, last 4 digits, email initials, postal codes, or shortened addresses can assist identity linkage when combined with other sources. Appropriate masking depends on **purpose, record count, audience, and inference potential**. Never default one mask across all data types.

## 3. What problem does approved reveal solve?

A pragmatic data policy balances:

- **Limiting exposure:** most tasks need only statuses, contact-present flags, province codes, or a few characters for confirmation.
- **Legitimate tasks:** certain coordination, support, troubleshooting, or request-handling tasks genuinely require full values.
- **Accountability:** knowing who requested, who approved, which field was viewed, in what context, and whether anything was forwarded.
- **Finiteness:** permissions must terminate automatically when tickets close, assignments change, purposes expire, or grant durations end.

A **common flawed design** is giving an entire department a permanent `FULL_CUSTOMER_VIEW` role just because a ticket occasionally needs a phone number. An approved reveal button, if backend-enforced and tightly scoped, curbs broad bulk access.

Still, human approval is **not mandatory every single time**. For frequent, relationship-bounded, tightly permissioned flows, policy may allow **just-in-time policy reveal without human approval per request**, while still enforcing authorization, MFA/step-up when needed, audits, scope, and expiration. Control strength comes from **risk assessment**, not a static list of roles.

## 4. Defining boundaries: viewing, processing, and sharing needs

| Action | What might the user need? | Corresponding permission/approval |
|---|---|---|
| **View masked** | See masked number or contact-present flag. | Permission to view minimal record details. |
| **Reveal one field** | View full phone for one exact shipment. | Field/record/purpose permission plus approval if policy requires. |
| **Reveal multiple fields** | View phone and address for a special case. | Grant enumerating each field; higher risk than one field. |
| **Perform action without reveal** | Call recipient via gateway or send reminder. | Service processes plaintext internally; actor sees only operation status. |
| **Copy to clipboard** | Copy full value. | Separate egress action; restrict and audit when appropriate. |
| **Print/screenshot/export** | Create hard-to-recall copies. | Separate permission and controls; UI cannot stop external device photos. |
| **Bulk reveal** | View hundreds/thousands of records. | Separate permission with impact review and quantity/recipient caps. |
| **Decrypt at KMS** | Workload uses key to process field. | Service cryptographic permission; **does not grant actor view rights**. |
| **Access original redacted source** | Request unredacted original. | Separate source-asset access, purpose, retention, and approval. |

**Do not conflate "reveal to operator" with "send to partner."** A carrier may receive delivery addresses for assigned shipments under a contract; that does not grant all staff UI address views or full CSV downloads.

### Example of reducing reveal demand

If Support only needs to know **whether a customer has an email on file**, instead of requesting full email reveal, the server can return `contact_email_present=true` from controlled data. If partial verification is needed, an appropriate masked value may suffice. Full reveal makes sense only when **complete content is genuinely required**, not for casual checking.

## 5. Evaluating data and sensitivity tiers before allowing reveal

For an illustrative taxonomy of **Public, Internal, Confidential, Restricted**, workflows can tier controls:

| Label | When to reveal? | Controls to consider |
|---|---|---|
| **Public** | Data published under an approved release usually needs no separate reveal. | Verify it is the **approved public version**, not an unclassified internal record. |
| **Internal** | When actors need extra internal details for work. | Object/role permissions, purpose, and proper channel; human approval may not be needed per field. |
| **Confidential** | Fields like phone, address, authorized case details for specific needs. | Default masking, narrow scope, risk-based approval/JIT, step-up, audit, and time limits. |
| **Restricted** | Only in very narrow workflows if policy permits; many secret types should never be revealed to users. | Default deny, enhanced approvals, split functions/keys, no export, reviews, and incident controls when needed. |
| **Unknown / unlabeled** | Insufficient basis to unlock full values automatically. | Keep under interim protection, classify/owner review; never treat unlabeled as `Public`. |

**Labels do not grant permissions.** Two `Confidential` records can have different owners, purposes, and recipients. Approval for **Case A** never authorizes revealing **Case B** simply because both share a label.

### Cumulative impact

Viewing one phone carries less risk than exporting 50,000 phones, even though all carry the `Confidential` label. Policies must assess **record counts, reveal frequency, data-join potential, affected populations, and disclosure impact**. Single-request caps can be bypassed by many small requests; monitor **cumulative totals per actor/workflow/tenant**.

## 6. Defining an evaluable reveal request

A request must capture **enough context to decide**, without collecting extra sensitive content inside justification or ticket fields unnecessarily.

| Attribute | Role | Trusted source/condition |
|---|---|---|
| **`request_ref`** | Stable ID preventing duplicates. | Backend-generated. |
| **`requester_ref`** | Requesting party. | Verified identity, never from body assertions. |
| **`tenant_ref`** | Data tenant scope. | Server-resolved from record and membership. |
| **`asset_ref`, `record_ref`** | Target asset and object. | Asset registry, row authorization. |
| **`field_ids`** | Fields requested for reveal. | Fields within approved schema and contract. |
| **`purpose_ref`** | Specific business purpose. | Purpose/workflow registry, not free-form user strings. |
| **`case_ref` / `assignment_ref`** | Active link to ticket/job. | Authoritative case/assignment system. |
| **`action`** | View full, perform action, export, etc. | Action registry, no `allow_all` flag. |
| **`justification_code`** | Reason from approved catalog. | Rule/approval workflow. |
| **`requested_duration`** | Desired access window. | Capped by policy; actual grant may be shorter. |
| **`recipient`/`channel`** | Where plaintext displays/transfers. | Recipient registry and egress policy. |
| **`risk`/`label snapshot`** | Request-time metadata for evaluation. | Trusted registry; must recheck at use time. |
| **`expiry`** | When grant automatically lapses. | Server-issued, never client-extended. |

### Illustrative request

~~~json
{
  "asset_ref": "delivery-contact",
  "record_ref": "shipment-demo-042",
  "field_ids": ["recipient_phone"],
  "purpose_ref": "resolve_assigned_delivery_ticket",
  "case_ref": "ticket-demo-017",
  "action": "VIEW_FULL_ON_SCREEN",
  "justification_code": "verify_delivery_contact",
  "requested_duration_seconds": 300
}
~~~

**All data above is fake.** The backend must never trust that because a request carries `purpose_ref` or `case_ref`, the caller is genuinely assigned. It must look up trusted sources and verify permissions independently. Reject field wildcards or client-supplied tenants in the body.

### Justifications should not duplicate raw data

Instead of "I need to see 09... of customer ... at address ...", use **`reason_code` + `ticket_ref` + minimal explanation**. If detailed investigative notes are needed, store them in an **authorized case system** under its retention rather than copying them into reveal request tables.

## 7. Reveal decisions must combine multiple permission layers

Systems can combine RBAC, ABAC, ReBAC, and purpose-based constraints:

~~~text
ALLOW_REVEAL if and only if:
    requester_is_authenticated
    AND current_workload_is_trusted
    AND action_is_allowed_for_requester_and_channel
    AND subject_record_belongs_to_authorized_tenant
    AND requester_has_current_record_relation
    AND requested_fields_are_approved_for_purpose
    AND purpose_and_processing_conditions_are_current
    AND classification_and_risk_policy_allow_the_action
    AND approval_requirement_is_satisfied_for_exact_scope
    AND approval_is_active_not_revoked_not_consumed
    AND required_step_up_authentication_is_fresh
    AND underlying_data_is_still_valid_to_access
    AND key_decrypt_permission_is_valid_where_needed
    AND no_hard_prohibition_applies
OTHERWISE:
    DENY_OR_HOLD_WITHOUT_PLAINTEXT
~~~

**Approval and authorization must intersect.** An approver can endorse a ticket need, yet cannot turn an out-of-tenant requester into an authorized user. Likewise, a support role may handle tickets yet policy still requires separate approval before revealing **full address**.

### RBAC, ABAC, and ReBAC

| Mechanism | Example | What it does NOT solve alone |
|---|---|---|
| **RBAC** | `SUPPORT_AGENT` can submit reveal requests. | Does not know which ticket the agent handles. |
| **ABAC** | Field `Confidential`, actor in tenant A, request during work hours. | Does not prove record relationship or valid approval. |
| **ReBAC** | Agent assigned to ticket linked to matching shipment. | Does not grant every field on the shipment. |
| **Approval policy** | Reviewer approves phone for 5 minutes on ticket X. | Does not replace KMS IAM, object policies, or recipient permissions. |
| **KMS IAM** | Service may unwrap tenant A's DEK. | Does not know whether the agent may see shipment X's phone. |

## 8. Lifecycle: request, approve, grant, reveal, revoke

Avoid storing **`approved=true`** inside customer records, as a persistent flag can accidentally unlock data long-term. Model **requests/approvals/grants** as dedicated business assets with lifecycles, scopes, and retention.

~~~mermaid
stateDiagram-v2
    [*] --> NotRequested
    NotRequested --> Requested: requester_submits_scoped_need
    Requested --> Rejected: unauthorized_or_review_denied
    Requested --> PendingApproval: human_review_required
    Requested --> Approved: policy_allows_auto_approval
    PendingApproval --> Approved: independent_approval
    PendingApproval --> Rejected: declined_or_timed_out
    Approved --> ActiveGrant: scope_version_and_step_up_verified
    ActiveGrant --> Revealed: one_scoped_use_succeeds
    Revealed --> ActiveGrant: more_uses_allowed_within_limits
    ActiveGrant --> Consumed: single_use_limit_reached
    ActiveGrant --> Expired: time_limit_reached
    ActiveGrant --> Revoked: assignment_or_policy_changed
    ActiveGrant --> Suspended: incident_or_risk_change
    Suspended --> Revoked: not_reauthorized
    Suspended --> ActiveGrant: approved_revalidation
    Consumed --> [*]
    Expired --> [*]
    Revoked --> [*]
    Rejected --> [*]
~~~

This is a **logical model**, not an assumption every system persists every state as a row. Mandatory rule: **no state permits skipping active-condition checks**.

### Approval vs. grant

- **Approval:** an authorized person/mechanism confirming a need/scope may proceed.
- **Grant:** a conditional execution right carrying ID, actor, field set, TTL, usage limit, and current status.
- **Use/reveal event:** a single instance where the grant displays/delivers unlocked data.
- **Revocation:** blocks new uses and addresses active sessions/cached content within control scope.

If an approval was granted while a ticket was open yet by use time the ticket closed, the grant must **no longer be eligible**. Never rely solely on expiration timestamps.

## 9. When is human approval needed vs. policy-based approval?

Not every data view needs a manager clicking Approve, yet neither should every matching role auto-approve. Apply **risk-based approval**:

| Case | Illustrative control direction |
|---|---|
| Staff views masked phone for assigned ticket. | Object authorization alone may suffice; no reveal needed. |
| Staff reveals one phone to resolve failed delivery. | Policy-based approval/JIT + step-up, narrow field/record, and audit. |
| Revealing full address with sensitive details or anomalies. | Independent human approval when risk level requires. |
| Revealing multiple fields across many people. | Stronger risk review/authority, quotas, monitoring, and possibly separate bulk export workflow. |
| Break-glass during incidents affecting users. | Principled pre-approved emergency workflow, short grant, monitoring, and post-use review. |
| Requesting reveal of properly deleted data. | **Never approve restoration merely to reveal**; evaluate lifecycle and permissions against valid remaining sources. |

**No 5-minute or 15-minute timeout fits every organization.** Thresholds depend on sensitivity, workflow traits, consequences, revocability, and operators' ability to complete tasks. Too short invites photographing/jotting down data; too long widens exposure. Test and tune with owners.

## 10. Separation of duties and independent approval

**Segregation/Separation of Duties (SoD)** stops one person from both requesting and self-approving high-risk reveals when policy mandates independent review.

### Conditions for approvers

1. Holds **approval authority** for the exact asset/field/risk tier; not every manager can approve all data.
2. **Is not the requester** for categories banning self-approval.
3. Free of policy-defined conflicts of interest; special data types may require cross-tenant/team reviewers.
4. Sees **metadata sufficient to decide** without necessarily seeing plaintext prior to approval.
5. Cannot unilaterally expand scope/duration/recipient beyond the request if disallowed; scope changes need a new decision.
6. Decisions record **`approver_ref`, timestamp, `policy_version`, reason, expiry, and grant scope**.
7. Fallback path exists when reviewers are unavailable; never open wildcard access to bypass workflows.

### Approval does not equal viewing

An approver can judge a request from **`record_ref`, `field_id`, and reason** without decrypting the field. Never grant automatic reveal permission simply for being an approver. **Approving grants** and **viewing plaintext** are two separate rights.

### Bounded dual control

Very high-impact cases may require **two independent approvers** or a domain reviewer. That does not mean every phone number needs two signatures; apply when **risk and policy** truly require it. Verify independence by real identity, not merely two accounts controlled by one person.

## 11. Step-up authentication and session-bound grants

A session logged in hours earlier may suffice for viewing status yet **be insufficient to reveal `Restricted` fields**. Step-up can demand re-authentication or an additional factor based on risk.

### Factors to consider

- **Authentication freshness:** whether the step-up event falls within the approved window.
- **Assurance level:** suitable methods, avoiding treating easily hijacked channels as sufficient for all risks.
- **Device/session binding:** can a grant be redeemed on another session or untrusted device?
- **Action binding:** step-up scopes to a specific **record/field/action**, not unlocking the whole account.
- **Expiry/revocation:** logout, ticket reassignment, or grant expiry must block further use.

### Never store authentication secrets in approvals

Approval records should log only appropriate **assurance evidence metadata** like step-up timestamp and IdP-verified evidence type—**never passwords, OTPs, or raw tokens**. If fresh step-up is required, the backend must verify via trusted sources, never trusting a client-sent **`mfa_passed=true`** flag.

## 12. JIT reveal and single-use grants

**Just-in-time (JIT)** grants access near the moment of need and terminates upon completion. **Single-use reveal** restricts a grant to one use, cutting risks from page refreshes or long-lived token reuse.

### Grant attributes

~~~text
grant_ref: reveal-grant-demo-091
requester_ref: support-agent-demo-07
tenant_ref: tenant-demo-A
record_ref: shipment-demo-042
field_ids: [recipient_phone]
action: VIEW_FULL_ON_SCREEN
purpose_ref: resolve_assigned_delivery_ticket
case_ref: ticket-demo-017
approved_scope_version: 12
max_uses: 1
expires_at: short_server_defined_deadline
session_binding_ref: approved_current_session
status: ACTIVE
~~~

**Tokens/`grant_ref` must not contain plaintext.** If using signed tokens instead of stateful grants, solve **revocation, one-time consumption, races, expiry, actor/session binding, key rotation, and replay**; a valid signature does not prove an assignment remains active.

### Single-use alone cannot block screenshots

Single-use prevents the backend from re-serving data if enforced properly, **yet cannot erase what a viewer already saw**. After reveal, browsers can hold plaintext in DOM, accessibility tree, state, clipboard, extensions, or captures. UI must limit exposure and guide users without promising total prevention of external device photography.

### Race condition when two tabs redeem the same grant

If **`max_uses=1`**, two concurrent requests can both pass a check that reads remaining uses then updates later. Use an **atomic claim/consume** in trusted storage with proper idempotency; never rely on a frontend variable to decide whether a grant was spent.

## 13. Approvals can invalidate before expiry: TOCTOU

**Time-of-check to time-of-use (TOCTOU)** occurs when approval conditions held at request time yet shifted prior to reveal.

### Scenario

~~~text
09:00 - Support agent A is assigned ticket X.
09:01 - Approver approves revealing recipient_phone for ticket X.
09:02 - Ticket X reassigns to agent B.
09:03 - Agent A clicks Reveal while grant is still unexpired.
~~~

**Never `ALLOW` solely because the approval has not expired.** The backend must verify **current assignment/case state** before reading/decrypting fields. Once reassigned, the grant must be **revoked/invalidated** or re-evaluated; old approvals do not transfer rights or linger for departed assignees.

### Changes requiring revalidation

| Change | Behavior to evaluate |
|---|---|
| Ticket closed/reassigned. | Terminate related grants or reauthorize under new link. |
| Record changed tenant/owner or version. | Never use old-version scopes to open new versions. |
| Field escalated in sensitivity label. | Enforce new policy; may need higher approval. |
| Purpose ended. | Halt reveals for ended purposes. |
| KMS key/grant revoked. | Never bypass via fallback keys or unapproved cached DEKs. |
| Original document deleted or past retention. | Never restore from old copies solely to honor a grant. |
| Reviewer lost authority or approval under investigation. | Re-evaluate per policy; never trust persistent `approved` flags. |
| Recipient/channel changed. | Check new egress permissions; screen-view approval does not permit export. |

### Grant scopes should be immutable

Bind **requester, tenant, `record_ref`, `field_ids`, purpose, action, recipient/channel, max uses, expiry, and asset/policy version** at grant issuance. Expanding from phone to address or from UI reveal to CSV export requires a **new request/approval**, never mutating an active grant.

## 14. End-to-end architecture: request, PDP, approval, PEP, and source data

Sound designs separate **Policy Decision Point (PDP)** and **Policy Enforcement Point (PEP)**:

- **PDP** computes permissions from actor, purpose, field, ticket, approval state, classification, time, and risk.
- **Approval workflow** captures human reviewer decisions when policy demands it; it **does not replace the PDP**.
- **PEP** blocks/permits at APIs or business logic before **loading/decrypting or returning original values**.
- **Data gateway** reads **only approved fields** of authorized records, calling KMS when ciphertexts are stored.
- **Response/egress gate** emits full/masked values per action, enforcing caches and recipient rights.
- **Audit** logs decisions/uses with minimal metadata, never storing plaintext to prove reveal occurred.

~~~mermaid
flowchart TD
    U["Authenticated actor"] --> R["Request reveal: record, fields, purpose"]
    R --> P["PDP: tenant, relation, label, purpose, risk"]
    P --> D{"Independent approval needed?"}
    D -- "No: policy-based JIT" --> G["Issue scoped grant"]
    D -- "Yes" --> A["Approval task: minimal metadata"]
    A --> V{"Valid approver & agrees?"}
    V -- "No" --> X["Deny / no plaintext"]
    V -- "Yes" --> G
    G --> S["Step-up/session + TTL + usage limit"]
    S --> E["PEP revalidate current scope"]
    E --> Q{"Permission still valid?"}
    Q -- "No" --> X
    Q -- "Yes" --> C["Atomic claim of grant"]
    C --> F["Field-limited source read"]
    F --> K["KMS/AEAD decrypt if needed"]
    K --> O["Minimal full-value response/action"]
    O --> Z["Bounded UI reveal & no-store"]
    X -. "Reason code" .-> L[("Audit events")]
    C -. "Use metadata" .-> L
    O -. "Action outcome" .-> L
~~~

**The diagram is a logical model:** pick transaction boundaries and error handling suited to your platform. **Atomic claim** stops multiple tabs from reusing one grant; if decrypt or network fails post-claim, define **error states, idempotency, and authorized re-request/retry mechanisms** rather than infinitely reissuing grants. If users ask to **perform an action** instead of viewing full values, the output branch should return an **operation receipt**, not raw fields.

### Never let the frontend decide permissions

The Reveal button may hide when the UI knows policy, yet authoritative enforcement sits in **APIs, workers, and data gateways**. Users can edit DOM, call APIs directly, alter request JSON, or run outdated clients. Clients must never send an `approved=true` flag trusted by the backend.

## 15. Database design for grants and approvals

Reveal-governance tables store minimal metadata:

| Table/object | Necessary fields | Do NOT store |
|---|---|---|
| **`reveal_requests`** | `request_ref`, `requester_ref`, tenant/asset/record ref, field set, purpose/case, action, requested duration, policy version, state. | Original phone/address or full customer profiles. |
| **`reveal_approvals`** | `request_ref`, `approver_ref`, decision, approved scope/duration, approval time, reason code, review metadata. | Raw data screenshots pre-approval. |
| **`reveal_grants`** | `grant_ref`, immutable scope hash/ref, actor/session binding, expiry, max uses, uses, status, version. | Raw plaintext, DEK/KEK, key access tokens. |
| **`reveal_use_events`** | `grant_ref`, field ID, record ref, actor/workload, decision/result, timestamp, correlation. | Full field values or serialized responses. |
| **`field`/`asset registry`** | Field policy, classification, purpose, key mapping, retention schedule ref. | User secrets merely to build policies. |

**Separate tables for every item are not mandatory** if another schema fits. However, decision, approval, usage, and revocation events must stay **distinguishable**, especially during incident investigations or auditing unspent grants.

### Illustrative SQL: schema with scope and usage limits

~~~sql
-- Near PostgreSQL syntax; adjust for actual DBMS and
-- field-list storage design.
CREATE TABLE reveal_grants (
    grant_ref VARCHAR(80) PRIMARY KEY,
    request_ref VARCHAR(80) NOT NULL,
    requester_ref VARCHAR(80) NOT NULL,
    tenant_ref VARCHAR(80) NOT NULL,
    asset_ref VARCHAR(80) NOT NULL,
    record_ref VARCHAR(80) NOT NULL,
    field_scope_hash VARCHAR(128) NOT NULL,
    purpose_ref VARCHAR(120) NOT NULL,
    action_ref VARCHAR(80) NOT NULL,
    session_binding_ref VARCHAR(120) NOT NULL,
    asset_version BIGINT NOT NULL,
    policy_version INTEGER NOT NULL,
    max_uses INTEGER NOT NULL CHECK (max_uses > 0),
    uses INTEGER NOT NULL DEFAULT 0 CHECK (uses >= 0),
    expires_at TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL,
    grant_version BIGINT NOT NULL DEFAULT 1,
    CHECK (uses <= max_uses),
    CHECK (status IN (
      'ACTIVE', 'CLAIMED', 'CONSUMED',
      'REVOKED', 'EXPIRED', 'SUSPENDED'
    ))
);
~~~

In practice, **`field_scope_hash`** must reference a persisted, permission-checked **immutable field allowlist**; a hash alone cannot tell which fields were granted. **`session_binding_ref`** must never be the raw session token or cookie. **`TIMESTAMP`** and timezones must be explicit, e.g., `TIMESTAMP WITH TIME ZONE` or consistent DB-wide UTC.

### Atomic claim for a single-use grant

~~~sql
-- Atomic claim example for single-use reveal,
-- executed ONLY AFTER app reauthorizes actor, record, purpose, and field.
UPDATE reveal_grants
SET status = 'CLAIMED',
    uses = uses + 1,
    grant_version = grant_version + 1
WHERE grant_ref = :approved_grant_ref
  AND requester_ref = :verified_requester_ref
  AND tenant_ref = :authorized_tenant_ref
  AND record_ref = :authorized_record_ref
  AND session_binding_ref = :current_session_binding_ref
  AND asset_version = :current_asset_version
  AND action_ref = 'VIEW_FULL_ON_SCREEN'
  AND status = 'ACTIVE'
  AND uses = 0
  AND max_uses = 1
  AND expires_at > :trusted_now;
~~~

If **affected rows = 1**, the grant is claimed in the DB. If **0**, never assume "already succeeded": it may be expired, revoked, wrong actor, stale asset version, or concurrent race. The backend **must not return plaintext** if claim fails. Strong designs also bind **current policy, field allowlist, case/assignment, approval status, and recipient** at the PEP, and handle data changes post-claim.

### Consume and errors do not share a single distributed transaction

DB claims and KMS decrypts rarely sit inside one distributed transaction. Post-claim:

- **Decrypt + response succeeds**: log minimal outcome, transition to `CONSUMED` under single-use policy.
- **KMS/DB source fails**: log `FAILED`/`CONSUMED_WITH_ERROR` or equivalent; disallow arbitrary replays.
- **Client drops after server sent plaintext**: cannot prove client did not read; never automatically re-send raw on client retry.
- **Multi-use grants**: cap uses via atomic updates and revalidate on **every use**.

Never hold DB transactions open waiting for human reviewers or external endpoints. Design transactions, claim tokens, and retries explicitly to avoid **double reveals** and lost audit records.

## 16. Spring Boot: separating request, approval, and reveal execution

A Java/Spring implementation must avoid controllers **accepting `keyRef` from clients and calling decrypt**. Structure as:

~~~text
RevealRequestController
    -> RevealRequestService: identity, case, field, purpose checks
    -> RevealApprovalWorkflow: independent approval if required
    -> RevealGrantRegistry: short-lived scoped grant

RevealUseController
    -> RevealPolicyEngine: current actor/tenant/record/field/purpose
    -> RevealGrantRegistry: atomic claim
    -> ProtectedFieldRepository: field-limited encrypted projection
    -> AuthorizedDecryptGateway: KMS/AEAD under workload key policy
    -> RevealResponse: one approved field only, Cache-Control no-store
    -> SecurityAudit: metadata only
~~~

### 16.1. Minimal DTOs

~~~java
package com.example.privacy.reveal;

import java.util.Set;

public record RevealRequestDto(
    String recordRef,
    Set<String> fieldIds,
    String purposeRef,
    String caseRef,
    String actionRef
) {}

public record RevealResultDto(
    String fieldId,
    String fullValue,
    String correlationRef
) {}
~~~

`RevealResultDto` intentionally carries plaintext because the sample action is `VIEW_FULL_ON_SCREEN`; never pass this type to logs, queues, domain events, caches, exports, or serializers on other endpoints. Real APIs must enforce **length validation, field allowlists, and trusted tenant/asset mappings**, never interpolating arbitrary strings into SQL/lookups.

### 16.2. Service checking permissions before decrypt

~~~java
package com.example.privacy.reveal;

import org.springframework.stereotype.Service;

@Service
public class ApprovedRevealService {

    private final RevealPolicyEngine policy;
    private final RevealGrantRegistry grants;
    private final ProtectedFieldRepository fields;
    private final AuthorizedDecryptGateway decryptGateway;
    private final RevealAudit audit;

    public ApprovedRevealService(
        RevealPolicyEngine policy,
        RevealGrantRegistry grants,
        ProtectedFieldRepository fields,
        AuthorizedDecryptGateway decryptGateway,
        RevealAudit audit
    ) {
        this.policy = policy;
        this.grants = grants;
        this.fields = fields;
        this.decryptGateway = decryptGateway;
        this.audit = audit;
    }

    public RevealResultDto revealSingleField(
        TrustedActor actor,
        String grantRef
    ) {
        // Read granted scope; never let caller pick arbitrary tenant/field/key.
        ScopedRevealGrant grant = grants.load(grantRef)
            .orElseThrow(RevealNotAvailableException::new);

        // Current actor + session + object + purpose + field + approval.
        ApprovedRevealScope scope = policy.requireCurrentPermission(
            actor, grant, "VIEW_FULL_ON_SCREEN"
        );

        // Claim succeeds once, checking expiry/version in storage.
        if (!grants.claimAtomically(scope)) {
            throw new RevealNotAvailableException();
        }

        try {
            ProtectedFieldEnvelope field = fields.findApprovedEnvelope(
                scope.tenantRef(),
                scope.recordRef(),
                scope.assetVersion(),
                scope.singleFieldId()
            ).orElseThrow(RevealNotAvailableException::new);

            // Revalidate at sensitive use boundary if required by policy.
            policy.requireStillCurrent(scope);

            // Gateway selects trusted key mapping and verifies AEAD context.
            String plaintext = decryptGateway.decryptApprovedField(
                scope, field
            );

            audit.recordSafeOutcome(scope, "REVEAL_SUCCEEDED");
            return new RevealResultDto(
                scope.singleFieldId(),
                plaintext,
                scope.correlationRef()
            );
        } catch (RuntimeException failure) {
            audit.recordSafeOutcome(scope, "REVEAL_FAILED");
            throw failure;
        } finally {
            grants.finalizeClaimForSingleUse(scope);
        }
    }
}
~~~

**This is architectural illustration code, not standalone compilable**: `TrustedActor`, `ScopedRevealGrant`, `ApprovedRevealScope`, `RevealPolicyEngine`, `RevealGrantRegistry`, `ProtectedFieldRepository`, `ProtectedFieldEnvelope`, `AuthorizedDecryptGateway`, `RevealAudit`, and `RevealNotAvailableException` are hypothetical abstractions. Real systems need explicit transaction/atomic claim logic, per-field permissions, allowed key scopes, idempotency, error handling, and zero plaintext in exceptions. In production, `catch` should handle checked/other exceptions under approved mechanisms without logging raw values or turning lost-permission errors into continuation.

**Technical limitation:** Revalidating between read and decrypt shrinks the TOCTOU window yet **does not guarantee atomicity across KMS, database, and client**; use versions, event invalidation, and consistent policies. `finally` may mark the claim finished even on network/client failures; that is conservative single-use behavior, not automatic from frameworks. Define valid grant re-issuance workflows when tasks fail.

### 16.3. Controller returning non-cacheable responses

~~~java
package com.example.privacy.reveal;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class RevealUseControllerExample {

    private final ApprovedRevealFacade facade;

    public RevealUseControllerExample(ApprovedRevealFacade facade) {
        this.facade = facade;
    }

    @PostMapping("/api/reveal-grants/{grantRef}/use")
    public ResponseEntity<RevealResultDto> use(
        @PathVariable String grantRef
    ) {
        RevealResultDto result =
            facade.revealWithAuthenticatedCurrentActor(grantRef);

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .header(HttpHeaders.PRAGMA, "no-cache")
            .body(result);
    }
}
~~~

`ApprovedRevealFacade` is a hypothetical abstraction that must pull actor/session from authenticated context rather than request bodies; routes, controllers, and services require **authentication, session-appropriate CSRF protections, method authorization, and throttling**. `Cache-Control: no-store` instructs compliant caches not to store responses; it **does not remove copies inside browser extensions, screenshots, debuggers, or viewer devices**, nor replace disabling body logging at proxies/APM.

### 16.4. Never use reveal errors to "debug data"

~~~java
// DO NOT:
// log.error("Could not reveal phone {}", plaintext);
// throw new RuntimeException("Invalid address " + fullAddress);

// BETTER:
// audit.record(reasonCode, grantRef, recordRef, fieldId, outcome);
// response.status = "REVEAL_NOT_AVAILABLE";
~~~

**Exception logs, SQL tracing, and HTTP body capture** must also be checked. Never assume controller logger hygiene covers frameworks/proxies in other layers.

## 17. SQL projection: never load entire profiles just to mask afterward

An anti-pattern is `SELECT *` on the entire customer record, decrypting everything, and returning only one approved field. That widens plaintext exposure in memory, query results, ORM snapshots, and possibly caches. For single-field reveals, queries should fetch **only the encrypted envelope of the exact field**.

### Query constrained by tenant/record/case

~~~sql
-- Illustrative table; column names/types depend on real schema.
-- Identity and tenant come from server, not client assertions.
SELECT
    s.tenant_ref,
    s.shipment_ref,
    s.asset_version,
    c.phone_ciphertext,
    c.phone_nonce,
    c.phone_tag,
    c.phone_key_ref,
    c.phone_wrapped_dek_ref,
    c.phone_format_version
FROM shipments AS s
JOIN delivery_contacts_encrypted AS c
  ON c.tenant_ref = s.tenant_ref
 AND c.shipment_ref = s.shipment_ref
JOIN support_cases AS t
  ON t.tenant_ref = s.tenant_ref
 AND t.shipment_ref = s.shipment_ref
WHERE s.tenant_ref = :authorized_tenant
  AND s.shipment_ref = :approved_shipment
  AND s.asset_version = :approved_asset_version
  AND t.case_ref = :approved_case
  AND t.current_assignee_ref = :authenticated_actor
  AND t.status = 'OPEN';
~~~

This SQL **is insufficient alone**: also check active grants, field allowlists, purpose policies, step-up, KMS IAM, and egress. It illustrates fetching source data **only after constraining active relationships and tenant**, rather than handing whole tables to Java code.

### Checking field scope

Never build column names from untrusted requests like `"SELECT " + requestedField`. Use an **allowlist mapping** from policy-approved field IDs to explicit queries/DTOs, parameterize predicates, and ban identifier injection. A grant for `recipient_phone` must never permit querying `support_note_ciphertext` merely because both live in the same table.

### When only masked viewing is needed

The **view masked** path can use **server-generated masked projections per policy**, yet never let public APIs return `phone_ciphertext + wrapped DEK` simply because it is not plaintext. Ciphertext and metadata remain sensitive and could aid decryption-path exploits if another flaw exists.

## 18. Decrypt permissions and reveal approvals are two independent layers

Systems may encrypt fields via **AES-GCM** and **envelope encryption**: DEKs encrypt data, KEKs reside in KMS. On reveal, the backend typically needs **KMS Decrypt/Unwrap permission** to use keys plus a **business reveal grant**.

### Comparing permissions

| Question | Who decides? |
|---|---|
| Can the service call KMS Decrypt on key X? | KMS/IAM/key policy. |
| May the requester view field Y of record Z? | Application policy / PDP. |
| Does reveal need reviewer approval? | Risk-based approval workflow. |
| Are grant TTL, uses, and assignment still valid? | Grant registry + current business sources. |
| Does ciphertext match tenant/field/version? | Key registry and AEAD/AAD authentication. |
| Which browser/recipient gets the response? | Output/egress policy and PEP. |
| May results be copied/exported? | Separate permissions for clipboard, export, or sharing. |

### AAD is not approval

**Additional Authenticated Data (AAD)** binds ciphertexts to **`tenant_ref`, `record_ref`, `field_id`, `format_version`**. Decrypting under a mismatched context must fail the AEAD tag. Yet **AAD does not prove the actor is authorized**. Likewise, caller-supplied KMS encryption context does not prove the caller belongs to that tenant; rely on trusted sources.

### Never build a "decrypt oracle"

**Dangerous:** API accepts **ciphertext, `key_ref`, `approved=true`** from clients and uses backend KMS privileges to return plaintext. That is a **confused deputy**: a high-privilege service obeys a low-privilege caller. **Right direction:** API receives business request **`record_ref` + approved action**, backend resolves tenant/field/key via registries, verifies permissions, and executes solely the permitted action.

### When returning plaintext is unnecessary

If staff need to **confirm a recipient was contacted**, the service can decrypt the phone internally to dial via an approved channel and return `CONTACT_ATTEMPTED` instead of revealing the full number. This **minimization** step should take priority before adding reveal rights.

## 19. Safe UI/UX during on-screen reveal

Approved reveal is not only a backend policy. Interfaces must avoid creating an illusion of **having recalled data** while plaintext lingers in multiple places.

### Before reveal

- Display **masked values or field labels**, never embedding raw values in HTML hidden by CSS.
- Explain **purpose, fields, scope, and duration** being requested.
- If step-up is needed, verify via trusted identity flows, never a client toggle.
- During human approval, display only Pending/Approved/Rejected without **preloading plaintext**.

### During reveal session

- Display **only granted fields**, never the full customer card.
- Enforce **display session limits** and proactively close on navigation/timeout/assignment change.
- Consider **metadata watermarks** like user/session on high-risk screens; watermarks deter/trace leaks yet **never stop photography**.
- Restrict **copy/print/export** under independent permissions; never promise absolute blocking of clipboards or cameras.
- Keep plaintext out of **URLs, titles, browser history, analytics events, error messages, `localStorage`/`sessionStorage`, and service worker caches**.
- During screen sharing or remote support, evaluate third-party screen visibility risks; enforce pre-share masking procedures if appropriate.

### After reveal

- Replace full values with masked text, clear state/DOM within **app-controlled scope**, and avoid keeping data in long-lived state managers.
- Never treat **DOM clearing** as erasing copies from memory, photos, clipboards, or devices.
- Expired grants must **never yield fresh full responses**, even on page reload or direct API calls.
- Log usage outcomes and detect anomalous access.

### Never use CSS to mask source values

~~~html
<!-- UNSAFE: raw value remains in DOM -->
<span class="masked">0900000000</span>

<!-- BETTER: server returns only masked value on default endpoint -->
<span>******0000</span>
~~~

This HTML illustrates an **anti-pattern**—not a claim that this masked suffix is safe for every dataset. Users can inspect DOM, accessibility trees, network responses, or browser extensions; visual CSS masking never protects raw values already sent to the client.

## 20. Audit, observability, and limiting evidence data

**A reveal action** can be a sensitive event. Without audits, overuse is invisible; if audits store full values, they create a **second raw data store** defeating masking.

### Proposed event metadata

~~~json
{
  "event_ref": "reveal-use-demo-102",
  "occurred_at": "2026-11-30T10:10:00Z",
  "request_ref": "reveal-request-demo-011",
  "grant_ref": "reveal-grant-demo-091",
  "actor_ref": "support-agent-demo-07",
  "workload_ref": "support-api-prod",
  "approver_ref": "support-supervisor-demo-03",
  "tenant_scope_ref": "tenant-demo-A",
  "asset_ref": "delivery-contact",
  "record_ref": "shipment-demo-042",
  "field_ids": ["recipient_phone"],
  "purpose_ref": "resolve_assigned_delivery_ticket",
  "action": "VIEW_FULL_ON_SCREEN",
  "policy_ref": "reveal_approval_policy:v3",
  "approval_decision": "APPROVED",
  "grant_status_at_use": "ACTIVE",
  "step_up_status": "SATISFIED",
  "operation_outcome": "REVEAL_SUCCEEDED",
  "correlation_ref": "support-flow-demo-102"
}
~~~

**All data above is completely fake.** Metadata remains linkable to individuals and assets, requiring **classification, read permissions, retention, export caps, and integrity protection**. Never write full phones/addresses, raw tokens, DEKs, plaintext, request bodies, or full screenshots just to prove a reveal happened.

### Three event types

| Event | Core content | What must NOT be inferred |
|---|---|---|
| **`REQUEST_SUBMITTED`** | Demand to view; scope and reason. | Data was viewed. |
| **`APPROVED`/`REJECTED`** | Workflow decision; reviewer, policy version. | Approval was definitely redeemed. |
| **`GRANT_USED` / `REVEAL_SUCCEEDED`** | Backend executed one scoped use; outcome. | User read/did not photograph, or copies vanished after timeout. |

### KMS audits do not replace application audits

A KMS often records only **which service account unwrapped a DEK**, not **which employee, ticket, or field** used it. Correlate **key operation metadata** with **business use events** without logging plaintext. If DEKs are cached across uses, KMS audit counts **do not equal** actual reveal counts.

### Operational metrics worth tracking

**Approval rates, rejection rates, request-to-approval latency, grants expired unused, single-use consumption, failed revalidations, step-up failures, reveal counts by actor/workload/field, high-risk bulk attempts, external recipient attempts, break-glass uses, and audit coverage**. Never put raw values into metric labels or logs to boost observability.

## 21. Reveal and redacted documents: a special boundary

For PDFs, images, attachments, or text exports, **redaction** typically aims to **strip data from the released artifact**, not merely cover it with rectangles. When data is properly redacted, viewers should be unable to recover it from the release.

### Safe redaction must address all layers

| Component | Mistake | Proper check |
|---|---|---|
| **Text layer** | Drawing black boxes over text while text stays copyable. | Truly delete redacted region content from objects/text streams. |
| **OCR layer** | Masking scanned image while OCR text underneath keeps data. | Inspect and remove matching OCR content. |
| **Annotations/comments** | Comments holding names, emails, or raw values. | Audit annotations and related attachments. |
| **Metadata/XMP** | Title/author/keywords exposing confidential info. | Strip unneeded metadata per contract. |
| **Embedded files/attachments** | Embedded files holding unredacted copies. | Inventory and sanitize embedded files. |
| **Layers/hidden elements** | Hidden layers or covered objects still present. | Inspect structure and export sanitized version. |
| **Revisions/history** | Prior saves or cloud versions retaining raw data. | Govern version access and source retention schedules. |
| **Thumbnails/previews/search** | Previews or indexes retaining raw excerpts. | Purge or regenerate from redacted version. |

**Never build a "Reveal redacted region" button on a public PDF if true redaction removed the data.** If authorized users need original content, grant access to the **still-valid original document in a Restricted/Confidential store** via a separate workflow without altering the released copy.

### When documents use only presentation masking

If a document only shows a covering overlay while keeping raw text in the file, it is **not a safely redacted document**. Toggling an overlay to reveal is purely a UI action and gives zero protection against downloads, copy-paste, or extraction tools. Never use this for external releases requiring redaction.

### Testing redacted documents

Using **fake data fixtures**, test **rendering, text copy/paste, text extraction, PDF structure, OCR, annotations, metadata, embedded files, and search indexes** before publishing. Testing must suit the format; never declare content unrecoverable based solely on looking at "blacked-out screenshots."

## 22. Copy, download, print, screenshot, and sharing are separate actions

Once a value reveals on UI, the top risk often shifts from **unauthorized reading** to **uncontrolled dissemination**. `VIEW_FULL_ON_SCREEN` does not automatically grant:

- **`COPY_FULL_VALUE`** to clipboard.
- **`PRINT_FULL_VIEW`** or printing via browser print.
- **`EXPORT_CSV`/`PDF`** containing one or more full fields.
- **`BULK_DOWNLOAD`** or running batch retrieval APIs.
- **`SHARE_WITH_EXTERNAL_RECIPIENT`**.
- **`WRITE_FULL_VALUE_TO_TICKET`** or pasting into case notes.

### Policy by action

| Action | Example | Control |
|---|---|---|
| **View masked** | Hides sensitive characters. | Default; needs no reveal grant. |
| **Reveal one field** | Full phone of one shipment. | Scoped approval/JIT, authentication step, TTL, and audit. |
| **Copy** | Paste phone into approved dispatch tool. | Separate action or blocked when direct integration exists. |
| **Print** | Print delivery slip with needed fields. | Print templates/recipients, labels, paper handling, retention. |
| **Export** | Generate CSV for carrier. | Field/row allowlist, tenant/assignment, expiry, storage, and recipient. |
| **Share** | Send data to another partner. | Separate sharing grant, purpose, and contracts/processing terms. |

### Screenshots cannot be blocked absolutely

Frontends can hide copy buttons, set timeouts, disable printing, or apply watermarks, yet users can **photograph screens with another device**. Therefore minimize **reveal frequency, field count, and display duration**, combined with organizational controls, monitoring, and user accountability. **Never market "100% screenshot-proof" features.**

### Never email raw data to request approval

A flawed workflow emails: "Do you approve staff viewing 09... and address ...?". The approval email itself **disclosed raw values prior to approval**. Approver tasks should contain **metadata/masked details sufficient to decide**, links to authorized cases, and authenticated approval mechanisms.

## 23. Copies, caches, and post-reveal exposure risks

Every time the backend returns a raw value, new copies can emerge. Look at the **data map**, not just the screen.

~~~mermaid
flowchart LR
    S[("Protected source / encrypted field")] --> A["Authorized reveal service"]
    A --> UI["Browser memory / DOM"]
    A -. "Risk of body capture" .-> L[("Proxy / APM / logs")]
    UI -. "Risk" .-> B[("Clipboard / screenshot / downloads")]
    UI -. "Risk" .-> C[("Cache / local storage / extensions")]
    A -. "If wrong workflow" .-> Q[("Queue / retry / DLQ")]
    A --> E["Policy-controlled action/recipient"]
    E --> R[("Recipient storage / backup")]
    A --> M[("Audit metadata only")]
    R --> T["Retention / contract / deletion"]
    B --> T
    C --> T
    Q --> T
    L --> T
~~~

### Risks by layer

| Place | Risk | Appropriate control |
|---|---|---|
| **HTTP reverse proxy/CDN** | Caches raw responses; logs bodies/query strings. | HTTPS, `no-store`, disable body capture, limit logs and caches per policy. |
| **Browser DOM/state** | Raw fields linger after masking returns. | Fetch raw only on reveal, clear state post-use; never use `localStorage`. |
| **Clipboard** | User pastes into unapproved apps. | Separate actions/guidance, prefer backend integration; never trust clipboard recall across devices. |
| **Application cache** | Values served again after grant expires. | Never cache full reveals; if caching anything, bind scope and revalidate. |
| **Redis** | Raw payloads sit in persistence/replicas. | Avoid storing raw; govern TLS/IAM/TTL/lifecycle and copies. |
| **Queues/retries** | Jobs holding phone/address still run post-revocation. | Queue references + purpose + version; reauthorize at execution time. |
| **Logs/APM/tracing** | Frameworks auto-log request/response bodies. | Redaction filters, drop raw payloads, test with fake markers. |
| **PDF/CSV exports** | Create copies outside UI control. | Separate export approval, recipient validation, expiry, and deletion rules. |
| **Search indexes** | Raw excerpts surface when full values are indexed. | Never index raw fields without need; query/retention controls. |
| **Backups** | Snapshots hold expired data/sources. | Retention and restore reconciliation; never resurrect revoked grants. |

**Reveal timeout only stops new reads if the PEP enforces it properly.** It **does not mean every previously displayed plaintext was deleted**. Distinguish **session exposure** from **managed data lifecycle**.

## 24. How do retention, deletion, and legal holds relate to reveals?

Reveals are permitted only on data **still existing and legitimately processed**. Old approvals cannot retrieve deleted data, and a **legal hold** does not automatically authorize using held data for arbitrary purposes.

### Scenarios

| Scenario | Appropriate decision |
|---|---|
| Record valid for workflow; approval active. | May reveal after checking all active permissions. |
| Original purpose ended; data retained for another obligation. | **Do not reveal under old purpose**; verify rights serving the remaining obligation. |
| Data retained under a case hold. | Holds restrict deletion, **never act as access grants** for random staff. |
| Field deleted per deletion rules. | Never restore from backups just to satisfy an old grant. |
| Record marked `DELETE_PENDING`. | Per policy, block new reveals even before physical deletion completes. |
| Backups contain old data. | Reconcile retention and active permissions before serving again. |
| Reveal audits expire. | Dispose under **separate audit retention schedules**, never keeping metadata forever. |
| Source truly anonymized. | No "identity reveal" exists from properly anonymized versions. |

### Distinguishing durations

- **Source data retention:** driven by purpose/data class and approved schedules.
- **Reveal grant expiry:** typically short, tied to use case and risk.
- **UI display window:** may be shorter than the grant; ends after action or navigation.
- **Approval/audit evidence retention:** may differ from source and needs separate justification.
- **Export/temp file retention:** depends on recipient, contract, and copy lifecycle.

**Never treat grant duration as source retention**, or vice versa. A phone may remain in a transaction workflow for more than a few minutes without granting agents reveal rights throughout that entire retention window.

### Crypto-erasure and key permissions

When fields are encrypted, revoking `Decrypt` is not ciphertext deletion. Destroying keys supports crypto-erasure only when key scope and plaintext/backup copies satisfy strict conditions; never destroy shared keys protecting data still under retention obligations just to resolve one revoked reveal request.

## 25. Break-glass: controlled emergency data unlocking

Some incidents or critical tasks require **out-of-band reveals**, yet **break-glass is not a superuser bypass for everything**. Workflows must be pre-approved in principle with explicit boundaries.

### Minimum components

1. **Verifiable incident/case ref**, never self-declared "urgent."
2. **Strongly authenticated requester**; reason coded via reason code or minimal text.
3. **Explicit scope** across tenant, record, field, action, recipient, and duration.
4. **Approval/dual control** when policy and situation allow; for immediate emergencies, pre-designed emergency authorization paired with **independent post-use review**.
5. **Never override hard prohibitions** or banned processing purposes under applicable rules.
6. **Near real-time monitoring** when risk warrants.
7. **Automatic expiry/revocation**, preventing temporary privileges from turning permanent.
8. **Post-use review reports** and copy handling if plaintext moved externally.

### Exception policy example

~~~yaml
exception_ref: reveal-breakglass-demo-022
incident_ref: delivery-incident-demo-101
requester_ref: authorized-oncall-demo-02
tenant_ref: tenant-demo-A
record_scope:
  - shipment-demo-042
field_ids:
  - recipient_phone
action: VIEW_FULL_ON_SCREEN
purpose_ref: resolve_approved_service_incident
approval_mode: emergency_workflow_with_independent_review
effective_at: "2026-12-01T09:00:00Z"
expires_at: "2026-12-01T09:15:00Z"
max_uses: 1
non_overridable_policy_checks: required
post_use_review_ref: incident-review-demo-022
audit_ref: reveal-breakglass-audit-demo-022
~~~

This is **fake data and illustrative policy**, not a generic legal template. If a team routinely relies on break-glass for daily work, fix **main workflows, missing legitimate business permissions, or misuse trends**, rather than merely raising exception quotas.

## 26. Operating approvals when dependent systems fail

Reveal systems depend on **IdP/step-up, case services, approval workflows, policy registries, KMS, databases, caches, and networks**. Separate authorization failures from availability failures.

| Failure | Right response |
|---|---|
| **Approval service unresponsive** | Never fake approvals; keep Pending or invoke pre-defined valid emergency workflow. |
| **Policy registry missing rule** | Deny/hold until verified; never treat missing policy as allow. |
| **Case/assignment source fails** | Never guess actor remains assigned; take approved fail-safe behavior. |
| **Step-up unverifiable** | Never trust frontend flags; re-prompt or deny. |
| **KMS/Decrypt unavailable** | Never use static fallback keys; return safe error and bounded retries. |
| **Grant spent/expired** | Never return extra plaintext; guide re-request if need persists. |
| **Record version changed** | Re-evaluate scope/approval; never unlock new objects with old grants. |
| **Audit sink temporarily down** | Follow risk policy: hold high-risk reveals or use approved protected buffers—never drop audits silently. |
| **UI fails to deliver response** | Never auto-reissue raw values; enforce idempotency and re-verify. |

### Fail closed does not mean halting all operations

When full addresses cannot be revealed, the system can still display **masked phones, statuses, or reference codes** if those actions are independent and permitted. That is **graceful degradation**: never unlock more sensitive data to work around errors, yet avoid breaking functions that need no plaintext.

### Error messages must not disclose metadata

Responses to under-privileged callers can return **`REVEAL_NOT_AVAILABLE`** or safe messages, avoiding leaks like "phone in tenant B exists but you lack KMS grant." Authorized internal audits can distinguish **wrong tenant, grant expired, approval missing, record version mismatch** for troubleshooting.

## 27. Measuring effectiveness: from approval to actual reveal actions

Dashboards counting only **approved requests** do not prove the PEP blocked unauthorized reveals. Measure **policies, enforcement, audits, and exposure**.

### Metrics and interpretation risks

| Metric | Goal | What must NOT be inferred |
|---|---|---|
| **Requests by field/action/risk tier** | Spot rising reveal demand and whether masks/flags suffice. | High counts always mean abuse. |
| **Approval/rejection rates** | Track reviewer decisions and behavioral shifts. | High approval means good policy. |
| **Unauthorized attempts blocked** | Record PEP denials prior to plaintext. | All API/worker paths are controlled if coverage is missing. |
| **Grant-to-use ratio** | How many issued grants are actually redeemed. | Unused grants are harmless if left active too long. |
| **Expired/revoked grants** | Verify expiry and revocation effectiveness. | All cached plaintext was erased. |
| **Single-use duplicate attempts** | Detect replay/races/multiple tabs. | Every duplicate is an attack; may be network retries. |
| **Step-up assurance coverage** | % of high-risk reveals with valid step-up auth. | MFA validated exact object/field/purpose. |
| **SoD compliance** | Independent reviewers when required by policy. | Two accounts definitely belong to two people if identities are unmanaged. |
| **Bulk/suspicious access** | Identify many fields/records opened in a window. | Small reveal counts are always safe. |
| **Downstream copy leakage** | Test whether raw appears in logs, caches, or exports. | Absent from one log means all stores are clean. |
| **Audit correlation coverage** | Link request, approval, grant, business use, and KMS events. | One KMS event always equals one reveal. |
| **Exception aging** | Open break-glass, pending reviews, and temporary grants. | All aged exceptions are legitimate. |

### Example cohort definition

~~~text
eligible_reveal_attempts =
    requests reaching the PEP of endpoints within monitored scope
evaluated_attempts =
    attempts with fully recorded policy decisions
verified_denials =
    attempts blocked prior to plaintext when policy denied
verified_allowed_uses =
    instances where PEP permitted a scoped use and recorded outcome

policy_evaluation_coverage =
    evaluated_attempts / eligible_reveal_attempts
    (when denominator > 0)

grant_use_ratio =
    used scoped grants / issued scoped grants
    (only when cohorts and time windows align)
~~~

**Never report 100% when the denominator is 0**; use **`NO_DATA`/`NOT_APPLICABLE`** per definition. More importantly, `eligible_reveal_attempts` is meaningful only when all plaintext paths are known: APIs, jobs, exports, admin consoles, debug endpoints, and decrypt brokers. Where coverage lags, state **`UNKNOWN`/`PARTIAL`** rather than claiming absolute protection KPIs.

### Detecting over-reveal

Someone can reveal **one record at a time** thousands of times, exceeding original purpose. Monitor **total reveals, record diversity, fields, tenants, cases, and windowed volume** against owner-approved thresholds rather than imposing one arbitrary "10/day" cap on every group.

## 28. Test matrix: from preflight to copy leak prevention

Tests should use **fake data** and cover policy logic, races, service outages, UI, egress, audits, retention, and non-standard paths bypassing regular controllers.

| Group | Fixture/scenario | Expected outcome |
|---|---|---|
| **Masked default** | User may view status yet lacks reveal grant. | API returns only masked/coarsened fields; raw absent from DOM/network. |
| **Happy path** | Requester matches tenant/ticket; valid approval and step-up. | Only one field reveals within granted duration/use cap. |
| **No valid purpose** | Support requests full contact "for reference." | Denied or unapproved due to missing valid use case. |
| **No relationship** | Agent unassigned to case. | Denied before reading/decrypting source data. |
| **Cross-tenant** | Tenant A tries tenant B `record_ref`. | Does not reveal B; does not leak existence if response policy requires. |
| **Wrong field** | Grant covers phone, request asks for address. | Denied; grant does not expand fields. |
| **Action mismatch** | `VIEW_FULL_ON_SCREEN` grant used for CSV export. | Export denied; requires separate action approval. |
| **Missing approval** | Policy needs human review while request is Pending. | Grants neither grant nor plaintext. |
| **Approver out of scope** | Reviewer lacks authority for asset/risk tier. | Cannot issue valid approval. |
| **Self-approval** | Requester self-approves an independent-review request. | Approval denied, reason code logged. |
| **Two-person integrity** | Policy requires two approvers yet one person controls both accounts. | Workflow checks real identities per design, not merely account count. |
| **Approval tampering** | Client sends fake `approved=true`/`approver_ref`. | Server ignores self-asserted claims, checks approval registry. |
| **Expired grant** | Redeemed past `expires_at`. | Backend denies prior to decryption. |
| **Single-use replay** | Same grant called twice. | One valid use; second denied per policy. |
| **Concurrent tabs** | Two concurrent calls on single-use grant. | Atomic claim allows only one, preventing double reveal. |
| **Session change** | Grant from session A redeemed in session B. | Denied if session binding is required. |
| **Stale step-up** | MFA completed outside policy window. | Requires fresh step-up before reveal. |
| **Assignment changed** | Ticket reassigned post-approval. | Revalidates and denies former agent. |
| **Asset version changed** | Record moved tenant/bumped version post-grant. | Old grant cannot reveal new version. |
| **Classification changed** | Field escalated `Confidential` → `Restricted`. | Re-evaluates under active policy. |
| **KMS granted, business denied** | Workload holds key while requester lacks record permission. | Denied before KMS; never conflate key capability with app grant. |
| **Wrong AAD/tag** | Ciphertext context wrong or tampered. | Authenticated decrypt fails; never returns partial plaintext. |
| **Unknown key scope** | Client sends arbitrary `keyRef`. | Ignored; server resolves keys from trusted registry. |
| **Policy service unavailable** | Active rules unreachable. | Never fails open; denies/holds per policy. |
| **Approval service unavailable** | Human reviewers unreachable. | Pending, no raw; separate emergency flow only if approved. |
| **KMS unavailable** | Key service times out. | Bounded retry/hold; never hardcodes fallback keys. |
| **Audit sink failure** | High-risk reveal event fails to log. | Follows fail-safe policy; never drops audits silently. |
| **No-store response** | Reveal via API/proxy. | Response carries cache directives; uncached in managed layers. |
| **Frontend CSS-only mask** | Raw phone appears in default response. | Test fails; requires masked backend projection. |
| **Browser navigation** | Navigates away after reveal. | UI clears app-controlled raw state; not re-served from cache. |
| **Copy/export** | User holds reveal grant without copy/export grant. | Export endpoints blocked; never treat hiding buttons as sole control. |
| **Logging/APM** | Fixture uses fake identifying string. | Zero raw strings in logs, traces, exceptions, out-of-scope tickets. |
| **Async replay** | Old job carries expired approval. | Refuses old grant; reauthorizes at execution time. |
| **Mass enumeration** | Many consecutive single-record requests. | Row policy + aggregate risk/rate monitoring engage. |
| **Irreversible redaction** | PDF safely redacted with fake data. | Raw content unextractable from release/hidden layers/metadata. |
| **Redaction source access** | Legitimate need for valid original PDF. | Separate original-source workflow; never "unredacts" release. |
| **Deletion complete** | Field deleted per rules. | Old approval does not trigger backup restore. |
| **Legal hold** | Data kept under case hold. | Hold never grants reveal to arbitrary actors. |
| **Backup restore** | Restores snapshot with old grants/data. | Active permissions/lifecycles reconciled prior to serving. |
| **New field** | Adds `free_text_note` to customer entity. | Never auto-inherits phone's reveal/serializer rights. |

### Tests must observe side effects

Asserting only **HTTP 403** can miss the backend **calling KMS and logging raw fields** before denying. For critical deny cases, verify **KMS adapter not called, DB projection skips banned fields, events hold no raw, and audit reason is accurate**. For allow cases, confirm **only granted fields appear**, with zero excess serializer data.

### Redacted documents require testing beyond the UI

Never rely only on rendered previews. Using fixtures with synthetic markers, inspect **text extraction, OCR/hidden text, metadata, comments, embedded files, and search indexing**; record tooling and coverage explicitly. Never use one image scan to certify an entire document safely redacted.

## 29. Gherkin: acceptance criteria for approved reveal

~~~gherkin
Feature: Approved reveal of protected fields

  Scenario: Masked values are the default
    Given a support agent may view a shipment status
    And the shipment has a confidential recipient phone
    When the agent opens the shipment page without a reveal grant
    Then the response contains only the approved masked representation
    And the raw phone is absent from the default API payload

  Scenario: A scoped approved reveal can be used once
    Given an agent is assigned to an open support case
    And an authorized independent reviewer approved one phone field
    And step-up authentication is valid for the current session
    When the agent uses the scoped single-use reveal grant
    Then only that phone field is returned for the approved action
    And the response is marked not to be cached
    And the business use is audited without the raw phone
    When the agent tries to reuse the same grant
    Then the service refuses a second reveal

  Scenario: An approval cannot grant access outside the tenant
    Given a reviewer accidentally approves a request for another tenant
    And the requesting actor has no authorized record relation
    When the actor tries to use the approved grant
    Then the policy enforcement point denies before decryption
    And no protected value is returned

  Scenario: Approval cannot be forged by the caller
    Given the request body contains an approval flag and reviewer identity
    But the trusted approval registry has no valid approval
    When the requester calls the reveal endpoint
    Then the server rejects the reveal request
    And caller supplied approval claims are ignored

  Scenario: Assignment change invalidates the existing grant
    Given agent A has an approved reveal for ticket X
    And the ticket has since been reassigned to agent B
    When agent A uses the still unexpired grant
    Then the current assignment is revalidated
    And the reveal is denied without returning plaintext

  Scenario: Viewing is not permission to export
    Given an agent has a valid grant to view one phone on screen
    When the agent tries to export all customer contacts
    Then the export is denied without a separate approved workflow
    And the one-field reveal grant is not treated as bulk access

  Scenario: A source redacted document is not reconstructed from release
    Given a published PDF was properly redacted
    And the unredacted source is stored separately with restricted access
    When an operator requests the original content
    Then the published file is not unredacted
    And access to the source is evaluated as a separate protected asset

  Scenario: Deleted data is not restored for an old reveal grant
    Given a field was removed under an approved deletion rule
    And a prior reveal grant still appears in a backup
    When a restored system evaluates the old grant
    Then it reconciles current access and deletion decisions
    And the deleted field is not silently returned to active use

  Scenario: Emergency reveal remains auditable and bounded
    Given an approved incident qualifies for emergency access
    When the authorized operator starts a break-glass reveal
    Then field, record, purpose, recipient and expiry are restricted
    And an independent post-use review is recorded as required
    And no non-overridable prohibition is bypassed
~~~

These scenarios are **design criteria**, not executed test results. In real suites, define observable signals matching your architecture, using synthetic fixtures and dedicated test keys; never require operators to reveal real data to verify logic.

## 30. End-to-end scenario: ticket-based delivery contact reveal

### 30.1. Context

A multi-tenant e-commerce platform includes:

- **Order Service:** order codes, statuses, and necessary delivery info.
- **Shipment Service:** carrier assignments, delivery times, tenant, and status.
- **Support System:** tickets, assignees, support reasons, and approval workflow.
- **Contact Vault:** encrypted `recipient_phone` and `delivery_address`.
- **KMS:** manages DEK/KEK or key operations per policy.
- **Partner Gateway:** sends needed data to approved carriers.
- **Audit/Monitoring:** metadata for requests, approvals, reveal uses, and transfers.
- **Redis/backups/object exports:** copies needing separate data maps, permissions, and retention.

A support UI currently displays:

~~~text
Ticket: T-DEMO-017
Shipment: S-DEMO-042
Tenant: A
Phone: ******1234
Address: [MASKED]
Delivery status: FAILED_ATTEMPT

Actions:
  [Request approved phone reveal]
  [Contact recipient through approved gateway]
~~~

**All codes, values, and statuses are fake.** The default UI must not hold raw phone/address in HTML or a CSS-hidden state object.

### 30.2. Permitted flow

1. Authenticated agent A opens **ticket `T-DEMO-017`** assigned to them.
2. They need to confirm the phone to resolve a failed delivery; the system first suggests **Contact via Gateway** without full reveal if suitable.
3. If viewing is genuinely needed, A requests **`recipient_phone` of `S-DEMO-042`**, action **`VIEW_FULL_ON_SCREEN`**, reason **`verify_delivery_contact`**.
4. PDP checks **tenant, case, current assignment, purpose, label, field, and requester rights**.
5. Rules require **human approval**; authorized reviewer B inspects metadata and approves **one field, one shipment, one session**.
6. A completes **step-up** at the policy's assurance tier.
7. Backend issues a **short-lived, `max_uses=1`** grant bound to actor/session/case/record/field/action/policy version.
8. When A clicks Reveal, PEP **revalidates case and record**, atomically claims the grant, fetches **only the phone envelope**, and uses the approved key.
9. UI receives full phone solely from the reveal endpoint with **`no-store`**, never cached/logged.
10. After use, the grant transitions to **`CONSUMED`**; metadata is logged and page refreshes cannot retrieve full values with the spent grant.

### 30.3. Sequence diagram

~~~mermaid
sequenceDiagram
    actor A as Support agent
    participant UI as Support UI
    participant PDP as Policy/Case service
    participant RV as Independent reviewer
    participant GR as Grant registry
    participant DB as Contact vault
    participant KEY as Approved decrypt gateway
    participant AUD as Safe audit
    A->>UI: Request one-field reveal for assigned ticket
    UI->>PDP: Scope + verified actor + purpose
    PDP->>PDP: Check tenant, case, label, field and action
    PDP->>RV: Approval task (metadata, not plaintext)
    RV-->>PDP: Approve scope or deny
    PDP-->>UI: Step-up required if approved
    A->>UI: Complete trusted step-up
    UI->>GR: Issue short-lived scoped grant
    GR-->>UI: Opaque grant reference
    A->>UI: Use grant
    UI->>PDP: Revalidate current actor and record scope
    PDP-->>UI: Scoped allow
    UI->>GR: Atomic single-use claim
    GR-->>UI: Claim accepted
    UI->>DB: Select one approved encrypted field
    DB-->>UI: Envelope and trusted metadata
    UI->>KEY: Authorized decrypt with AEAD context
    KEY-->>UI: Verified plaintext for approved field
    UI-->>A: No-store response, one revealed field
    UI->>AUD: Record outcome without plaintext
    UI->>GR: Finalize single-use claim
~~~

This **logical diagram** does not imply the UI/browser holds keys or calls the DB directly: arrows from UI in the decryption flow represent **backend APIs handling UI-initiated requests**. In real implementations, **DB, KMS, and grant registry reside server-side**. Permissions are never decided by browsers, and grants never ship raw keys to clients.

### 30.4. Edge cases

| Situation | Right response |
|---|---|
| Reviewer B approved, then A was unassigned. | Deny at use time; revoke/revalidate grant. |
| A wants to reveal `delivery_address` too. | Require separate field/scope request; never mutate old phone grant. |
| A clicks Copy after reveal. | Enforce separate `COPY` permission or ban; never equate `VIEW` with `EXPORT`. |
| Carrier changed between request and use. | Revalidate assignment/recipient before transferring any plaintext. |
| Approval service times out. | Pending; never allow by default. |
| Contact Vault returns a new record version. | Never apply old approval to a different version if policy demands reapproval. |
| KMS decrypt succeeds yet UI/network fails. | Grant consumption does not auto-undo; never replay raw without checks. |
| Audit event fails to emit. | Approved safe fallback; never dump raw phone to fallback logger. |
| Phone was legitimately deleted. | Never restore from backup to "fix reveal error." |
| Need to export delivery list for carrier. | Separate export workflow by field/row/recipient/retention. |

### 30.5. Why not just allow viewing all phones for 10 minutes?

A grant for **all contact fields on all records in tenant A** for 10 minutes carries a huge blast radius, even with a short TTL. Scoping to **one record + one field + one case + one action** limits risk far better. Workflows requiring multiple records need a **bulk access policy with owner, purpose, volume caps, monitoring, and dedicated recipients**, rather than looping single-record reveals endlessly to evade controls.

## 31. Practice exercise: booking system with Masked view and Approved reveal

### 31.1. Prompt

A multi-tenant booking platform holds these fields:

~~~text
appointment_ref, tenant_ref, customer_ref,
appointment_status, service_type, location_code,
contact_email, contact_phone, free_text_note,
payment_reference, assigned_support_case_ref,
asset_version, created_at, completed_at
~~~

Use cases:

1. **Booking Status:** users view their own booking status.
2. **Notification:** reminder service via **email or SMS** per approved channel and processing conditions.
3. **Support:** agents resolve assigned tickets; only certain cases need full contact.
4. **Analytics:** appointment count reports by location/week.
5. **Export:** approved locations receive schedules for daily operations.
6. **Document release:** produce a redacted public PDF stripping non-public info.

Architecture includes **PostgreSQL, KMS, Redis, message broker, object storage, audit service, and backups**, plus an approval/grant table in development. Engineering currently proposes:

~~~text
1. React receives full appointment JSON and masks phone via CSS.
2. Any agent with role SUPPORT gets a Reveal button.
3. On click, React sends approved=true, tenant_ref, and key_ref.
4. Backend calls KMS decrypt first, then checks ticket ownership.
5. Approval is stored as a boolean on the appointment row.
6. Human reviewers see the raw phone right in the approval email.
7. Every reveal enables Copy, Print, and Export.
8. Grants carry a long TTL and unlimited uses.
9. Previously queued jobs still send contacts even if ticket assignee changes.
10. Logs write full phone numbers to prove reveal succeeded.
11. PDFs draw black rectangles over text then allow downloads.
12. When a record is deleted, the system restores backups to honor old grants.
~~~

### 31.2. Assignment requirements

1. Identify **at least twelve** flaws across masking, redaction, authorization, KMS, lifecycle, and out-of-purpose data.
2. Map **purpose-to-field** per use case, labeling **Required, Conditional, Derived, Not Needed**.
3. Design the **default masked API** for Booking Status returning only permitted data without loading full contacts.
4. Write the **reveal request contract** with record, field set, purpose, case, and action; specify attributes the server must derive from identity.
5. Define **RBAC/ABAC/ReBAC** conditions: tenant, active ticket assignment, label, field, time, and purpose.
6. Distinguish cases needing **human approval** vs. **JIT policy approval**, justified by risk assessment.
7. Design **SoD**: requesters never self-approve high-risk requests; approvers see metadata without needing phones.
8. Build the **state machine** for requests, approvals, grants, uses, expiry, and revocation, noting the atomic claim point.
9. Describe **step-up authentication** and binding grants to actor/session/record/version.
10. Write **SQL projections** scoped by tenant and ticket; never `SELECT *` and mask on the frontend.
11. Design the **KMS/decrypt gateway** rejecting arbitrary caller `key_ref`, enforcing AAD and field policies.
12. Separate **`VIEW_FULL`, `COPY`, `EXPORT`, and `CONTACT_THROUGH_GATEWAY`**.
13. Create **metadata-only audit events** with dedicated retention; never copy full phones/addresses.
14. Explain how to handle **Redis/APM, queues, browser state, PDF exports, and backups** potentially holding raw data.
15. Distinguish **UI presentation masking** from **true PDF redaction**, including tests for hidden text/OCR/metadata.
16. Design **break-glass** for emergencies with approved review/post-audit, barring overrides of hard prohibitions.
17. Link **retention/deletion**: once appointments/fields expire purpose and are deleted, old grants must not resurrect data.
18. Write **at least twelve integration/security tests** covering cross-tenant, role-only bypass, self-approval, concurrent single-use tabs, stale assignment, tampered grants, KMS denial, `no-store`, log leaks, and PDF hidden text.
19. Define metrics around **eligible/evaluated requests, valid approvals, actual uses, blocked attempts, and log/egress leakage coverage**.
20. Explain how to cut reveal volume using **notification adapters, masked contact confirmation, and data projections** rather than forcing agents to request full values unnecessarily.

### 31.3. Reference matrix

| Use case | Minimal data | Is full reveal needed? |
|---|---|---|
| **Booking Status** | `appointment_ref`, `status`, `time`. | No; object authorization only. |
| **Email Reminder** | Conditional email and appointment needing reminder. | Service may need internal plaintext; UI needs no reveal. |
| **SMS Reminder** | Conditional phone and appointment needing reminder. | Service may need internal plaintext; UI needs no reveal. |
| **Support Ticket** | Case ref, status, masked contact. | May need single-field reveal with valid purpose/approval. |
| **Analytics** | `location_code`, period, and metrics. | No; use aggregates/projections. |
| **Approved Export** | Fields/rows needed for specific recipient. | Separate **export permission**, never inherited from screen-view grants. |
| **Public Redacted PDF** | Approved public portions. | Cannot recover redacted content from release; source has separate rights. |

### 31.4. Expected deliverables

Learners can submit:

- **A YAML policy** per field/purpose/action defaulting to deny.
- **A reveal flow diagram** from identity/PDP → approval → grant → PEP → source/KMS → response/audit.
- **Pseudocode/SQL** enforcing tenant/ticket permissions and atomic single-use claims.
- **A test matrix** covering deny/allow, races, failures, API/DOM, retention, and file redaction.
- **An incident runbook** for discovering raw phones in logs or out-of-scope grant usage.

Good solutions go beyond "a Reveal button with an Approve popup." Learners must prove **the backend never returns raw fields without authority**, reviewers never see data pre-approval, and a valid reveal **never spills into exports, logs, queues, or long-term privileges**.

## 32. Anti-patterns and fixes

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Mask raw values with CSS while returning full JSON. | Viewers inspect network/DOM and steal data. | Backend returns masked projection by default. |
| Reveal gated solely by `SUPPORT` role. | Can view records outside case/tenant. | RBAC + ReBAC + field/purpose/tenant authorization. |
| Approval stored as boolean on customer row. | Unlocks data long-term; loses scope/use tracking. | Dedicated request/approval/grant with actor, TTL, version, uses. |
| Client sends `approved=true` to unlock. | Forged approvals bypassing workflow. | Trust server-side registries and identities. |
| Letting requesters self-approve high-risk requests. | Zero SoD, privilege abuse. | Independent reviewers per policy. |
| Approvers see raw values before approving. | Approval workflow itself leaks data. | Review metadata/masked evidence sufficient to decide. |
| Reviewers can approve across all tenants. | Exceeds responsibility scope. | Scope approval authority by asset/tenant/risk. |
| Every low-risk reveal requires a manager. | Bottlenecks and policy-evasion workarounds. | Risk-appropriate JIT/step-up/human approval. |
| Decrypt first then check permissions. | Plaintext enters memory/logs despite denial. | Reauthorize before source reads, KMS, and egress. |
| KMS Decrypt proves user may view. | Confused deputy / decrypt oracle. | Separate key IAM from business reveal grants. |
| Caller selects `keyRef`/ciphertext. | Can decrypt out-of-scope data. | Server resolves from asset/key registry. |
| Treating AAD as role permission. | AAD only authenticates ciphertext/context. | Independent authorization by actor/record. |
| Phone grant used to view address. | Silent field-scope creep. | Immutable field allowlist + action binding. |
| Screen-view grant allows export/download. | Plaintext copied externally. | Separate egress approvals and recipient policies. |
| Counting single-use on the frontend. | Multiple tabs or direct API calls replay. | Atomic backend claims. |
| Ignoring ticket state because TTL remains. | Stale rights abused post-reassignment. | Revalidate current relationships and asset versions. |
| Step-up as a client toggle. | Callers self-assert strong auth. | IdP/session evidence from trusted sources. |
| Storing plaintext in queues for retries. | Jobs execute post-revocation and leak. | Queue references; reauthorize at execution. |
| Claiming `no-store` stops screenshots. | Overpromises browser capabilities. | Cut exposure, watermark when suitable, org controls. |
| Audit logs copying raw phone to prove reveal. | Builds a second PII store. | Metadata/reason/field IDs with separate retention. |
| KMS audits replacing all business audits. | Misses actors, tickets, or local DEK reuse. | Correlate key operations and business events. |
| Logs/traces recording reveal response bodies. | Raw values leak into observability. | Disable body capture and test with fake markers. |
| Drawing black boxes on PDFs. | Text/annotations/OCR remain extractable. | Proper redaction tools/methods; verify hidden content. |
| "Unredacting" safely redacted public files. | Conflates recovery with source governance. | Access original sources via separate valid workflows. |
| Legal holds acting as view grants. | Held data misused out of purpose. | Holds and access rights are distinct controls. |
| Old grants restoring deleted data. | Resurrection past retention. | Lifecycle checks and restore reconciliation. |
| Break-glass granting permanent privileges. | Backdoors and lost control. | Incident scope/expiry/independent reviews. |
| Rigid low global caps ignoring context. | Blocks valid work, drives workarounds. | Risk-based thresholds + aggregate anomaly detection. |
| Adding fields/endpoints without review. | New data leaks via old serializers/roles. | Default deny, schema contract tests, policy reviews. |

## 33. Reveal feature sign-off checklist

1. **Is data properly classified?** Are unknown/unlabeled fields under interim protection?
2. **Are we talking about masking or redaction?** For true redaction, is a valid separate original source maintained?
3. **Can reveals be avoided via data minimization?** Use masks, flags, tokens, region codes, or backend actions?
4. **Is the purpose explicit?** Never accept vague reasons in place of demonstrated need.
5. **Are asset/tenant/record/field scopes clear?** No wildcards, no auto-opening whole tables.
6. **Are View, Copy, Export, and Share separated?** No inherited egress rights.
7. **Is the requester authenticated?** Never trust body-asserted actor/tenant/role.
8. **Is active row/field authorization enforced?** Verify ticket/assignment/owner and purpose.
9. **Is approval policy risk-tiered?** Automated JIT vs. justified human approval?
10. **Do reviewers hold exact authority?** Bar self-approval on high-risk cases.
11. **Do approvers see only needed metadata?** Never leak raw values in approval emails/tasks.
12. **Is step-up IdP-verified?** Never rely on client toggles.
13. **Do grants bind actor/session/version/purpose/field/action?** With TTLs and max uses?
14. **Are single-use claims atomic?** Immune to concurrent double-tab races.
15. **Do we revalidate before use?** Assignments, labels, lifecycles, and recipients can change.
16. **Do missing policies/approvals fail closed?** Never fail open on timeouts.
17. **Does the backend verify before decrypting?** Never emit raw before decisions.
18. **Are KMS/DEK scopes narrow?** KMS grants never replace business permissions.
19. **Do `keyRef`/encryption contexts come from trusted sources?** No arbitrary decrypt oracles.
20. **Do SQL/DTOs select only needed fields?** Never `SELECT *` and hide in React.
21. **Do reveal endpoints enforce `no-store`?** Are proxies/APM/browser caches tested?
22. **Does the frontend exclude raw prior to reveal?** No CSS masks or plaintext hidden inputs.
23. **Is plaintext absent from URLs/`localStorage`/analytics?** Checked network/logs/debuggers?
24. **Are copy/print/screenshots appropriately bounded?** Never promise absolute blocking of external devices.
25. **Are approval/use audits sufficient yet minimal?** Capturing requester, reviewer, scope, policy, outcome, correlation?
26. **Do audits and grants have dedicated retention?** Never store metadata or rights forever.
27. **Do bulk reveals have a separate workflow?** Capping record/field volume and recipients?
28. **Do async queues/retries re-check active rights?** Never fire from stale approvals.
29. **Do break-glass flows have owners/expiry/post-review?** Never override hard prohibitions.
30. **Are legal holds kept distinct from access grants?** Does purpose still apply?
31. **Are deletion/restores addressed?** Old grants must never resurrect deleted data.
32. **Are redacted PDFs/images properly tested?** Zero prohibited content in text/OCR/metadata/attachments?
33. **Do tests verify denials and side effects?** KMS uncalled on deny, zero plaintext in logs/events.
34. **Do reviews trigger on new schemas, tenants, recipients, channels, or sensitivity levels?** Never auto-expand policies.
35. **Do security claims match technical limits?** "No new responses issued" differs from "all previously shown copies recalled."

## 34. Summary

**Approved reveal** narrows full-value read privileges down to **only genuine case-by-case needs**, rather than exposing masked data to broad roles. It demands **backend default masking, actor/tenant/record/field/purpose authorization, risk-based approvals, step-up when warranted, scoped JIT/single-use grants, and use-time revalidation**. For encrypted data, KMS/DEK permissions provide cryptographic capability only; **business approvals and decryption rights must both hold**, never substituting for one another.

A **redacted document with content removed** must never be "unredacted" from the release; legitimate needs for the original require treating it as a **separate asset with its own permissions and retention**. Conversely, presentation masking can allow controlled reveals, yet brief display windows **do not prove copies, screenshots, or logs vanished**.

Across the data lifecycle, sound engineering goes beyond recording **"Approved"**: it enforces **active PEPs, immutable scopes, minimal audits, egress controls, copy protection, time-bounded emergency access, retention/deletion, and anti-bypass test suites**. Success means **only the right person, at the right moment, for the right purpose, with the minimum necessary value** accesses masked data—and the system **stops granting access the instant those conditions cease**.
