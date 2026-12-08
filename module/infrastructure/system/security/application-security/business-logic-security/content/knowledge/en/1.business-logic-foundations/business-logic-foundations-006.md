# Trust in business workflows

## 1. Why can a valid request still be dangerous?

An employee logging into the right account, sending well-structured JSON, and calling the right API can still violate business rules. They can submit a purchase-dispatch request before approval, reuse an approval result from an older version, or swap an object ID to act on another department's request.

These requests do not necessarily contain SQL injection or malware. The risk lies in the system **trusting an assertion without sufficient business basis**.

In the Business Logic Foundations chapter of business logic security content, "trust" must be understood as a conditional decision:

> Which data or processing outcome may a component rely on, supplied by which source, for which action, on which object and version, and within which time window?

"User is logged in" is only part of the answer. The system still needs to know which objects they may act on, what current state allows, which data comes from an authoritative source, and whether prior evidence remains valid.

After this lesson, you should be able to:

- Identify assertions requiring verification in a workflow.
- Determine authoritative data sources and trust boundaries.
- Express business rules as invariants and state-transition conditions.
- Bind approvals to the right object, content version, and policy.
- Analyze the impact of concurrency, retries, and asynchronous tasks.
- Design test cases forcing the system to prove it does not misplace trust.

## 2. Distinguishing identity, permissions, and business truth

The following three questions are related yet not interchangeable:

| Question | Example | What cannot yet be concluded |
| --- | --- | --- |
| Authentication: who is calling? | Login session belongs to employee A. | A is allowed to approve every request. |
| Authorization: what may they do on this object? | A has permission to approve requests for unit X in tenant T. | The current request is eligible for approval. |
| Business validity: is the action timely and on right data? | Request is submitted, content matches version, approver has sufficient limit. | A subsequent purchase-dispatch request will always be accepted, even if content changed. |

Authentication does not make the entire request trustworthy data. Even a valid access token does not turn `tenantId`, `approvedBy`, `totalAmount`, or `status` fields in a request into facts.

Conditions permitting an action can be modeled as:

```text
allow(action) =
    authenticated(actor)
    AND authorized(actor, action, object, tenant)
    AND validTransition(currentState, action)
    AND businessConditionsHold(authoritativeData)
    AND evidenceMatches(object, businessVersion, scope)
    AND evidenceStillAcceptable(now, currentPolicy)
```

This is an analytical model, not a mandatory prescription to implement everything in a single function. Each part may involve multiple concrete checks.

## 3. Assertions, evidence, and authoritative sources

A request often mixes legitimate intent with assertions that should never be accepted directly.

```http
POST /purchase-requests/pr-471/approve
Content-Type: application/json

{
  "tenantId": "tenant-other",
  "approvedBy": "director-01",
  "status": "APPROVED",
  "totalAmount": "9000000",
  "businessVersion": 7
}
```

The caller's intent is "I want to approve request `pr-471`." The remaining fields must be handled according to their sources:

- `approvedBy` must come from authenticated identity, not the request body.
- Active tenant must be established from server-verified context; the server must still reconcile the object's tenant and current membership. For multi-tenant users, client tenant selection is just an input requiring verification.
- `status` must be determined by the server-side business operation.
- Amount used for limit checks must come from server-controlled data, not the approval command body.
- `businessVersion` from the client may express the version the user reviewed, yet the server must compare it against the current version.

The table below maps authoritative sources for the purchasing example:

| Fact needed | Authoritative source | Data client may supply |
| --- | --- | --- |
| Acting user | Server-verified authentication mechanism | Credentials or token to verify |
| Tenant and request permissions | Membership, org hierarchy, ACL, or server policy | Requested tenant/request ID |
| Price and quote terms | Confirmed quote, contract, or pricing service per policy | Product ID, quantity, quote ID |
| Total for approval check | Total computed from verified components | Displayed value for mismatch comparison, if needed |
| Current state | Authoritative business-state store | Desired action |
| Approval outcome | Server-created approval record | Version user confirms having viewed |
| External ordering outcome | Verified and reconciled response/event from authoritative party | Request to initiate ordering |

Authoritative sources do not have to live in one database. Pricing may belong to a pricing service; purchase state belongs to a purchasing service. What matters is specifying which component has authority to assert which fact.

**Data stored in the database may still originate from the client.** If the system previously persisted a client-sent `approved=true`, reading that field back from the database does not make it valid approval evidence. You must inspect both origin and write paths.

## 4. Where do trust boundaries appear?

A trust boundary is where data or requests cross to a component with different authority or protection assumptions. It does not sit solely between the Internet and the backend.

```mermaid
flowchart LR
    U[Browser / app] -->|Intent and input data| API[Business API]
    API -->|Conditional read and update| DB[(State and evidence)]
    API -->|Write event in same transaction| OB[(Outbox)]
    OB --> W[Worker]
    W -->|Request with business ID| ERP[Ordering system]
    ERP -->|Outcome requiring verification| CB[Consumer / callback]
    CB -->|Reconcile before writing| DB
```

Each arrow needs a concrete trust contract:

1. **Client → API:** verify identity, input data, object-level permissions, and business conditions.
2. **API → database:** preserve invariants across concurrent requests; block other write paths from bypassing rules.
3. **API → outbox → worker:** carry right business ID, tenant, and version; anticipate duplicate, delayed, or out-of-order events.
4. **Worker → external system:** bind effect to a stable business operation; handle timeouts with unknown outcomes.
5. **External system → consumer:** verify sender origin and reconcile content against the pending operation.

"Internal network" or "service-to-service call" is not a blank check to trust every payload. Service-to-service authentication answers who sent it; the consumer still must decide what that service has authority to assert.

For instance, a valid webhook signature proves the message matches the configured authentication mechanism. It does not automatically prove that the request ID, amount, tenant, and version in the payload match the transaction the system is awaiting.

## 5. A sample workflow: purchase request requiring approval

The rules in this section are **illustrative assumptions of one organization**, not a universal standard for all purchasing flows:

- Every request must be approved before sending an order dispatch.
- Requesters may not approve their own requests.
- Approvers must have permission on the unit owning the request and sufficient limit for the total in that exact currency.
- Changing supplier, items, quantities, price, or currency invalidates prior approval.
- Each business version may create at most one active order-dispatch operation.
- Cancelled requests must not be dispatched.

A minimal state machine:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Submit for approval
    SUBMITTED --> APPROVED: Approved with right permission and version
    SUBMITTED --> DRAFT: Withdraw to edit
    APPROVED --> DRAFT: Edit material content, invalidate old approval
    APPROVED --> DISPATCH_PENDING: Accept dispatch request
    DISPATCH_PENDING --> ORDERED: Confirm ordering outcome
    DRAFT --> CANCELLED: Cancel
    SUBMITTED --> CANCELLED: Cancel
    APPROVED --> CANCELLED: Cancel
```

In this model, `CANCELLED` and `ORDERED` are terminal states. `DISPATCH_PENDING` indicates only that the system took responsibility for processing the dispatch request, not that the external party has already created an order. Do not permit direct edits or cancellations in this state; if business needs post-dispatch cancellation, implement a dedicated cancellation/compensation flow and handle the possibility the order already reached the partner.

State machines answer "where can we transition from here to there." They are not enough to answer "who can transition," "based on which amount," and "which version does the approval cover." Thus, every edge needs guards.

| Action | State condition | Additional trust conditions |
| --- | --- | --- |
| Submit for approval | `DRAFT` | User permitted to edit request; required data complete; total established per policy |
| Approve | `SUBMITTED` | Right tenant and permission scope; different from requester; within limit; confirms exact version |
| Edit material content | `DRAFT`, or valid transition from `APPROVED` to `DRAFT` | Permitted to edit; increment business version; invalidate old approval atomically |
| Dispatch order | `APPROVED` | Approval still accepted for exact version and policy; no existing dispatch operation |
| Record ordered | `DISPATCH_PENDING` | Outcome from authoritative system, matching operation ID, tenant, and reconciled data |

### 5.1. Expressing as invariants

An invariant is what must always hold within the state scope where the rule applies, even under retried or concurrent requests.

```text
I1. Every operation belongs to the actor's right tenant and object scope.

I2. Approvals are created only by an actor with sufficient permission,
    distinct from the requester, and within limit at approval time.

I3. When accepting order dispatch:
    approval.requestId == request.id
    approval.businessVersion == request.businessVersion
    approval remains valid under currently applicable policy.

I4. Material content edits increment businessVersion
    and render prior version approvals unusable.

I5. Each (tenantId, requestId, businessVersion, operationType)
    has at most one dispatch operation record.
```

I5 governs the internal business record. To ensure external effects are not duplicated, you also need partner deduplication by operation ID or an appropriate reconciliation protocol. A unique constraint in an internal database does not automatically guarantee an external side effect happens only once.

### 5.2. Distinguishing two version types

- `businessVersion`: increments when content for which the approver is accountable changes.
- `rowVersion`: increments on record updates to detect write conflicts, including status updates.

For example, approving a request may increment `rowVersion` from 12 to 13 while keeping `businessVersion = 7`, because the approved content did not change. When item quantity changes, `businessVersion` increments to 8 and the version 7 approval lacks sufficient basis.

A different versioning scheme may be used if clearly defined. The mandatory point is that the system must distinguish approved content from content currently being executed.

## 6. Trustworthiness depends on scope and time

A record saying "A approved" is too vague to serve as a basis for execution. Evidence needs distinguishing facts:

```text
approvalId
requestId
tenantId
businessVersion
approvedBy
approvedAt
policyVersion
approvedAmount
currency
```

In a real model, not every field needs duplicate storage; an immutable snapshot can provide the same evidence. `approvedAt` must be set by the server. If using a content hash, define data canonicalization explicitly; hashing does not replace verifying the origin that created the approval.

Critical questions include:

- Which object and tenant does this evidence apply to?
- Which content version does it attest to?
- Did the creator have permission at creation time?
- Does it remain acceptable after policies, permissions, or data change?
- Are there expiration conditions such as quote validity or approval expiration?

Whether later revoking an approver's permissions invalidates an earlier approval is a **business decision that must be written down**. One system preserves the validity of decisions approved timely; another requires the approver to still hold permission at execution time. Never let this rule be decided accidentally by caching or query structure.

Similarly, if approval threshold policies change between submission and approval, the system must specify which policy version applies. If keeping the policy locked at submission, persist that reference; if applying current policy, read and evaluate current policy at the right time.

### Example of a stale approval misused

1. Employee creates request version 7, total 9 million VND.
2. Approver with 10 million VND limit approves version 7.
3. Employee increases quantity; total becomes 90 million VND, version 8.
4. Dispatch endpoint checks only `approved = true` and accepts.

The flaw is using a global boolean flag to represent scoped evidence. Proper handling must force version 8 to be approved under corresponding rules before dispatching.

## 7. Designing APIs to express business intent

A generic update API can inadvertently grant authority to directly overwrite facts the server must manage:

```http
PATCH /purchase-requests/pr-471

{
  "status": "APPROVED",
  "approvedBy": "director-01",
  "totalAmount": "1"
}
```

If an entity is bound directly from JSON and persisted, clients can affect unintended fields. This is a common path leading to logic abuse via overly broad property updates.

Actions can be separated into meaningful commands:

```http
POST /purchase-requests/pr-471/submit
POST /purchase-requests/pr-471/approve
POST /purchase-requests/pr-471/dispatch
```

Minimal body example for approval:

```json
{
  "expectedBusinessVersion": 7,
  "comment": "Approved per confirmed quote"
}
```

The server selects the approver from authenticated context, loads the request, and computes eligibility. Endpoint names only clarify intent; they do not provide security guarantees on their own.

An application-layer Java sketch:

```java
// Architectural illustration code; repositories/policies are application abstractions.
record ApproveCommand(long expectedBusinessVersion, String comment) {}

ApprovalResult approve(Actor actor, UUID requestId, ApproveCommand command) {
    return transaction.required(() -> {
        PurchaseRequest request = requests.loadForUpdate(requestId)
            .orElseThrow(NotFound::new);

        access.requireCanApprove(actor, request);
        request.requireState(State.SUBMITTED);
        request.requireBusinessVersion(command.expectedBusinessVersion());

        ApprovalPolicy policy = policies.applicableTo(request);
        policy.requireDifferentCreator(actor, request);
        policy.requireWithinLimit(actor, request.total(), request.currency());

        Approval approval = Approval.issue(
            request.id(),
            request.tenantId(),
            request.businessVersion(),
            actor.id(),
            policy.version(),
            clock.instant()
        );

        approvals.insert(approval);
        request.markApproved(approval.id());
        requests.save(request);
        audit.appendApproved(actor, request, approval);
        return ApprovalResult.from(approval);
    });
}
```

Assumptions of the example:

- `Actor` is built from verified identity, not deserialized from body.
- `loadForUpdate` genuinely locks the record in the active transaction; every content-edit path must coordinate with the same protection mechanism.
- `access.requireCanApprove` checks tenant, action permission, and object scope. A lone `MANAGER` role is insufficient.
- `request.total()` uses pricing/tax/fee data established per workflow policy; approval code never trusts caller-passed totals. In Java, money representation must handle precision and rounding rules explicitly, such as with `BigDecimal` or appropriate minor units.
- Approval record, request status, and audit entry in the example are saved in the same database transaction. If audit goes to an external system, an outbox may be needed so events are not lost on commit.

The snippet does not mean adding a transaction alone protects every related piece of data. If permissions, limits, or policies can be modified concurrently, decide how to synchronize them. Locking a purchase-request row does not lock permissions tables or another service's state.

In particular, when authorization is managed in a separate service, a local database transaction cannot automatically make remote authorization decisions atomic with permission changes in that service. The system needs a clear contract for decision validity, permission versions, or re-verification steps matching the required business assurance.

## 8. Concurrency: true at check time may not be true at write time

Suppose two requests both read `state = APPROVED`:

```text
T1: checks approved → passes
T2: checks approved → passes
T1: creates dispatch operation
T2: creates another dispatch operation
```

If check and update are separated, both can pass. This is the gap between time of check and time of use, often called TOCTOU.

One defense is conditional state transitions. The SQL below illustrates PostgreSQL-style syntax and assumes permissions, policy, and approval validity were checked per the application's concurrency strategy:

```sql
UPDATE purchase_request
SET state = 'DISPATCH_PENDING',
    row_version = row_version + 1
WHERE id = :request_id
  AND tenant_id = :tenant_id
  AND state = 'APPROVED'
  AND business_version = :expected_business_version
  AND approved_business_version = business_version
  AND row_version = :expected_row_version;
```

Critical conditions:

- The application must verify updated row count equals exactly `1`.
- If `0`, never continue creating side effects as though the command succeeded.
- Creating the dispatch record and writing the outbox must be in the same transaction as the state transition.
- If any step fails, the transaction must roll back.
- `approved_business_version` must be server-managed and kept consistent with the approval record. Comparing two version numbers does not by itself prove the approver was authorized or the approval was not revoked.

An additional constraint on the operations ledger:

```sql
ALTER TABLE dispatch_operation
ADD CONSTRAINT uq_dispatch_business_operation
UNIQUE (tenant_id, request_id, business_version, operation_type);
```

Columns in this business key should be declared `NOT NULL`. The constraint ensures every write path obeys the uniqueness rule, even if an application bug lets a competing request slip through.

You can use pessimistic locking, optimistic updates, suitable isolation levels, or a combination. Pick mechanisms based on the invariant to uphold and actual database behavior. "Having a transaction" does not mean "every read is serialized."

## 9. Retries, idempotency, and trust in external side effects

A timeout does not tell you for certain that an operation failed. Clients can resend due to lost responses; workers can rerun after calling an external system successfully without recording the result back to the database.

A sound design typically combines three layers:

| Layer | Purpose | Limitation |
| --- | --- | --- |
| API idempotency | Bind resends of the same request to one result/operation | Callers can rotate keys; business invariants are still needed |
| Business operation unique key | Prevent creating two operations for the same request and version | Does not automatically stop two calls from causing effects at the partner |
| Partner idempotency / reconciliation | Identify the same operation when communication repeats | Depends on partner contract, scope, and key retention window |

When using `Idempotency-Key` for APIs:

1. Define key scope, such as tenant, caller subject, and operation type. A key is not authorization credentials.
2. Store a fingerprint of the business payload to detect same key with different content.
3. Bind the key to a stable operation record; handle both in-progress and completed states.
4. Authenticate and check appropriate permissions before returning stored results, avoiding replay-based data leaks.
5. Define retention duration and post-expiration behavior. Business invariants must still block invalid effects even after keys are purged.

### Asynchronous flow with outbox

```text
Local transaction:
  Check permissions + state + version + approval evidence
  Transition APPROVED → DISPATCH_PENDING
  Create dispatch_operation with stable operationId
  Write outbox containing operationId and required identifiers
  Commit

Worker:
  Read outbox; expect possible redelivery of events
  Call partner using the same operationId for the same operation
  Persist result if determined
  Retry or reconcile if outcome is unknown
```

The outbox records intent to send in the same transaction as business state. It does not by itself guarantee the partner executes only once.

If the partner already created the order while the worker timed out, generating a new `operationId` to retry can create a second order. The worker should keep the operation ID and use partner idempotency or outcome-query mechanisms. When the partner lacks sufficient support, reconciliation or manual handling may be required; never declare definite failure and freely recreate operations.

Consumers receiving outcomes must verify operation ID, tenant, object, pending state, and contract-required facts such as amount and currency. A valid event for another request must never complete the current request.

## 10. Common ways trust is misplaced

### 10.1. Trusting the UI

Hiding the "Approve" button only improves UX. Callers can still send HTTP directly. Show/hide conditions on the frontend should reflect server rules; the server must re-evaluate them upon receiving commands.

### 10.2. Trusting an overly broad role

Checks like `hasRole("MANAGER")` can overlook tenant, department, limit, and whether the approver is also the requester. Business permissions usually depend on relationships between actor and object, not just role names.

### 10.3. Trusting data checked at an earlier step

Checking total amount at submission does not mean dispatch can use any arbitrary current total. You must ensure data did not change or enforce versioning and re-approval.

### 10.4. Trusting caches as always-fresh decisions

Permission, state, or limit caches can lag. The system must define acceptable staleness and where authoritative data is required. A policy requiring immediate permission revocation is incompatible with continuing to trust stale caches without supporting mechanisms.

### 10.5. Trusting all internal callers

Admin endpoints, data imports, batch jobs, and consumers can all mutate the same invariants. A strict public endpoint still fails to protect the workflow if an internal job can set `status = APPROVED` arbitrarily.

Entry points should invoke the same business operation or undergo equivalent guarantees. If override privileges exist, explicitly model the override action, scope of use, and audit trail.

### 10.6. Trusting that auditing prevents violations

Auditing supports explanation and detection. It does not replace permission checks, conditional transitions, or data constraints. "It's logged" does not make an unauthorized order dispatch acceptable.

## 11. Testing by challenging every assumption

Logic testing must prove invariants stay true, not merely confirm the endpoint returns an error code. When a request is rejected, verify that state did not change, no new approval was created, and no dispatch effect occurred.

| Scenario | How to execute | Outcome to observe |
| --- | --- | --- |
| Skip submission | Call approve while still `DRAFT` | Rejected; no approval record created |
| Skip approval | Call dispatch while `SUBMITTED` | No dispatch operation or outbox created |
| Spoof approver | Send director's `approvedBy` in body | Cannot alter real actor; API contract rejects or ignores unauthorized field |
| Cross-tenant access | Tenant A actor uses Tenant B request ID | Cannot read/edit request or infer sensitive data |
| Self-approval | Creator calls approve on own request | Rejected per separation-of-duties rule |
| Exceed limit | Low-limit user approves large request | Rejected based on authoritative amount and currency |
| Stale viewed version | Client confirms version 7 when current is 8 | No approval created for version 8 |
| Edit data post-approval | Change quantity/supplier after approval | Old approval invalidated; cannot dispatch using that approval |
| Two concurrent commands | Synchronize timing of two dispatch requests | Only one business operation created |
| Same key, same data | Resend when previous response was lost | Returns result or status of same operation; no new operation |
| Same key, different data | Change payload while keeping key | Conflict rejected; new content not executed |
| Different key, same business op | Send same request/version with new key | State invariant and business key still block second operation |
| Duplicate event | Deliver same ordering outcome multiple times | No repeated side effects or state corruption |
| Mismatched event | Outcome has valid operation-ID format for a different request | Does not complete current request; trace recorded for investigation |
| Partner succeeds, local timeout | Simulate lost response after external effect | Retry/reconcile under same operation; do not arbitrarily create new order |
| Mid-flight permission revocation | Alter membership prior to execution | Behavior matches published permission-validity policy |

Tests for constraints, locks, and transactions should run at integration level with an appropriate database. Mock repositories do not prove two competing transactions preserve invariants.

To reproduce contention, use a synchronization barrier in the test suite so both calls reach the critical section together, then inspect committed outcomes and final data. Simply firing two requests quickly in sequence may not exercise concurrency bugs.

HTTP status codes should match the API contract, yet are not the sole proof. A `409 Conflict` response is still a protection failure if the system already called the partner before detecting the conflict.

## 12. Recording sufficient evidence to explain decisions

During investigations, the question is often not merely "who called the endpoint," but "why did the system allow that action?"

A useful business audit event can contain:

- Established actor and tenant context.
- Action, object ID, and business operation ID.
- Before/after state and relevant `businessVersion`.
- Approval ID, policy version, or decision basis.
- Allow/deny outcome and appropriate reason code.
- Server timestamp and correlation ID to link steps.

Distinguish correlation ID from idempotency key: correlation ID helps trace a processing chain; idempotency key identifies retries of the same request within a defined scope. Never assume the two values serve the same purpose.

You do not need to log access tokens or full sensitive payloads to produce strong evidence. Logs also require read/write access controls and tamper detection per system requirements. Trustworthy evidence depends on both creation and storage.

## 13. Applied exercise

An application has these endpoints:

```text
POST  /purchase-requests
PATCH /purchase-requests/{id}
POST  /purchase-requests/{id}/approve
POST  /purchase-requests/{id}/dispatch
```

Current data includes `createdBy`, `tenantId`, `total`, `currency`, `status`, and `approvedBy`. After approval, the creator can still edit quantities. The retry worker dispatches orders using a fresh UUID on every rerun.

Perform the following steps on paper or in your design:

1. List fields the client may propose and fields only the server may establish.
2. Write the authorization condition for the approve command covering tenant, relationship to request, and limit.
3. Add binding between the approval record and the approved content.
4. Identify the atomic operation needed when transitioning to order dispatch.
5. Define the business key for the dispatch operation and how that ID is preserved across retries.
6. Write one test using a stale approval after quantity edit and one test for two concurrent dispatch commands.

Self-assessment hints:

- Design does not treat `approvedBy` or `status` in the request body as authorization grounds.
- Material content edits invalidate prior approvals under a consistent rule.
- Dispatch decision binds to the exact version and a stable operation.
- Idempotency mechanism remains subject to permission checks and does not replace business invariants.
- Timeout behavior is framed around "unknown outcome," with concrete retry/reconciliation paths.

## 14. Key takeaways

Trust in workflows must have source, scope, and lifetime. Valid login, data sitting in a database, or messages from an internal network are all insufficient to conclude a business action is permitted.

A well-protected workflow connects three things: **the rules to uphold**, **evidence for the current decision**, and **enforcement mechanisms that keep rules true under contention or retries**. State machines define paths; object-level authorization defines who may walk them; versioning, transactions, data constraints, and idempotency keep those decisions true during execution.
