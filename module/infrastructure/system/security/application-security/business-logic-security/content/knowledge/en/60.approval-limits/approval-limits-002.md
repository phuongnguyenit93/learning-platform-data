# Quantity approval threshold

## 1. Objectives and scope

In the **Approval Limits** chapter, a quantity approval threshold is a rule that determines which approval steps a request must go through based on business quantity. Examples include allocating a number of devices to a project, issuing inventory from a warehouse, reserving seats for a group, or bulk-creating resources.

A small-quantity request may be processed automatically. Larger requests require an appropriately authorized person or multiple independent approvers. Logic vulnerabilities arise when a user can cause the actual quantity to exceed the evaluated quantity: declaring cartons instead of individual units, splitting a request across multiple lines, changing the quantity after approval, or submitting multiple concurrent sub-threshold orders.

This lesson focuses on protecting business invariants, object-level authorization, approval state, transactions, idempotency, and testing logic attack scenarios. The thresholds and roles used here are illustrative data, not a universal policy for every organization.

After this lesson, learners will be able to:

- Identify the actual quantity that must be compared against the threshold.
- Normalize units and aggregate within the right scope.
- Specify clear threshold policies at boundary values.
- Bind approvals to the exact target object, revision, quantity, and policy.
- Prevent request splitting, duplicate execution, and time-of-check to time-of-use (TOCTOU) data changes.
- Design test cases at both the policy level and business-workflow level.

## 2. Distinguishing approval threshold, authority, and fulfillment capacity

The three concepts below are related but do not replace one another:

| Concept | Question answered |
| --- | --- |
| Approval routing threshold | Does this request require automatic handling, one approver, or multiple approvers? |
| Approver authority limit | Can this specific person approve that quantity within this object's scope? |
| Execution capacity | Is current inventory, quota, or resource budget sufficient to fulfill it? |

A manager authorized to approve 100 devices does not automatically put 100 devices in the warehouse. Conversely, having sufficient stock in the warehouse does not allow skipping approval. Execution conditions must combine permission, approval, state, and fulfillment capacity at the effective time.

An authority limit is also not automatically a consumable balance. "Allowed to approve at most 50 units per request" differs from "allowed to approve at most 50 units total per day." The second case requires period-based aggregation and concurrency control.

Do not arbitrarily combine two people's authority: two people each allowed to approve up to 50 units do not automatically equal one person authorized to approve 100. If policy permits splitting approval responsibility into portions, each portion, accountable person, and total authorized quantity must be explicitly modeled; that is a different mechanism from approving the whole request.

## 3. Choosing the right quantity to compare

### 3.1. Client-submitted quantity is not authoritative

Suppose one case holds 12 devices. A request for 7 cases corresponds to 84 devices. If a threshold of 50 is defined in devices while the backend compares `7 <= 50` directly, the request is routed to a lower approval tier.

```text
requestedQuantity = 7
requestedUnit     = CASE
trustedConversion = 12 DEVICE / CASE
normalizedQuantity = 7 × 12 = 84 DEVICE
```

Conversion ratios must come from an authoritative backend catalog or snapshot. Clients may choose an API-permitted unit, but must not specify `unitsPerCase=1`, alter the base unit code, or declare a favorable conversion factor.

SKU codes and variants matter as well. Two packaging types may hold different item counts. When SKU or unit changes, the normalized quantity and approval plan must be recomputed; never retain the previous result simply because the numeric field entered in the UI did not change.

### 3.2. Aggregating by the right business group

For example, three lines of the same device group with quantities 20, 20, and 20 must be evaluated as a total of 60 if policy applies to the group total. Checking each line individually lets all three pass a threshold of 50.

```text
Q(group) = SUM(normalizedQuantity of all lines belonging to group)
```

The group key must be determined by business rules and may include tenant, operation type, source warehouse, product group, or receiving project. Do not let clients assign different `groupId` values to evade aggregation.

Do not sum incompatible quantities. For instance, 30 devices and 30 GB of storage do not form a meaningful "60 units" unless policy defines a common conversion. A multi-resource request may require a vector of quantities per group, then combine the approval requirements of each group.

When multiple groups produce different approval requirements, do not simply pick a single label string that looks "highest." For example, one group may require an operations manager while another requires a safety reviewer. The final plan must preserve all necessary requirements; high authority in one branch does not automatically cover the other branch.

### 3.3. Data must have a clear value domain

- For indivisible items, accept only positive integers.
- For divisible measured quantities, use integer base units or an exact decimal type with a defined scale.
- Check for overflow in both conversion multiplication and multi-line addition.
- Bound line counts, input magnitudes, and allowed units on the server.
- Do not use binary floating-point numbers for comparisons requiring exactness at boundaries.

Example with integer base units in Java:

```java
// clientQuantity has been validated as a positive integer within API limits.
// unitsPerPack comes from an authoritative catalog, not from the request.
long quantityInBaseUnit = Math.multiplyExact(clientQuantity, unitsPerPack);
long groupTotal = Math.addExact(previousGroupTotal, quantityInBaseUnit);
```

If an overflow occurs, reject the request before creating any business effect. Do not cast or allow large numbers to wrap around to negative or small numbers and continue threshold comparison.

Negative lines or return quantities must not automatically offset newly issued quantities to lower the approval tier. For example, issuing 100 and declaring a return of 90 does not implicitly become an issue request of 10. Returns must be verified independently in business logic, and policy must specify whether gross or net quantity applies. In this lesson's model, issued quantities are summed positively and are not offset by return lines.

## 4. Specifying thresholds and approval plans

### 4.1. Illustrative threshold table

After normalizing a device group, suppose the following policy applies:

| Total devices `Q` | Approval plan |
| --- | --- |
| `1 <= Q <= 10` | May be auto-approved if automatic eligibility conditions are met |
| `10 < Q <= 50` | One team lead with appropriate authority |
| `50 < Q <= 200` | One operations manager and one control reviewer, as two distinct individuals |
| `Q > 200` | Route to special review; standard flow must not execute |

`Q = 10`, `Q = 50`, and `Q = 200` must have one unambiguous interpretation. Frontend using `<` while backend uses `<=` causes display discrepancies; the backend must always decide using the authoritative policy.

Auto-approval is still a conditional decision: right object type, right scope, no risk flags, and no violation of other cumulative limits. A small value does not mean skipping authorization or capacity checks.

### 4.2. An approval plan is more than a tier number

A plan should represent:

```text
decision: AUTO | REQUIRE_APPROVAL | SPECIAL_REVIEW
normalizedQuantity, baseUnit, groupScope
policyId, policyVersion
requiredSlots: role and scope for each required approval slot
distinctApproverRule
requesterCannotApprove
approvalExpiryRule
```

The special-review branch must be represented explicitly. Do not use an empty approver list to mean both "auto-approved" and "no approver tier found." Missing policy or inability to find an authorized approver must place the request into an explicit blocked or escalated state, never convert it into auto-approval.

If one person holds both the operations manager and control reviewer roles, a policy requiring two distinct individuals still allows them to fill only one slot in that plan. Real individuals must be identified via the identity system; two secondary accounts of the same employee must not automatically count as two independent individuals.

### 4.3. Object-level permission and personal limits

Holding a role name does not prove sufficient authority. A person may approve for warehouse A but not warehouse B, or have a personal quantity limit lower than the role's general limit.

For an approval slot, check at least:

```text
matches tenant and object scope
AND has role or permission satisfying the slot
AND personal limit covers the quantity under review
AND delegation relationship is still valid if using delegation
AND does not violate separation of duties
```

For example, a team lead with a max limit of 50 cannot approve a 84-device request. In the illustrative table, 84 is already routed to the operations manager and control reviewer plan; do not try to combine multiple team leads to substitute for that plan.

Delegation must have appropriate scope, duration, and quantity ceiling; a delegate must not exceed the authority permitted by the delegation mechanism. Do not allow a delegation chain or cycle to amplify limits. Service account execution permission also does not make a service account an independent human approver.

## 5. Policy representation example in Java

This example uses Java 17 syntax and routes solely by the normalized device count of **one group**. It does not yet evaluate object permissions, auto-approval eligibility, cross-request cumulative limits, or fulfillment capacity.

```java
import java.util.List;

public final class DeviceQuantityPolicy {
    private static final String VERSION = "DEVICE_QUANTITY_V1";

    public enum Decision {
        AUTO, REQUIRE_APPROVAL, SPECIAL_REVIEW
    }

    public enum Role {
        TEAM_LEAD, OPERATIONS_MANAGER, CONTROL_REVIEWER
    }

    public record DeviceQuantity(long units) {
        public DeviceQuantity {
            if (units <= 0) {
                throw new IllegalArgumentException("Quantity must be positive");
            }
        }
    }

    public record Slot(String id, Role role) {}

    public record Plan(
        Decision decision,
        DeviceQuantity quantity,
        String policyVersion,
        List<Slot> requiredSlots,
        boolean distinctApprovers,
        boolean requesterCannotApprove
    ) {
        public Plan {
            requiredSlots = List.copyOf(requiredSlots);
        }
    }

    public static Plan evaluate(DeviceQuantity quantity) {
        long q = quantity.units();
        if (q <= 10) {
            return new Plan(
                Decision.AUTO, quantity, VERSION, List.of(), false, true
            );
        }
        if (q <= 50) {
            return new Plan(
                Decision.REQUIRE_APPROVAL, quantity, VERSION,
                List.of(new Slot("team-lead", Role.TEAM_LEAD)),
                false, true
            );
        }
        if (q <= 200) {
            return new Plan(
                Decision.REQUIRE_APPROVAL, quantity, VERSION,
                List.of(
                    new Slot("operations", Role.OPERATIONS_MANAGER),
                    new Slot("control", Role.CONTROL_REVIEWER)
                ),
                true, true
            );
        }
        return new Plan(
            Decision.SPECIAL_REVIEW, quantity, VERSION, List.of(), true, true
        );
    }
}
```

The `DeviceQuantity` type helps express unit semantics in code, but does not prove the data source is trustworthy. The backend must still construct it from authoritative normalization results, never directly mapping a client-supplied field named `normalizedQuantity`.

When consuming the result, branch on `decision`. Specifically, `SPECIAL_REVIEW` must block standard-flow execution even though `requiredSlots` is empty. Only with `AUTO`, and after other automatic conditions are met, does the backend record the automatic decision and advance the request to ready.

For multiple groups, a coordination layer builds the overall plan and preserves each approval slot's scope. Do not use this single-group policy to sum all unit types into one number.

## 6. Binding approvals to content and state

### 6.1. Decision data must be versioned

A request should store data such as:

```text
requestId, tenantId, requesterId, requesterPersonId
operationType, sourceId, destinationId
canonicalLines, catalogConversionVersion
normalizedQuantitiesByGroup
requestRevision, contentDigest
policyId, policyVersion, approvalPlanId
state, objectVersion
```

An approval must bind to `requestId`, `requestRevision`, the specific plan and slot, approver identity, permission scope, basis quantity, timestamp, and validity conditions. `contentDigest` helps detect content drift, but must be generated from the backend's canonical representation; a client-sent hash string does not constitute approval evidence.

Attributes affecting permission or routing may all belong in the frozen content: quantity, unit, SKU, group, source warehouse, destination, and operation type. Approving 40 devices from warehouse A is not equivalent to approving 40 devices from warehouse B.

### 6.2. Illustrative lifecycle

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: Submitted and requires approver
    DRAFT --> READY: Meets auto-approval conditions
    DRAFT --> SPECIAL_REVIEW: Exceeds standard flow
    PENDING_APPROVAL --> READY: All valid approval slots filled
    PENDING_APPROVAL --> REJECTED: Rejected
    PENDING_APPROVAL --> CANCELLED: Cancelled
    PENDING_APPROVAL --> EXPIRED: Expired
    READY --> EXECUTED: Valid execution
    READY --> CANCELLED: Cancelled before execution
    READY --> EXPIRED: Expired
    EXECUTED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
```

`SPECIAL_REVIEW` is a blocking point in the illustrative flow. If the product supports continuing from it, a separate plan established by an authorized tier is needed; do not add an endpoint letting users jump directly to `READY`.

Every endpoint must enforce server-side state transitions. Never use client-sent fields such as `approved=true`, `approvalLevel`, `requiredApproverCount`, or `state=READY` as business decisions.

### 6.3. Modifying quantity after approval

Suppose a 40-device request at revision 1 was approved by a team lead. The user changes it to 84 devices and calls execute. If the backend only checks "has one approver", the threshold of 50 is bypassed.

In this lesson's primary model, content is immutable once submitted for approval. If approval-impacting attributes must be edited, create a new revision, recompute the plan, and invalidate approvals that no longer apply. Never retain an approval merely because the new quantity is smaller than the old one; whether approvals can be reused on reduction must be an explicit policy that checks all other attributes as well.

Unit conversions must also stay consistent. If 7 cases were approved as 84 devices, execution must not read a new factor of 24 devices/case and issue 168 devices. Execute according to the approved physical quantity and matching snapshot, or create a new revision if that content can no longer be fulfilled.

### 6.4. Permission and policy changes

The backend selects the policy version at admission; users must not choose an older version with looser thresholds. It must be defined whether open requests keep their locked policy or must be recomputed upon significant changes.

In this lesson's model, the plan version is retained for traceability, yet can still be invalidated by an explicit policy decision. At execution time, approvals must still be valid under the chosen rules, and approvers' current permissions must still satisfy checks if the system applies the rule that authority revocation invalidates existing approvals.

If permissions live in the same database, coordination can use locks or permission versions. If permissions come from an external service, the validity window and revocation mechanism for permission decisions must be defined. Locking the request row alone does not prevent a permission change in another service.

## 7. Preventing request splitting and cumulative threshold bypass

### 7.1. Distinguishing line splitting from transaction splitting

Splitting lines within one request is handled by normalization and group summation. Splitting across multiple requests requires a clearly scoped aggregation policy; fixing line-item addition alone is not enough.

Aggregation scopes may include:

- Same beneficiary or same receiving project, not only the same caller account.
- Same warehouse and same resource group within a period.
- Sub-requests of the same allocation plan or original order.
- Total quantity over a defined time window.

If a limit applies per project, summing by `userId` allows multiple accounts to submit in turns. If a limit applies across an entire order, switching warehouses or using different endpoints must not create unintended independent counters. However, aggregate only along substantiated business relationships; do not assume every similar request is a split attempt.

### 7.2. An admission model with cumulative quantity reservation

Suppose an extended policy uses executed quantity plus reserved quantity for open requests within the same period:

```text
U = executed quantity counted within the period
H = quantity currently reserved for unfinished requests
q = quantity of the new request

approvalBasisQuantity = U + H + q
```

The approval plan for **the new request** is chosen based on `approvalBasisQuantity`. The request stores both its own quantity `q` and the approval-basis quantity, without conflating the two. If this scope uses the threshold table in section 4, the approver's authority must cover the basis quantity per policy, not only the small quantity in the payload.

Within the admission transaction:

1. Lock the aggregation scope record or use an equivalent mechanism.
2. Read `U`, `H`, and verify the request has not already been counted.
3. Compute the plan from `U + H + q` using exact arithmetic.
4. Store the basis quantity, period identifier, plan, and a reservation `q` linked to the request.
5. Increment `H` and commit together with the admitted state.

Upon execution, atomically move the exact `q` from `H` to `U`; the total `U + H` does not increase again. Upon rejection, cancellation, or expiration before execution, release the reservation exactly once. A hard limit, if present, also requires `U + H + q <= hardLimit`; sufficient approval tiers do not override a hard limit.

This is an admission-time routing policy: already-admitted requests keep their basis under the locked validity rules. It does not automatically force every older request to escalate each time a new request arrives. If business rules require re-evaluating the entire open set, invalidation and replanning for that set must be designed explicitly.

### 7.3. Race condition example

Suppose `U = 30`, `H = 0`, and two new requests of 15 devices each arrive. If both read the snapshot 30 and compute 45, both may choose the team-lead plan while the final total is 60.

With serialized admission on the same scope:

| Admission order | Prior state | Basis quantity | Plan under example |
| --- | --- | ---: | --- |
| First request | `U=30, H=0` | 45 | Team lead; reserve additional 15 |
| Second request | `U=30, H=15` | 60 | Operations manager and control reviewer; reserve additional 15 |

The order of the two requests may swap, but both must never receive a basis of 45. A unique constraint on the reservation per request and admission idempotency ensure retries do not increment `H` twice.

A `SELECT SUM(...)` followed by a comparison at an isolation level that does not protect the summed set can miss newly inserted rows between check and write. A per-scope counter row, an appropriate isolation level, or another conflict-control design can be used; the requirement is that evaluation and admitting new quantity share a consistent decision point.

### 7.4. Periods and reservations also require policy

Define which timezone determines the period, whether admission time or execution time applies, and which states are counted. With the reservation model above, define what happens when a request crosses a period boundary: keep accounting in the admission period or transfer to the execution period with fresh evaluation and reservation. Never reset `H` to zero at midnight while old requests can still execute.

Reservations can be abused to lock up quota or push others' requests into higher approval tiers. Appropriate timeouts, creation permissions, caps on open request counts, and total reserved quantity caps are needed. Expiration must release via a safe state transition, not simply via cache TTL eviction.

## 8. Atomic execution and preventing approval reuse

### 8.1. Conditions that must simultaneously hold at execution

In the primary model, a request is executed in full at most once. The backend must verify:

```text
Actor has permission on the exact object.
Request is in READY state and matches the revision.
Normalized content matches the content covered by the plan.
AUTO branch is still eligible, or all approval slots are valid.
Approvals satisfy scope, quantity, distinct-person, and validity rules.
Cumulative reservation is still valid if policy uses it.
Actual resources are sufficient and no hard limits are violated.
The request's effect has never been committed.
```

`READY` is lifecycle metadata, not a reason to skip plan validity checks. If permission was revoked, the plan was invalidated, or the reservation expired, the request must not execute merely because a background worker has not updated the state field yet.

### 8.2. Illustrative transaction flow

The code below is Java-like pseudocode. The repositories and services represent components to implement; the example assumes request data, cumulative quantity controls, and inventory live within the same transactional domain.

```java
return transaction.required(() -> {
    RequestRecord call = idempotency.claimOrLock(
        authenticatedScope,
        command.idempotencyKey(),
        fingerprint(command.requestId(), command.expectedRevision())
    );
    call.requireSameFingerprint(
        fingerprint(command.requestId(), command.expectedRevision())
    );

    AllocationRequest request = requests.lockByTenantAndId(
        authenticatedTenantId, command.requestId()
    );
    authorization.requireCanAccess(currentActor, request);

    if (call.isCompleted()) {
        authorization.requireCanReadResult(currentActor, request);
        return call.storedResult();
    }

    request.requireRevision(command.expectedRevision());
    if (request.isExecuted()) {
        authorization.requireCanReadResult(currentActor, request);
        ExecutionResult original = request.originalResult();
        idempotency.complete(call, original);
        return original;
    }

    authorization.requireCanExecute(currentActor, request);
    request.requireState(READY);

    // Read only quantity and content locked on the server.
    CanonicalContent content = request.canonicalContent();
    request.requirePlanMatches(content);
    policy.requirePlanStillExecutable(request.approvalPlan());
    approvalValidation.requireSatisfiedAndEffective(request);

    Inventory stock = inventory.lockRelevantStock(content);
    stock.requireEnough(content.normalizedQuantities());

    // If admission reservation exists, lock, verify, and move H to U.
    // Do not increment total exposure again; roll back the transaction on error.
    quantityExposure.consumeAdmissionIfRequired(request);
    inventory.allocate(stock, content.normalizedQuantities());

    // Unique constraint on request and business effect type.
    effects.insertUniqueExecution(request.id(), content);
    ExecutionResult result = request.markExecutedAndStoreResult();
    requests.save(request);
    audit.appendExecution(request, result);
    outbox.addUniqueCompletedEvent(request, result);
    idempotency.complete(call, result);
    return result;
});
```

Return success only after commit. If updating stock, transferring counters, recording the effect, or storing the result fails, roll back the entire transaction. Never mark a request executed first and update resources in a separate transaction without an appropriate recovery protocol.

When the plan is no longer eligible, reject creating the effect. If it needs to return to pending approval, perform a controlled state transition with the proper revision; never keep a state update inside a rolled-back transaction and assume it was saved.

### 8.3. Synchronization must cover every write path

Two execute requests with different keys can target the same request. State locks, version checks, and unique constraints on effects must block the second execution. An in-memory cache or in-process flag is insufficient across multiple instances.

Related write paths must use a consistent lock ordering for request, plan, aggregation scope, and resource. When using optimistic locking, conflict on any part must roll back and re-evaluate all conditions; never retry only the stock-deduction statement using an approval read from a stale snapshot.

Cancellation, rejection, expiration, and execution flows must coordinate on the same state and reservation. Only one branch may consume or release the reservation. Once one branch commits, the others must observe the new state and not produce an invalid opposing effect.

### 8.4. Idempotency protects retries, not business rules

| Scenario | Expected handling |
| --- | --- |
| Same key, same content, already committed | Verify read permission and return the original result |
| Same key, different request or revision | Reject with conflict; do not execute new content |
| Same key while previous request is in flight | Bounded wait or return in-progress response per API contract |
| Two different keys executing the same request | At most one effect; the other call receives original result or already-executed response |
| Lost response after commit | Retry does not deduct resources or increment executed quantity again |
| Failure before commit | No successful effect; subsequent attempt must re-read and re-evaluate conditions |

`claimOrLock` must rely on a unique constraint and handle contention, rather than "find-none then create." The transaction pattern above stores the successful result along with the effect; a new claim inside a failed transaction also rolls back. If failures or long-running processing states must be persisted in a separate transaction, a dedicated lifecycle and recovery design is required.

Two distinct requests with identical content may be two legitimate intents. Do not blindly deduplicate by payload alone, yet do not let changing the request ID evade limits by order, project, or period. Business relationships and aggregation counters govern that scope.

When external systems are affected, a transaction annotation does not make two databases or HTTP calls atomic. Command identifiers, intermediate states, deduplication, and reconciliation or compensation mechanisms are required. Outbox events may be redelivered; consumers must not re-apply effects already performed in the original transaction.

## 9. Variant allowing partial execution

Some workflows approve 84 devices total but issue them in two batches of 40 and 44. This is a different model from the single full execution in section 8, requiring separate states and counters.

```text
authorizedTotal = 84
executedTotal   = total quantity successfully executed
reservedForExecution = quantity held for in-flight executions

executedTotal + reservedForExecution <= authorizedTotal
```

Each sub-execution has its own effect identifier and idempotency. Claiming additional execution quantity must update the counter atomically; two concurrent attempts for the remaining balance must not both exceed the authorized total.

The approval plan is selected based on the total 84 and applicable aggregation basis, not by routing 40 and 44 separately as two small requests to lower the tier. With cumulative reservations, each batch transfers only its executed portion from `H` to `U`; the unexecuted portion retains a clear reservation lifecycle.

When cancelling the remainder, release only the unused portion. Never decrement the executed counter merely because the user cancelled the request after a portion was issued. Returns or recalls require physical confirmation and a separate business operation before adjusting policy-allowed figures.

If 40 out of 84 have been issued and the user wants to raise the total to 120, preserve the history of 40 executed, build new content and a new plan for the permitted change. Never reset `executedTotal=0`, never grant a separate 120 authorization while forgetting the prior 40, and never reuse the revision-84 approval for revision 120.

## 10. Abuse scenarios to test

### 10.1. Normalization and threshold boundaries

| Input or scenario | Outcome under illustrative policy |
| --- | --- |
| 0 or negative quantity | Rejected before routing or allocation |
| Fractional value for indivisible devices | Rejected; not silently rounded down |
| 1 and 10 devices | `AUTO` branch, still requiring automatic conditions |
| 11 and 50 devices | One authorized team lead |
| 51 and 200 devices | Operations manager and independent control reviewer |
| 201 devices | `SPECIAL_REVIEW`; not executed via empty approver list |
| 7 cases, 12 devices per case | Evaluated as 84 devices |
| Client changes packing factor to 1 | Client factor ignored; result still based on authoritative catalog |
| Three lines in the same group, 20 each | Summed to 60 and appropriate plan selected |
| Reordering or splitting lines with same physical total | Does not lower approval tier |
| Input causing multiplication or addition overflow | Rejected; does not wrap around to small or negative |
| Issue 100 with unverified return line -90 | Not treated as net issue quantity of 10 |
| Two incompatible unit groups | Evaluated per group and approval requirements combined |

For decimal types, add tests for exact scale, base unit, and near-boundary values. Do not test only clean integers and assume comparisons have no rounding bugs.

### 10.2. Permissions, content, and state

| Attack scenario | Invariant to verify |
| --- | --- |
| Requester sends `approved=true` or `state=READY` | Server rejects these fields as evidence |
| Team lead approves for out-of-scope warehouse or tenant | Rejected by object-level authorization |
| Approver's personal limit is below basis quantity | Does not satisfy slot despite having the right role name |
| Requester self-approves via another role | Does not bypass separation-of-duties constraint |
| One person with two roles tries to fill two independent slots | Counted according to the defined distinct-person rule |
| Resubmitting the same approval multiple times | Does not increase fulfilled person or slot count |
| Approving 40 then editing to 84 | Old approval does not execute the new revision |
| Keeping quantity same but changing warehouse, SKU, or destination | Re-evaluates scope and approval-impacting content |
| Client selects an older policy version | Backend uses the permitted applicable version |
| Expired or invalidated approval | Does not execute merely because state is still `READY` |
| Execute while one slot in plan is missing | No business effect |
| Expired or over-limit delegation | Grants no out-of-scope approval authority |

### 10.3. Aggregation, retries, and concurrency

| Scenario | Required outcome |
| --- | --- |
| Two new requests concurrently check one aggregation counter | Not both admitted based on old total if new total changes plan |
| Multiple accounts submit for the same capped project | All go through the same corresponding business scope |
| Retrying admission with the same key | Does not create another request or increment reservation again |
| Using two different execute keys for one request | Only one effect, one stock deduction, and one `H`-to-`U` transfer |
| Failure after stock deduction but before saving result | Rolls back all writes in the transaction |
| Response lost after commit, then retried | Returns original result; no further execution |
| Cancellation or expiration concurrent with execute | Only one valid outcome; cannot both release and consume reservation |
| Release worker runs twice | Releases exactly once |
| Crossing period boundary with active reservations | Does not lose reservations or silently grant a fresh window |
| Two sub-executions concurrently claim remaining balance | Executed plus reserved does not exceed authorized quantity |
| Replaying completion event | Does not allocate resources or adjust counters again |

Contention tests must actively create overlap between transactions. Sending two sequential requests does not prove concurrency safety. Verify final persisted state: stock or quota, request state, effect count, total executed quantity, reservations, and idempotency result; HTTP success or failure codes alone are not enough.

## 11. Traceability and reconciliation

An approval or execution decision should trace:

- Request, tenant, creator, revision, and related canonical content.
- Input quantity, unit, authoritative conversion factor, and per-group totals.
- Policy version, plan, aggregation basis, and period identifier if applicable.
- Approvers, slots they satisfied, scope, limits, and delegation basis if used.
- Timestamps and reasons for rejection, auto-approval, approval, cancellation, or invalidation.
- Execution effect, actual quantity, reservation changes, and correlation ID.

Do not log access tokens or authentication secrets. Read access to plans, approvals, and audits must also be scoped by tenant and object; an idempotency key must not become a way to read someone else's result.

Signals worth monitoring include many requests just below thresholds, the same beneficiary using multiple accounts, abnormal line splitting, post-approval edits, repeated filling of slots by the same identity, and rising reserved quantities with low execution rates.

Reconciliation can verify that each full-execution request has exactly one effect, each valid approval slot has required evidence, total sub-executions do not exceed authorization, and counters `U` and `H` match ledger records. When discrepancies appear, investigate real-world effects before making audited adjustments; never arbitrarily adjust resources from an unverified snapshot.

## 12. End-to-end walkthrough and self-check questions

Consider a request to issue 7 cases of devices from warehouse A to project B. Each case contains 12 devices, the per-request policy uses the threshold table in section 4, and no additional cumulative threshold applies yet:

1. The backend authenticates the caller, checks permission to request issuance from A to B, and fetches conversion from the authoritative catalog.
2. Normalized total is 84 devices; the backend saves revision 1 content and selects the operations manager plus independent control reviewer plan.
3. Each approver is checked for scope, personal limit, identity, and validity. Approvals bind to revision 1 and the locked plan.
4. If the creator changes to 8 cases, the backend must block modification or create a new revision with 96 and re-process approvals per policy; never reuse the 84 decision as-is.
5. The execute command accepts only identifier and expected revision. The backend reads 84 from frozen data, checks the plan is still valid, and checks stock is sufficient.
6. In the same transaction, the backend allocates 84, records the unique effect, transitions state to `EXECUTED`, and stores the idempotency result.
7. Client loses the response and retries. The backend returns the original result after checking read permission; it does not allocate another 84.
8. A new request for the same order or project must still go through applicable relationship and aggregation rules if the product enforces them; changing the key grants no bypass of those rules.

Before implementation, you should be able to answer:

- Does the threshold compare line count, package count, or normalized physical quantity?
- Who is authoritative for units, conversions, and aggregation group keys?
- Which branch do exact-boundary values enter?
- What limit and scope does each approval slot have; how many slots may one person fill?
- Which changes force a new revision or plan?
- Can splitting across multiple requests, accounts, or endpoints evade total rules?
- At what point is quantity counted toward limits, and when is it released?
- What prevents the same approval from producing two effects across retries or multiple workers?

Quantity approval thresholds are protected when the backend evaluates true business quantity, chooses the right plan, and binds decisions to versioned content. Permissions, state, counters, and effects must be coordinated at appropriate transaction boundaries so request splitting, payload tampering, or concurrent submission cannot cause executed quantity to exceed what was approved.
