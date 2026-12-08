# Business logic security vocabulary

## 1. Objectives and how to read

A team can all say "valid request" while meaning different things: the API developer means well-typed JSON, the tester means access permission, and the business owner means an order eligible for payment. Without shared vocabulary, a syntax check is easily mistaken for full workflow protection.

This lesson belongs to the **Business Logic Foundations** chapter and provides vocabulary to describe and protect business rules against abuses such as approval bypass, price tampering, acting on out-of-scope objects, or repeated submissions.

For each term, answer three questions:

1. What does the concept describe?
2. How does it differ from closely related concepts?
3. When designing or testing, what evidence must we observe?

English terms are retained to facilitate reading documentation and technical discussion. Rules in the examples are illustrative assumptions of a store, not universal requirements for all commerce systems.

### Running context

A store lets staff create orders. Prices are established server-side. Discounts over 10% require approval by another authorized person. Only policy-approved orders may initiate payment. After successful capture, the system can issue refunds under published conditions.

Four overarching requirements:

- Users may only act on orders within their granted permission scope.
- Approvals must bind to the exact order content.
- Each payment operation must have a stable business identifier across retries.
- Total confirmed refunds plus amounts reserved for pending refund requests must not exceed captured funds eligible for refund.

## 2. Business logic, rules, and invariants

| Term | Meaning | Example |
| --- | --- | --- |
| **Business logic** | How the system executes domain rules. | Calculating prices, checking discount eligibility, requesting approval, accepting payment. |
| **Business rule** | A statement of what is allowed, required, or prohibited in the business domain. | Discounts over 10% require someone else's approval. |
| **Business invariant** | A condition that must hold at defined times or states, even under errors and concurrent processing. | Sum of refunded and pending-reserved refund amounts does not exceed eligible captured amount. |
| **Constraint** | Condition restricting data or behavior; enforceable in app code, database, or both. | Unique key for payment operation ID within a tenant. |
| **Policy** | Set of rules used to make context-dependent decisions. | Policy defining who may approve discounts, by unit and limit. |

A rule can be expressed as an invariant, yet the two words are not exact synonyms. "VIP customers receive 5% off" is a pricing rule. "Applied discount does not exceed what policy permits" is an invariant that calculation and order-edit flows must uphold.

Database constraints are one enforcement tool. They cannot express every policy on their own, such as "approver must not be the creator" when relationships and permissions span multiple systems.

### 2.1. Writing an invariant clearly enough

For refunds, a useful formulation is:

```text
refundedAmount >= 0
reservedRefundAmount >= 0

refundedAmount + reservedRefundAmount
    <= refundableCapturedAmount
```

Where:

- `refundedAmount`: total of refunds confirmed as succeeded.
- `reservedRefundAmount`: funds set aside for in-progress refunds not yet counted as succeeded.
- `refundableCapturedAmount`: captured funds eligible as refund basis under current policy.
- Values are compared within the same order/payment scope and same currency.

Checking only `refundAmount <= paidAmount` per individual request still allows two individually valid refunds to add up past the limit.

Invariants require **scope**. "Non-negative balance" must specify which account balance, which currency, and whether at commit time or in a display view. Missing scope makes it hard for teams to tell when the rule is truly broken.

### 2.2. Preconditions and postconditions

| Concept | Question | Example for start-payment command |
| --- | --- | --- |
| **Precondition** | What must be true before accepting the action? | Order is approved, approval is still valid, caller has permission to pay that order. |
| **Postcondition** | After the action succeeds, what must be true? | Order is in payment-pending state and has exactly one corresponding payment-operation record. |
| **Invariant** | What must continue holding within the defined scope? | No two active payment operations exist for the same order and content version. |

The postcondition "payment operation created" is not synonymous with "partner captured funds." Name the exact outcome the system actually knows.

## 3. Business logic security and abuse behaviors

**Business logic security** ensures actions still obey permissions, sequencing, and business conditions when callers intentionally pick inputs, call order, or timing to their advantage.

**Business logic vulnerability** is a weakness allowing those rules to be broken. An endpoint does not need syntax bugs or injection to contain a logic vulnerability.

**Abuse case** describes using a legitimate feature to achieve an outcome violating rules. Example: applying a discount right at the approval-exempt threshold, then modifying order value via another update path to receive an above-threshold discount.

**Misuse case** is also used to describe unintended or harmful usage. How "abuse" and "misuse" are distinguished varies across teams; align on usage rather than assuming they are always strictly separate technical categories.

**Business impact** is the measurable consequence: financial loss, improper benefit issuance, unauthorized ordering, excess refunds, or lost reconciliation ability. Impact helps prioritize fixes instead of merely counting buggy endpoints.

Distinguish three statements:

- "The same request can be sent twice" is an observation about communication.
- "Two requests create two capture transactions for the same payment obligation" is problematic behavior.
- "The customer is charged twice" is the business impact.

Not every business bug is an abusable vulnerability. However, if a caller can actively trigger or exploit wrong outcomes to bypass rules, treat it within security analysis.

### Components of a threat scenario

| Term | Meaning in example |
| --- | --- |
| **Asset** | Captured funds, discount budget, inventory, approval decisions. |
| **Actor** | User, employee, service, job, or other caller performing an action. |
| **Threat actor** | Actor aiming to cause harm or abuse features; may be an authenticated legitimate user. |
| **Attack surface** | Entry points able to affect business logic: APIs, imports, admin pages, consumers, jobs. |
| **Attack path** | Sequence: create order → request approval → edit content → pay with stale approval. |
| **Threat modeling** | Analyzing assets, actors, paths, and trust assumptions to find how rules can break. |

A legitimate employee account can still be a threat actor. Do not limit threat modeling to unauthenticated users.

## 4. Identity, permissions, and object scope

### 4.1. Authentication and authorization

**Authentication** verifies a caller's identity or credentials. The result tells the system which principal a request is bound to under the auth mechanism.

**Authorization** decides whether that principal may perform a specific action on a specific resource in the current context.

An authorization decision can be written as:

```text
authorize(subject, action, resource, context)
```

| Component | Meaning | Example |
| --- | --- | --- |
| **Subject / principal** | Identity the system evaluates permissions for. | Employee `staff-28` or payment service. |
| **Action** | Operation to permit or deny. | View order, approve discount, initiate payment. |
| **Resource / object** | Target entity acted upon. | Order `order-913`. |
| **Context** | Additional facts affecting the decision. | Tenant, unit, relation to order, limit, timestamp. |
| **Permission** | Grant defined within a certain scope. | Permitted to approve discounts for sales unit A. |
| **Ownership** | A relationship between subject and object. | Customer who created order or staff member handling case. |

Ownership is one fact used in evaluating permissions, not unlimited authority. An order creator may edit a draft yet must not self-confirm payment.

### 4.2. Roles, attributes, and relationships

- **RBAC — Role-Based Access Control:** grants permissions based on roles, e.g., staff, manager, auditor.
- **ABAC — Attribute-Based Access Control:** evaluates permissions using attributes of subject, object, action, and context, such as unit or limit.
- **ReBAC — Relationship-Based Access Control:** uses relationships between entities, such as user being manager of the unit owning the order.

Approaches can be combined. Holding `MANAGER` role does not prove someone may approve every order in every unit at every limit.

**Tenant** is the isolation domain for a customer or organization in a multi-tenant system. One person can belong to multiple tenants. Selecting a tenant in the UI does not prove membership or permission on the requested object.

**Least privilege** means granting only permissions needed for the task, within appropriate scope.

**Separation of duties** requires risky actions not be completed single-handedly by the same principal in prohibited ways. For instance, the discount requester must not approve that request. Two accounts controlled by the same person can still pose a business issue if policy requires two independent people.

### 4.3. Authorization flaws at different levels

| Term | Typical flaw | What must be verified |
| --- | --- | --- |
| **BOLA — Broken Object Level Authorization** | Swapping order ID in URL to act on an out-of-scope order. | Whether caller has permission on the exact requested object. |
| **BFLA — Broken Function Level Authorization** | Regular staff member can invoke an approver-only function. | Whether caller is permitted to call that function type. |
| **Property-level authorization** | Caller permitted to edit notes can also edit `approvedBy` or `price`. | Which fields caller may read or modify. |
| **Mass assignment** | Binding request body directly to entity, writing sensitive fields. | Only permitted fields enter update operations. |

**IDOR — Insecure Direct Object Reference** is commonly used when a direct reference to an object is exploited due to missing permission checks. It relates to BOLA, though there is no need to force both labels to have identical scope in every taxonomy.

Unpredictable identifiers, including UUIDs, do not replace permission checks. Callers can learn IDs from history, shared links, or another feature.

## 5. Validation, trust boundaries, and authoritative data

**Validation** should specify which layer is being checked:

| Check layer | Passing example | What remains unproven |
| --- | --- | --- |
| Syntax and type | `quantity` is integer; `amount` has money format. | Whether that quantity is allowed to be bought. |
| Value domain | Quantity positive, currency code supported. | Whether caller is permitted to place this order. |
| Data relationships | Item belongs to referenced quote. | Whether quote is still valid at checkout time. |
| Business semantics | Refund does not exceed remaining refundable portion. | Whether invariant still holds under two concurrent requests, if concurrency is unguarded. |

**Trust boundary** is where data or requests cross between components with different authority or protection assumptions: client → API, API → worker, service → service, or partner → webhook consumer.

**Untrusted input** does not mean guaranteed malicious or fake. It means there is not yet sufficient basis to rely on that assertion for the decision at hand.

**Authoritative source** is the designated entity authorized to provide a type of truth. For example, a confirmed price catalog provides selling prices; the order system provides order state; the payment partner provides external transaction outcomes per integration contract.

**Source of truth** is often used with a meaning close to authoritative source. When using it, specify which truth. A service does not automatically hold authority over every field in its payload.

**Canonical data** is a standardized representation agreed upon for comparison, calculation, or identification. Format normalization alone does not make data come from the right source or carry sufficient authority.

Example:

```json
{
  "orderId": "order-913",
  "totalAmount": "1000",
  "approved": true,
  "approvedBy": "manager-01"
}
```

The server may accept `orderId` to know which object the caller wants to act on. It must not treat the remaining three fields as proof that the order was approved for 1,000. Authoritative approver, decision, and total must be established through controlled write paths.

A value read from the database may still have originated from the client. Saving and reading it back does not automatically upgrade its trustworthiness.

## 6. Workflows, states, and state transitions

**Workflow** is a connected sequence or network of actions achieving a business outcome. Workflows can span multiple requests, users, and services.

**State** describes the current business situation of an object, such as `DRAFT`, `APPROVED`, or `PAID`.

**State machine** describes states together with valid transitions among them.

**Transition** moves an object from one state to another due to a valid action or event.

**Guard** is a condition that must hold before accepting a transition.

An illustrative diagram for an order requiring approval:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> AWAITING_APPROVAL: Submit for approval
    AWAITING_APPROVAL --> APPROVED: Valid approval
    APPROVED --> DRAFT: Edit content requiring re-approval
    APPROVED --> PAYMENT_PENDING: Accept payment initiation
    PAYMENT_PENDING --> PAID: Confirm capture succeeded
    DRAFT --> CANCELLED: Cancel
    AWAITING_APPROVAL --> CANCELLED: Cancel
    APPROVED --> CANCELLED: Cancel
```

The diagram shows only part of the workflow. Payment failure, unknown outcomes, reconciliation, and cancellation after payment initiation need separate states or handling flows. Never assume you can safely revert from `PAYMENT_PENDING` back to draft or cancel in every case.

Conditions for `APPROVED → PAYMENT_PENDING` might include:

```text
caller has permission to pay current order
AND approval belongs to exact current content version
AND approval remains valid under policy
AND no active payment operation exists
```

**Workflow bypass** occurs when a caller reaches a state or effect without satisfying mandatory steps or conditions. Example: calling start-payment directly while the order awaits approval.

Endpoint names do not enforce business ordering. Two endpoints `/approve` and `/pay` can still allow bypass if `/pay` does not check state together with approval evidence.

**Terminal state** is a state with no further outgoing transitions in the model under consideration. "Terminal" depends on scope: a `PAID` order may end the payment-capture flow while still starting a separate refund workflow.

## 7. Versions, snapshots, and approval evidence

**Version** identifies a generation of data or a change. Specify whether it is content version, database row version, or policy version.

| Term | Purpose | Example |
| --- | --- | --- |
| **Business version** | Distinguishes content meaningful to a decision. | Changing quantity moves order from version 5 to 6. |
| **Row version** | Detects concurrent writes/conflicts on a record. | Even a status update increments row version. |
| **Policy version** | Identifies the rule set applied to a decision. | Approval decision under limits of `discount-policy-v3`. |
| **Snapshot** | Captures a representation of data at a point in time or version. | Line items, prices, and currency that the approver reviewed. |
| **Stale data** | Data no longer reflecting the version or state required by the current decision. | User approves version 5 when order is already version 6. |

A snapshot is only useful as evidence if its creation source and integrity are controlled. A snapshot is not equivalent to a lock stopping current data from changing.

**Approval binding** in this lesson refers to linking an approval record to the exact object, tenant, and version/snapshot reviewed. This is a descriptive design term, not the name of a single standard mechanism.

```text
approval.orderId == order.id
approval.tenantId == order.tenantId
approval.businessVersion == order.businessVersion
```

Those comparisons are necessary conditions in the illustrative model, not sufficient on their own to prove the approver had permission or the approval has not expired.

If an order is approved at 2 million and then edited to 20 million, an `approved = true` flag cannot capture validity. The design must invalidate old approval or require re-approval of new content under corresponding rules.

**Expiry** refers to time-bounded validity, e.g., a quote valid until a server-checked timestamp.

**Revocation** refers to actively terminating validity of a permission or evidence. Whether revoking an approver's permission invalidates earlier approvals is a business decision to specify. There is no single default answer right for every system.

## 8. Concurrency, race conditions, and TOCTOU

**Concurrency** occurs when multiple execution flows overlap in time. They can act on the same invariant even when running across different services or machines.

**Race condition** arises when outcome correctness depends on how operations interleave, and the design does not adequately control those interleavings.

Example where an order captured 1 million VND, with zero refunded and zero reserved:

```text
R1 reads remaining refundable: 1,000,000
R2 reads remaining refundable: 1,000,000

R1 requests 700,000 refund → passes individual check
R2 requests 700,000 refund → passes individual check

If both are accepted:
  total refund obligation = 1,400,000 > 1,000,000
```

**TOCTOU — Time Of Check To Time Of Use** is the problem that conditions can change between checking them and acting on them. In the example above, the remaining refundable amount R1 and R2 read is no longer a safe basis if reservation is not bound atomically with the check.

One way to express a conditional update:

```sql
-- Illustrative code; exact money types and syntax depend on database.
UPDATE refund_budget
SET reserved_amount = reserved_amount + :amount,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND payment_id = :payment_id
  AND currency = :currency
  AND :amount > 0
  AND refunded_amount + reserved_amount + :amount
      <= refundable_captured_amount;
```

The application must verify that updated rows equal exactly one. The table needs a unique key identifying budget scope, monetary columns must be non-`NULL`, and creating the refund request must be in the same transaction as the reservation. Budget updates must also coordinate with permission and business-state checks.

This SQL illustrates the concept, not the full refund workflow. When the partner confirms refund success, the system moves reserved funds to refunded funds. Only when certain the operation produced no effect does it release the reservation per defined rules.

**Double spending** describes the same spending power/entitlement being used beyond permitted limits. In business examples, this could be spending a balance, refund budget, or single-use coupon across multiple competing effects.

A race condition is one possible cause of double spending. Double spending describes the resource outcome; the two terms are not synonyms.

## 9. Transactions, atomicity, and contention control

| Term | Meaning | Common misconception |
| --- | --- | --- |
| **Transaction** | Group of operations executed under DBMS guarantees. | Does not automatically span HTTP calls to partners. |
| **Atomicity** | Changes in a transaction commit together or roll back per system guarantees. | Does not mean every resource across the entire architecture updates at once. |
| **Consistency** | Must clarify whether referring to data rules, business correctness, or replica sync. | Database does not inherently know business rules unless the app expresses them. |
| **Isolation** | Governs how concurrent transactions observe and affect one another. | Default levels do not necessarily eliminate all concurrency bugs. |
| **Durability** | Committed changes survive per system storage guarantees. | Does not turn business-invalid committed data into valid data. |

Within ACID, these terms are used in the context of transaction guarantees. When saying "consistent data," specify the invariant or consistency type under discussion to avoid ambiguity.

### 9.1. Two common conflict-control approaches

**Pessimistic locking** acquires needed locks before or while reading/editing data, forcing competing operations to coordinate. Example: locking the refund-budget row inside a transaction before checking and reserving.

Locks must cover the exact data upholding the invariant. Locking an order row does not lock quota records in another table. One write path ignoring the locking protocol can break the design's guarantees.

**Optimistic concurrency control** detects that data changed before accepting a write, typically via a version column or conditional update.

```sql
UPDATE orders
SET state = 'PAYMENT_PENDING',
    row_version = row_version + 1
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND state = 'APPROVED'
  AND row_version = :expected_row_version;
```

If updated rows equal zero, the caller must not treat the operation as succeeded. Reload, report conflict, or retry per policy; related business conditions must be re-evaluated on fresh data.

Both approaches require right transaction boundaries and invariants. The word "optimistic" does not mean skipping checks; "pessimistic" does not mean locking everything.

### 9.2. Unique constraints and check-before-write

A **unique constraint** makes the database reject duplicate records under a key.

Example key:

```text
(tenantId, orderId, businessVersion, operationType)
```

can express "one operation record per operation type on this order version." If the business permits multiple payment attempts, distinguish **business operation** from **communication attempt**; never arbitrarily create a new payment obligation per retry.

Key columns need appropriate `NULL` rules, usually `NOT NULL` for business identifiers. Key rules must still permit valid cases the business actually needs.

A `SELECT` seeing absence followed by `INSERT` does not replace a unique constraint under concurrency. Two transactions can both observe absence simultaneously.

## 10. Retry, replay, idempotency, and deduplication

This group of terms is especially prone to being used interchangeably.

| Term | Meaning | Example |
| --- | --- | --- |
| **Retry** | Re-executing a request or communication attempt because the prior one failed or outcome is unknown. | Client resends after timeout. |
| **Replay** | Resubmitting a previously seen message/request; may be normal behavior or intentional abuse. | Reusing a previously accepted refund request. |
| **Duplicate request** | Receiving multiple times content/requests deemed identical under system criteria. | Two requests carrying the same key in the same scope. |
| **Idempotency** | Reapplying the same operation, within defined scope and conditions, produces no extra business effects beyond one application. | Resending start-payment stays linked to the same operation. |
| **Deduplication** | Identifying and discarding/coalescing processing attempts deemed duplicates by a criterion. | Consumer records processed `eventId` to avoid reapplying. |

Idempotency concerns side effects, not requiring every response to be byte-for-byte identical. The first call may return "in progress" and the next return "succeeded" for the same operation while upholding the right business effect.

### 10.1. Idempotency key

An **idempotency key** is an identifier supplied by caller or system to link submissions treated as the same operation within a defined scope.

```http
POST /orders/order-913/payment-operations
Idempotency-Key: pay-order-913-version-6
Content-Type: application/json

{
  "expectedBusinessVersion": 6
}
```

An idempotency contract must specify:

1. Which tenant, caller, endpoint, or operation type scopes the key.
2. How same key with different business payload is handled.
3. How two concurrent requests with the same key are coordinated.
4. How long outcomes and states are retained.
5. Which permissions the caller must hold before retrieving stored results.

A valid key does not grant payment permission. Callers can also send the same business request under two different keys; hence state invariants and business keys must still exist independently.

A **payload fingerprint** detects same key with different content. You must define which content is business-meaningful and how to canonicalize it. A content hash is not proof the caller is authorized.

### 10.2. Event deduplication is not always business deduplication

Two events with different `eventId`s can still request executing the same payment obligation. Deduplicating only by `eventId` will miss this if a producer emits a new event for the same business item.

Conversely, comparing only identical payloads can accidentally merge two legitimate operations of equal value. A stable business identifier such as `paymentOperationId` is needed, not just comparing amounts or JSON strings.

**Exactly-once** is meaningful only when stating the scope and guarantees of the mechanism being discussed. A message broker guarantee or internal unique record does not prove an external partner captures funds only once.

## 11. Side effects, outbox, and multi-system consistency

A **side effect** is an observable state change outside pure computation, such as writing data, debiting balance, creating a partner order, or sending a notification. In integration contexts, distinguish local database mutations from effects in an external system.

A **command** expresses intent requesting an action: "start paying this order." A command can be rejected.

An **event** represents what happened per the publisher's authority: "payment operation created" or "partner confirmed capture." Consumers still must verify origin, schema, scope, and relation to their own data.

Naming an event `PaymentSucceeded` does not prove funds were captured. You must know who has authority to publish that message and what evidence they relied on.

### 11.1. Transactional outbox

**Transactional outbox** is the pattern of writing business changes and an outbound message record inside the same local transaction. Another process reads that record to send messages or call external systems.

```text
Within the same transaction:
  move order to PAYMENT_PENDING
  create payment_operation
  write corresponding outbox entry
  commit

Post-commit:
  worker sends request per payment_operation
  controlled retry if outcome is unknown
```

An outbox prevents situations where state committed but intent to send a message was lost between two independent writes. It does not eliminate duplicate sends. Consumers or partners still need matching duplicate handling.

### 11.2. At-least-once and eventual consistency

**At-least-once delivery** means a message may be delivered repeatedly within the delivery mechanism's guarantees. Consumer designs must anticipate this; never interpret it as "every message arrives only once."

**Eventual consistency** describes that replicas or components can temporarily differ and will converge under system assumptions once updates propagate and finish processing.

For example, an order page might briefly still show "payment pending" after the partner captured funds. Display lag does not mean the system is allowed to create another capture.

A monetary invariant must be upheld at the authoritative decision point, rather than merely hoping all components eventually synchronize.

### 11.3. Compensation, rollback, and reconciliation

| Term | Meaning | Example |
| --- | --- | --- |
| **Rollback** | Abort uncommitted changes of a transaction via database mechanism. | Undo budget reservation if creating refund operation fails in same transaction. |
| **Compensation** | A new business action meant to handle or offset effects of an already-occurred action. | Issue refund after payment was captured but goods cannot ship. |
| **Reconciliation** | Compare data across sources to identify and resolve discrepancies / unknown outcomes. | Query partner by transaction ID after prior call timed out. |
| **Saga** | Organizing multiple local transaction steps across a distributed workflow, with coordination and compensating steps where appropriate. | Reserve stock, charge, create shipment; on step failure, execute corresponding handling actions. |

Compensation does not always restore everything as if it never happened. A sent email cannot be erased from a recipient's memory; a refund can incur processing delays or fees.

**Unknown outcome** is an epistemic state: the system does not know whether an external operation succeeded yet. A timeout tells you only that no response arrived in time, not that the partner didn't execute it.

Under an unknown outcome, keep the operation identifier, use partner idempotency/lookup contracts, and reconcile as needed. Generating a new ID and trying as an independent transaction can double the effect.

## 12. Audit, observability, and handling insufficient basis

**Audit trail** records evidence of actions and decisions: who did what, on which object, under which version/policy, at what time, and with what outcome.

**Observability** helps infer system state and behavior from signals such as logs, metrics, and traces. It supports operations, anomaly detection, and investigations.

**Correlation ID** links processing steps for tracing. **Operation ID** identifies a business operation. **Idempotency key** identifies submissions treated as the same request per contract. They may relate to each other, yet their purposes are not identical.

An approval decision audit trail might contain:

```text
actorId, tenantId, orderId, approvalId
action, businessVersion, policyVersion
previousState, nextState
decision, reasonCode, serverTimestamp, correlationId
```

Complete logs do not replace rejecting unauthorized operations. The audit trail itself also needs appropriate read/write access controls and integrity protection; do not log tokens or unnecessary sensitive data.

**Fail-open** (allowing through when check mechanism fails) and **fail-closed** (disallowing verifiable actions when basis is lacking) describe choices when a protective component errors.

For instance, letting an API proceed with a refund when the authorization service times out is fail-open. The system can reject or hold the request pending decision rather than executing monetary effects.

Fail-closed does not mean assigning "failed" to an external transaction whose outcome is unknown. Distinguish "insufficient basis to permit a new operation" from "unknown outcome of an already-sent operation."

**Rate limiting** controls request frequency or volume within a scope. It reduces high-volume abuse, yet does not replace permissions and invariants. An unauthorized refund is still wrong even if the caller sends only one request per day.

## 13. Testing terms via observable outcomes

**Negative test** verifies the system rejects cases failing required conditions.

**Security regression test** preserves a previously problematic scenario or protection requirement to detect if later changes reintroduce it.

**Concurrency test** actively creates overlapping execution flows to evaluate invariant preservation. Firing two requests sequentially very quickly does not necessarily produce the contention under test.

**Property-based testing** checks a property across many generated inputs over a data domain. Example: across many valid reserve/refund sequences, monetary quantities stay non-negative and totals never exceed limits.

**Model-based testing** uses a behavior model, such as a state machine, to generate or evaluate action sequences. You can verify every payment command from disallowed states is rejected.

The latter two testing approaches can be combined, yet are not synonymous. Both depend on accurate models or properties; generating many cases cannot compensate for defining the wrong rule.

| Term to prove | Test scenario | Evidence to observe |
| --- | --- | --- |
| Object authorization | Tenant A employee uses Tenant B order ID. | Cannot read/edit data; no side effects occur. |
| Transition guard | Pay without valid approval. | No capture operation created, state does not transition improperly. |
| Approval binding | Approve version 5, edit to 6, then pay. | Version 5 approval cannot be used. |
| Atomicity | Inject failure after budget reserve, before creating refund op. | Neither change commits. |
| Concurrency control | Two requests concurrently seek refunds from budget insufficient for both. | Refunded plus reserved stays within allowed limit. |
| Idempotency | Resend same request after lost response. | Still linked to same operation, no extra business effect. |
| Deduplication | Redeliver same success event repeatedly. | Captured/refunded amount not added twice. |
| Reconciliation | Partner succeeds but response is lost. | Re-determine outcome under old operation, never arbitrarily create new obligation. |

Checking HTTP status codes is necessary for API contracts yet insufficient. A denial response still fails to protect the system if money already moved or an outbox already holds an unauthorized command.

Tests for locks, constraints, and isolation must run at an appropriate level with a real database or equivalent integration environment. Mock repositories do not prove database concurrency guarantees.

## 14. Using vocabulary to write a clear bug report

Vague report:

> Payment API is insecure, can be submitted multiple times.

Evidence-backed report:

> When an order is in APPROVED state, two concurrent start-payment requests each create separate operations for the same order and content version. State checks and operation creation are not protected by atomic state transitions or matching business locks. The invariant "at most one active payment operation for this version" is broken, leading to potential double charging if both operations are processed by the partner.

A strong report connects:

```text
Preconditions and actor permissions
    → action sequence / interleaving
    → missing check or mechanism
    → violated invariant
    → observable data and effects
```

Do not label every workflow bug BOLA or call every retry a replay attack. Labels help search and discuss; the specific violated mechanism is what enables designing the fix.

## 15. Vocabulary self-check exercises

### Scenario A: logged in yet able to view someone else's order

A customer logs in validly and swaps `orderId` to read another customer's order.

- Authentication may still be working properly.
- What needs investigation is object-level authorization, commonly described as BOLA or IDOR depending on context.
- Switching from sequential IDs to UUIDs does not fix the root cause of missing permission checks.

### Scenario B: edit price after approval

An employee requests approval for an order, edits quantities, then initiates payment. The system checks only `approved = true`.

- Key terms: business version, snapshot, approval binding, stale approval, and guard.
- The missing invariant is that executed content must have valid approval evidence for the exact version.
- Validating JSON or checking that the caller has an employee role does not prevent misusing stale approvals.

### Scenario C: same key with changed content

A caller reuses an idempotency key, changes the amount, and expects the system to execute the new request.

- A conflict-handling contract between key and payload fingerprint is required.
- A key is not execution permission and cannot bypass business checks.
- If the caller switches to a new key, invariants tied to the business identifier must still block unauthorized effects.

### Scenario D: two refund requests each valid in isolation

Each request seeks 700,000 VND while remaining refundable amount is only 1,000,000 VND.

- Key terms: concurrency, race condition, TOCTOU, reservation, and atomicity.
- Capping each request below 1,000,000 VND does not preserve the aggregate invariant.
- Before the partner returns a definite outcome, never release reservations as if the operation failed.

### Scenario E: partner captured funds but worker timed out

The worker failed to persist the outcome and retries.

- Key terms: unknown outcome, retry, operation ID, idempotency, and reconciliation.
- Local database rollback does not reverse funds the partner already captured.
- Outbox avoids losing send intent; preventing duplicate effects still depends on retry handling and partner contracts.

## 16. Quick reference table of easily confused pairs

| Term pair | Distinction to remember |
| --- | --- |
| Authentication / authorization | Establishing identity / deciding permission within a specific scope. |
| Business rule / invariant | Domain rule / condition that must hold at defined scope and times. |
| Validation / authorization | Which conditions input meets / whether caller may do that to this object. |
| State machine / guard | Valid transition paths / conditions required to traverse each path. |
| Business version / row version | Content on which a decision relies / mechanism detecting record modification. |
| Race condition / double spending | Faulty interleaving / resource consumed beyond permitted capacity. |
| Retry / idempotency | Re-executing / guarantee on effects when re-executing within defined scope. |
| Deduplication / authorization | Detecting duplicates / checking permissions; not interchangeable. |
| Transaction / workflow | Data-transaction scope / process potentially spanning multiple transactions and systems. |
| Rollback / compensation | Aborting uncommitted transaction changes / executing a new business action to offset already-occurred effects. |
| Timeout / business failure | Result not received in time / business basis establishing failure. |
| Correlation ID / operation ID | Linking steps for tracing / identifying a business operation. |
| Audit / enforcement | Recording evidence / directly blocking or restricting behavior. |
| Rate limiting / business eligibility | Controlling volume / verifying business entitlement conditions. |

When discussing a protection, name the **invariant**, **permission scope**, **state/version**, and **effects**. When discussing retries or distributed processing, add the **operation identifier** and **what the system actually knows about the outcome**. Those details turn a generic observation into an enforceable, testable condition.
