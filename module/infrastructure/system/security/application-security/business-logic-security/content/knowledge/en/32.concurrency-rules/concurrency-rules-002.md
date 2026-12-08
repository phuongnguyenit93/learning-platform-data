# Lost update prevention — preventing overwritten updates under concurrent processing

Two requests may both be authorized, both read valid data, and both pass business checks, yet the final result can still be wrong. When both compute from the same stale value and write back, the earlier request's change can be overwritten by the later request. This is a **lost update**.

In the **Concurrency Rules** chapter, this lesson treats lost updates as a business logic security issue. If concurrent operations can exceed inventory limits, drop an amount change, or write back an old state to bypass approval, users can intentionally trigger races to exploit them. Protection must bind reading, authorization, invariant checks, and writing into a conflict-controlled decision.

After this lesson, you can:

- Identify lost updates in read–modify–write operations and distinguish them from other concurrency bugs.
- Use versioning and conditional updates to reject stale underlying data.
- Choose between optimistic locking, pessimistic locking, and atomic updates based on business command semantics.
- Design retries, idempotency, and conflict responses without distorting user intent.
- Test race conditions with controlled execution ordering rather than relying on probability.

## 1. How does a lost update happen?

Suppose a warehouse has 10 available units of a product, with none reserved yet. Two people place orders at the same time:

- Request A reserves 6 units.
- Request B reserves 7 units.

An error-prone approach is to read inventory, check sufficient stock, compute the new numbers in the application, and overwrite the columns with the computed values.

```text
Initial: available = 10, reserved = 0

A reads: available = 10, reserved = 0
B reads: available = 10, reserved = 0

A checks 10 >= 6, computes available = 4, reserved = 6
B checks 10 >= 7, computes available = 3, reserved = 7

A writes available = 4, reserved = 6 and creates a reservation for 6 units
B writes available = 3, reserved = 7 and creates a reservation for 7 units

Final: inventory records reserved = 7,
but two requests were accepted totaling 13 units.
```

A's change was overwritten by B. The inventory columns remain non-negative, so a simple check `available >= 0` does not detect the discrepancy between inventory and accepted reservations.

The execution schedule above illustrates what can happen when the write path does not protect the underlying data that was read. A specific database or isolation level may block, report a conflict, or abort a transaction. The application must understand and handle the actual guarantees of the system in use; never assume every engine prevents this schedule automatically.

### Code pattern prone to overwriting

```java
Inventory stock = repository.find(tenantId, skuId);
if (stock.available() < quantity) {
    throw new InsufficientStockException();
}

long newAvailable = stock.available() - quantity;
long newReserved = stock.reserved() + quantity;

repository.overwriteCounters(tenantId, skuId, newAvailable, newReserved);
```

If the final write only filters by tenant and ID, it does not prove that the read values are still current. Checking proper permission on the SKU also does not prove that the computed data has not been modified by another valid request.

## 2. Why is this a business logic risk?

Lost updates can occur accidentally, or be triggered deliberately using parallel requests, multiple browser tabs, or different write paths such as APIs, imports, and workers.

| Business flow | Stale underlying data | Possible consequence |
|---|---|---|
| Inventory reservation | Available quantity before another reservation | Accepting orders beyond actual stock |
| Editing purchase request | Amount and state before someone else's update | Losing changes or restoring an old state |
| Content approval | Version viewed by the approver | Approving content different from what is currently stored |
| Quota usage | Used amount before another transaction | Accepting total usage over the limit |
| Permission list management | Member list prior to concurrent change | Restoring just-revoked permissions or dropping newly granted ones |

For business logic security, the question is not only "is this request authorized?", but also "on which version of data was this decision made, and is that version still valid at write time?".

### Do not lump all race conditions into lost updates

- **Lost update:** two write paths affect the same data; one overwrites a change based on stale data.
- **Write skew:** two transactions modify different records yet together violate a global condition. Individual row versions may all be valid.
- **Duplicate execution:** the same command is applied multiple times due to retries or duplicate submissions. This is an idempotency problem.
- **Using stale check results:** permissions, state, or relationships change between check and execution. Lost update can be one specific form of this race window, but does not cover all cases.

Proper classification prevents using a `version` column to solve problems outside its scope.

## 3. Identify the unit of data to be protected

Before choosing locks, identify the invariants and the business decision unit.

For inventory of a single SKU:

```text
available >= 0
reserved >= 0

Each accepted reservation must:
  decrease available by exactly quantity,
  increase reserved by exactly quantity,
  create the corresponding reservation record,
  and commit those changes together.
```

For request approval:

```text
The approved content must match the exact content the approver viewed.
An approval decision from an old revision must not be applied to a new revision.
```

"One business object" is not necessarily a single row. A request may consist of a parent row, multiple line items, and supporting documents. If the version only increments when editing the parent row, editing a detail line might not change the version. In that case, checking the parent version does not protect the entire content being approved.

An aggregate can be protected by a shared version-increment protocol for all related changes, by immutable content revisions, or by suitable locking and checks. Crucially, every write path must participate, including imports, background jobs, and admin tools.

## 4. Optimistic locking: write only when the underlying version is unchanged

Optimistic locking allows reading without holding long locks while a user thinks or the application prepares a command. At write time, the system verifies whether the data is still at the version on which the command was based.

For example, the inventory table has:

```text
Inventory
  tenant_id
  sku_id
  available
  reserved
  status
  version
```

Two requests both read `version = 12`. The write statement must include the version condition and increment the version in the same operation:

```sql
UPDATE inventory
SET available = :new_available,
    reserved = :new_reserved,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND sku_id = :sku_id
  AND version = :expected_version;
```

Values are passed as parameters. If A successfully updates from version 12 to 13, B can no longer write with `expected_version = 12`. A's change is not silently overwritten by a stale write.

This is a **compare-and-set** pattern: apply the change only if the comparison value still matches. Reading the version beforehand and then issuing an UPDATE without a version condition provides no equivalent guarantee.

### Must check affected row count

| Update result | Handling |
|---|---|
| Exactly 1 row | Conditions matched; proceed to complete transaction |
| 0 rows | No record matched all conditions; must not report write success |
| More than 1 row when one object expected | Constraint or query bug; roll back and investigate |

A row count of 0 does not by itself prove an authorization error or reveal exactly how the data changed. The record may not exist in the tenant, the version may have changed, or a state condition may no longer hold. Responses must follow policy to avoid leaking out-of-scope objects.

Do not handle conflicts by dropping the `version` condition and retrying. That restores the exact vulnerability optimistic locking is meant to prevent.

### Requirements for the version column

- Version must be managed by the server or database; the client must not choose the next value.
- Every change within the protected scope must change the version.
- Do not reset version to an old value or reuse object identities in a way that makes stale data look current.
- Data type and bounds must prevent overflow; do not allow version to wrap around silently.
- Every write path must check or coordinate with the same mechanism, including direct SQL and bulk updates.

Timestamps with insufficient resolution or clock dependency may fail to distinguish two close changes. Do not automatically treat `updated_at` as a conflict token without verifying the required properties. A consistently managed version counter is usually easier to reason about.

## 5. Mutation commands must carry the version the user viewed

Suppose a user opens request PR-101 at version 12. While they are editing the amount, someone else changes the content to version 13.

If the server receives the old payload and reads the latest version 13 itself to populate the write statement, the request can still overwrite version 13's content. The UPDATE condition then only protects the window from the server's fresh read to the write; it does not protect the intent formed on the version 12 screen.

The update command contract should express the underlying data:

```text
UpdatePurchaseRequest
  request_id
  expected_version = 12
  requested_changes
```

Alternatively, the API can use an ETag with the HTTP `If-Match` precondition. If using this approach, the token must satisfy strong `If-Match` validation semantics and change whenever protected content changes. ETags do not replace tenant and object-level authorization.

When the version mismatches:

- Do not silently apply the stale change.
- Return an appropriate conflict response, such as 409 for a business conflict or 412 when `If-Match` fails.
- Allow the user to reload the new version and compare against their pending edits according to current permissions.
- Allow merging only when the application has explicit rules and re-validates invariants.

If the API requires a version and the client omits it, reject per the API contract. Never default a missing version to mean permission to overwrite the latest version.

### Version is not an authorization credential

Knowing or guessing `version = 13` does not grant permission to edit PR-101. A request must still pass authentication, tenant scoping, object permissions, field permissions, and the state machine. Version is merely evidence of the required concurrency condition, not a secret or password.

## 6. Atomic updates for increment, decrement, and reservation commands

Not every operation needs to read a value, compute in Java, and write an absolute value. For a command meaning "reserve `q` more units from current stock," an atomic UPDATE can be used:

```sql
UPDATE inventory
SET available = available - :quantity,
    reserved = reserved + :quantity,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND sku_id = :sku_id
  AND status = 'ACTIVE'
  AND available >= :quantity;
```

The application must validate that `quantity` is a positive integer within supported bounds before executing the statement. Negative values could invert the meaning of a reservation. Integer overflow risks and corresponding database constraints must also be controlled.

The difference is that subtraction executes against the current value inside a conditional write. Two requests do not both write back two absolute results computed from the old 10. With 10 units and two commands reserving 6 and 7, both cannot be reported successful merely by overwriting counters.

### When is version still needed?

If the command contract requires the exact version the user viewed, add:

```sql
  AND version = :expected_version
```

If the command unambiguously means reserving a quantity against current state, the quantity condition can be the primary concurrency basis for inventory. These two approaches have different semantics; do not omit version merely to reduce conflicts.

For example, an order may also rely on a price quote, item type, or limit policy displayed to the buyer. An atomic inventory update does not prove those other bases still hold. All data underpinning the acceptance decision must be protected.

### What the UPDATE statement does not solve

- It does not automatically authorize the actor on the SKU and corresponding warehouse.
- It does not guarantee that a retried request reserves stock only once.
- It does not create the reservation record and business message in the same transaction.
- It does not protect an aggregate limit spanning multiple other rows.

It is a tool for preventing overwrites and enforcing local conditions, not the entire business workflow.

## 7. Java example: version-conditioned reservation

The snippet below illustrates architectural structure, not a standalone program. Abstractions for transactions, repositories, and policies belong to the application; they do not depict a specific framework API.

This example chooses a command contract with `expectedVersion`. The repository executes the atomic UPDATE from the previous section with version, state, and quantity conditions combined.

```java
ReserveResult reserve(AuthenticatedContext requestContext,
                      ReserveCommand command) {
    commandRules.requirePositiveBoundedQuantity(command.quantity());
    commandRules.requireExpectedVersion(command.expectedVersion());

    return tx.required(() -> {
        AuthContext auth = authority.loadCurrentUnderProtocol(requestContext);
        InventorySnapshot stock = inventories.findInTenant(
            auth.tenantId(), command.skuId())
            .orElseThrow(ResourceUnavailableException::new);

        policy.requireReservePermission(auth, stock);
        if (stock.version() != command.expectedVersion()) {
            throw new InventoryConflictException();
        }
        stockRules.requireActive(stock);
        stockRules.requireEnough(stock, command.quantity());

        int affected = inventories.reserveIfUnchanged(
            auth.tenantId(),
            command.skuId(),
            command.expectedVersion(),
            command.quantity());

        if (affected != 1) {
            throw new InventoryConflictException();
        }

        Reservation reservation = reservations.insert(
            auth.tenantId(), auth.actorId(),
            command.skuId(), command.quantity());
        audit.recordReservation(auth, reservation);
        outbox.appendReservationCreated(auth.tenantId(), reservation.id());
        return ReserveResult.created(reservation.id());
    });
}
```

### Contracts behind the illustrative code

- `AuthenticatedContext` comes from a trusted authentication path; tenant and actor are never taken directly from arbitrary payload fields.
- `findInTenant` scopes the query by tenant and reads authoritative data suitable for the write decision.
- `reserveIfUnchanged` checks tenant, SKU, version, state, and available quantity in the same UPDATE; increments version on success.
- The initial snapshot only enables early evaluation and error reporting. The conditional write statement is what blocks concurrent changes after that read.
- Inventory mutation, reservation record, success audit, and outbox must live in the same transaction. If inserting the reservation fails, the inventory UPDATE must also roll back.
- Do not send notifications or call external services before commit as if reservation were guaranteed complete. The outbox persists work inside the transaction and dispatches after commit.
- Any exception or conflict must terminate the transaction under the proper rollback policy. Never catch an update failure and still commit preceding changes.

This code focuses on lost update prevention; it has not yet implemented an idempotency command ledger. A complete endpoint must add a mechanism to recognize the same already-executed command to prevent a second reservation when the first response is lost.

### Permissions can change independently of inventory version

If permissions rely on membership, roles, or ACLs in another table, the `inventory.version` column does not automatically detect permission revocation. `loadCurrentUnderProtocol` must participate in a suitable permission synchronization mechanism if the product requires commit-time guarantees.

One option is for the business transaction to hold a lock protecting permissions, while permission-revocation transactions acquire a conflicting lock on the same scope until commit. All relevant permission bases must be protected; locking a single row is ineffective if effective permissions can still change through an independent path.

Do not assume adding `lock` or `current` to a method name provides a guarantee. Define precisely which data is protected and whether other write paths follow the same protocol.

## 8. Pessimistic locking: read and decide under a lock

Pessimistic locking holds a lock on data while the transaction checks and updates, forcing conflicting write paths to wait or fail according to database mechanics.

A reference flow:

```sql
BEGIN;

SELECT available, reserved, status, version
FROM inventory
WHERE tenant_id = :tenant_id
  AND sku_id = :sku_id
FOR UPDATE;

-- Check permission, state, and remaining quantity on the locked data.
-- Update counters, create reservation, and write outbox in the same transaction.

COMMIT;
```

Exact locking syntax and behavior depend on the database. During implementation, verify which rows are locked, which operations conflict, timeouts, isolation, and behavior when no row is found.

### Conditions easily overlooked

- Locks must be acquired inside the exact transaction that will write, and held until the transaction finishes.
- After acquiring the lock, use the authoritative data read under the locking mechanism; do not keep computing from a previously cached snapshot.
- Never keep a transaction open while waiting for a user to click confirm or during a long network call.
- When locking multiple objects, use a stable ordering followed by all processing paths.
- Timeouts or deadlocks must never be turned into success. Roll back and apply an appropriate retry policy.

`synchronized` or a mutex inside a Java process only coordinates threads in that process. It does not protect against other instances, workers, admin tools, or direct SQL. Distributed locks also require mechanisms preventing a subject whose lock expired from continuing to write; never replace all data-layer conditions with an external lock flag.

Pessimistic locking can reduce recomputation in contested regions, but increases wait time and deadlock risk. It still requires authorization, state machines, invariants, and idempotency.

## 9. Choose a mechanism based on operation semantics

| Approach | Appropriate when | Things to note |
|---|---|---|
| Optimistic locking via version | Users edit based on a viewed copy; conflicts are infrequent | Must pass the exact underlying version and handle conflicts |
| Conditional atomic update | Increment, decrement, or reservation conditions fit directly in an UPDATE | Still needs a transaction for related changes and idempotency |
| Pessimistic locking | Decisions read multiple coupled attributes and contention needs explicit coordination | Keep locks short, unify ordering, handle deadlocks |
| Stronger isolation or aggregate protocol | Invariants span multiple rows or aggregate queries | Understand actual guarantees, cost, and retryable errors |

Mechanisms can be combined. For example, lock a budget aggregate inside a transaction while also checking the content version the user confirmed. The lock protects ongoing changes; the version preserves the semantics "I only agree to the content I saw."

### Having a transaction does not guarantee lost update prevention

Transactions group changes into a commit or rollback unit. Isolation level and read–write patterns determine which races are prevented.

Do not infer that adding a transaction annotation, using MVCC, or picking a familiarly named isolation level makes all read–modify–write operations safe. Concrete behavior varies by engine and query.

If using serializable and all data affecting the decision is read, checked, and written per contract within that transaction, the database can reject invalid schedules with an error to handle. The application must be ready to re-run the entire transaction when appropriate.

Serializable also cannot know that a payload value came from a screen opened yesterday. If the application accepts a stale absolute value without a version condition or corresponding command rule, a serialized write can still overwrite another user's intent.

### Per-row versions do not protect every aggregate limit

Suppose two people create two different budget reservations. Both read a total used amount of 90 out of a 100 limit, then each inserts a new row of 8. No existing row is overwritten and the two separate version keys do not conflict, yet the total becomes 106.

This is write skew or a race on an aggregate condition, not merely a single-row lost update. A budget row acting as a shared coordination point, an atomic quota allocation operation, appropriate data constraints, or an isolation level providing the required guarantee may be needed.

Locking non-existent rows is also not equivalent to locking an existing row. Do not assume an empty `SELECT ... FOR UPDATE` blocks another transaction from inserting new data; this depends on actual locking mechanics and isolation.

## 10. Retries must preserve intent, not just make the request succeed

When encountering a conflict, two types of commands need different handling.

### User modifies an absolute value

Example: a user opens an amount of 1,000,000 and changes it to 1,200,000. Meanwhile, someone else updated it to 1,500,000 for a new business reason.

Do not read the new version and resend 1,200,000 with that fresh version automatically. That is an application-driven deliberate overwrite, defeating conflict detection for the user.

Return the conflict and support comparison:

```text
Original value the user saw:  1,000,000
Value the user wants to save: 1,200,000
Current value:                1,500,000
```

If merging is permitted, apply only fields the user actually changed under explicit rules, then re-verify field permissions and invariants. Different fields may also interact: independently editing start date and end date can still produce an invalid date range.

### Business command that can be re-evaluated

Example: "reserve 2 more units if currently in stock." If the contract allows evaluating on the new state, the system may perform a bounded retry:

1. Roll back the failed attempt.
2. Re-read authoritative data in a new transaction.
3. Re-check permissions, state, and all related conditions.
4. Apply the same command intent if still valid.
5. Stop when retry budget is exhausted or a non-retryable error occurs.

If the command is bound to a quote or revision the user accepted, do not automatically switch the command to a new revision. Technical retryability does not prove permission to alter business conditions.

Cap attempt counts, duration, and retry pace to avoid amplifying contention. Do not retry authorization errors or invalid data as if they were transient contention. After an error rendering a transaction unusable, start a new transaction instead of continuing in the error state.

## 11. Idempotency and lost update protect two different things

Optimistic locking answers: "is the command still based on a valid version?". Idempotency answers: "was this exact same command already executed?".

Suppose the first reservation committed but the response was lost. The client retries. If the application simply reads the new version and performs the subtraction again, the same purchase intent can reserve stock twice even with no lost update.

A design can store a receipt—a command result record—with a unique key on:

```text
(tenant_id, actor_id, operation, idempotency_key)
```

The receipt must bind to a fingerprint of the business-meaningful payload, including target object, quantity, and important underlying conditions. Same key with different payload must report a conflict, never applying new content under an old command identity.

Claiming the command, mutating inventory, creating the reservation, and saving the successful receipt must be coordinated atomically within the chosen transaction scope. Two concurrent requests with the same key must be coordinated by constraints and a suitable protocol; checking "no receipt yet" and inserting later still races.

When receiving a committed command again, the previous result can be returned if the caller is currently still permitted to view that result. Never re-grant execution permission or leak data merely because a user knows an idempotency key.

| Case | Primary mechanism |
|---|---|
| Two people edit the same object from the same old version | Version control or suitable locking mechanism |
| One person sends the same command twice due to a lost response | Idempotency |
| Two different valid commands compete for the same inventory | Atomic update or suitable transaction protocol |
| Outbox message redelivered | Idempotency at the side-effect receiver |

A system often needs several mechanisms from the table at the same time.

## 12. Write paths that easily bypass protections

### ORM has versioning, yet bulk updates bypass it

An ORM may support optimistic locking for managed entities. Never assume hand-written SQL, bulk updates, imports, or background procedures automatically use the same mechanism.

If a job modifies `available` without incrementing the version, a request holding an old version may still match and overwrite. If the job increments the version while another write path fails to check the version or an equivalent atomic condition, that path can still cause lost updates.

Manage rules in business services and repositories with explicit contracts, and verify what is actually sent to the database during implementation.

### Caches and read replicas prolong stale reads

Screen reads may be stale under the product contract, but mutation commands must carry underlying conditions and be decided at the authoritative write source. Never take a snapshot from a cache, attach a fresh version from another source, and treat that pair as a consistent state.

After a conflict, re-reading from a lagging replica may return the exact version just rejected. The recovery path needs an appropriate read source and consistency level.

### Overwriting the entire entity from a stale DTO

A screen that only edits a note yet resends old `status`, `total_amount`, and `owner_id` can overwrite unrelated changes. Use an allowlist of fields and express clearly what the user intends to change.

PATCH or narrow field updates reduce overwrite scope, but do not replace concurrency control. Different fields may still participate in the same invariant or approval decision.

### Conflicts detected after side effects

If the application sends a confirmation email, issues a voucher, or calls a shipping service before the conditional write succeeds, DB rollback cannot undo effects that already happened. Bind side effects to commit results via an outbox or a coordination flow with clearly defined compensation.

Do not write an "inventory reserved" audit as a final result before the transaction commits. Audits of failed attempts need an appropriate storage path so they are not lost with transaction rollback.

## 13. Testing races with deterministic execution schedules

A meaningful lost update test must use independent transactions or connections and control read, write, and commit points. Simply spawning threads and counting 200 responses does not prove invariants hold.

### Optimistic locking scenario

```text
Setup:
  available = 10, reserved = 0, version = 12.

1. Have A and B both read version 12 in two independent transactions.
2. Pause both at a barrier after the read step.
3. Have A reserve 6 and commit.
4. Have B attempt to write with expected_version = 12.

Expected:
  A succeeds; B is prevented from writing from the stale version.
  available = 4, reserved = 6, version = 13.
  Only one reservation and corresponding business effect exist.
```

Re-run with B winning first. The outcome must be valid regardless of winner, not hard-coded so one request always wins.

### Atomic update scenario

Run two commands reserving 6 and 7 units competing for 10 units via conditional UPDATE. Verify total committed reservations do not exceed allowed stock, counters match the reservations, and the unsuccessful request emits no confirmation event.

If two commands reserving 3 and 4 can both be accepted under the contract on current state, the result must reflect both changes: `available = 3`, `reserved = 7`. Allowing only one command to succeed may fit a strict version contract, but is not the default for all reservation commands.

### Test scenario matrix

| Scenario | Evidence to verify |
|---|---|
| Two absolute updates on the same version | No silent overwrite; loser receives conflict |
| Missing version on required endpoint | Does not auto-fill fresh version and write |
| Valid version but wrong actor permission or tenant | No update and no out-of-scope data leaked |
| State transitions to approved before write | Stale edit command does not revert state or violate rules |
| Child line changes before approval command | Revision or aggregate mechanism detects changed content |
| Concurrent native SQL, import, or worker writes | Participates in the overwrite-prevention protocol |
| Inventory UPDATE succeeds but reservation insert fails | Entire transaction rolls back; no available stock lost |
| Deadlock, timeout, or serialization conflict | Does not report success; retries within bounds when allowed |
| Response lost after commit and client retries with same key | Does not reserve or emit business effects a second time |
| Same idempotency key with different quantity | Payload conflict; does not reuse wrong result |
| Retry of stale absolute-value edit command | Does not silently swap expected version to overwrite |
| Two different rows contend for an aggregate limit | Does not assume per-row optimistic locking suffices |
| Quantity zero, negative, or too large | Rejected before distorting addition/subtraction |
| Re-read after conflict from a lagging source | Does not loop infinitely on stale data or mix snapshots |

Useful properties to extend testing:

- Every change reported as successful had its concurrency condition enforced at the write point or protected by an equivalent locking protocol.
- No committed reservation record lacks a corresponding inventory change, and vice versa.
- Version does not remain unchanged after a change within the protected scope.
- Total business effects match actually committed commands, not the number of requests sent.

## 14. Design application checklist

- Does the command express an absolute value from an old copy or an operation on current state?
- Which data underpins the decision and could change before write time?
- Are version, state, and tenant conditions directly inside the write statement or locking protocol?
- Are affected row counts checked and the proper business unit rolled back?
- Do all write paths—including imports, workers, and direct SQL—participate in the same mechanism?
- Does the version protect all content requiring approval or only a parent row?
- Do multi-row limits have a shared coordination point or suitable isolation guarantees?
- Do retries preserve intent and re-check permissions, state, and invariants?
- Are idempotency, receipts, and side effects coordinated with commit?
- Does the test suite control read–write–commit schedules and verify final persisted data?

Preventing lost updates means protecting the link between data read and the decision permitted to be written. Only when conditional updates, locks, transactions, and retries are chosen to match command semantics do concurrent valid requests stop serving as a bypass around business rules.
