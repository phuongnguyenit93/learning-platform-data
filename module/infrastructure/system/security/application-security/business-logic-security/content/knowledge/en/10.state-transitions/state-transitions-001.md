# Allowed transition map: map of valid state transitions

In the **State Transitions** chapter of the business logic security module, an allowed transition map defines which state an object may transition from, which state it may transition to, and through which action. This is the foundation for preventing approval bypasses, out-of-order execution, and abuse of different APIs to drive data into rule-violating states.

A correct map only solves the structural part of the business flow. To protect the entire operation, the application must also verify permissions on the specific object, business conditions, consistency under concurrent requests, and how repeated requests are handled. This lesson connects those elements through a purchase request example.

After this lesson, you will be able to:

- Translate a process description into a set of states, actions, and allowed edges.
- Distinguish valid edges from execution permissions and conditions allowing an edge to occur.
- Design action-oriented APIs so the server decides the target state.
- Use transactions, version checks, and idempotency to protect state transitions.
- Build test cases that intentionally take invalid paths.

## 1. Why can a `status` field become a vulnerability?

Suppose an application allows users to send a request:

```http
PATCH /purchase-requests/pr-123
Content-Type: application/json

{
  "status": "APPROVED",
  "approvedBy": "manager-7",
  "amount": 1000
}
```

If the server maps these fields directly onto the object and saves it, the requester can mark their own request as approved. Simply hiding everything except a "Submit for approval" button in the UI does not stop a user from calling the API with another tool.

Even a fix stating "only users with a manager role may set `APPROVED`" is still insufficient. A manager might approve a request belonging to another unit, self-approve their own request, or approve an incomplete draft. Another API might also modify the amount after approval.

The question that needs to be answered is:

> For this specific object, in its current state and version, is this actor allowed to perform this action to produce that outcome?

State is server-managed data. The client expresses intent through an action; the client must not write the proof that the intent has been fulfilled.

## 2. Model: states, actions, edges, and conditions

Let:

- `S`: the set of known states.
- `A`: the set of known actions.
- `T`: the set of allowed edges, with `T ⊆ S × A × S`.

An edge has the form:

```text
(source state, action, target state)

(PENDING_APPROVAL, APPROVE, APPROVED)
```

In this lesson, each `(source state, action)` pair has at most one target state. If an action has multiple business outcomes, the selection conditions must be explicitly modeled or split into separate events; do not let the ordering of `if` statements decide this accidentally.

The acceptance condition for an operation can be expressed as:

```text
accept(actor, object, action, context) if and only if:
  a corresponding edge exists in the map
  AND actor is authorized to perform action on that exact object
  AND all guards for the edge evaluate to true
  AND the post-operation state satisfies business invariants
  AND the check and persistence are not invalidated by a concurrent update
```

A **guard** is a condition that must be true to traverse an edge, such as the request still being within the approval deadline. A **business invariant** is a rule that must always hold in the relevant states, such as an approved request having approval evidence bound to the exact approved content.

A pragmatic breakdown:

| Component | Question to answer | Example |
| --- | --- | --- |
| Transition map | Does the flow have this edge? | `DRAFT` does not have an `APPROVE` edge |
| Object-level authorization | Who is allowed to traverse this edge on this object? | The approver must have permission scope over the request's unit |
| Guard | Which conditions must hold at execution time? | The amount is within the actor's approval limit |
| Invariant | After the operation, what must remain true? | Approved content is not silently altered |
| Consistency mechanism | Does the conclusion remain valid under concurrent requests? | Only one update from the same version is committed |

Do not stuff all of these conditions into a role matrix and treat that matrix as the entire protection mechanism.

## 3. Running example: purchase request

Consider a **single-level approval** workflow with predefined rules:

- The creator drafts the request and submits it for approval within their organization.
- The approver must have authority over the request's unit, sufficient approval limit, and must differ from the creator.
- Upon submission, the content is frozen into a data snapshot used for approval. The amount is computed by the server from pricing data and applicable rules, without trusting a total amount field declared by the client.
- After approval, procurement staff may issue an internal purchase order from the exact approved content.
- Within the scope of this example, rejected, cancelled, or ordered requests cannot be reopened. To make edits after submission, the user follows a process to create a new request or a separately designed revision workflow.

States:

| State | Meaning | Terminal state in this model? |
| --- | --- | --- |
| `DRAFT` | Draft being prepared | No |
| `PENDING_APPROVAL` | Content frozen and awaiting approval | No |
| `APPROVED` | Approved, order not yet issued | No |
| `REJECTED` | Rejected by an authorized person | Yes |
| `CANCELLED` | Cancelled by the creator at an allowed stage | Yes |
| `ORDERED` | Internal purchase order successfully created | Yes |

"Terminal" is a property of the process being modeled, not a universal rule for every enterprise. If an organization allows revoking approvals, cancelling orders, or reopening requests, the corresponding actions, permissions, guards, and effects must be added.

In this example, `ORDERED` only asserts that an order has been created in the internal database. It does not assert that an external supplier has received the order or delivered the goods.

## 4. Write the allowed edge table before writing endpoints

| Source | Action | Target | Actor and permission scope | Key guards and effects |
| --- | --- | --- | --- | --- |
| `DRAFT` | `SUBMIT` | `PENDING_APPROVAL` | Creator, matching organization | Complete data; valid server-computed total amount; freeze submitted content snapshot |
| `DRAFT` | `CANCEL` | `CANCELLED` | Creator, matching organization | Record canceller and cancellation timestamp |
| `PENDING_APPROVAL` | `APPROVE` | `APPROVED` | Authorized approver for this object | No self-approval; within limit; within approval deadline; record approval evidence for the frozen content |
| `PENDING_APPROVAL` | `REJECT` | `REJECTED` | Authorized approver for this object | No self-processing as approver; rejection reason provided |
| `PENDING_APPROVAL` | `CANCEL` | `CANCELLED` | Creator, matching organization | Cancellation wins the concurrent update before another edge commits |
| `APPROVED` | `ISSUE_ORDER` | `ORDERED` | Staff authorized to issue orders for this object | Approval evidence matches content; create a single internal order from the request |

Every source–action pair not appearing in the table is rejected. For example:

- `DRAFT + APPROVE`: bypasses submission for approval.
- `PENDING_APPROVAL + ISSUE_ORDER`: bypasses approval.
- `REJECTED + APPROVE`: unauthorized resurrection of a rejected request.
- `ORDERED + ISSUE_ORDER`: creates additional orders via a new execution.
- `APPROVED + CANCEL`: no post-approval cancellation flow exists in this model.

There is no rule saying "if in some state, transitioning to any validly named state is allowed." The existence of a target state in an enum does not mean an edge leading to it is permitted.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: SUBMIT
    DRAFT --> CANCELLED: CANCEL
    PENDING_APPROVAL --> APPROVED: APPROVE
    PENDING_APPROVAL --> REJECTED: REJECT
    PENDING_APPROVAL --> CANCELLED: CANCEL
    APPROVED --> ORDERED: ISSUE_ORDER
    REJECTED --> [*]
    CANCELLED --> [*]
    ORDERED --> [*]
```

Arrows to or from `[*]` only represent the start and end points of the diagram. They do not automatically create a "reset state" API. The diagram helps visualize the flow; the edge table provides conditions that the drawing cannot fully express.

## 5. Design action-oriented APIs

Instead of an API that arbitrarily updates `status`, you can expose endpoints:

```http
POST /purchase-requests/pr-123/submit
POST /purchase-requests/pr-123/approve
POST /purchase-requests/pr-123/reject
POST /purchase-requests/pr-123/cancel
POST /purchase-requests/pr-123/issue-order
```

Example approval request:

```http
POST /purchase-requests/pr-123/approve
Idempotency-Key: 8b12b1ed-example-key
Content-Type: application/json

{
  "expectedVersion": 7,
  "comment": "Approved as submitted"
}
```

The endpoint determines that the action is `APPROVE`. The server obtains the approver's identity from the authenticated context; loads the object within the permitted organization scope; reads the state and version from storage; and derives the target state from the map.

The input DTO only contains fields that the user is authorized to propose. Fields such as `approvedBy`, `approvedAt`, `tenantId`, `approvalSnapshotId`, `orderId`, and `status` are not freely updatable data. If selecting a working organization is supported, the server must still verify membership and permission scope for that selection.

The client sends `expectedVersion` to state that the user is acting on the version they viewed. This value is a condition to check, not a new version for the server to write into the database.

A generic endpoint accepting `action` can also be safe, provided it only accepts a predefined set of actions and invokes the same enforcement mechanism. Separate endpoint names do not by themselves make the flow secure.

## 6. Representing the map in Java

The following snippet represents only the source–action–target relationship. It uses enums, records, and an immutable map; records require Java 16 or later.

```java
import java.util.Map;
import java.util.Objects;

enum RequestState {
    DRAFT,
    PENDING_APPROVAL,
    APPROVED,
    REJECTED,
    CANCELLED,
    ORDERED
}

enum RequestAction {
    SUBMIT,
    APPROVE,
    REJECT,
    CANCEL,
    ISSUE_ORDER
}

record Edge(RequestState source, RequestAction action) {
    Edge {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(action, "action");
    }
}

final class AllowedTransitions {
    private static final Map<Edge, RequestState> TARGETS = Map.ofEntries(
        Map.entry(
            new Edge(RequestState.DRAFT, RequestAction.SUBMIT),
            RequestState.PENDING_APPROVAL),
        Map.entry(
            new Edge(RequestState.DRAFT, RequestAction.CANCEL),
            RequestState.CANCELLED),
        Map.entry(
            new Edge(RequestState.PENDING_APPROVAL, RequestAction.APPROVE),
            RequestState.APPROVED),
        Map.entry(
            new Edge(RequestState.PENDING_APPROVAL, RequestAction.REJECT),
            RequestState.REJECTED),
        Map.entry(
            new Edge(RequestState.PENDING_APPROVAL, RequestAction.CANCEL),
            RequestState.CANCELLED),
        Map.entry(
            new Edge(RequestState.APPROVED, RequestAction.ISSUE_ORDER),
            RequestState.ORDERED)
    );

    private AllowedTransitions() {
    }

    static RequestState targetFor(
            RequestState current, RequestAction action) {
        RequestState target = TARGETS.get(new Edge(current, action));
        if (target == null) {
            throw new IllegalStateException("Transition is not allowed");
        }
        return target;
    }
}
```

`targetFor()` does not verify permissions and does not mutate the object. Do not call this method and treat its return value as authorization to persist data. In a real application, use domain errors with stable codes instead of generic exceptions and map those errors to the system's API contract.

Do not use enum `ordinal()` to allow "forward-only" progression. Workflows have cancellation branches, rejection branches, and potentially recovery steps; enum declaration order does not represent business rules. Nor should you allow self-transitions from a state to itself by default: such an execution could still create another order, deduct money, or emit an event a second time.

## 7. Permissions and guards must be bound to the object being processed

For the `APPROVE` action, checks cannot stop at `hasRole("APPROVER")`:

```text
authorizeApproval(actor, request):
  actor belongs to the organization processing request
  actor has approval permission within request's unit scope
  actor.id differs from request.createdBy
  actor's approval limit covers request's amount and currency

checkApprovalGuards(request, now):
  request is in PENDING_APPROVAL
  request has a valid submitted content snapshot
  request has not passed the approval deadline
  current content matches the submitted snapshot
```

This is pseudocode; how roles, unit scopes, limits, and exchange rates are represented depends on the business model. When comparing limits across different currencies, the system must have explicit conversion rules and exchange-rate lookup timestamps. Do not compare two numbers directly while ignoring currency units.

The "no self-approval" check remains necessary when a single user holds both creator and approver roles. Holding multiple roles does not automatically negate segregation-of-duties rules.

The object used for checking must be the exact object the server just loaded and will update. Do not check permissions against a `departmentId` in the request body and then update a record selected by a different ID.

In multi-tenant systems, one query pattern uses both the object ID and the verified organization ID:

```sql
SELECT id, tenant_id, created_by, state, version,
       approval_snapshot_id, amount, currency
FROM purchase_request
WHERE id = :request_id
  AND tenant_id = :authorized_tenant_id
FOR UPDATE;
```

The tenant predicate restricts access scope; fine-grained object-level policies must still be evaluated. Hiding out-of-scope objects with `404` or returning `403` must be consistent with the API contract and resource existence disclosure policy.

## 8. Invariants must cover the approved content

Suppose an approver approves a request for 1 million VND. Later, a detail-editing endpoint allows changing the total amount to 100 million VND while keeping `APPROVED`. No state edge is violated, yet the meaning of the approval is broken.

Therefore, invariants must be explicitly defined:

1. When in `PENDING_APPROVAL`, the request has a frozen content snapshot consisting of items, quantities, unit prices, currency, and other data affecting the approval decision.
2. When in `APPROVED` or `ORDERED`, approval evidence must exist pointing to that exact content snapshot; the approver differs from the creator per the example policy.
3. Content serving as the basis for approval cannot be modified through normal endpoints after submission.
4. When in `ORDERED`, exactly one internal order exists created from the request and the exact approved content snapshot.
5. The request, approval evidence, and order records belong to the same valid organization scope.

You can use an immutable content snapshot with its own ID, or an equivalent content versioning mechanism. If using a hash for comparison, the input data for the hash must be canonicalized and stored from a trusted source; a client-supplied hash does not prove the content was approved.

Distinguish the **approved content version** from the **record's optimistic locking version**. The locking version increments on every record update; incrementing it does not mean the content has been re-approved.

If the business truly allows post-approval edits, an explicit revision workflow is required: invalidate the old approval as appropriate, create a new content version, and go through the mandatory approval steps. Adding a backward edge while keeping all old evidence can open an approval bypass path.

## 9. Checking and persisting within the same consistency boundary

The following pattern is prone to time-of-check to time-of-use bugs:

```text
read state = PENDING_APPROVAL
check that approval is allowed
                 another request cancels the request and commits
write state = APPROVED without checking whether the read snapshot is still current
```

Each individual request appears to traverse a valid edge. The combined result can overwrite a decision already committed by another request.

Two common approaches:

### 9.1. Locking the record within a transaction

Within a transaction, load the record with an update lock appropriate to the database, verify the version the user viewed, evaluate the edge, permissions, and guards, and then persist the state along with related data before committing.

A lock on the request row only protects competing operations that follow the same protocol and data within that lock's scope. If guards depend on shared budgets, inventory, or a permissions table that can change concurrently, a consistency mechanism must be defined for those data sources as well. Locking a single row does not automatically protect the entire system.

Do not keep a database transaction open while waiting for a user to approve or waiting for an external API response. Each action is a short transaction; state is persisted between actions.

### 9.2. Conditional update using version

An SQL pattern for the approve operation:

```sql
UPDATE purchase_request
SET state = 'APPROVED',
    approved_by = :authenticated_actor_id,
    approved_at = :server_time,
    approved_snapshot_id = :verified_snapshot_id,
    version = version + 1
WHERE id = :request_id
  AND tenant_id = :authorized_tenant_id
  AND state = 'PENDING_APPROVAL'
  AND version = :expected_version;
```

Before this statement, permissions and guards must be evaluated against the corresponding trusted data. The `state` and `version` predicates do not replace those checks. Every operation that modifies the related record must follow the version-increment rule; if any write path bypasses the rule, the mechanism has a gap.

- Exactly one row updated: proceed with related changes in the same transaction and commit.
- Zero rows updated: do not conclude the approval succeeded. The object may have changed version, changed state, or no longer be within access scope.
- If a subsequent step such as writing approval evidence or audit fails and is considered mandatory, roll back the entire transaction.

Do not automatically read the new version and silently re-execute an approval decision on different content. The user may need to review the new version before submitting a new intent.

Pessimistic locking, optimistic locking, or a combination of both must be designed consistently with the database and actual write paths. Simply naming a method `approveInTransaction()` does not create a transaction.

## 10. A complete state transition handling flow

The pseudocode below brings these responsibilities together. This is a flow design, not copy-pasteable integration code:

```text
handleCommand(authenticatedActor, requestId, action, command, key):
  validate data structure and supported action set
  determine organization and identity from verified context
  check permission to invoke this action type

  BEGIN TRANSACTION
    acquire claim to process key within organization + actor + operation type scope
    if key already has a completed result:
      check whether request fingerprint matches
      check whether actor is still authorized to view the corresponding result
      return stored result without re-executing the action

    load and protect requestId record within access scope
    check object-level permissions
    check expectedVersion
    derive target from map using current state and action
    check guards and business content snapshot
    create mandatory business data for the edge
    update state and increment version via concurrency-control mechanism
    check/enforce mandatory invariants
    write success audit
    write outbox if external events need to be emitted
    save idempotency result of the operation
  COMMIT

  return committed result
```

If using optimistic locking, the "protect record" step can read the version and then use a conditional update instead of `FOR UPDATE`. What must hold is that decisions are based on valid data and all mandatory changes commit atomically within the chosen transaction boundary.

The idempotency result return branch must also close the transaction properly through the application's transaction management mechanism. On error, roll back and handle per retry policy; do not leave behind a "succeeded" record for an uncommitted operation.

For `ISSUE_ORDER`, creating the order, transitioning to `ORDERED`, writing the audit, and completing the idempotency result occur in the same transaction if in the same database. A unique constraint on the request–order relationship prevents duplicate order creation even if application code has a concurrency bug.

## 11. Repeated requests differ from self-transition edges

Suppose the first `APPROVE` succeeds, but the connection drops before the client receives the response. The client resends the same request.

The map has no `APPROVED + APPROVE` edge. If the server only checks the state, it will return an error even though the original intent was already fulfilled. But if you add a self-transition edge and re-run all effects, the server might create another success audit, notification, or event.

Idempotency solves recognizing the same intent again:

| Scenario | Desired handling |
| --- | --- |
| Same key, same request, previous attempt committed | Return stored result; do not traverse the edge or re-trigger effects |
| Same key but changed object ID, action, or meaningful payload | Reject due to key reuse for a different request |
| Two requests with the same key arrive concurrently | One request wins execution claim; the other waits or receives an in-progress response per the API contract |
| Different key but attempting to create another order for the same request | The map, version control, and unique constraint must still block duplicate execution |
| Previous attempt rolled back before commit | Allow reprocessing per policy; do not return false success |

A key scope could be `(tenantId, actorId, operation, key)`. The accompanying fingerprint must include the object ID, action, and meaningful fields such as `expectedVersion`; the canonicalization scheme must be clearly defined. The database needs a unique constraint to protect claiming the key, rather than just checking "key not seen yet" and inserting across two separate requests.

The server still re-authenticates and checks access permissions for the result when returning an old record. An idempotency key is not an authorization token.

The key retention period must align with how long clients may retry. After the key record expires, state rules and durable business constraints must still prevent duplicate order creation. Do not rely solely on a time-limited key cache to protect a permanent invariant.

## 12. External effects need their own state and evidence

If issuing an order also requires sending it to a supplier, a local transaction cannot automatically roll back effects that occurred in an external system. Avoid designs that "call the supplier first and record the state afterward," expecting every connection error to be safely resolved by retrying.

You can explicitly separate the events:

```text
APPROVED
  --REQUEST_DISPATCH--> DISPATCH_PENDING
  --x do not transition directly to confirmed without evidence

DISPATCH_PENDING
  --DISPATCH_CONFIRMED--> DISPATCHED
  --DISPATCH_FAILED_DEFINITIVELY--> DISPATCH_FAILED
```

This example extends the initial model; the state names are illustrative and must be added to the official map if implemented. `REQUEST_DISPATCH` can write an outbox message in the same local transaction. A worker sends the message with a stable operation identifier; the receiving system needs a corresponding deduplication mechanism or the application must have a way to reconcile.

A timeout only says the outcome is unknown. It does not prove the external side did not execute. When unknown, keep a pending/unknown-outcome state per the model and reconcile, rather than immediately marking a definitive failure and allowing a new operation to be created.

Internal events such as `DISPATCH_CONFIRMED` also have their own actors and permission scopes. Do not expose a public API for users to self-report "confirmed." Callbacks must be authenticated, matched to the exact object and operation, deduplicated, and then routed through the state transition map.

An outbox binds emitting the send intent to the local data commit. It does not by itself guarantee that an external effect occurs exactly once.

## 13. Cover every path that can modify state or related data

Protecting the `/approve` endpoint is insufficient if other write paths remain:

- A generic update API accepting `status` or approval evidence.
- A batch processing feature updating state directly.
- An admin tool with an "edit status" button bypassing the workflow.
- A background worker, event consumer, callback, or sync job skipping guards.
- A detail-editing API changing the amount after approval while keeping the approval evidence.

Valid write paths should share the same domain rule enforcement mechanism. Service or administrator actors must still be explicitly represented; exception overrides, if required by the business, must be an authorized, conditional workflow with separate auditing.

Database constraints add a defense layer:

| Constraint | What it helps protect | What it does not protect by itself |
| --- | --- | --- |
| Status value belongs to a defined set | Prevents storing unmodeled states | Does not know whether the prior edge was valid |
| `version` and conditional updates | Detects updates based on stale versions | Does not check actor permissions |
| Unique order per request | Blocks creating multiple orders from the same request | Does not prove the request was properly approved |
| Foreign keys and proper organizational relations | Preserves data links and org scope when modeled properly | Does not determine approval limits |
| Conditional approval data constraints on approved states | Blocks certain inconsistent data combinations | Does not replace verifying the origin of approval evidence |

An ordinary `CHECK` constraint on the current row does not know the previous state. If edge enforcement is needed at the database layer, a design such as stored procedures or triggers checking old–new values and restricting write permissions is required; do not assume an enum or `CHECK` already does that.

## 14. Auditing to explain who traversed which edge

A state transition audit record should be sufficient to answer:

```text
which object, belonging to which organization
source state, action, target state
performing actor and actor type
before and after versions
content snapshot used as the decision basis
server timestamp, correlation ID, and operation identifier
business reason if required by the action
```

Success audits must be tied to the commit of the business change, via the same transaction or an appropriate durable mechanism. If an audit is written and the transaction rolls back, that record must not be interpreted as evidence that the operation succeeded.

Attempts to traverse forbidden edges can be recorded in security logs with a denied outcome, clearly separated semantically from success audits. Do not log tokens, secrets, or full payloads containing sensitive data solely to trace a state transition.

You can monitor the number of `APPROVE` calls on `DRAFT`, cross-organization access attempts, and abnormal version conflicts. These signals aid investigation; they do not replace rejecting invalid requests at processing time.

## 15. Testing allowed and forbidden paths

### 15.1. Systematically testing the map

With six states and five actions in the example, there are `6 × 5 = 30` source–action pairs. Only the six pairs in the table are allowed; the remaining 24 pairs must be rejected when calling the edge resolution mechanism.

Tests should be based on an independently reviewed business table. If you simply iterate over the very map in code to assert each entry exists, an accidentally added edge can still leave all tests green.

### 15.2. Testing permissions, guards, and effects

| Test case | Required outcome |
| --- | --- |
| Valid approver approves a pending request at the correct version | `APPROVED`, version incremented once, approval evidence matches content |
| Creator who also holds an approver role self-approves their own request | Rejected; state and approval evidence unchanged |
| User with approver role acts on a request outside their organization | Access denied; data unchanged |
| Approver in the right organization but outside the unit scope | Rejected by object-level authorization |
| Amount exceeds limit or violates currency rules | Rejected; no temporary lowering of amount to bypass guards |
| Sending forged `status`, `approvedBy`, or `tenantId` in payload | No field alters server-managed data |
| Editing details after submission via a generic update API | Blocked or routed through the defined revision workflow |
| Issuing an order before approval | Rejected; no order, event, or success audit generated |
| Order write fails after preparing state transition | Transaction rolls back; no orphaned `ORDERED` state remains |
| Same key but changed object or content | Key reuse rejected; new request not executed |

When an operation is rejected, check secondary data as well: purchase orders, approval evidence, outbox, and success audits. Checking only for an HTTP error can miss side effects that already occurred earlier.

### 15.3. Testing concurrency and retries

**Concurrent approval and cancellation:** prepare two requests based on the same `PENDING_APPROVAL` version. Only one request may commit leaving that version. The other request receives a conflict or sees the edge is no longer valid; neither cancellation evidence nor approval effects may coexist as succeeded for the two mutually exclusive branches.

**Concurrent order issuance:** send two requests with different keys on the same `APPROVED` request. The final outcome has only one order linked to the request, one transition to `ORDERED`, and the corresponding mandatory effects.

**Lost response after commit:** let an operation succeed and simulate a lost response. Resend with the same key and same payload; receive the stored result without incrementing the version or triggering effects again.

**Late event:** receive a callback belonging to an old operation after the object has been processed under a new workflow. The system matches the operation identifier and content snapshot, rather than merely seeing a valid event name and updating the state.

Transaction and concurrency cases must be verified at the integration layer against an appropriate database. A mock returning one updated row does not prove locks, unique constraints, or rollbacks work properly.

## 16. Easy-to-miss design flaws

| Practice | Problem | Fix |
| --- | --- | --- |
| Only hiding buttons in the UI | Users can still call APIs directly | Enforce edges and permissions server-side |
| Having a state enum so allowing arbitrary updates | An enum restricts values, not paths | Use an allowed-edge set, default deny |
| Only checking the approver role | Misses owner, organization, unit, and self-approval | Check object-level permissions and segregation of duties |
| Only protecting the `status` field | Approved content can still be edited | Protect both the content snapshot and approval evidence |
| Reading then writing state without concurrency checks | Two decisions based on the same stale data can both succeed | Lock or conditionally update within a transaction |
| Adding self-transition edges to support retries | Effects may run again | Identify intent with idempotency and store results |
| Applying any event with a valid name to the object | Old or forged callbacks can complete the wrong operation | Authenticate source and match operation ID and content version |
| Letting administrators directly edit state | Creates a bypass around invariants | Exception workflow with explicit permissions, guards, and audit |

## 17. Designing a map for your own workflow

Pick an object such as an order, refund request, or entitlement record, and follow these steps in order:

1. List business-meaningful states, starting conditions, and terminal states.
2. Write each edge in the form `source + action → target`; only add an edge when there is a clear business requirement.
3. For each edge, document the actor, object scope, guards, modified data, and effects that must happen atomically.
4. Identify which content becomes immutable after a decision such as approval, payment, or issuance.
5. Choose a concurrency handling strategy and clearly specify responses for stale data.
6. Design retries, idempotency key scope, fingerprints, and durable deduplication constraints.
7. List every write path, including workers, admin tools, batch jobs, and callbacks; ensure they enforce the same rules.
8. Write tests for shortcuts, reversals, repeated calls, wrong permissions, and concurrent execution; verify both state and related effects.

An allowed transition map is valuable when it becomes a contract enforced across every business-changing path. Diagrams describe the paths; permissions, guards, invariants, and commit boundaries make every step along those paths trustworthy.
