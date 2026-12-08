# Business command endpoint: Designing APIs around business intent

In the **API Business Rules** chapter, a business command endpoint is an endpoint that receives a specific business change intent, such as submitting for review, approving, issuing an order, or requesting a refund. The server decides whether to accept that intent by checking permissions, the target object, state, evidence, and related business invariants.

In the business logic security module, this design approach helps avoid turning the API into a tool where the client sets prices, statuses, or approval results on its own. An endpoint named `approve` or `issue-order` is not inherently secure; the guarantee lies in the command contract and how conditions are enforced before producing effects.

This lesson uses the example of issuing an internal purchase order from an approved request. The illustrative workflow allows one request to produce exactly one order; if the business allows order splitting, the deduplication scope and corresponding invariants must be redefined.

After this lesson, you will be able to:

- Turn an ambiguous data update into a command with clear business meaning.
- Design a command's inputs, permissions, preconditions, outcomes, and errors.
- Separate the command, domain decision, persisted data changes, and occurred events.
- Protect execution with transactions, versions, and idempotency.
- Handle asynchronous commands and test shortcut or duplicate-execution paths.

## 1. Why is a status-editing API usually not enough?

Suppose the client sends:

```http
PATCH /purchase-requests/pr-123
Content-Type: application/json

{
  "status": "ORDER_ISSUED",
  "approved": true,
  "total": 1000
}
```

If the server only checks that the caller is allowed to edit the request and then saves the fields, the client can assert on its own that it has been approved and issued. The system does not know which order was created, which content was approved, or which budget was consumed.

A specific command asks a different question:

```text
Issue an order from request PR-123,
based on the specified version and snapshot,
if all business conditions still hold.
```

The result can be creating an order and transitioning the request to a new state, or rejecting without producing any business effect.

Data-update APIs remain suitable for operations such as editing notes or renaming within permitted bounds. There is no need to turn every minor change into a complex workflow. What needs to be clearly separated are actions with distinct permissions, ordering, evidence, or effects.

## 2. A command is an intent, not a fact that has already happened

| Concept | Meaning | Example |
| --- | --- | --- |
| Command | A request for the system to perform an action that may be rejected | `IssuePurchaseOrder` |
| Domain decision | A conclusion that the action is permitted given specific data and conditions | Sufficient permission, matching snapshot, sufficient budget |
| Data change | The updates that need to be saved if the command is executed | Create order, increment version, change request state |
| Event | A fact that has been recorded within the system boundary | `PurchaseOrderIssued` |
| Query | Reading information without requesting a business effect | View order or command processing status |

A client must not send an event named `PurchaseOrderIssued` to a regular API and make the server believe issuance has already occurred. If the system receives reports from external sources, it must verify authority and evidence before reaching the corresponding domain conclusion.

A successful command does not necessarily have a one-to-one relationship with a single SQL statement. It can update multiple required records within the same transaction and record the intent to emit events.

Command design also does not require CQRS, event sourcing, or microservices. A monolithic application with services and a database can still receive, validate, and execute commands cleanly.

## 3. Business example and invariants

Suppose a purchase request has the following states:

```text
DRAFT → PENDING_APPROVAL → APPROVED → ORDER_ISSUED
                         ↘ REJECTED
```

Cancellation or modification edges, if supported, must be defined separately. Within the scope of the issue command, the rules are:

- The subject has permission to issue on the request's exact tenant and department.
- The request is currently `APPROVED`, not merely approved at some point in history.
- The approval decision is still valid under policy and bound to the current snapshot.
- The issuer is different from the approver under the example's separation-of-duties requirement.
- The order content is created from the approved snapshot, not from arbitrary prices or quantities in the request body.
- Required budget or resources are claimed through a consistent mechanism.
- One request has only one order under the chosen model.
- Creating the order, updating the request, and required local data are committed atomically.

`ORDER_ISSUED` here means the internal order has been validly created. It does not assert that the external supplier has received the order, accepted it, or delivered goods.

If the system needs those steps, they have their own operations, states, and evidence. Do not lump every outcome into a single `completed` flag with unclear scope.

## 4. An endpoint contract that expresses the exact intent

Example:

```http
POST /purchase-requests/pr-123/issue-order
Idempotency-Key: issue-pr123-snapshot4-01
Content-Type: application/json

{
  "expectedRequestVersion": 12,
  "expectedApprovedSnapshotId": "snapshot-4",
  "operatorNote": "Issue according to approved content"
}
```

Components of the contract:

| Component | Role |
| --- | --- |
| ID in route | The object the client wants to act on; still requires permission checks |
| Intent `issue-order` | The type of action the server will evaluate |
| `expectedRequestVersion` | Condition on the version the client viewed |
| `expectedApprovedSnapshotId` | The content the client intends to use; must match authoritative evidence |
| `operatorNote` | Data permitted to be proposed, with its own validation |
| Idempotency key | Re-identifies the same intent within the defined scope |
| Actor and tenant context | Authenticated or verified by the server, not decided by the body |

Do not accept `status`, `approvedBy`, unit price, total amount, or tenant for the client to overwrite business grounds. Order number and order ID are generated according to server policy.

A resource-oriented design such as creating an issue-request record can also work. What matters is preserving the command's semantics and conditions, not forcing every URL to contain a verb.

## 5. Required permissions and execution conditions must be clearly separated

A request needs to pass multiple layers:

```text
valid identity and credentials
AND actor is allowed to use the selected tenant
AND actor has permission to issue on that specific request
AND input only contains data allowed to be proposed
AND state, version, and snapshot match
AND approval evidence and guards are still effective
AND post-execution invariants are guaranteed
```

Some confusions to avoid:

- Having permission to read a request does not mean permission to issue.
- Having an issuing role in department A does not grant permission for department B.
- Having approval permission does not replace evidence that the specific request was approved.
- A client sending a syntactically valid snapshot ID does not prove the snapshot belongs to the request.
- A valid CSRF token or signature does not automatically grant all required business permissions.

If permissions depend on mutable data, define the validity boundary. A single `canIssue()` check before the transaction may no longer hold if permission is revoked or the request content changes before commit.

## 6. Keep controllers thin and domain responsibilities clear

A flow can be organized as:

```mermaid
flowchart TD
    H["HTTP: parse schema and authenticate request"] --> C["Build command with verified context"]
    C --> A["Application service: transaction and idempotency"]
    A --> D["Domain policy: permissions, state, snapshot, invariants"]
    D --> R["Repository: scoped and versioned reads/writes"]
    R --> O["Commit order, request, audit, and outbox"]
    O --> V["Response or queryable operation"]
```

The controller should not bind entities from the request body or set `ORDER_ISSUED` itself. The application service orchestrates the write boundary; the policy and domain model decide whether the action is valid.

Repositories need explicit scoping and appropriate conditional updates. Do not let a global helper omit tenant or version simply because the service checked them earlier.

Web, mobile, import, and worker endpoints should use the same domain rules when producing the same effect. Not every path needs the same HTTP adapter, but no path may bypass core guards.

A generic command dispatcher can also work if the set of command types, schemas, and handlers is explicitly defined. Do not accept an arbitrary class name or method name from the client and use reflection to select a privileged action.

## 7. Java illustration: from command to issuance plan

The snippet uses Java 16+ records. `IssuingAuthority` and `IssuableRequest` represent server-verified data. The result is only an internal plan; no order is created until the write transaction succeeds.

```java
import java.util.Objects;
import java.util.UUID;

enum RequestState {
    DRAFT, PENDING_APPROVAL, APPROVED,
    REJECTED, CANCELLED, ORDER_ISSUED
}

record IssueOrderCommand(
        UUID requestId,
        long expectedRequestVersion,
        UUID expectedApprovedSnapshotId,
        String operatorNote) {
}

record IssuingAuthority(
        UUID tenantId,
        UUID departmentId,
        UUID issuerPersonId,
        boolean active) {
}

record IssuableRequest(
        UUID id,
        UUID tenantId,
        UUID departmentId,
        RequestState state,
        long version,
        UUID contentSnapshotId,
        UUID approvedSnapshotId,
        UUID approvedByPersonId,
        boolean approvalEffective) {
}

record OrderIssuePlan(
        UUID tenantId,
        UUID requestId,
        long sourceVersion,
        UUID snapshotId,
        UUID issuedByPersonId,
        String operatorNote) {
}

final class IssueOrderPolicy {
    private IssueOrderPolicy() {
    }

    static OrderIssuePlan prepare(
            IssuingAuthority authority,
            IssuableRequest current,
            IssueOrderCommand command) {
        Objects.requireNonNull(authority);
        Objects.requireNonNull(current);
        Objects.requireNonNull(command);

        UUID issuer = Objects.requireNonNull(authority.issuerPersonId());
        UUID approvedSnapshot = Objects.requireNonNull(
                current.approvedSnapshotId());
        UUID reviewer = Objects.requireNonNull(current.approvedByPersonId());

        require(authority.active(), "ISSUING_AUTHORITY_INACTIVE");
        require(Objects.requireNonNull(authority.tenantId())
                .equals(current.tenantId()), "TENANT_MISMATCH");
        require(Objects.requireNonNull(authority.departmentId())
                .equals(current.departmentId()), "OUT_OF_SCOPE");
        require(Objects.requireNonNull(current.id())
                .equals(command.requestId()), "REQUEST_MISMATCH");
        require(current.state() == RequestState.APPROVED,
                "REQUEST_NOT_APPROVED");
        require(current.version() == command.expectedRequestVersion(),
                "VERSION_CONFLICT");
        require(current.approvalEffective(), "APPROVAL_NOT_EFFECTIVE");
        require(approvedSnapshot.equals(current.contentSnapshotId())
                && approvedSnapshot.equals(command.expectedApprovedSnapshotId()),
                "SNAPSHOT_MISMATCH");
        require(!issuer.equals(reviewer), "ISSUER_REVIEWER_CONFLICT");

        String note = command.operatorNote();
        require(note == null || note.length() <= 500, "NOTE_TOO_LONG");

        return new OrderIssuePlan(current.tenantId(), current.id(),
                current.version(), approvedSnapshot, issuer, note);
    }

    private static void require(boolean valid, String code) {
        if (!valid) {
            throw new IllegalStateException(code);
        }
    }
}
```

`approvalEffective` must be the result of verifying approval evidence against policy, including all required validity conditions; it is not a client-supplied flag or a boolean column trusted without checking its origin.

The snippet does not yet check budget, supplier, line-item details, or transaction execution. Those parts belong to the service and related data. When evidence is missing, production code should return a domain error with clear code and semantics; the exception in the example only illustrates blocking plan creation.

Do not bind the request directly into an authority, request snapshot, or plan. A data type name does not substitute for the authority of the source that produced it.

## 8. Executing the plan and local effects inside a transaction

A complete execution flow might look like:

```text
BEGIN TRANSACTION
  claim processing right for idempotency key
  if same command already succeeded:
    check read permission for result and return stored result

  load and protect request within authorized tenant
  load snapshot and approval decision with matching relationship
  check current permissions, state, version, and invariants
  create issuance plan from authoritative data
  protect budget or required shared resources
  claim budget portion if sufficient under policy
  create order from exact approved snapshot
  conditionally update request to ORDER_ISSUED
  write audit, outbox, and idempotency result
COMMIT
```

A request update can take the form:

```sql
UPDATE purchase_request
SET state = 'ORDER_ISSUED',
    issued_order_id = :server_created_order_id,
    version = version + 1
WHERE tenant_id = :authorized_tenant_id
  AND id = :request_id
  AND state = 'APPROVED'
  AND version = :source_version
  AND content_snapshot_id = :approved_snapshot_id;
```

Exactly one updated row must be verified. If the order is created first and this statement matches zero rows, the transaction must roll back the required local changes, leaving no order without a matching source basis.

A unique constraint such as `(tenant_id, purchase_request_id)` on orders can enforce the example's one-request-one-order invariant. It does not replace permissions or approval evidence, but it helps prevent duplicate creation under concurrency or when another code path handles the same object.

Sending emails or calling the supplier before commit can produce effects for a command that later rolls back. Persist the intent durably and process it after commit using an appropriate protocol.

## 9. Idempotency is part of the command contract

The client might not know the command succeeded if the connection drops after commit. The command must support retries without creating a new order.

A scope can be:

```text
(tenantId, actorId, commandType, idempotencyKey)
```

The fingerprint needs to include meaningful data such as request ID, version, snapshot, and note if the note is part of the recorded intent.

| Situation | Behavior under example contract |
| --- | --- |
| Same key, same committed command | Return the corresponding result; do not recreate the order or consume extra budget |
| Same key but changed request, snapshot, or command content | Reject reusing the key for a different intent |
| Two requests with the same key arrive concurrently | Only one request claims execution; the other receives status or result per contract |
| Different key but request already issued | Do not create a second order; e.g., return domain error `ORDER_ALREADY_ISSUED` |
| Previous attempt rolled back | Do not return a false success from an uncommitted result |

Recognizing a completed replay must happen before re-applying old version guards. If version is checked first, a retry after success will see the incremented version and fail with a conflict even though the original intent already completed.

The replay branch returning the old result must still authenticate and check current read permissions. A key is not an authorization token.

Expiring idempotency keys do not replace long-lived constraints. After a key record expires, request state and business uniqueness must still prevent creating additional orders.

## 10. Versions and shared resources solve different problems

`expectedRequestVersion` detects when the caller is acting on a stale copy. It does not automatically protect every resource the command uses.

For example, two different requests simultaneously issue orders against one department budget. Both have valid versions, yet the combined amount could exceed the budget if both read the old balance.

Shared data must be protected with locks, conditional updates, or an appropriate consistency mechanism:

```text
newCommitment <= availableBudget
total claimed portion does not exceed budget limit
```

Every path that claims, releases, or adjusts budget must participate in the same protocol. Locking the request alone does not lock a shared limit.

Do not automatically read the new version and retry a command against a different snapshot that the user never intended to use. If content changes invalidate the original intent, the user must review and issue a new intent under the contract.

Having multiple roles or sending from another device must also not increase issuance counts or reset quotas. Invariants tied to an object, individual, or organization must be persisted at that exact level.

## 11. Choosing synchronous responses or asynchronous operations

If the internal order is created and committed immediately within the request, you can return:

```http
HTTP/1.1 201 Created
Location: /purchase-orders/po-456
Content-Type: application/json

{
  "orderId": "po-456",
  "sourceRequestId": "pr-123",
  "requestState": "ORDER_ISSUED",
  "requestVersion": 13
}
```

Only return a successful issuance result after commit. The body is constructed from server outcomes, not by echoing input as if it were saved.

If the command requires background processing, you can return `202 Accepted` with a queryable operation:

```json
{
  "operationId": "op-789",
  "state": "PENDING",
  "statusUrl": "/operations/op-789"
}
```

`202` does not assert that the final action succeeded. The operation needs appropriate state, result, error, and read permissions. An operation's state is also neither the request's state nor the supplier's acceptance state.

For background tasks, clearly choose the permission validity boundary. If the initial step only records intent, the worker needs to check policy at execution time; enqueueing before permission revocation does not inherently confer authority. If the system already accepted a previously valid operation, whether to continue or halt must follow the defined operation contract.

## 12. Events and external systems must not turn commands into self-asserted outcomes

After the internal order is created, the system can emit `PurchaseOrderIssued`. The event should reference the appropriate tenant, order, source request, snapshot, and operation.

An outbox ensures the event emission intent is recorded in the same commit as local data. It does not by itself guarantee that consumers or suppliers produce effects exactly once.

Consumers need deduplication, proper object reconciliation, and state application following designed versioning or causal ordering. Never let an old event overwrite newer progress.

When sending an order to a supplier, clearly separate:

```text
internal order issued
send intent recorded
sent, outcome unknown
confirmed by external system
```

A timeout does not prove sending failed. Use the same operation and an appropriate reconciliation mechanism instead of creating a new issuance.

Valid callbacks must be authenticated and matched to a stored operation. A client must not call a result endpoint with `acceptedBySupplier=true` to self-confirm the external stage.

## 13. Errors must accurately express why the command was not accepted

A contract can distinguish:

| Situation | Commonly used API contract representation |
| --- | --- |
| Invalid schema, missing data, or unsupported fields | Input error with a stable code |
| Unauthenticated or invalid credentials | Authentication error |
| Lacks permission for the action | Permission error, with an appropriate resource disclosure policy |
| Object not found in scope | Not found per contract |
| Stale version, wrong state, or already issued | Conflict with a specific domain code |
| Content fails business rules | Domain error code so caller knows what to handle |
| Required dependency temporarily unavailable | Transient error or pending state, never faked as success |

For example, using `409 Conflict` for a body version mismatch is a contract choice. If another HTTP precondition mechanism is used, apply that mechanism's semantics consistently rather than mixing interpretations.

Do not return the entire entity, sensitive snapshots, or cross-tenant details to explain a permission error. Do not map every exception to `200` with a flag that the client has to guess from.

A permission-denied request must not transition the request to `REJECTED`. A technical failure during issuance is also not an automatic business rejection decision; state reflects only what was committed or still requires reconciliation.

## 14. Previews, new commands, and API versions

A preview endpoint can help display issuance eligibility, projected budget impact, or missing conditions. That result is not a permanent license for a later execution.

The command still needs to validate current data at the appropriate boundary. If part of the result must be held, there must be a clearly defined snapshot, expiration, and resource-reservation mechanism.

Do not use `dryRun=false` or `skipValidation=true` sent by the client to select a branch that bypasses guards. Preview and execute can share policy logic, but permissions, effects, and outcomes of each request type must be distinct.

When adding a field to a command, evaluate whether it expands authority. A field like `overrideAmount`, `targetTenantId`, or `approvedSnapshot` can alter security boundaries even if it looks like a convenience parameter.

A generic endpoint accepting `action` still needs per-command schemas, an allowed action set, and full policy enforcement. Renaming `update` to `executeCommand` while still merging the entire payload does not solve the problem.

Legacy APIs, mobile clients, imports, and admin tools must be included in the compatibility plan. Do not keep a direct status-updating endpoint that can produce the same result while bypassing the new command.

## 15. A command endpoint does not prevent all abuse on its own

An authorized command can still be invoked repeatedly across many objects or cause resource exhaustion. Beyond permissions and state machines, consider quotas, rate limits, reservations, and business work scope.

Limits should not rely solely on sessions or endpoint names if one person can use multiple devices, multiple roles, or multiple invocation paths producing the same effect.

Field-level permissions must also be enforced: input only contains data allowed to be proposed, and server-managed fields must not appear via nested structures or aliases. Tenant and actor are verified separately, not taken from a client-supplied complete command object.

If using method overrides or compatibility middleware, the effective method and final route must share the same semantics as the authorization layer. Regardless of how the request is transported, the handler still validates the true issuance action.

Administrative exceptions need bounded actions, reasons, and proper auditing. Broad technical privileges of workers or scripts should not become a way to bypass all business invariants.

## 16. Contract and bypass test matrix

| Test case | Result to preserve |
| --- | --- |
| Valid subject issues an approved request with matching snapshot | One order created; state and version transition consistently |
| User with only read or note-edit permission calls command | No order, operation, or budget claim created |
| Issuer from a different department or tenant | No out-of-scope manipulation |
| Extra `status`, price, or `approvedBy` sent | Does not control authoritative data |
| Request is still draft, pending approval, or rejected | Cannot skip the approval step |
| Expected snapshot does not match approved content | No order created from an unapproved combination |
| Issuer is also the approver | Blocked under the example's independence policy |
| Has approver role but no approval evidence for the object | Role is not treated as a substitute for a decision |
| Related resource belongs to another tenant | No cross-scope data linkage |
| Calling legacy endpoint, import, or worker producing the same effect | Preserves the same invariants or follows explicitly authorized exceptions |

Each negative case needs proper fixtures and positive control cases. If a request fails schema validation or the request does not exist, the resulting error does not prove permission or state guards are working.

Verify against an independent business specification rather than reading the code's own state map or policy and repeating it as expected output.

## 17. Testing transactions, retries, and outcome explainability

| Scenario | Invariant or behavior to preserve |
| --- | --- |
| Same key sent twice after commit | Same result; no extra order created or budget consumed |
| Same key but changed snapshot or request | Rejected as a different intent |
| Different key for an already-issued request | Uniqueness and state prevent creating a second order |
| Two commands with the same version run concurrently | Only one mutually exclusive decision commits |
| Two requests compete for the last budget portion | Shared limit is not exceeded |
| Permission revoked or request changed between check and write | Behavior matches the designed validity boundary and version |
| Failure after order creation but before state update | Required local changes roll back consistently |
| Commit succeeded but response was lost | Caller can safely retry or query the result |
| Outbox or callback redelivered | Effects do not repeat outside policy |
| Supplier received request but connection timed out | Reconcile the same operation; do not assume no effect occurred |

Inspect before-and-after data including request, snapshot, order, budget, operation, outbox, and success audit. When external boundaries exist, capture calls using a fake provider or an appropriate independent test mechanism.

Concurrency tests require controlled execution schedules and realistic persistence mechanisms. Mock repositories or two sequential requests do not prove locks, uniqueness, and rollbacks hold under contention.

Audits should link actor, tenant, command type, key or command ID, target object, snapshot, version, order, operation, and related events. Command ID explains the intent; event ID identifies the emitted fact. Do not use the two concepts interchangeably as proof of outcome.

Do not log credentials, tokens, or full sensitive payloads just to trace an execution. Distinguish blocked requests, accepted intents, and committed effects.

## 18. How to design a business command endpoint

1. Name the intent after the business action and define its exact effective outcome.
2. List actors, object-level permissions, source states, guards, and post-operation invariants.
3. Design narrow inputs with required references and preconditions; separate actor context and entity from the body.
4. Choose transaction boundaries, versioning, and protection for shared resources.
5. Define idempotency scope, fingerprint, replay, and behavior when a different key hits an already-processed object.
6. Produce result data and events from committed changes, never from client-claimed conclusions.
7. Choose synchronous responses or asynchronous operations with clear state semantics.
8. Design errors, previews, external side effects, and reconciliation under the same contract.
9. Test bypasses, wrong scope, wrong snapshot, retries, contention, and all paths producing the same effect.

A business command endpoint is valuable when an intent is turned into an outcome through verifiable conditions. Clear contracts, object-level permissions, and consistent commit boundaries prevent clients from turning a data update into an unauthorized approval or business execution.
