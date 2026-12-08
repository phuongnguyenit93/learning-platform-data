# Optimistic version checking

## Lesson objectives

Optimistic version checking is a mechanism that allows a change to be applied only when the current data version still matches the version on which the operation was based. If the data has changed, the system reports a conflict instead of silently applying a decision computed from a stale state.

In business logic security, this mechanism helps prevent lost updates, approving content different from what was viewed, and applying an operation after the business state has already transitioned. Protection effectiveness depends on the version covering the right data to protect and every write path obeying the same rule.

After this lesson, you can:

- Identify the gap between reading, checking, and writing data.
- Design atomic update statements with an expected version.
- Combine versioning with object-level permissions, state machines, and transactions.
- Determine when a single record's version is insufficient to protect multi-record invariants.
- Distinguish conflicts requiring user review from errors that can be safely retried.
- Test concurrency using controlled execution schedules.

## 1. Problem: a decision valid on stale data may be wrong at write time

Suppose a draft order has a line item with quantity 2, total amount 200,000, and `version=9`.

Two requests both read this state:

- A wants to change quantity to 4 and calculates a new total of 400,000.
- B wants to change quantity to 5 and calculates a new total of 500,000.

If both update only by ID, the later write can replace the result of the earlier write without knowing another change occurred.

| Time | Request A | Request B | Stored state |
|---|---|---|---|
| T1 | Read quantity 2, version 9 | | Quantity 2, version 9 |
| T2 | | Read quantity 2, version 9 | Quantity 2, version 9 |
| T3 | Write quantity 4 | | Quantity 4 |
| T4 | | Write quantity 5 | Quantity 5; A's change goes undetected |

This is a form of lost update. The business impact can go beyond a single field: totals, purchase limits, approval decisions, or attached documents may no longer correspond to what the user viewed.

With version checking, both requests must supply `expectedVersion=9`. One request updates successfully and increments the version to 10. The other no longer satisfies the condition and must receive a conflict.

This mechanism does not decide whether A or B deserves priority. It ensures two intents based on the same version do not silently overwrite each other.

## 2. Core principle: compare and update in the same atomic operation

A check in application code is not enough:

```text
current = read order
if current.version == expectedVersion:
    update order by ID only
```

Data can change after the `if` statement and before the update statement. Put the version condition inside the write operation itself:

```sql
UPDATE purchase_order
SET note = :validatedNote,
    version = version + 1
WHERE tenant_id = :authenticatedTenantId
  AND id = :orderId
  AND status = 'DRAFT'
  AND version = :expectedVersion;
```

Parameters must be bound via parameterized queries; never concatenate user strings directly into SQL.

- Exactly 1 row updated: write conditions matched for that execution.
- 0 rows updated: at least one condition no longer holds or the object is outside query scope.
- Never drop the version condition and re-run the same change to "fix" a 0-row result.

An updated row count of 1 does not yet mean the whole business operation committed. If the transaction fails later, the change and version must roll back together.

When using a finite integer type for version, enforce an overflow-prevention policy. Never allow the counter to wrap back to old values or be reset by imports, data-fix scripts, or recovery processes.

## 3. Identify which data must be protected by version

The version should represent the scope on which the business decision depends. That scope is typically an aggregate: a set of data with invariants that must be maintained together.

For example, an order contains:

```text
PurchaseOrder
    tenantId
    status
    totalAmount
    version
    OrderLine[]
        productId
        quantity
        unitPriceSnapshot
```

If an approval decision relies on the line items and total amount, every change affecting that data must change the order's version or a snapshot explicitly linked to that version.

| Change | Must it affect the version protecting order content? |
|---|---|
| Changing quantity, product, or applicable price | Yes |
| Adding or deleting a line item | Yes |
| Transitioning `DRAFT` to `SUBMITTED` | Yes |
| Changing supporting approval documents | Yes, or changing a snapshot identifier checked alongside version |
| Updating technical metadata not affecting decisions | Depends on model; version can be separated if invariants are preserved |
| Changing data outside the aggregate, like shared project quota | Requires a separate protection mechanism for that external data |

Avoid having an API path that updates lines and increments the version while an import job or admin script modifies lines directly without changing the root version. Otherwise, an approver may see an unchanged version even though the actual content changed.

For a screen aggregating multiple sources, the order's own version does not automatically cover price lists, access permissions, project quotas, or stock. Determine which data is frozen as a snapshot and which must be re-checked at write time.

## 4. Request contract: version expresses a condition, not permission

A quantity-update command may look like:

```json
{
  "orderId": "1be70a4e-1fcb-42a0-a06e-863c75b716f8",
  "lineId": "f8098811-d13e-46d9-890f-aa93639dd046",
  "newQuantity": 4,
  "expectedVersion": 9
}
```

The server must still determine the tenant from the authenticated context, check permission to edit the order, and verify the line belongs to the exact order.

`expectedVersion` has three properties to preserve:

1. It describes the version the caller relied upon.
2. The server compares it against actual data rather than using it to set the current version.
3. It is not a secret, signature, access right, or proof that the user actually read the content.

A user sending the right version of an out-of-scope order must still be rejected. A user sending a huge version must not make the counter jump to that value. Missing version must also not be interpreted as skipping the check for an operation requiring this condition.

If an HTTP API uses `ETag` and `If-Match`, design a validator matching the protected resource or representation and map it accurately to the write condition. Do not use an ETag that fails to cover changed data and assume it equals a business version. Version in the body can be used if that is the chosen contract; different call paths must share consistent semantics.

## 5. Preserve the version the user relied upon

A common mistake is reading the latest data and replacing the caller's expected version:

```text
client sends expectedVersion = 9
server reads version = 10
server uses version = 10 to write an intent computed from version 9
```

This makes the update statement look safe while hiding the conflict the user needs to know about.

A valid flow is typically:

1. Receive the expected version from the command and validate type and range.
2. Read data within the authorized scope.
3. If the read snapshot differs from expected version, stop or enter an explicitly designed merge workflow.
4. Check permissions, state, and calculate new values from trusted data.
5. Write with the original expected version condition.
6. If the write does not update exactly one record, roll back and report an appropriate conflict or scope error.

Checking at step 3 fails fast. The write condition at step 5 remains mandatory because data can change between those two steps.

If an operation is designed as an intent that can be recomputed on a fresh state, retrying must re-read, re-check, and recompute all related parts. It is not an exception permitting overwrites using results computed from an old snapshot.

## 6. SQL example: updating quantity and total in one transaction

Assume the server has validated the quantity, looked up the exact line item, and calculated the new total under the order's pricing policy. Monetary values must never be taken arbitrarily from the request.

```sql
BEGIN;

UPDATE purchase_order
SET total_amount = :serverCalculatedTotal,
    version = version + 1
WHERE tenant_id = :authenticatedTenantId
  AND id = :orderId
  AND status = 'DRAFT'
  AND version = :expectedVersion;

-- Application code must verify exactly 1 row updated.
-- If not met: ROLLBACK, do not proceed with dependent changes.

UPDATE order_line
SET quantity = :validatedQuantity
WHERE tenant_id = :authenticatedTenantId
  AND order_id = :orderId
  AND id = :lineId;

-- Application code continues to verify exactly 1 row updated.

INSERT INTO order_audit (
    tenant_id, order_id, actor_id, event_type, from_version, to_version
) VALUES (
    :authenticatedTenantId, :orderId, :authenticatedActorId,
    'QUANTITY_CHANGED', :expectedVersion, :expectedVersion + 1
);

COMMIT;
```

The SQL block illustrates the sequence of operations; comment lines do not automatically implement rollback. The service must inspect update counts, catch errors, and control the transaction accordingly.

Conditions for the example to protect data:

- Every path modifying related content participates in the order's version mechanism.
- The line item is verified to belong to the exact order, and updating the line, total amount, version, and audit occur in the same transaction.
- Permission policies are enforced within the proper scope; tenant filtering does not substitute for edit permission checks.
- `serverCalculatedTotal` is computed from data protected by the version or from separately controlled dependencies.
- If any error occurs after updating the order, the transaction rolls back both the version and the business data.

Updating the root first establishes the right to execute this write by version before applying dependent changes. That does not replace checking invariants on the resulting state, such as total amount or total quantity limits.

## 7. Java example with JDBC: mandatory updated row count check

The following Java 17 snippet illustrates the data-writing layer, not a complete endpoint. `ValidatedChange` is a plan created by the service after authorization and business checks; never bind `newTotal` or `tenantId` directly from user request input into this record.

For this example, the total amount has been computed from the order content snapshot matching `expectedVersion`. Other dependencies, if any, must be protected separately by the service.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.UUID;

public final class OptimisticQuantityWriter {
    public record ValidatedChange(
            UUID tenantId,
            UUID orderId,
            UUID lineId,
            long expectedVersion,
            int newQuantity,
            BigDecimal newTotal) {}

    public static final class OptimisticConflict extends RuntimeException {
        public OptimisticConflict() {
            super("ORDER_UPDATE_CONDITION_FAILED");
        }
    }

    private static final String UPDATE_ORDER = """
            UPDATE purchase_order
            SET total_amount = ?, version = ?
            WHERE tenant_id = ? AND id = ?
              AND status = 'DRAFT' AND version = ?
            """;

    private static final String UPDATE_LINE = """
            UPDATE order_line
            SET quantity = ?
            WHERE tenant_id = ? AND order_id = ? AND id = ?
            """;

    public static long applyInTransaction(
            Connection connection, ValidatedChange change) throws SQLException {
        if (connection.getAutoCommit()) {
            throw new IllegalStateException("An explicit transaction is required");
        }
        if (change.expectedVersion() < 0 || change.newQuantity() <= 0) {
            throw new IllegalArgumentException("Invalid validated change");
        }

        long nextVersion = Math.addExact(change.expectedVersion(), 1L);

        try (PreparedStatement statement =
                     connection.prepareStatement(UPDATE_ORDER)) {
            statement.setBigDecimal(1, change.newTotal());
            statement.setLong(2, nextVersion);
            statement.setObject(3, change.tenantId());
            statement.setObject(4, change.orderId());
            statement.setLong(5, change.expectedVersion());

            if (statement.executeUpdate() != 1) {
                throw new OptimisticConflict();
            }
        }

        try (PreparedStatement statement =
                     connection.prepareStatement(UPDATE_LINE)) {
            statement.setInt(1, change.newQuantity());
            statement.setObject(2, change.tenantId());
            statement.setObject(3, change.orderId());
            statement.setObject(4, change.lineId());

            if (statement.executeUpdate() != 1) {
                throw new IllegalStateException("Expected line is not writable");
            }
        }

        return nextVersion;
    }
}
```

Binding UUIDs with `setObject` depends on driver capabilities and chosen column type. If the database stores UUIDs in another type, use the corresponding mapping; never fall back to SQL string concatenation.

The caller must manage the transaction and never return success before commit:

```text
open connection and start transaction
try:
    load data, verify permissions, and build valid plan
    nextVersion = applyInTransaction(connection, plan)
    write audit, idempotency result, and outbox if needed
    commit
    return success result with nextVersion
catch any error invalidating the operation:
    rollback
    classify error for response or retry
```

If updating the order line fails after the root already incremented its version, never catch the error and still commit the root. Similarly, a framework with transaction management must be configured so conflict exception types actually trigger rollback per its contract.

The example intentionally keeps reading and business decisions in the service. The repository performs conditional writes; it does not self-heal conflicts by reading a new version and writing back.

## 8. Combining with state machines and approval decisions

### 8.1. Version and state have different responsibilities

The condition `status='DRAFT'` answers: does the current state permit editing?

The condition `version=:expectedVersion` answers: is the data still at the exact version this intent was based on?

An order may go through:

```text
DRAFT, version 9
    -> SUBMITTED, version 10
    -> DRAFT, version 11
```

The final state is still `DRAFT`, yet an edit request from version 9 is stale. Checking state alone would miss this cycle. This resembles the ABA problem: the observed value returns to what it was before, while intermediate history changed.

Version must keep incrementing across state transitions; never reset it to 0 when returning a record to draft.

### 8.2. Approval must bind to viewed content

An approval operation may require:

```sql
UPDATE purchase_order
SET status = 'APPROVED',
    approved_by = :authenticatedApproverId,
    version = version + 1
WHERE tenant_id = :authenticatedTenantId
  AND id = :orderId
  AND status = 'SUBMITTED'
  AND version = :reviewedVersion;
```

The server must also verify approval permission, requester–approver separation of duties if applicable, and other business conditions. If the updated row count is not 1, do not create an independent successful approval record outside the transaction.

`reviewedVersion` is only useful if it covers the content the approver viewed. If replacing an attachment does not change the version or associated snapshot, the statement above can still approve content different from what was viewed.

The approval decision should record the approved source version or snapshot, not only the final state. The new version after state transition and the content version evaluated for approval must be clearly distinguished in the audit log.

## 9. Access permissions can also change concurrently

Data version checking does not automatically protect permissions. For example:

```text
T1: service reads delegate's permission, finds it valid
T2: administrator revokes delegation
T3: service updates order with matching version
```

If delegation permissions are not within the order's version scope, the version condition does not detect the change at T2.

The system must define clearly when permission decisions take effect and the corresponding consistency mechanism. Depending on policy, check permissions within the write condition, check an authorization revision, or coordinate locks or transactions with permission data.

An earlier permission read inside the same transaction does not by default resolve every revocation schedule. Inspect the isolation mechanism and how permission revocation paths participate in the same rules.

Do not promise "revocation takes effect right up to commit" if the implementation only uses a permission snapshot read at the start. For background tasks and delayed commands, decide whether to re-check permissions at execution time per business policy.

## 10. Limitation: per-record version does not automatically protect multi-record invariants

### 10.1. Write skew example with shared budget

A project has 100 units of remaining budget. Two requests create spending commitments:

- A creates an item of 80 on document A.
- B creates an item of 80 on document B.

Both read the current total commitment as 0. Each request modifies a different document with different versions, so individual version checks can both succeed. Total commitments then become 160, violating the 100 limit.

This is a form of write skew: transactions write to different records yet jointly break an invariant computed over a shared dataset.

Adding `version` to each document cannot solve this if requests do not contend on a condition covering the shared budget.

### 10.2. Choose an appropriate control boundary

| Approach | Protection mechanism |
|---|---|
| Versioned budget aggregate | Every commitment change must conditionally update the shared budget root in the transaction |
| Conditional balance update | Increase utilization only if the post-change total does not exceed the limit |
| Shared resource lock | All write paths read and update the invariant under the same locking convention |
| Stronger isolation | Design transactions to detect invalid schedules and handle rollback/retry |
| Appropriate storage constraints | Use constraints for invariants directly expressible in the schema |

Example of a conditional budget update:

```sql
UPDATE project_budget
SET committed_amount = committed_amount + :amount,
    version = version + 1
WHERE tenant_id = :authenticatedTenantId
  AND project_id = :projectId
  AND version = :expectedBudgetVersion
  AND :amount > 0
  AND committed_amount + :amount <= limit_amount;
```

Creating the document and increasing the commitment must occur in the same transaction. Monetary values must use suitable types and units, with range-overflow validation per implementation.

If the invariant is "only one open request" or "do not insert another when a matching record already exists," it also involves the appearance of new records. Versions of already-read rows do not automatically detect all row insertions. Use unique constraints, a shared root, or a control mechanism matching that invariant.

## 11. Optimistic checking does not mean lock-free

The name "optimistic" describes assuming conflicts are rare and confirming conditions at write time. It does not mean the database uses no internal locks.

A conditional `UPDATE` can still wait for another transaction holding the needed resource. Outcomes may be a successful update, zero matching rows, a timeout, or another concurrency error depending on the DBMS and isolation level.

Therefore, the service needs to handle both business conflicts and transaction errors. Do not assume all contention manifests solely as an update count of 0.

| Property | Optimistic version checking | Pessimistic locking |
|---|---|---|
| Coordination style | Read, then confirm version at write time | Acquire resource access before the protected work |
| Cost under low contention | Often convenient for short operations | May hold locks longer if processing scope is wide |
| Under frequent contention | Produces many rollbacks or review prompts | Can cause waiting and lock contention |
| Protecting intent from stale screen | Expected version expresses the condition explicitly | Short transaction locks do not cover user think time |
| Multi-record invariants | Requires correct version boundaries | Requires correct resource and locking conventions |

Expected version from the caller can be combined with in-transaction locking to protect complex invariants. Both mechanisms solve different parts of the problem.

Never hold database transactions or locks open while a user reads a screen, waits for approval, or makes a long network call.

## 12. Conflicts and retries: preserve business intent

### 12.1. Cases that require user review

Do not automatically swap versions and replay operations whose decisions depend heavily on a snapshot:

- Approving a viewed total amount or document.
- Overwriting a multi-field form.
- Replacing business content or evidence.
- Setting an absolute value based on an old choice.

In such cases, return a conflict and let the caller reload data, inspect differences, and submit a new intent if desired.

### 12.2. Cases that can be recomputed

An intent like "add one unit" can be designed to recompute on the new state. However, retrying must re-check permissions, state, price, limits, and all related dependencies.

Even addition is not automatically safe: adding one unit may exceed stock, order limits, or alter the total amount that the user needs to confirm.

Retries should have a maximum count or duration, suitable backoff, and must not retain results computed from a failed snapshot. If contention persists, return a clear status or redesign the contention boundary.

### 12.3. Transaction retry differs from human decision retry

A deadlock or serialization error may require re-running the entire transaction per the database contract. That does not permit silently accepting a new version on the user's behalf.

When re-running, the original `reviewedVersion` condition must still be preserved. If content changed, the retry must end in a business conflict rather than applying the approval decision to new content.

External effects like sending email, payments, or publishing messages must not run repeatedly inside a retry loop. Use an outbox and deduplicating consumer to decouple side effects from transaction attempts.

## 13. Version checking and idempotency complement each other

These two mechanisms answer two different questions:

| Mechanism | Question |
|---|---|
| Version checking | Is the data still in the state this intent relied upon? |
| Idempotency | Has this request already produced its business effect earlier? |

Suppose a request using version 9 commits and increments version to 10, but the response is lost. If a retry only checks version 9, the caller receives a conflict even though the original operation succeeded.

With an idempotency key, the service can recognize the same operation and return the committed result after verifying scope, result read permission, and fingerprint.

A design must ensure:

- The idempotency key has an appropriate scope, such as tenant, operation type, and object.
- The fingerprint covers meaningful content, including expected version if version is part of the intent.
- Same key with changed quantity or expected version is treated as a fingerprint conflict, not silently reinterpreted.
- The idempotency outcome is recorded consistently with data changes.
- Two concurrent requests with the same key produce an effect only once, via a unique constraint or equivalent mechanism.
- Retrying an already-succeeded operation does not reapply it or revert data to an old result after subsequent changes.

After a user reviews and decides to edit on a new version, that may be a new intent requiring a new key per the API contract. Never alter the version in the fingerprint while keeping the old key to bypass a conflict error.

## 14. ORMs, bulk updates, and easily overlooked write paths

Many ORMs support version fields and optimistic locking checks. When using them, understand precisely when write statements execute and when conflict errors surface: it may be at flush or commit time, not necessarily on property assignment.

Points to control:

- Never return success before required flush/commit has completed.
- Never swallow optimistic locking errors and proceed to commit part of the business work.
- Never assume a bulk update or native SQL automatically applies the same version mechanism as normal entity updates.
- Never let a mapper overwrite an entity's version field just because the request contains a similarly named field.
- When writing from a stale DTO, retain the version condition the DTO represents, rather than loading the latest entity and applying the entire DTO over it.
- After updates bypassing ORM tracking, handle cache or persistence context state appropriately to avoid reusing stale snapshots.

Imports, background jobs, internal APIs, support tools, and operational scripts can all break guarantees if they modify related data without updating the version in the proper scope.

If the system restores an old data backup, never reuse identifier–version pairs in a way that makes stale requests valid again. Continuously increasing revisions or a new generation identifier may be needed depending on design. Never use limited-resolution timestamps as if they reliably distinguish every update.

## 15. Error responses and audit

A conflict error can be structured as:

```json
{
  "code": "STALE_ORDER_VERSION",
  "message": "The order has changed. Please reload before continuing.",
  "expectedVersion": 9,
  "action": "RELOAD"
}
```

Only return current data, current version, or diff content if the actor is permitted to read them. A 0-row update does not prove the object exists at another version: it could also be a wrong tenant, deleted, or no longer in an allowed state.

HTTP status codes must follow the API contract. If using HTTP preconditions like `If-Match`, the response should match those precondition semantics; if using business commands with version in the body, the service can define a conflict response with a stable error code.

Successful audits should record:

- Tenant, object, and actor from trusted context.
- Operation type, source version, and result version.
- Business change or related snapshot.
- Request ID, required idempotency info, and commit timestamp per design.

Successful audit records must be consistent with the transaction producing the effect. If the transaction rolls back, do not leave an independent record claiming the change succeeded.

Conflicts can be tracked in observability streams or a separate audit with a clear failure status. Avoid logging full sensitive payloads just to diagnose contention, and do not treat every conflict as an attack: many cases are normal user activity or background jobs.

## 16. Deliberate concurrency testing

### 16.1. Minimal test schedule

An integration test against lost updates should create two truly independent transactions:

```text
Prepare DRAFT order, version 9.

A reads snapshot version 9.
B reads snapshot version 9.
Sync point: allow writing only after both have finished reading.

Have A and B execute the UPDATE with expectedVersion = 9.
Winning transaction commits.
Remaining transaction rolls back on conflict or corresponding contention error.

Re-read in a fresh transaction and verify final state.
```

Do not place a barrier requiring both `UPDATE` statements to finish before allowing the winning transaction to commit. The other transaction may be waiting on the winner's lock, causing the test itself to deadlock.

Do not use two sequential calls on the same connection as proof that concurrency was tested. Also do not rely on a random `sleep` as the sole mechanism to create the target schedule.

### 16.2. Logic abuse and deviation test matrix

| Scenario | Outcome to observe |
|---|---|
| Two commands editing same order, same version | One valid change applied; the other does not overwrite |
| Two commands editing two different lines sharing root version | Aggregate scope respected; no wrong total from two stale snapshots |
| Version matches but caller lacks permission | No data changed or out-of-scope snapshot leaked |
| Missing version or out-of-contract range | Rejected before creating effects |
| Sending a very large version | Server version not set to client value |
| Editing in `DRAFT` concurrently with submission | Outcome obeys a valid state machine ordering |
| State transitions `DRAFT -> SUBMITTED -> DRAFT` | Command from old version is still rejected |
| Evidence file changes before approval | Old decision does not approve new content |
| Root update succeeds while line update fails | Rolls back root, version, audit, and related effects |
| Two different documents sharing a budget | Total commitments do not exceed invariant, not just per-document version checks |
| Permission revoked while command is processing | Behavior matches published permission consistency policy |
| Response lost after commit, then retry with same key | Returns consistent previous result, creates no second effect |
| Retry with same key but changed expected version | Fingerprint conflict per idempotency contract |
| Bulk update or import alters content | Snapshot-protecting version is updated properly |
| Deadlock or serialization failure | Rolls back and retries per policy; no duplicate off-transaction effects |
| Version near numeric type limit | No overflow or wrapping back to an old version |

Beyond responses, verify line counts, total amount, state, version, idempotency records, and audit/outbox per design. Returning the right error while data was partially modified is still a failure of the protection mechanism.

## 17. Common design mistakes

| Implementation | Why it is insufficient | Fix |
|---|---|---|
| Read version, compare via `if`, then update by ID only | Gap exists between check and write | Put version inside atomic write condition |
| Fetch latest version when client sends stale version | Turns conflict into silent overwrite | Keep original condition or merge under explicit policy |
| Increment version without checking expected version | Maintains history counter without blocking stale commands | Compare and increment in the same operation |
| Version only root while editing child rows directly | Snapshot changes without changing version | All invariant-affecting changes must follow shared convention |
| Treat matching version as sufficient authorization | Outsiders might still guess or read version | Enforce object-level and tenant permissions |
| Use only per-row version for shared quotas | Fails to detect write skew across different rows | Protect the shared resource or invariant |
| Retry by swapping expected version while reusing old calculation | Intent and data no longer share the same snapshot | Re-read, re-check, and recompute or require re-confirmation |
| Separate audit and business updates without coordination | Can record false success or lose trace | Shared transaction or consistent coordination design |
| Equate version with idempotency | Fails to distinguish stale command from retry of succeeded command | Use both for their separate responsibilities |

## 18. Applying to a new business operation

Before adding optimistic version checking, explicitly establish:

1. Which intent is being protected, and which data snapshot does it depend on?
2. Which record or aggregate owns the version, and which write paths must change it?
3. Which tenant, object, state, and version conditions does the atomic write check?
4. How are non-version dependencies—such as permissions, limits, or shared resources—protected?
5. When 0 rows are updated or a transaction fails, how does the system roll back and classify the outcome?
6. Which conflicts require review, which can recompute, and how does idempotency handle lost responses?
7. Which tests prove two concurrent requests cannot violate the invariant?

Optimistic version checking works when the version accurately represents decision data, conditions are verified inside the write operation, and dependent changes live within a consistent boundary. It enables the system to reject stale intents predictably instead of letting random execution order dictate business outcomes.
