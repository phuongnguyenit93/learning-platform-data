# Business rules as controls

## 1. Objectives and context

Within the **Business Logic Foundations** chapter, this lesson explains how to use business rules to protect the value an application manages: money, goods, access rights, quotas, and approval decisions. The core of Business Logic Security is keeping those rules true even when users call APIs directly, modify submitted data, execute steps out of order, or send multiple concurrent requests.

After this lesson, you can:

- Translate a business requirement into enforceable and testable conditions.
- Distinguish format validation, identity authentication, authorization, and business invariant enforcement.
- Identify trustworthy data sources, control enforcement points, and transaction boundaries.
- Combine object-level permissions, state machines, transactions, and idempotency to prevent abuse.
- Design test cases proving that prohibited operations produce no side effects.

You should know basic Java, HTTP APIs, database read/write operations, and the meaning of commit/rollback. The Java and SQL snippets in this lesson are design examples; any infrastructure components not fully implemented are explicitly noted.

## 2. When does a business rule become a security control?

A **business rule** describes what an organization permits or requires. A **security control** is an enforcement, detection, or corrective mechanism aimed at protecting a specific security objective.

For example, "a purchase request creator must not self-approve" is a business rule. It becomes a preventive control when every approval execution path compares the approver's identity against the creator's identity using server-side data and rejects the request before changing state.

If the rule exists only in documentation or in UI button-hiding logic, the system does not yet enforce that rule.

| Statement | Implementation approach | Control value |
| --- | --- | --- |
| Creator must not self-approve | UI hides approve button | Helps legitimate users act properly; API still needs enforcement |
| Creator must not self-approve | Service checks creator–approver relationship before writing | Prevents policy-violating decisions at the enforcement point |
| Self-approval attempts must be visible | Log and alert on rejected attempts | Supports abuse detection |
| Errors after approval must be handled | Decision revocation and impact reconciliation process | Supports remediation per defined policy |

Not all business rules carry the same risk. Suggesting product sort order on screen may just be a UX choice. Determining payable totals or who may transition an order's state directly affects assets and authority, so it must be treated as part of security design.

OWASP emphasizes that logic abuse can arise through step ordering, client-controlled data, and concurrent operations; business workflows must be reviewed alongside processing code. This lesson makes the problem concrete using a hypothetical purchasing workflow. [See OWASP Business Logic Security](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html).

### 2.1. Valid data can still produce unauthorized actions

Consider the following request:

```http
POST /purchase-requests/PR-104/approve
Content-Type: application/json

{
  "expectedContentVersion": 7
}
```

The path is well-formed and the version is a valid integer. However, the server still must determine:

- Does the caller belong to the organization owning `PR-104`?
- Does that person have approval authority for the request's department?
- Is that person the creator of the request?
- Is the request in a state eligible for approval?
- Is the total within the approver's limit?
- Is the version the approver reviewed still the current version?

Field-by-field input validation cannot answer all of these questions.

### 2.2. Complementary layers of checks

| Layer | Core question | Example |
| --- | --- | --- |
| Input validation | Does data match expected type and range? | Quantity is an integer from 1 up to the allowed limit |
| Authentication | Who is the caller? | Identity is obtained from a verified session or token |
| Authorization | What may this user do to this object? | Only managers overseeing the department may approve |
| Business rules | Is the operation valid in the current situation? | Only approve submitted requests whose content has not changed |
| Consistency control | Does the condition still hold under concurrent operations? | Two competing approvals do not yield two accepted decisions |

A single rule can span multiple layers. The "no self-approval" condition is both an authorization relationship and a business separation-of-duties principle.

## 3. Running example: purchase requests in an organization

Suppose a system serves multiple organizations, isolated by `tenantId`. Each request has a creator, department, line items, total amount, and state. In the example, money is represented as integer VND; do not implicitly assume this representation works for all currencies.

Illustrative lesson policies:

1. The creator may only edit a request in `DRAFT` state.
2. Total amount is computed by the server from valid quantities and system-accepted prices per quoting policy.
3. Approvers must belong to the same organization, oversee the department, and have a sufficient limit.
4. Creators may not self-approve, even if they hold a manager role.
5. Only `SUBMITTED` requests may be approved.
6. Approval decisions must be bound to the exact content reviewed.
7. In this simplified model, a request has only one payment intent; partial payments are not supported.
8. Retries or duplicate events must not create additional payments for the same request.

These policies are assumptions for learning design, not universal mandates for every purchasing system. If a product allows multi-level approvals, partial payments, or exceptions, the model must explicitly represent those capabilities.

### 3.1. Do not let one adjective hide multiple conditions

The phrase "only authorized users may approve" is vague. It can be made concrete as:

```text
canApprove(actor, request, authority, context) =
    actor.tenantId = request.tenantId
    AND authority permits actor to approve request's department
    AND actor.userId != request.requesterId
    AND request.state = SUBMITTED
    AND request.totalVnd <= authority.limitVnd
    AND context.expectedContentVersion = request.contentVersion
```

`authority` must be loaded by the server from trusted policy and permission sources. Taking `isManager: true` or `approvalLimit: 100000000` from JSON into that expression voids the control.

### 3.2. Separating preconditions, invariants, and postconditions

- **Precondition:** what must be true before an operation, such as the request being `SUBMITTED` prior to approval.
- **Invariant:** what must hold at every observable stable state in the model, such as the active approval decision not belonging to the creator.
- **Postcondition:** what must hold after a successful operation, such as state becoming `APPROVED` and approval evidence being saved.

For the approval operation:

```text
Before:
  actor has authority over current object
  state = SUBMITTED
  contentVersion = version actor reviewed

After successful commit:
  state = APPROVED
  approvedBy = actor.userId
  approvedContentVersion = contentVersion
  decision record exists with timestamp and policy version

If conditions are not met:
  do not change state
  do not create a successful approval decision
  do not emit a payment request
```

The condition "produce no side effects when rejected" is also part of the business contract and must be designed and tested.

## 4. Turning a rule into a control specification

Every security-relevant rule should answer at least six questions:

1. **What is protected?** Which value or decision is impacted if the rule fails?
2. **What is prohibited?** State the condition so an allow or deny outcome can be evaluated.
3. **Which data is trusted?** Source of identity, owner, state, price, and limits.
4. **Where is it enforced?** Mandatory checkpoint before mutating data or calling external systems.
5. **How is the condition upheld?** Transactions, locks, conditional updates, or data constraints.
6. **How is it proven?** Post-operation state, audit evidence, and violation tests.

Example control specification:

| Component | Content for the no-self-approval rule |
| --- | --- |
| Goal | Maintain independence between requester and approver |
| Condition | `actor.userId != request.requesterId` |
| Trusted data | Identity from verified auth context; creator from record loaded in right tenant |
| Enforcement point | Business operation `approve`, shared across all entry paths |
| Consistency boundary | Same transaction as persisting state and approval decision |
| Evidence | Actor, target object, outcome, reason code, content version, and policy version |
| Counter-example test | Creator who also holds manager role is rejected when calling API directly |

This specification tells both developers and testers what counts as done. A role-check annotation on a controller is not enough to prove the no-self-approval rule is protected.

## 5. Choosing the right data sources and trust boundaries

### 5.1. Client sends intent; server decides validity

A create-request command can accept product IDs and quantities. Fields such as actual creator, permitted active tenant, official total, approver, and approval state are established by the system.

```json
{
  "items": [
    { "productId": "P-17", "quantity": 2 }
  ],
  "note": "Purchase equipment for team"
}
```

If an API needs to accept a user-selected organization or department, those values remain inputs requiring permission checks. They do not become trusted context simply by appearing in a header or URL path.

Avoid auto-binding entire JSON payloads onto persistence entities. Fields like `state`, `approvedBy`, `totalVnd`, and `tenantId` need explicit write policies; do not let entity mutability implicitly decide caller authority.

### 5.2. Server-managed prices still need timing policies

Suppose the server computes a unit price of 2,000,000 VND per item, quantity 2, total 4,000,000 VND. Before payment, the price list changes. There are two valid designs depending on the product:

- Lock prices in a valid immutable quote, then bind the request and approval decision to that quote.
- Recalculate prices at a designated step; if the total or material terms change, create a new content version and require re-approval.

Never approve 4,000,000 VND and silently execute 6,000,000 VND under the same approval evidence. "Computed on the server" does not yet answer **which price was approved**.

When calculating with `long` in Java, bound line counts, quantities, and unit prices, and handle overflow. You can use `Math.multiplyExact` and `Math.addExact` to detect overflow, then convert errors into clean rejections before saving. For currencies with fractional units, explicit currency types, precision, and rounding rules are required.

### 5.3. Valid identity is not enough; object-level permissions must hold

A manager in organization A is not thereby authorized to approve requests for organization B. An engineering department manager is also not implicitly authorized to approve HR department requests.

When loading objects, bind both the object ID and the permitted organization. Then still verify the action, user–object relationship, and business state. An unpredictable object ID reduces enumeration risk but does not substitute for permission checks.

When reading back results from idempotency storage or caches, access permissions must still be checked against current policy. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) recommends deny-by-default and checking authorization on every request.

## 6. State machines turn workflow order into mandatory conditions

For the purchasing model under discussion, the main flow can be represented as:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Submit valid request
    SUBMITTED --> DRAFT: Return for edits per granted permission
    SUBMITTED --> APPROVED: Approved by authorized user within limit and matching version
    SUBMITTED --> REJECTED: Rejected per granted permission
    APPROVED --> PAYMENT_PENDING: Create unique payment intent
    PAYMENT_PENDING --> PAID: Confirm result from trusted payment source
    REJECTED --> [*]
    PAID --> [*]
```

The diagram only describes the lesson's scope. Payment-pending does not mean paid. If external outcomes are unknown or errored, the system must preserve enough data to continue processing; never arbitrarily set `PAID`. Cancellation, refund, and multi-level approval branches must be designed separately if supported by the product.

| Operation | Starting state | Additional conditions | Valid result |
| --- | --- | --- | --- |
| Edit line items | `DRAFT` | Authorized editor; valid data | New content, increment `contentVersion` |
| Submit for approval | `DRAFT` | Has line items; valid price/quote; valid total | `SUBMITTED` |
| Return for edit | `SUBMITTED` | Actor permitted; payment not yet started | `DRAFT` |
| Approve | `SUBMITTED` | Right tenant, department, limit; no self-approval; matching version | `APPROVED` |
| Request payment | `APPROVED` | Approval evidence matches content; no existing payment intent | `PAYMENT_PENDING` |
| Confirm paid | `PAYMENT_PENDING` | Result verified; matches intent, amount, and currency | `PAID` |

Every transition needs explicit conditions. Representing `state` with an enum only constrains state names; it does not prevent `DRAFT` from jumping directly to `PAID` through a generic update method.

In this model, approved content cannot be edited directly. If the business wants to allow edits, you must add a flow to revoke or invalidate approval, control whether payment has already begun, and require re-approval as needed.

### 6.1. Approval must bind to content, not just object ID

Two version variables serve different purposes:

- `contentVersion`: increments when content meaningful to the approval decision changes, such as line items, total, or beneficiary.
- `rowVersion`: increments on record writes to detect technical conflicts when using optimistic locking.

Transitioning from `SUBMITTED` to `APPROVED` may increment `rowVersion` without changing `contentVersion`. Approval evidence retains `approvedContentVersion = contentVersion` at the moment of approval.

The `expectedContentVersion` field in the approve command indicates the version the approver reviewed. The server compares it against current data; never use it to overwrite the version in the database. If content changed, the approver must review and reconfirm rather than the application automatically retrying the old command with the new version.

The principle of binding authorization to critical transaction data also appears in the [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html). For this purchase request, critical data includes purchased items, total, currency, and content version.

## 7. Java example: centralizing conditions inside the business operation

The snippet below focuses on the approval decision. It is an excerpt of the model, omitting constructors, data queries, transactions, HTTP mapping, or authentication mechanisms.

Required imports are `java.time.Instant` and `java.util.UUID`. `PurchaseRequest`'s constructor is assumed to guarantee positive totals, valid versions, and non-null required identifiers. `ApprovalAuthority` is constructed solely from server-managed authorization data.

```java
record Actor(UUID userId, UUID tenantId) {}

record ApprovalAuthority(
        boolean mayApprove,
        UUID departmentId,
        long limitVnd,
        long policyVersion) {}

record ApprovalEvidence(
        UUID approverId,
        Instant approvedAt,
        long contentVersion,
        long policyVersion) {}

enum PurchaseState {
    DRAFT, SUBMITTED, APPROVED, REJECTED, PAYMENT_PENDING, PAID
}

final class RuleViolation extends RuntimeException {
    RuleViolation(String code) {
        super(code);
    }
}

final class PurchaseRequest {
    private UUID tenantId;
    private UUID requesterId;
    private UUID departmentId;
    private long totalVnd;
    private long contentVersion;
    private PurchaseState state;
    private ApprovalEvidence approval;

    // Constructor and other operations omitted.
    ApprovalEvidence approve(
            Actor actor,
            ApprovalAuthority authority,
            long expectedContentVersion,
            Instant now) {

        if (!tenantId.equals(actor.tenantId())) {
            throw new RuleViolation("FORBIDDEN");
        }
        if (!authority.mayApprove()
                || !departmentId.equals(authority.departmentId())) {
            throw new RuleViolation("FORBIDDEN");
        }
        if (requesterId.equals(actor.userId())) {
            throw new RuleViolation("SELF_APPROVAL_FORBIDDEN");
        }
        if (state != PurchaseState.SUBMITTED) {
            throw new RuleViolation("INVALID_STATE");
        }
        if (contentVersion != expectedContentVersion) {
            throw new RuleViolation("CONTENT_CHANGED");
        }
        if (totalVnd > authority.limitVnd()) {
            throw new RuleViolation("APPROVAL_LIMIT_EXCEEDED");
        }

        ApprovalEvidence evidence = new ApprovalEvidence(
                actor.userId(), now, contentVersion,
                authority.policyVersion());

        approval = evidence;
        state = PurchaseState.APPROVED;
        return evidence;
    }
}
```

Key observations:

1. All conditions are checked before mutating state.
2. The approve command does not accept client-declared `approvedBy`, total, or limit.
3. Evidence binds approver, timestamp, content version, and policy version.
4. There is no public `setState(APPROVED)` method for other call paths to bypass checks.
5. Reason codes are used for handling and testing; the API layer decides which details are exposed to callers to avoid disclosing out-of-scope objects.

The `Actor` object alone does not prove the user is authenticated. The request-intake layer must construct it from verified context while confirming the user may act in the corresponding organization. Similarly, the orchestration layer must ensure the authority record belongs to the right caller and tenant, not mistakenly pairing another user's authority.

More importantly, the Java snippet above **does not yet resolve contention between two processes**. Two in-memory copies could both observe `SUBMITTED`. Control enforcement is only complete when the decision is paired with consistent database persistence.

## 8. Checks and mutations must share a consistency boundary

### 8.1. Why valid checks can still yield wrong outcomes

Suppose two requests A and B both read a request in `SUBMITTED` state:

```text
A: reads SUBMITTED
B: reads SUBMITTED
A: checks permissions and limit → passes
B: checks permissions and limit → passes
A: writes APPROVED and one approval decision
B: writes APPROVED and another approval decision
```

The final state may still be `APPROVED`, yet the system accepted two decisions, emitted two events, or triggered two downstream jobs. Inspecting only the final state misses this violation.

A transaction groups changes into a commit/rollback unit. Whether it prevents the interleaving above still depends on isolation level, queries, locks, version checks, and constraints used. Simply "having a transaction" should not be treated as sufficient proof for every invariant.

### 8.2. Approach 1: lock the record then decide inside the transaction

Conceptual orchestration flow:

```text
BEGIN TRANSACTION
  1. Load request by (tenant_id, id) and write-lock the parent record.
  2. Load required data and authority matching the exact actor and tenant.
  3. Check policy validity as required by the product.
  4. Call request.approve(...).
  5. Save state and approval evidence.
  6. Save business event / outbox if post-commit notification is needed.
COMMIT
```

This is a contract across write paths: every operation mutating the same request, including line items, must obey the same locking or versioning strategy. Locking the parent record does not stop another SQL statement from directly editing line items if that write path does not coordinate.

If policy requires permission revocations to take effect before any uncommitted decision, authority updates must also be synchronized—for example via locks or version checks and conflict handling. Merely reading a limit into a transaction variable does not lock policy in another system.

### 8.3. Approach 2: conditional update and row-count check

The illustrative SQL below is part of the approval operation. Parameters `actor_id`, tenant, authorized department, limit, and policy version must come from trusted context and data after authority checks.

```sql
UPDATE purchase_request
SET state = 'APPROVED',
    approved_by = :actor_id,
    approved_content_version = content_version,
    approved_policy_version = :policy_version,
    row_version = row_version + 1
WHERE id = :request_id
  AND tenant_id = :tenant_id
  AND department_id = :authorized_department_id
  AND requester_id <> :actor_id
  AND state = 'SUBMITTED'
  AND content_version = :expected_content_version
  AND row_version = :expected_row_version
  AND total_vnd <= :approval_limit_vnd;
```

Handling rules:

- `affectedRows = 1`: transition satisfied conditions; continue saving evidence and related changes in the same transaction.
- `affectedRows = 0`: do not report approval success; may be due to missing target, missing permission, wrong state, limit exceeded, or conflict.
- If saving evidence fails, roll back the state transition as well.

You do not need to expose every internal distinction to the caller. Nor should you catch a conflict and blindly overwrite with an unconditional `UPDATE`.

The SQL protects the conditions embedded in it; freshness and correctness of authority still must be resolved in the orchestration layer. Row locking, optimistic locking, and conditional updates are tools to combine according to the invariant being protected, not a one-size-fits-all recipe for every operation.

### 8.4. Data constraints add another layer of defense

For the model in this lesson, several constraints can be expressed at the database level:

```sql
-- Assumes requester_id, content_version, and state are NOT NULL.
ALTER TABLE purchase_request
ADD CONSTRAINT ck_positive_total CHECK (total_vnd > 0);

ALTER TABLE purchase_request
ADD CONSTRAINT ck_no_self_approval CHECK (
    approved_by IS NULL OR approved_by <> requester_id
);

ALTER TABLE purchase_request
ADD CONSTRAINT ck_approval_matches_content CHECK (
    state NOT IN ('APPROVED', 'PAYMENT_PENDING', 'PAID')
    OR (
        approved_by IS NOT NULL
        AND approved_content_version IS NOT NULL
        AND approved_content_version = content_version
    )
);

-- Assumes columns in the key below are NOT NULL.
ALTER TABLE payment_intent
ADD CONSTRAINT uq_one_payment_intent_per_request
UNIQUE (tenant_id, purchase_request_id);
```

`total_vnd` must also be `NOT NULL`; a `> 0` check does not replace requiring non-null data. In production migrations, ensure existing rows satisfy constraints before adding them.

These constraints cannot fully express department-level permissions, state transition history, or line-item sums. A validly shaped row could still be produced via an unauthorized transition. Therefore, database constraints complement business operations rather than replacing them.

## 9. Idempotency protects the same intent against retries

Clients may miss a response even though the server committed. When a user clicks again or a library retries automatically, the system must distinguish **resending the same intent** from **creating a new intent**.

In this lesson, idempotency means that reprocessing an already-identified request produces no additional business side effects. HTTP responses across calls do not have to be byte-for-byte identical; what must hold are the published contract and the business outcome.

### 9.1. Two kinds of identifiers solve two different problems

| Mechanism | What does it identify? | Example |
| --- | --- | --- |
| Idempotency key | Which calls are retries of the same intent | Resending create-payment command with same key and same parameters |
| Unique business key | Which outcome may exist only once per policy | At most one `payment_intent` per purchase request in this model |

Two users can send two different idempotency keys for the same purchase request. Checking only the HTTP key will not stop creating two payment intents. The `(tenant_id, purchase_request_id)` constraint and state control are what enforce one intent per request.

Conversely, having only a business uniqueness constraint without a retry contract can leave clients unable to tell whether their previous call succeeded. Both mechanisms should be designed together.

### 9.2. An idempotency record needs sufficient context

A storage identifier can be used:

```text
(tenant_id, actor_id, operation, idempotency_key)
```

with a unique constraint on that tuple. The record additionally stores:

- Request fingerprint covering target object and business-significant parameters.
- Processing state such as `IN_PROGRESS` or `COMPLETED`.
- Persisted business operation ID or result code.
- Creation timestamp and retention policy for retries, recovery, and reconciliation.

The fingerprint should be computed from a canonical representation; do not let JSON property reordering accidentally turn the same intent into a different request. Equally, do not omit fields like request ID, amount, currency, or version that affect operation meaning.

### 9.3. Processing contract

```text
1. Authenticate caller and verify access permission to target object.
2. Claim idempotency record atomically via unique key constraint.
3. If key exists with a different fingerprint: reject improper reuse.
4. If key is completed: return appropriate result after permission check.
5. If another attempt is in progress: return pending/conflict status per contract;
   do not run an independent duplicate.
6. If this attempt owns the operation: evaluate rules and apply changes.
7. Persist result and idempotency state consistently with internal changes.
```

For operations writing only to a single database, claiming the key, applying business changes, and saving the result can live in the same transaction. If you proactively persist `IN_PROGRESS` first in a separate transaction, you must have a recovery process for mid-flight crashes; never assume an old record means the operation never happened.

Possessing an idempotency key does not grant access rights. Never return stored results to someone not permitted to view the object. If caller permissions change, result-reading policy must handle that change.

Key retention must fit the retry window. Once records expire, business keys and operation history must still guard against duplicate payments; deleting an HTTP key must never reopen eligibility to create payments for the same request.

## 10. When side effects cross outside the transaction

Suppose the server calls a payment gateway and loses connectivity before saving the result. There are two possibilities the app cannot yet distinguish: the gateway never received the request, or it processed it but the response was lost.

An application database transaction cannot automatically roll back money already processed externally. Holding database locks across network calls also fails to close this gap.

The design can split into steps:

1. In an internal transaction, verify the request is approved at the matching version, create a unique `payment_intent`, transition to `PAYMENT_PENDING`, and write an outbox record.
2. Post-commit, a worker reads the outbox and calls the payment system with a stable identifier for the same intent. When the provider supports idempotency, follow their scope, TTL, and retry rules.
3. Persist the verified outcome. Only transition to `PAID` when matching the exact intent, object, amount, currency, and business rules.
4. If the outcome is unknown, query or reconcile using the saved identifier. Never create a new intent simply due to a timeout.
5. Handle duplicate callbacks or events without duplicating effects; verify sender origin and link events to pending operations.

The outbox maintains consistency between internal data changes and intent to emit events. It does not automatically make delivery once-only. Workers can resend after errors; receivers or reconciliation must handle deduplication.

For out-of-order events, apply state-transition and version rules. A stale message must not pull `PAID` back to `PAYMENT_PENDING`. A late failure notification also must not arbitrarily erase evidence of a confirmed payment.

## 11. A rule must be enforced on every execution path

Approval can be triggered by:

- Web UI and mobile app APIs.
- Admin tools or bulk approval features.
- Background jobs, event consumers, or internal integrations.
- Privileged operational tasks.

If only the web controller calls `approve(...)`, while a background job writes `state = APPROVED` directly, the control has a bypass path. Identify every path capable of causing the same business change and route them through a single decision point or demonstrably equivalent enforcement mechanisms.

```mermaid
flowchart LR
    WEB[Web API] --> APP[Application operation]
    BULK[Bulk approval] --> APP
    JOB[Job or integration] --> APP
    APP --> AUTH[Object and policy permissions]
    AUTH --> DOMAIN[Rules and state transitions]
    DOMAIN --> STORE[Transactions and data constraints]
    STORE --> OUTBOX[Post-commit outbox]
```

Background jobs need a service identity and explicit permissions; "running internally" does not mean bypassing all rules. For operations performed on behalf of a user, distinguish the executing technical principal from the represented user to evaluate permissions and record accurate evidence.

### 11.1. Exceptions must have their own model

If the business requires emergency override permissions, define explicitly who can use them, under what circumstances, additional conditions, mandatory justification, and post-action review. Do not let a `skipValidation` flag from a request implicitly widen permissions.

A valid exception is an intentional policy variation. It still requires its own controls, audit trail, and tests. Separation of duties should also be evaluated for administrators, rather than assuming an admin role legitimizes every action.

### 11.2. Dynamic rules are also part of the protection surface

Limits, overseen departments, and quote expirations can change. For each piece of dynamic data, define:

- Who can modify that policy and whether changes require approval?
- Which policy version applies to in-flight decisions?
- How far do permission revocations apply to running operations?
- How should the system behave if the permission source is unavailable or caches are stale?

For sensitive operations, lacking data to prove authorization should typically result in denial or controlled deferral. Never treat "could not load permissions" as a reason to allow by default. Storing `policyVersion` helps explain which policy governed a decision, though it does not prove the policy data was fresh enough.

## 12. Rule scope determines what it actually prevents

Suppose a manager has an approval limit of 5,000,000 VND per request. This rule stops them from approving **one** 6,000,000 VND request. It does not stop three 2,000,000 VND requests serving a single purchase.

Ask the business owner whether the true goal is:

- Limit per request.
- Limit per purchase batch or contract.
- Aggregate spending limit over a time period.
- Or escalation when signs of intentional transaction splitting appear.

Choosing the wrong scope makes every individual request pass local checks while violating the overall goal. If adding an aggregate limit, define the aggregation key, time window, statuses counted against the limit, and how reservations are released upon cancellation.

Checking `SUM(...)` then inserting a new request in two concurrent transactions can both observe remaining budget. Aggregate invariants require synchronization on the shared budget or appropriate isolation levels and retry strategies; locking individual requests alone does not protect shared totals.

Rate limiting restricts call frequency and processing cost. It does not prove authorization, replace business locks, or fix wrong policy scope. A slow-sending user can still break rules if the enforcement point allows invalid behavior.

## 13. Audit evidence must explain decisions

For a successful approval, you should be able to trace:

```text
correlationId, operationId
actorId, tenantId, requestId
action, outcome, reasonCode
stateBefore, stateAfter
contentVersion, approvedContentVersion
totalVnd, policyVersion
occurredAt
```

Log only fields necessary and compliant with data policy. Never put auth tokens, payment secrets, or full sensitive payloads in logs. Read and write access to evidence must be protected; someone permitted to approve is not automatically permitted to alter approval history.

Distinguish two kinds of logging:

- **Evidence of committed changes:** persist decision records or audit/outbox entries in the same transaction so no successful approval lacks mandatory evidence.
- **Trail of rejected attempts:** use a logging mechanism that survives business-transaction rollbacks, while not recording it as though the operation succeeded.

You can monitor blocked self-approval rates, repeated version errors, cross-tenant requests, idempotency keys reused with different parameters, or operations clustering near limits. These signals aid investigation. Logging itself does not prevent an unauthorized approval if preventive controls are missing.

## 14. Testing against prohibited outcomes and side effects

Every invariant needs at least one scenario attempting to break it. Do not check only status codes; inspect persisted data, count of recorded decisions, emitted events, and external side-effect counts.

### 14.1. Test matrix for the purchasing example

| Scenario | What is being bypassed | Business outcome to observe |
| --- | --- | --- |
| Creator with manager role calls API to approve own request | Separation of duties | Rejected; no successful approval decision |
| Tenant A manager swaps ID for Tenant B request | Tenant-scoped permissions | Cannot access or modify out-of-scope object |
| Manager in right tenant but wrong department calls approve | Object-relationship permissions | Rejected; state unchanged |
| Call approve directly while request is still `DRAFT` | Mandatory sequence | Does not transition to `APPROVED` |
| Total exceeds limit by one currency unit | Limit boundary | Rejected; permitted at exact limit if other conditions pass |
| Send `expectedContentVersion = 7` when current is 8 | Approved content binding | Rejected and requires reviewing content again |
| Inject `approvedBy` or `state` into draft-edit JSON | Unauthorized field assignment | System fields not written; rejected or ignored per API contract |
| Two transactions approve same request concurrently | Atomicity of state transition | At most one new decision accepted; not two approval events |
| Retry with same key and same params after lost response | Resending same intent | Stored result returned per contract; no extra business effects |
| Reuse same key but change request ID or key params | Key binding to content | Rejected due to request-meaning conflict |
| Use two different keys to pay same request | Business uniqueness | Only one payment intent per model |
| Resend already-processed payment callback | Duplicate-event protection | No second payment or duplicate fulfillment recorded |
| Process crashes after external processing but before saving result | Unknown-outcome recovery | Query/reconcile same intent; no new payment created |
| Authorization source fails to provide required data | Handling insufficient basis to allow | Rejected or deferred per contract; never approved by default |

For every case rejected prior to mutation, verify further that total, approver, and state were not partially written. If rejection logs exist, they must record the right outcome and produce no false success events.

### 14.2. Choosing the right testing layer

**Unit tests** fit decision tables and rules in `approve(...)`: self-approval, invalid state, exceeded limit, wrong version. Fixed clocks and explicit policy data keep results reproducible.

**Database integration tests** verify locks, unique constraints, rollbacks, and conditional updates. Two concurrent requests must use independent transactions or connections and deliberate synchronization barriers. Mock repositories or inserting `sleep` intervals do not prove real database concurrency behavior.

**API tests** verify identity is derived from auth context, tenant scope is checked, system fields are not bound from JSON, and every endpoint passes through controls.

**Recovery and external-integration tests** simulate lost responses, duplicate events, out-of-order events, and process crashes across critical gaps. Results must be reconciled against actual intent counts and business effects, not just success response counts.

### 14.3. Testing action sequences

A rule might only break after multiple actions. You can generate or enumerate sequences such as submit, return, edit, resubmit, approve, retry, and pay, then check properties:

```text
For every request with an active approval:
  approver != creator
  approvedVersion == current contentVersion

For every PAID request:
  matching approval evidence exists for content
  verified payment result exists for the exact intent

For every request in the non-partial-payment model:
  payment_intent count <= 1
```

These properties are observation criteria for the current learning model. If you add post-approval edits, multi-level approvals, or multiple payments, update properties and states accordingly rather than keeping stale checks that no longer fit the business meaning.

## 15. Implementations that easily create a false sense of security

| Practice | Remaining gap | How to complete it |
| --- | --- | --- |
| Hide approve button in UI | API can still be called directly | Enforce conditions in server-side operation |
| Check `ROLE_MANAGER` | Doesn't verify organization, department, or creator relationship | Combine permission with specific object and state |
| Validate only quantity and product ID | Price, total, or version can lack valid meaning | Compute and bind value data from accepted sources |
| Use enum for status | Steps can still be skipped via setters or direct SQL | Restrict operations and validate every state transition |
| Check then write as two separate operations | Two requests can both pass the check | Choose transactions and synchronization matching the invariant |
| Lock inside a Java object | Other processes or servers don't share that lock | Use appropriate shared coordination, usually at the data store |
| Rely solely on idempotency keys | A new key can still produce the same unauthorized effect | Add business uniqueness conditions and state control |
| Rely solely on audit logs | Violation may already have happened | Place preventive controls before side effects |
| Let internal APIs skip checks | Internal paths become bypass paths | Bind permissions and rules into the shared business operation |
| Auto-retry every error with latest data | May execute content the user never confirmed | Distinguish technical errors safe to retry from semantic changes needing reconfirmation |

## 16. Template to apply when designing a new operation

Before implementing an operation that alters value or authority, write a short specification using this template:

```text
Operation:
  Who wants to perform what action on which object?

Protected value:
  Which money / permission / inventory / quota / decision / resource?

Mandatory conditions:
  Subject, object relationship, organization, state, version,
  quantity, amount, timing, and related limits.

Source of truth:
  Where do identity, object data, and policy come from?

Enforcement points:
  Which call paths can trigger this operation?
  Where are conditions enforced uniformly?

Consistency:
  Are check and write protected against contention?
  Does the invariant span one object or multiple objects?

Retry and recovery:
  Which key identifies the same intent?
  Which business key blocks duplicate outcomes?
  What happens when external effect status is unknown?

Evidence and testing:
  What data must success leave behind?
  What must failure leave untouched?
  Which action sequences could attempt to break the rule?
```

A rule implemented as a control must connect four elements: **a business-meaningful condition, trustworthy data, a mandatory enforcement point, and verifiable evidence**. Transactions, state machines, object-level authorization, and idempotency are the tools that preserve those connections against abuse and real-world failures.
