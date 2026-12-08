# Update Conflicts and Data Version Control

In an MVC application, multiple users or multiple requests can read and update the same record concurrently. One staff member opens a record in the "Pending" state, someone else approves that record, and then the first request still submits data based on the stale screen. If the server writes without checking the version, newer changes can be lost or the business state can become invalid.

An update conflict occurs when a write operation relies on stale data or races with another operation. Data version control helps the application detect these cases and decide how to handle them. In MVC, the Controller receives the update request, the Service coordinates business logic and transactions, the Model enforces rules, and the Repository performs persistence; the database or HTTP protocol supports conflict detection.

## 1. Why Do Update Conflicts Happen?

A typical update flow follows these steps:

1. User reads current data.
2. UI displays the data and allows editing.
3. User modifies one or more fields.
4. Browser sends an update request.
5. Server validates conditions and writes the data.

The problem arises when the data changes between step 1 and step 5. The user may still be looking at an old version even though the database already holds a new version.

### 1.1. Lost Update Example

Suppose an account has a balance of 1,000,000 VND. Two requests read the balance concurrently:

| Time | Request A | Request B | DB Balance |
|---|---|---|---:|
| T1 | Read 1,000,000 | | 1,000,000 |
| T2 | | Read 1,000,000 | 1,000,000 |
| T3 | Compute new balance 900,000 | | 1,000,000 |
| T4 | | Compute new balance 800,000 | 1,000,000 |
| T5 | Write 900,000 | | 900,000 |
| T6 | | Write 800,000 | 800,000 |

If the two requests represent two withdrawals of 100,000 and 200,000 VND, the correct balance must be 700,000 VND. Yet the last write overwrote Request A's result. An update was lost.

With profile edit forms, a similar issue occurs when A changes the phone number while B changes the address. If each request sends the entire object based on the old snapshot, the later request can write back the old phone number and wipe out A's change.

### 1.2. Business Conflicts

Not every conflict is data loss. Some operations cannot both succeed under business rules:

- Two staff members concurrently approving a request that can only be approved once.
- Two customers concurrently booking the last seat of a trip.
- Two requests concurrently reserving an item when only one unit remains in stock.
- One person editing a record while an administrator locks the record.
- An order being cancelled while another request is confirming payment.

In these scenarios, the system must decide which operation is accepted and give a clear response to the other.

## 2. What Is Data Version Control?

Version control (or record-level concurrency control) attaches information to data that helps the server identify which version a request is updating against.

A version can be:

- An integer incremented on each update.
- An update timestamp, if precision and write behavior are sufficiently reliable.
- An `ETag` or hash representing the resource representation.
- A server-generated version token.

A common approach in JPA applications is an auto-incremented version field. A request reads record version 7; if before writing another request has already updated it to version 8, the write based on version 7 is rejected.

Example record:

| id | name | status | version |
|---|---|---|---:|
| 42 | Profile A | PENDING | 7 |

After a successful update, `version` increments to 8. The `version` value is technical metadata for detecting contention, not a business status code.

### 2.1. Goals of Version Control

- Detect that data has changed since the client read it.
- Prevent a stale request from overwriting newer changes.
- Preserve invariants and valid business state transitions.
- Allow the application to report conflicts instead of silently accepting stale data.
- Support multiple users and multiple server instances operating concurrently on data.

Version control does not automatically handle all business rules. The application still needs authentication, authorization, status checks, transactions, and appropriate data constraints.

## 3. Two Main Strategies: Optimistic Locking and Pessimistic Locking

Two common strategies are optimistic locking and pessimistic locking. They handle contention differently.

| Criterion | Optimistic Locking | Pessimistic Locking |
|---|---|---|
| Assumption | Conflicts are infrequent | High contention is likely |
| Approach | Allow multiple reads; check version on write | Lock record when reading/preparing to update |
| On conflict | One write operation fails | Other requests wait or fail to acquire lock |
| Performance | Good when conflicts are rare | Incurs waiting and lock-holding overhead |
| Best suited for | Edit forms, profiles, content | Scarce resources, high-contention operations |
| Risks to manage | Retries, stale-data notifications | Deadlocks, timeouts, lock duration |

There is no single best strategy for every operation. Choose based on contention frequency, processing duration, data criticality, and whether users can resolve conflicts.

## 4. Optimistic Locking with a Version Field

Optimistic locking lets requests read the same record without locking it while the user edits. On write, the database accepts the update only if the version still equals the value the request read.

### 4.1. How It Works

Suppose a profile has `version = 7`:

1. Request A reads the profile with `version = 7`.
2. Request B also reads `version = 7`.
3. A updates successfully; version increments to 8.
4. B attempts to update with `version = 7`.
5. The database finds no row still at `version = 7` to update; the ORM detects the conflict and rolls back B's operation.

Conceptual SQL statement:

~~~sql
UPDATE employee_profile
SET phone = :phone,
    version = version + 1
WHERE id = :id
  AND version = :expectedVersion;
~~~

If the updated row count is 0, either the version no longer matches or the record does not exist. The application must distinguish these cases per policy and return an appropriate response.

### 4.2. Using `@Version` with JPA

JPA supports optimistic locking via the `@Version` annotation:

~~~java
@Entity
public class EmployeeProfile {

    @Id
    private UUID id;

    private String displayName;
    private String phone;

    @Version
    private long version;

    public long getVersion() {
        return version;
    }

    public void updateContact(String displayName, String phone) {
        this.displayName = displayName;
        this.phone = phone;
    }
}
~~~

When an entity is loaded and updated inside a transaction, the JPA provider uses `version` to guard the write. If another transaction has already updated the same entity, flushing or committing throws `OptimisticLockException` or a framework-translated exception.

Do not manually increment the `version` field in business code when JPA manages it. Let the persistence provider perform version checks and increments according to its mechanism.

### 4.3. Passing Version Through an MVC Form

With SSR, an edit page can embed the version in a hidden field:

~~~html
<form method="post" action="/profiles/42">
  <input type="hidden" name="version" value="7" />

  <label for="displayName">Display name</label>
  <input id="displayName" name="displayName" value="Nguyen An" />

  <label for="phone">Phone</label>
  <input id="phone" name="phone" value="0900000000" />

  <button type="submit">Save</button>
</form>
~~~

Hidden fields are still client-sent data and can be tampered with. The server must compare the submitted version against the current version or use an equivalent persistence mechanism; never trust a client-supplied version as authentication proof.

Another option is carrying the version in a DTO or signed token. Either way, the server still needs to validate input and update permissions.

### 4.4. Versioned Update DTO

~~~java
public record UpdateProfileRequest(
    @NotBlank String displayName,
    @NotBlank String phone,
    @NotNull Long version
) {}
~~~

The service can check the version explicitly before mutating state:

~~~java
@Transactional
public void updateProfile(
        UUID profileId,
        UpdateProfileRequest request,
        UserId actor) {

    EmployeeProfile profile = repository.findById(profileId)
        .orElseThrow(ProfileNotFoundException::new);

    accessPolicy.requireCanEdit(actor, profile);

    if (profile.getVersion() != request.version()) {
        throw new StaleDataException();
    }

    profile.updateContact(
        request.displayName(),
        request.phone()
    );
}
~~~

Checking in the Service catches stale data early and yields meaningful errors. However, a Java-level check alone is insufficient against race conditions: another request can still update between the check and the database write. `@Version` or a conditional database update is still needed to protect the actual write moment.

In this example, you can use both the early check for better messaging and JPA optimistic locking to guard the save.

## 5. Pessimistic Locking with Database Locks

Pessimistic locking assumes contention is likely and locks the record so competing transactions cannot update the same data until the lock is released.

### 5.1. How It Works

A transaction starts, reads the record with a write lock, performs checks, and updates. Competing transactions must wait for the lock or hit a timeout/deadlock depending on configuration.

Conceptual SQL:

~~~sql
SELECT *
FROM inventory
WHERE product_id = :productId
FOR UPDATE;
~~~

The lock is typically held until the transaction commits or rolls back. Requests must not hold locks while waiting for user input or calling slow external services.

### 5.2. Using `@Lock` in Spring Data JPA

A repository can declare a lock mode:

~~~java
public interface InventoryRepository
        extends JpaRepository<Inventory, UUID> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select i from Inventory i where i.productId = :productId")
    Optional<Inventory> findForUpdate(
        @Param("productId") UUID productId
    );
}
~~~

The service calls the method inside a transaction:

~~~java
@Transactional
public void reserve(UUID productId, int quantity) {
    Inventory inventory = repository.findForUpdate(productId)
        .orElseThrow(InventoryNotFoundException::new);

    inventory.reserve(quantity);
}
~~~

The repository method must be called inside an active transaction. Exact lock syntax and behavior depend on the database, JPA provider, and isolation level.

### 5.3. When Should Pessimistic Locking Be Used?

Consider it when:

- Many requests frequently contend for the same resource.
- The resource has a small quantity and cannot be over-allocated.
- A multi-step flow must be serialized on the same record.
- Retry costs from optimistic conflicts are too high.

Keep transactions short, acquire records in a consistent order, and set sensible timeouts. If transactions lock multiple records in different orders, deadlocks can occur.

## 6. Conditional Updates (Compare-and-Set)

Another approach is performing an atomic update conditioned on the current version or status. This is compare-and-set: update only if the current value still matches the expected value.

Example decrementing inventory:

~~~sql
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE product_id = :productId
  AND available >= :quantity
  AND version = :expectedVersion;
~~~

The application checks the affected row count:

- 1 row: update succeeded.
- 0 rows: insufficient stock, version changed, or product no longer qualifies.

If you need to distinguish the exact cause, re-read state within the transaction or use an appropriate query result. Do not assume every 0-row result means out of stock.

Conditional updates are very useful when rules can be expressed directly in SQL. They eliminate the gap between check and write. However, ensure the statement is genuinely atomic under your database and transaction setup.

## 7. Transactions and Isolation Levels

Transactions group read/write operations into one commit or rollback unit. Yet simply adding `@Transactional` does not automatically prevent all update conflicts.

### 7.1. Atomicity Does Not Mean Conflict-Free

A transaction ensures its own changes commit together or roll back together. It does not by default guarantee the request is working on the latest data or will not overwrite another transaction's changes.

Choose an isolation level, locks, versions, or conditional updates suited to the business rules.

### 7.2. Common Isolation Levels

| Isolation Level | Possible Phenomena (DB-Dependent) | Notes |
|---|---|---|
| READ UNCOMMITTED | Dirty reads | Can read uncommitted data |
| READ COMMITTED | Non-repeatable reads; some phantom reads | Each `SELECT` may see a different snapshot |
| REPEATABLE READ | Prevents some repeated-read anomalies; phantoms depend on DB | Specific behavior varies across DBMSs |
| SERIALIZABLE | Highest standard isolation level | May reduce concurrency and raise serialization failures requiring retry |

Do not pick an isolation level by name alone. Understand how your specific database implements it, query types involved, and invariants to protect. Even `SERIALIZABLE` does not mean the app needs no error handling; the database may abort a transaction to preserve serializability.

### 7.3. Keep Transactions Short

In web applications, a transaction should wrap only the atomic read/check/write section. Never keep a transaction open while:

- Waiting for user confirmation in the UI.
- Sending emails or calling slow external APIs.
- Waiting for user input.
- Running long background work that does not belong in the same transaction.

For long-running workflows, persist intermediate states and design subsequent steps as separate commands. If multiple systems must coordinate, consider outbox, sagas, or compensating actions.

## 8. Mapping Conflicts to HTTP Responses

When a request relies on a stale version, the application should return a response informing the client that data changed so it can reload or resolve the conflict.

Two common status codes:

- **409 Conflict:** the request cannot complete due to conflict with the resource's current state or business rules.
- **412 Precondition Failed:** an HTTP precondition sent with the request, such as `If-Match`, is no longer true.

For APIs carrying version in the request body, `409` is usually clear. For HTTP conditional requests using `ETag` and `If-Match`, `412` expresses the unmet precondition.

Example `409` response:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
~~~

~~~json
{
  "type": "https://example.test/problems/stale-version",
  "title": "Data has changed",
  "status": 409,
  "detail": "The profile was updated by another operation. Please reload before saving.",
  "code": "STALE_VERSION"
}
~~~

Never return stack traces, SQL, or internal details. Stable error codes help the frontend distinguish conflicts from validation errors or server failures.

### 8.1. `ETag` and `If-Match`

HTTP supports conditional requests. The server can return an `ETag` representing the version of the representation:

~~~http
HTTP/1.1 200 OK
ETag: "profile-42-v7"
Content-Type: application/json
~~~

The client sends back the `ETag` on update:

~~~http
PUT /api/profiles/42
If-Match: "profile-42-v7"
Content-Type: application/json
~~~

If the resource has changed and the current `ETag` no longer matches, the server rejects the update with `412`. If the API requires the precondition and the client omits `If-Match`, `428 Precondition Required` can be returned per contract.

An `ETag` must be generated from a meaningful version or representation. Never use a weak `ETag` for `If-Match` conditions, because `If-Match` uses strong comparison. For resources with multiple representations by `Locale` or content negotiation, define whether the `ETag` applies to the representation or business version.

## 9. MVC Flow Handling Conflicting Updates

An update flow with version control can be illustrated as follows:

~~~mermaid
sequenceDiagram
    actor U as User
    participant V as View
    participant C as Controller
    participant S as Service
    participant R as Repository
    participant DB as Database

    U->>V: Open form
    V->>C: GET /profiles/42
    C->>S: Read profile
    S->>R: findById
    R->>DB: SELECT
    DB-->>R: Profile, version=7
    R-->>S: Entity
    S-->>C: ViewModel + version=7
    C-->>V: Render form

    U->>V: Edit and save
    V->>C: POST + version=7
    C->>S: update(command)
    S->>R: Load and update
    R->>DB: UPDATE ... WHERE version=7
    alt Version is still 7
        DB-->>R: 1 row, version=8
        R-->>S: Success
        S-->>C: Success
        C-->>V: Redirect / success
    else Version changed
        DB-->>R: 0 rows / optimistic lock exception
        R-->>S: Conflict
        S-->>C: StaleData
        C-->>V: 409 / conflict page
    end
~~~

### 9.1. Layer Responsibilities

- **View:** displays data alongside version or `ETag`; sends back the version token on save.
- **Controller:** binds the request, checks formatting, authenticates the user, and passes the command to the Service.
- **Service:** checks permissions, coordinates transactions, applies conflict-handling policy, and translates errors into appropriate results.
- **Model:** protects invariants and valid state transitions.
- **Repository/database:** enforces optimistic/pessimistic locking or compare-and-set at write time.
- **Exception handler:** maps conflicts to `409`/`412` and appropriate messages.

Do not resolve conflicts by letting the View decide on its own which data is right. The server must provide the authoritative version and explicit merge rules.

## 10. What Should the User Do When a Conflict Occurs?

Detecting a conflict is only half the solution. The UI must help users understand what happened and choose how to proceed.

### 10.1. Reload and Re-Enter

Suited for simple forms. When a stale version is detected, the application notifies the user that data changed and loads the fresh version. The user reviews it and re-enters changes.

The advantage is simplicity and safety. The downside is that users can lose what they typed if the app does not preserve a draft.

### 10.2. Show Differences

For documents or multi-field forms, you can display:

- The value the user originally read.
- The value the user just entered.
- The latest value on the server.

The user selects which fields to keep or combines the changes. The merged result must be submitted as a new request with the latest version; never bypass version checks.

### 10.3. Auto-Merge Independent Fields

Some systems can merge changes if two requests edit disjoint fields and domain rules permit. For instance, A edits the phone number and B edits the profile picture.

However, do not assume fields are independent merely because they are separate columns. They might jointly participate in a business invariant or rule. Auto-merging should only be implemented with explicit policies, thorough tests, and user notification.

### 10.4. Controlled Retry

Some transient contention errors can be retried automatically, especially background operations that can recompute from fresh data. Never blindly resend the exact old payload, as that can repeat the conflict or violate user intent.

Retries should:

- Re-read the latest state.
- Recompute decisions from fresh data.
- Bound the attempt count and use backoff when appropriate.
- Apply only to operations safe to repeat.
- Never bypass business preconditions or permissions.

For human-edited forms, it is usually best to ask the user to confirm after loading fresh data.

## 11. Distinguishing Optimistic Locking from Idempotency

These two mechanisms solve different problems:

- **Optimistic locking** stops a request based on an old version from overwriting a newer update.
- **Idempotency keys** prevent a repeatedly submitted command from producing multiple business effects.

For example, a user clicks a pay button twice due to slow network. An idempotency key lets the server recognize both requests belong to the same logical operation. If two staff members update a profile from version 7 concurrently, optimistic locking detects that the second request is stale.

A critical operation may require both: idempotency to guard against duplicate submissions and versioning/locking to guard against concurrent operations by others.

## 12. Common Design Mistakes

### Checking Version Only in the UI

Clients can be tampered with or bypassed with direct requests. UI checks improve UX but do not protect data. Server and database must verify versions.

### Comparing Versions Only Before Calling `save`

Another request can update between the comparison and the write. Optimistic locking at the persistence layer or a conditional update statement is required for an atomic check.

### Allowing Overwrites on Conflict

Automatically reloading and writing the stale payload again can still lose changes. Define a merge policy or ask the user to review.

### Thinking `@Transactional` Solves Lost Updates by Itself

Transactions ensure a group of operations commit/roll back together, yet default isolation does not necessarily detect all lost updates. Choose appropriate locking or write conditions.

### Holding Locks While Waiting for the User

Do not lock a record when rendering a form and hold it until the user clicks save. Human interaction takes too long and blocks other requests. Use optimistic versioning across human editing time.

### Infinite Retries

Continuous retries can spike system load and cause starvation. Bound attempt counts, use backoff, and surface a clear final failure.

### Using Timestamps as Versions Without Evaluating Precision

Two updates can occur within the same timestamp granularity, or system clocks can drift. Monotonically increasing version numbers are usually easier to reason about for record-level optimistic locking.

### Not Handling Exceptions at the HTTP Boundary

Optimistic lock exceptions should not turn into generic `500` errors when they represent expected contention. Map them to `409`/`412` with clear messaging; log technical details on the server.

## 13. Testing Update Conflicts

Tests must verify the happy path, conflict path, and final persisted state.

| Case | Expected Outcome |
|---|---|
| Update with current version | Succeeds, version increments |
| Update with stale version | Rejected, newer data is not overwritten |
| Two requests both reading version 7 | Only one request updates successfully |
| Unauthorized user | Data remains unchanged |
| Disallowed state | Data remains unchanged and no side effects occur |
| Pessimistic lock timeout | Controlled error returned, transaction rolls back |
| Deadlock or serialization failure | Handled per bounded retry policy |
| `If-Match` matches `ETag` | Update accepted |
| `If-Match` mismatches | Returns `412` |
| Duplicate request with same idempotency key | Does not create duplicate business effects |

### 13.1. Testing Optimistic Locking

An integration test can:

1. Create a profile with an initial version.
2. Open two independent transactions or persistence contexts.
3. Read the profile in both.
4. Update and commit Transaction A.
5. Update from the stale snapshot in Transaction B and flush/commit.
6. Verify Transaction B receives an optimistic lock exception.
7. Read again from a new transaction and verify A's data remains intact.

Use two independent `EntityManager`s or transactions to simulate two real requests. A unit test calling a method twice on the same in-memory object cannot verify database locking mechanisms.

### 13.2. Testing Pessimistic Locking

Two concurrent transactions can be used:

- Transaction A acquires the lock and keeps its transaction open during the test window.
- Transaction B attempts to acquire the same lock.
- Verify B blocks or receives a timeout per configuration.
- A commits/rolls back, then verify B proceeds or terminates per policy.

Concurrency tests should synchronize with latches/barriers or equivalent mechanisms to establish deterministic ordering. Avoid arbitrary sleeps that make tests flaky.

## 14. Safe Update Design Checklist

1. Identify data that multiple users or requests can update concurrently.
2. Determine the impact of lost updates or competing state transitions.
3. Choose optimistic locking, pessimistic locking, or conditional updates based on access patterns.
4. If using versioning, carry the version/`ETag` from read to update request.
5. Enforce version checks at write time in the persistence layer.
6. Keep transactions short and select an appropriate isolation level.
7. Re-apply authentication, authorization, and business invariants on every request.
8. Map conflicts to `409` or `412` per HTTP contract.
9. Guide users to reload, inspect diffs, or merge in a controlled way.
10. Bound retries and apply them only to operations safe to retry.
11. Distinguish version control from idempotency.
12. Include integration tests with independent transactions and competing requests.

## Conclusion

Update conflicts are natural whenever multiple requests work on the same data. Optimistic Locking uses versions to detect stale requests; Pessimistic Locking uses database locks to serialize operations; compare-and-set checks preconditions directly inside the write statement. In MVC, the View sends back the version or `ETag`, the Controller receives the command, the Service coordinates transactions and rules, the Model protects invariants, and the Repository/database validates correctness at save time. When conflicts are detected and reported clearly, the application prevents lost updates and helps users continue working safely.
